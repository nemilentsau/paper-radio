import json
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from paper_radio.cli import build_parser


class CliTest(unittest.TestCase):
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
                "--candidate-date",
                "2026-05-12",
                "--preset",
                "applied",
                "--candidate-path",
                "data/candidates/2026-05-13/arxiv_applied_domain.json",
                "--page-size",
                "10",
                "--max-candidates-per-query",
                "6",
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
        self.assertEqual(args.candidate_date, "2026-05-12")
        self.assertEqual(args.preset, "applied")
        self.assertEqual(args.candidate_path, "data/candidates/2026-05-13/arxiv_applied_domain.json")
        self.assertEqual(args.page_size, 10)
        self.assertEqual(args.max_candidates_per_query, 6)
        self.assertEqual(args.request_timeout_seconds, 90.0)
        self.assertEqual(args.episode_slug, "01_frontier_ml_roundup")
        self.assertEqual(args.title, "Daily frontier ML")
        self.assertEqual(args.episode_type, "frontier_ml_roundup")
        self.assertEqual(args.agent, "codex")
        self.assertTrue(args.fresh)
        self.assertTrue(args.skip_enrichment)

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
        self.assertIsNone(args.max_candidates_per_query)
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


if __name__ == "__main__":
    unittest.main()
