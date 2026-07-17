import os
import shutil
import stat
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from paper_radio.agents.contracts import manifest_path_for_kind
from paper_radio.agents.jobs import find_job
from paper_radio.agents.runner import run_job
from paper_radio.agents.usage import active_agent_usage, record_reused_job
from paper_radio.core.config import PROJECT_ROOT
from paper_radio.core.identifiers import (
    validate_artifact_paper_id,
    validate_run_date,
    validate_safe_path_segment,
)
from paper_radio.core.io import load_jsonl, read_json, upsert_jsonl_by_key
from paper_radio.core.paths import resolve_project_path
from paper_radio.discovery.announcement_batches import (
    AnnouncementBatch,
    resolve_announcement_batch,
)
from paper_radio.discovery.applied_assessment import (
    AppliedAssessmentPlan,
    AppliedPoolSummary,
    build_applied_candidate_pool,
    write_applied_assessment_job_manifests,
)
from paper_radio.discovery.applied_assessment import (
    applied_artifact_namespace as _applied_artifact_namespace,
)
from paper_radio.discovery.applied_shortlist import (
    read_applied_shortlist_paper_ids,
    write_applied_shortlist_job_manifest,
)
from paper_radio.discovery.enrichment import enrich_candidate_batch
from paper_radio.discovery.presets import (
    DEFAULT_DISCOVERY_PAGE_SIZE,
    DEFAULT_DISCOVERY_PRESET,
    DEFAULT_DISCOVERY_REQUEST_TIMEOUT_SECONDS,
    candidate_path_for_preset,
    fetch_candidates_for_preset,
    load_discovery_preset,
)
from paper_radio.discovery.shortlist import (
    DEFAULT_SHORTLIST_LIMIT,
    read_candidate_shortlist_paper_ids,
    write_candidate_shortlist_job_manifest,
)
from paper_radio.discovery.source_fetch import SourceFetchError, fetch_paper_source, validate_full_text_source
from paper_radio.episodes.audit_capsule import (
    EpisodePublicationTransaction,
    finalize_audit_capsule,
    publish_staged_episode,
    stage_audit_capsule_evidence,
)
from paper_radio.episodes.history import find_episode_paper_usage
from paper_radio.episodes.manifest import create_episode_manifest, default_episode_id
from paper_radio.episodes.planning import (
    EpisodeJobPlan,
    write_episode_job_manifests,
    write_review_job_manifest,
)
from paper_radio.episodes.runner import run_episode, validate_reviews_ready
from paper_radio.episodes.selection import read_episode_selection_paper_ids, write_episode_selection_job_manifest
from paper_radio.memory.cards import apply_memory_update_file, memory_card_paths
from paper_radio.records.papers import (
    PaperRecord,
    load_paper_record,
    paper_json_path,
    paper_markdown_path,
    write_paper_record,
)
from paper_radio.validation.outputs import (
    OutputValidationError,
    validate_job_output,
    validate_review_file,
)

DEFAULT_DAILY_PAGE_SIZE = DEFAULT_DISCOVERY_PAGE_SIZE
DEFAULT_DAILY_MAX_CANDIDATES_PER_QUERY: int | None = None
DEFAULT_DAILY_REQUEST_TIMEOUT_SECONDS = DEFAULT_DISCOVERY_REQUEST_TIMEOUT_SECONDS

EpisodeAssembler = Callable[
    [Path, Path, str, str, list[str], str],
    tuple[EpisodeJobPlan, list[list[str]]],
]


