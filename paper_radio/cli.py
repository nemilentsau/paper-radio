import argparse
import json
from datetime import date
from pathlib import Path

from paper_radio.agents.contracts import AGENT_CHOICES, job_contract
from paper_radio.agents.jobs import write_agent_job_artifacts
from paper_radio.agents.runner import run_job
from paper_radio.core.config import PROJECT_ROOT
from paper_radio.discovery.applied_domains import fetch_applied_domain_portfolio_candidates
from paper_radio.discovery.arxiv import ArxivApiError, ArxivThrottleError, fetch_recent_candidates, ingest_arxiv_ids
from paper_radio.discovery.candidate_sources import CANDIDATE_SOURCE_CHOICES
from paper_radio.discovery.source_fetch import fetch_paper_source
from paper_radio.editorial.index import build_editorial_index
from paper_radio.editorial.records import save_episode_review, save_paper_decision, save_research_idea
from paper_radio.episodes.audio_review import write_audio_review_template
from paper_radio.episodes.audit import audit_episodes, validate_episode_artifacts
from paper_radio.episodes.daily import (
    DEFAULT_APPLIED_DOMAIN_PRESETS,
    DEFAULT_APPLIED_KEEP_RESULTS,
    DEFAULT_APPLIED_PAGE_DELAY_SECONDS,
    DEFAULT_APPLIED_PAGE_SIZE,
    DEFAULT_CANDIDATE_SOURCE,
    DEFAULT_DAILY_MAX_RESULTS,
    DEFAULT_EPISODE_SLUG,
    DEFAULT_EPISODE_TYPE,
    default_daily_title,
    run_daily,
)
from paper_radio.episodes.manifest import create_episode_manifest
from paper_radio.episodes.planning import write_episode_job_manifests
from paper_radio.episodes.runner import run_episode
from paper_radio.triage.planning import write_triage_job_manifest
from paper_radio.triage.promotion import promote_triage_results
from paper_radio.triage.shortlist import DEFAULT_SHORTLIST_LIMIT, write_candidate_shortlist_job_manifest


def cmd_init(args: argparse.Namespace) -> None:
    write_agent_job_artifacts(PROJECT_ROOT)
    print("Wrote Paper Radio agent job contracts")


def cmd_run_job(args: argparse.Namespace) -> None:
    manifest = Path(args.manifest)
    if not manifest.is_absolute():
        manifest = PROJECT_ROOT / manifest
    command = run_job(manifest, args.job_id, args.agent, dry_run=args.dry_run)
    if args.dry_run:
        print(json.dumps(command, indent=2))


def cmd_candidate_arxiv(args: argparse.Namespace) -> None:
    run_date = args.run_date or date.today().isoformat()
    paths = fetch_recent_candidates(
        PROJECT_ROOT,
        categories=args.category,
        max_results=args.max_results,
        run_date=run_date,
        candidate_date=args.candidate_date,
    )
    print(json.dumps({"json_path": str(paths.json_path), "markdown_path": str(paths.markdown_path)}, indent=2))


def cmd_candidate_applied_domain(args: argparse.Namespace) -> None:
    paths = fetch_applied_domain_portfolio_candidates(
        PROJECT_ROOT,
        preset_names=args.preset,
        max_results=args.max_results,
        keep_results=args.keep_results,
        run_date=args.run_date or date.today().isoformat(),
        page_size=args.page_size,
        page_delay_seconds=args.page_delay,
    )
    print(json.dumps({"json_path": str(paths.json_path), "markdown_path": str(paths.markdown_path)}, indent=2))


def cmd_ingest_arxiv(args: argparse.Namespace) -> None:
    papers = ingest_arxiv_ids(PROJECT_ROOT, args.id)
    print(json.dumps({"paper_ids": [paper.paper_id for paper in papers]}, indent=2))


def cmd_fetch_sources(args: argparse.Namespace) -> None:
    paths = [fetch_paper_source(PROJECT_ROOT, paper_id) for paper_id in args.paper_id]
    print(
        json.dumps(
            {
                "sources": [
                    {
                        "pdf_path": str(path.pdf_path),
                        "full_text_path": str(path.full_text_path),
                    }
                    for path in paths
                ]
            },
            indent=2,
        )
    )


def cmd_plan_triage(args: argparse.Namespace) -> None:
    candidate_path = Path(args.candidate_path)
    result = write_triage_job_manifest(PROJECT_ROOT, candidate_path)
    print(json.dumps({"triage_job_ids": result.job_ids}, indent=2))


