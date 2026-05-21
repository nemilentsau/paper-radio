from datetime import date
from pathlib import Path
from typing import Any

from paper_radio.core.io import read_json, write_json
from paper_radio.core.paths import display_path, resolve_project_path
from paper_radio.episodes.notebooklm_handoff import NOTEBOOKLM_FORMAT, NOTEBOOKLM_LENGTH

AUDIO_REVIEW_FILENAME = "audio_review.json"
AUDIO_REVIEW_STATUSES = frozenset(("needs_review", "accepted", "revise_sources", "regenerate_audio"))
AUDIO_REVIEW_SCORE_FIELDS = ("overall_score", "factuality_score", "listening_score")


def audio_review_path(root: Path, episode_path: Path | str) -> Path:
    return resolve_project_path(root, episode_path) / AUDIO_REVIEW_FILENAME


def build_audio_review_template(root: Path, episode_path: Path | str) -> dict[str, Any]:
    resolved_episode_path = resolve_project_path(root, episode_path)
    manifest = read_json(resolved_episode_path / "manifest.json")
    if not isinstance(manifest, dict):
        manifest_label = display_path(resolved_episode_path / "manifest.json", root)
        raise ValueError(f"Expected episode manifest object at {manifest_label}")
    relative_episode_path = display_path(resolved_episode_path, root)
    return {
        "episode_id": str(manifest["episode_id"]),
        "episode_path": relative_episode_path,
        "reviewed_at": "",
        "notebooklm_format": NOTEBOOKLM_FORMAT,
        "notebooklm_length": NOTEBOOKLM_LENGTH,
        "status": "needs_review",
        "overall_score": None,
        "factuality_score": None,
        "listening_score": None,
        "what_worked": [],
        "what_did_not_work": [],
        "factuality_notes": [],
        "source_dossier_followups": [],
        "next_episode_lessons": [],
        "created_at": date.today().isoformat(),
    }


def write_audio_review_template(root: Path, episode_path: Path | str, overwrite: bool = False) -> Path:
    path = audio_review_path(root, episode_path)
    if path.exists() and not overwrite:
        return path
    write_json(path, build_audio_review_template(root, episode_path))
    return path


def validate_audio_review_record(record: dict[str, Any], episode_id: str, label: str = "audio review") -> list[str]:
    errors: list[str] = []
    required_fields = {
        "episode_id",
        "episode_path",
        "reviewed_at",
        "notebooklm_format",
        "notebooklm_length",
        "status",
        *AUDIO_REVIEW_SCORE_FIELDS,
        "what_worked",
        "what_did_not_work",
        "factuality_notes",
        "source_dossier_followups",
        "next_episode_lessons",
        "created_at",
    }
    missing = required_fields - set(record)
    extra = set(record) - required_fields
    if missing:
        errors.append(f"{label} is missing fields: {', '.join(sorted(missing))}")
    if extra:
        errors.append(f"{label} has unexpected fields: {', '.join(sorted(extra))}")
    if record.get("episode_id") != episode_id:
        errors.append(f"{label} has episode_id {record.get('episode_id')!r}, expected {episode_id!r}")
    if record.get("notebooklm_format") != NOTEBOOKLM_FORMAT:
        errors.append(f"{label} must use NotebookLM format {NOTEBOOKLM_FORMAT!r}")
    if record.get("notebooklm_length") != NOTEBOOKLM_LENGTH:
        errors.append(f"{label} must use NotebookLM length {NOTEBOOKLM_LENGTH!r}")
    if record.get("status") not in AUDIO_REVIEW_STATUSES:
        errors.append(f"{label} has invalid status {record.get('status')!r}")
    for field in AUDIO_REVIEW_SCORE_FIELDS:
        value = record.get(field)
        if value is not None and (not isinstance(value, int | float) or not 0 <= value <= 10):
            errors.append(f"{label} has invalid 0-10 score `{field}`")
    for field in (
        "what_worked",
        "what_did_not_work",
        "factuality_notes",
        "source_dossier_followups",
        "next_episode_lessons",
    ):
        if not isinstance(record.get(field), list):
            errors.append(f"{label} field `{field}` must be a list")
    return errors


def validate_audio_review_file(root: Path, episode_path: Path | str, episode_id: str) -> list[str]:
    path = audio_review_path(root, episode_path)
    label = display_path(path, root)
    if not path.exists():
        return [f"{label} is missing"]
    output = read_json(path)
    if not isinstance(output, dict):
        return [f"{label} must contain an object"]
    return validate_audio_review_record(output, episode_id, label)
