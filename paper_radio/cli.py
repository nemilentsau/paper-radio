import argparse
import json
import sys
from datetime import date
from pathlib import Path

from paper_radio.agents.contracts import AGENT_CHOICES
from paper_radio.agents.jobs import write_agent_job_artifacts
from paper_radio.agents.runner import run_job
from paper_radio.agents.usage import AgentUsageRecorder, activate_agent_usage
from paper_radio.core.config import PROJECT_ROOT
from paper_radio.discovery.announcement_batches import resolve_announcement_batch
from paper_radio.discovery.arxiv import ArxivApiError, ArxivThrottleError, ingest_arxiv_ids
from paper_radio.discovery.enrichment import enrich_candidate_batch
from paper_radio.discovery.presets import (
    DEFAULT_DISCOVERY_PAGE_SIZE,
    DEFAULT_DISCOVERY_PRESET,
    DEFAULT_DISCOVERY_REQUEST_TIMEOUT_SECONDS,
    DEFAULT_MAX_CANDIDATES_PER_QUERY,
    DiscoveryPreset,
    fetch_candidates_for_preset,
    load_discovery_preset,
    load_discovery_presets,
)
from paper_radio.discovery.shortlist import DEFAULT_SHORTLIST_LIMIT, write_candidate_shortlist_job_manifest
from paper_radio.discovery.source_fetch import fetch_paper_source
from paper_radio.editorial.index import build_editorial_index
from paper_radio.editorial.records import save_episode_review, save_paper_decision, save_research_idea
from paper_radio.episodes.audio_review import write_audio_review_template
from paper_radio.episodes.audit import audit_episodes, validate_episode_artifacts
from paper_radio.episodes.audit_capsule import (
    AuditCapsuleError,
    confirm_episode_replacement,
    preview_episode_replacement,
)
from paper_radio.episodes.daily import (
    DEFAULT_DAILY_PAGE_SIZE,
    DEFAULT_DAILY_REQUEST_TIMEOUT_SECONDS,
    default_daily_title,
    run_daily,
)
from paper_radio.episodes.manifest import create_episode_manifest
from paper_radio.episodes.planning import write_episode_job_manifests
from paper_radio.episodes.reset import preview_editorial_baseline_reset, reset_editorial_baseline
from paper_radio.episodes.runner import run_episode
from paper_radio.triage.report import build_triage_report, write_triage_report


def _start_agent_usage() -> AgentUsageRecorder:
    recorder = AgentUsageRecorder(PROJECT_ROOT)
    print(
        f"Agent usage: run_id={recorder.run_id} summary_path={recorder.summary.summary_path}",
        file=sys.stderr,
        flush=True,
    )
    return recorder


def cmd_init(args: argparse.Namespace) -> None:
    write_agent_job_artifacts(PROJECT_ROOT)
    print("Wrote Paper Radio agent job contracts")


def cmd_run_job(args: argparse.Namespace) -> None:
    manifest = Path(args.manifest)
    if not manifest.is_absolute():
        manifest = PROJECT_ROOT / manifest
    if args.dry_run:
        command = run_job(manifest, args.job_id, args.agent, dry_run=True)
        print(json.dumps(command, indent=2))
        return
    recorder = _start_agent_usage()
    with activate_agent_usage(recorder):
        command = run_job(manifest, args.job_id, args.agent, dry_run=False)
    result = {
        "job_id": args.job_id,
        "agent": args.agent,
        "executed_command_count": 1 if command else 0,
    }
    print(
        json.dumps(
            {"result": result, "agent_usage": recorder.summary.to_dict()},
            indent=2,
        )
    )


