import shutil
from dataclasses import dataclass
from pathlib import Path

from paper_radio.agents.contracts import manifest_path_for_kind
from paper_radio.agents.jobs import find_job
from paper_radio.agents.runner import run_job
from paper_radio.core.config import PROJECT_ROOT
from paper_radio.core.io import read_json
from paper_radio.core.paths import resolve_project_path
from paper_radio.discovery.applied_domains import DEFAULT_APPLIED_DOMAIN_PRESETS
from paper_radio.discovery.candidate_sources import (
    CandidateSourceRequest,
    candidate_path_for_source,
    default_episode_paper_limit_for_source,
    fetch_candidate_source,
)
from paper_radio.discovery.source_fetch import SourceFetchError, fetch_paper_source, validate_full_text_source
from paper_radio.episodes.history import find_episode_paper_usage
from paper_radio.episodes.manifest import create_episode_manifest, default_episode_id
from paper_radio.episodes.planning import write_episode_job_manifests, write_review_job_manifest
from paper_radio.episodes.runner import run_episode, validate_reviews_ready
from paper_radio.episodes.selection import read_episode_selection_paper_ids, write_episode_selection_job_manifest
from paper_radio.records.papers import PaperRecord, load_paper_record, write_paper_record
from paper_radio.triage.planning import TriageJobPlan, write_triage_job_manifest
from paper_radio.triage.promotion import promote_triage_results
from paper_radio.triage.records import SELECTED_TRIAGE_DECISIONS, normalize_triage_decision, triage_score
from paper_radio.triage.shortlist import (
    DEFAULT_SHORTLIST_LIMIT,
    read_candidate_shortlist_paper_ids,
    write_candidate_shortlist_job_manifest,
)
from paper_radio.validation.outputs import (
    OutputValidationError,
    load_valid_triage_record,
    validate_job_output,
    validate_review_file,
)

DEFAULT_DAILY_CATEGORIES = ("cs.LG", "cs.CL", "cs.AI")
DEFAULT_DAILY_MAX_RESULTS = 10
DEFAULT_EPISODE_SLUG = "01_frontier_ml_roundup"
DEFAULT_EPISODE_TYPE = "frontier_ml_roundup"
DEFAULT_CANDIDATE_SOURCE = "arxiv"
DEFAULT_APPLIED_KEEP_RESULTS = 10
DEFAULT_APPLIED_PAGE_SIZE = 0
DEFAULT_APPLIED_PAGE_DELAY_SECONDS = 0.0


@dataclass(frozen=True)
class DailyRunReport:
    run_date: str
    candidate_source: str
    candidate_path: Path
    candidate_shortlist_job_id: str | None
    candidate_shortlist_path: Path | None
    candidate_shortlist_job_run: bool
    shortlisted_paper_ids: list[str]
    episode_selection_job_id: str | None
    episode_selection_path: Path | None
    episode_selection_job_run: bool
    triage_job_ids: list[str]
    triage_job_ids_run: list[str]
    promoted_paper_ids: list[str]
    skipped_paper_ids: list[str]
    unrecognized_paper_ids: list[str]
    fetched_source_paper_ids: list[str]
    episode_path: Path
    review_job_ids: list[str]
    source_dossier_job_id: str
    research_ideas_job_id: str | None
    promote_memory_job_id: str | None
    episode_commands_run: int
    script_path: Path
    notebooklm_bundle_path: Path

    def to_dict(self) -> dict[str, object]:
        return {
            "run_date": self.run_date,
            "candidate_source": self.candidate_source,
            "candidate_path": self.candidate_path.as_posix(),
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
            "triage_job_ids": self.triage_job_ids,
            "triage_job_ids_run": self.triage_job_ids_run,
            "promoted_paper_ids": self.promoted_paper_ids,
            "skipped_paper_ids": self.skipped_paper_ids,
            "unrecognized_paper_ids": self.unrecognized_paper_ids,
            "fetched_source_paper_ids": self.fetched_source_paper_ids,
            "episode_path": self.episode_path.as_posix(),
            "review_job_ids": self.review_job_ids,
            "source_dossier_job_id": self.source_dossier_job_id,
            "research_ideas_job_id": self.research_ideas_job_id,
            "promote_memory_job_id": self.promote_memory_job_id,
            "episode_commands_run": self.episode_commands_run,
            "script_path": self.script_path.as_posix(),
            "notebooklm_bundle_path": self.notebooklm_bundle_path.as_posix(),
        }


