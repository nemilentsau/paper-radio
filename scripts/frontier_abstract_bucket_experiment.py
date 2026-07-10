#!/usr/bin/env python3
"""Hydrate title-stage survivors and bucket them for abstract-level triage."""

import argparse
import json
import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlencode

from paper_radio.discovery.arxiv import ARXIV_API_URL, fetch_text, parse_arxiv_atom

DEFAULT_INPUT = "data/triage/topic_gate_experiments/2026-05-26_frontier_topic_gate.title_stage_survivors.jsonl"
DEFAULT_OUTPUT_DIR = "data/triage/topic_gate_experiments"


BUCKET_PATTERNS: dict[str, tuple[re.Pattern[str], ...]] = {
    "agents_tool_use": tuple(
        re.compile(pattern, re.IGNORECASE)
        for pattern in (
            r"\bagents?\b",
            r"\bagentic\b",
            r"\btool[- ]use\b",
            r"\btool use\b",
            r"\bfunction calling\b",
            r"\bdeep research\b",
            r"\bGUI agent\b",
            r"\bbrowser\b",
            r"\bplanner\b",
        )
    ),
    "evals_benchmarks_auditing": tuple(
        re.compile(pattern, re.IGNORECASE)
        for pattern in (
            r"\bbenchmark(?:ing|s)?\b",
            r"\bevaluat(?:e|ion|ing)\b",
            r"\bauditing?\b",
            r"\bjudge(?:s)?\b",
            r"\bverifier(?:s)?\b",
            r"\btestbed\b",
            r"\bleaderboard\b",
            r"\bmetric(?:s)?\b",
        )
    ),
    "inference_efficiency_systems": tuple(
        re.compile(pattern, re.IGNORECASE)
        for pattern in (
            r"\binference\b",
            r"\bserving\b",
            r"\blatency\b",
            r"\bthroughput\b",
            r"\bquantization\b",
            r"\bKV cache\b",
            r"\bspeculative\b",
            r"\bdecoding\b",
            r"\bmemory\b",
            r"\befficient\b",
            r"\bon[- ]device\b",
        )
    ),
    "post_training_preference_rl": tuple(
        re.compile(pattern, re.IGNORECASE)
        for pattern in (
            r"\bpost[- ]training\b",
            r"\binstruction[- ]tuning\b",
            r"\bfine[- ]tuning\b",
            r"\bpreference\b",
            r"\bRLHF\b",
            r"\bDPO\b",
            r"\bRLVR\b",
            r"\breinforcement learning\b",
            r"\breward model",
        )
    ),
    "interpretability_mechanistic": tuple(
        re.compile(pattern, re.IGNORECASE)
        for pattern in (
            r"\binterpretability\b",
            r"\bmechanistic\b",
            r"\bactivation(?:s)?\b",
            r"\bhidden[- ]state\b",
            r"\bprobe(?:s|r)?\b",
            r"\bcircuit(?:s)?\b",
            r"\battribution\b",
            r"\bsteering\b",
        )
    ),
    "multimodal_foundation_models": tuple(
        re.compile(pattern, re.IGNORECASE)
        for pattern in (
            r"\bmultimodal\b",
            r"\bvision[- ]language\b",
            r"\bVLMs?\b",
            r"\bMLLMs?\b",
            r"\bimage[- ]text\b",
            r"\bvideo[- ]language\b",
            r"\bomni\b",
        )
    ),
    "rag_memory_retrieval": tuple(
        re.compile(pattern, re.IGNORECASE)
        for pattern in (
            r"\bRAG\b",
            r"\bretrieval[- ]augmented\b",
            r"\bretriev(?:al|e)\b",
            r"\bknowledge graph\b",
            r"\bmemory\b",
            r"\bcontext\b",
            r"\blong[- ]context\b",
        )
    ),
    "safety_alignment_policy": tuple(
        re.compile(pattern, re.IGNORECASE)
        for pattern in (
            r"\balignment\b",
            r"\bsafety\b",
            r"\bharmless\b",
            r"\bjailbreak\b",
            r"\bred[- ]team\b",
            r"\bbias\b",
            r"\bfairness\b",
            r"\bprivacy\b",
            r"\brisk\b",
        )
    ),
    "model_architecture_training": tuple(
        re.compile(pattern, re.IGNORECASE)
        for pattern in (
            r"\btransformer(?:s)?\b",
            r"\battention\b",
            r"\blanguage model(?:s)?\b",
            r"\bLLMs?\b",
            r"\bfoundation model(?:s)?\b",
            r"\bpretraining\b",
            r"\btoken(?:s|ization)?\b",
            r"\bdiffusion language\b",
        )
    ),
}

BUCKET_PRIORITY = (
    "agents_tool_use",
    "evals_benchmarks_auditing",
    "inference_efficiency_systems",
    "post_training_preference_rl",
    "interpretability_mechanistic",
    "rag_memory_retrieval",
    "safety_alignment_policy",
    "multimodal_foundation_models",
    "model_architecture_training",
)