@dataclass(frozen=True)
class DailyRunReport:
    run_date: str
    listing_date: str | None
    preset: str
    candidate_path: Path
    applied_assessment_job_ids: list[str]
    applied_assessment_paths: list[Path]
    applied_assessment_jobs_run: int
    applied_pool_path: Path | None
    applied_pool_counts: dict[str, int]
    candidate_shortlist_job_id: str | None
    candidate_shortlist_path: Path | None
    candidate_shortlist_job_run: bool
    shortlisted_paper_ids: list[str]
    episode_selection_job_id: str | None
    episode_selection_path: Path | None
    episode_selection_job_run: bool
    selected_paper_ids: list[str]
    fetched_source_paper_ids: list[str]
    episode_path: Path
    review_job_ids: list[str]
    memory_card_selection_job_id: str | None
    source_dossier_job_id: str
    research_ideas_job_id: str | None
    promote_memory_job_id: str | None
    episode_commands_run: int
    script_path: Path
    notebooklm_bundle_path: Path

    def to_dict(self) -> dict[str, object]:
        return {
            "run_date": self.run_date,
            "listing_date": self.listing_date,
            "preset": self.preset,
            "candidate_path": self.candidate_path.as_posix(),
            "applied_assessment_job_ids": self.applied_assessment_job_ids,
            "applied_assessment_paths": [
                path.as_posix() for path in self.applied_assessment_paths
            ],
            "applied_assessment_jobs_run": self.applied_assessment_jobs_run,
            "applied_pool_path": (
                self.applied_pool_path.as_posix() if self.applied_pool_path else None
            ),
            "applied_pool_counts": self.applied_pool_counts,
            "candidate_shortlist_job_id": self.candidate_shortlist_job_id,
            "candidate_shortlist_path": (
                self.candidate_shortlist_path.as_posix() if self.candidate_shortlist_path else None
            ),
            "candidate_shortlist_job_run": self.candidate_shortlist_job_run,
            "shortlisted_paper_ids": self.shortlisted_paper_ids,
            "episode_selection_job_id": self.episode_selection_job_id,
            "episode_selection_path": (
                self.episode_selection_path.as_posix() if self.episode_selection_path else None
            ),
            "episode_selection_job_run": self.episode_selection_job_run,
            "selected_paper_ids": self.selected_paper_ids,
            "fetched_source_paper_ids": self.fetched_source_paper_ids,
            "episode_path": self.episode_path.as_posix(),
            "review_job_ids": self.review_job_ids,
            "memory_card_selection_job_id": self.memory_card_selection_job_id,
            "source_dossier_job_id": self.source_dossier_job_id,
            "research_ideas_job_id": self.research_ideas_job_id,
            "promote_memory_job_id": self.promote_memory_job_id,
            "episode_commands_run": self.episode_commands_run,
            "script_path": self.script_path.as_posix(),
            "notebooklm_bundle_path": self.notebooklm_bundle_path.as_posix(),
        }


def default_daily_title(listing_date: str) -> str:
    preset = load_discovery_preset(PROJECT_ROOT, DEFAULT_DISCOVERY_PRESET)
    return preset.title_for_listing_date(listing_date)


def _remove_path(path: Path) -> None:
    if path.is_symlink():
        path.unlink()
    elif path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def _validated_owned_date_directory(
    root: Path,
    base_parts: tuple[str, ...],
    run_date: str,
    label: str,
) -> Path:
    run_date = validate_run_date(run_date)
    resolved_root = root.resolve()
    base = resolved_root.joinpath(*base_parts)
    date_directory = base / run_date
    try:
        if base.is_symlink() or base.exists() and not base.is_dir():
            raise RuntimeError(f"owned base is redirected or not a directory: {base}")
        if base.resolve(strict=False) != base:
            raise RuntimeError(f"owned base resolves unexpectedly: {base}")
        if date_directory.is_symlink() or date_directory.exists() and not date_directory.is_dir():
            raise RuntimeError(f"date directory is redirected or not a directory: {date_directory}")
        if date_directory.resolve(strict=False) != date_directory:
            raise RuntimeError(f"date directory resolves unexpectedly: {date_directory}")
    except (OSError, RuntimeError) as error:
        raise RuntimeError(f"{label} namespace is unsafe") from error
    return date_directory


def _remove_owned_leaf(parent: Path, leaf_name: str, label: str) -> None:
    leaf_name = validate_safe_path_segment(leaf_name, f"{label} leaf")
    path = parent / leaf_name
    if path.is_symlink():
        path.unlink()
        return
    try:
        if path.resolve(strict=False) != path:
            raise RuntimeError(f"owned leaf resolves unexpectedly: {path}")
    except (OSError, RuntimeError) as error:
        raise RuntimeError(f"{label} target is unsafe") from error
    _remove_path(path)


def _remove_candidate_batch(root: Path, path: Path, run_date: str) -> None:
    date_directory = _validated_owned_date_directory(
        root,
        ("data", "candidates"),
        run_date,
        "candidate cleanup",
    )
    candidate_path = resolve_project_path(root.resolve(), path)
    try:
        candidate_parent = candidate_path.parent.resolve(strict=False)
    except (OSError, RuntimeError) as error:
        raise RuntimeError("candidate cleanup path is unsafe") from error
    if candidate_parent != date_directory:
        raise RuntimeError(f"candidate cleanup path is outside its owned date directory: {path}")
    candidate_name = validate_safe_path_segment(candidate_path.name, "candidate cleanup filename")
    _remove_owned_leaf(date_directory, candidate_name, "candidate cleanup")
    _remove_owned_leaf(date_directory, Path(candidate_name).with_suffix(".md").name, "candidate cleanup")


def _candidate_paper_ids(candidate_path: Path) -> list[str]:
    return [validate_artifact_paper_id(candidate["paper_id"]) for candidate in read_json(candidate_path)]


def _existing_candidate_paper_ids(candidate_path: Path) -> list[str]:
    if not candidate_path.exists():
        return []
    try:
        return _candidate_paper_ids(candidate_path)
    except (KeyError, OSError, TypeError, UnicodeError, ValueError):
        return []


