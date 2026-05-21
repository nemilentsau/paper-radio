from pathlib import Path
from typing import Any

from paper_radio.core.io import read_json


def _resolve(root: Path, path: Path) -> Path:
    return path if path.is_absolute() else root / path


def _relative_to_root(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def find_episode_paper_usage(root: Path, exclude_episode_path: Path | None = None) -> dict[str, list[str]]:
    """Return paper IDs that already appear in episode manifests."""
    episodes_dir = root / "episodes"
    if not episodes_dir.exists():
        return {}

    excluded_manifest_path: Path | None = None
    if exclude_episode_path is not None:
        excluded_manifest_path = _resolve(root, exclude_episode_path) / "manifest.json"

    usage: dict[str, list[str]] = {}
    for manifest_path in sorted(episodes_dir.glob("*/*/manifest.json")):
        if excluded_manifest_path is not None and manifest_path.resolve() == excluded_manifest_path.resolve():
            continue
        manifest: dict[str, Any] = read_json(manifest_path)
        paper_ids = manifest.get("paper_ids", [])
        if not isinstance(paper_ids, list):
            continue
        episode_ref = _relative_to_root(root, manifest_path.parent)
        for paper_id in paper_ids:
            if isinstance(paper_id, str) and paper_id:
                usage.setdefault(paper_id, []).append(episode_ref)
    return usage
