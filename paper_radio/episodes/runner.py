import json
from pathlib import Path
from typing import Any

from paper_radio.agents.contracts import manifest_path_for_kind
from paper_radio.agents.jobs import (
    find_job,
    memory_card_selection_job_id,
    promote_memory_job_id,
    research_ideas_job_id,
    review_job_id,
    source_dossier_job_id,
)
from paper_radio.agents.runner import run_job
from paper_radio.agents.usage import record_reused_job
from paper_radio.core.config import PROJECT_ROOT
from paper_radio.core.io import load_jsonl, read_json
from paper_radio.core.paths import resolve_project_path
from paper_radio.episodes.angles import (
    build_episode_angle_record,
    episode_angle_path,
    series_angle_index_path,
)
from paper_radio.episodes.notebooklm_handoff import handoff_path_for_bundle
from paper_radio.episodes.research_ideas import research_ideas_markdown_path_for_job
from paper_radio.episodes.source_outputs import (
    apply_source_dossier_completion_side_effects,
    load_source_dossier_output,
    write_source_dossier_generated_artifacts,
)
from paper_radio.validation.outputs import (
    GeneratedArtifactDriftError,
    OutputValidationError,
    UnsupportedJobKindError,
    validate_job_output,
    validate_review_file,
)


class ReviewReadinessError(OutputValidationError):
    pass


def _manifest_path(root: Path, episode_path: str) -> Path:
    return root / episode_path / "manifest.json"


def _review_manifest_path(root: Path) -> Path:
    return manifest_path_for_kind(root, "review")


def _source_dossier_manifest_path(root: Path) -> Path:
    return manifest_path_for_kind(root, "source_dossier")


def _memory_card_selection_manifest_path(root: Path) -> Path:
    return manifest_path_for_kind(root, "memory_card_selection")


def _memory_update_manifest_path(root: Path) -> Path:
    return manifest_path_for_kind(root, "promote_memory")


def _research_ideas_manifest_path(root: Path) -> Path:
    return manifest_path_for_kind(root, "research_ideas")


def _paper_ids(manifest: dict[str, Any]) -> list[str]:
    return [str(paper_id) for paper_id in manifest["paper_ids"]]


def _source_dossier_job_id(manifest: dict[str, Any]) -> str:
    return str(manifest.get("script_job_id", source_dossier_job_id(str(manifest["episode_id"]))))


def _memory_card_selection_job_id(manifest: dict[str, Any]) -> str:
    return memory_card_selection_job_id(str(manifest["episode_id"]))


def validate_reviews_ready(root: Path, paper_ids: list[str]) -> None:
    errors: list[str] = []
    for paper_id in paper_ids:
        try:
            validate_review_file(root, paper_id)
        except OutputValidationError as error:
            errors.append(str(error))
    if errors:
        detail = "\n- ".join(errors)
        raise ReviewReadinessError(f"Review records are not production-ready:\n- {detail}")


def _resolve_job_for_resume(manifest_path: Path, job_id: str) -> dict[str, Any]:
    try:
        return find_job(manifest_path, job_id)
    except KeyError as error:
        raise RuntimeError(f"Required episode job {job_id!r} is missing from {manifest_path}") from error
    except (json.JSONDecodeError, ValueError) as error:
        raise RuntimeError(f"Cannot read episode job manifest {manifest_path}: {error}") from error


def _resolved_existing_paths(root: Path, paths: list[object]) -> list[Path] | None:
    resolved: list[Path] = []
    for path in paths:
        resolved_path = resolve_project_path(root, path)
        if not resolved_path.exists():
            return None
        resolved.append(resolved_path)
    return resolved


def _job_freshness_input_paths(job: dict[str, Any]) -> list[object]:
    paths = list(job.get("input_paths", [])) if isinstance(job.get("input_paths"), list | tuple) else []
    if not paths and job.get("kind") == "source_dossier":
        review_paths = job.get("review_paths", [])
        paths = [job["episode_manifest_path"]]
        if isinstance(review_paths, list | tuple):
            paths.extend(review_paths)
    elif not paths and job.get("kind") == "promote_memory":
        paths = [
            job["episode_manifest_path"],
            job["bundle_output_path"],
        ]
    if job.get("kind") == "promote_memory":
        vocab_path = str(job.get("vocab_path", ""))
        memory_note_path = str(job.get("memory_note_path", ""))
        paths = [path for path in paths if str(path) not in {vocab_path, memory_note_path}]
    return paths