def _runtime_cleanup_directory_flags() -> int:
    unsupported_message = (
        "Runtime candidate descriptor-anchored cleanup is unavailable on this platform; "
        "O_DIRECTORY, O_NOFOLLOW, and open/unlink dir_fd support are required"
    )
    directory_flag = getattr(os, "O_DIRECTORY", None)
    nofollow_flag = getattr(os, "O_NOFOLLOW", None)
    open_function = getattr(os, "open", None)
    unlink_function = getattr(os, "unlink", None)
    supports_dir_fd = getattr(os, "supports_dir_fd", set())
    if not isinstance(directory_flag, int) or not isinstance(nofollow_flag, int):
        raise RuntimeError(unsupported_message)
    if (
        not callable(open_function)
        or not callable(unlink_function)
        or not isinstance(supports_dir_fd, (set, frozenset))
        or open_function not in supports_dir_fd
        or unlink_function not in supports_dir_fd
    ):
        raise RuntimeError(unsupported_message)
    return (
        os.O_RDONLY
        | directory_flag
        | nofollow_flag
        | getattr(os, "O_CLOEXEC", 0)
    )


def _remove_runtime_candidate_artifacts(root: Path, paper_ids: list[str]) -> None:
    owned_relative_directories = (
        Path("data"),
        Path("data/papers"),
        Path("data/papers/pdfs"),
        Path("data/papers/fulltext"),
        Path("data/reviews"),
    )
    directory_flags = _runtime_cleanup_directory_flags()
    opened_descriptors: list[int] = []
    try:
        try:
            root_descriptor = os.open(root, directory_flags)
        except OSError as error:
            raise RuntimeError(
                f"Candidate cleanup project root is not a safe directory: {root}"
            ) from error
        opened_descriptors.append(root_descriptor)
        descriptors: dict[Path, int | None] = {Path(): root_descriptor}
        for relative_directory in owned_relative_directories:
            parent_descriptor = descriptors.get(relative_directory.parent)
            if parent_descriptor is None:
                descriptors[relative_directory] = None
                continue
            try:
                descriptor = os.open(
                    relative_directory.name,
                    directory_flags,
                    dir_fd=parent_descriptor,
                )
            except FileNotFoundError:
                descriptors[relative_directory] = None
                continue
            except OSError as error:
                raise RuntimeError(
                    "Candidate cleanup owned artifact directory is unsafe: "
                    f"{relative_directory.as_posix()}"
                ) from error
            opened_descriptors.append(descriptor)
            try:
                if not stat.S_ISDIR(os.fstat(descriptor).st_mode):
                    raise RuntimeError(
                        "Candidate cleanup owned artifact directory is not a directory: "
                        f"{relative_directory.as_posix()}"
                    )
            except OSError as error:
                raise RuntimeError(
                    "Candidate cleanup cannot inspect owned artifact directory: "
                    f"{relative_directory.as_posix()}"
                ) from error
            descriptors[relative_directory] = descriptor

        for paper_id in paper_ids:
            paper_id = validate_artifact_paper_id(paper_id)
            for owned_directory, filename in (
                (Path("data/papers"), f"{paper_id}.json"),
                (Path("data/papers"), f"{paper_id}.md"),
                (Path("data/papers/pdfs"), f"{paper_id}.pdf"),
                (Path("data/papers/fulltext"), f"{paper_id}.txt"),
                (Path("data/reviews"), f"{paper_id}.json"),
            ):
                descriptor = descriptors[owned_directory]
                if descriptor is None:
                    continue
                filename = validate_safe_path_segment(
                    filename,
                    "runtime candidate artifact filename",
                )
                try:
                    os.unlink(filename, dir_fd=descriptor)
                except FileNotFoundError:
                    continue
                except OSError as error:
                    raise RuntimeError(
                        "Cannot safely clean runtime candidate artifact: "
                        f"{owned_directory.as_posix()}/{filename}"
                    ) from error
    finally:
        for descriptor in reversed(opened_descriptors):
            try:
                os.close(descriptor)
            except OSError:
                pass


def _validate_applied_artifact_namespace(output_name: str) -> str:
    try:
        return validate_safe_path_segment(output_name, "applied artifact namespace")
    except ValueError as error:
        raise ValueError(f"Unsafe applied artifact namespace: {output_name!r}") from error


def _validated_applied_candidate_namespace(
    root: Path,
    candidate_path: Path,
    run_date: str,
) -> str:
    try:
        namespace = _applied_artifact_namespace(root, candidate_path, run_date)
    except ValueError as error:
        raise ValueError(
            f"Unsafe applied artifact namespace for candidate path: {candidate_path}"
        ) from error
    return _validate_applied_artifact_namespace(namespace)


def _remove_applied_triage_artifacts(
    root: Path,
    run_date: str,
    output_name: str,
) -> None:
    run_date = validate_run_date(run_date)
    output_name = _validate_applied_artifact_namespace(output_name)
    owned_specs = (
        ("applied-assessments", output_name),
        ("applied-pools", f"{output_name}.json"),
        ("shortlists", f"{output_name}.json"),
        ("evidence", f"{output_name}.json"),
    )
    targets = [
        (
            _validated_owned_date_directory(
                root,
                ("data", "triage", base_name),
                run_date,
                "applied cleanup",
            ),
            leaf_name,
        )
        for base_name, leaf_name in owned_specs
    ]
    for parent, leaf_name in targets:
        _remove_owned_leaf(parent, leaf_name, "applied cleanup")