SIGNAL_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bcode\b",
        r"\bdataset\b",
        r"\bbenchmark\b",
        r"\bproject page\b",
        r"\baccepted\b",
        r"\bICML\b",
        r"\bACL\b",
        r"\bNeurIPS\b",
        r"\bICLR\b",
        r"\bEMNLP\b",
        r"\bKDD\b",
    )
)


def read_jsonl(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_jsonl(path: Path, records: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(record, sort_keys=True) for record in records) + "\n", encoding="utf-8")


def hydrate_records(
    records: list[dict[str, object]],
    *,
    batch_size: int,
    request_timeout_seconds: float,
) -> list[dict[str, object]]:
    if batch_size <= 0:
        raise ValueError("batch_size must be positive")
    if request_timeout_seconds <= 0:
        raise ValueError("request_timeout_seconds must be positive")

    by_source_id = {str(record["source_id"]): dict(record) for record in records}
    source_ids = list(by_source_id)
    for start in range(0, len(source_ids), batch_size):
        batch_ids = source_ids[start : start + batch_size]
        query = urlencode({"id_list": ",".join(batch_ids), "max_results": len(batch_ids)})
        xml_text = fetch_text(f"{ARXIV_API_URL}?{query}", request_timeout_seconds=request_timeout_seconds)
        for paper in parse_arxiv_atom(xml_text, source_type="frontier_topic_gate"):
            record = by_source_id.get(paper.source_id)
            if record is None:
                continue
            record.update(
                {
                    "title": paper.title,
                    "abstract": paper.abstract,
                    "authors": list(paper.authors),
                    "published_at": paper.published_at,
                    "updated_at": paper.updated_at,
                    "categories": list(paper.categories),
                    "abs_url": paper.abs_url,
                    "pdf_url": paper.pdf_url,
                }
            )
    return list(by_source_id.values())


def bucket_matches(record: dict[str, object]) -> tuple[list[str], dict[str, list[str]]]:
    haystack = "\n".join(
        str(record.get(field, ""))
        for field in ("title", "abstract", "comments", "subjects")
    )
    buckets: list[str] = []
    matched_patterns: dict[str, list[str]] = {}
    for bucket, patterns in BUCKET_PATTERNS.items():
        matches = [pattern.pattern for pattern in patterns if pattern.search(haystack)]
        if matches:
            buckets.append(bucket)
            matched_patterns[bucket] = matches
    return buckets, matched_patterns


def primary_bucket(buckets: list[str]) -> str:
    for bucket in BUCKET_PRIORITY:
        if bucket in buckets:
            return bucket
    return "uncategorized"


def string_list(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value]


def record_score(record: dict[str, object]) -> int:
    value = record.get("abstract_priority_score", 0)
    if isinstance(value, int):
        return value
    return int(str(value))


def publication_window_dates(target_date: str, lookback_days: int) -> set[str]:
    if lookback_days < 0:
        raise ValueError("lookback_days must be non-negative")
    parsed_date = date.fromisoformat(target_date)
    return {(parsed_date - timedelta(days=offset)).isoformat() for offset in range(lookback_days + 1)}


def published_in_window(record: dict[str, object], allowed_dates: set[str]) -> bool:
    return str(record.get("published_at", ""))[:10] in allowed_dates


def primary_category_is_listed(record: dict[str, object]) -> bool:
    categories = string_list(record.get("categories"))
    if not categories:
        return False
    return categories[0] in set(string_list(record.get("list_categories")))


def priority_score(record: dict[str, object], buckets: list[str], matched_patterns: dict[str, list[str]]) -> int:
    score = 0
    score += min(8, sum(len(matches) for matches in matched_patterns.values()))
    score += 2 * len(buckets)
    categories = set(string_list(record.get("categories")))
    score += len(categories.intersection({"cs.CL", "cs.LG", "cs.AI"}))
    text = "\n".join(str(record.get(field, "")) for field in ("title", "abstract", "comments"))
    score += sum(2 for pattern in SIGNAL_PATTERNS if pattern.search(text))
    if "agents_tool_use" in buckets:
        score += 4
    if "evals_benchmarks_auditing" in buckets:
        score += 3
    if "inference_efficiency_systems" in buckets:
        score += 2
    return score


def annotate_records(records: list[dict[str, object]]) -> list[dict[str, object]]:
    annotated: list[dict[str, object]] = []
    for record in records:
        buckets, matched_patterns = bucket_matches(record)
        annotated_record = dict(record)
        annotated_record["abstract_buckets"] = buckets
        annotated_record["primary_abstract_bucket"] = primary_bucket(buckets)
        annotated_record["abstract_bucket_matches"] = matched_patterns
        annotated_record["abstract_priority_score"] = priority_score(record, buckets, matched_patterns)
        annotated.append(annotated_record)
    return sorted(
        annotated,
        key=lambda item: (
            record_score(item),
            str(item.get("updated_at", "")),
            str(item["source_id"]),
        ),
        reverse=True,
    )


