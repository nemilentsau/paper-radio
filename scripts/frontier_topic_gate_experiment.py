#!/usr/bin/env python3
"""Experiment with list-page frontier discovery plus a cheap topic gate."""

import argparse
import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen

ARXIV_LIST_URL = "https://arxiv.org/list/{category}/recent?show={show}"
DEFAULT_FRONTIER_CATEGORIES = ("cs.CL", "cs.LG", "cs.AI")
USER_AGENT = "paper-radio/0.1 (mailto:local@example.invalid)"

TITLE_PATTERNS = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bL\.?L\.?M\.?s?\b",
        r"\blarge language models?\b",
        r"\blanguage models?\b",
        r"\bfoundation models?\b",
        r"\bVLMs?\b",
        r"\bvision[- ]language\b",
        r"\bmultimodal\b",
        r"\bagentic\b",
        r"\bagents?\b",
        r"\bAI agents?\b",
        r"\bLLM agents?\b",
        r"\bmulti[- ]agent\b",
        r"\bassistants?\b",
        r"\bdeep research\b",
        r"\blanguage understanding\b",
        r"\btool[- ]use\b",
        r"\btool use\b",
        r"\bfunction calling\b",
        r"\bRAG\b",
        r"\bretrieval[- ]augmented\b",
        r"\bprompt(?:ing|s)?\b",
        r"\bchain[- ]of[- ]thought\b",
        r"\bCoT\b",
        r"\breasoning\b",
        r"\balignment\b",
        r"\bRLHF\b",
        r"\bDPO\b",
        r"\bpreference optimization\b",
        r"\bpost[- ]training\b",
        r"\binstruction[- ]tuning\b",
        r"\binstruction following\b",
        r"\bchatbots?\b",
    )
)


@dataclass
class ListEntry:
    source_id: str
    title: str = ""
    comments: str = ""
    subjects: str = ""
    list_categories: set[str] = field(default_factory=set)

    def merge(self, other: "ListEntry") -> None:
        if not self.title:
            self.title = other.title
        if not self.comments:
            self.comments = other.comments
        if not self.subjects:
            self.subjects = other.subjects
        self.list_categories.update(other.list_categories)

    def to_record(self) -> dict[str, object]:
        return {
            "source_id": self.source_id,
            "paper_id": f"arxiv-{self.source_id}",
            "title": self.title,
            "comments": self.comments,
            "subjects": self.subjects,
            "list_categories": sorted(self.list_categories),
        }


def arxiv_date_heading(target_date: str) -> str:
    parsed = date.fromisoformat(target_date)
    return f"{parsed:%a}, {parsed.day} {parsed:%b %Y}"


def _class_attr(attrs: list[tuple[str, str | None]]) -> str:
    attrs_by_name = dict(attrs)
    return attrs_by_name.get("class") or ""


def _href_attr(attrs: list[tuple[str, str | None]]) -> str:
    attrs_by_name = dict(attrs)
    return attrs_by_name.get("href") or ""


class ArxivListEntryParser(HTMLParser):
    def __init__(self, target_date: str, category: str) -> None:
        super().__init__()
        self.target_heading = arxiv_date_heading(target_date)
        self.category = category
        self.in_heading = False
        self.heading_text_parts: list[str] = []
        self.in_target_section = False
        self.current_id: str | None = None
        self.current_fields: dict[str, str] = {}
        self.current_field: str | None = None
        self.current_field_parts: list[str] = []
        self.entries: list[ListEntry] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "h3":
            self.in_heading = True
            self.heading_text_parts = []
            self.in_target_section = False
            return

        if not self.in_target_section:
            return

        if tag == "dt":
            self.current_id = None
            self.current_fields = {}
            return

        if tag == "a" and self.current_id is None:
            href = _href_attr(attrs)
            if href.startswith("/abs/"):
                self.current_id = href.removeprefix("/abs/").split("v", 1)[0]
            return

        if tag != "div":
            return

        classes = set(_class_attr(attrs).split())
        if "list-title" in classes:
            self.current_field = "title"
        elif "list-comments" in classes:
            self.current_field = "comments"
        elif "list-subjects" in classes:
            self.current_field = "subjects"
        else:
            return
        self.current_field_parts = []

    def handle_data(self, data: str) -> None:
        if self.in_heading:
            self.heading_text_parts.append(data)
        if self.current_field is not None:
            self.current_field_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "h3" and self.in_heading:
            heading_text = " ".join("".join(self.heading_text_parts).split())
            self.in_target_section = heading_text.startswith(self.target_heading)
            self.in_heading = False
            return

        if tag == "div" and self.current_field is not None:
            text = " ".join("".join(self.current_field_parts).split())
            text = re.sub(r"^(Title|Comments|Subjects):\s*", "", text)
            self.current_fields[self.current_field] = text
            self.current_field = None
            self.current_field_parts = []
            return

        if tag == "dd" and self.current_id is not None:
            self.entries.append(
                ListEntry(
                    source_id=self.current_id,
                    title=self.current_fields.get("title", ""),
                    comments=self.current_fields.get("comments", ""),
                    subjects=self.current_fields.get("subjects", ""),
                    list_categories={self.category},
                )
            )
            self.current_id = None
            self.current_fields = {}


