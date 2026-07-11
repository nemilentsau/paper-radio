#!/usr/bin/env python3
"""Run isolated one-paper science checks for frontier triage experiments."""

import argparse
import json
import re
import shutil
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

from paper_radio.agents.codex_home import run_codex_command

DEFAULT_INPUT = "data/triage/topic_gate_experiments/2026-05-26_frontier_abstract_buckets.capped_candidates.jsonl"
DEFAULT_OUTPUT_DIR = "data/triage/topic_gate_experiments/2026-05-26_one_paper_science_check_4bucket_mini"

OUTPUT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "source_id",
        "paper_id",
        "title",
        "scope",
        "science_support",
        "claim_support",
        "podcast_value",
        "decision",
        "confidence",
        "evidence_checked",
        "rationale",
        "failure_modes",
    ],
    "properties": {
        "source_id": {"type": "string"},
        "paper_id": {"type": "string"},
        "title": {"type": "string"},
        "scope": {"enum": ["core", "adjacent", "off_topic"]},
        "science_support": {"enum": ["good", "mixed", "weak"]},
        "claim_support": {"enum": ["substantiated", "partly_substantiated", "overclaimed", "unsupported"]},
        "podcast_value": {"enum": ["high", "medium", "low"]},
        "decision": {"enum": ["priority_review", "review_candidate", "hold_for_context", "drop"]},
        "confidence": {"enum": ["high", "medium", "low"]},
        "evidence_checked": {
            "type": "array",
            "items": {"type": "string"},
            "minItems": 2,
        },
        "rationale": {"type": "string"},
        "failure_modes": {
            "type": "array",
            "items": {"type": "string"},
        },
    },
}


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def token_usage_from_log(path: Path) -> dict[str, int] | None:
    if not path.exists():
        return None
    usage: dict[str, int] | None = None
    text = path.read_text(encoding="utf-8")
    for line in text.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "turn.completed" and isinstance(event.get("usage"), dict):
            usage = {str(key): int(value) for key, value in event["usage"].items()}
    if usage is not None:
        return usage
    match = re.search(r"tokens used\s*\n\s*([0-9,]+)", text, flags=re.IGNORECASE)
    if match is None:
        return None
    return {"total_tokens": int(match.group(1).replace(",", ""))}


def paper_id_for_record(record: dict[str, Any]) -> str:
    value = str(record.get("paper_id") or "")
    if value:
        return value
    return f"arxiv-{record['source_id']}"


def fulltext_path_for_record(root: Path, record: dict[str, Any]) -> Path:
    return root / "data" / "papers" / "fulltext" / f"{paper_id_for_record(record)}.txt"


def experiment_stem(record: dict[str, Any]) -> str:
    return str(record["source_id"]).replace("/", "_")


def build_prompt(record: dict[str, Any]) -> str:
    metadata = {
        key: record.get(key)
        for key in (
            "source_id",
            "paper_id",
            "title",
            "abstract",
            "authors",
            "categories",
            "subjects",
            "comments",
            "published_at",
            "updated_at",
            "primary_abstract_bucket",
            "abstract_buckets",
        )
    }
    return f"""You are running an isolated one-paper science sanity check for Paper Radio.

This prompt intentionally contains exactly one paper. Do not inspect or compare against any other papers.

Read:
- metadata.json
- fulltext.txt

Question:
Does the body of this paper contain enough real scientific or engineering evidence to justify the abstract-level
claims, and how valuable is it as a candidate for a frontier LLM/agent/model-systems episode?

Be skeptical. A paper can have real experiments and still be a low-priority candidate if it is too narrow,
application-specific, mostly conceptual, or unlikely to matter for an episode. Do not reward a paper merely for
having benchmarks.

Decision guidance:
- priority_review: clear core/near-core frontier LLM, agent, model-systems, evaluation, safety, interpretability,
  inference, or post-training paper with supported claims and strong episode value. This should be a likely anchor.
- review_candidate: legitimate and relevant, with enough evidence and episode value to consider for expensive review,
  but not obviously an anchor.
- hold_for_context: real science or useful framing, but narrow, incremental, survey-like, application-specific,
  or mostly background. Keep as context; do not spend full-review budget by default.
- drop: off-topic, weakly supported, substantially overclaimed, or too low-value even as context.

Metadata for orientation only:
{json.dumps(metadata, indent=2, sort_keys=True)}

Return only JSON matching the requested schema.
"""


