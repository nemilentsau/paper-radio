import json
from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path
from typing import Any

from paper_radio.core.io import load_jsonl, upsert_jsonl_by_key, write_json, write_jsonl
from paper_radio.core.paths import display_path, resolve_project_path

EPISODE_ANGLE_FILENAME = "episode_angle.json"
SERIES_ANGLE_INDEX_PATH = "data/series/episode_angles.jsonl"
ANGLE_REUSE_DECISIONS = ("reuse", "extend", "rotate", "hybrid")
MAX_ANGLE_HISTORY_CHARS = 6000
ANGLE_HISTORY_LIMIT = 12


def angle_history_rows(job: Mapping[str, object]) -> list[Mapping[str, Any]]:
    if "angle_history" not in job:
        return []
    raw_history = job.get("angle_history")
    if not isinstance(raw_history, list):
        raise ValueError("angle_history must be a list")
    rows: list[Mapping[str, Any]] = []
    for row in raw_history:
        if not isinstance(row, Mapping):
            raise ValueError("angle_history must contain only objects")
        episode_id = row.get("episode_id")
        if not isinstance(episode_id, str) or not episode_id.strip():
            raise ValueError("angle_history rows must have a nonblank string episode_id")
        rows.append(row)
    return rows


def episode_angle_path(root: Path, job: Mapping[str, object]) -> Path:
    return resolve_project_path(root, job["output_path"]).parent / EPISODE_ANGLE_FILENAME


def series_angle_index_path(root: Path) -> Path:
    return root / SERIES_ANGLE_INDEX_PATH


def _string_list(value: object) -> list[str]:
    if not isinstance(value, list | tuple):
        return []
    return [str(item).strip() for item in value if str(item).strip()]


def build_episode_angle_record(root: Path, job: Mapping[str, object], output: Mapping[str, Any]) -> dict[str, Any]:
    angle = output.get("episode_angle")
    if not isinstance(angle, Mapping):
        angle = {}
    output_path = resolve_project_path(root, job["output_path"])
    bundle_output_path = resolve_project_path(root, job["bundle_output_path"])
    return {
        "episode_id": str(job["episode_id"]),
        "title": str(job["title"]),
        "episode_type": str(job.get("episode_type", "unknown")),
        "episode_path": display_path(output_path.parent, root),
        "dossier_path": display_path(bundle_output_path, root),
        "lead_angle": str(angle.get("lead_angle", "")).strip(),
        "brief_summary": str(angle.get("brief_summary", "")).strip(),
        "secondary_angles": _string_list(angle.get("secondary_angles")),
        "angle_reuse_decision": str(angle.get("angle_reuse_decision", "")).strip(),
        "prior_episode_ids": _string_list(angle.get("prior_episode_ids")),
        "selection_rationale": str(angle.get("selection_rationale", "")).strip(),
        "supporting_papers": _string_list(angle.get("supporting_papers")),
        "what_to_vary_next_time": _string_list(angle.get("what_to_vary_next_time")),
    }


def write_episode_angle_file(root: Path, job: Mapping[str, object], output: Mapping[str, Any]) -> Path:
    path = episode_angle_path(root, job)
    write_json(path, build_episode_angle_record(root, job, output))
    return path


def upsert_episode_angle_index(root: Path, job: Mapping[str, object], output: Mapping[str, Any]) -> Path:
    path = series_angle_index_path(root)
    record = build_episode_angle_record(root, job, output)
    try:
        upsert_jsonl_by_key(path, [record], key="episode_id")
    except (json.JSONDecodeError, ValueError):
        if path.exists():
            path.replace(path.with_suffix(path.suffix + ".corrupt"))
        write_jsonl(path, [record])
    return path


def _episode_sort_key(row: Mapping[str, Any]) -> tuple[str, str]:
    episode_path = str(row.get("episode_path", ""))
    date_part = ""
    for part in Path(episode_path).parts:
        try:
            date.fromisoformat(part)
        except ValueError:
            continue
        else:
            date_part = part
            break
    return date_part, str(row.get("episode_id", ""))


def load_recent_episode_angles(
    root: Path,
    job: Mapping[str, object],
    limit: int = ANGLE_HISTORY_LIMIT,
) -> list[dict[str, Any]]:
    current_episode_id = str(job.get("episode_id", ""))
    rows = [
        row
        for row in load_jsonl(series_angle_index_path(root))
        if str(row.get("episode_id", "")) != current_episode_id
    ]
    rows.sort(key=_episode_sort_key, reverse=True)
    return rows[:limit]


def build_angle_history_context(
    root: Path | None,
    job: Mapping[str, object],
    max_chars: int = MAX_ANGLE_HISTORY_CHARS,
) -> str:
    if root is None:
        return "No project root was provided, so no prior episode angle history was retrieved."
    return render_angle_history_context(load_recent_episode_angles(root, job), max_chars=max_chars)


def render_angle_history_context(
    rows: Sequence[Mapping[str, Any]],
    max_chars: int = MAX_ANGLE_HISTORY_CHARS,
) -> str:
    if not rows:
        return (
            "No compact episode angle history exists yet. Use recent dossier excerpts from memory context if present, "
            "but do not invent a novelty requirement."
        )
    lines = [
        "Compact editorial history. This is context for judgment, not a rule to avoid repetition.",
        "Reusing, extending, rotating, or hybridizing prior angles are all valid when supported by the current batch.",
    ]
    for row in rows:
        secondary = ", ".join(_string_list(row.get("secondary_angles"))) or "none"
        prior = ", ".join(_string_list(row.get("prior_episode_ids"))) or "none"
        vary = "; ".join(_string_list(row.get("what_to_vary_next_time"))) or "none recorded"
        lines.append(
            "\n".join(
                [
                    f"- {row.get('episode_id', 'unknown')} ({row.get('episode_type', 'unknown')}):",
                    f"  lead_angle: {row.get('lead_angle', '')}",
                    f"  brief_summary: {row.get('brief_summary', '')}",
                    f"  secondary_angles: {secondary}",
                    f"  angle_reuse_decision: {row.get('angle_reuse_decision', '')}; prior_episode_ids: {prior}",
                    f"  what_to_vary_next_time: {vary}",
                ]
            )
        )
    context = "\n".join(lines).strip()
    if len(context) > max_chars:
        return context[:max_chars].rsplit("\n", 1)[0].strip() + "\n[Episode angle history truncated to budget.]"
    return context
