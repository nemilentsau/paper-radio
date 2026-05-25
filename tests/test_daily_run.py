import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from paper_radio.episodes.daily import _triage_output_paths, run_daily
from paper_radio.episodes.planning import EpisodeJobPlan
from paper_radio.records.candidates import CandidatePaths
from paper_radio.records.papers import PaperRecord, write_paper_record
from paper_radio.triage.planning import TriageJobPlan
from paper_radio.triage.promotion import TriagePromotionResult


def make_paper(paper_id: str) -> PaperRecord:
    source_id = paper_id.removeprefix("arxiv-")
    return PaperRecord(
        paper_id=paper_id,
        source="arxiv",
        source_id=source_id,
        title=f"Paper {paper_id}",
        authors=("Ada Lovelace",),
        abstract="A paper abstract.",
        published_at="2026-05-13T00:00:00Z",
        updated_at="2026-05-13T00:00:00Z",
        categories=("cs.LG",),
        pdf_url=f"https://arxiv.org/pdf/{source_id}",
        abs_url=f"https://arxiv.org/abs/{source_id}",
        source_types=("arxiv_recent",),
        status="candidate",
    )


class DailyRunTest(unittest.TestCase):
    def write_candidates(self, root: Path, run_date: str, paper_ids: list[str]) -> Path:
        candidate_dir = root / "data" / "candidates" / run_date
        candidate_dir.mkdir(parents=True, exist_ok=True)
        candidate_path = candidate_dir / "arxiv.json"
        candidate_path.write_text(
            json.dumps([make_paper(paper_id).to_dict() for paper_id in paper_ids]),
            encoding="utf-8",
        )
        (candidate_dir / "arxiv.md").write_text("# candidates\n", encoding="utf-8")
        return candidate_path

    def write_triage_manifest(self, root: Path, paper_ids: list[str]) -> None:
        jobs = [
            {
                "job_id": f"triage-{paper_id}",
                "kind": "triage",
                "paper_id": paper_id,
                "candidate": make_paper(paper_id).to_dict(),
                "input_paths": ["data/candidates/2026-05-13/arxiv.json"],
                "output_path": f"data/triage/{paper_id}.json",
            }
            for paper_id in paper_ids
        ]
        manifest = root / "agent_jobs" / "manifests" / "triage.jsonl"
        manifest.parent.mkdir(parents=True)
        manifest.write_text("\n".join(json.dumps(job) for job in jobs) + "\n", encoding="utf-8")

    def write_triage_records(self, root: Path, scores: dict[str, float]) -> None:
        triage_dir = root / "data" / "triage"
        triage_dir.mkdir(parents=True, exist_ok=True)
        for paper_id, score in scores.items():
            (triage_dir / f"{paper_id}.json").write_text(
                json.dumps(
                    {
                        "paper_id": paper_id,
                        "title": f"Paper {paper_id}",
                        "core_claim": "The paper has a concrete applied workflow claim.",
                        "triage_rationale": "The abstract is specific enough for applied-domain triage.",
                        "topic_tags": ["applied-ml"],
                        "likely_red_flags": ["The abstract does not prove deployment readiness."],
                        "research_score_estimate": 6.0,
                        "podcast_score_estimate": score,
                        "decision": "advance_to_review",
                    }
                ),
                encoding="utf-8",
            )

    def write_review_record(self, root: Path, paper_id: str, podcast_score: float = 7.0) -> None:
        review_dir = root / "data" / "reviews"
        review_dir.mkdir(parents=True, exist_ok=True)
        (review_dir / f"{paper_id}.json").write_text(
            json.dumps(
                {
                    "paper_id": paper_id,
                    "one_line_claim": "The paper makes a concrete and reviewable claim about an ML system.",
                    "what_they_tested": "The review describes the full-paper experiments and evaluation setup.",
                    "strongest_point": "The strongest point is a clear mechanism connected to measured evidence.",
                    "weakest_point": "The weakest point is that deployment validity remains only partly tested.",
                    "missing_baselines": ["A stronger prior-system baseline is needed for calibration."],
                    "missing_ablations": ["A direct mechanism ablation is missing from the evidence."],
                    "red_flags": ["The paper may overstate workflow readiness from proxy evidence."],
                    "positive_signals": ["The method is evaluated with enough detail to support critique."],
                    "research_score": 7.0,
                    "podcast_score": podcast_score,
                    "overclaim_score": 5.0,
                    "replication_interest": 6.0,
                    "verdict": "Worth considering for the episode after comparing it with reviewed peers.",
                    "citations": [f"data/papers/fulltext/{paper_id}.txt"],
                }
            ),
            encoding="utf-8",
        )

    def test_run_daily_reuses_candidates_runs_missing_triage_and_builds_one_episode(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = self.write_candidates(root, "2026-05-13", ["arxiv-2605.00001", "arxiv-2605.00002"])
            self.write_triage_manifest(root, ["arxiv-2605.00001", "arxiv-2605.00002"])
            self.write_triage_records(root, {"arxiv-2605.00001": 6.0})
            for paper_id in ["arxiv-2605.00001", "arxiv-2605.00002"]:
                write_paper_record(root, make_paper(paper_id))

            def fake_promote(*args, **kwargs):
                self.assertEqual(kwargs["paper_ids"], ["arxiv-2605.00001", "arxiv-2605.00002"])
                return TriagePromotionResult(
                    promoted_paper_ids=["arxiv-2605.00001", "arxiv-2605.00002"],
                    skipped_paper_ids=[],
                    unrecognized_paper_ids=[],
                )

            def fake_fetch(root: Path, paper_id: str):
                paper = make_paper(paper_id)
                pdf_path = root / "data" / "papers" / "pdfs" / f"{paper_id}.pdf"
                text_path = root / "data" / "papers" / "fulltext" / f"{paper_id}.txt"
                pdf_path.parent.mkdir(parents=True, exist_ok=True)
                text_path.parent.mkdir(parents=True, exist_ok=True)
                pdf_path.write_bytes(b"%PDF fake")
                text_path.write_text("x" * 1200, encoding="utf-8")
                write_paper_record(
                    root,
                    PaperRecord.from_dict(
                        {
                            **paper.to_dict(),
                            "local_pdf_path": pdf_path.relative_to(root).as_posix(),
                            "full_text_path": text_path.relative_to(root).as_posix(),
                        }
                    ),
                )

            def fail_fetch_candidates(*args, **kwargs):
                raise AssertionError("existing candidate batch should be reused")

            def fake_run_episode(episode_path: str, agent: str, *, root: Path):
                marker = root / episode_path / "episode_was_run.txt"
                marker.write_text(agent, encoding="utf-8")
                return [["episode"]]

            with (
                patch(
                    "paper_radio.discovery.candidate_sources.fetch_recent_candidates",
                    side_effect=fail_fetch_candidates,
                ),
                patch("paper_radio.episodes.daily.write_triage_job_manifest") as plan_triage,
                patch(
                    "paper_radio.episodes.daily.run_job",
                    side_effect=lambda *args, **kwargs: self.write_triage_records(root, {"arxiv-2605.00002": 6.0}),
                ),
                patch("paper_radio.episodes.daily.promote_triage_results", side_effect=fake_promote),
                patch("paper_radio.episodes.daily.fetch_paper_source", side_effect=fake_fetch),
                patch("paper_radio.episodes.daily.write_episode_job_manifests") as plan_episode,
                patch("paper_radio.episodes.daily.run_episode", side_effect=fake_run_episode),
            ):
                plan_triage.return_value = TriageJobPlan(
                    job_ids=["triage-arxiv-2605.00001", "triage-arxiv-2605.00002"]
                )
                plan_episode.return_value = EpisodeJobPlan(
                    review_job_ids=["review-arxiv-2605.00001", "review-arxiv-2605.00002"],
                    source_dossier_job_id="episode-2026-05-13-01-frontier-ml-roundup-dossier",
                )

                report = run_daily(
                    root=root,
                    run_date="2026-05-13",
                    categories=["cs.LG"],
                    max_results=2,
                    episode_slug="01_frontier_ml_roundup",
                    title="Daily frontier ML",
                    episode_type="frontier_ml_roundup",
                    agent="codex",
                )

            self.assertEqual(report.candidate_path, candidate_path)
            self.assertEqual(report.candidate_source, "arxiv")
            self.assertEqual(report.promoted_paper_ids, ["arxiv-2605.00001", "arxiv-2605.00002"])
            self.assertEqual(report.triage_job_ids_run, ["triage-arxiv-2605.00002"])
            self.assertEqual(report.fetched_source_paper_ids, ["arxiv-2605.00001", "arxiv-2605.00002"])
            self.assertEqual(report.episode_commands_run, 1)
            self.assertEqual(report.episode_path, Path("episodes/2026-05-13/01_frontier_ml_roundup"))
            self.assertEqual((root / report.episode_path / "episode_was_run.txt").read_text(), "codex")
            self.assertTrue((root / "data" / "papers" / "fulltext" / "arxiv-2605.00001.txt").exists())
            self.assertTrue((root / "data" / "papers" / "fulltext" / "arxiv-2605.00002.txt").exists())

    def test_run_daily_shortlists_large_arxiv_batches_before_per_paper_triage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = [f"arxiv-2605.{index:05d}" for index in range(1, 12)]
            selected_ids = paper_ids[1:11]
            candidate_path = self.write_candidates(root, "2026-05-25", paper_ids)

            def write_shortlist_output() -> None:
                output_path = root / "data" / "triage" / "shortlists" / "2026-05-25" / "arxiv.json"
                output_path.parent.mkdir(parents=True, exist_ok=True)
                output_path.write_text(
                    json.dumps(
                        {
                            "candidate_path": "data/candidates/2026-05-25/arxiv.json",
                            "max_selected": 10,
                            "selection_mode": "hybrid",
                            "prior_angle_use": "Prior angles are context, not a forced reuse decision.",
                            "selected_papers": [
                                {
                                    "paper_id": paper_id,
                                    "title": f"Paper {paper_id}",
                                    "selection_rationale": "The abstract gives a concrete review target.",
                                    "expected_episode_value": "This candidate adds useful contrast to the batch.",
                                    "relation_to_prior_angles": "independent",
                                    "research_score_estimate": 7.0,
                                    "podcast_score_estimate": 7.0,
                                }
                                for paper_id in selected_ids
                            ],
                            "portfolio_rationale": "The selected set avoids redundant abstract patterns.",
                            "notable_rejected_themes": [],
                            "citations": ["data/candidates/2026-05-25/arxiv.json"],
                            "missing_inputs": [],
                        }
                    ),
                    encoding="utf-8",
                )

            final_ids = selected_ids[:4]

            def write_selection_output() -> None:
                output_path = root / "episodes" / "2026-05-25" / "01_frontier_ml_roundup" / "episode_selection.json"
                output_path.parent.mkdir(parents=True, exist_ok=True)
                review_paths = [f"data/reviews/{paper_id}.json" for paper_id in selected_ids]
                output_path.write_text(
                    json.dumps(
                        {
                            "episode_id": "episode-2026-05-25-01-frontier-ml-roundup",
                            "title": "Daily frontier ML",
                            "episode_type": "frontier_ml_roundup",
                            "review_paths": review_paths,
                            "max_selected": 10,
                            "selection_rationale": (
                                "The selected papers are the strongest reviewed anchors and comparisons for this "
                                "episode, while the rest are weaker or redundant after reading the reviews."
                            ),
                            "selected_papers": [
                                {
                                    "paper_id": paper_id,
                                    "episode_role": "anchor" if index == 0 else "supporting",
                                    "selection_rationale": (
                                        "The review shows concrete evidence and strong episode value."
                                    ),
                                    "research_score": 7.0,
                                    "podcast_score": 7.5,
                                }
                                for index, paper_id in enumerate(final_ids)
                            ],
                            "rejected_papers": [
                                {
                                    "paper_id": paper_id,
                                    "rejection_rationale": (
                                        "The review makes this paper less central than the selected set."
                                    ),
                                }
                                for paper_id in selected_ids
                                if paper_id not in final_ids
                            ],
                            "citations": review_paths,
                            "missing_inputs": [],
                        }
                    ),
                    encoding="utf-8",
                )

            def fake_run_job(manifest_path: Path, job_id: str, agent: str, *, root: Path):
                if job_id == "candidate-shortlist-2026-05-25-arxiv":
                    write_shortlist_output()
                    return []
                if job_id.startswith("review-"):
                    self.write_review_record(root, job_id.removeprefix("review-"))
                    return []
                if job_id == "episode-2026-05-25-01-frontier-ml-roundup-selection":
                    write_selection_output()
                    return []
                raise AssertionError(f"unexpected job {job_id}")

            def fake_fetch(root: Path, paper_id: str):
                paper = make_paper(paper_id)
                pdf_path = root / "data" / "papers" / "pdfs" / f"{paper_id}.pdf"
                text_path = root / "data" / "papers" / "fulltext" / f"{paper_id}.txt"
                pdf_path.parent.mkdir(parents=True, exist_ok=True)
                text_path.parent.mkdir(parents=True, exist_ok=True)
                pdf_path.write_bytes(b"%PDF fake")
                text_path.write_text("x" * 1200, encoding="utf-8")
                write_paper_record(
                    root,
                    PaperRecord.from_dict(
                        {
                            **paper.to_dict(),
                            "status": "shortlisted",
                            "local_pdf_path": pdf_path.relative_to(root).as_posix(),
                            "full_text_path": text_path.relative_to(root).as_posix(),
                        }
                    ),
                )

            with (
                patch("paper_radio.episodes.daily.write_episode_job_manifests") as plan_episode,
                patch("paper_radio.episodes.daily.run_job", side_effect=fake_run_job),
                patch("paper_radio.episodes.daily.promote_triage_results") as promote_triage,
                patch("paper_radio.episodes.daily.fetch_paper_source", side_effect=fake_fetch),
                patch("paper_radio.episodes.daily.run_episode", return_value=[]),
            ):
                promote_triage.side_effect = AssertionError("shortlisted frontier papers should skip metadata triage")
                plan_episode.return_value = EpisodeJobPlan(
                    review_job_ids=[f"review-{paper_id}" for paper_id in final_ids],
                    source_dossier_job_id="episode-2026-05-25-01-frontier-ml-roundup-dossier",
                )

                report = run_daily(
                    root=root,
                    run_date="2026-05-25",
                    categories=["cs.LG"],
                    max_results=11,
                    episode_slug="01_frontier_ml_roundup",
                    title="Daily frontier ML",
                    episode_type="frontier_ml_roundup",
                    agent="codex",
                )

            self.assertEqual(report.candidate_path, candidate_path)
            self.assertEqual(report.candidate_shortlist_job_id, "candidate-shortlist-2026-05-25-arxiv")
            self.assertEqual(
                report.candidate_shortlist_path,
                root / "data" / "triage" / "shortlists" / "2026-05-25" / "arxiv.json",
            )
            self.assertTrue(report.candidate_shortlist_job_run)
            self.assertEqual(report.shortlisted_paper_ids, selected_ids)
            self.assertEqual(report.episode_selection_job_id, "episode-2026-05-25-01-frontier-ml-roundup-selection")
            self.assertTrue(report.episode_selection_job_run)
            self.assertEqual(report.triage_job_ids, [])
            self.assertEqual(report.promoted_paper_ids, final_ids)
            self.assertEqual(report.fetched_source_paper_ids, selected_ids)
            self.assertFalse((root / "data" / "triage" / f"{paper_ids[0]}.json").exists())
            for paper_id in selected_ids:
                self.assertTrue((root / "data" / "papers" / f"{paper_id}.json").exists())
                self.assertTrue((root / "data" / "reviews" / f"{paper_id}.json").exists())

    def test_run_daily_can_fetch_applied_domain_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def fake_fetch_applied(
                root: Path,
                preset_names: list[str],
                max_results: int,
                keep_results: int,
                run_date: str,
                page_size: int | None,
                page_delay_seconds: float,
            ):
                self.assertEqual(
                    preset_names,
                    ["bio_medicine", "chemistry_materials", "finance_modeling", "scientific_discovery"],
                )
                self.assertEqual(max_results, 20)
                self.assertEqual(keep_results, 5)
                self.assertEqual(page_size, 0)
                self.assertEqual(page_delay_seconds, 0.0)
                candidate_dir = root / "data" / "candidates" / run_date
                candidate_dir.mkdir(parents=True)
                candidate_path = candidate_dir / "arxiv_applied_domain.json"
                candidate_path.write_text(
                    json.dumps([make_paper("arxiv-2605.00003").to_dict()]),
                    encoding="utf-8",
                )
                return CandidatePaths(json_path=candidate_path, markdown_path=candidate_path.with_suffix(".md"))

            def fake_promote(*args, **kwargs):
                write_paper_record(root, make_paper("arxiv-2605.00003"))
                return TriagePromotionResult(
                    promoted_paper_ids=["arxiv-2605.00003"],
                    skipped_paper_ids=[],
                    unrecognized_paper_ids=[],
                )

            def fail_fetch_recent(*args, **kwargs):
                raise AssertionError("arXiv recent fetch should not run for applied-domain source")

            with (
                patch(
                    "paper_radio.discovery.candidate_sources.fetch_applied_domain_portfolio_candidates",
                    side_effect=fake_fetch_applied,
                ),
                patch("paper_radio.discovery.candidate_sources.fetch_recent_candidates", side_effect=fail_fetch_recent),
                patch("paper_radio.episodes.daily.write_triage_job_manifest") as plan_triage,
                patch("paper_radio.episodes.daily.run_job"),
                patch("paper_radio.episodes.daily.promote_triage_results", side_effect=fake_promote),
                patch("paper_radio.episodes.daily.fetch_paper_source"),
                patch("paper_radio.episodes.daily.write_episode_job_manifests") as plan_episode,
                patch("paper_radio.episodes.daily.run_episode", return_value=[]),
            ):
                def fake_plan_triage(root: Path, candidate_path: Path):
                    self.write_triage_manifest(root, ["arxiv-2605.00003"])
                    self.write_triage_records(root, {"arxiv-2605.00003": 6.0})
                    return TriageJobPlan(job_ids=["triage-arxiv-2605.00003"])

                plan_triage.side_effect = fake_plan_triage
                plan_episode.return_value = EpisodeJobPlan(
                    review_job_ids=["review-arxiv-2605.00003"],
                    source_dossier_job_id="episode-2026-05-13-01-applied-domain-llm-roundup-dossier",
                )

                report = run_daily(
                    root=root,
                    run_date="2026-05-13",
                    max_results=20,
                    episode_slug="01_applied_domain_llm_roundup",
                    title="Applied-domain LLM roundup",
                    episode_type="applied_domain_llm_roundup",
                    agent="codex",
                    candidate_source="applied-domain",
                    applied_keep_results=5,
                )

            self.assertEqual(report.candidate_source, "applied-domain")
            self.assertEqual(report.candidate_path.name, "arxiv_applied_domain.json")

    def test_run_daily_limits_applied_domain_episode_to_top_podcast_scores(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = [
                "arxiv-2605.00003",
                "arxiv-2605.00004",
                "arxiv-2605.00005",
                "arxiv-2605.00006",
            ]

            def fake_fetch_applied(
                root: Path,
                preset_names: list[str],
                max_results: int,
                keep_results: int,
                run_date: str,
                page_size: int | None,
                page_delay_seconds: float,
            ):
                candidate_dir = root / "data" / "candidates" / run_date
                candidate_dir.mkdir(parents=True)
                candidate_path = candidate_dir / "arxiv_applied_domain.json"
                candidate_path.write_text(
                    json.dumps([make_paper(paper_id).to_dict() for paper_id in paper_ids]),
                    encoding="utf-8",
                )
                return CandidatePaths(json_path=candidate_path, markdown_path=candidate_path.with_suffix(".md"))

            def fake_plan_triage(root: Path, candidate_path: Path):
                self.write_triage_manifest(root, paper_ids)
                self.write_triage_records(
                    root,
                    {
                        "arxiv-2605.00003": 6.0,
                        "arxiv-2605.00004": 8.0,
                        "arxiv-2605.00005": 7.5,
                        "arxiv-2605.00006": 7.8,
                    },
                )
                return TriageJobPlan(job_ids=[f"triage-{paper_id}" for paper_id in paper_ids])

            def fake_promote(*args, **kwargs):
                self.assertEqual(
                    kwargs["paper_ids"],
                    ["arxiv-2605.00004", "arxiv-2605.00006", "arxiv-2605.00005"],
                )
                for paper_id in kwargs["paper_ids"]:
                    write_paper_record(root, make_paper(paper_id))
                return TriagePromotionResult(
                    promoted_paper_ids=list(kwargs["paper_ids"]),
                    skipped_paper_ids=[],
                    unrecognized_paper_ids=[],
                )

            with (
                patch(
                    "paper_radio.discovery.candidate_sources.fetch_applied_domain_portfolio_candidates",
                    side_effect=fake_fetch_applied,
                ),
                patch("paper_radio.episodes.daily.write_triage_job_manifest", side_effect=fake_plan_triage),
                patch("paper_radio.episodes.daily.run_job"),
                patch("paper_radio.episodes.daily.promote_triage_results", side_effect=fake_promote),
                patch("paper_radio.episodes.daily.fetch_paper_source"),
                patch("paper_radio.episodes.daily.write_episode_job_manifests") as plan_episode,
                patch("paper_radio.episodes.daily.run_episode", return_value=[]),
            ):
                plan_episode.return_value = EpisodeJobPlan(
                    review_job_ids=[
                        "review-arxiv-2605.00004",
                        "review-arxiv-2605.00006",
                        "review-arxiv-2605.00005",
                    ],
                    source_dossier_job_id="episode-2026-05-13-01-applied-domain-ml-roundup-dossier",
                )

                report = run_daily(
                    root=root,
                    run_date="2026-05-13",
                    max_results=20,
                    episode_slug="01_applied_domain_ml_roundup",
                    title="Applied-domain ML roundup",
                    episode_type="applied_domain_ml_roundup",
                    agent="codex",
                    candidate_source="applied-domain",
                )

            self.assertEqual(
                report.promoted_paper_ids,
                ["arxiv-2605.00004", "arxiv-2605.00006", "arxiv-2605.00005"],
            )

    def test_run_daily_backfills_episode_limit_after_duplicate_filtering(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = [
                "arxiv-2605.00003",
                "arxiv-2605.00004",
                "arxiv-2605.00005",
                "arxiv-2605.00006",
                "arxiv-2605.00007",
            ]

            def fake_fetch_applied(
                root: Path,
                preset_names: list[str],
                max_results: int,
                keep_results: int,
                run_date: str,
                page_size: int | None,
                page_delay_seconds: float,
            ):
                candidate_dir = root / "data" / "candidates" / run_date
                candidate_dir.mkdir(parents=True)
                candidate_path = candidate_dir / "arxiv_applied_domain.json"
                candidate_path.write_text(
                    json.dumps([make_paper(paper_id).to_dict() for paper_id in paper_ids]),
                    encoding="utf-8",
                )
                return CandidatePaths(json_path=candidate_path, markdown_path=candidate_path.with_suffix(".md"))

            def fake_plan_triage(root: Path, candidate_path: Path):
                self.write_triage_manifest(root, paper_ids)
                self.write_triage_records(
                    root,
                    {
                        "arxiv-2605.00003": 9.0,
                        "arxiv-2605.00004": 8.5,
                        "arxiv-2605.00005": 8.0,
                        "arxiv-2605.00006": 7.5,
                        "arxiv-2605.00007": 7.0,
                    },
                )
                return TriageJobPlan(job_ids=[f"triage-{paper_id}" for paper_id in paper_ids])

            def fake_promote(*args, **kwargs):
                self.assertEqual(
                    kwargs["paper_ids"],
                    ["arxiv-2605.00003", "arxiv-2605.00005", "arxiv-2605.00006"],
                )
                for paper_id in kwargs["paper_ids"]:
                    write_paper_record(root, make_paper(paper_id))
                return TriagePromotionResult(
                    promoted_paper_ids=list(kwargs["paper_ids"]),
                    skipped_paper_ids=[],
                    unrecognized_paper_ids=[],
                )

            with (
                patch(
                    "paper_radio.discovery.candidate_sources.fetch_applied_domain_portfolio_candidates",
                    side_effect=fake_fetch_applied,
                ),
                patch("paper_radio.episodes.daily.write_triage_job_manifest", side_effect=fake_plan_triage),
                patch("paper_radio.episodes.daily.run_job"),
                patch("paper_radio.episodes.daily.find_episode_paper_usage", return_value={"arxiv-2605.00004"}),
                patch("paper_radio.episodes.daily.promote_triage_results", side_effect=fake_promote),
                patch("paper_radio.episodes.daily.fetch_paper_source"),
                patch("paper_radio.episodes.daily.write_episode_job_manifests") as plan_episode,
                patch("paper_radio.episodes.daily.run_episode", return_value=[]),
            ):
                plan_episode.return_value = EpisodeJobPlan(
                    review_job_ids=[
                        "review-arxiv-2605.00003",
                        "review-arxiv-2605.00005",
                        "review-arxiv-2605.00006",
                    ],
                    source_dossier_job_id="episode-2026-05-13-01-applied-domain-ml-roundup-dossier",
                )

                report = run_daily(
                    root=root,
                    run_date="2026-05-13",
                    max_results=20,
                    episode_slug="01_applied_domain_ml_roundup",
                    title="Applied-domain ML roundup",
                    episode_type="applied_domain_ml_roundup",
                    agent="codex",
                    candidate_source="applied-domain",
                )

            self.assertEqual(
                report.promoted_paper_ids,
                ["arxiv-2605.00003", "arxiv-2605.00005", "arxiv-2605.00006"],
            )

    def test_run_daily_reports_missing_triage_record_before_episode_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = [
                "arxiv-2605.00003",
                "arxiv-2605.00004",
                "arxiv-2605.00005",
                "arxiv-2605.00006",
            ]

            def fake_fetch_applied(
                root: Path,
                preset_names: list[str],
                max_results: int,
                keep_results: int,
                run_date: str,
                page_size: int | None,
                page_delay_seconds: float,
            ):
                candidate_dir = root / "data" / "candidates" / run_date
                candidate_dir.mkdir(parents=True)
                candidate_path = candidate_dir / "arxiv_applied_domain.json"
                candidate_path.write_text(
                    json.dumps([make_paper(paper_id).to_dict() for paper_id in paper_ids]),
                    encoding="utf-8",
                )
                return CandidatePaths(json_path=candidate_path, markdown_path=candidate_path.with_suffix(".md"))

            def fake_plan_triage(root: Path, candidate_path: Path):
                self.write_triage_manifest(root, paper_ids)
                self.write_triage_records(
                    root,
                    {
                        "arxiv-2605.00003": 9.0,
                        "arxiv-2605.00004": 8.5,
                        "arxiv-2605.00005": 8.0,
                    },
                )
                return TriageJobPlan(job_ids=[f"triage-{paper_id}" for paper_id in paper_ids])

            with (
                patch(
                    "paper_radio.discovery.candidate_sources.fetch_applied_domain_portfolio_candidates",
                    side_effect=fake_fetch_applied,
                ),
                patch("paper_radio.episodes.daily.write_triage_job_manifest", side_effect=fake_plan_triage),
                patch("paper_radio.episodes.daily.run_job"),
            ):
                with self.assertRaisesRegex(RuntimeError, "is missing"):
                    run_daily(
                        root=root,
                        run_date="2026-05-13",
                        max_results=20,
                        episode_slug="01_applied_domain_ml_roundup",
                        title="Applied-domain ML roundup",
                        episode_type="applied_domain_ml_roundup",
                        agent="codex",
                        candidate_source="applied-domain",
                    )

    def test_run_daily_reports_invalid_score_before_episode_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = [
                "arxiv-2605.00003",
                "arxiv-2605.00004",
                "arxiv-2605.00005",
                "arxiv-2605.00006",
            ]

            def fake_fetch_applied(
                root: Path,
                preset_names: list[str],
                max_results: int,
                keep_results: int,
                run_date: str,
                page_size: int | None,
                page_delay_seconds: float,
            ):
                candidate_dir = root / "data" / "candidates" / run_date
                candidate_dir.mkdir(parents=True)
                candidate_path = candidate_dir / "arxiv_applied_domain.json"
                candidate_path.write_text(
                    json.dumps([make_paper(paper_id).to_dict() for paper_id in paper_ids]),
                    encoding="utf-8",
                )
                return CandidatePaths(json_path=candidate_path, markdown_path=candidate_path.with_suffix(".md"))

            def fake_plan_triage(root: Path, candidate_path: Path):
                self.write_triage_manifest(root, paper_ids)
                self.write_triage_records(root, {paper_id: 7.0 for paper_id in paper_ids})
                bad_record_path = root / "data" / "triage" / "arxiv-2605.00004.json"
                bad_record = json.loads(bad_record_path.read_text(encoding="utf-8"))
                bad_record["podcast_score_estimate"] = "high"
                bad_record_path.write_text(json.dumps(bad_record), encoding="utf-8")
                return TriageJobPlan(job_ids=[f"triage-{paper_id}" for paper_id in paper_ids])

            with (
                patch(
                    "paper_radio.discovery.candidate_sources.fetch_applied_domain_portfolio_candidates",
                    side_effect=fake_fetch_applied,
                ),
                patch("paper_radio.episodes.daily.write_triage_job_manifest", side_effect=fake_plan_triage),
                patch("paper_radio.episodes.daily.run_job"),
            ):
                with self.assertRaisesRegex(RuntimeError, "invalid 0-10 score"):
                    run_daily(
                        root=root,
                        run_date="2026-05-13",
                        max_results=20,
                        episode_slug="01_applied_domain_ml_roundup",
                        title="Applied-domain ML roundup",
                        episode_type="applied_domain_ml_roundup",
                        agent="codex",
                        candidate_source="applied-domain",
                    )

    def test_run_daily_reports_bool_score_before_episode_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = [
                "arxiv-2605.00003",
                "arxiv-2605.00004",
                "arxiv-2605.00005",
                "arxiv-2605.00006",
            ]

            def fake_fetch_applied(
                root: Path,
                preset_names: list[str],
                max_results: int,
                keep_results: int,
                run_date: str,
                page_size: int | None,
                page_delay_seconds: float,
            ):
                candidate_dir = root / "data" / "candidates" / run_date
                candidate_dir.mkdir(parents=True)
                candidate_path = candidate_dir / "arxiv_applied_domain.json"
                candidate_path.write_text(
                    json.dumps([make_paper(paper_id).to_dict() for paper_id in paper_ids]),
                    encoding="utf-8",
                )
                return CandidatePaths(json_path=candidate_path, markdown_path=candidate_path.with_suffix(".md"))

            def fake_plan_triage(root: Path, candidate_path: Path):
                self.write_triage_manifest(root, paper_ids)
                self.write_triage_records(root, {paper_id: 7.0 for paper_id in paper_ids})
                bad_record_path = root / "data" / "triage" / "arxiv-2605.00004.json"
                bad_record = json.loads(bad_record_path.read_text(encoding="utf-8"))
                bad_record["podcast_score_estimate"] = True
                bad_record_path.write_text(json.dumps(bad_record), encoding="utf-8")
                return TriageJobPlan(job_ids=[f"triage-{paper_id}" for paper_id in paper_ids])

            with (
                patch(
                    "paper_radio.discovery.candidate_sources.fetch_applied_domain_portfolio_candidates",
                    side_effect=fake_fetch_applied,
                ),
                patch("paper_radio.episodes.daily.write_triage_job_manifest", side_effect=fake_plan_triage),
                patch("paper_radio.episodes.daily.run_job"),
            ):
                with self.assertRaisesRegex(RuntimeError, "invalid 0-10 score"):
                    run_daily(
                        root=root,
                        run_date="2026-05-13",
                        max_results=20,
                        episode_slug="01_applied_domain_ml_roundup",
                        title="Applied-domain ML roundup",
                        episode_type="applied_domain_ml_roundup",
                        agent="codex",
                        candidate_source="applied-domain",
                    )

    def test_run_daily_filters_small_batches_before_promotion(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = ["arxiv-2605.00003", "arxiv-2605.00004"]

            def fake_fetch_applied(
                root: Path,
                preset_names: list[str],
                max_results: int,
                keep_results: int,
                run_date: str,
                page_size: int | None,
                page_delay_seconds: float,
            ):
                candidate_dir = root / "data" / "candidates" / run_date
                candidate_dir.mkdir(parents=True)
                candidate_path = candidate_dir / "arxiv_applied_domain.json"
                candidate_path.write_text(
                    json.dumps([make_paper(paper_id).to_dict() for paper_id in paper_ids]),
                    encoding="utf-8",
                )
                return CandidatePaths(json_path=candidate_path, markdown_path=candidate_path.with_suffix(".md"))

            def fake_plan_triage(root: Path, candidate_path: Path):
                self.write_triage_manifest(root, paper_ids)
                self.write_triage_records(root, {"arxiv-2605.00003": 8.0, "arxiv-2605.00004": 7.0})
                skipped_path = root / "data" / "triage" / "arxiv-2605.00004.json"
                skipped = json.loads(skipped_path.read_text(encoding="utf-8"))
                skipped["decision"] = "skip"
                skipped_path.write_text(json.dumps(skipped), encoding="utf-8")
                return TriageJobPlan(job_ids=[f"triage-{paper_id}" for paper_id in paper_ids])

            def fake_promote(*args, **kwargs):
                self.assertEqual(kwargs["paper_ids"], ["arxiv-2605.00003"])
                write_paper_record(root, make_paper("arxiv-2605.00003"))
                return TriagePromotionResult(
                    promoted_paper_ids=["arxiv-2605.00003"],
                    skipped_paper_ids=[],
                    unrecognized_paper_ids=[],
                )

            with (
                patch(
                    "paper_radio.discovery.candidate_sources.fetch_applied_domain_portfolio_candidates",
                    side_effect=fake_fetch_applied,
                ),
                patch("paper_radio.episodes.daily.write_triage_job_manifest", side_effect=fake_plan_triage),
                patch("paper_radio.episodes.daily.run_job"),
                patch("paper_radio.episodes.daily.promote_triage_results", side_effect=fake_promote),
                patch("paper_radio.episodes.daily.fetch_paper_source"),
                patch("paper_radio.episodes.daily.write_episode_job_manifests") as plan_episode,
                patch("paper_radio.episodes.daily.run_episode", return_value=[]),
            ):
                plan_episode.return_value = EpisodeJobPlan(
                    review_job_ids=["review-arxiv-2605.00003"],
                    source_dossier_job_id="episode-2026-05-13-01-applied-domain-ml-roundup-dossier",
                )

                report = run_daily(
                    root=root,
                    run_date="2026-05-13",
                    max_results=20,
                    episode_slug="01_applied_domain_ml_roundup",
                    title="Applied-domain ML roundup",
                    episode_type="applied_domain_ml_roundup",
                    agent="codex",
                    candidate_source="applied-domain",
                )

            self.assertEqual(report.promoted_paper_ids, ["arxiv-2605.00003"])

    def test_triage_output_paths_rejects_nonstandard_ids_without_explicit_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            with self.assertRaisesRegex(RuntimeError, "Cannot infer triage output paths"):
                _triage_output_paths(root, TriageJobPlan(job_ids=["custom-job-id"]))

    def test_run_daily_fresh_removes_run_date_candidates_episode_and_candidate_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_candidates(root, "2026-05-13", ["arxiv-2605.00001"])
            (root / "episodes" / "2026-05-13" / "01_frontier_ml_roundup").mkdir(parents=True)
            for path in [
                root / "data" / "triage" / "arxiv-2605.00001.json",
                root / "data" / "papers" / "arxiv-2605.00001.json",
                root / "data" / "papers" / "arxiv-2605.00001.md",
                root / "data" / "papers" / "pdfs" / "arxiv-2605.00001.pdf",
                root / "data" / "papers" / "fulltext" / "arxiv-2605.00001.txt",
                root / "data" / "reviews" / "arxiv-2605.00001.json",
            ]:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("stale", encoding="utf-8")

            def fake_fetch_candidates(
                root: Path,
                categories: list[str],
                max_results: int,
                run_date: str,
                candidate_date: str | None = None,
            ):
                self.assertIsNone(candidate_date)
                candidate_path = self.write_candidates(root, run_date, ["arxiv-2605.00001"])
                return CandidatePaths(json_path=candidate_path, markdown_path=candidate_path.with_suffix(".md"))

            def fake_promote(*args, **kwargs):
                write_paper_record(root, make_paper("arxiv-2605.00001"))
                return TriagePromotionResult(
                    promoted_paper_ids=["arxiv-2605.00001"],
                    skipped_paper_ids=[],
                    unrecognized_paper_ids=[],
                )

            with (
                patch(
                    "paper_radio.discovery.candidate_sources.fetch_recent_candidates",
                    side_effect=fake_fetch_candidates,
                ),
                patch("paper_radio.episodes.daily.write_triage_job_manifest") as plan_triage,
                patch("paper_radio.episodes.daily.run_job"),
                patch("paper_radio.episodes.daily.promote_triage_results", side_effect=fake_promote),
                patch("paper_radio.episodes.daily.fetch_paper_source"),
                patch("paper_radio.episodes.daily.write_episode_job_manifests") as plan_episode,
                patch("paper_radio.episodes.daily.run_episode", return_value=[]),
            ):
                def fake_plan_triage(root: Path, candidate_path: Path):
                    self.write_triage_manifest(root, ["arxiv-2605.00001"])
                    self.write_triage_records(root, {"arxiv-2605.00001": 6.0})
                    return TriageJobPlan(job_ids=["triage-arxiv-2605.00001"])

                plan_triage.side_effect = fake_plan_triage
                plan_episode.return_value = EpisodeJobPlan(
                    review_job_ids=["review-arxiv-2605.00001"],
                    source_dossier_job_id="episode-2026-05-13-01-frontier-ml-roundup-dossier",
                )
                run_daily(
                    root=root,
                    run_date="2026-05-13",
                    categories=["cs.LG"],
                    max_results=1,
                    episode_slug="01_frontier_ml_roundup",
                    title="Daily frontier ML",
                    episode_type="frontier_ml_roundup",
                    agent="codex",
                    fresh=True,
                )

            self.assertFalse((root / "data" / "reviews" / "arxiv-2605.00001.json").exists())
            self.assertFalse((root / "data" / "papers" / "fulltext" / "arxiv-2605.00001.txt").exists())

    def test_run_daily_fresh_removes_only_selected_source_candidate_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_dir = root / "data" / "candidates" / "2026-05-13"
            candidate_dir.mkdir(parents=True)
            (candidate_dir / "arxiv.json").write_text(
                json.dumps([make_paper("arxiv-2605.00001").to_dict()]),
                encoding="utf-8",
            )
            (candidate_dir / "arxiv.md").write_text("# cs candidates\n", encoding="utf-8")
            (candidate_dir / "arxiv_applied_domain.json").write_text("stale applied", encoding="utf-8")
            (candidate_dir / "arxiv_applied_domain.md").write_text("# stale applied\n", encoding="utf-8")
            (root / "episodes" / "2026-05-13" / "02_applied_domain_ml_roundup").mkdir(parents=True)

            def fake_fetch_applied(
                root: Path,
                preset_names: list[str],
                max_results: int,
                keep_results: int,
                run_date: str,
                page_size: int | None,
                page_delay_seconds: float,
            ):
                candidate_path = candidate_dir / "arxiv_applied_domain.json"
                candidate_path.write_text(
                    json.dumps([make_paper("arxiv-2605.00002").to_dict()]),
                    encoding="utf-8",
                )
                return CandidatePaths(json_path=candidate_path, markdown_path=candidate_path.with_suffix(".md"))

            def fake_promote(*args, **kwargs):
                write_paper_record(root, make_paper("arxiv-2605.00002"))
                return TriagePromotionResult(
                    promoted_paper_ids=["arxiv-2605.00002"],
                    skipped_paper_ids=[],
                    unrecognized_paper_ids=[],
                )

            with (
                patch(
                    "paper_radio.discovery.candidate_sources.fetch_applied_domain_portfolio_candidates",
                    side_effect=fake_fetch_applied,
                ),
                patch("paper_radio.episodes.daily.write_triage_job_manifest") as plan_triage,
                patch("paper_radio.episodes.daily.run_job"),
                patch("paper_radio.episodes.daily.promote_triage_results", side_effect=fake_promote),
                patch("paper_radio.episodes.daily.fetch_paper_source"),
                patch("paper_radio.episodes.daily.write_episode_job_manifests") as plan_episode,
                patch("paper_radio.episodes.daily.run_episode", return_value=[]),
            ):
                def fake_plan_triage(root: Path, candidate_path: Path):
                    self.write_triage_manifest(root, ["arxiv-2605.00002"])
                    self.write_triage_records(root, {"arxiv-2605.00002": 6.0})
                    return TriageJobPlan(job_ids=["triage-arxiv-2605.00002"])

                plan_triage.side_effect = fake_plan_triage
                plan_episode.return_value = EpisodeJobPlan(
                    review_job_ids=["review-arxiv-2605.00002"],
                    source_dossier_job_id="episode-2026-05-13-02-applied-domain-ml-roundup-dossier",
                )
                run_daily(
                    root=root,
                    run_date="2026-05-13",
                    max_results=20,
                    episode_slug="02_applied_domain_ml_roundup",
                    title="Applied-domain ML roundup",
                    episode_type="applied_domain_ml_roundup",
                    agent="codex",
                    candidate_source="applied-domain",
                    fresh=True,
                )

            self.assertEqual(
                json.loads((candidate_dir / "arxiv.json").read_text(encoding="utf-8"))[0]["paper_id"],
                "arxiv-2605.00001",
            )
            self.assertEqual((candidate_dir / "arxiv.md").read_text(encoding="utf-8"), "# cs candidates\n")
            self.assertEqual(
                json.loads((candidate_dir / "arxiv_applied_domain.json").read_text(encoding="utf-8"))[0]["paper_id"],
                "arxiv-2605.00002",
            )


if __name__ == "__main__":
    unittest.main()