def prepare_inputs(root: Path, records: list[dict[str, Any]], output_dir: Path) -> None:
    write_json(output_dir / "science_check.schema.json", OUTPUT_SCHEMA)
    for record in records:
        stem = experiment_stem(record)
        isolated_dir = output_dir / "inputs" / stem
        isolated_dir.mkdir(parents=True, exist_ok=True)
        fulltext_path = fulltext_path_for_record(root, record)
        if not fulltext_path.exists():
            raise FileNotFoundError(f"Missing full text for {record['source_id']}: {fulltext_path}")
        write_json(isolated_dir / "metadata.json", record)
        shutil.copyfile(fulltext_path, isolated_dir / "fulltext.txt")
        (isolated_dir / "prompt.md").write_text(build_prompt(record), encoding="utf-8")


def run_one(
    *,
    isolated_dir: Path,
    output_path: Path,
    log_path: Path,
    schema_path: Path,
    model: str,
    reasoning_effort: str,
    overwrite: bool,
    call_timeout_seconds: float | None,
) -> None:
    if output_path.exists() and not overwrite:
        return
    command = [
        "codex",
        "exec",
        "--ephemeral",
        "--ignore-user-config",
        "--json",
        "--model",
        model,
        "-c",
        f'model_reasoning_effort="{reasoning_effort}"',
        "--sandbox",
        "read-only",
        "--output-schema",
        str(schema_path),
        "-o",
        str(output_path),
        (isolated_dir / "prompt.md").read_text(encoding="utf-8"),
    ]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    result = run_codex_command(
        command,
        cwd=isolated_dir,
        text=True,
        capture_output=True,
        check=False,
        timeout=call_timeout_seconds,
    )
    log_path.write_text(
        f"returncode: {result.returncode}\n\n--- stdout ---\n{result.stdout}\n\n--- stderr ---\n{result.stderr}",
        encoding="utf-8",
    )
    if result.returncode != 0:
        raise subprocess.CalledProcessError(
            result.returncode,
            command,
            output=result.stdout,
            stderr=result.stderr,
        )


def run_checks(
    records: list[dict[str, Any]],
    output_dir: Path,
    *,
    model: str,
    reasoning_effort: str,
    overwrite: bool,
    call_timeout_seconds: float | None,
    limit: int | None,
) -> None:
    schema_path = output_dir / "science_check.schema.json"
    selected = records[:limit] if limit is not None else records
    for index, record in enumerate(selected, start=1):
        stem = experiment_stem(record)
        print(f"[{index}/{len(selected)}] checking {record['source_id']}", flush=True)
        run_one(
            isolated_dir=output_dir / "inputs" / stem,
            output_path=output_dir / "outputs" / f"{stem}.json",
            log_path=output_dir / "logs" / f"{stem}.log",
            schema_path=schema_path,
            model=model,
            reasoning_effort=reasoning_effort,
            overwrite=overwrite,
            call_timeout_seconds=call_timeout_seconds,
        )


