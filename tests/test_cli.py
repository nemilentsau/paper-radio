import unittest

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

    def test_parser_accepts_candidate_arxiv_command(self):
        parser = build_parser()

        args = parser.parse_args(
            [
                "candidate-arxiv",
                "--category",
                "cs.LG",
                "--category",
                "cs.CL",
                "--max-results",
                "50",
                "--run-date",
                "2026-05-12",
                "--candidate-date",
                "2026-05-11",
            ]
        )

        self.assertEqual(args.command, "candidate-arxiv")
        self.assertEqual(args.category, ["cs.LG", "cs.CL"])
        self.assertEqual(args.max_results, 50)
        self.assertEqual(args.run_date, "2026-05-12")
        self.assertEqual(args.candidate_date, "2026-05-11")

    def test_parser_accepts_candidate_applied_domain_command(self):
        parser = build_parser()

        args = parser.parse_args(
            [
                "candidate-applied-domain",
                "--max-results",
                "100",
                "--keep-results",
                "10",
                "--page-size",
                "20",
                "--page-delay",
                "5",
                "--run-date",
                "2026-05-20",
            ]
        )

        self.assertEqual(args.command, "candidate-applied-domain")
        self.assertIsNone(args.preset)
        self.assertEqual(args.max_results, 100)
        self.assertEqual(args.keep_results, 10)
        self.assertEqual(args.page_size, 20)
        self.assertEqual(args.page_delay, 5.0)
        self.assertEqual(args.run_date, "2026-05-20")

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

    def test_parser_accepts_plan_triage_command(self):
        parser = build_parser()

        args = parser.parse_args(["plan-triage", "--candidate-path", "data/candidates/2026-05-12/arxiv.json"])

        self.assertEqual(args.command, "plan-triage")
        self.assertEqual(args.candidate_path, "data/candidates/2026-05-12/arxiv.json")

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

    def test_parser_accepts_promote_triage_command(self):
        parser = build_parser()

        args = parser.parse_args(
            [
                "promote-triage",
                "--triage-dir",
                "data/triage",
                "--manifest",
                "agent_jobs/manifests/triage.jsonl",
                "--paper-id",
                "arxiv-2605.20176",
            ]
        )

        self.assertEqual(args.command, "promote-triage")
        self.assertEqual(args.triage_dir, "data/triage")
        self.assertEqual(args.manifest, "agent_jobs/manifests/triage.jsonl")
        self.assertEqual(args.paper_id, ["arxiv-2605.20176"])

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
                "--source",
                "applied-domain",
                "--candidate-path",
                "data/candidates/2026-05-13/arxiv_applied_domain.json",
                "--category",
                "cs.LG",
                "--category",
                "cs.CL",
                "--max-results",
                "10",
                "--episode-slug",
                "01_frontier_ml_roundup",
                "--title",
                "Daily frontier ML",
                "--episode-type",
                "frontier_ml_roundup",
                "--agent",
                "codex",
                "--fresh",
                "--keep-results",
                "8",
                "--page-size",
                "20",
                "--page-delay",
                "5",
            ]
        )

        self.assertEqual(args.command, "daily-run")
        self.assertEqual(args.run_date, "2026-05-13")
        self.assertEqual(args.candidate_date, "2026-05-12")
        self.assertEqual(args.source, "applied-domain")
        self.assertEqual(args.candidate_path, "data/candidates/2026-05-13/arxiv_applied_domain.json")
        self.assertEqual(args.category, ["cs.LG", "cs.CL"])
        self.assertEqual(args.max_results, 10)
        self.assertEqual(args.episode_slug, "01_frontier_ml_roundup")
        self.assertEqual(args.title, "Daily frontier ML")
        self.assertEqual(args.episode_type, "frontier_ml_roundup")
        self.assertEqual(args.agent, "codex")
        self.assertTrue(args.fresh)
        self.assertIsNone(args.applied_preset)
        self.assertEqual(args.keep_results, 8)
        self.assertEqual(args.page_size, 20)
        self.assertEqual(args.page_delay, 5.0)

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