def _ensure_candidate_batch(
    root: Path,
    run_date: str,
    candidate_date: str | None,
    announcement_batch: AnnouncementBatch | None,
    page_size: int,
    max_candidates_per_query: int | None,
    request_timeout_seconds: float,
    fresh: bool,
    preset_name: str,
    candidate_path: Path | None,
) -> tuple[Path, bool]:
    if candidate_path is not None:
        return resolve_project_path(root, candidate_path), True
    preset = load_discovery_preset(root, preset_name)
    resolved_candidate_path = candidate_path_for_preset(root, preset, run_date)
    if fresh:
        _remove_candidate_batch(root, resolved_candidate_path, run_date)
    if resolved_candidate_path.exists() and not fresh:
        return resolved_candidate_path, True
    fetched_paths = fetch_candidates_for_preset(
        root,
        preset,
        run_date=run_date,
        candidate_date=candidate_date,
        announcement_batch=announcement_batch,
        page_size=page_size,
        max_candidates_per_query=max_candidates_per_query,
        request_timeout_seconds=request_timeout_seconds,
    )
    return fetched_paths.json_path, False


def _ensure_agent_output(
    *,
    root: Path,
    manifest_kind: str,
    job_id: str,
    output_path: Path,
    agent: str,
    fresh: bool,
) -> bool:
    if fresh:
        _remove_path(output_path)
    manifest_path = manifest_path_for_kind(root, manifest_kind)
    job = find_job(manifest_path, job_id)
    job_run = False
    if output_path.exists():
        try:
            validate_job_output(root, job)
        except OutputValidationError:
            _remove_path(output_path)
    if not output_path.exists():
        run_job(manifest_path, job_id, agent, root=root)
        job_run = True
    validate_job_output(root, job)
    if not job_run:
        record_reused_job(root, manifest_path, job_id, agent)
    return job_run


def _ensure_sources(root: Path, paper_ids: list[str]) -> list[str]:
    fetched_paper_ids: list[str] = []
    for paper_id in paper_ids:
        paper = load_paper_record(root, paper_id)
        try:
            validate_full_text_source(root, paper)
        except (RuntimeError, SourceFetchError):
            fetch_paper_source(root, paper_id)
            fetched_paper_ids.append(paper_id)
    return fetched_paper_ids


def _ensure_reviews(root: Path, paper_ids: list[str], agent: str) -> None:
    manifest_path = manifest_path_for_kind(root, "review")
    for paper_id in paper_ids:
        job_id = f"review-{paper_id}"
        try:
            validate_review_file(root, paper_id)
            record_reused_job(root, manifest_path, job_id, agent)
            continue
        except OutputValidationError:
            pass
        run_job(manifest_path, job_id, agent, root=root)


def _ensure_candidate_shortlist(
    root: Path,
    candidate_path: Path,
    episode_type: str,
    agent: str,
    fresh: bool,
    identity_date: str | None = None,
) -> tuple[str, Path, bool, list[str]]:
    plan = write_candidate_shortlist_job_manifest(
        root,
        candidate_path,
        max_selected=DEFAULT_SHORTLIST_LIMIT,
        episode_type=episode_type,
        identity_date=identity_date,
    )
    output_path = resolve_project_path(root, plan.output_path)
    job_run = _ensure_agent_output(
        root=root,
        manifest_kind="candidate_shortlist",
        job_id=plan.job_id,
        output_path=output_path,
        agent=agent,
        fresh=fresh,
    )
    return plan.job_id, output_path, job_run, read_candidate_shortlist_paper_ids(output_path)


def _ensure_applied_pool(
    root: Path,
    candidate_path: Path,
    run_date: str,
    agent: str,
    fresh: bool,
) -> tuple[AppliedPoolSummary, list[AppliedAssessmentPlan], int]:
    plans = write_applied_assessment_job_manifests(
        root,
        candidate_path,
        run_date=run_date,
    )
    if not plans:
        raise RuntimeError(f"No applied assessment jobs were planned for daily run {run_date}")
    jobs_run = 0
    assessment_paths: list[Path] = []
    for plan in plans:
        output_path = resolve_project_path(root, plan.output_path)
        assessment_paths.append(output_path)
        jobs_run += int(
            _ensure_agent_output(
                root=root,
                manifest_kind="applied_candidate_assessment",
                job_id=plan.job_id,
                output_path=output_path,
                agent=agent,
                fresh=fresh,
            )
        )
    summary = build_applied_candidate_pool(
        root,
        candidate_path,
        assessment_paths,
        run_date=run_date,
    )
    return summary, plans, jobs_run


