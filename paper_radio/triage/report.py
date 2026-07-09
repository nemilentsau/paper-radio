import json
from collections.abc import Callable
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from paper_radio.core.io import read_json
from paper_radio.discovery.hf_daily import HFDailyEntry, fetch_hf_daily

LOW_RESEARCH_SCORE = 5.0
HF_LOOKAHEAD_DAYS = 3


def _date_range(since: str, until: str) -> list[str]:
    start = date.fromisoformat(since)
    end = date.fromisoformat(until)
    if end < start:
        raise ValueError("until must not be before since")
    return [
        (start + timedelta(days=offset)).isoformat()
        for offset in range((end - start).days + 1)
    ]


def _shortlisted_ids(root: Path, run_date: str, source: str) -> list[str] | None:
    path = root / "data" / "triage" / "shortlists" / run_date / f"{source}.json"
    if not path.exists():
        return None
    record = read_json(path)
    if not isinstance(record, dict) or not isinstance(record.get("selected_papers"), list):
        return None
    selected_papers = record["selected_papers"]
    return list(
        dict.fromkeys(
            str(paper["paper_id"])
            for paper in selected_papers
            if isinstance(paper, dict) and paper.get("paper_id")
        )
    )


def _candidate_base_date(candidate: dict[str, Any], run_date: str) -> str:
    submitted_date = str(candidate.get("candidate_submitted_date") or "")
    try:
        date.fromisoformat(submitted_date)
    except ValueError:
        return run_date
    return submitted_date


def _hf_match_dates(
    root: Path,
    base_dates: set[str],
    fetch_hf: Callable[[Path, str], dict[str, HFDailyEntry]],
) -> tuple[dict[str, str], bool]:
    check_dates: set[str] = set()
    for base in base_dates:
        start = date.fromisoformat(base)
        for offset in range(HF_LOOKAHEAD_DAYS + 1):
            check_dates.add((start + timedelta(days=offset)).isoformat())

    matched_dates: dict[str, str] = {}
    failed = False
    for check_date in sorted(check_dates):
        try:
            source_ids = fetch_hf(root, check_date)
        except Exception:  # noqa: BLE001 - the report records this optional-source gap
            failed = True
            continue
        for source_id in source_ids:
            matched_dates.setdefault(source_id, check_date)
    if failed:
        return {}, True
    return matched_dates, False


def _recall_group(
    members: list[dict[str, Any]],
    shortlisted: set[str] | None,
    signal_label: Callable[[dict[str, Any]], str],
) -> dict[str, Any]:
    if shortlisted is None:
        return {"total": len(members), "shortlisted": 0, "missed": []}
    hits = [candidate for candidate in members if str(candidate.get("paper_id")) in shortlisted]
    missed = [
        {
            "paper_id": str(candidate.get("paper_id")),
            "title": str(candidate.get("title", "")),
            "signals": [signal_label(candidate)],
        }
        for candidate in members
        if str(candidate.get("paper_id")) not in shortlisted
    ]
    return {"total": len(members), "shortlisted": len(hits), "missed": missed}


def _read_candidates(candidate_path: Path) -> list[dict[str, Any]]:
    loaded = read_json(candidate_path)
    if not isinstance(loaded, list):
        return []
    return [candidate for candidate in loaded if isinstance(candidate, dict)]


def _collect_review_precision(
    root: Path,
    paper_ids: list[str],
    research_scores: list[float],
    podcast_scores: list[float],
    verdicts: dict[str, int],
) -> int:
    reviewed = 0
    for paper_id in paper_ids:
        review_path = root / "data" / "reviews" / f"{paper_id}.json"
        if not review_path.exists():
            continue
        review = read_json(review_path)
        if not isinstance(review, dict):
            continue
        reviewed += 1
        research_score = review.get("research_score")
        if not isinstance(research_score, bool) and isinstance(research_score, int | float):
            research_scores.append(float(research_score))
        podcast_score = review.get("podcast_score")
        if not isinstance(podcast_score, bool) and isinstance(podcast_score, int | float):
            podcast_scores.append(float(podcast_score))
        verdict = str(review.get("verdict") or "").casefold().strip()
        if verdict:
            verdicts[verdict] = verdicts.get(verdict, 0) + 1
    return reviewed


