import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from paper_radio.episodes.daily import run_daily
from paper_radio.episodes.planning import EpisodeJobPlan
from paper_radio.records.candidates import CandidatePaths
from paper_radio.records.papers import PaperRecord, write_paper_record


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
    def write_candidates(
        self,
        root: Path,
        run_date: str,
        paper_ids: list[str],
        *,
        source: str = "arxiv",
    ) -> Path:
        candidate_dir = root / "data" / "candidates" / run_date
        candidate_dir.mkdir(parents=True, exist_ok=True)
        candidate_path = candidate_dir / f"{source}.json"
        candidate_path.write_text(
            json.dumps([make_paper(paper_id).to_dict() for paper_id in paper_ids]),
            encoding="utf-8",
        )
        (candidate_dir / f"{source}.md").write_text("# candidates\n", encoding="utf-8")
        return candidate_path

    def write_shortlist_record(
        self,
        root: Path,
        run_date: str,
        source: str,
        paper_ids: list[str],
        *,
        episode_type: str,
    ) -> Path:
        output_path = root / "data" / "triage" / "shortlists" / run_date / f"{source}.json"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(
                {
                    "candidate_path": f"data/candidates/{run_date}/{source}.json",
                    "max_selected": 10,
                    "selection_mode": "hybrid",
                    "prior_angle_use": "Prior angles are context for variety, not a forced reuse decision.",
                    "selected_papers": [
                        {
                            "paper_id": paper_id,
                            "title": f"Paper {paper_id}",
                            "selection_rationale": "The candidate has a concrete claim worth full-paper review.",
                            "expected_episode_value": "The paper can sharpen the episode comparison after review.",
                            "relation_to_prior_angles": "independent",
                            "research_score_estimate": 7.0,
                            "podcast_score_estimate": 7.0,
                        }
                        for paper_id in paper_ids
                    ],
                    "portfolio_rationale": f"The {episode_type} shortlist keeps reviewable, non-redundant papers.",
                    "notable_rejected_themes": [],
                    "citations": [f"data/candidates/{run_date}/{source}.json"],
                    "missing_inputs": [],
                }
            ),
            encoding="utf-8",
        )
        return output_path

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

    def write_episode_selection_record(
        self,
        root: Path,
        run_date: str,
        episode_slug: str,
        title: str,
        episode_type: str,
        reviewed_ids: list[str],
        selected_ids: list[str],
        max_selected: int,
    ) -> Path:
        output_path = root / "episodes" / run_date / episode_slug / "episode_selection.json"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        review_paths = [f"data/reviews/{paper_id}.json" for paper_id in reviewed_ids]
        output_path.write_text(
            json.dumps(
                {
                    "episode_id": f"episode-{run_date}-{episode_slug.replace('_', '-')}",
                    "title": title,
                    "episode_type": episode_type,
                    "review_paths": review_paths,
                    "max_selected": max_selected,
                    "selection_rationale": (
                        "The selected papers are the strongest reviewed anchors and comparisons for this episode, "
                        "while the rest are weaker or redundant after reading the reviews."
                    ),
                    "selected_papers": [
                        {
                            "paper_id": paper_id,
                            "episode_role": "anchor" if index == 0 else "supporting",
                            "selection_rationale": "The review shows concrete evidence and strong episode value.",
                            "research_score": 7.0,
                            "podcast_score": 7.5,
                        }
                        for index, paper_id in enumerate(selected_ids)
                    ],
                    "rejected_papers": [
                        {
                            "paper_id": paper_id,
                            "rejection_rationale": "The review makes this paper less central than the selected set.",
                        }
                        for paper_id in reviewed_ids
                        if paper_id not in selected_ids
                    ],
                    "citations": review_paths,
                    "missing_inputs": [],
                }
            ),
            encoding="utf-8",
        )
        return output_path

    def fake_fetch_source(self, root: Path, paper_id: str) -> None:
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

    def test_run_daily_shortlists_reviews_and_selects_from_full_candidate_pool(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_date = "2026-05-25"
            episode_slug = "01_frontier_ml_roundup"
            title = "Daily frontier ML"
            episode_type = "frontier_ml_roundup"
            paper_ids = [f"arxiv-2605.000{index:02d}" for index in range(1, 11)]
            candidate_path = self.write_candidates(root, run_date, paper_ids)
            selected_ids = ["arxiv-2605.00002"]

            def fake_run_job(manifest_path: Path, job_id: str, agent: str, *, root: Path):
                if job_id == "candidate-shortlist-2026-05-25-arxiv":
                    self.write_shortlist_record(root, run_date, "arxiv", paper_ids, episode_type=episode_type)
                    return []
                if job_id.startswith("review-"):
                    self.write_review_record(root, job_id.removeprefix("review-"))
                    return []
                if job_id == "episode-2026-05-25-01-frontier-ml-roundup-selection":
                    self.write_episode_selection_record(
                        root,
                        run_date,
                        episode_slug,
                        title,
                        episode_type,
                        paper_ids,
                        selected_ids,
                        max_selected=10,
                    )
                    return []
                raise AssertionError(f"unexpected job {job_id}")

            with (
                patch(
                    "paper_radio.episodes.daily.fetch_candidates_for_preset",
                    side_effect=AssertionError("existing candidate batch should be reused"),
                ),
                patch("paper_radio.episodes.daily.run_job", side_effect=fake_run_job),
                patch("paper_radio.episodes.daily.fetch_paper_source", side_effect=self.fake_fetch_source),
                patch("paper_radio.episodes.daily.write_episode_job_manifests") as plan_episode,
                patch("paper_radio.episodes.daily.run_episode", return_value=[]),
            ):
                plan_episode.return_value = EpisodeJobPlan(
                    review_job_ids=[f"review-{paper_id}" for paper_id in selected_ids],
                    source_dossier_job_id="episode-2026-05-25-01-frontier-ml-roundup-dossier",
                )

                report = run_daily(
                    root=root,
                    run_date=run_date,
                    page_size=2,
                    episode_slug=episode_slug,
                    title=title,
                    episode_type=episode_type,
                    agent="codex",
                    skip_enrichment=True,
                )

            self.assertEqual(report.candidate_path, candidate_path)
            self.assertEqual(report.preset, "frontier")
            self.assertEqual(report.shortlisted_paper_ids, paper_ids)
            self.assertEqual(report.selected_paper_ids, selected_ids)
            self.assertEqual(report.fetched_source_paper_ids, paper_ids)
            for paper_id in paper_ids:
                self.assertTrue((root / "data" / "reviews" / f"{paper_id}.json").exists())

    def test_run_daily_uses_same_review_backed_pipeline_for_non_frontier_preset(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_date = "2026-05-25"
            episode_slug = "02_applied_domain_ml_roundup"
            title = "Applied-domain ML roundup"
            episode_type = "applied_domain_ml_roundup"
            source = "arxiv_applied_domain"
            paper_ids = [f"arxiv-2605.000{index:02d}" for index in range(3, 13)]
            selected_ids = paper_ids[:3]

            def fake_fetch_candidates(
                root: Path,
                preset,
                *,
                run_date: str,
                candidate_date: str | None,
                page_size: int,
                max_candidates_per_query: int | None,
                request_timeout_seconds: float,
            ):
                self.assertEqual(preset.name, "applied")
                self.assertEqual(candidate_date, "2026-05-24")
                self.assertEqual(page_size, 20)
                self.assertEqual(max_candidates_per_query, 12)
                self.assertEqual(request_timeout_seconds, 90.0)
                candidate_path = self.write_candidates(root, run_date, paper_ids, source=source)
                return CandidatePaths(json_path=candidate_path, markdown_path=candidate_path.with_suffix(".md"))

            def fake_run_job(manifest_path: Path, job_id: str, agent: str, *, root: Path):
                if job_id == "candidate-shortlist-2026-05-25-arxiv_applied_domain":
                    self.write_shortlist_record(root, run_date, source, paper_ids, episode_type=episode_type)
                    return []
                if job_id.startswith("review-"):
                    self.write_review_record(root, job_id.removeprefix("review-"))
                    return []
                if job_id == "episode-2026-05-25-02-applied-domain-ml-roundup-selection":
                    self.write_episode_selection_record(
                        root,
                        run_date,
                        episode_slug,
                        title,
                        episode_type,
                        paper_ids,
                        selected_ids,
                        max_selected=10,
                    )
                    return []
                raise AssertionError(f"unexpected job {job_id}")

            with (
                patch(
                    "paper_radio.episodes.daily.fetch_candidates_for_preset",
                    side_effect=fake_fetch_candidates,
                ),
                patch("paper_radio.episodes.daily.run_job", side_effect=fake_run_job),
                patch("paper_radio.episodes.daily.fetch_paper_source", side_effect=self.fake_fetch_source),
                patch("paper_radio.episodes.daily.write_episode_job_manifests") as plan_episode,
                patch("paper_radio.episodes.daily.run_episode", return_value=[]),
            ):
                plan_episode.return_value = EpisodeJobPlan(
                    review_job_ids=[f"review-{paper_id}" for paper_id in selected_ids],
                    source_dossier_job_id="episode-2026-05-25-02-applied-domain-ml-roundup-dossier",
                )

                report = run_daily(
                    root=root,
                    run_date=run_date,
                    page_size=20,
                    max_candidates_per_query=12,
                    request_timeout_seconds=90.0,
                    candidate_date="2026-05-24",
                    episode_slug=episode_slug,
                    title=title,
                    episode_type=episode_type,
                    agent="codex",
                    preset_name="applied",
                    skip_enrichment=True,
                )

            self.assertEqual(report.preset, "applied")
            self.assertEqual(report.candidate_path.name, "arxiv_applied_domain.json")
            self.assertEqual(report.candidate_shortlist_job_id, "candidate-shortlist-2026-05-25-arxiv_applied_domain")
            self.assertEqual(report.shortlisted_paper_ids, paper_ids)
            self.assertEqual(
                report.episode_selection_job_id,
                "episode-2026-05-25-02-applied-domain-ml-roundup-selection",
            )
            self.assertEqual(report.selected_paper_ids, selected_ids)
            self.assertEqual(report.fetched_source_paper_ids, paper_ids)

    def test_run_daily_does_not_rededupe_newly_fetched_candidate_batch_at_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_date = "2026-05-25"
            episode_slug = "01_frontier_ml_roundup"
            title = "Daily frontier ML"
            episode_type = "frontier_ml_roundup"
            paper_ids = [f"arxiv-2605.010{index:02d}" for index in range(10)]
            selected_ids = paper_ids[:3]

            def fake_fetch_candidates(
                root: Path,
                preset,
                *,
                run_date: str,
                candidate_date: str | None,
                page_size: int,
                max_candidates_per_query: int | None,
                request_timeout_seconds: float,
            ):
                self.assertEqual(preset.name, "frontier")
                self.assertEqual(page_size, 10)
                self.assertIsNone(max_candidates_per_query)
                self.assertEqual(request_timeout_seconds, 30.0)
                candidate_path = self.write_candidates(root, run_date, paper_ids)
                return CandidatePaths(json_path=candidate_path, markdown_path=candidate_path.with_suffix(".md"))

            def fake_run_job(manifest_path: Path, job_id: str, agent: str, *, root: Path):
                if job_id == "candidate-shortlist-2026-05-25-arxiv":
                    self.write_shortlist_record(root, run_date, "arxiv", paper_ids, episode_type=episode_type)
                    return []
                if job_id.startswith("review-"):
                    self.write_review_record(root, job_id.removeprefix("review-"))
                    return []
                if job_id == "episode-2026-05-25-01-frontier-ml-roundup-selection":
                    self.write_episode_selection_record(
                        root,
                        run_date,
                        episode_slug,
                        title,
                        episode_type,
                        paper_ids,
                        selected_ids,
                        max_selected=10,
                    )
                    return []
                raise AssertionError(f"unexpected job {job_id}")

            with (
                patch("paper_radio.episodes.daily.fetch_candidates_for_preset", side_effect=fake_fetch_candidates),
                patch(
                    "paper_radio.episodes.daily.find_episode_paper_usage",
                    side_effect=AssertionError("freshly fetched candidates should not be rededuped at staging"),
                ),
                patch("paper_radio.episodes.daily.run_job", side_effect=fake_run_job),
                patch("paper_radio.episodes.daily.fetch_paper_source", side_effect=self.fake_fetch_source),
                patch("paper_radio.episodes.daily.write_episode_job_manifests") as plan_episode,
                patch("paper_radio.episodes.daily.run_episode", return_value=[]),
            ):
                plan_episode.return_value = EpisodeJobPlan(
                    review_job_ids=[f"review-{paper_id}" for paper_id in selected_ids],
                    source_dossier_job_id="episode-2026-05-25-01-frontier-ml-roundup-dossier",
                )

                report = run_daily(
                    root=root,
                    run_date=run_date,
                    page_size=10,
                    episode_slug=episode_slug,
                    title=title,
                    episode_type=episode_type,
                    agent="codex",
                    skip_enrichment=True,
                )

            self.assertEqual(report.shortlisted_paper_ids, paper_ids)
            self.assertEqual(report.selected_paper_ids, selected_ids)

    def test_run_daily_passes_episode_limit_to_review_backed_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_date = "2026-05-25"
            episode_slug = "02_applied_domain_ml_roundup"
            title = "Applied-domain ML roundup"
            episode_type = "applied_domain_ml_roundup"
            paper_ids = [f"arxiv-2605.100{index:02d}" for index in range(10)]
            selected_ids = paper_ids[:2]
            self.write_candidates(root, run_date, paper_ids)

            def fake_run_job(manifest_path: Path, job_id: str, agent: str, *, root: Path):
                if job_id == "candidate-shortlist-2026-05-25-arxiv":
                    self.write_shortlist_record(root, run_date, "arxiv", paper_ids, episode_type=episode_type)
                    return []
                if job_id.startswith("review-"):
                    self.write_review_record(root, job_id.removeprefix("review-"))
                    return []
                if job_id == "episode-2026-05-25-02-applied-domain-ml-roundup-selection":
                    self.write_episode_selection_record(
                        root,
                        run_date,
                        episode_slug,
                        title,
                        episode_type,
                        paper_ids,
                        selected_ids,
                        max_selected=2,
                    )
                    return []
                raise AssertionError(f"unexpected job {job_id}")

            with (
                patch("paper_radio.episodes.daily.run_job", side_effect=fake_run_job),
                patch("paper_radio.episodes.daily.fetch_paper_source", side_effect=self.fake_fetch_source),
                patch("paper_radio.episodes.daily.write_episode_job_manifests") as plan_episode,
                patch("paper_radio.episodes.daily.run_episode", return_value=[]),
            ):
                plan_episode.return_value = EpisodeJobPlan(
                    review_job_ids=[f"review-{paper_id}" for paper_id in selected_ids],
                    source_dossier_job_id="episode-2026-05-25-02-applied-domain-ml-roundup-dossier",
                )

                report = run_daily(
                    root=root,
                    run_date=run_date,
                    page_size=5,
                    episode_slug=episode_slug,
                    title=title,
                    episode_type=episode_type,
                    agent="codex",
                    episode_paper_limit=2,
                    skip_enrichment=True,
            )

            self.assertEqual(report.selected_paper_ids, selected_ids)
            if report.episode_selection_path is None:
                self.fail("expected episode selection path")
            selection = json.loads(report.episode_selection_path.read_text(encoding="utf-8"))
            self.assertEqual(selection["max_selected"], 2)

    def test_run_daily_fresh_removes_run_date_candidates_episode_and_candidate_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = [f"arxiv-2605.000{index:02d}" for index in range(1, 11)]
            self.write_candidates(root, "2026-05-13", paper_ids)
            (root / "episodes" / "2026-05-13" / "01_frontier_ml_roundup").mkdir(parents=True)
            for path in [
                root / "data" / "triage" / "shortlists" / "2026-05-13" / "arxiv.json",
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
                preset,
                *,
                run_date: str,
                candidate_date: str | None,
                page_size: int,
                max_candidates_per_query: int | None,
                request_timeout_seconds: float,
            ):
                self.assertEqual(preset.name, "frontier")
                self.assertIsNone(candidate_date)
                self.assertEqual(page_size, 1)
                self.assertIsNone(max_candidates_per_query)
                self.assertEqual(request_timeout_seconds, 30.0)
                candidate_path = self.write_candidates(root, run_date, paper_ids)
                return CandidatePaths(json_path=candidate_path, markdown_path=candidate_path.with_suffix(".md"))

            def fake_run_job(manifest_path: Path, job_id: str, agent: str, *, root: Path):
                if job_id == "candidate-shortlist-2026-05-13-arxiv":
                    self.write_shortlist_record(
                        root,
                        "2026-05-13",
                        "arxiv",
                        paper_ids,
                        episode_type="frontier_ml_roundup",
                    )
                    return []
                if job_id.startswith("review-"):
                    self.write_review_record(root, job_id.removeprefix("review-"))
                    return []
                if job_id == "episode-2026-05-13-01-frontier-ml-roundup-selection":
                    self.write_episode_selection_record(
                        root,
                        "2026-05-13",
                        "01_frontier_ml_roundup",
                        "Daily frontier ML",
                        "frontier_ml_roundup",
                        paper_ids,
                        ["arxiv-2605.00001"],
                        max_selected=10,
                    )
                    return []
                raise AssertionError(f"unexpected job {job_id}")

            with (
                patch(
                    "paper_radio.episodes.daily.fetch_candidates_for_preset",
                    side_effect=fake_fetch_candidates,
                ),
                patch("paper_radio.episodes.daily.run_job", side_effect=fake_run_job),
                patch("paper_radio.episodes.daily.fetch_paper_source", side_effect=self.fake_fetch_source),
                patch("paper_radio.episodes.daily.write_episode_job_manifests") as plan_episode,
                patch("paper_radio.episodes.daily.run_episode", return_value=[]),
            ):
                plan_episode.return_value = EpisodeJobPlan(
                    review_job_ids=["review-arxiv-2605.00001"],
                    source_dossier_job_id="episode-2026-05-13-01-frontier-ml-roundup-dossier",
                )
                run_daily(
                    root=root,
                    run_date="2026-05-13",
                    page_size=1,
                    episode_slug="01_frontier_ml_roundup",
                    title="Daily frontier ML",
                    episode_type="frontier_ml_roundup",
                    agent="codex",
                    fresh=True,
                    skip_enrichment=True,
                )

            self.assertNotEqual((root / "data" / "reviews" / "arxiv-2605.00001.json").read_text(), "stale")
            self.assertNotEqual((root / "data" / "papers" / "fulltext" / "arxiv-2605.00001.txt").read_text(), "stale")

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

            def fake_fetch_candidates(
                root: Path,
                preset,
                *,
                run_date: str,
                candidate_date: str | None,
                page_size: int,
                max_candidates_per_query: int | None,
                request_timeout_seconds: float,
            ):
                self.assertEqual(preset.name, "applied")
                self.assertEqual(page_size, 20)
                self.assertIsNone(max_candidates_per_query)
                self.assertEqual(request_timeout_seconds, 30.0)
                paper_ids = [f"arxiv-2605.000{index:02d}" for index in range(2, 12)]
                candidate_path = self.write_candidates(
                    root,
                    run_date,
                    paper_ids,
                    source="arxiv_applied_domain",
                )
                return CandidatePaths(json_path=candidate_path, markdown_path=candidate_path.with_suffix(".md"))

            def fake_run_job(manifest_path: Path, job_id: str, agent: str, *, root: Path):
                if job_id == "candidate-shortlist-2026-05-13-arxiv_applied_domain":
                    paper_ids = [f"arxiv-2605.000{index:02d}" for index in range(2, 12)]
                    self.write_shortlist_record(
                        root,
                        "2026-05-13",
                        "arxiv_applied_domain",
                        paper_ids,
                        episode_type="applied_domain_ml_roundup",
                    )
                    return []
                if job_id.startswith("review-"):
                    self.write_review_record(root, job_id.removeprefix("review-"))
                    return []
                if job_id == "episode-2026-05-13-02-applied-domain-ml-roundup-selection":
                    paper_ids = [f"arxiv-2605.000{index:02d}" for index in range(2, 12)]
                    self.write_episode_selection_record(
                        root,
                        "2026-05-13",
                        "02_applied_domain_ml_roundup",
                        "Applied-domain ML roundup",
                        "applied_domain_ml_roundup",
                        paper_ids,
                        paper_ids[:3],
                        max_selected=10,
                    )
                    return []
                raise AssertionError(f"unexpected job {job_id}")

            with (
                patch("paper_radio.episodes.daily.fetch_candidates_for_preset", side_effect=fake_fetch_candidates),
                patch("paper_radio.episodes.daily.run_job", side_effect=fake_run_job),
                patch("paper_radio.episodes.daily.fetch_paper_source", side_effect=self.fake_fetch_source),
                patch("paper_radio.episodes.daily.write_episode_job_manifests") as plan_episode,
                patch("paper_radio.episodes.daily.run_episode", return_value=[]),
            ):
                plan_episode.return_value = EpisodeJobPlan(
                    review_job_ids=["review-arxiv-2605.00002"],
                    source_dossier_job_id="episode-2026-05-13-02-applied-domain-ml-roundup-dossier",
                )
                run_daily(
                    root=root,
                    run_date="2026-05-13",
                    page_size=20,
                    episode_slug="02_applied_domain_ml_roundup",
                    title="Applied-domain ML roundup",
                    episode_type="applied_domain_ml_roundup",
                    agent="codex",
                    preset_name="applied",
                    fresh=True,
                    skip_enrichment=True,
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

    def test_run_daily_enriches_candidate_batch_before_shortlisting(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_date = "2026-05-25"
            paper_ids = [f"arxiv-2605.200{index:02d}" for index in range(10)]
            candidate_path = self.write_candidates(root, run_date, paper_ids)
            events: list[str] = []

            def fake_enrich(
                actual_root: Path,
                actual_candidate_path: Path,
                *,
                fresh: bool,
                include_hf: bool,
            ) -> None:
                self.assertEqual(actual_root, root)
                self.assertEqual(actual_candidate_path, candidate_path)
                self.assertFalse(fresh)
                self.assertTrue(include_hf)
                candidates = json.loads(actual_candidate_path.read_text(encoding="utf-8"))
                candidates[0]["affiliation_source"] = "html"
                actual_candidate_path.write_text(json.dumps(candidates), encoding="utf-8")
                events.append("enrich")

            def fake_shortlist(
                root: Path,
                candidate_path: Path,
                episode_type: str,
                agent: str,
                fresh: bool,
            ) -> None:
                candidates = json.loads(candidate_path.read_text(encoding="utf-8"))
                self.assertEqual(candidates[0]["affiliation_source"], "html")
                events.append("shortlist")
                raise RuntimeError("stop after shortlist ordering check")

            with (
                patch("paper_radio.episodes.daily.enrich_candidate_batch", side_effect=fake_enrich),
                patch("paper_radio.episodes.daily._ensure_candidate_shortlist", side_effect=fake_shortlist),
                self.assertRaisesRegex(RuntimeError, "stop after shortlist ordering check"),
            ):
                run_daily(
                    root=root,
                    run_date=run_date,
                    candidate_path=candidate_path,
                    episode_type="frontier_ml_roundup",
                    agent="codex",
                )

            self.assertEqual(events, ["enrich", "shortlist"])

    def test_run_daily_stops_before_shortlist_when_candidate_pool_is_too_small(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_candidates(root, "2026-05-25", ["arxiv-2605.00001", "arxiv-2605.00002"])

            with (
                patch("paper_radio.episodes.daily.run_job", side_effect=AssertionError("should not run jobs")),
                self.assertRaisesRegex(RuntimeError, "Candidate pool too small.*pulled 2 papers, need at least 10"),
            ):
                run_daily(
                    root=root,
                    run_date="2026-05-25",
                    page_size=10,
                    episode_slug="01_frontier_ml_roundup",
                    title="Daily frontier ML",
                    episode_type="frontier_ml_roundup",
                    agent="codex",
                )


if __name__ == "__main__":
    unittest.main()
