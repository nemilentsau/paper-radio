from dataclasses import dataclass
from pathlib import Path
from typing import Any

from paper_radio.agents.jobs import (
    memory_card_selection_job_id,
    promote_memory_job_id,
    research_ideas_job_id,
    source_dossier_job_id,
)
from paper_radio.core.config import JOB_MANIFESTS_DIRNAME
from paper_radio.core.io import load_jsonl, read_json
from paper_radio.core.paths import display_path, resolve_project_path
from paper_radio.episodes.audio_review import validate_audio_review_file
from paper_radio.episodes.history import find_episode_paper_usage
from paper_radio.episodes.manifest import MIN_REPEAT_REASON_CHARS
from paper_radio.episodes.runner import validate_reviews_ready
from paper_radio.validation.outputs import OutputValidationError, validate_job_output


@dataclass(frozen=True)
class EpisodeAuditReport:
    episode_path: str
    episode_id: str
    paper_count: int
    status: str
    errors: list[str]
    warnings: list[str]

    def to_dict(self) -> dict[str, object]:
        return {
            "episode_path": self.episode_path,
            "episode_id": self.episode_id,
            "paper_count": self.paper_count,
            "status": self.status,
            "errors": self.errors,
            "warnings": self.warnings,
        }


def _job_by_id(root: Path, manifest_name: str) -> dict[str, dict[str, Any]]:
    return {str(job.get("job_id")): job for job in load_jsonl(root / JOB_MANIFESTS_DIRNAME / manifest_name)}


def _validate_repeat_policy(
    relative_episode_path: str, manifest: dict[str, Any], prior_usage: dict[str, list[str]]
) -> list[str]:
    paper_ids = [str(paper_id) for paper_id in manifest.get("paper_ids", [])]
    repeated = {
        paper_id: [
            prior_episode_path
            for prior_episode_path in prior_usage[paper_id]
            if prior_episode_path < relative_episode_path
        ]
        for paper_id in paper_ids
        if paper_id in prior_usage
    }
    repeated = {paper_id: episode_paths for paper_id, episode_paths in repeated.items() if episode_paths}
    if not repeated:
        return []
    policy = manifest.get("repeat_paper_policy")
    if not isinstance(policy, dict) or policy.get("allow_repeated_papers") is not True:
        details = "; ".join(
            f"{paper_id} already used in {', '.join(paths)}" for paper_id, paths in sorted(repeated.items())
        )
        return [f"episode has repeated papers without repeat_paper_policy: {details}"]
    reason = str(policy.get("repeat_reason", "")).strip()
    if len(reason) < MIN_REPEAT_REASON_CHARS:
        return ["repeat_paper_policy.repeat_reason is too short"]
    policy_ids = {str(paper_id) for paper_id in policy.get("repeated_paper_ids", [])}
    missing_ids = sorted(set(repeated) - policy_ids)
    if missing_ids:
        return [f"repeat_paper_policy is missing repeated_paper_ids: {', '.join(missing_ids)}"]
    return []


def _validate_referenced_job(
    root: Path, jobs: dict[str, dict[str, Any]], job_id: str, label: str
) -> list[str]:
    job = jobs.get(job_id)
    if job is None:
        return [f"{label} job {job_id!r} is missing"]
    try:
        validate_job_output(root, job)
    except OutputValidationError as error:
        return [str(error)]
    return []


def _build_audit_caches(
    root: Path,
) -> tuple[
    dict[str, dict[str, Any]],
    dict[str, dict[str, Any]],
    dict[str, dict[str, Any]],
    dict[str, dict[str, Any]],
]:
    return (
        _job_by_id(root, "memory-card-selections.jsonl"),
        _job_by_id(root, "source-dossiers.jsonl"),
        _job_by_id(root, "research-ideas.jsonl"),
        _job_by_id(root, "memory-updates.jsonl"),
    )


