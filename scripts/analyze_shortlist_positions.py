#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import Counter
from pathlib import Path
from typing import Any

DEFAULT_CANDIDATES = Path("data/candidates/2026-05-25/arxiv.json")
DEFAULT_SHORTLIST = Path("data/triage/shortlists/2026-05-25/arxiv.json")


def read_json(path: Path) -> Any:
    with path.open(encoding="utf-8") as handle:
        return json.load(handle)


def require_mapping(value: Any, *, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise SystemExit(f"{label} must be a JSON object")
    return value


def require_list(value: Any, *, label: str) -> list[Any]:
    if not isinstance(value, list):
        raise SystemExit(f"{label} must be a JSON array")
    return value


def require_paper_id(value: Any, *, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise SystemExit(f"{label} must contain a non-empty paper_id string")
    return value


def percentile(position: int, total: int) -> float:
    return position / total


def decile(position: int, total: int) -> int:
    return min(10, max(1, math.ceil(percentile(position, total) * 10)))


def pearson_correlation(xs: list[float], ys: list[float]) -> float | None:
    if len(xs) != len(ys) or len(xs) < 2:
        return None
    x_mean = statistics.fmean(xs)
    y_mean = statistics.fmean(ys)
    x_deltas = [x - x_mean for x in xs]
    y_deltas = [y - y_mean for y in ys]
    denominator = math.sqrt(sum(delta * delta for delta in x_deltas) * sum(delta * delta for delta in y_deltas))
    if denominator == 0:
        return None
    return sum(x_delta * y_delta for x_delta, y_delta in zip(x_deltas, y_deltas, strict=True)) / denominator


def format_percent(value: float) -> str:
    return f"{value * 100:5.1f}%"


def truncate(value: str, width: int) -> str:
    if len(value) <= width:
        return value
    return value[: width - 1] + "..."


def build_candidate_index(candidates: list[Any]) -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}
    duplicates: list[str] = []
    for zero_index, raw_candidate in enumerate(candidates):
        candidate = require_mapping(raw_candidate, label=f"candidates[{zero_index}]")
        paper_id = require_paper_id(candidate.get("paper_id"), label=f"candidates[{zero_index}]")
        if paper_id in index:
            duplicates.append(paper_id)
            continue
        index[paper_id] = {
            "position": zero_index + 1,
            "title": str(candidate.get("title") or ""),
            "categories": candidate.get("categories") if isinstance(candidate.get("categories"), list) else [],
        }
    if duplicates:
        duplicate_list = ", ".join(sorted(set(duplicates)))
        raise SystemExit(f"Candidate file contains duplicate paper_id values: {duplicate_list}")
    return index


def selected_papers(shortlist: dict[str, Any]) -> list[dict[str, Any]]:
    selected = require_list(shortlist.get("selected_papers"), label="shortlist.selected_papers")
    records: list[dict[str, Any]] = []
    for index, raw_selected in enumerate(selected):
        selected_record = require_mapping(raw_selected, label=f"selected_papers[{index}]")
        paper_id = require_paper_id(selected_record.get("paper_id"), label=f"selected_papers[{index}]")
        records.append(
            {
                "shortlist_rank": index + 1,
                "paper_id": paper_id,
                "title": str(selected_record.get("title") or ""),
            }
        )
    return records


def print_table(rows: list[dict[str, Any]], total_candidates: int) -> None:
    print("Shortlisted paper positions in candidate order")
    print()
    print("rank  candidate_pos  percentile  decile  paper_id          title")
    print("----  -------------  ----------  ------  ----------------  -----")
    for row in rows:
        position = int(row["candidate_position"])
        print(
            f"{int(row['shortlist_rank']):>4}  "
            f"{position:>13}  "
            f"{format_percent(percentile(position, total_candidates)):>10}  "
            f"{decile(position, total_candidates):>6}  "
            f"{row['paper_id']:<16}  "
            f"{truncate(str(row['title']), 78)}"
        )


def print_summary(rows: list[dict[str, Any]], total_candidates: int) -> None:
    positions = [int(row["candidate_position"]) for row in rows]
    deciles = Counter(decile(position, total_candidates) for position in positions)
    top_half = sum(position <= total_candidates / 2 for position in positions)
    top_quartile = sum(position <= total_candidates / 4 for position in positions)
    top_decile = sum(position <= total_candidates / 10 for position in positions)
    shortlist_ranks = [float(row["shortlist_rank"]) for row in rows]
    candidate_positions = [float(row["candidate_position"]) for row in rows]
    correlation = pearson_correlation(shortlist_ranks, candidate_positions)

    print()
    print("Summary")
    print(f"- candidates: {total_candidates}")
    print(f"- shortlisted: {len(rows)}")
    print(
        "- selected position min/median/mean/max: "
        f"{min(positions)} / {statistics.median(positions):.1f} / "
        f"{statistics.fmean(positions):.1f} / {max(positions)}"
    )
    print(
        "- selected percentile min/median/mean/max: "
        f"{format_percent(min(positions) / total_candidates)} / "
        f"{format_percent(statistics.median(positions) / total_candidates)} / "
        f"{format_percent(statistics.fmean(positions) / total_candidates)} / "
        f"{format_percent(max(positions) / total_candidates)}"
    )
    print(f"- selected from first decile/quartile/half: {top_decile} / {top_quartile} / {top_half}")
    print("- decile histogram: " + ", ".join(f"D{bucket}={deciles.get(bucket, 0)}" for bucket in range(1, 11)))
    if correlation is None:
        print("- shortlist-rank vs candidate-position correlation: n/a")
    else:
        print(f"- shortlist-rank vs candidate-position correlation: {correlation:.3f}")


def analyze(candidates_path: Path, shortlist_path: Path) -> int:
    candidates = require_list(read_json(candidates_path), label=str(candidates_path))
    shortlist = require_mapping(read_json(shortlist_path), label=str(shortlist_path))
    candidate_index = build_candidate_index(candidates)
    rows: list[dict[str, Any]] = []
    missing: list[str] = []

    for selected in selected_papers(shortlist):
        candidate = candidate_index.get(str(selected["paper_id"]))
        if candidate is None:
            missing.append(str(selected["paper_id"]))
            continue
        rows.append(
            {
                **selected,
                "candidate_position": candidate["position"],
                "title": selected["title"] or candidate["title"],
            }
        )

    if missing:
        print("Missing shortlisted IDs from candidate file:")
        for paper_id in missing:
            print(f"- {paper_id}")
        return 1

    print_table(rows, len(candidates))
    print_summary(rows, len(candidates))
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Report where shortlisted papers appeared in the original candidate ordering."
    )
    parser.add_argument("--candidates", type=Path, default=DEFAULT_CANDIDATES, help=f"default: {DEFAULT_CANDIDATES}")
    parser.add_argument("--shortlist", type=Path, default=DEFAULT_SHORTLIST, help=f"default: {DEFAULT_SHORTLIST}")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    return analyze(args.candidates, args.shortlist)


if __name__ == "__main__":
    raise SystemExit(main())
