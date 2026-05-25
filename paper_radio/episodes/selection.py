from dataclasses import dataclass
from pathlib import Path
from typing import Any

from paper_radio.agents.contracts import manifest_path_for_kind
from paper_radio.core.io import read_json, upsert_jsonl_by_key
from paper_radio.core.paths import project_relative, resolve_project_path


@dataclass(frozen=True)
class EpisodeSelectionPlan:
    job_id: str
    output_path: str


def read_episode_selection_paper_ids(path: Path) -> list[str]:
    record = read_json(path)
    if not isinstance(record, dict):
        raise ValueError(f"Expected episode selection object in {path}")
    selected_papers = record.get("selected_papers")
    if not isinstance(selected_papers, list):
        raise ValueError(f"Expected selected_papers list in {path}")
    return [
        str(paper["paper_id"])
        for paper in selected_papers
        if isinstance(paper, dict) and paper.get("paper_id")
    ]


def write_episode_selection_job_manifest(
    root: Path,
    episode_path: str,
    episode_id: str,
    title: str,
    episode_type: str,
    paper_ids: list[str],
    max_selected: int,
) -> EpisodeSelectionPlan:
    if max_selected < 1 or max_selected > len(paper_ids):
        raise ValueError("max_selected must be between 1 and the reviewed paper count")
    relative_episode_path = project_relative(root, Path(episode_path))
    review_paths = [f"data/reviews/{paper_id}.json" for paper_id in paper_ids]
    for review_path in review_paths:
        resolved_review_path = resolve_project_path(root, review_path)
        if not resolved_review_path.exists():
            raise RuntimeError(f"Review record is missing before episode selection: {review_path}")
    output_path = f"{relative_episode_path}/episode_selection.json"
    job: dict[str, Any] = {
        "job_id": f"{episode_id}-selection",
        "kind": "episode_selection",
        "episode_id": episode_id,
        "title": title,
        "episode_type": episode_type,
        "paper_ids": paper_ids,
        "review_paths": review_paths,
        "input_paths": review_paths,
        "output_path": output_path,
        "max_selected": max_selected,
    }
    upsert_jsonl_by_key(manifest_path_for_kind(root, "episode_selection"), [job])
    return EpisodeSelectionPlan(job_id=str(job["job_id"]), output_path=output_path)
