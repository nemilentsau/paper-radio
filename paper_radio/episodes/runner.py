from pathlib import Path
from typing import Any

from paper_radio.agents.contracts import manifest_path_for_kind
from paper_radio.agents.jobs import find_job, promote_memory_job_id, review_job_id, source_dossier_job_id
from paper_radio.agents.runner import run_job
from paper_radio.core.config import PROJECT_ROOT
from paper_radio.core.io import read_json
from paper_radio.validation.outputs import OutputValidationError, validate_job_output, validate_review_file


class ReviewReadinessError(OutputValidationError):
    pass


def _manifest_path(root: Path, episode_path: str) -> Path:
    return root / episode_path / "manifest.json"


def _review_manifest_path(root: Path) -> Path:
    return manifest_path_for_kind(root, "review")


def _source_dossier_manifest_path(root: Path) -> Path:
    return manifest_path_for_kind(root, "source_dossier")


def _memory_update_manifest_path(root: Path) -> Path:
    return manifest_path_for_kind(root, "promote_memory")


def _paper_ids(manifest: dict[str, Any]) -> list[str]:
    return [str(paper_id) for paper_id in manifest["paper_ids"]]


def _source_dossier_job_id(manifest: dict[str, Any]) -> str:
    return str(manifest.get("script_job_id", source_dossier_job_id(str(manifest["episode_id"]))))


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


def _job_output_is_valid(root: Path, manifest_path: Path, job_id: str) -> bool:
    try:
        job = find_job(manifest_path, job_id)
        validate_job_output(root, job)
    except (KeyError, OutputValidationError, RuntimeError):
        return False
    return True


def plan_episode_jobs(episode_path: str, root: Path = PROJECT_ROOT) -> list[dict[str, str]]:
    manifest = read_json(_manifest_path(root, episode_path))
    if not isinstance(manifest, dict):
        raise ValueError(f"Expected episode manifest object at {_manifest_path(root, episode_path)}")
    plan = [
        {"kind": "review", "manifest": str(_review_manifest_path(root)), "job_id": review_job_id(paper_id)}
        for paper_id in _paper_ids(manifest)
    ]
    plan.append(
        {
            "kind": "source_dossier",
            "manifest": str(_source_dossier_manifest_path(root)),
            "job_id": _source_dossier_job_id(manifest),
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
) -> list[list[str]]:
    manifest = read_json(_manifest_path(root, episode_path))
    if not isinstance(manifest, dict):
        raise ValueError(f"Expected episode manifest object at {_manifest_path(root, episode_path)}")
    paper_ids = _paper_ids(manifest)
    if dry_run:
        return [[step["manifest"], step["job_id"]] for step in plan_episode_jobs(episode_path, root)]

    commands: list[list[str]] = []
    review_manifest = _review_manifest_path(root)
    review_outputs_changed = False
    for paper_id in paper_ids:
        try:
            validate_review_file(root, paper_id)
            continue
        except OutputValidationError:
            pass
        commands.append(run_job(review_manifest, review_job_id(paper_id), agent, root=root))
        review_outputs_changed = True

    validate_reviews_ready(root, paper_ids)
    episode_id = str(manifest["episode_id"])
    source_manifest = _source_dossier_manifest_path(root)
    source_job_id = _source_dossier_job_id(manifest)
    source_output_changed = False
    if review_outputs_changed or not _job_output_is_valid(root, source_manifest, source_job_id):
        commands.append(run_job(source_manifest, source_job_id, agent, root=root))
        source_output_changed = True
    memory_manifest = _memory_update_manifest_path(root)
    memory_job_id = promote_memory_job_id(episode_id)
    if source_output_changed or not _job_output_is_valid(root, memory_manifest, memory_job_id):
        commands.append(run_job(memory_manifest, memory_job_id, agent, root=root))
    return commands