def aggregate(output_dir: Path, records: list[dict[str, Any]], reference_path: Path | None) -> dict[str, Any]:
    assessments: list[dict[str, Any]] = []
    missing: list[str] = []
    for record in records:
        stem = experiment_stem(record)
        output_path = output_dir / "outputs" / f"{stem}.json"
        if not output_path.exists():
            missing.append(str(record["source_id"]))
            continue
        assessments.append(json.loads(output_path.read_text(encoding="utf-8")))

    decision_counts = Counter(str(item["decision"]) for item in assessments)
    scope_counts = Counter(str(item["scope"]) for item in assessments)
    support_counts = Counter(str(item["science_support"]) for item in assessments)
    claim_counts = Counter(str(item["claim_support"]) for item in assessments)
    token_usage_by_source_id = {
        str(record["source_id"]): usage
        for record in records
        if (usage := token_usage_from_log(output_dir / "logs" / f"{experiment_stem(record)}.log")) is not None
    }
    token_usage_totals = {
        key: sum(usage.get(key, 0) for usage in token_usage_by_source_id.values())
        for key in sorted({key for usage in token_usage_by_source_id.values() for key in usage})
    }
    summary: dict[str, Any] = {
        "total_records": len(records),
        "completed_count": len(assessments),
        "missing_count": len(missing),
        "missing_source_ids": missing,
        "decision_counts": dict(sorted(decision_counts.items())),
        "scope_counts": dict(sorted(scope_counts.items())),
        "science_support_counts": dict(sorted(support_counts.items())),
        "claim_support_counts": dict(sorted(claim_counts.items())),
        "token_usage_totals": token_usage_totals,
        "token_usage_by_source_id": token_usage_by_source_id,
        "priority_review_ids": sorted(
            item["source_id"] for item in assessments if item["decision"] == "priority_review"
        ),
        "review_candidate_ids": sorted(
            item["source_id"] for item in assessments if item["decision"] == "review_candidate"
        ),
        "hold_for_context_ids": sorted(
            item["source_id"] for item in assessments if item["decision"] == "hold_for_context"
        ),
        "drop_ids": sorted(item["source_id"] for item in assessments if item["decision"] == "drop"),
        "assessments": sorted(assessments, key=lambda item: str(item["source_id"])),
    }
    if reference_path is not None:
        reference = json.loads(reference_path.read_text(encoding="utf-8"))
        reference_yes = set(reference.get("recommended_full_review_ids", []))
        reference_maybe = set(reference.get("borderline_ids", []))
        reference_drop = set(reference.get("drop_ids", []))
        priority_review = set(summary["priority_review_ids"])
        review_candidate = set(summary["review_candidate_ids"])
        review_subset = priority_review | review_candidate
        drop = set(summary["drop_ids"])
        yes_or_maybe = reference_yes | reference_maybe
        summary["reference_alignment"] = {
            "reference_path": reference_path.as_posix(),
            "reference_yes_count": len(reference_yes),
            "reference_maybe_count": len(reference_maybe),
            "reference_drop_count": len(reference_drop),
            "priority_overlap_reference_yes_count": len(priority_review & reference_yes),
            "priority_overlap_reference_yes_ids": sorted(priority_review & reference_yes),
            "review_subset_overlap_reference_yes_count": len(review_subset & reference_yes),
            "review_subset_overlap_reference_yes_ids": sorted(review_subset & reference_yes),
            "reference_yes_missed_by_review_subset_ids": sorted(reference_yes - review_subset),
            "drop_contains_reference_yes_ids": sorted(drop & reference_yes),
            "drop_contains_reference_yes_or_maybe_ids": sorted(drop & yes_or_maybe),
            "review_subset_contains_reference_drop_ids": sorted(review_subset & reference_drop),
        }
    write_json(output_dir / "summary.json", summary)
    return summary


def compact_summary(summary: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "total_records",
        "completed_count",
        "missing_count",
        "decision_counts",
        "scope_counts",
        "science_support_counts",
        "claim_support_counts",
        "priority_review_ids",
        "review_candidate_ids",
        "hold_for_context_ids",
        "drop_ids",
        "reference_alignment",
    ]
    return {key: summary[key] for key in keys if key in summary}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--model", default="gpt-5.4-mini")
    parser.add_argument("--reasoning-effort", default="medium")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--source-id", action="append", dest="source_ids")
    parser.add_argument("--call-timeout-seconds", type=float)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument(
        "--reference",
        default="data/triage/topic_gate_experiments/2026-05-26_frontier_full_paper_quality_audit.codex.json",
    )
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--aggregate-only", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = Path.cwd()
    input_path = root / args.input
    output_dir = root / args.output_dir
    records = read_jsonl(input_path)
    if args.source_ids:
        wanted = set(args.source_ids)
        records = [record for record in records if str(record["source_id"]) in wanted]
        missing_source_ids = sorted(wanted - {str(record["source_id"]) for record in records})
        if missing_source_ids:
            raise ValueError(f"Unknown --source-id values: {', '.join(missing_source_ids)}")
    if args.limit is not None:
        if args.limit <= 0:
            raise ValueError("--limit must be positive")
        records = records[: args.limit]
    if not args.aggregate_only:
        prepare_inputs(root, records, output_dir)
    if not args.prepare_only and not args.aggregate_only:
        run_checks(
            records,
            output_dir,
            model=args.model,
            reasoning_effort=args.reasoning_effort,
            overwrite=args.overwrite,
            call_timeout_seconds=args.call_timeout_seconds,
            limit=None,
        )
    reference_path = root / args.reference if args.reference else None
    summary = aggregate(output_dir, records, reference_path)
    print(json.dumps(compact_summary(summary), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