def cmd_candidate_preset(args: argparse.Namespace) -> None:
    if args.listing_date is not None and args.candidate_date is not None:
        raise ValueError("listing_date and candidate_date are mutually exclusive")
    if args.listing_date is not None and args.run_date is not None:
        raise ValueError("listing_date and run_date are mutually exclusive")
    if args.listing_date is not None and args.max_candidates_per_query is not None:
        raise ValueError("max_candidates_per_query is diagnostic-only and cannot be used with listing_date")
    if args.listing_date is None and args.candidate_date is None:
        raise ValueError("candidate-preset requires listing_date or diagnostic candidate_date")

    announcement_batch = None
    if args.listing_date is not None:
        run_date = args.listing_date
        announcement_batch = resolve_announcement_batch(
            PROJECT_ROOT / "config" / "arxiv_announcement_schedule.yaml",
            args.listing_date,
        )
    else:
        run_date = args.run_date or date.today().isoformat()
    preset = load_discovery_preset(PROJECT_ROOT, args.preset)
    paths = fetch_candidates_for_preset(
        PROJECT_ROOT,
        preset,
        run_date=run_date,
        candidate_date=args.candidate_date,
        announcement_batch=announcement_batch,
        page_size=args.page_size,
        max_candidates_per_query=args.max_candidates_per_query,
        request_timeout_seconds=args.request_timeout_seconds,
    )
    print(json.dumps({"json_path": str(paths.json_path), "markdown_path": str(paths.markdown_path)}, indent=2))


def cmd_enrich_candidates(args: argparse.Namespace) -> None:
    candidate_path = PROJECT_ROOT / "data" / "candidates" / args.run_date / f"{args.source}.json"
    summary = enrich_candidate_batch(
        PROJECT_ROOT,
        candidate_path,
        fresh=args.fresh,
        include_hf=not args.skip_hf,
    )
    print(json.dumps(summary.to_dict(), indent=2))


def cmd_triage_report(args: argparse.Namespace) -> None:
    until = args.until or date.today().isoformat()
    report = build_triage_report(PROJECT_ROOT, args.since, until, args.source)
    path = write_triage_report(PROJECT_ROOT, report)
    print(
        json.dumps(
            {
                "report_path": str(path),
                "gap_dates": report["gap_dates"],
                "days": len(report["days"]),
            },
            indent=2,
        )
    )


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


def cmd_plan_shortlist(args: argparse.Namespace) -> None:
    result = write_candidate_shortlist_job_manifest(
        PROJECT_ROOT,
        Path(args.candidate_path),
        max_selected=args.max_selected,
        episode_type=args.episode_type,
    )
    print(json.dumps({"job_id": result.job_id, "output_path": result.output_path}, indent=2))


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
                "memory_card_selection_job_id": result.memory_card_selection_job_id,
                "source_dossier_job_id": result.source_dossier_job_id,
                "research_ideas_job_id": result.research_ideas_job_id,
                "promote_memory_job_id": result.promote_memory_job_id,
            },
            indent=2,
        )
    )


def cmd_run_episode(args: argparse.Namespace) -> None:
    if args.dry_run:
        result = run_episode(args.episode_path, args.agent, dry_run=True, dossier_only=args.dossier_only)
        print(json.dumps(result, indent=2))
        return
    recorder = _start_agent_usage()
    with activate_agent_usage(recorder):
        commands = run_episode(args.episode_path, args.agent, dry_run=False, dossier_only=args.dossier_only)
    result = {
        "agent": args.agent,
        "executed_command_count": len(commands),
    }
    print(
        json.dumps(
            {"result": result, "agent_usage": recorder.summary.to_dict()},
            indent=2,
        )
    )


def cmd_daily_run(args: argparse.Namespace) -> None:
    if args.listing_date is None and args.candidate_path is None:
        raise ValueError("daily-run requires listing_date unless candidate_path is supplied")

    recorder = _start_agent_usage()
    with activate_agent_usage(recorder):
        report = run_daily(
            root=PROJECT_ROOT,
            run_date=args.run_date or date.today().isoformat(),
            listing_date=args.listing_date,
            page_size=args.page_size,
            request_timeout_seconds=args.request_timeout_seconds,
            episode_slug=args.episode_slug,
            title=args.title,
            episode_type=args.episode_type,
            agent=args.agent,
            fresh=args.fresh,
            preset_name=args.preset,
            candidate_path=Path(args.candidate_path) if args.candidate_path else None,
            episode_paper_limit=args.episode_paper_limit,
            skip_enrichment=args.skip_enrichment,
        )
    result = report.to_dict()
    result["agent_usage"] = recorder.summary.to_dict()
    print(json.dumps(result, indent=2))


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