def default_daily_title(run_date: str) -> str:
    return f"Frontier ML roundup for {run_date}"


def _remove_path(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def _remove_candidate_batch(path: Path) -> None:
    _remove_path(path)
    _remove_path(path.with_suffix(".md"))


def _candidate_paper_ids(candidate_path: Path) -> list[str]:
    return [str(candidate["paper_id"]) for candidate in read_json(candidate_path)]


def _remove_candidate_artifacts(root: Path, paper_ids: list[str]) -> None:
    for paper_id in paper_ids:
        for path in (
            root / "data" / "triage" / f"{paper_id}.json",
            root / "data" / "papers" / f"{paper_id}.json",
            root / "data" / "papers" / f"{paper_id}.md",
            root / "data" / "papers" / "pdfs" / f"{paper_id}.pdf",
            root / "data" / "papers" / "fulltext" / f"{paper_id}.txt",
            root / "data" / "reviews" / f"{paper_id}.json",
        ):
            _remove_path(path)


def _triage_output_paths(root: Path, triage_plan: TriageJobPlan) -> dict[str, Path]:
    if triage_plan.output_paths:
        return {
            job_id: resolve_project_path(root, output_path)
            for job_id, output_path in triage_plan.output_paths.items()
        }
    unsupported_job_ids = [job_id for job_id in triage_plan.job_ids if not job_id.startswith("triage-")]
    if unsupported_job_ids:
        raise RuntimeError(
            "Cannot infer triage output paths for non-standard job IDs without output_paths: "
            + ", ".join(unsupported_job_ids)
        )
    return {
        job_id: root / "data" / "triage" / f"{job_id.removeprefix('triage-')}.json"
        for job_id in triage_plan.job_ids
    }


def _ensure_candidate_batch(
    root: Path,
    run_date: str,
    candidate_date: str | None,
    categories: list[str],
    max_results: int,
    fresh: bool,
    candidate_source: str,
    applied_presets: list[str],
    applied_keep_results: int,
    applied_page_size: int,
    applied_page_delay_seconds: float,
    candidate_path: Path | None,
) -> Path:
    if candidate_path is not None:
        return resolve_project_path(root, candidate_path)
    request = CandidateSourceRequest(
        root=root,
        run_date=run_date,
        candidate_date=candidate_date,
        categories=tuple(categories),
        max_results=max_results,
        applied_presets=tuple(applied_presets),
        applied_keep_results=applied_keep_results,
        applied_page_size=applied_page_size,
        applied_page_delay_seconds=applied_page_delay_seconds,
    )
    resolved_candidate_path = candidate_path_for_source(candidate_source, request)
    if fresh:
        _remove_candidate_batch(resolved_candidate_path)
    if resolved_candidate_path.exists() and not fresh:
        return resolved_candidate_path
    return fetch_candidate_source(candidate_source, request).json_path


def _default_episode_paper_limit(candidate_source: str, candidate_path: Path | None) -> int | None:
    return default_episode_paper_limit_for_source(candidate_source)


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


def _ensure_candidate_shortlist(
    root: Path,
    candidate_path: Path,
    episode_type: str,
    agent: str,
    fresh: bool,
) -> tuple[str, Path, bool, list[str]]:
    plan = write_candidate_shortlist_job_manifest(
        root,
        candidate_path,
        max_selected=DEFAULT_SHORTLIST_LIMIT,
        episode_type=episode_type,
    )
    output_path = resolve_project_path(root, plan.output_path)
    if fresh:
        _remove_path(output_path)
    manifest_path = manifest_path_for_kind(root, "candidate_shortlist")
    job = find_job(manifest_path, plan.job_id)
    job_run = False
    if output_path.exists():
        try:
            validate_job_output(root, job)
        except OutputValidationError:
            _remove_path(output_path)
    if not output_path.exists():
        run_job(manifest_path, plan.job_id, agent, root=root)
        job_run = True
    validate_job_output(root, job)
    return plan.job_id, output_path, job_run, read_candidate_shortlist_paper_ids(output_path)


def _stage_shortlisted_candidates_for_review(
    root: Path,
    candidate_path: Path,
    paper_ids: list[str],
    *,
    exclude_episode_path: Path | None = None,
) -> list[str]:
    candidates = read_json(candidate_path)
    if not isinstance(candidates, list):
        raise ValueError(f"Expected candidate list in {candidate_path}")
    candidates_by_id: dict[str, dict[str, object]] = {}
    for candidate in candidates:
        if not isinstance(candidate, dict):
            raise ValueError(f"Expected candidate object in {candidate_path}")
        candidates_by_id[str(candidate["paper_id"])] = candidate

    used_paper_ids = set(find_episode_paper_usage(root, exclude_episode_path=exclude_episode_path))
    review_paper_ids: list[str] = []
    missing_paper_ids: list[str] = []
    for paper_id in paper_ids:
        if paper_id in used_paper_ids:
            continue
        candidate = candidates_by_id.get(paper_id)
        if candidate is None:
            missing_paper_ids.append(paper_id)
            continue
        paper = PaperRecord.from_dict(candidate)
        write_paper_record(
            root,
            PaperRecord.from_dict(
                {
                    **paper.to_dict(),
                    "status": "shortlisted",
                }
            ),
        )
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
    if fresh:
        _remove_path(output_path)
    manifest_path = manifest_path_for_kind(root, "episode_selection")
    job = find_job(manifest_path, plan.job_id)
    job_run = False
    if output_path.exists():
        try:
            validate_job_output(root, job)
        except OutputValidationError:
            _remove_path(output_path)
    if not output_path.exists():
        run_job(manifest_path, plan.job_id, agent, root=root)
        job_run = True
    validate_job_output(root, job)
    return plan.job_id, output_path, job_run, read_episode_selection_paper_ids(output_path)


def _limit_episode_paper_ids(
    root: Path,
    paper_ids: list[str],
    limit: int | None,
    *,
    exclude_episode_path: Path | None = None,
) -> list[str]:
    used_paper_ids = set(find_episode_paper_usage(root, exclude_episode_path=exclude_episode_path))
    ranked: list[tuple[float, float, int, str]] = []
    eligible_paper_ids: list[str] = []
    for index, paper_id in enumerate(paper_ids):
        if paper_id in used_paper_ids:
            continue
        triage_path = root / "data" / "triage" / f"{paper_id}.json"
        triage = load_valid_triage_record(triage_path, expected_paper_id=paper_id)
        decision = normalize_triage_decision(triage.get("decision", ""))
        if decision not in SELECTED_TRIAGE_DECISIONS:
            continue
        eligible_paper_ids.append(paper_id)
        if limit is None or limit <= 0:
            continue
        ranked.append(
            (
                triage_score(triage.get("podcast_score_estimate"), path=triage_path, field="podcast_score_estimate"),
                triage_score(
                    triage.get("research_score_estimate"),
                    path=triage_path,
                    field="research_score_estimate",
                ),
                -index,
                paper_id,
            )
        )
    if limit is None or limit <= 0:
        return eligible_paper_ids
    ranked.sort(reverse=True)
    return [item[3] for item in ranked[:limit]]


def run_daily(
    root: Path = PROJECT_ROOT,
    run_date: str = "",
    categories: list[str] | None = None,
    max_results: int = DEFAULT_DAILY_MAX_RESULTS,
    episode_slug: str = DEFAULT_EPISODE_SLUG,
    title: str | None = None,
    episode_type: str = DEFAULT_EPISODE_TYPE,
    agent: str = "codex",
    fresh: bool = False,
    candidate_source: str = DEFAULT_CANDIDATE_SOURCE,
    candidate_path: Path | None = None,
    candidate_date: str | None = None,
    applied_presets: list[str] | None = None,
    applied_keep_results: int = DEFAULT_APPLIED_KEEP_RESULTS,
    applied_page_size: int = DEFAULT_APPLIED_PAGE_SIZE,
    applied_page_delay_seconds: float = DEFAULT_APPLIED_PAGE_DELAY_SECONDS,
    episode_paper_limit: int | None = None,
) -> DailyRunReport:
    if not run_date:
        raise ValueError("run_date is required")
    selected_categories = list(categories or DEFAULT_DAILY_CATEGORIES)
    selected_applied_presets = list(applied_presets or DEFAULT_APPLIED_DOMAIN_PRESETS)
    episode_path = Path("episodes") / run_date / episode_slug

    if fresh:
        _remove_path(root / episode_path)

    resolved_candidate_path = _ensure_candidate_batch(
        root=root,
        run_date=run_date,
        candidate_date=candidate_date,
        categories=selected_categories,
        max_results=max_results,
        fresh=fresh,
        candidate_source=candidate_source,
        applied_presets=selected_applied_presets,
        applied_keep_results=applied_keep_results,
        applied_page_size=applied_page_size,
        applied_page_delay_seconds=applied_page_delay_seconds,
        candidate_path=candidate_path,
    )
    candidate_paper_ids = _candidate_paper_ids(resolved_candidate_path)
    if fresh:
        _remove_candidate_artifacts(root, candidate_paper_ids)

    candidate_shortlist_job_id: str | None = None
    candidate_shortlist_path: Path | None = None
    candidate_shortlist_job_run = False
    shortlisted_paper_ids: list[str] = []
    episode_selection_job_id: str | None = None
    episode_selection_path: Path | None = None
    episode_selection_job_run = False
    triage_paper_ids = candidate_paper_ids
    selected_review_paper_ids: list[str] | None = None
    skipped_paper_ids: list[str] = []
    unrecognized_paper_ids: list[str] = []
    fetched_source_paper_ids: list[str] = []
    if candidate_source == "arxiv" and len(candidate_paper_ids) > DEFAULT_SHORTLIST_LIMIT:
        (
            candidate_shortlist_job_id,
            candidate_shortlist_path,
            candidate_shortlist_job_run,
            shortlisted_paper_ids,
        ) = _ensure_candidate_shortlist(
            root=root,
            candidate_path=resolved_candidate_path,
            episode_type=episode_type,
            agent=agent,
            fresh=fresh,
        )
        triage_paper_ids = shortlisted_paper_ids
        review_candidate_paper_ids = _stage_shortlisted_candidates_for_review(
            root,
            resolved_candidate_path,
            shortlisted_paper_ids,
            exclude_episode_path=episode_path,
        )
        if not review_candidate_paper_ids:
            raise RuntimeError(f"No papers were selected for review for daily run {run_date}")
        fetched_source_paper_ids = _ensure_sources(root, review_candidate_paper_ids)
        write_review_job_manifest(root, review_candidate_paper_ids)
        for paper_id in review_candidate_paper_ids:
            try:
                validate_review_file(root, paper_id)
                continue
            except OutputValidationError:
                pass
            run_job(manifest_path_for_kind(root, "review"), f"review-{paper_id}", agent, root=root)
        validate_reviews_ready(root, review_candidate_paper_ids)
        resolved_episode_paper_limit = (
            _default_episode_paper_limit(candidate_source, candidate_path)
            if episode_paper_limit is None
            else episode_paper_limit
        )
        max_selected = (
            len(review_candidate_paper_ids)
            if resolved_episode_paper_limit is None or resolved_episode_paper_limit <= 0
            else min(resolved_episode_paper_limit, len(review_candidate_paper_ids))
        )
        (
            episode_selection_job_id,
            episode_selection_path,
            episode_selection_job_run,
            selected_review_paper_ids,
        ) = _ensure_episode_selection(
            root=root,
            episode_path=episode_path,
            episode_id=default_episode_id(episode_path.as_posix()),
            title=title or default_daily_title(run_date),
            episode_type=episode_type,
            paper_ids=review_candidate_paper_ids,
            max_selected=max_selected,
            agent=agent,
            fresh=fresh,
        )

    triage_plan = (
        TriageJobPlan(job_ids=[])
        if shortlisted_paper_ids
        else write_triage_job_manifest(root, resolved_candidate_path)
    )
    triage_outputs = _triage_output_paths(root, triage_plan) if triage_plan.job_ids else {}
    triage_job_ids_run: list[str] = []
    for job_id in triage_plan.job_ids:
        output_path = triage_outputs.get(job_id)
        if output_path is not None and output_path.exists():
            continue
        run_job(manifest_path_for_kind(root, "triage"), job_id, agent, root=root)
        triage_job_ids_run.append(job_id)

    resolved_episode_paper_limit = (
        _default_episode_paper_limit(candidate_source, candidate_path)
        if episode_paper_limit is None
        else episode_paper_limit
    )
    if selected_review_paper_ids is None:
        selected_episode_paper_ids = _limit_episode_paper_ids(
            root,
            triage_paper_ids,
            resolved_episode_paper_limit,
            exclude_episode_path=episode_path,
        )
        promotion = promote_triage_results(
            root,
            paper_ids=selected_episode_paper_ids,
            exclude_episode_path=episode_path,
        )
        selected_review_paper_ids = promotion.promoted_paper_ids
        skipped_paper_ids = promotion.skipped_paper_ids
        unrecognized_paper_ids = promotion.unrecognized_paper_ids
    if not selected_review_paper_ids:
        raise RuntimeError(f"No papers were promoted for daily run {run_date}")

    if not fetched_source_paper_ids:
        fetched_source_paper_ids = _ensure_sources(root, selected_review_paper_ids)
    create_episode_manifest(
        root=root,
        episode_path=episode_path.as_posix(),
        title=title or default_daily_title(run_date),
        episode_type=episode_type,
        paper_ids=selected_review_paper_ids,
    )
    episode_plan = write_episode_job_manifests(root, episode_path.as_posix())
    episode_commands = run_episode(episode_path.as_posix(), agent, root=root)

    return DailyRunReport(
        run_date=run_date,
        candidate_source=candidate_source,
        candidate_path=resolved_candidate_path,
        candidate_shortlist_job_id=candidate_shortlist_job_id,
        candidate_shortlist_path=candidate_shortlist_path,
        candidate_shortlist_job_run=candidate_shortlist_job_run,
        shortlisted_paper_ids=shortlisted_paper_ids,
        episode_selection_job_id=episode_selection_job_id,
        episode_selection_path=episode_selection_path,
        episode_selection_job_run=episode_selection_job_run,
        triage_job_ids=triage_plan.job_ids,
        triage_job_ids_run=triage_job_ids_run,
        promoted_paper_ids=selected_review_paper_ids,
        skipped_paper_ids=skipped_paper_ids,
        unrecognized_paper_ids=unrecognized_paper_ids,
        fetched_source_paper_ids=fetched_source_paper_ids,
        episode_path=episode_path,
        review_job_ids=episode_plan.review_job_ids,
        source_dossier_job_id=episode_plan.source_dossier_job_id,
        research_ideas_job_id=episode_plan.research_ideas_job_id,
        promote_memory_job_id=episode_plan.promote_memory_job_id,
        episode_commands_run=len(episode_commands),
        script_path=episode_path / "script.json",
        notebooklm_bundle_path=episode_path / "notebooklm_bundle" / "research_dossier.md",
    )
