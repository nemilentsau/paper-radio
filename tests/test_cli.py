import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from paper_radio.agents.usage import active_agent_usage
from paper_radio.cli import build_parser


class CliTest(unittest.TestCase):
    def test_production_commands_report_agent_usage(self):
        parser = build_parser()
        summary_fields = {
            "run_id",
            "usage_log_path",
            "summary_path",
            "call_count",
            "executed_call_count",
            "failed_call_count",
            "reused_call_count",
            "captured_usage_call_count",
            "missing_usage_call_count",
            "token_usage_totals",
            "token_usage_by_stage",
            "elapsed_seconds_total",
            "elapsed_seconds_by_stage",
        }

        def record_sample_usage(root: Path) -> None:
            recorder = active_agent_usage()
            self.assertIsNotNone(recorder)
            assert recorder is not None
            recorder.record_executed_job(
                job={
                    "job_id": "sample-job",
                    "kind": "paper-review",
                    "stage": "review",
                    "output_path": "data/reviews/sample.json",
                },
                manifest_path=root / "agent_jobs" / "manifests" / "sample.jsonl",
                agent="codex",
                model="gpt-5.6-sol",
                stdout=json.dumps(
                    {
                        "type": "turn.completed",
                        "usage": {
                            "input_tokens": 12,
                            "cached_input_tokens": 5,
                            "output_tokens": 2,
                            "total_tokens": 14,
                        },
                    }
                ),
                stderr="",
                returncode=0,
                elapsed_seconds=1.25,
            )

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            command_cases = (
                (
                    [
                        "run-job",
                        "--manifest",
                        "agent_jobs/manifests/sample.jsonl",
                        "--job-id",
                        "sample-job",
                        "--agent",
                        "codex",
                    ],
                    "paper_radio.cli.run_job",
                    lambda *args, **kwargs: (
                        record_sample_usage(root),
                        ["codex", "exec", "DO NOT SERIALIZE JOB PROMPT"],
                    )[1],
                    {
                        "result": {
                            "job_id": "sample-job",
                            "agent": "codex",
                            "executed_command_count": 1,
                        }
                    },
                ),
                (
                    [
                        "run-episode",
                        "--episode-path",
                        "episodes/2026-07-11/01_sample",
                        "--agent",
                        "codex",
                    ],
                    "paper_radio.cli.run_episode",
                    lambda *args, **kwargs: (
                        record_sample_usage(root),
                        [["codex", "exec", "DO NOT SERIALIZE EPISODE PROMPT"]],
                    )[1],
                    {"result": {"agent": "codex", "executed_command_count": 1}},
                ),
                (
                    [
                        "daily-run",
                        "--run-date",
                        "2026-07-11",
                        "--listing-date",
                        "2026-07-10",
                        "--agent",
                        "codex",
                    ],
                    "paper_radio.cli.run_daily",
                    lambda *args, **kwargs: (
                        record_sample_usage(root),
                        SimpleNamespace(to_dict=lambda: {"run_date": "2026-07-11"}),
                    )[1],
                    {"run_date": "2026-07-11"},
                ),
            )

            for argv, runner_path, runner_side_effect, expected_result in command_cases:
                with self.subTest(command=argv[0]):
                    output = StringIO()
                    error_output = StringIO()
                    args = parser.parse_args(argv)
                    with (
                        patch("paper_radio.cli.PROJECT_ROOT", root),
                        patch(runner_path, side_effect=runner_side_effect),
                        redirect_stdout(output),
                        redirect_stderr(error_output),
                    ):
                        args.func(args)

                    result = json.loads(output.getvalue())
                    self.assertNotIn("DO NOT SERIALIZE", output.getvalue())
                    self.assertEqual(
                        {key: value for key, value in result.items() if key != "agent_usage"},
                        expected_result,
                    )
                    agent_usage = result["agent_usage"]
                    self.assertEqual(set(agent_usage), summary_fields)
                    self.assertEqual(agent_usage["call_count"], 1)
                    self.assertEqual(agent_usage["captured_usage_call_count"], 1)
                    self.assertEqual(
                        agent_usage["token_usage_totals"],
                        {
                            "cached_input_tokens": 5,
                            "input_tokens": 12,
                            "output_tokens": 2,
                            "total_tokens": 14,
                        },
                    )
                    self.assertEqual(
                        agent_usage["token_usage_by_stage"]["review"]["total_tokens"],
                        14,
                    )
                    self.assertTrue((root / agent_usage["usage_log_path"]).is_file())
                    self.assertTrue((root / agent_usage["summary_path"]).is_file())
                    self.assertEqual(
                        error_output.getvalue(),
                        (
                            f"Agent usage: run_id={agent_usage['run_id']} "
                            f"summary_path={agent_usage['summary_path']}\n"
                        ),
                    )

    def test_failed_production_commands_report_usage_locator_before_reraising(self):
        parser = build_parser()

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            command_cases = (
                (
                    [
                        "run-job",
                        "--manifest",
                        "agent_jobs/manifests/sample.jsonl",
                        "--job-id",
                        "sample-job",
                        "--agent",
                        "codex",
                    ],
                    "paper_radio.cli.run_job",
                ),
                (
                    [
                        "run-episode",
                        "--episode-path",
                        "episodes/2026-07-11/01_sample",
                        "--agent",
                        "codex",
                    ],
                    "paper_radio.cli.run_episode",
                ),
                (
                    [
                        "daily-run",
                        "--run-date",
                        "2026-07-11",
                        "--listing-date",
                        "2026-07-10",
                        "--agent",
                        "codex",
                    ],
                    "paper_radio.cli.run_daily",
                ),
            )

            for argv, runner_path in command_cases:
                with self.subTest(command=argv[0]):
                    error_output = StringIO()
                    args = parser.parse_args(argv)
                    with (
                        patch("paper_radio.cli.PROJECT_ROOT", root),
                        patch(runner_path, side_effect=RuntimeError("production failed")),
                        redirect_stderr(error_output),
                    ):
                        with self.assertRaisesRegex(RuntimeError, "production failed"):
                            args.func(args)

                    locator = error_output.getvalue().strip()
                    self.assertTrue(locator.startswith("Agent usage: run_id="))
                    run_id, summary_path = locator.removeprefix("Agent usage: run_id=").split(
                        " summary_path="
                    )
                    self.assertTrue(run_id)
                    summary = json.loads((root / summary_path).read_text(encoding="utf-8"))
                    self.assertEqual(summary["run_id"], run_id)
                    self.assertEqual(summary["call_count"], 0)

    def test_failed_command_keeps_recorded_attempt_and_clears_usage_context(self):
        parser = build_parser()
        args = parser.parse_args(
            [
                "run-job",
                "--manifest",
                "agent_jobs/manifests/sample.jsonl",
                "--job-id",
                "sample-job",
                "--agent",
                "codex",
            ]
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            error_output = StringIO()

            def record_then_fail(*runner_args, **runner_kwargs):
                recorder = active_agent_usage()
                self.assertIsNotNone(recorder)
                assert recorder is not None
                recorder.record_executed_job(
                    job={
                        "job_id": "sample-job",
                        "kind": "review",
                        "output_path": "data/reviews/sample.json",
                    },
                    manifest_path=root / "agent_jobs" / "manifests" / "sample.jsonl",
                    agent="codex",
                    model="gpt-5.6-sol",
                    stdout="",
                    stderr="agent failed\n",
                    returncode=9,
                    elapsed_seconds=0.5,
                )
                raise RuntimeError("production failed after attempt")

            with (
                patch("paper_radio.cli.PROJECT_ROOT", root),
                patch("paper_radio.cli.run_job", side_effect=record_then_fail),
                redirect_stderr(error_output),
            ):
                with self.assertRaisesRegex(RuntimeError, "failed after attempt"):
                    args.func(args)

            self.assertIsNone(active_agent_usage())
            _, summary_path = error_output.getvalue().strip().split(" summary_path=")
            summary = json.loads((root / summary_path).read_text(encoding="utf-8"))
            self.assertEqual(summary["call_count"], 1)
            self.assertEqual(summary["executed_call_count"], 1)
            self.assertEqual(summary["failed_call_count"], 1)

    def test_dry_run_output_is_unchanged_and_creates_no_usage_logs(self):
        parser = build_parser()

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            cases = (
                (
                    [
                        "run-job",
                        "--manifest",
                        "agent_jobs/manifests/sample.jsonl",
                        "--job-id",
                        "sample-job",
                        "--agent",
                        "codex",
                        "--dry-run",
                    ],
                    "paper_radio.cli.run_job",
                    ["codex", "exec", "sample"],
                ),
                (
                    [
                        "run-episode",
                        "--episode-path",
                        "episodes/2026-07-11/01_sample",
                        "--agent",
                        "codex",
                        "--dry-run",
                    ],
                    "paper_radio.cli.run_episode",
                    ["review-sample", "source-dossier"],
                ),
            )

            for argv, runner_path, dry_result in cases:
                with self.subTest(command=argv[0]):
                    output = StringIO()
                    error_output = StringIO()
                    args = parser.parse_args(argv)
                    with (
                        patch("paper_radio.cli.PROJECT_ROOT", root),
                        patch(runner_path, return_value=dry_result),
                        redirect_stdout(output),
                        redirect_stderr(error_output),
                    ):
                        args.func(args)

                    self.assertEqual(output.getvalue(), json.dumps(dry_result, indent=2) + "\n")
                    self.assertEqual(error_output.getvalue(), "")

            self.assertFalse((root / "logs" / "agent-runs").exists())

    def test_parser_accepts_plan_episode_command(self):
        parser = build_parser()

        args = parser.parse_args(["plan-episode", "--episode-path", "episodes/2026-05-12/01_peft"])

        self.assertEqual(args.command, "plan-episode")
        self.assertEqual(args.episode_path, "episodes/2026-05-12/01_peft")

    def test_parser_accepts_dossier_only_episode_run(self):
        parser = build_parser()

        args = parser.parse_args(
            [
                "run-episode",
                "--episode-path",
                "episodes/2026-05-12/01_peft",
                "--agent",
                "codex",
                "--dry-run",
                "--dossier-only",
            ]
        )

        self.assertEqual(args.command, "run-episode")
        self.assertEqual(args.episode_path, "episodes/2026-05-12/01_peft")
        self.assertEqual(args.agent, "codex")
        self.assertTrue(args.dry_run)
        self.assertTrue(args.dossier_only)

    def test_parser_accepts_candidate_preset_command(self):
        parser = build_parser()

        args = parser.parse_args(
            [
                "candidate-preset",
                "--preset",
                "applied",
                "--page-size",
                "50",
                "--max-candidates-per-query",
                "12",
                "--request-timeout-seconds",
                "90",
                "--run-date",
                "2026-05-12",
                "--candidate-date",
                "2026-05-11",
            ]
        )

        self.assertEqual(args.command, "candidate-preset")
        self.assertEqual(args.preset, "applied")
        self.assertEqual(args.page_size, 50)
        self.assertEqual(args.max_candidates_per_query, 12)
        self.assertEqual(args.request_timeout_seconds, 90.0)
        self.assertEqual(args.run_date, "2026-05-12")
        self.assertEqual(args.candidate_date, "2026-05-11")

    def test_parser_accepts_listing_date_for_candidate_preset(self):
        parser = build_parser()

        args = parser.parse_args(
            ["candidate-preset", "--preset", "frontier", "--listing-date", "2026-07-10"]
        )

        self.assertEqual(args.listing_date, "2026-07-10")
        self.assertIsNone(args.candidate_date)

    def test_candidate_preset_rejects_listing_date_with_candidate_date(self):
        parser = build_parser()
        args = parser.parse_args(
            [
                "candidate-preset",
                "--listing-date",
                "2026-07-10",
                "--candidate-date",
                "2026-07-09",
            ]
        )

        with self.assertRaisesRegex(ValueError, "listing_date.*candidate_date"):
            args.func(args)

    def test_candidate_preset_rejects_listing_date_with_ignored_run_date(self):
        parser = build_parser()
        args = parser.parse_args(
            [
                "candidate-preset",
                "--listing-date",
                "2026-07-10",
                "--run-date",
                "2026-07-12",
            ]
        )

        with (
            patch(
                "paper_radio.cli.fetch_candidates_for_preset",
                side_effect=AssertionError("must reject ignored run_date before fetch"),
            ),
            self.assertRaisesRegex(ValueError, "listing_date.*run_date"),
        ):
            args.func(args)

    def test_candidate_preset_listing_mode_rejects_candidate_cap_before_fetch(self):
        parser = build_parser()
        args = parser.parse_args(
            [
                "candidate-preset",
                "--listing-date",
                "2026-07-10",
                "--max-candidates-per-query",
                "1",
            ]
        )

        with (
            patch(
                "paper_radio.cli.fetch_candidates_for_preset",
                side_effect=AssertionError("must reject before fetch"),
            ),
            self.assertRaisesRegex(ValueError, "max_candidates_per_query.*listing_date"),
        ):
            args.func(args)

    def test_candidate_preset_listing_mode_resolves_batch_and_uses_listing_namespace(self):
        parser = build_parser()
        args = parser.parse_args(
            ["candidate-preset", "--listing-date", "2026-07-10", "--preset", "frontier"]
        )
        root = Path("/tmp/paper-radio")
        batch = SimpleNamespace(listing_date="2026-07-10")
        paths = SimpleNamespace(
            json_path=root / "data/candidates/2026-07-10/arxiv.json",
            markdown_path=root / "data/candidates/2026-07-10/arxiv.md",
        )

        with (
            patch("paper_radio.cli.PROJECT_ROOT", root),
            patch("paper_radio.cli.resolve_announcement_batch", return_value=batch) as resolve_batch,
            patch("paper_radio.cli.fetch_candidates_for_preset", return_value=paths) as fetch,
            redirect_stdout(StringIO()),
        ):
            args.func(args)

        resolve_batch.assert_called_once_with(
            root / "config/arxiv_announcement_schedule.yaml",
            "2026-07-10",
        )
        self.assertEqual(fetch.call_args.kwargs["run_date"], "2026-07-10")
        self.assertIs(fetch.call_args.kwargs["announcement_batch"], batch)

    def test_candidate_preset_candidate_date_diagnostic_mode_remains_functional(self):
        parser = build_parser()
        args = parser.parse_args(
            [
                "candidate-preset",
                "--run-date",
                "2026-07-12",
                "--candidate-date",
                "2026-07-10",
                "--max-candidates-per-query",
                "2",
            ]
        )
        root = Path("/tmp/paper-radio")
        paths = SimpleNamespace(
            json_path=root / "data/candidates/2026-07-12/arxiv.json",
            markdown_path=root / "data/candidates/2026-07-12/arxiv.md",
        )

        with (
            patch("paper_radio.cli.PROJECT_ROOT", root),
            patch("paper_radio.cli.fetch_candidates_for_preset", return_value=paths) as fetch,
            redirect_stdout(StringIO()),
        ):
            args.func(args)

        self.assertEqual(fetch.call_args.kwargs["run_date"], "2026-07-12")
        self.assertEqual(fetch.call_args.kwargs["candidate_date"], "2026-07-10")
        self.assertEqual(fetch.call_args.kwargs["max_candidates_per_query"], 2)

    def test_candidate_preset_defaults_to_unbounded_candidate_pull(self):
        parser = build_parser()

        args = parser.parse_args(["candidate-preset"])

        self.assertEqual(args.command, "candidate-preset")
        self.assertEqual(args.page_size, 100)
        self.assertIsNone(args.max_candidates_per_query)
        self.assertEqual(args.request_timeout_seconds, 30.0)

    def test_parser_accepts_ingest_arxiv_command(self):
        parser = build_parser()

        args = parser.parse_args(["ingest-arxiv", "--id", "2604.01694", "--id", "2604.09999"])

        self.assertEqual(args.command, "ingest-arxiv")
        self.assertEqual(args.id, ["2604.01694", "2604.09999"])

    def test_parser_accepts_fetch_sources_command(self):
        parser = build_parser()

        args = parser.parse_args(["fetch-sources", "--paper-id", "arxiv-2605.10933"])

        self.assertEqual(args.command, "fetch-sources")
        self.assertEqual(args.paper_id, ["arxiv-2605.10933"])

    def test_parser_accepts_plan_shortlist_command(self):
        parser = build_parser()

        args = parser.parse_args(
            [
                "plan-shortlist",
                "--candidate-path",
                "data/candidates/2026-05-25/arxiv.json",
                "--max-selected",
                "10",
                "--episode-type",
                "frontier_ml_roundup",
            ]
        )

        self.assertEqual(args.command, "plan-shortlist")
        self.assertEqual(args.candidate_path, "data/candidates/2026-05-25/arxiv.json")
        self.assertEqual(args.max_selected, 10)
        self.assertEqual(args.episode_type, "frontier_ml_roundup")

    def test_parser_accepts_create_episode_command(self):
        parser = build_parser()

        args = parser.parse_args(
            [
                "create-episode",
                "--episode-path",
                "episodes/2026-05-12/01_peft",
                "--title",
                "PEFT papers with stale baselines",
                "--episode-type",
                "comparison",
                "--paper-id",
                "arxiv-2604.01694",
                "--allow-repeat-paper",
                "--repeat-reason",
                "This paper anchors a second comparison episode.",
            ]
        )

        self.assertEqual(args.command, "create-episode")
        self.assertEqual(args.paper_id, ["arxiv-2604.01694"])
        self.assertTrue(args.allow_repeat_paper)
        self.assertEqual(args.repeat_reason, "This paper anchors a second comparison episode.")

    def test_parser_accepts_daily_run_command(self):
        parser = build_parser()

        args = parser.parse_args(
            [
                "daily-run",
                "--run-date",
                "2026-05-13",
                "--listing-date",
                "2026-05-12",
                "--preset",
                "applied",
                "--candidate-path",
                "data/candidates/2026-05-13/arxiv_applied_domain.json",
                "--page-size",
                "10",
                "--request-timeout-seconds",
                "90",
                "--episode-slug",
                "01_frontier_ml_roundup",
                "--title",
                "Daily frontier ML",
                "--episode-type",
                "frontier_ml_roundup",
                "--agent",
                "codex",
                "--fresh",
                "--skip-enrichment",
            ]
        )

        self.assertEqual(args.command, "daily-run")
        self.assertEqual(args.run_date, "2026-05-13")
        self.assertEqual(args.listing_date, "2026-05-12")
        self.assertEqual(args.preset, "applied")
        self.assertEqual(args.candidate_path, "data/candidates/2026-05-13/arxiv_applied_domain.json")
        self.assertEqual(args.page_size, 10)
        self.assertFalse(hasattr(args, "max_candidates_per_query"))
        self.assertEqual(args.request_timeout_seconds, 90.0)
        self.assertEqual(args.episode_slug, "01_frontier_ml_roundup")
        self.assertEqual(args.title, "Daily frontier ML")
        self.assertEqual(args.episode_type, "frontier_ml_roundup")
        self.assertEqual(args.agent, "codex")
        self.assertTrue(args.fresh)
        self.assertTrue(args.skip_enrichment)

    def test_daily_run_parser_rejects_candidate_date_flag(self):
        parser = build_parser()

        with self.assertRaises(SystemExit):
            parser.parse_args(
                ["daily-run", "--candidate-date", "2026-07-10", "--agent", "codex"]
            )

    def test_daily_run_dispatch_preserves_mismatched_listing_and_candidate_path(self):
        parser = build_parser()
        args = parser.parse_args(
            [
                "daily-run",
                "--run-date",
                "2026-07-12",
                "--listing-date",
                "2026-07-10",
                "--candidate-path",
                "data/candidates/2026-07-12/arxiv.json",
                "--agent",
                "codex",
            ]
        )
        recorder = SimpleNamespace(summary=SimpleNamespace(to_dict=lambda: {}))
        report = SimpleNamespace(to_dict=lambda: {"listing_date": "2026-07-10"})

        with (
            patch("paper_radio.cli._start_agent_usage", return_value=recorder),
            patch("paper_radio.cli.run_daily", return_value=report) as run,
            redirect_stdout(StringIO()),
        ):
            args.func(args)

        self.assertEqual(run.call_args.kwargs["run_date"], "2026-07-12")
        self.assertEqual(run.call_args.kwargs["listing_date"], "2026-07-10")
        self.assertEqual(
            run.call_args.kwargs["candidate_path"],
            Path("data/candidates/2026-07-12/arxiv.json"),
        )

    def test_daily_run_requires_listing_date_without_candidate_path(self):
        parser = build_parser()
        args = parser.parse_args(["daily-run", "--agent", "codex"])

        with (
            patch(
                "paper_radio.cli._start_agent_usage",
                side_effect=AssertionError("must reject before starting production"),
            ),
            self.assertRaisesRegex(ValueError, "listing_date.*candidate_path"),
        ):
            args.func(args)

    def test_daily_run_parser_rejects_candidate_cap_in_all_modes(self):
        parser = build_parser()

        for source_args in (
            ["--listing-date", "2026-07-10"],
            ["--candidate-path", "data/candidates/2026-07-10/arxiv.json"],
        ):
            with self.subTest(source_args=source_args), self.assertRaises(SystemExit):
                parser.parse_args(
                    [
                        "daily-run",
                        *source_args,
                        "--max-candidates-per-query",
                        "1",
                        "--agent",
                        "codex",
                    ]
                )

    def test_daily_run_fresh_help_names_listing_identity(self):
        parser = build_parser()
        output = StringIO()

        with redirect_stdout(output), self.assertRaises(SystemExit):
            parser.parse_args(["daily-run", "--help"])

        normalized_help = " ".join(output.getvalue().split())
        self.assertIn("episode/listing-date artifacts", normalized_help)
        self.assertIn(
            "Execution date recorded in the report and fallback identity for listing-less "
            "candidate-path diagnostics; defaults to today",
            normalized_help,
        )

    def test_parser_accepts_enrich_candidates_command(self):
        parser = build_parser()

        args = parser.parse_args(
            [
                "enrich-candidates",
                "--run-date",
                "2026-05-13",
                "--source",
                "arxiv_applied_domain",
                "--fresh",
                "--skip-hf",
            ]
        )

        self.assertEqual(args.command, "enrich-candidates")
        self.assertEqual(args.run_date, "2026-05-13")
        self.assertEqual(args.source, "arxiv_applied_domain")
        self.assertTrue(args.fresh)
        self.assertTrue(args.skip_hf)

    def test_enrich_candidates_command_prints_summary_for_resolved_batch(self):
        parser = build_parser()
        args = parser.parse_args(
            ["enrich-candidates", "--run-date", "2026-05-13", "--fresh", "--skip-hf"]
        )
        root = Path("/tmp/paper-radio")
        output = StringIO()

        with (
            patch("paper_radio.cli.PROJECT_ROOT", root),
            patch("paper_radio.cli.enrich_candidate_batch") as enrich,
            redirect_stdout(output),
        ):
            enrich.return_value.to_dict.return_value = {"total": 3, "enriched": 2}
            args.func(args)

        enrich.assert_called_once_with(
            root,
            root / "data" / "candidates" / "2026-05-13" / "arxiv.json",
            fresh=True,
            include_hf=False,
        )
        self.assertEqual(json.loads(output.getvalue()), {"total": 3, "enriched": 2})

    def test_daily_run_defaults_to_unbounded_candidate_pull(self):
        parser = build_parser()

        args = parser.parse_args(["daily-run", "--agent", "codex"])

        self.assertEqual(args.command, "daily-run")
        self.assertEqual(args.page_size, 100)
        self.assertFalse(hasattr(args, "max_candidates_per_query"))
        self.assertEqual(args.request_timeout_seconds, 30.0)
        self.assertFalse(args.skip_enrichment)

    def test_parser_accepts_triage_report_command(self):
        parser = build_parser()

        args = parser.parse_args(
            [
                "triage-report",
                "--since",
                "2026-07-01",
                "--until",
                "2026-07-09",
                "--source",
                "arxiv_applied_domain",
            ]
        )

        self.assertEqual(args.command, "triage-report")
        self.assertEqual(args.since, "2026-07-01")
        self.assertEqual(args.until, "2026-07-09")
        self.assertEqual(args.source, "arxiv_applied_domain")

    def test_triage_report_command_writes_report_and_prints_summary(self):
        parser = build_parser()
        args = parser.parse_args(
            ["triage-report", "--since", "2026-07-01", "--until", "2026-07-09"]
        )
        root = Path("/tmp/paper-radio")
        report = {
            "since": "2026-07-01",
            "until": "2026-07-09",
            "source": "arxiv",
            "days": [{"run_date": "2026-07-09"}],
            "gap_dates": ["2026-07-08"],
        }
        report_path = root / "data" / "triage" / "reports" / "report.md"
        output = StringIO()

        with (
            patch("paper_radio.cli.PROJECT_ROOT", root),
            patch("paper_radio.cli.build_triage_report", return_value=report) as build_report,
            patch("paper_radio.cli.write_triage_report", return_value=report_path) as write_report,
            redirect_stdout(output),
        ):
            args.func(args)

        build_report.assert_called_once_with(root, "2026-07-01", "2026-07-09", "arxiv")
        write_report.assert_called_once_with(root, report)
        self.assertEqual(
            json.loads(output.getvalue()),
            {"report_path": str(report_path), "gap_dates": ["2026-07-08"], "days": 1},
        )

    def test_parser_accepts_audit_and_audio_review_commands(self):
        parser = build_parser()

        validate_args = parser.parse_args(
            ["validate-episode", "--episode-path", "episodes/2026-05-13/01_frontier_ml_roundup"]
        )
        audit_args = parser.parse_args(["audit-episodes", "--require-audio-review"])
        audio_args = parser.parse_args(
            ["init-audio-review", "--episode-path", "episodes/2026-05-13/01_frontier_ml_roundup", "--overwrite"]
        )

        self.assertEqual(validate_args.command, "validate-episode")
        self.assertFalse(validate_args.require_audio_review)
        self.assertEqual(audit_args.command, "audit-episodes")
        self.assertTrue(audit_args.require_audio_review)
        self.assertEqual(audio_args.command, "init-audio-review")
        self.assertTrue(audio_args.overwrite)

    def test_parser_accepts_editorial_commands(self):
        parser = build_parser()

        index_args = parser.parse_args(["editorial-index"])
        paper_args = parser.parse_args(
            [
                "editorial-save-paper-decision",
                "--paper-id",
                "arxiv-2605.20158",
                "--status",
                "starred",
                "--notes",
                "Strong hook.",
                "--tags",
                "medical, grounding",
            ]
        )
        episode_args = parser.parse_args(
            [
                "editorial-save-episode-review",
                "--episode-path",
                "episodes/2026-05-24/01_frontier_ml_roundup",
                "--status",
                "needs_review",
            ]
        )
        idea_args = parser.parse_args(
            [
                "editorial-save-research-idea",
                "--idea-id",
                "visual-grounding",
                "--title",
                "Visual grounding failures",
                "--status",
                "seed",
                "--paper-id",
                "arxiv-2605.20158",
            ]
        )

        self.assertEqual(index_args.command, "editorial-index")
        self.assertEqual(paper_args.command, "editorial-save-paper-decision")
        self.assertEqual(paper_args.status, "starred")
        self.assertEqual(episode_args.command, "editorial-save-episode-review")
        self.assertEqual(episode_args.status, "needs_review")
        self.assertEqual(idea_args.command, "editorial-save-research-idea")
        self.assertEqual(idea_args.paper_id, ["arxiv-2605.20158"])

    def test_lifecycle_commands_require_exactly_one_noninteractive_mode(self):
        parser = build_parser()
        common_replace = [
            "replace-episode",
            "--episode-path",
            "episodes/2026-07-10/01_frontier_ml_roundup",
            "--staged-episode-path",
            ".paper-radio/staging/run/episodes/2026-07-10/01_frontier_ml_roundup",
        ]

        for argv in (
            ["reset-editorial-baseline"],
            ["reset-editorial-baseline", "--preview", "--confirm", "0" * 64],
            common_replace,
            [*common_replace, "--preview", "--confirm", "0" * 64],
        ):
            with self.subTest(argv=argv), self.assertRaises(SystemExit):
                parser.parse_args(argv)

    def test_reset_lifecycle_command_previews_and_confirms_json_result(self):
        parser = build_parser()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            history = root / "data/series/episode_angles.jsonl"
            history.parent.mkdir(parents=True)
            history.write_text('{"episode_id":"old"}\n', encoding="utf-8")
            vocab = root / "data/memory/vocab.json"
            vocab.parent.mkdir(parents=True)
            vocab.write_text("{}\n", encoding="utf-8")

            preview_output = StringIO()
            preview_args = parser.parse_args(["reset-editorial-baseline", "--preview"])
            with patch("paper_radio.cli.PROJECT_ROOT", root), redirect_stdout(preview_output):
                preview_args.func(preview_args)
            preview = json.loads(preview_output.getvalue())

            self.assertEqual(preview["tracked_paths"], ["data/series/episode_angles.jsonl"])
            self.assertEqual(preview["ignored_paths"], [])
            self.assertRegex(preview["confirmation"], r"^[0-9a-f]{64}$")

            confirm_output = StringIO()
            confirm_args = parser.parse_args(
                ["reset-editorial-baseline", "--confirm", preview["confirmation"]]
            )
            with patch("paper_radio.cli.PROJECT_ROOT", root), redirect_stdout(confirm_output):
                confirm_args.func(confirm_args)
            result = json.loads(confirm_output.getvalue())

            self.assertEqual(result["deleted"], ["data/series/episode_angles.jsonl"])
            self.assertIn("data/reviews", result["already_absent"])
            self.assertEqual(result["retained"], ["data/memory/vocab.json"])
            self.assertEqual(history.read_bytes(), b"")

    def test_replace_lifecycle_command_prints_preview_and_confirmed_path(self):
        parser = build_parser()
        episode_path = "episodes/2026-07-10/01_frontier_ml_roundup"
        staged_path = f".paper-radio/staging/run/{episode_path}"
        preview_record = {
            "schema_version": 1,
            "episode_path": episode_path,
            "candidate_universe": {"changed": True},
            "reviewed_papers": {"changed": True},
            "selection": {"selected": {"changed": True}, "scores": {"changed": True}},
            "dossier": {"content_changed": True},
            "existing_tree_sha256": "1" * 64,
            "staged_tree_sha256": "2" * 64,
            "confirmation": "3" * 64,
        }

        preview_output = StringIO()
        preview_args = parser.parse_args(
            [
                "replace-episode",
                "--episode-path",
                episode_path,
                "--staged-episode-path",
                staged_path,
                "--preview",
            ]
        )
        with (
            patch("paper_radio.cli.preview_episode_replacement", return_value=preview_record),
            redirect_stdout(preview_output),
        ):
            preview_args.func(preview_args)
        self.assertEqual(json.loads(preview_output.getvalue()), preview_record)

        confirm_output = StringIO()
        confirm_args = parser.parse_args(
            [
                "replace-episode",
                "--episode-path",
                episode_path,
                "--staged-episode-path",
                staged_path,
                "--confirm",
                "3" * 64,
            ]
        )
        with (
            patch(
                "paper_radio.cli.confirm_episode_replacement",
                return_value=Path("/repo") / episode_path,
            ),
            redirect_stdout(confirm_output),
        ):
            confirm_args.func(confirm_args)
        self.assertEqual(json.loads(confirm_output.getvalue()), {"episode_path": episode_path})


if __name__ == "__main__":
    unittest.main()