def build_triage_report(
    root: Path,
    since: str,
    until: str,
    source: str = "arxiv",
    *,
    fetch_hf: Callable[[Path, str], dict[str, HFDailyEntry]] = fetch_hf_daily,
) -> dict[str, Any]:
    days: list[dict[str, Any]] = []
    gap_dates: list[str] = []
    research_scores: list[float] = []
    podcast_scores: list[float] = []
    verdicts: dict[str, int] = {}
    reviewed = 0

    for run_date in _date_range(since, until):
        candidate_path = root / "data" / "candidates" / run_date / f"{source}.json"
        if not candidate_path.exists():
            gap_dates.append(run_date)
            continue
        candidates = _read_candidates(candidate_path)
        gaps: list[str] = []

        evidence_path = root / "data" / "triage" / "evidence" / run_date / f"{source}.json"
        if not evidence_path.exists():
            gaps.append("no evidence record")

        shortlisted_list = _shortlisted_ids(root, run_date, source)
        if shortlisted_list is None:
            gaps.append("no shortlist")
        shortlisted = set(shortlisted_list) if shortlisted_list is not None else None

        base_dates = {_candidate_base_date(candidate, run_date) for candidate in candidates}
        hf_match_dates, hf_failed = _hf_match_dates(root, base_dates, fetch_hf)
        if hf_failed:
            gaps.append("hf fetch failed")

        trusted = [candidate for candidate in candidates if candidate.get("trusted_orgs")]
        venue = [candidate for candidate in candidates if candidate.get("venue_acceptance")]
        hf_members = [
            candidate
            for candidate in candidates
            if str(candidate.get("source_id")) in hf_match_dates
        ]

        enriched_by_source: dict[str, int] = {}
        for candidate in candidates:
            affiliation_source = str(candidate.get("affiliation_source") or "none")
            enriched_by_source[affiliation_source] = enriched_by_source.get(affiliation_source, 0) + 1

        days.append(
            {
                "run_date": run_date,
                "candidates": len(candidates),
                "enriched_by_source": enriched_by_source,
                "shortlisted": len(shortlisted) if shortlisted is not None else 0,
                "gaps": gaps,
                "recall": {
                    "trusted_org": _recall_group(
                        trusted,
                        shortlisted,
                        lambda candidate: "trusted_org:"
                        + ",".join(str(org) for org in candidate.get("trusted_orgs", [])),
                    ),
                    "venue_accepted": _recall_group(
                        venue,
                        shortlisted,
                        lambda candidate: f"venue:{candidate.get('venue_acceptance', '')}",
                    ),
                    "hf_daily": _recall_group(
                        hf_members,
                        shortlisted,
                        lambda candidate, match_dates=hf_match_dates: "hf_daily:"
                        + match_dates[str(candidate.get("source_id"))],
                    ),
                },
            }
        )

        reviewed += _collect_review_precision(
            root,
            shortlisted_list or [],
            research_scores,
            podcast_scores,
            verdicts,
        )

    return {
        "since": since,
        "until": until,
        "source": source,
        "days": days,
        "gap_dates": gap_dates,
        "precision": {
            "reviewed": reviewed,
            "research_scores": research_scores,
            "podcast_scores": podcast_scores,
            "low_research_reviews": sum(
                1 for score in research_scores if score < LOW_RESEARCH_SCORE
            ),
            "verdicts": verdicts,
        },
    }


def render_triage_report_markdown(report: dict[str, Any]) -> str:
    lines = [
        f"# Triage Report {report['since']} to {report['until']} ({report['source']})",
        "",
    ]
    gap_dates = report["gap_dates"]
    if gap_dates:
        lines.extend([f"Dates with no candidate batch: {', '.join(gap_dates)}", ""])
    for day in report["days"]:
        lines.extend(
            [
                f"## {day['run_date']}",
                "",
                f"- Candidates: {day['candidates']}",
                f"- Shortlisted: {day['shortlisted']}",
                f"- Enrichment sources: {json.dumps(day['enriched_by_source'], sort_keys=True)}",
            ]
        )
        if day["gaps"]:
            lines.append(f"- Gaps: {', '.join(day['gaps'])}")
        for group_name, group in day["recall"].items():
            lines.append(
                f"- Recall {group_name}: {group['shortlisted']}/{group['total']} shortlisted"
            )
            for missed in group["missed"]:
                lines.append(
                    f"  - missed {missed['paper_id']}: {missed['title']} "
                    f"[{'; '.join(missed['signals'])}]"
                )
        lines.append("")
    precision = report["precision"]
    lines.extend(
        [
            "## Precision (shortlisted papers with completed reviews)",
            "",
            f"- Reviewed: {precision['reviewed']}",
            f"- Low research-score reviews (< {LOW_RESEARCH_SCORE}): "
            f"{precision['low_research_reviews']}",
            f"- Research scores: {precision['research_scores']}",
            f"- Podcast scores: {precision['podcast_scores']}",
            f"- Verdicts: {json.dumps(precision['verdicts'], sort_keys=True)}",
            "",
        ]
    )
    return "\n".join(lines)


def write_triage_report(root: Path, report: dict[str, Any]) -> Path:
    filename = f"{report['since']}__{report['until']}__{report['source']}.md"
    path = root / "data" / "triage" / "reports" / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render_triage_report_markdown(report), encoding="utf-8")
    return path