def fetch_category_entries(
    category: str,
    target_date: str,
    *,
    show: int,
    timeout_seconds: float,
) -> list[ListEntry]:
    if show <= 0:
        raise ValueError("show must be positive")
    if timeout_seconds <= 0:
        raise ValueError("timeout_seconds must be positive")

    url = ARXIV_LIST_URL.format(category=category, show=show)
    request = Request(url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=timeout_seconds) as response:
        html = response.read().decode("utf-8")

    parser = ArxivListEntryParser(target_date, category)
    parser.feed(html)
    return parser.entries


def deterministic_topic_matches(entry: ListEntry) -> list[str]:
    haystack = "\n".join((entry.title, entry.comments, entry.subjects))
    return [pattern.pattern for pattern in TITLE_PATTERNS if pattern.search(haystack)]


def merge_entries(category_entries: dict[str, list[ListEntry]]) -> list[ListEntry]:
    merged: dict[str, ListEntry] = {}
    for entries in category_entries.values():
        for entry in entries:
            existing = merged.get(entry.source_id)
            if existing is None:
                merged[entry.source_id] = entry
            else:
                existing.merge(entry)
    return sorted(merged.values(), key=lambda entry: entry.source_id, reverse=True)


def write_jsonl(path: Path, records: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(record, sort_keys=True) for record in records) + "\n", encoding="utf-8")


def write_llm_negative_prompt(path: Path, records: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(records, indent=2, sort_keys=True)
    path.write_text(
        "\n".join(
            (
                "Review these deterministic-negative arXiv titles for frontier LLM/agent relevance.",
                "",
                "Keep only papers plausibly about large language models, AI agents, tool use, RAG, alignment,",
                "post-training, inference, evaluation, multimodal foundation models, or adjacent frontier AI.",
                "Reject clearly unrelated ML, optimization, robotics, vision-only, or domain application papers.",
                "Use the title, comments, subjects, and listed categories only. Keep uncertain papers.",
                "",
                "Return JSON with:",
                '{"rescued_source_ids": ["2605.xxxxx"], "notes": "brief rationale"}',
                "",
                payload,
                "",
            )
        ),
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default="2026-05-26", help="arXiv list date as YYYY-MM-DD")
    parser.add_argument("--category", action="append", dest="categories", help="Repeat to override frontier categories")
    parser.add_argument("--show", type=int, default=1000, help="Number of recent list entries to request per category")
    parser.add_argument("--timeout-seconds", type=float, default=90.0, help="HTTP socket timeout")
    parser.add_argument(
        "--output-dir",
        default="data/triage/topic_gate_experiments",
        help="Directory for generated experiment outputs",
    )
    parser.add_argument(
        "--llm-negative-limit",
        type=int,
        default=0,
        help="Optional limit for the generated negative-title prompt; 0 means all negatives",
    )
    args = parser.parse_args()

    categories = tuple(args.categories or DEFAULT_FRONTIER_CATEGORIES)
    category_entries: dict[str, list[ListEntry]] = {}
    for category in categories:
        entries = fetch_category_entries(
            category,
            args.date,
            show=args.show,
            timeout_seconds=args.timeout_seconds,
        )
        category_entries[category] = entries

    merged_entries = merge_entries(category_entries)
    deterministic_positive_records: list[dict[str, object]] = []
    deterministic_negative_records: list[dict[str, object]] = []
    match_counts: dict[str, int] = defaultdict(int)

    for entry in merged_entries:
        record = entry.to_record()
        matches = deterministic_topic_matches(entry)
        record["deterministic_matches"] = matches
        if matches:
            deterministic_positive_records.append(record)
            for match in matches:
                match_counts[match] += 1
        else:
            deterministic_negative_records.append(record)

    output_dir = Path(args.output_dir)
    run_stem = f"{args.date}_frontier_topic_gate"
    summary_path = output_dir / f"{run_stem}.summary.json"
    positives_path = output_dir / f"{run_stem}.deterministic_positives.jsonl"
    negatives_path = output_dir / f"{run_stem}.deterministic_negatives_for_llm.jsonl"
    prompt_path = output_dir / f"{run_stem}.negative_title_review_prompt.md"

    negative_prompt_records = deterministic_negative_records
    if args.llm_negative_limit > 0:
        negative_prompt_records = negative_prompt_records[: args.llm_negative_limit]

    summary = {
        "date": args.date,
        "categories": list(categories),
        "per_category_counts": {category: len(entries) for category, entries in category_entries.items()},
        "deduped_universe_count": len(merged_entries),
        "deterministic_positive_count": len(deterministic_positive_records),
        "deterministic_negative_count": len(deterministic_negative_records),
        "llm_negative_prompt_count": len(negative_prompt_records),
        "match_counts": dict(sorted(match_counts.items(), key=lambda item: (-item[1], item[0]))),
        "outputs": {
            "summary": summary_path.as_posix(),
            "deterministic_positives": positives_path.as_posix(),
            "deterministic_negatives_for_llm": negatives_path.as_posix(),
            "negative_title_review_prompt": prompt_path.as_posix(),
        },
    }

    output_dir.mkdir(parents=True, exist_ok=True)
    summary_path.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    write_jsonl(positives_path, deterministic_positive_records)
    write_jsonl(negatives_path, deterministic_negative_records)
    write_llm_negative_prompt(prompt_path, negative_prompt_records)
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
