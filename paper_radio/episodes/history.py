from pathlib import Path
from typing import Any

from paper_radio.core.io import read_json
from paper_radio.core.paths import display_path, resolve_project_path


def find_episode_paper_usage(root: Path, exclude_episode_path: Path | None = None) -> dict[str, list[str]]:
    """Return paper IDs that already appear in episode manifests."""
    episodes_dir = root / "episodes"
    if not episodes_dir.exists():
        return {}

    excluded_manifest_path: Path | None = None
    if exclude_episode_path is not None:
        excluded_manifest_path = resolve_project_path(root, exclude_episode_path) / "manifest.json"

    usage: dict[str, list[str]] = {}
    for manifest_path in sorted(episodes_dir.glob("*/*/manifest.json")):
        if excluded_manifest_path is not None and manifest_path.resolve() == excluded_manifest_path.resolve():
            continue
        manifest: dict[str, Any] = read_json(manifest_path)
        paper_ids = manifest.get("paper_ids", [])
        if not isinstance(paper_ids, list):
            continue
        episode_ref = display_path(manifest_path.parent, root)
        for paper_id in paper_ids:
            if isinstance(paper_id, str) and paper_id:
                usage.setdefault(paper_id, []).append(episode_ref)
    return usage