def _ensure_applied_shortlist(
    root: Path,
    pool: AppliedPoolSummary,
    episode_type: str,
    agent: str,
    fresh: bool,
    identity_date: str | None = None,
) -> tuple[str, Path, bool, list[str]]:
    plan = write_applied_shortlist_job_manifest(
        root,
        pool.pool_path,
        list(pool.assessment_paths),
        episode_type=episode_type,
        identity_date=identity_date,
    )
    output_path = resolve_project_path(root, plan.output_path)
    job_run = _ensure_agent_output(
        root=root,
        manifest_kind="applied_candidate_shortlist",
        job_id=plan.job_id,
        output_path=output_path,
        agent=agent,
        fresh=fresh,
    )
    return (
        plan.job_id,
        output_path,
        job_run,
        read_applied_shortlist_paper_ids(output_path),
    )


def _stage_shortlisted_candidates_for_review(
    root: Path,
    candidate_path: Path,
    paper_ids: list[str],
    *,
    exclude_episode_path: Path | None = None,
    dedupe_against_episode_manifests: bool = False,
) -> list[str]:
    candidates = read_json(candidate_path)
    if not isinstance(candidates, list):
        raise ValueError(f"Expected candidate list in {candidate_path}")
    candidates_by_id: dict[str, dict[str, object]] = {}
    for candidate in candidates:
        if not isinstance(candidate, dict):
            raise ValueError(f"Expected candidate object in {candidate_path}")
        candidate_paper_id = validate_artifact_paper_id(candidate.get("paper_id"))
        candidates_by_id[candidate_paper_id] = candidate

    used_paper_ids = (
        set(find_episode_paper_usage(root, exclude_episode_path=exclude_episode_path))
        if dedupe_against_episode_manifests
        else set()
    )
    review_paper_ids: list[str] = []
    missing_paper_ids: list[str] = []
    for raw_paper_id in paper_ids:
        paper_id = validate_artifact_paper_id(raw_paper_id)
        if paper_id in used_paper_ids:
            continue
        candidate = candidates_by_id.get(paper_id)
        if candidate is None:
            missing_paper_ids.append(paper_id)
            continue
        paper = PaperRecord.from_dict(candidate)
        write_paper_record(root, PaperRecord.from_dict({**paper.to_dict(), "status": "shortlisted"}))
        review_paper_ids.append(paper_id)
    if missing_paper_ids:
        raise RuntimeError(f"Shortlisted paper IDs are missing from candidate batch: {', '.join(missing_paper_ids)}")
    return review_paper_ids


def _ensure_episode_selection(
    root: Path,
    episode_path: Path,
    episode_id: str,
    title: str,
    episode_type: str,
    paper_ids: list[str],
    max_selected: int,
    agent: str,
    fresh: bool,
) -> tuple[str, Path, bool, list[str]]:
    plan = write_episode_selection_job_manifest(
        root=root,
        episode_path=episode_path.as_posix(),
        episode_id=episode_id,
        title=title,
        episode_type=episode_type,
        paper_ids=paper_ids,
        max_selected=max_selected,
    )
    output_path = resolve_project_path(root, plan.output_path)
    job_run = _ensure_agent_output(
        root=root,
        manifest_kind="episode_selection",
        job_id=plan.job_id,
        output_path=output_path,
        agent=agent,
        fresh=fresh,
    )
    return plan.job_id, output_path, job_run, read_episode_selection_paper_ids(output_path)


def _ensure_episode_is_unpublished(root: Path, episode_path: Path) -> None:
    resolved_root = root.resolve()
    final_episode = resolved_root / episode_path
    if root.is_symlink() or final_episode.is_symlink():
        raise RuntimeError(f"Final episode path is unsafe because it contains a symlink: {final_episode}")
    try:
        if final_episode.resolve(strict=False) != final_episode:
            raise RuntimeError(f"Final episode path resolves unexpectedly: {final_episode}")
    except OSError as error:
        raise RuntimeError(f"Final episode path is unsafe: {final_episode}") from error
    if final_episode.exists():
        raise FileExistsError(
            f"Episode is already published at {final_episode}; use explicit replacement to change it"
        )


def _declared_episode_input_paths(root: Path, paper_ids: list[str]) -> list[Path]:
    declared: list[Path] = []
    seen: set[Path] = set()
    for paper_id in paper_ids:
        paper = load_paper_record(root, paper_id)
        paths = [
            paper_json_path(root, paper_id),
            paper_markdown_path(root, paper_id),
            root / "data" / "reviews" / f"{paper_id}.json",
        ]
        for optional_path in (paper.local_pdf_path, paper.full_text_path):
            if optional_path:
                paths.append(resolve_project_path(root, optional_path))
        for path in paths:
            try:
                relative = path.relative_to(root)
            except ValueError as error:
                raise RuntimeError(
                    f"Declared episode input for {paper_id} is outside the project root: {path}"
                ) from error
            if relative not in seen:
                seen.add(relative)
                declared.append(relative)
    return declared


