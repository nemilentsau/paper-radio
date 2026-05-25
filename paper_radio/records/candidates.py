import json
from collections.abc import Collection, Mapping, Sequence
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


def _render_candidate_markdown(
    source: str,
    run_date: str,
    candidates: list[dict[str, Any]],
    metadata_lines_by_paper_id: Mapping[str, Sequence[str]] | None = None,
    batch_metadata_lines: Sequence[str] | None = None,
) -> str:
    lines = [
        f"# {source} Candidates For {run_date}",
        "",
    ]
    if batch_metadata_lines:
        lines.extend([*batch_metadata_lines, ""])
    for candidate in candidates:
        affiliations = ", ".join(candidate.get("author_affiliations", []))
        trusted_orgs = ", ".join(candidate.get("trusted_orgs", []))
        metadata_lines = list((metadata_lines_by_paper_id or {}).get(str(candidate["paper_id"]), ()))
        lines.extend(
            [
                f"## {candidate['paper_id']}: {candidate['title']}",
                "",
                f"- Categories: {', '.join(candidate['categories'])}",
                f"- Authors: {', '.join(candidate['authors'])}",
                f"- Author affiliations: {affiliations or 'unknown'}",
                f"- Trusted org matches: {trusted_orgs or 'none'}",
                *metadata_lines,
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
    metadata_lines_by_paper_id: Mapping[str, Sequence[str]] | None = None,
    batch_metadata_lines: Sequence[str] | None = None,
    processed_paper_ids: Collection[str] | None = None,
    filter_processed: bool = True,
) -> CandidatePaths:
    output_dir = root / "data" / "candidates" / run_date
    json_path = output_dir / f"{source}.json"
    markdown_path = output_dir / f"{source}.md"
    filtered_papers = (
        filter_previously_processed_papers(root, papers, processed_paper_ids=processed_paper_ids)
        if filter_processed
        else list(papers)
    )
    candidates = [
        _candidate_record(paper, (metadata_by_paper_id or {}).get(paper.paper_id))
        for paper in filtered_papers
    ]
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(candidates, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    markdown_path.write_text(
        _render_candidate_markdown(source, run_date, candidates, metadata_lines_by_paper_id, batch_metadata_lines),
        encoding="utf-8",
    )
    return CandidatePaths(json_path=json_path, markdown_path=markdown_path)