def _job_freshness_output_paths(root: Path, job: dict[str, Any]) -> list[Path]:
    output_paths = [resolve_project_path(root, job["output_path"])]
    if job.get("kind") == "source_dossier":
        bundle_output_path = resolve_project_path(root, job["bundle_output_path"])
        output_paths.extend(
            [
                bundle_output_path,
                handoff_path_for_bundle(bundle_output_path),
                episode_angle_path(root, job),
            ]
        )
    elif job.get("kind") == "research_ideas":
        output_paths.append(research_ideas_markdown_path_for_job(root, job))
    return output_paths


def _outputs_are_fresh(root: Path, job: dict[str, Any]) -> bool:
    outputs = _job_freshness_output_paths(root, job)
    if any(not output.exists() for output in outputs):
        return False
    inputs = _resolved_existing_paths(root, _job_freshness_input_paths(job))
    if inputs is None:
        return False
    if not inputs:
        return True
    newest_input_mtime = max(path.stat().st_mtime_ns for path in inputs)
    return all(output.stat().st_mtime_ns >= newest_input_mtime for output in outputs)


def _memory_side_effects_present(root: Path, job: dict[str, Any]) -> bool:
    if job.get("kind") != "promote_memory":
        return True
    output_path = resolve_project_path(root, job["output_path"])
    output = read_json(output_path)
    if not isinstance(output, dict):
        return False
    updates = output.get("updates", [])
    if not isinstance(updates, list):
        return False
    for update in updates:
        if not isinstance(update, dict):
            return False
        raw_card_path = str(update.get("card_path", "")).strip()
        if not raw_card_path:
            return False
        card_path = resolve_project_path(root, raw_card_path)
        if not card_path.is_file():
            return False
        changelog_entry = str(update.get("changelog_entry", "")).strip()
        if changelog_entry and changelog_entry not in card_path.read_text(encoding="utf-8"):
            return False
    return True


def _source_side_effects_current(root: Path, job: dict[str, Any]) -> bool:
    if job.get("kind") != "source_dossier":
        return True
    memory_note_path = job.get("memory_note_path")
    if memory_note_path and not resolve_project_path(root, memory_note_path).is_file():
        return False
    episode_id = str(job.get("episode_id", ""))
    output = load_source_dossier_output(root, job)
    if output is None:
        return False
    expected_angle_record = build_episode_angle_record(root, job, output)
    try:
        angle_rows = load_jsonl(series_angle_index_path(root))
    except (json.JSONDecodeError, ValueError):
        return False
    return any(row == expected_angle_record for row in angle_rows if str(row.get("episode_id", "")) == episode_id)


def _repair_source_side_effects(root: Path, job: dict[str, Any]) -> bool:
    if job.get("kind") != "source_dossier":
        return True
    output = load_source_dossier_output(root, job)
    if output is None:
        return False
    if not write_source_dossier_generated_artifacts(root, job, output):
        return False
    apply_source_dossier_completion_side_effects(root, job, output)
    return True


def _job_output_is_current(root: Path, manifest_path: Path, job_id: str) -> bool:
    job = _resolve_job_for_resume(manifest_path, job_id)
    try:
        validate_job_output(root, job)
    except GeneratedArtifactDriftError as error:
        raise RuntimeError(
            f"Generated artifact drift detected for job {job_id!r} in {manifest_path}. "
            "Resolve the sidecar mismatch manually or rerun with --fresh before resuming."
        ) from error
    except UnsupportedJobKindError:
        raise
    except OutputValidationError:
        if job.get("kind") == "source_dossier":
            if not _repair_source_side_effects(root, job):
                return False
            try:
                validate_job_output(root, job)
            except GeneratedArtifactDriftError as error:
                raise RuntimeError(
                    f"Generated artifact drift detected for job {job_id!r} in {manifest_path}. "
                    "Resolve the sidecar mismatch manually before resuming."
                ) from error
            except OutputValidationError:
                return False
        else:
            return False
    except KeyError as error:
        raise RuntimeError(f"Job {job_id!r} in {manifest_path} is missing required field {error}") from error
    try:
        if not _outputs_are_fresh(root, job):
            return False
        if not _memory_side_effects_present(root, job):
            return False
        if not _source_side_effects_current(root, job):
            if not _repair_source_side_effects(root, job):
                return False
        return _source_side_effects_current(root, job)
    except KeyError as error:
        raise RuntimeError(f"Job {job_id!r} in {manifest_path} is missing required field {error}") from error