def cmd_plan_shortlist(args: argparse.Namespace) -> None:
    result = write_candidate_shortlist_job_manifest(
        PROJECT_ROOT,
        Path(args.candidate_path),
        max_selected=args.max_selected,
        episode_type=args.episode_type,
    )
    print(json.dumps({"job_id": result.job_id, "output_path": result.output_path}, indent=2))


def cmd_promote_triage(args: argparse.Namespace) -> None:
    result = promote_triage_results(
        PROJECT_ROOT,
        triage_dir=Path(args.triage_dir),
        manifest_path=Path(args.manifest),
        paper_ids=args.paper_id,
        exclude_episode_path=Path(args.exclude_episode_path) if args.exclude_episode_path else None,
    )
    print(
        json.dumps(
            {
                "promoted_paper_ids": result.promoted_paper_ids,
                "skipped_paper_ids": result.skipped_paper_ids,
                "unrecognized_paper_ids": result.unrecognized_paper_ids,
                "duplicate_paper_ids": result.duplicate_paper_ids,
            },
            indent=2,
        )
    )


def cmd_create_episode(args: argparse.Namespace) -> None:
    manifest_path = create_episode_manifest(
        root=PROJECT_ROOT,
        episode_path=args.episode_path,
        title=args.title,
        episode_type=args.episode_type,
        paper_ids=args.paper_id,
        episode_id=args.episode_id,
        allow_repeat_papers=args.allow_repeat_paper,
        repeat_reason=args.repeat_reason,
    )
    print(json.dumps({"manifest_path": str(manifest_path)}, indent=2))


def cmd_plan_episode(args: argparse.Namespace) -> None:
    result = write_episode_job_manifests(PROJECT_ROOT, args.episode_path)
    print(
        json.dumps(
            {
                "review_job_ids": result.review_job_ids,
                "source_dossier_job_id": result.source_dossier_job_id,
                "research_ideas_job_id": result.research_ideas_job_id,
                "promote_memory_job_id": result.promote_memory_job_id,
            },
            indent=2,
        )
    )


def cmd_run_episode(args: argparse.Namespace) -> None:
    result = run_episode(args.episode_path, args.agent, dry_run=args.dry_run, dossier_only=args.dossier_only)
    if args.dry_run:
        print(json.dumps(result, indent=2))


def cmd_daily_run(args: argparse.Namespace) -> None:
    report = run_daily(
        root=PROJECT_ROOT,
        run_date=args.run_date or date.today().isoformat(),
        categories=args.category,
        max_results=args.max_results,
        episode_slug=args.episode_slug,
        title=args.title,
        episode_type=args.episode_type,
        agent=args.agent,
        fresh=args.fresh,
        candidate_source=args.source,
        candidate_path=Path(args.candidate_path) if args.candidate_path else None,
        candidate_date=args.candidate_date,
        applied_presets=args.applied_preset,
        applied_keep_results=args.keep_results,
        applied_page_size=args.page_size,
        applied_page_delay_seconds=args.page_delay,
        episode_paper_limit=args.episode_paper_limit,
    )
    print(json.dumps(report.to_dict(), indent=2))


def cmd_validate_episode(args: argparse.Namespace) -> None:
    report = validate_episode_artifacts(
        PROJECT_ROOT,
        args.episode_path,
        require_audio_review=args.require_audio_review,
    )
    print(json.dumps(report.to_dict(), indent=2))
    if report.errors:
        raise RuntimeError(f"{report.episode_path} failed validation")


def cmd_audit_episodes(args: argparse.Namespace) -> None:
    reports = audit_episodes(PROJECT_ROOT, require_audio_review=args.require_audio_review)
    print(json.dumps([report.to_dict() for report in reports], indent=2))
    failed = [report.episode_path for report in reports if report.errors]
    if failed:
        raise RuntimeError(f"Episode audit failed for: {', '.join(failed)}")


def cmd_init_audio_review(args: argparse.Namespace) -> None:
    path = write_audio_review_template(PROJECT_ROOT, args.episode_path, overwrite=args.overwrite)
    print(json.dumps({"audio_review_path": str(path)}, indent=2))


def _split_csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def cmd_editorial_index(args: argparse.Namespace) -> None:
    print(json.dumps(build_editorial_index(PROJECT_ROOT), indent=2))


def cmd_editorial_save_paper_decision(args: argparse.Namespace) -> None:
    row = save_paper_decision(
        PROJECT_ROOT,
        paper_id=args.paper_id,
        status=args.status,
        notes=args.notes or "",
        tags=_split_csv(args.tags),
    )
    print(json.dumps(row, indent=2))


