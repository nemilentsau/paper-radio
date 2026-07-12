import json
import os
import tempfile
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
    universe_path: Path | None = None


def _candidate_record(paper: PaperRecord, metadata: Mapping[str, Any] | None = None) -> dict[str, Any]:
    data = paper.to_dict()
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


def _render_candidate_contents(
    root: Path,
    run_date: str,
    source: str,
    papers: list[PaperRecord],
    metadata_by_paper_id: Mapping[str, Mapping[str, Any]] | None,
    metadata_lines_by_paper_id: Mapping[str, Sequence[str]] | None,
    batch_metadata_lines: Sequence[str] | None,
    processed_paper_ids: Collection[str] | None,
    filter_processed: bool,
) -> tuple[bytes, bytes]:
    filtered_papers = (
        filter_previously_processed_papers(root, papers, processed_paper_ids=processed_paper_ids)
        if filter_processed
        else list(papers)
    )
    candidates = [
        _candidate_record(paper, (metadata_by_paper_id or {}).get(paper.paper_id))
        for paper in filtered_papers
    ]
    json_contents = (json.dumps(candidates, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    markdown_contents = _render_candidate_markdown(
        source,
        run_date,
        candidates,
        metadata_lines_by_paper_id,
        batch_metadata_lines,
    ).encode("utf-8")
    return json_contents, markdown_contents


def _stage_bytes(destination: Path, contents: bytes) -> Path:
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        dir=destination.parent,
        prefix=f".{destination.name}.",
        suffix=".tmp",
    )
    os.close(descriptor)
    temporary_path = Path(temporary_name)
    try:
        with temporary_path.open("wb") as handle:
            handle.write(contents)
            handle.flush()
            os.fsync(handle.fileno())
        return temporary_path
    except Exception:
        temporary_path.unlink(missing_ok=True)
        raise


def _reserve_backup_path(destination: Path) -> Path:
    descriptor, backup_name = tempfile.mkstemp(
        dir=destination.parent,
        prefix=f".{destination.name}.",
        suffix=".bak",
    )
    os.close(descriptor)
    backup_path = Path(backup_name)
    backup_path.unlink()
    return backup_path


def _write_files_transactionally(contents_by_path: Mapping[Path, bytes]) -> None:
    destinations = sorted(contents_by_path, key=lambda path: path.as_posix())
    staged: dict[Path, Path] = {}
    backups: dict[Path, Path] = {}
    moved_to_backup: list[Path] = []
    published: list[Path] = []
    cleanup_backups = True
    try:
        for destination in destinations:
            staged[destination] = _stage_bytes(destination, contents_by_path[destination])
        for destination in destinations:
            if destination.exists():
                backups[destination] = _reserve_backup_path(destination)
        try:
            for destination, backup_path in backups.items():
                os.replace(destination, backup_path)
                moved_to_backup.append(destination)
            for destination in destinations:
                os.replace(staged[destination], destination)
                published.append(destination)
        except Exception as publication_error:
            rollback_errors: list[Exception] = []
            for destination in published:
                if destination not in backups:
                    try:
                        destination.unlink(missing_ok=True)
                    except Exception as error:
                        rollback_errors.append(error)
            for destination in reversed(moved_to_backup):
                try:
                    os.replace(backups[destination], destination)
                except Exception as error:
                    rollback_errors.append(error)
            if rollback_errors:
                cleanup_backups = False
                raise RuntimeError(
                    "candidate generation publication failed and rollback was incomplete; "
                    "backup files were retained"
                ) from publication_error
            raise
    finally:
        for temporary_path in staged.values():
            temporary_path.unlink(missing_ok=True)
        if cleanup_backups:
            for backup_path in backups.values():
                backup_path.unlink(missing_ok=True)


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
    json_contents, markdown_contents = _render_candidate_contents(
        root,
        run_date,
        source,
        papers,
        metadata_by_paper_id,
        metadata_lines_by_paper_id,
        batch_metadata_lines,
        processed_paper_ids,
        filter_processed,
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path.write_bytes(json_contents)
    markdown_path.write_bytes(markdown_contents)
    return CandidatePaths(json_path=json_path, markdown_path=markdown_path)


def write_candidate_generation(
    root: Path,
    run_date: str,
    source: str,
    papers: list[PaperRecord],
    *,
    universe_path: Path,
    universe_contents: bytes,
    metadata_by_paper_id: Mapping[str, Mapping[str, Any]] | None = None,
    metadata_lines_by_paper_id: Mapping[str, Sequence[str]] | None = None,
    batch_metadata_lines: Sequence[str] | None = None,
    processed_paper_ids: Collection[str] | None = None,
    filter_processed: bool = True,
) -> CandidatePaths:
    output_dir = root / "data" / "candidates" / run_date
    json_path = output_dir / f"{source}.json"
    markdown_path = output_dir / f"{source}.md"
    if universe_path in {json_path, markdown_path}:
        raise ValueError("universe_path must be distinct from candidate output paths")
    json_contents, markdown_contents = _render_candidate_contents(
        root,
        run_date,
        source,
        papers,
        metadata_by_paper_id,
        metadata_lines_by_paper_id,
        batch_metadata_lines,
        processed_paper_ids,
        filter_processed,
    )
    _write_files_transactionally(
        {
            json_path: json_contents,
            markdown_path: markdown_contents,
            universe_path: universe_contents,
        }
    )
    return CandidatePaths(
        json_path=json_path,
        markdown_path=markdown_path,
        universe_path=universe_path,
    )
