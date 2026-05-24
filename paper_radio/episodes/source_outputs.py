import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from paper_radio.core.paths import resolve_project_path
from paper_radio.episodes.angles import upsert_episode_angle_index, write_episode_angle_file
from paper_radio.episodes.notebooklm_handoff import handoff_path_for_bundle, render_notebooklm_handoff
from paper_radio.memory.notes import write_memory_note


def _write_text_if_changed(path: Path, text: str) -> None:
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def load_source_dossier_output(root: Path, job: Mapping[str, object]) -> dict[str, Any] | None:
    try:
        output = json.loads(resolve_project_path(root, job["output_path"]).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None
    if not isinstance(output, dict):
        return None
    return output


def write_source_dossier_generated_artifacts(
    root: Path,
    job: Mapping[str, object],
    output: Mapping[str, Any],
) -> bool:
    if str(job.get("kind", "")) != "source_dossier":
        return False
    dossier = output.get("research_dossier_markdown")
    bundle_output_path = job.get("bundle_output_path")
    if not isinstance(dossier, str) or not bundle_output_path:
        return False
    dossier_path = resolve_project_path(root, bundle_output_path)
    _write_text_if_changed(dossier_path, dossier)
    _write_text_if_changed(handoff_path_for_bundle(dossier_path), render_notebooklm_handoff(job, output))
    write_episode_angle_file(root, job, output)
    return True


def apply_source_dossier_completion_side_effects(
    root: Path,
    job: Mapping[str, object],
    output: Mapping[str, Any],
) -> None:
    if str(job.get("kind", "")) != "source_dossier":
        return
    upsert_episode_angle_index(root, job, output)
    write_memory_note(root, job, output)
