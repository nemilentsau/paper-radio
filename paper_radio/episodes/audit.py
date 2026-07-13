import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from paper_radio.core.io import read_json
from paper_radio.core.paths import display_path, resolve_project_path
from paper_radio.episodes.audio_review import validate_audio_review_file
from paper_radio.episodes.audit_capsule import (
    AuditCapsuleError,
    audit_capsule_paths,
    validate_audit_capsule,
)
from paper_radio.episodes.manifest import MIN_REPEAT_REASON_CHARS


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


def _validate_repeat_policy(
    relative_episode_path: str,
    manifest: dict[str, Any],
    paper_ids: list[str],
    prior_usage: dict[str, list[str]],
) -> list[str]:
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


def _durable_selected_paper_ids(
    root: Path,
    episode_path: Path,
) -> tuple[list[str] | None, str | None]:
    try:
        selection_path = audit_capsule_paths(root, episode_path).selection
    except AuditCapsuleError:
        return None, None
    flags = (
        os.O_RDONLY
        | getattr(os, "O_CLOEXEC", 0)
        | getattr(os, "O_NOFOLLOW", 0)
        | getattr(os, "O_NONBLOCK", 0)
    )
    descriptor: int | None = None
    try:
        descriptor = os.open(selection_path, flags)
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode):
            return (
                None,
                f"{display_path(selection_path, root)} must be a regular file",
            )
        chunks: list[bytes] = []
        while True:
            chunk = os.read(descriptor, 64 * 1024)
            if not chunk:
                break
            chunks.append(chunk)
        selection = json.loads(b"".join(chunks).decode("utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError, TypeError):
        return None, None
    finally:
        if descriptor is not None:
            try:
                os.close(descriptor)
            except OSError:
                pass
    if not isinstance(selection, dict):
        return None, None
    selected_papers = selection.get("selected_papers")
    if not isinstance(selected_papers, list) or not selected_papers:
        return None, None
    selected_ids: list[str] = []
    for selected_paper in selected_papers:
        if not isinstance(selected_paper, dict):
            return None, None
        paper_id = selected_paper.get("paper_id")
        if not isinstance(paper_id, str) or not paper_id.strip():
            return None, None
        selected_ids.append(paper_id)
    return selected_ids, None


def _manifest_identity(
    manifest: dict[str, Any],
) -> tuple[str, list[str], list[str]]:
    errors: list[str] = []
    raw_episode_id = manifest.get("episode_id")
    episode_id = raw_episode_id.strip() if isinstance(raw_episode_id, str) else ""
    if not episode_id:
        errors.append("manifest is missing episode_id")

    raw_paper_ids = manifest.get("paper_ids")
    paper_ids: list[str] = []
    if raw_paper_ids is None or raw_paper_ids == []:
        errors.append("manifest is missing paper_ids")
    elif not isinstance(raw_paper_ids, list):
        errors.append("manifest paper_ids must be a nonempty list")
    else:
        for index, paper_id in enumerate(raw_paper_ids):
            if not isinstance(paper_id, str) or not paper_id.strip():
                errors.append(f"manifest paper_ids[{index}] must be a nonblank string")
                continue
            paper_ids.append(paper_id)
        if len(set(paper_ids)) != len(paper_ids):
            errors.append("manifest paper_ids must not contain duplicates")
    return episode_id, paper_ids, errors


def _audit_episode(
    root: Path,
    episode_path: Path | str,
    *,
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
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        return EpisodeAuditReport(
            episode_path=relative_episode_path,
            episode_id="",
            paper_count=0,
            status="error",
            errors=[
                f"{display_path(manifest_path, root)} is not readable valid JSON: {error}"
            ],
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

    errors: list[str] = []
    warnings: list[str] = []
    episode_id, paper_ids, manifest_shape_errors = _manifest_identity(manifest)
    errors.extend(manifest_shape_errors)

    prior_usage = prior_usage_by_path.get(relative_episode_path, {})
    errors.extend(_validate_repeat_policy(relative_episode_path, manifest, paper_ids, prior_usage))

    capsule_errors = validate_audit_capsule(root, resolved_episode_path)
    errors.extend(capsule_errors)
    durable_selected_ids, durable_selection_error = _durable_selected_paper_ids(
        root,
        resolved_episode_path,
    )
    if durable_selection_error is not None:
        errors.append(durable_selection_error)

    audio_review_errors = validate_audio_review_file(root, resolved_episode_path, episode_id)
    if audio_review_errors:
        (errors if require_audio_review else warnings).extend(audio_review_errors)

    return EpisodeAuditReport(
        episode_path=relative_episode_path,
        episode_id=episode_id,
        paper_count=(
            len(paper_ids)
            if not manifest_shape_errors and paper_ids == durable_selected_ids
            else 0
        ),
        status="error" if errors else "ok",
        errors=errors,
        warnings=warnings,
    )


def validate_episode_artifacts(
    root: Path,
    episode_path: Path | str,
    require_audio_review: bool = False,
) -> EpisodeAuditReport:
    resolved_episode_path = resolve_project_path(root, episode_path)
    relative_episode_path = display_path(resolved_episode_path, root)
    manifest_paths = sorted((root / "episodes").glob("*/*/manifest.json"))
    global_usage = _valid_capsule_paper_usage(root, manifest_paths)
    prior_usage = {
        paper_id: [episode_ref for episode_ref in episode_refs if episode_ref != relative_episode_path]
        for paper_id, episode_refs in global_usage.items()
    }
    prior_usage = {paper_id: episode_refs for paper_id, episode_refs in prior_usage.items() if episode_refs}
    return _audit_episode(
        root,
        resolved_episode_path,
        prior_usage_by_path={relative_episode_path: prior_usage},
        require_audio_review=require_audio_review,
    )


def _valid_capsule_paper_usage(
    root: Path,
    manifest_paths: list[Path],
) -> dict[str, list[str]]:
    usage: dict[str, list[str]] = {}
    for manifest_path in manifest_paths:
        episode_path = manifest_path.parent
        try:
            manifest = read_json(manifest_path)
        except (OSError, UnicodeError, json.JSONDecodeError):
            continue
        if not isinstance(manifest, dict):
            continue
        _, manifest_ids, manifest_errors = _manifest_identity(manifest)
        if manifest_errors:
            continue
        selected_ids, selection_error = _durable_selected_paper_ids(root, episode_path)
        if (
            selected_ids is None
            or selection_error is not None
            or len(set(selected_ids)) != len(selected_ids)
            or selected_ids != manifest_ids
        ):
            continue
        episode_ref = display_path(episode_path, root)
        for paper_id in selected_ids:
            usage.setdefault(paper_id, []).append(episode_ref)
    return usage


def audit_episodes(root: Path, require_audio_review: bool = False) -> list[EpisodeAuditReport]:
    episodes_dir = root / "episodes"
    if not episodes_dir.exists():
        return []
    manifest_paths = sorted(episodes_dir.glob("*/*/manifest.json"))
    global_usage = _valid_capsule_paper_usage(root, manifest_paths)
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
            prior_usage_by_path=prior_usage_by_path,
            require_audio_review=require_audio_review,
        )
        for manifest_path in manifest_paths
    ]
