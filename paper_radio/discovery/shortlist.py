from dataclasses import dataclass
from pathlib import Path
from typing import Any

from paper_radio.agents.contracts import manifest_path_for_kind
from paper_radio.core.identifiers import validate_run_date
from paper_radio.core.io import read_json, upsert_jsonl_by_key
from paper_radio.core.paths import project_relative, resolve_project_path

DEFAULT_SHORTLIST_LIMIT = 10


@dataclass(frozen=True)
class CandidateShortlistPlan:
    job_id: str
    output_path: str


def read_candidate_shortlist_paper_ids(path: Path) -> list[str]:
    record = read_json(path)
    if not isinstance(record, dict):
        raise ValueError(f"Expected candidate shortlist object in {path}")
    selected_papers = record.get("selected_papers")
    if not isinstance(selected_papers, list):
        raise ValueError(f"Expected selected_papers list in {path}")
    return [
        str(paper["paper_id"])
        for paper in selected_papers
        if isinstance(paper, dict) and paper.get("paper_id")
    ]


def _run_date_from_candidate_path(candidate_path: Path) -> str:
    try:
        return candidate_path.parent.name
    except IndexError:
        return "unknown"


def write_candidate_shortlist_job_manifest(
    root: Path,
    candidate_path: Path,
    max_selected: int = DEFAULT_SHORTLIST_LIMIT,
    episode_type: str = "frontier_ml_roundup",
    *,
    identity_date: str | None = None,
) -> CandidateShortlistPlan:
    if max_selected < 1 or max_selected > DEFAULT_SHORTLIST_LIMIT:
        raise ValueError(f"max_selected must be between 1 and {DEFAULT_SHORTLIST_LIMIT}")
    resolved_candidate_path = resolve_project_path(root, candidate_path)
    candidates = read_json(resolved_candidate_path)
    if not isinstance(candidates, list):
        raise ValueError(f"Expected candidate list in {resolved_candidate_path}")
    for candidate in candidates:
        if not isinstance(candidate, dict):
            raise ValueError(f"Expected candidate object in {resolved_candidate_path}")
    relative_candidate_path = project_relative(root, resolved_candidate_path)
    run_date = (
        validate_run_date(identity_date)
        if identity_date is not None
        else _run_date_from_candidate_path(resolved_candidate_path)
    )
    source_name = resolved_candidate_path.stem
    output_path = f"data/triage/shortlists/{run_date}/{source_name}.json"
    job_id = f"candidate-shortlist-{run_date}-{source_name}"
    job: dict[str, Any] = {
        "job_id": job_id,
        "kind": "candidate_shortlist",
        "candidate_path": relative_candidate_path,
        "input_paths": [relative_candidate_path, "data/series/episode_angles.jsonl"],
        "output_path": output_path,
        "max_selected": max_selected,
        "episode_type": episode_type,
        "candidate_count": len(candidates),
    }
    upsert_jsonl_by_key(manifest_path_for_kind(root, "candidate_shortlist"), [job])
    return CandidateShortlistPlan(job_id=job_id, output_path=output_path)
