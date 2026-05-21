from dataclasses import dataclass
from pathlib import Path
from typing import Any

from paper_radio.core.io import load_jsonl, read_json
from paper_radio.core.paths import display_path, resolve_project_path
from paper_radio.episodes.audio_review import validate_audio_review_file
from paper_radio.episodes.history import find_episode_paper_usage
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
    return {str(job.get("job_id")): job for job in load_jsonl(root / "jobs" / manifest_name)}


def _validate_repeat_policy(root: Path, episode_path: Path, manifest: dict[str, Any]) -> list[str]:
    paper_ids = [str(paper_id) for paper_id in manifest.get("paper_ids", [])]
    relative_episode_path = display_path(episode_path, root)
    prior_usage = find_episode_paper_usage(root, exclude_episode_path=episode_path)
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
    if len(reason) < 24:
        return ["repeat_paper_policy.repeat_reason is too short"]
    policy_ids = {str(paper_id) for paper_id in policy.get("repeated_paper_ids", [])}
    missing_ids = sorted(set(repeated) - policy_ids)
    if missing_ids:
        return [f"repeat_paper_policy is missing repeated_paper_ids: {', '.join(missing_ids)}"]
    return []


def validate_episode_artifacts(
    root: Path,
    episode_path: Path | str,
    require_audio_review: bool = False,
) -> EpisodeAuditReport:
    resolved_episode_path = resolve_project_path(root, episode_path)
    relative_episode_path = display_path(resolved_episode_path, root)
    errors: list[str] = []
    warnings: list[str] = []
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
    if not episode_id:
        errors.append("manifest is missing episode_id")
    if not paper_ids:
        errors.append("manifest is missing paper_ids")
    errors.extend(_validate_repeat_policy(root, resolved_episode_path, manifest))

    try:
        validate_reviews_ready(root, paper_ids)
    except OutputValidationError as error:
        errors.append(str(error))

    source_job_id = str(manifest.get("script_job_id") or f"{episode_id}-dossier")
    source_jobs = _job_by_id(root, "source-dossiers.jsonl")
    source_job = source_jobs.get(source_job_id)
    if source_job is None:
        errors.append(f"source dossier job {source_job_id!r} is missing")
    else:
        try:
            validate_job_output(root, source_job)
        except OutputValidationError as error:
            errors.append(str(error))

    memory_job_id = f"{episode_id}-promote-memory"
    memory_jobs = _job_by_id(root, "memory-updates.jsonl")
    memory_job = memory_jobs.get(memory_job_id)
    if memory_job is None:
        errors.append(f"memory update job {memory_job_id!r} is missing")
    else:
        try:
            validate_job_output(root, memory_job)
        except OutputValidationError as error:
            errors.append(str(error))

    audio_review_errors = validate_audio_review_file(root, resolved_episode_path, episode_id)
    if audio_review_errors and require_audio_review:
        errors.extend(audio_review_errors)
    else:
        warnings.extend(audio_review_errors)

    return EpisodeAuditReport(
        episode_path=relative_episode_path,
        episode_id=episode_id,
        paper_count=len(paper_ids),
        status="error" if errors else "ok",
        errors=errors,
        warnings=warnings,
    )


def audit_episodes(root: Path, require_audio_review: bool = False) -> list[EpisodeAuditReport]:
    episodes_dir = root / "episodes"
    if not episodes_dir.exists():
        return []
    return [
        validate_episode_artifacts(root, manifest_path.parent, require_audio_review=require_audio_review)
        for manifest_path in sorted(episodes_dir.glob("*/*/manifest.json"))
    ]