def _audit_episode(
    root: Path,
    episode_path: Path | str,
    *,
    memory_selection_jobs: dict[str, dict[str, Any]],
    source_jobs: dict[str, dict[str, Any]],
    research_ideas_jobs: dict[str, dict[str, Any]],
    memory_jobs: dict[str, dict[str, Any]],
    prior_usage_by_path: dict[str, dict[str, list[str]]],
    require_audio_review: bool,
) -> EpisodeAuditReport:
    resolved_episode_path = resolve_project_path(root, episode_path)
    relative_episode_path = display_path(resolved_episode_path, root)
    manifest_path = resolved_episode_path / "manifest.json"
    try:
        manifest = read_json(manifest_path)
    except FileNotFoundError:
        return EpisodeAuditReport(
            episode_path=relative_episode_path,
            episode_id="",
            paper_count=0,
            status="error",
            errors=[f"{display_path(manifest_path, root)} is missing"],
            warnings=[],
        )
    if not isinstance(manifest, dict):
        return EpisodeAuditReport(
            episode_path=relative_episode_path,
            episode_id="",
            paper_count=0,
            status="error",
            errors=[f"{display_path(manifest_path, root)} must contain an object"],
            warnings=[],
        )

    episode_id = str(manifest.get("episode_id", ""))
    paper_ids = [str(paper_id) for paper_id in manifest.get("paper_ids", [])]
    errors: list[str] = []
    warnings: list[str] = []
    if not episode_id:
        errors.append("manifest is missing episode_id")
    if not paper_ids:
        errors.append("manifest is missing paper_ids")

    prior_usage = prior_usage_by_path.get(relative_episode_path)
    if prior_usage is None:
        prior_usage = find_episode_paper_usage(root, exclude_episode_path=resolved_episode_path)
    errors.extend(_validate_repeat_policy(relative_episode_path, manifest, prior_usage))

    try:
        validate_reviews_ready(root, paper_ids)
    except OutputValidationError as error:
        errors.append(str(error))

    memory_selection_job_id_value = memory_card_selection_job_id(episode_id)
    errors.extend(
        _validate_referenced_job(root, memory_selection_jobs, memory_selection_job_id_value, "memory card selection")
    )

    source_job_id = str(manifest.get("script_job_id") or source_dossier_job_id(episode_id))
    errors.extend(_validate_referenced_job(root, source_jobs, source_job_id, "source dossier"))

    research_ideas_job_id_value = research_ideas_job_id(episode_id)
    errors.extend(_validate_referenced_job(root, research_ideas_jobs, research_ideas_job_id_value, "research ideas"))

    memory_job_id = promote_memory_job_id(episode_id)
    errors.extend(_validate_referenced_job(root, memory_jobs, memory_job_id, "memory update"))

    audio_review_errors = validate_audio_review_file(root, resolved_episode_path, episode_id)
    if audio_review_errors:
        (errors if require_audio_review else warnings).extend(audio_review_errors)

    return EpisodeAuditReport(
        episode_path=relative_episode_path,
        episode_id=episode_id,
        paper_count=len(paper_ids),
        status="error" if errors else "ok",
        errors=errors,
        warnings=warnings,
    )


def validate_episode_artifacts(
    root: Path,
    episode_path: Path | str,
    require_audio_review: bool = False,
) -> EpisodeAuditReport:
    memory_selection_jobs, source_jobs, research_ideas_jobs, memory_jobs = _build_audit_caches(root)
    return _audit_episode(
        root,
        episode_path,
        memory_selection_jobs=memory_selection_jobs,
        source_jobs=source_jobs,
        research_ideas_jobs=research_ideas_jobs,
        memory_jobs=memory_jobs,
        prior_usage_by_path={},
        require_audio_review=require_audio_review,
    )


def audit_episodes(root: Path, require_audio_review: bool = False) -> list[EpisodeAuditReport]:
    episodes_dir = root / "episodes"
    if not episodes_dir.exists():
        return []
    memory_selection_jobs, source_jobs, research_ideas_jobs, memory_jobs = _build_audit_caches(root)
    global_usage = find_episode_paper_usage(root)
    manifest_paths = sorted(episodes_dir.glob("*/*/manifest.json"))
    prior_usage_by_path: dict[str, dict[str, list[str]]] = {}
    for manifest_path in manifest_paths:
        episode_relpath = display_path(manifest_path.parent, root)
        usage: dict[str, list[str]] = {}
        for paper_id, episode_refs in global_usage.items():
            filtered = [ref for ref in episode_refs if ref != episode_relpath]
            if filtered:
                usage[paper_id] = filtered
        prior_usage_by_path[episode_relpath] = usage
    return [
        _audit_episode(
            root,
            manifest_path.parent,
            memory_selection_jobs=memory_selection_jobs,
            source_jobs=source_jobs,
            research_ideas_jobs=research_ideas_jobs,
            memory_jobs=memory_jobs,
            prior_usage_by_path=prior_usage_by_path,
            require_audio_review=require_audio_review,
        )
        for manifest_path in manifest_paths
    ]
