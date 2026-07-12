from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from paper_radio.agents.contracts import manifest_path_for_kind
from paper_radio.core.identifiers import (
    validate_artifact_paper_id,
    validate_run_date,
    validate_safe_path_segment,
)
from paper_radio.core.io import load_jsonl, read_json, write_jsonl
from paper_radio.core.paths import project_relative, resolve_project_path
from paper_radio.discovery.shortlist import DEFAULT_SHORTLIST_LIMIT, read_candidate_shortlist_paper_ids


@dataclass(frozen=True)
class AppliedShortlistPlan:
    job_id: str
    output_path: str


read_applied_shortlist_paper_ids = read_candidate_shortlist_paper_ids


def _canonical_project_path(root: Path, path: object, label: str) -> tuple[Path, str]:
    resolved_root = root.resolve()
    resolved_path = resolve_project_path(resolved_root, path).resolve()
    try:
        relative_path = project_relative(resolved_root, resolved_path)
    except ValueError as error:
        raise ValueError(f"{label} resolves outside project root: {path}") from error
    return resolved_path, relative_path


def write_applied_shortlist_job_manifest(
    root: Path,
    pool_path: Path,
    assessment_paths: list[str],
    *,
    max_selected: int = DEFAULT_SHORTLIST_LIMIT,
    episode_type: str = "applied_domain_ml_roundup",
    identity_date: str | None = None,
) -> AppliedShortlistPlan:
    if (
        isinstance(max_selected, bool)
        or not isinstance(max_selected, int)
        or not 1 <= max_selected <= DEFAULT_SHORTLIST_LIMIT
    ):
        raise ValueError(f"max_selected must be between 1 and {DEFAULT_SHORTLIST_LIMIT}")

    resolved_pool_path, relative_pool_path = _canonical_project_path(root, pool_path, "pool_path")
    run_date = validate_run_date(
        identity_date if identity_date is not None else resolved_pool_path.parent.name
    )
    source = validate_safe_path_segment(resolved_pool_path.stem, "pool source stem")
    candidates = read_json(resolved_pool_path)
    if not isinstance(candidates, list) or not candidates:
        raise ValueError(f"Expected nonempty candidate list in {resolved_pool_path}")

    seen_paper_ids: set[str] = set()
    for candidate in candidates:
        if not isinstance(candidate, Mapping):
            raise ValueError(f"Expected candidate object in {resolved_pool_path}")
        try:
            paper_id = validate_artifact_paper_id(candidate.get("paper_id"))
        except ValueError as error:
            raise ValueError(f"Candidate paper_id is unsafe in {resolved_pool_path}: {error}") from error
        if paper_id in seen_paper_ids:
            raise ValueError(f"Duplicate candidate paper_id {paper_id!r} in {resolved_pool_path}")
        seen_paper_ids.add(paper_id)

    if not isinstance(assessment_paths, list) or not assessment_paths:
        raise ValueError("assessment_paths must be a nonempty list")
    canonical_assessment_inputs = [
        _canonical_project_path(root, path, f"assessment_paths[{index}]")
        for index, path in enumerate(assessment_paths)
    ]
    resolved_assessment_paths = [path for path, _ in canonical_assessment_inputs]
    if len(set(resolved_assessment_paths)) != len(resolved_assessment_paths):
        raise ValueError("Duplicate assessment path after project-path resolution")
    for assessment_path in resolved_assessment_paths:
        if not assessment_path.is_file():
            raise ValueError(f"Assessment path must exist as a file: {assessment_path}")
    relative_assessment_paths = [relative for _, relative in canonical_assessment_inputs]

    output_path = f"data/triage/shortlists/{run_date}/{source}.json"
    job_id = f"applied-candidate-shortlist-{run_date}-{source}"
    job: dict[str, Any] = {
        "job_id": job_id,
        "kind": "applied_candidate_shortlist",
        "candidate_path": relative_pool_path,
        "assessment_paths": relative_assessment_paths,
        "input_paths": [
            relative_pool_path,
            *relative_assessment_paths,
            "data/series/episode_angles.jsonl",
        ],
        "output_path": output_path,
        "max_selected": max_selected,
        "episode_type": episode_type,
        "candidate_count": len(candidates),
    }
    manifest_path = manifest_path_for_kind(root, "applied_candidate_shortlist")
    existing_rows = load_jsonl(manifest_path)
    unrelated_rows = [
        row
        for row in existing_rows
        if not (
            row.get("kind") == "applied_candidate_shortlist"
            and (
                row.get("job_id") == job["job_id"]
                or row.get("candidate_path") == job["candidate_path"]
            )
        )
    ]
    write_jsonl(manifest_path, [*unrelated_rows, job])
    return AppliedShortlistPlan(job_id=job_id, output_path=output_path)