def _candidate_universe_receipt_path(candidate_path: Path) -> Path:
    return candidate_path.with_suffix(".universe.json")


def _stage_usage_provenance_inputs(
    transaction: EpisodePublicationTransaction,
    usage_log_path: Path,
) -> None:
    declared: list[Path] = []
    seen: set[Path] = set()
    for record in load_jsonl(usage_log_path):
        manifest_path = resolve_project_path(
            transaction.staging_root,
            str(record["manifest_path"]),
        )
        job = find_job(manifest_path, str(record["job_id"]))
        raw_paths = job.get("input_paths", [])
        path_values = list(raw_paths) if isinstance(raw_paths, list) else []
        path_values.append(job.get("output_path"))
        for field in (
            "bundle_output_path",
            "memory_note_path",
            "research_ideas_markdown_path",
        ):
            path_values.append(job.get(field))
        for value in path_values:
            if not isinstance(value, str) or not value:
                continue
            staged_path = resolve_project_path(transaction.staging_root, value)
            try:
                relative = staged_path.relative_to(transaction.staging_root)
            except ValueError as error:
                raise RuntimeError(f"Usage provenance path is outside staged project: {value}") from error
            if staged_path.exists() or relative in seen:
                continue
            source_path = transaction.project_root / relative
            if source_path.exists():
                seen.add(relative)
                declared.append(relative)
    if declared:
        transaction.copy_inputs(declared)


def _reconcile_published_episode_state(root: Path, episode_path: Path) -> None:
    episode = root / episode_path
    manifest_path = episode / "manifest.json"
    angle_path = episode / "episode_angle.json"
    if not manifest_path.is_file() or not angle_path.is_file():
        return
    manifest = read_json(manifest_path)
    angle = read_json(angle_path)
    if not isinstance(manifest, dict) or not isinstance(angle, dict):
        raise RuntimeError(f"Published episode state is malformed for {episode_path}")
    episode_id = str(manifest.get("episode_id", ""))
    if not episode_id or angle.get("episode_id") != episode_id:
        raise RuntimeError(f"Published episode angle does not match manifest for {episode_path}")
    upsert_jsonl_by_key(
        root / "data" / "series" / "episode_angles.jsonl",
        [angle],
        key="episode_id",
    )
    memory_update_path = episode / "memory_update.json"
    if memory_update_path.is_file():
        episode_relative = episode_path.as_posix()
        apply_memory_update_file(
            root,
            {
                "episode_id": episode_id,
                "output_path": f"{episode_relative}/memory_update.json",
                "memory_note_path": f"{episode_relative}/memory_note.md",
                "bundle_output_path": f"{episode_relative}/notebooklm_bundle/research_dossier.md",
            },
        )


def _assemble_staged_episode(
    staging_root: Path,
    episode_path: Path,
    title: str,
    episode_type: str,
    selected_paper_ids: list[str],
    agent: str,
) -> tuple[EpisodeJobPlan, list[list[str]]]:
    create_episode_manifest(
        root=staging_root,
        episode_path=episode_path.as_posix(),
        title=title,
        episode_type=episode_type,
        paper_ids=selected_paper_ids,
    )
    plan = write_episode_job_manifests(
        staging_root,
        episode_path.as_posix(),
        review_source="episode_capsule",
    )
    commands = run_episode(
        episode_path.as_posix(),
        agent,
        root=staging_root,
        reviews_already_recorded=True,
    )
    return plan, commands


