#!/usr/bin/env python3
"""Split frontier candidate topic clustering from per-topic prioritization."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from typing import Any

from paper_radio.agents.codex_home import run_codex_command

DEFAULT_INPUT = (
    "data/triage/topic_gate_experiments/"
    "2026-05-26_frontier_abstract_buckets.primary_list_category_filtered.jsonl"
)
DEFAULT_OUTPUT_DIR = "data/triage/topic_gate_experiments/2026-05-26_topic_prioritization"

CLUSTER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["topics", "unassigned_source_ids", "notes"],
    "properties": {
        "topics": {
            "type": "array",
            "minItems": 2,
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["topic_id", "name", "description", "source_ids"],
                "properties": {
                    "topic_id": {"type": "string", "pattern": "^[a-z0-9_]+$"},
                    "name": {"type": "string"},
                    "description": {"type": "string"},
                    "source_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                },
            },
        },
        "unassigned_source_ids": {
            "type": "array",
            "items": {"type": "string"},
        },
        "notes": {"type": "string"},
    },
}

RANK_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": ["topic_id", "selected_source_ids", "rejected_source_ids", "selection_notes"],
    "properties": {
        "topic_id": {"type": "string"},
        "selected_source_ids": {
            "type": "array",
            "items": {"type": "string"},
        },
        "rejected_source_ids": {
            "type": "array",
            "items": {"type": "string"},
        },
        "selection_notes": {"type": "string"},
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


def write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(record, sort_keys=True) for record in records) + "\n", encoding="utf-8")


def compact_text(value: object, max_chars: int) -> str:
    text = " ".join(str(value or "").split())
    if len(text) <= max_chars:
        return text
    return text[:max_chars].rsplit(" ", 1)[0].rstrip() + "..."


def compact_candidate(record: dict[str, Any], *, abstract_chars: int) -> dict[str, Any]:
    return {
        "source_id": str(record["source_id"]),
        "paper_id": str(record.get("paper_id", f"arxiv-{record['source_id']}")),
        "title": str(record.get("title", "")),
        "abstract": compact_text(record.get("abstract", ""), abstract_chars),
        "comments": str(record.get("comments", "")),
        "subjects": str(record.get("subjects", "")),
        "categories": record.get("categories", []),
        "list_categories": record.get("list_categories", []),
        "primary_abstract_bucket": record.get("primary_abstract_bucket", ""),
        "abstract_buckets": record.get("abstract_buckets", []),
        "published_at": record.get("published_at", ""),
    }


def run_codex_json(
    *,
    prompt: str,
    schema_path: Path,
    output_path: Path,
    log_path: Path,
    model: str,
    reasoning_effort: str,
    cwd: Path,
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
        prompt,
    ]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    result = run_codex_command(
        command,
        cwd=cwd,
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
        raise RuntimeError(f"Codex command failed with exit code {result.returncode}; see {log_path}")


def cluster_prompt(candidates: list[dict[str, Any]]) -> str:
    payload = json.dumps(candidates, indent=2, sort_keys=True)
    return f"""Cluster these frontier ML candidate papers into coherent editorial topics.

Use only the embedded metadata. Do not browse and do not inspect repository files.

This step is only topic assignment, not selection. Assign each candidate to exactly one primary topic unless it is
clearly impossible to place. Prefer 6 to 10 topics. Topics should be useful for later per-topic prioritization, not
generic labels like "miscellaneous" unless unavoidable.

Return JSON matching the schema:
- topics: topic_id, name, description, source_ids
- unassigned_source_ids: only papers that truly do not fit any topic
- notes: brief caveats

Candidates:
{payload}
"""


def rank_prompt(topic: dict[str, Any], candidates: list[dict[str, Any]], max_selected: int) -> str:
    payload = json.dumps(candidates, indent=2, sort_keys=True)
    return f"""Prioritize candidate papers within one topic for Paper Radio.

Use only this topic and its embedded paper metadata. Do not compare against papers outside this topic. Do not browse
and do not inspect repository files.

Topic ID: {topic["topic_id"]}
Topic name: {topic["name"]}
Topic description: {topic["description"]}

Select at most {max_selected} source IDs from this topic to send to the next cheap full-paper science check.
Prefer papers that look likely to become priority_review or review_candidate after full-text inspection:
- concrete claim and real evaluation signal
- broad frontier LLM, agent, model-systems, safety, interpretability, inference, evaluation, or post-training value
- strong episode potential, surprise, tension, or unusually clear failure mode

Penalize papers that look narrow, domain-specific, incremental, survey-like, hype-heavy, or mainly useful as context.
Return every non-selected paper from this topic in rejected_source_ids.