def plan_episode_jobs(
    episode_path: str,
    root: Path = PROJECT_ROOT,
    dossier_only: bool = False,
) -> list[dict[str, str]]:
    manifest = read_json(_manifest_path(root, episode_path))
    if not isinstance(manifest, dict):
        raise ValueError(f"Expected episode manifest object at {_manifest_path(root, episode_path)}")
    plan = [
        {"kind": "review", "manifest": str(_review_manifest_path(root)), "job_id": review_job_id(paper_id)}
        for paper_id in _paper_ids(manifest)
    ]
    plan.append(
        {
            "kind": "memory_card_selection",
            "manifest": str(_memory_card_selection_manifest_path(root)),
            "job_id": _memory_card_selection_job_id(manifest),
        }
    )
    plan.append(
        {
            "kind": "source_dossier",
            "manifest": str(_source_dossier_manifest_path(root)),
            "job_id": _source_dossier_job_id(manifest),
        }
    )
    if dossier_only:
        return plan
    plan.append(
        {
            "kind": "research_ideas",
            "manifest": str(_research_ideas_manifest_path(root)),
            "job_id": research_ideas_job_id(str(manifest["episode_id"])),
        }
    )
    plan.append(
        {
            "kind": "promote_memory",
            "manifest": str(_memory_update_manifest_path(root)),
            "job_id": promote_memory_job_id(str(manifest["episode_id"])),
        }
    )
    return plan


def run_episode(
    episode_path: str,
    agent: str,
    root: Path = PROJECT_ROOT,
    dry_run: bool = False,
    dossier_only: bool = False,
    reviews_already_recorded: bool = False,
) -> list[list[str]]:
    manifest = read_json(_manifest_path(root, episode_path))
    if not isinstance(manifest, dict):
        raise ValueError(f"Expected episode manifest object at {_manifest_path(root, episode_path)}")
    paper_ids = _paper_ids(manifest)
    if dry_run:
        return [
            [step["manifest"], step["job_id"]]
            for step in plan_episode_jobs(episode_path, root, dossier_only=dossier_only)
        ]

    commands: list[list[str]] = []
    review_manifest = _review_manifest_path(root)
    review_outputs_changed = False
    if not reviews_already_recorded:
        for paper_id in paper_ids:
            try:
                validate_review_file(root, paper_id)
                record_reused_job(root, review_manifest, review_job_id(paper_id), agent)
                continue
            except OutputValidationError:
                pass
            commands.append(run_job(review_manifest, review_job_id(paper_id), agent, root=root))
            review_outputs_changed = True

    validate_reviews_ready(root, paper_ids)
    episode_id = str(manifest["episode_id"])
    memory_selection_manifest = _memory_card_selection_manifest_path(root)
    memory_selection_job_id = _memory_card_selection_job_id(manifest)
    memory_selection_output_changed = False
    memory_selection_is_current = not review_outputs_changed and _job_output_is_current(
        root, memory_selection_manifest, memory_selection_job_id
    )
    if not memory_selection_is_current:
        commands.append(run_job(memory_selection_manifest, memory_selection_job_id, agent, root=root))
        memory_selection_output_changed = True
    else:
        record_reused_job(root, memory_selection_manifest, memory_selection_job_id, agent)
    source_manifest = _source_dossier_manifest_path(root)
    source_job_id = _source_dossier_job_id(manifest)
    source_output_changed = False
    source_is_current = (
        not review_outputs_changed
        and not memory_selection_output_changed
        and _job_output_is_current(root, source_manifest, source_job_id)
    )
    if not source_is_current:
        commands.append(run_job(source_manifest, source_job_id, agent, root=root))
        source_output_changed = True
    else:
        record_reused_job(root, source_manifest, source_job_id, agent)
    if dossier_only:
        return commands
    research_ideas_manifest = _research_ideas_manifest_path(root)
    research_ideas_job_id_value = research_ideas_job_id(episode_id)
    research_ideas_is_current = not source_output_changed and _job_output_is_current(
        root, research_ideas_manifest, research_ideas_job_id_value
    )
    if not research_ideas_is_current:
        commands.append(run_job(research_ideas_manifest, research_ideas_job_id_value, agent, root=root))
    else:
        record_reused_job(root, research_ideas_manifest, research_ideas_job_id_value, agent)
    memory_manifest = _memory_update_manifest_path(root)
    memory_job_id = promote_memory_job_id(episode_id)
    memory_is_current = not source_output_changed and _job_output_is_current(
        root, memory_manifest, memory_job_id
    )
    if not memory_is_current:
        commands.append(run_job(memory_manifest, memory_job_id, agent, root=root))
    else:
        record_reused_job(root, memory_manifest, memory_job_id, agent)
    return commands