def cap_by_bucket(records: list[dict[str, object]], cap_per_bucket: int) -> list[dict[str, object]]:
    if cap_per_bucket <= 0:
        raise ValueError("cap_per_bucket must be positive")
    selected: dict[str, dict[str, object]] = {}
    by_bucket: dict[str, list[dict[str, object]]] = defaultdict(list)
    for record in records:
        by_bucket[str(record["primary_abstract_bucket"])].append(record)

    for bucket in BUCKET_PRIORITY:
        for record in by_bucket.get(bucket, [])[:cap_per_bucket]:
            selected[str(record["source_id"])] = record
    return sorted(
        selected.values(),
        key=lambda item: (
            str(item["primary_abstract_bucket"]),
            -record_score(item),
            str(item["source_id"]),
        ),
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=DEFAULT_INPUT, help="Title-stage survivor JSONL")
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT_DIR, help="Experiment output directory")
    parser.add_argument("--date", default="2026-05-26", help="Experiment date label")
    parser.add_argument("--batch-size", type=int, default=50, help="arXiv id_list batch size")
    parser.add_argument("--request-timeout-seconds", type=float, default=90.0, help="arXiv request timeout")
    parser.add_argument("--cap-per-bucket", type=int, default=8, help="Candidate cap per primary bucket")
    parser.add_argument(
        "--publication-lookback-days",
        type=int,
        default=1,
        help="Keep API published_at dates from date minus this many days through date",
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    records = read_jsonl(input_path)
    hydrated = hydrate_records(
        records,
        batch_size=args.batch_size,
        request_timeout_seconds=args.request_timeout_seconds,
    )
    allowed_publication_dates = publication_window_dates(args.date, args.publication_lookback_days)
    publication_filtered = [record for record in hydrated if published_in_window(record, allowed_publication_dates)]
    excluded_by_publication_date = [
        record for record in hydrated if not published_in_window(record, allowed_publication_dates)
    ]
    primary_filtered = [record for record in publication_filtered if primary_category_is_listed(record)]
    excluded_by_primary_category = [
        record for record in publication_filtered if not primary_category_is_listed(record)
    ]
    annotated = annotate_records(primary_filtered)
    capped = cap_by_bucket(annotated, args.cap_per_bucket)
    uncategorized = [record for record in annotated if record["primary_abstract_bucket"] == "uncategorized"]

    output_dir = Path(args.output_dir)
    stem = f"{args.date}_frontier_abstract_buckets"
    hydrated_path = output_dir / f"{stem}.hydrated_all.jsonl"
    publication_filtered_path = output_dir / f"{stem}.publication_date_filtered.jsonl"
    excluded_by_publication_date_path = output_dir / f"{stem}.excluded_by_publication_date.jsonl"
    primary_filtered_path = output_dir / f"{stem}.primary_list_category_filtered.jsonl"
    excluded_by_primary_category_path = output_dir / f"{stem}.excluded_by_primary_list_category.jsonl"
    bucketed_path = output_dir / f"{stem}.bucketed.jsonl"
    capped_path = output_dir / f"{stem}.capped_candidates.jsonl"
    uncategorized_path = output_dir / f"{stem}.uncategorized.jsonl"
    summary_path = output_dir / f"{stem}.summary.json"

    primary_counts = Counter(str(record["primary_abstract_bucket"]) for record in annotated)
    multi_counts = Counter(bucket for record in annotated for bucket in string_list(record.get("abstract_buckets")))
    summary = {
        "date": args.date,
        "input": input_path.as_posix(),
        "input_count": len(records),
        "hydrated_count": sum(1 for record in hydrated if record.get("abstract")),
        "allowed_publication_dates": sorted(allowed_publication_dates),
        "publication_date_filtered_count": len(publication_filtered),
        "excluded_by_publication_date_count": len(excluded_by_publication_date),
        "primary_list_category_filtered_count": len(primary_filtered),
        "excluded_by_primary_list_category_count": len(excluded_by_primary_category),
        "bucketed_count": len(annotated),
        "uncategorized_count": len(uncategorized),
        "cap_per_bucket": args.cap_per_bucket,
        "capped_candidate_count": len(capped),
        "primary_bucket_counts": dict(sorted(primary_counts.items())),
        "multi_label_bucket_counts": dict(sorted(multi_counts.items())),
        "outputs": {
            "hydrated_all": hydrated_path.as_posix(),
            "publication_date_filtered": publication_filtered_path.as_posix(),
            "excluded_by_publication_date": excluded_by_publication_date_path.as_posix(),
            "primary_list_category_filtered": primary_filtered_path.as_posix(),
            "excluded_by_primary_list_category": excluded_by_primary_category_path.as_posix(),
            "bucketed": bucketed_path.as_posix(),
            "capped_candidates": capped_path.as_posix(),
            "uncategorized": uncategorized_path.as_posix(),
            "summary": summary_path.as_posix(),
        },
    }

    write_jsonl(hydrated_path, hydrated)
    write_jsonl(publication_filtered_path, publication_filtered)
    write_jsonl(excluded_by_publication_date_path, excluded_by_publication_date)
    write_jsonl(primary_filtered_path, primary_filtered)
    write_jsonl(excluded_by_primary_category_path, excluded_by_primary_category)
    write_jsonl(bucketed_path, annotated)
    write_jsonl(capped_path, capped)
    write_jsonl(uncategorized_path, uncategorized)
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
