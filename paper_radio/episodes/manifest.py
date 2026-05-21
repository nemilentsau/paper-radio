import json
import re
from pathlib import Path
from typing import Any

from paper_radio.episodes.history import find_episode_paper_usage
from paper_radio.records.papers import load_paper_record, paper_markdown_path

MIN_REPEAT_REASON_CHARS = 24


def _resolve_episode_path(root: Path, episode_path: str) -> Path:
    path = Path(episode_path)
    if path.is_absolute():
        return path
    return root / path


def _relative_episode_path(root: Path, episode_path: str) -> str:
    path = Path(episode_path)
    if path.is_absolute():
        return path.relative_to(root).as_posix()
    return path.as_posix()


def _default_episode_id(episode_path: str) -> str:
    parts = Path(episode_path).parts
    if len(parts) >= 3 and parts[-3] == "episodes":
        date_part = parts[-2]
        slug_part = parts[-1]
    else:
        date_part = "episode"
        slug_part = Path(episode_path).name or "episode"
    normalized_slug = re.sub(r"[^a-zA-Z0-9]+", "-", slug_part).strip("-").lower()
    return f"episode-{date_part}-{normalized_slug}"


def _find_repeated_paper_ids(paper_ids: list[str]) -> list[str]:
    seen: set[str] = set()
    repeated: list[str] = []
    for paper_id in paper_ids:
        if paper_id in seen and paper_id not in repeated:
            repeated.append(paper_id)
        seen.add(paper_id)
    return repeated


def create_episode_manifest(
    root: Path,
    episode_path: str,
    title: str,
    episode_type: str,
    paper_ids: list[str],
    episode_id: str | None = None,
    allow_repeat_papers: bool = False,
    repeat_reason: str | None = None,
) -> Path:
    resolved_episode_path = _resolve_episode_path(root, episode_path)
    manifest_path = resolved_episode_path / "manifest.json"
    relative_episode_path = _relative_episode_path(root, episode_path)

    repeated_paper_ids = _find_repeated_paper_ids(paper_ids)
    if repeated_paper_ids:
        raise ValueError(f"Duplicate paper IDs in episode manifest request: {', '.join(repeated_paper_ids)}")

    prior_usage = find_episode_paper_usage(root, exclude_episode_path=resolved_episode_path)
    already_used = {paper_id: prior_usage[paper_id] for paper_id in paper_ids if paper_id in prior_usage}
    if already_used and not allow_repeat_papers:
        details = "; ".join(
            f"{paper_id} already used in {', '.join(episode_paths)}"
            for paper_id, episode_paths in sorted(already_used.items())
        )
        raise ValueError(f"Paper(s) already used in previous episode: {details}")
    if already_used and len(str(repeat_reason or "").strip()) < MIN_REPEAT_REASON_CHARS:
        raise ValueError("Repeat-paper episodes need a substantive repeat_reason")

    paper_records = [load_paper_record(root, paper_id) for paper_id in paper_ids]
    resolved_episode_id = episode_id or _default_episode_id(relative_episode_path)
    manifest: dict[str, Any] = {
        "episode_id": resolved_episode_id,
        "title": title,
        "episode_type": episode_type,
        "paper_ids": paper_ids,
        "paper_titles": {paper.paper_id: paper.title for paper in paper_records},
        "paper_paths": {
            paper.paper_id: paper_markdown_path(root, paper.paper_id).relative_to(root).as_posix()
            for paper in paper_records
        },
        "script_job_id": f"{resolved_episode_id}-dossier",
    }
    if already_used:
        manifest["repeat_paper_policy"] = {
            "allow_repeated_papers": True,
            "repeat_reason": str(repeat_reason).strip(),
            "repeated_paper_ids": sorted(already_used),
            "prior_episode_paths": already_used,
        }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return manifest_path
