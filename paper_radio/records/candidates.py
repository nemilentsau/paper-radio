import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from paper_radio.records.deduplication import filter_previously_processed_papers
from paper_radio.records.papers import PaperRecord


@dataclass(frozen=True)
class CandidatePaths:
    json_path: Path
    markdown_path: Path


def _candidate_record(paper: PaperRecord, metadata: Mapping[str, Any] | None = None) -> dict[str, Any]:
    data = paper.to_dict()
    data["candidate_score"] = None
    data["decision"] = "untriaged"
    if metadata:
        data.update(metadata)
    return data


def _render_candidate_markdown(source: str, run_date: str, candidates: list[dict[str, Any]]) -> str:
    lines = [
        f"# {source} Candidates For {run_date}",
        "",
    ]
    for candidate in candidates:
        affiliations = ", ".join(candidate.get("author_affiliations", []))
        trusted_orgs = ", ".join(candidate.get("trusted_orgs", []))
        applied_presets = ", ".join(candidate.get("applied_domain_presets", []))
        applied_labels = ", ".join(candidate.get("applied_domain_labels", [])) or str(
            candidate.get("applied_domain_label", "")
        )
        selection_policy = str(candidate.get("applied_domain_selection_policy", ""))
        source_query_categories = ", ".join(candidate.get("source_query_categories", []))
        source_query_domain_categories = ", ".join(candidate.get("source_query_domain_categories", []))
        source_query_ai_categories = ", ".join(candidate.get("source_query_ai_categories", []))
        lines.extend(
            [
                f"## {candidate['paper_id']}: {candidate['title']}",
                "",
                f"- Categories: {', '.join(candidate['categories'])}",
                f"- Authors: {', '.join(candidate['authors'])}",
                f"- Author affiliations: {affiliations or 'unknown'}",
                f"- Trusted org matches: {trusted_orgs or 'none'}",
                *(
                    [
                        f"- Applied query presets: {applied_presets or candidate.get('applied_domain', '')}",
                        f"- Applied query labels: {applied_labels}",
                        f"- Applied selection policy: {selection_policy}",
                        f"- Source domain categories: {source_query_domain_categories}",
                        f"- Source AI/ML categories: {source_query_ai_categories}",
                        f"- Source query categories: {source_query_categories}",
                    ]
                    if applied_presets
                    else []
                ),
                f"- Abstract URL: {candidate['abs_url']}",
                f"- PDF URL: {candidate['pdf_url']}",
                "",
                str(candidate["abstract"]),
                "",
            ]
        )
    return "\n".join(lines)


def write_candidate_batch(
    root: Path,
    run_date: str,
    source: str,
    papers: list[PaperRecord],
    metadata_by_paper_id: Mapping[str, Mapping[str, Any]] | None = None,
) -> CandidatePaths:
    output_dir = root / "data" / "candidates" / run_date
    json_path = output_dir / f"{source}.json"
    markdown_path = output_dir / f"{source}.md"
    filtered_papers = filter_previously_processed_papers(root, papers)
    candidates = [
        _candidate_record(paper, (metadata_by_paper_id or {}).get(paper.paper_id))
        for paper in filtered_papers
    ]
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(candidates, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    markdown_path.write_text(_render_candidate_markdown(source, run_date, candidates), encoding="utf-8")
    return CandidatePaths(json_path=json_path, markdown_path=markdown_path)