def run_daily(
    root: Path = PROJECT_ROOT,
    run_date: str = "",
    page_size: int = DEFAULT_DAILY_PAGE_SIZE,
    max_candidates_per_query: int | None = DEFAULT_DAILY_MAX_CANDIDATES_PER_QUERY,
    request_timeout_seconds: float = DEFAULT_DAILY_REQUEST_TIMEOUT_SECONDS,
    episode_slug: str | None = None,
    title: str | None = None,
    episode_type: str | None = None,
    agent: str = "codex",
    fresh: bool = False,
    preset_name: str = DEFAULT_DISCOVERY_PRESET,
    candidate_path: Path | None = None,
    candidate_date: str | None = None,
    episode_paper_limit: int | None = None,
    skip_enrichment: bool = False,
    listing_date: str | None = None,
    episode_assembler: EpisodeAssembler | None = None,
) -> DailyRunReport:
    run_date = validate_run_date(run_date)
    if listing_date is not None and candidate_date is not None:
        raise ValueError("listing_date and candidate_date are mutually exclusive")
    if listing_date is None and candidate_path is None:
        raise ValueError("run_daily requires listing_date unless candidate_path is supplied")
    if listing_date is not None and max_candidates_per_query is not None:
        raise ValueError("max_candidates_per_query cannot be used with listing_date")

    announcement_batch = None
    if listing_date is not None:
        listing_date = validate_run_date(listing_date)
        schedule_path = root / "config" / "arxiv_announcement_schedule.yaml"
        if not schedule_path.exists():
            schedule_path = PROJECT_ROOT / "config" / "arxiv_announcement_schedule.yaml"
        announcement_batch = resolve_announcement_batch(schedule_path, listing_date)
    identity_date = listing_date or run_date
    preset = load_discovery_preset(root, preset_name)
    applied_artifact_namespace: str | None = None
    if preset.name == "applied":
        namespace_source = (
            _validated_applied_candidate_namespace(root, candidate_path, identity_date)
            if candidate_path is not None
            else preset.output_name
        )
        applied_artifact_namespace = _validate_applied_artifact_namespace(
            namespace_source
        )
    selected_episode_slug = validate_safe_path_segment(
        episode_slug if episode_slug is not None else preset.default_episode_slug,
        "episode_slug",
    )
    selected_episode_type = episode_type or preset.default_episode_type
    selected_title = title or preset.title_for_listing_date(identity_date)
    episode_path = Path("episodes") / identity_date / selected_episode_slug
    _ensure_episode_is_unpublished(root, episode_path)
    if candidate_path is not None:
        _candidate_paper_ids(resolve_project_path(root, candidate_path))

    if fresh:
        if preset.name == "applied" and candidate_path is None:
            if applied_artifact_namespace is None:
                raise AssertionError("Applied artifact namespace was validated")
            existing_candidate_path = candidate_path_for_preset(root, preset, identity_date)
            _remove_runtime_candidate_artifacts(
                root,
                _existing_candidate_paper_ids(existing_candidate_path),
            )
            _remove_applied_triage_artifacts(
                root,
                identity_date,
                applied_artifact_namespace,
            )

    resolved_candidate_path, reused_candidate_batch = _ensure_candidate_batch(
        root=root,
        run_date=identity_date,
        candidate_date=candidate_date,
        announcement_batch=announcement_batch,
        page_size=page_size,
        max_candidates_per_query=max_candidates_per_query,
        request_timeout_seconds=request_timeout_seconds,
        fresh=fresh,
        preset_name=preset_name,
        candidate_path=candidate_path,
    )
    if preset.name == "applied":
        applied_artifact_namespace = _validated_applied_candidate_namespace(
            root,
            resolved_candidate_path,
            identity_date,
        )
    candidate_paper_ids = _candidate_paper_ids(resolved_candidate_path)
    if fresh:
        _remove_runtime_candidate_artifacts(root, candidate_paper_ids)
        if preset.name == "applied" and candidate_path is not None:
            if applied_artifact_namespace is None:
                raise AssertionError("Applied artifact namespace was validated")
            _remove_applied_triage_artifacts(
                root,
                identity_date,
                applied_artifact_namespace,
            )
    if not candidate_paper_ids:
        raise RuntimeError(f"No candidate papers were pulled for daily run {run_date}")

    minimum_candidate_pool_size = min(DEFAULT_SHORTLIST_LIMIT, preset.min_candidates)
    if len(candidate_paper_ids) < minimum_candidate_pool_size:
        raise RuntimeError(
            f"Candidate pool too small for daily run {run_date}: "
            f"pulled {len(candidate_paper_ids)} papers, need at least {minimum_candidate_pool_size}"
        )

    if preset.name == "applied":
        pool, assessment_plans, assessment_jobs_run = _ensure_applied_pool(
            root,
            resolved_candidate_path,
            identity_date,
            agent,
            fresh,
        )
        triage_candidate_path = pool.pool_path
        if not skip_enrichment:
            enrich_candidate_batch(
                root,
                triage_candidate_path,
                fresh=fresh,
                include_hf=True,
            )
        shortlist_result = _ensure_applied_shortlist(
            root,
            pool,
            selected_episode_type,
            agent,
            fresh,
            identity_date=identity_date,
        )
    else:
        pool = None
        assessment_plans = []
        assessment_jobs_run = 0
        triage_candidate_path = resolved_candidate_path
        if not skip_enrichment:
            enrich_candidate_batch(
                root,
                triage_candidate_path,
                fresh=fresh,
                include_hf=True,
            )
        shortlist_result = _ensure_candidate_shortlist(
            root,
            triage_candidate_path,
            selected_episode_type,
            agent,
            fresh,
            identity_date=identity_date,
        )

    candidate_shortlist_job_id, candidate_shortlist_path, candidate_shortlist_job_run, shortlisted_paper_ids = (
        shortlist_result
    )
    review_candidate_paper_ids = _stage_shortlisted_candidates_for_review(
        root,
        triage_candidate_path,
        shortlisted_paper_ids,
        exclude_episode_path=episode_path,
        dedupe_against_episode_manifests=reused_candidate_batch,
    )
    if not review_candidate_paper_ids:
        raise RuntimeError(f"No papers were selected for review for daily run {run_date}")

    fetched_source_paper_ids = _ensure_sources(root, review_candidate_paper_ids)
    write_review_job_manifest(root, review_candidate_paper_ids)
    _ensure_reviews(root, review_candidate_paper_ids, agent)
    validate_reviews_ready(root, review_candidate_paper_ids)

    max_selected = (
        len(review_candidate_paper_ids)
        if episode_paper_limit is None or episode_paper_limit <= 0
        else min(episode_paper_limit, len(review_candidate_paper_ids))
    )
    episode_id = default_episode_id(episode_path.as_posix())
    publication_run_id = (
        f"{identity_date}-{selected_episode_slug[:64]}-{uuid.uuid4().hex}"
    )
    publication_staging_root = root / ".paper-radio" / "staging" / publication_run_id
    assembler = episode_assembler or _assemble_staged_episode
    try:
        transaction = EpisodePublicationTransaction(root, publication_run_id)
        transaction.copy_inputs(memory_card_paths(root))
        candidate_universe_path = _candidate_universe_receipt_path(resolved_candidate_path)
        declared_inputs = _declared_episode_input_paths(root, review_candidate_paper_ids)
        declared_inputs.append(candidate_universe_path.relative_to(root))
        runtime_manifests = root / "agent_jobs" / "manifests"
        if runtime_manifests.exists():
            declared_inputs.append(runtime_manifests.relative_to(root))
        transaction.copy_inputs(declared_inputs)
        (
            episode_selection_job_id,
            staged_episode_selection_path,
            episode_selection_job_run,
            selected_review_paper_ids,
        ) = _ensure_episode_selection(
            root=transaction.staging_root,
            episode_path=episode_path,
            episode_id=episode_id,
            title=selected_title,
            episode_type=selected_episode_type,
            paper_ids=review_candidate_paper_ids,
            max_selected=max_selected,
            agent=agent,
            fresh=fresh,
        )
        if not selected_review_paper_ids:
            raise RuntimeError(f"No papers were selected for episode for daily run {run_date}")
        stage_audit_capsule_evidence(
            transaction.staging_root,
            episode_path,
            candidate_universe_path.relative_to(root),
            review_candidate_paper_ids,
            staged_episode_selection_path,
        )
        episode_plan, episode_commands = assembler(
            transaction.staging_root,
            episode_path,
            selected_title,
            selected_episode_type,
            selected_review_paper_ids,
            agent,
        )
        recorder = active_agent_usage()
        if recorder is not None:
            usage_summary, staged_usage_log_path = recorder.snapshot_for_project(
                transaction.staging_root
            )
            _stage_usage_provenance_inputs(transaction, staged_usage_log_path)
            finalize_audit_capsule(
                transaction.staging_root,
                episode_path,
                usage_summary,
                staged_usage_log_path,
                agent,
            )
        publish_staged_episode(
            root,
            transaction.staged_episode(episode_path),
            episode_path,
        )
        _reconcile_published_episode_state(root, episode_path)
    except Exception as error:
        staging_status = (
            f"staging preserved at {publication_staging_root}"
            if publication_staging_root.exists() or publication_staging_root.is_symlink()
            else f"staging was not created at {publication_staging_root}"
        )
        raise RuntimeError(
            f"Daily episode assembly or publication failed; {staging_status}: {error}"
        ) from error
    episode_selection_path = root / episode_path / staged_episode_selection_path.name

    return DailyRunReport(
        run_date=run_date,
        listing_date=listing_date,
        preset=preset_name,
        candidate_path=resolved_candidate_path,
        applied_assessment_job_ids=[plan.job_id for plan in assessment_plans],
        applied_assessment_paths=(
            [resolve_project_path(root, path) for path in pool.assessment_paths]
            if pool is not None
            else []
        ),
        applied_assessment_jobs_run=assessment_jobs_run,
        applied_pool_path=pool.pool_path if pool is not None else None,
        applied_pool_counts=dict(pool.counts) if pool is not None else {},
        candidate_shortlist_job_id=candidate_shortlist_job_id,
        candidate_shortlist_path=candidate_shortlist_path,
        candidate_shortlist_job_run=candidate_shortlist_job_run,
        shortlisted_paper_ids=shortlisted_paper_ids,
        episode_selection_job_id=episode_selection_job_id,
        episode_selection_path=episode_selection_path,
        episode_selection_job_run=episode_selection_job_run,
        selected_paper_ids=selected_review_paper_ids,
        fetched_source_paper_ids=fetched_source_paper_ids,
        episode_path=episode_path,
        review_job_ids=episode_plan.review_job_ids,
        memory_card_selection_job_id=episode_plan.memory_card_selection_job_id,
        source_dossier_job_id=episode_plan.source_dossier_job_id,
        research_ideas_job_id=episode_plan.research_ideas_job_id,
        promote_memory_job_id=episode_plan.promote_memory_job_id,
        episode_commands_run=len(episode_commands),
        script_path=episode_path / "script.json",
        notebooklm_bundle_path=episode_path / "notebooklm_bundle" / "research_dossier.md",
    )