def cmd_editorial_save_episode_review(args: argparse.Namespace) -> None:
    row = save_episode_review(
        PROJECT_ROOT,
        episode_path=args.episode_path,
        status=args.status,
        notes=args.notes or "",
    )
    print(json.dumps(row, indent=2))


def cmd_editorial_save_research_idea(args: argparse.Namespace) -> None:
    row = save_research_idea(
        PROJECT_ROOT,
        idea_id=args.idea_id,
        title=args.title,
        status=args.status,
        notes=args.notes or "",
        paper_ids=args.paper_id,
        tags=_split_csv(args.tags),
    )
    print(json.dumps(row, indent=2))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Paper Radio production pipeline")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init")
    init_parser.set_defaults(func=cmd_init)

    run_job_parser = subparsers.add_parser("run-job")
    run_job_parser.add_argument("--manifest", required=True, help="JSONL job manifest path")
    run_job_parser.add_argument("--job-id", required=True, help="Job id from the manifest")
    run_job_parser.add_argument("--agent", required=True, choices=AGENT_CHOICES, help="Headless agent backend")
    run_job_parser.add_argument("--dry-run", action="store_true", help="Print the command without executing it")
    run_job_parser.set_defaults(func=cmd_run_job)

    candidate_arxiv_parser = subparsers.add_parser("candidate-arxiv")
    candidate_arxiv_parser.add_argument(
        "--category",
        action="append",
        required=True,
        help="arXiv category, e.g. cs.LG. Repeat for multiple categories.",
    )
    candidate_arxiv_parser.add_argument(
        "--max-results",
        type=int,
        default=100,
        help="Page size for the submitted-date arXiv metadata pull",
    )
    candidate_arxiv_parser.add_argument("--run-date", help="Candidate batch date, defaults to today")
    candidate_arxiv_parser.add_argument(
        "--candidate-date",
        help="arXiv submitted-date window date, defaults to the day before --run-date",
    )
    candidate_arxiv_parser.set_defaults(func=cmd_candidate_arxiv)

    candidate_applied_parser = subparsers.add_parser("candidate-applied-domain")
    candidate_applied_parser.add_argument(
        "--preset",
        action="append",
        default=None,
        help=(
            "Applied-domain preset. Repeat to choose a subset. Defaults to "
            f"{', '.join(DEFAULT_APPLIED_DOMAIN_PRESETS)}."
        ),
    )
    candidate_applied_parser.add_argument(
        "--max-results",
        type=int,
        default=100,
        help="Maximum arXiv results to fetch per applied preset before agent triage",
    )
    candidate_applied_parser.add_argument(
        "--keep-results",
        type=int,
        default=10,
        help=(
            "Maximum category candidates to keep per applied preset for agent triage; "
            "<=0 keeps all fetched candidates"
        ),
    )
    candidate_applied_parser.add_argument(
        "--page-size",
        type=int,
        default=0,
        help="Fetch applied candidates in pages of this size; 0 means one request",
    )
    candidate_applied_parser.add_argument(
        "--page-delay",
        type=float,
        default=0.0,
        help="Extra seconds to wait between applied candidate pages",
    )
    candidate_applied_parser.add_argument("--run-date", help="Candidate batch date, defaults to today")
    candidate_applied_parser.set_defaults(func=cmd_candidate_applied_domain)

    ingest_arxiv_parser = subparsers.add_parser("ingest-arxiv")
    ingest_arxiv_parser.add_argument("--id", action="append", required=True, help="arXiv ID. Repeat for multiple IDs.")
    ingest_arxiv_parser.set_defaults(func=cmd_ingest_arxiv)

    fetch_sources_parser = subparsers.add_parser("fetch-sources")
    fetch_sources_parser.add_argument(
        "--paper-id",
        action="append",
        required=True,
        help="Stored paper ID. Repeat for multiple papers.",
    )
    fetch_sources_parser.set_defaults(func=cmd_fetch_sources)

    plan_triage_parser = subparsers.add_parser("plan-triage")
    plan_triage_parser.add_argument("--candidate-path", required=True, help="Candidate JSON path")
    plan_triage_parser.set_defaults(func=cmd_plan_triage)

    plan_shortlist_parser = subparsers.add_parser("plan-shortlist")
    plan_shortlist_parser.add_argument("--candidate-path", required=True, help="Candidate JSON path")
    plan_shortlist_parser.add_argument(
        "--max-selected",
        type=int,
        default=DEFAULT_SHORTLIST_LIMIT,
        help="Maximum papers to select for deeper triage; must be 1-10",
    )
    plan_shortlist_parser.add_argument(
        "--episode-type",
        default=DEFAULT_EPISODE_TYPE,
        help="Episode type used as shortlist context",
    )
    plan_shortlist_parser.set_defaults(func=cmd_plan_shortlist)

    promote_triage_parser = subparsers.add_parser("promote-triage")
    promote_triage_parser.add_argument("--triage-dir", default="data/triage", help="Directory of triage JSON records")
    promote_triage_parser.add_argument(
        "--manifest",
        default=job_contract("triage").manifest_relpath,
        help="Triage job manifest path",
    )
    promote_triage_parser.add_argument(
        "--paper-id",
        action="append",
        help="Limit promotion to one paper ID. Repeat for multiple papers.",
    )
    promote_triage_parser.add_argument(
        "--exclude-episode-path",
        help="Episode path to ignore when checking prior paper usage, useful when regenerating that episode.",
    )
    promote_triage_parser.set_defaults(func=cmd_promote_triage)

    create_episode_parser = subparsers.add_parser("create-episode")
    create_episode_parser.add_argument("--episode-path", required=True, help="Episode dir")
    create_episode_parser.add_argument("--title", required=True, help="Episode title")
    create_episode_parser.add_argument("--episode-type", required=True, help="Episode type")
    create_episode_parser.add_argument(
        "--paper-id",
        action="append",
        required=True,
        help="Stored paper ID, e.g. arxiv-2604.01694. Repeat for multiple papers.",
    )
    create_episode_parser.add_argument("--episode-id", help="Optional explicit episode ID")
    create_episode_parser.add_argument(
        "--allow-repeat-paper",
        action="store_true",
        help="Allow a paper that already appeared in a different episode manifest",
    )
    create_episode_parser.add_argument(
        "--repeat-reason",
        help="Required when --allow-repeat-paper is used for a paper already used elsewhere",
    )
    create_episode_parser.set_defaults(func=cmd_create_episode)

    plan_episode_parser = subparsers.add_parser("plan-episode")
    plan_episode_parser.add_argument("--episode-path", required=True, help="Episode dir")
    plan_episode_parser.set_defaults(func=cmd_plan_episode)

    run_episode_parser = subparsers.add_parser("run-episode")
    run_episode_parser.add_argument("--episode-path", required=True, help="Episode dir")
    run_episode_parser.add_argument(
        "--agent", required=True, choices=AGENT_CHOICES, help="Headless agent backend"
    )
    run_episode_parser.add_argument("--dry-run", action="store_true", help="Print ordered jobs without executing them")
    run_episode_parser.add_argument(
        "--dossier-only",
        action="store_true",
        help="Stop after reviews and source dossier generation; skip research ideas and memory promotion",
    )
    run_episode_parser.set_defaults(func=cmd_run_episode)

    daily_run_parser = subparsers.add_parser("daily-run")
    daily_run_parser.add_argument("--run-date", help="Run date, defaults to today")
    daily_run_parser.add_argument(
        "--candidate-date",
        help="arXiv submitted-date window date, defaults to the day before --run-date",
    )
    daily_run_parser.add_argument(
        "--source",
        choices=CANDIDATE_SOURCE_CHOICES,
        default=DEFAULT_CANDIDATE_SOURCE,
        help="Candidate source mode",
    )
    daily_run_parser.add_argument(
        "--candidate-path",
        help="Use an existing candidate JSON batch instead of fetching candidates",
    )
    daily_run_parser.add_argument(
        "--category",
        action="append",
        help="arXiv category, e.g. cs.LG. Repeat for multiple categories.",
    )
    daily_run_parser.add_argument(
        "--max-results",
        type=int,
        default=DEFAULT_DAILY_MAX_RESULTS,
        help=(
            "Page size for arXiv submitted-date pulls; maximum results per preset for applied-domain runs"
        ),
    )
    daily_run_parser.add_argument("--episode-slug", default=DEFAULT_EPISODE_SLUG, help="Episode directory slug")
    daily_run_parser.add_argument(
        "--title",
        default=None,
        help=f"Episode title, defaults to '{default_daily_title('YYYY-MM-DD')}'",
    )
    daily_run_parser.add_argument("--episode-type", default=DEFAULT_EPISODE_TYPE, help="Episode type")
    daily_run_parser.add_argument("--agent", required=True, choices=AGENT_CHOICES, help="Headless agent backend")
    daily_run_parser.add_argument(
        "--fresh",
        action="store_true",
        help="Delete run-date candidates, episode folder, and candidate-derived artifacts before running",
    )
    daily_run_parser.add_argument(
        "--applied-preset",
        action="append",
        default=None,
        help=(
            "Applied-domain preset when --source applied-domain is used. Repeat to choose a subset. Defaults to "
            f"{', '.join(DEFAULT_APPLIED_DOMAIN_PRESETS)}."
        ),
    )
    daily_run_parser.add_argument(
        "--keep-results",
        type=int,
        default=DEFAULT_APPLIED_KEEP_RESULTS,
        help=(
            "Applied-domain category candidates to keep per preset before agent triage; "
            "<=0 keeps all fetched candidates"
        ),
    )
    daily_run_parser.add_argument(
        "--page-size",
        type=int,
        default=DEFAULT_APPLIED_PAGE_SIZE,
        help="Applied-domain fetch page size when --source applied-domain is used; 0 means one request",
    )
    daily_run_parser.add_argument(
        "--page-delay",
        type=float,
        default=DEFAULT_APPLIED_PAGE_DELAY_SECONDS,
        help="Extra seconds to wait between applied-domain candidate pages",
    )
    daily_run_parser.add_argument(
        "--episode-paper-limit",
        type=int,
        default=None,
        help=(
            "Maximum selected papers to review for the episode. Defaults to 3 for applied-domain runs; "
            "<=0 disables the limit."
        ),
    )
    daily_run_parser.set_defaults(func=cmd_daily_run)

    validate_episode_parser = subparsers.add_parser("validate-episode")
    validate_episode_parser.add_argument("--episode-path", required=True, help="Episode dir")
    validate_episode_parser.add_argument(
        "--require-audio-review",
        action="store_true",
        help="Treat a missing or incomplete audio_review.json as a validation error",
    )
    validate_episode_parser.set_defaults(func=cmd_validate_episode)

    audit_episodes_parser = subparsers.add_parser("audit-episodes")
    audit_episodes_parser.add_argument(
        "--require-audio-review",
        action="store_true",
        help="Treat missing or incomplete audio_review.json files as validation errors",
    )
    audit_episodes_parser.set_defaults(func=cmd_audit_episodes)

    audio_review_parser = subparsers.add_parser("init-audio-review")
    audio_review_parser.add_argument("--episode-path", required=True, help="Episode dir")
    audio_review_parser.add_argument("--overwrite", action="store_true", help="Overwrite an existing template")
    audio_review_parser.set_defaults(func=cmd_init_audio_review)

    editorial_index_parser = subparsers.add_parser("editorial-index")
    editorial_index_parser.set_defaults(func=cmd_editorial_index)

    paper_decision_parser = subparsers.add_parser("editorial-save-paper-decision")
    paper_decision_parser.add_argument("--paper-id", required=True, help="Stored paper ID")
    paper_decision_parser.add_argument(
        "--status",
        required=True,
        choices=["new", "starred", "assigned", "rejected", "used", "saved_for_later"],
        help="Human paper decision status",
    )
    paper_decision_parser.add_argument("--notes", default="", help="Human notes")
    paper_decision_parser.add_argument("--tags", default="", help="Comma-separated tags")
    paper_decision_parser.set_defaults(func=cmd_editorial_save_paper_decision)

    episode_review_parser = subparsers.add_parser("editorial-save-episode-review")
    episode_review_parser.add_argument("--episode-path", required=True, help="Episode dir")
    episode_review_parser.add_argument(
        "--status",
        required=True,
        choices=["generated", "needs_review", "needs_revision", "approved", "ready_for_notebooklm", "archived"],
        help="Human episode review status",
    )
    episode_review_parser.add_argument("--notes", default="", help="Human notes")
    episode_review_parser.set_defaults(func=cmd_editorial_save_episode_review)

    research_idea_parser = subparsers.add_parser("editorial-save-research-idea")
    research_idea_parser.add_argument("--idea-id", required=True, help="Stable idea ID")
    research_idea_parser.add_argument("--title", required=True, help="Working idea title")
    research_idea_parser.add_argument(
        "--status",
        required=True,
        choices=["seed", "collecting_papers", "shaping_angle", "ready_to_run", "promoted", "archived"],
        help="Research idea status",
    )
    research_idea_parser.add_argument("--notes", default="", help="Human notes")
    research_idea_parser.add_argument("--paper-id", action="append", default=[], help="Attached paper ID")
    research_idea_parser.add_argument("--tags", default="", help="Comma-separated tags")
    research_idea_parser.set_defaults(func=cmd_editorial_save_research_idea)

    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    try:
        args.func(args)
    except ArxivThrottleError as error:
        raise SystemExit(str(error)) from error
    except ArxivApiError as error:
        raise SystemExit(str(error)) from error
    except RuntimeError as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