def _preset_choices() -> tuple[str, ...]:
    return tuple(sorted(load_discovery_presets(PROJECT_ROOT)))


def _default_preset() -> DiscoveryPreset:
    return load_discovery_preset(PROJECT_ROOT, DEFAULT_DISCOVERY_PRESET)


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


def cmd_reset_editorial_baseline(args: argparse.Namespace) -> None:
    if args.preview:
        result = preview_editorial_baseline_reset(PROJECT_ROOT).to_dict()
    else:
        result = reset_editorial_baseline(
            PROJECT_ROOT,
            confirmation=args.confirmation,
        ).to_dict()
    print(json.dumps(result, indent=2))


def cmd_replace_episode(args: argparse.Namespace) -> None:
    episode_path = Path(args.episode_path)
    staged_episode_path = Path(args.staged_episode_path)
    if args.preview:
        result = preview_episode_replacement(
            PROJECT_ROOT,
            staged_episode_path,
            episode_path,
        )
    else:
        confirm_episode_replacement(
            PROJECT_ROOT,
            staged_episode_path,
            episode_path,
            confirmation=args.confirmation,
        )
        result = {"episode_path": episode_path.as_posix()}
    print(json.dumps(result, indent=2))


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

    candidate_preset_parser = subparsers.add_parser("candidate-preset")
    candidate_preset_parser.add_argument(
        "--preset",
        choices=_preset_choices(),
        default=DEFAULT_DISCOVERY_PRESET,
        help="Discovery preset from config/discovery_presets.yaml",
    )
    candidate_preset_parser.add_argument(
        "--page-size",
        type=int,
        default=DEFAULT_DISCOVERY_PAGE_SIZE,
        help="Page size for the submitted-date arXiv metadata pull",
    )
    candidate_preset_parser.add_argument(
        "--max-candidates-per-query",
        type=int,
        default=DEFAULT_MAX_CANDIDATES_PER_QUERY,
        help="Diagnostic/testing-only cap for --candidate-date mode; defaults to unbounded",
    )
    candidate_preset_parser.add_argument(
        "--request-timeout-seconds",
        type=float,
        default=DEFAULT_DISCOVERY_REQUEST_TIMEOUT_SECONDS,
        help="Socket timeout for each arXiv Export API request",
    )
    candidate_preset_parser.add_argument(
        "--listing-date",
        help="arXiv listing date for production announcement-batch discovery",
    )
    candidate_preset_parser.add_argument(
        "--run-date",
        help="Diagnostic candidate artifact date used only with --candidate-date; defaults to today",
    )
    candidate_preset_parser.add_argument(
        "--candidate-date",
        help="Diagnostic compatibility: explicit submitted-date window date",
    )
    candidate_preset_parser.set_defaults(func=cmd_candidate_preset)

    enrich_candidates_parser = subparsers.add_parser("enrich-candidates")
    enrich_candidates_parser.add_argument("--run-date", required=True, help="Candidate batch date")
    enrich_candidates_parser.add_argument(
        "--source",
        default="arxiv",
        help="Candidate batch filename stem, defaults to arxiv",
    )
    enrich_candidates_parser.add_argument(
        "--fresh",
        action="store_true",
        help="Recompute enrichment even when a candidate already has affiliation evidence",
    )
    enrich_candidates_parser.add_argument(
        "--skip-hf",
        action="store_true",
        help="Skip optional Hugging Face daily-papers matching",
    )
    enrich_candidates_parser.set_defaults(func=cmd_enrich_candidates)

    triage_report_parser = subparsers.add_parser("triage-report")
    triage_report_parser.add_argument("--since", required=True, help="First run date (inclusive)")
    triage_report_parser.add_argument(
        "--until",
        help="Last run date (inclusive), defaults to today",
    )
    triage_report_parser.add_argument(
        "--source",
        default="arxiv",
        help="Candidate source file stem",
    )
    triage_report_parser.set_defaults(func=cmd_triage_report)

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

    plan_shortlist_parser = subparsers.add_parser("plan-shortlist")
    plan_shortlist_parser.add_argument("--candidate-path", required=True, help="Candidate JSON path")
    plan_shortlist_parser.add_argument(
        "--max-selected",
        type=int,
        default=DEFAULT_SHORTLIST_LIMIT,
        help="Maximum papers to select for full-paper review; must be 1-10",
    )
    plan_shortlist_parser.add_argument(
        "--episode-type",
        default=_default_preset().default_episode_type,
        help="Episode type used as shortlist context",
    )
    plan_shortlist_parser.set_defaults(func=cmd_plan_shortlist)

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
    daily_run_parser.add_argument(
        "--run-date",
        help=(
            "Execution date recorded in the report and fallback identity for listing-less "
            "candidate-path diagnostics; defaults to today"
        ),
    )
    daily_run_parser.add_argument(
        "--listing-date",
        help="arXiv listing date and production episode identity",
    )
    daily_run_parser.add_argument(
        "--preset",
        choices=_preset_choices(),
        default=DEFAULT_DISCOVERY_PRESET,
        help="Discovery preset from config/discovery_presets.yaml",
    )
    daily_run_parser.add_argument(
        "--candidate-path",
        help="Use an existing candidate JSON batch instead of fetching candidates",
    )
    daily_run_parser.add_argument(
        "--page-size",
        type=int,
        default=DEFAULT_DAILY_PAGE_SIZE,
        help="Page size for submitted-date arXiv metadata pulls",
    )
    daily_run_parser.add_argument(
        "--request-timeout-seconds",
        type=float,
        default=DEFAULT_DAILY_REQUEST_TIMEOUT_SECONDS,
        help="Socket timeout for each arXiv Export API request",
    )
    daily_run_parser.add_argument("--episode-slug", default=None, help="Episode directory slug")
    daily_run_parser.add_argument(
        "--title",
        default=None,
        help=f"Episode title, defaults to '{default_daily_title('YYYY-MM-DD')}'",
    )
    daily_run_parser.add_argument("--episode-type", default=None, help="Episode type")
    daily_run_parser.add_argument("--agent", required=True, choices=AGENT_CHOICES, help="Headless agent backend")
    daily_run_parser.add_argument(
        "--fresh",
        action="store_true",
        help="Delete episode/listing-date artifacts before running",
    )
    daily_run_parser.add_argument(
        "--episode-paper-limit",
        type=int,
        default=None,
        help=(
            "Maximum papers to select for the episode from completed reviews; <=0 selects from all reviewed papers."
        ),
    )
    daily_run_parser.add_argument(
        "--skip-enrichment",
        action="store_true",
        help="Skip candidate evidence enrichment before shortlisting",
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

    reset_parser = subparsers.add_parser(
        "reset-editorial-baseline",
        help="Preview or confirm deletion of owned historical editorial state",
    )
    reset_mode = reset_parser.add_mutually_exclusive_group(required=True)
    reset_mode.add_argument("--preview", action="store_true", help="Print the exact reset manifest and token")
    reset_mode.add_argument(
        "--confirm",
        dest="confirmation",
        metavar="TOKEN",
        help="Execute only the exact reset manifest bound to TOKEN",
    )
    reset_parser.set_defaults(func=cmd_reset_editorial_baseline)

    replace_parser = subparsers.add_parser(
        "replace-episode",
        help="Preview or confirm a validated atomic episode replacement",
    )
    replace_parser.add_argument("--episode-path", required=True, help="Published episode path")
    replace_parser.add_argument(
        "--staged-episode-path",
        required=True,
        help="Validated episode path beneath .paper-radio/staging/<run-id>",
    )
    replace_mode = replace_parser.add_mutually_exclusive_group(required=True)
    replace_mode.add_argument("--preview", action="store_true", help="Print the change report and token")
    replace_mode.add_argument(
        "--confirm",
        dest="confirmation",
        metavar="TOKEN",
        help="Commit only the exact existing and staged trees bound to TOKEN",
    )
    replace_parser.set_defaults(func=cmd_replace_episode)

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
    except (RuntimeError, AuditCapsuleError, FileNotFoundError) as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