Topic candidates:
{payload}
"""


def validate_cluster(cluster: dict[str, Any], source_ids: set[str]) -> None:
    assigned: list[str] = []
    for topic in cluster["topics"]:
        assigned.extend(str(source_id) for source_id in topic["source_ids"])
    assigned.extend(str(source_id) for source_id in cluster["unassigned_source_ids"])
    assigned_set = set(assigned)
    unknown = sorted(assigned_set - source_ids)
    missing = sorted(source_ids - assigned_set)
    duplicate_counts = {source_id: count for source_id, count in Counter(assigned).items() if count > 1}
    errors = []
    if unknown:
        errors.append(f"unknown source IDs: {', '.join(unknown)}")
    if missing:
        errors.append(f"missing source IDs: {', '.join(missing)}")
    if duplicate_counts:
        duplicates = ", ".join(f"{source_id} x{count}" for source_id, count in sorted(duplicate_counts.items()))
        errors.append(f"duplicate assignments: {duplicates}")
    if errors:
        raise ValueError("; ".join(errors))


def repair_missing_cluster_assignments(cluster: dict[str, Any], source_ids: set[str]) -> bool:
    assigned: list[str] = []
    for topic in cluster["topics"]:
        assigned.extend(str(source_id) for source_id in topic["source_ids"])
    assigned.extend(str(source_id) for source_id in cluster["unassigned_source_ids"])
    missing = sorted(source_ids - set(assigned))
    if not missing:
        return False
    repaired_topic = {
        "topic_id": "unassigned_or_omitted",
        "name": "Unassigned or Omitted",
        "description": "Candidates omitted by the clustering response; kept explicit so no papers disappear.",
        "source_ids": missing,
    }
    cluster["topics"].append(repaired_topic)
    existing_notes = str(cluster.get("notes", "")).strip()
    repair_note = f"Repaired omitted source IDs into unassigned_or_omitted: {', '.join(missing)}."
    cluster["notes"] = f"{existing_notes} {repair_note}".strip()
    return True


def validate_rank(topic: dict[str, Any], ranking: dict[str, Any], max_selected: int) -> None:
    topic_ids = {str(source_id) for source_id in topic["source_ids"]}
    selected = [str(source_id) for source_id in ranking["selected_source_ids"]]
    rejected = [str(source_id) for source_id in ranking["rejected_source_ids"]]
    assigned = selected + rejected
    assigned_set = set(assigned)
    errors = []
    if str(ranking["topic_id"]) != str(topic["topic_id"]):
        errors.append(f"topic_id mismatch: {ranking['topic_id']} != {topic['topic_id']}")
    if len(selected) > max_selected:
        errors.append(f"selected {len(selected)} papers, max is {max_selected}")
    unknown = sorted(assigned_set - topic_ids)
    missing = sorted(topic_ids - assigned_set)
    duplicate_counts = {source_id: count for source_id, count in Counter(assigned).items() if count > 1}
    if unknown:
        errors.append(f"unknown source IDs: {', '.join(unknown)}")
    if missing:
        errors.append(f"missing source IDs: {', '.join(missing)}")
    if duplicate_counts:
        duplicates = ", ".join(f"{source_id} x{count}" for source_id, count in sorted(duplicate_counts.items()))
        errors.append(f"duplicate assignments: {duplicates}")
    if errors:
        raise ValueError("; ".join(errors))


def repair_missing_rank_assignments(topic: dict[str, Any], ranking: dict[str, Any]) -> bool:
    topic_ids = {str(source_id) for source_id in topic["source_ids"]}
    selected = [str(source_id) for source_id in ranking["selected_source_ids"]]
    rejected = [str(source_id) for source_id in ranking["rejected_source_ids"]]
    missing = sorted(topic_ids - set(selected + rejected))
    if not missing:
        return False
    ranking["rejected_source_ids"] = [*rejected, *missing]
    existing_notes = str(ranking.get("selection_notes", "")).strip()
    repair_note = f"Repaired omitted source IDs into rejected_source_ids: {', '.join(missing)}."
    ranking["selection_notes"] = f"{existing_notes} {repair_note}".strip()
    return True


def topic_records(topic: dict[str, Any], candidates_by_id: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    return [candidates_by_id[str(source_id)] for source_id in topic["source_ids"]]


def aggregate(output_dir: Path, records: list[dict[str, Any]], max_selected_per_topic: int) -> dict[str, Any]:
    cluster = json.loads((output_dir / "cluster.json").read_text(encoding="utf-8"))
    source_ids = {str(record["source_id"]) for record in records}
    if repair_missing_cluster_assignments(cluster, source_ids):
        write_json(output_dir / "cluster.json", cluster)
    validate_cluster(cluster, source_ids)

    rankings: list[dict[str, Any]] = []
    selected_ids: list[str] = []
    for topic in cluster["topics"]:
        rank_path = output_dir / "rankings" / f"{topic['topic_id']}.json"
        ranking = json.loads(rank_path.read_text(encoding="utf-8"))
        if repair_missing_rank_assignments(topic, ranking):
            write_json(rank_path, ranking)
        validate_rank(topic, ranking, max_selected_per_topic)
        rankings.append(ranking)
        selected_ids.extend(str(source_id) for source_id in ranking["selected_source_ids"])

    selected_unique = sorted(set(selected_ids))
    records_by_id = {str(record["source_id"]): record for record in records}
    selected_records = [records_by_id[source_id] for source_id in selected_unique]
    selected_candidates_path = output_dir / "selected_candidates.jsonl"
    write_jsonl(selected_candidates_path, selected_records)
    duplicate_selected = {
        source_id: count for source_id, count in Counter(selected_ids).items() if count > 1
    }
    by_topic = []
    token_usage_by_call: dict[str, dict[str, int]] = {}
    cluster_usage = token_usage_from_log(output_dir / "logs" / "cluster.log")
    if cluster_usage is not None:
        token_usage_by_call["cluster"] = cluster_usage
    for topic in cluster["topics"]:
        ranking = next(item for item in rankings if item["topic_id"] == topic["topic_id"])
        usage = token_usage_from_log(output_dir / "logs" / f"rank-{topic['topic_id']}.log")
        if usage is not None:
            token_usage_by_call[f"rank:{topic['topic_id']}"] = usage
        by_topic.append(
            {
                "topic_id": topic["topic_id"],
                "name": topic["name"],
                "topic_size": len(topic["source_ids"]),
                "selected_count": len(ranking["selected_source_ids"]),
                "selected_source_ids": ranking["selected_source_ids"],
            }
        )
    token_usage_totals = {
        key: sum(usage.get(key, 0) for usage in token_usage_by_call.values())
        for key in sorted({key for usage in token_usage_by_call.values() for key in usage})
    }

    summary = {
        "candidate_count": len(records),
        "topic_count": len(cluster["topics"]),
        "unassigned_count": len(cluster["unassigned_source_ids"]),
        "max_selected_per_topic": max_selected_per_topic,
        "selected_count": len(selected_unique),
        "duplicate_selected": duplicate_selected,
        "selected_source_ids": selected_unique,
        "selected_candidates_path": selected_candidates_path.as_posix(),
        "token_usage_totals": token_usage_totals,
        "token_usage_by_call": token_usage_by_call,
        "topics": by_topic,
    }
    write_json(output_dir / "summary.json", summary)
    return summary


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=DEFAULT_INPUT)
    parser.add_argument("--output-dir", default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--model", default="gpt-5.5")
    parser.add_argument("--reasoning-effort", default="high")
    parser.add_argument("--max-selected-per-topic", type=int, default=10)
    parser.add_argument("--abstract-chars", type=int, default=700)
    parser.add_argument("--call-timeout-seconds", type=float, default=900)
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--cluster-only", action="store_true")
    parser.add_argument("--rank-only", action="store_true")
    parser.add_argument("--aggregate-only", action="store_true")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    root = Path.cwd()
    output_dir = root / args.output_dir
    records = read_jsonl(root / args.input)
    candidates = [compact_candidate(record, abstract_chars=args.abstract_chars) for record in records]
    candidates_by_id = {str(candidate["source_id"]): candidate for candidate in candidates}

    write_json(output_dir / "cluster.schema.json", CLUSTER_SCHEMA)
    write_json(output_dir / "rank.schema.json", RANK_SCHEMA)

    if not args.aggregate_only and not args.rank_only:
        print(f"clustering {len(candidates)} candidates", flush=True)
        run_codex_json(
            prompt=cluster_prompt(candidates),
            schema_path=output_dir / "cluster.schema.json",
            output_path=output_dir / "cluster.json",
            log_path=output_dir / "logs" / "cluster.log",
            model=args.model,
            reasoning_effort=args.reasoning_effort,
            cwd=root,
            overwrite=args.overwrite,
            call_timeout_seconds=args.call_timeout_seconds,
        )

    if not args.aggregate_only and not args.cluster_only:
        cluster = json.loads((output_dir / "cluster.json").read_text(encoding="utf-8"))
        if repair_missing_cluster_assignments(cluster, {str(candidate["source_id"]) for candidate in candidates}):
            write_json(output_dir / "cluster.json", cluster)
        validate_cluster(cluster, {str(candidate["source_id"]) for candidate in candidates})
        for index, topic in enumerate(cluster["topics"], start=1):
            print(f"[{index}/{len(cluster['topics'])}] ranking {topic['topic_id']}", flush=True)
            run_codex_json(
                prompt=rank_prompt(topic, topic_records(topic, candidates_by_id), args.max_selected_per_topic),
                schema_path=output_dir / "rank.schema.json",
                output_path=output_dir / "rankings" / f"{topic['topic_id']}.json",
                log_path=output_dir / "logs" / f"rank-{topic['topic_id']}.log",
                model=args.model,
                reasoning_effort=args.reasoning_effort,
                cwd=root,
                overwrite=args.overwrite,
                call_timeout_seconds=args.call_timeout_seconds,
            )

    summary = aggregate(output_dir, records, args.max_selected_per_topic)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
