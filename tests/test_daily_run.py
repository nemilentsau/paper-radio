import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from collections.abc import Callable
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest.mock import patch

import paper_radio.episodes.daily as daily_module
import paper_radio.episodes.reset as reset_module
from paper_radio.agents.contracts import job_contract, manifest_path_for_kind
from paper_radio.agents.jobs import find_job
from paper_radio.agents.usage import AgentUsageRecorder, activate_agent_usage
from paper_radio.core.io import load_jsonl
from paper_radio.discovery.announcement_batches import resolve_announcement_batch
from paper_radio.discovery.applied_assessment import (
    AppliedAssessmentPlan,
    AppliedPoolSummary,
    build_applied_candidate_pool,
    write_applied_assessment_job_manifests,
)
from paper_radio.episodes.audit_capsule import (
    AuditCapsuleError,
    EpisodePublicationTransaction,
    finalize_audit_capsule,
    stage_audit_capsule_evidence,
    validate_audit_capsule,
)
from paper_radio.episodes.daily import (
    DailyRunReport,
    _ensure_applied_pool,
    _ensure_candidate_shortlist,
    _ensure_reviews,
    _remove_applied_triage_artifacts,
    _remove_candidate_batch,
    _remove_runtime_candidate_artifacts,
    _stage_shortlisted_candidates_for_review,
    run_daily,
)
from paper_radio.episodes.planning import EpisodeJobPlan
from paper_radio.episodes.reset import (
    ResetError,
    preview_editorial_baseline_reset,
    reset_editorial_baseline,
)
from paper_radio.records.candidates import CandidatePaths
from paper_radio.records.papers import PaperRecord, write_paper_record
from tests.test_audit_capsule import AuditCapsuleFixture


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


def snapshot_tree(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


class DailyRunTest(unittest.TestCase):
    def test_usage_snapshot_rebases_staged_manifests_without_mutating_original_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            staging_root = root / ".paper-radio" / "staging" / "daily-run"
            manifest_path = staging_root / "agent_jobs" / "manifests" / "reviews.jsonl"
            manifest_path.parent.mkdir(parents=True)
            recorder = AgentUsageRecorder(root)
            recorder.record_reused_job(
                job={
                    "job_id": "review-arxiv-2607.00001",
                    "kind": "review",
                    "paper_id": "arxiv-2607.00001",
                    "output_path": "data/reviews/arxiv-2607.00001.json",
                },
                manifest_path=manifest_path,
                agent="codex",
                model="gpt-5.6-sol",
            )
            original_bytes = recorder.usage_log_path.read_bytes()

            summary, usage_path = recorder.snapshot_for_project(staging_root)

            self.assertEqual(recorder.usage_log_path.read_bytes(), original_bytes)
            self.assertEqual(summary["usage_log_path"], f"logs/agent-runs/{recorder.run_id}/usage.jsonl")
            self.assertEqual(
                load_jsonl(usage_path)[0]["manifest_path"],
                "agent_jobs/manifests/reviews.jsonl",
            )

    def test_positional_page_size_compatibility_is_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = self.write_candidates(
                root,
                "2026-07-10",
                [f"arxiv-2607.900{index:02d}" for index in range(10)],
            )

            with (
                patch(
                    "paper_radio.episodes.daily.load_discovery_preset",
                    side_effect=RuntimeError("positional page size reached preset loading"),
                ),
                self.assertRaisesRegex(RuntimeError, "positional page size reached"),
            ):
                run_daily(root, "2026-07-12", 7, candidate_path=candidate_path)

    def test_mismatched_frontier_and_applied_fixtures_use_run_date_identity(self):
        for preset_name, source, episode_slug in (
            ("frontier", "arxiv", "01_frontier_ml_roundup"),
            (
                "applied",
                "arxiv_applied_domain",
                "02_applied_domain_ml_roundup",
            ),
        ):
            with self.subTest(preset=preset_name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                run_date = "2026-07-13"
                fixture_date = "2026-07-10"
                paper_ids = [f"arxiv-2607.800{index:02d}" for index in range(10)]
                candidate_path = self.write_candidates(
                    root,
                    fixture_date,
                    paper_ids,
                    source=source,
                    listing_date=run_date,
                )
                shortlist_path = root / f"data/triage/shortlists/{run_date}/{source}.json"
                shortlist_job_id = (
                    f"applied-candidate-shortlist-{run_date}-{source}"
                    if preset_name == "applied"
                    else f"candidate-shortlist-{run_date}-{source}"
                )
                episode_selection_job_id = (
                    f"episode-{run_date}-{episode_slug.replace('_', '-')}-selection"
                )

                def fake_frontier_shortlist(
                    root: Path,
                    candidate_path: Path,
                    episode_type: str,
                    agent: str,
                    fresh: bool,
                    *,
                    identity_date: str | None,
                    expected_run_date: str = run_date,
                    expected_job_id: str = shortlist_job_id,
                    expected_path: Path = shortlist_path,
                    expected_paper_ids: list[str] = paper_ids,
                ):
                    self.assertEqual(identity_date, expected_run_date)
                    return expected_job_id, expected_path, False, expected_paper_ids

                def fake_applied_pool(
                    root: Path,
                    candidate_path: Path,
                    actual_run_date: str,
                    agent: str,
                    fresh: bool,
                    expected_run_date: str = run_date,
                    expected_source: str = source,
                ):
                    self.assertEqual(actual_run_date, expected_run_date)
                    pool_path = (
                        root
                        / f"data/triage/applied-pools/{expected_run_date}/{expected_source}.json"
                    )
                    pool_path.parent.mkdir(parents=True, exist_ok=True)
                    pool_path.write_bytes(candidate_path.read_bytes())
                    return (
                        AppliedPoolSummary(
                            pool_path=pool_path,
                            assessment_paths=(),
                            counts={"advance": 10, "hold": 0, "drop": 0},
                        ),
                        [],
                        0,
                    )

                def fake_applied_shortlist(
                    root: Path,
                    pool,
                    episode_type: str,
                    agent: str,
                    fresh: bool,
                    *,
                    identity_date: str | None,
                    expected_run_date: str = run_date,
                    expected_job_id: str = shortlist_job_id,
                    expected_path: Path = shortlist_path,
                    expected_paper_ids: list[str] = paper_ids,
                ):
                    self.assertEqual(identity_date, expected_run_date)
                    self.assertEqual(pool.pool_path.parent.name, expected_run_date)
                    return expected_job_id, expected_path, False, expected_paper_ids

                def fake_episode_selection(
                    expected_run_date: str = run_date,
                    expected_slug: str = episode_slug,
                    expected_job_id: str = episode_selection_job_id,
                    expected_paper_ids: list[str] = paper_ids,
                    **kwargs,
                ):
                    staging_root = kwargs["root"]
                    self.assertIn(".paper-radio/staging", staging_root.as_posix())
                    self.assertEqual(
                        kwargs["episode_path"],
                        Path("episodes") / expected_run_date / expected_slug,
                    )
                    self.assertEqual(
                        kwargs["episode_id"],
                        f"episode-{expected_run_date}-{expected_slug.replace('_', '-')}",
                    )
                    output_path = self.write_episode_selection_record(
                        staging_root,
                        expected_run_date,
                        expected_slug,
                        kwargs["title"],
                        kwargs["episode_type"],
                        expected_paper_ids,
                        expected_paper_ids[:1],
                        max_selected=kwargs["max_selected"],
                    )
                    return (
                        expected_job_id,
                        output_path,
                        False,
                        expected_paper_ids[:1],
                    )

                def fake_reviews(actual_root: Path, actual_paper_ids: list[str], agent: str) -> None:
                    for paper_id in actual_paper_ids:
                        self.write_review_record(actual_root, paper_id)

                with (
                    patch(
                        "paper_radio.episodes.daily._ensure_candidate_shortlist",
                        side_effect=fake_frontier_shortlist,
                    ),
                    patch(
                        "paper_radio.episodes.daily._ensure_applied_pool",
                        side_effect=fake_applied_pool,
                    ),
                    patch(
                        "paper_radio.episodes.daily._ensure_applied_shortlist",
                        side_effect=fake_applied_shortlist,
                    ),
                    patch("paper_radio.episodes.daily._ensure_sources", return_value=[]),
                    patch("paper_radio.episodes.daily.write_review_job_manifest"),
                    patch("paper_radio.episodes.daily._ensure_reviews", side_effect=fake_reviews),
                    patch("paper_radio.episodes.daily.validate_reviews_ready"),
                    patch(
                        "paper_radio.episodes.daily._ensure_episode_selection",
                        side_effect=fake_episode_selection,
                    ),
                    patch("paper_radio.episodes.daily.create_episode_manifest"),
                    patch("paper_radio.episodes.daily.write_episode_job_manifests") as plan_episode,
                    patch("paper_radio.episodes.daily.run_episode", return_value=[]),
                    patch(
                        "paper_radio.episodes.daily.publish_staged_episode",
                        side_effect=self.publish_unvalidated_test_episode,
                    ),
                ):
                    plan_episode.return_value = EpisodeJobPlan(
                        review_job_ids=[f"review-{paper_ids[0]}"],
                        source_dossier_job_id=(
                            f"episode-{run_date}-{episode_slug.replace('_', '-')}-dossier"
                        ),
                    )
                    report = run_daily(
                        root=root,
                        run_date=run_date,
                        candidate_path=candidate_path,
                        preset_name=preset_name,
                        skip_enrichment=True,
                    )

                self.assertEqual(report.candidate_shortlist_job_id, shortlist_job_id)
                self.assertEqual(report.candidate_shortlist_path, shortlist_path)
                self.assertEqual(report.episode_selection_job_id, episode_selection_job_id)
                self.assertEqual(report.episode_path.parent.name, run_date)
                if preset_name == "applied":
                    self.assertIsNotNone(report.applied_pool_path)
                    assert report.applied_pool_path is not None
                    self.assertEqual(report.applied_pool_path.parent.name, run_date)

    def test_run_daily_requires_listing_date_without_candidate_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            with (
                patch(
                    "paper_radio.episodes.daily.load_discovery_preset",
                    side_effect=AssertionError("must reject before discovery"),
                ),
                self.assertRaisesRegex(ValueError, "listing_date.*candidate_path"),
            ):
                run_daily(root=root, run_date="2026-07-12")

    def test_run_daily_rejects_listing_and_candidate_dates_together(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            with self.assertRaisesRegex(ValueError, "listing_date.*candidate_date"):
                run_daily(
                    root=root,
                    run_date="2026-07-12",
                    listing_date="2026-07-10",
                    candidate_date="2026-07-09",
                )

    def test_run_daily_rejects_listing_mode_candidate_cap_before_discovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            with (
                patch(
                    "paper_radio.episodes.daily.resolve_announcement_batch",
                    side_effect=AssertionError("must reject before batch resolution"),
                ),
                self.assertRaisesRegex(ValueError, "max_candidates_per_query.*listing_date"),
            ):
                run_daily(
                    root=root,
                    run_date="2026-07-12",
                    listing_date="2026-07-10",
                    max_candidates_per_query=1,
                )

    def test_reused_agent_outputs_are_recorded_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_date = "2026-07-11"
            applied_candidate_path = self.write_applied_candidates(
                root,
                run_date,
                count=2,
                lanes=("bio_medicine",),
            )
            applied_plans = write_applied_assessment_job_manifests(
                root,
                applied_candidate_path,
                run_date=run_date,
            )
            for plan in applied_plans:
                self.write_applied_assessment_record(root, applied_candidate_path, plan)

            frontier_paper_ids = [f"arxiv-2607.100{index:02d}" for index in range(10)]
            frontier_candidate_path = self.write_candidates(root, run_date, frontier_paper_ids)
            self.write_shortlist_record(
                root,
                run_date,
                "arxiv",
                frontier_paper_ids,
                episode_type="frontier_ml_roundup",
            )

            review_paper_id = frontier_paper_ids[0]
            self.write_review_record(root, review_paper_id)
            review_manifest = root / "agent_jobs" / "manifests" / "reviews.jsonl"
            review_manifest.parent.mkdir(parents=True, exist_ok=True)
            review_manifest.write_text(
                json.dumps(
                    {
                        "job_id": f"review-{review_paper_id}",
                        "kind": "review",
                        "paper_id": review_paper_id,
                        "input_paths": [],
                        "output_path": f"data/reviews/{review_paper_id}.json",
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            recorder = AgentUsageRecorder(root)
            with (
                activate_agent_usage(recorder),
                patch(
                    "paper_radio.episodes.daily.run_job",
                    side_effect=AssertionError("current outputs should be reused"),
                ),
            ):
                _, plans, jobs_run = _ensure_applied_pool(
                    root,
                    applied_candidate_path,
                    run_date,
                    "codex",
                    fresh=False,
                )
                shortlist_job_id, _, shortlist_job_run, _ = _ensure_candidate_shortlist(
                    root,
                    frontier_candidate_path,
                    "frontier_ml_roundup",
                    "codex",
                    fresh=False,
                )
                _ensure_reviews(root, [review_paper_id], "codex")
                _ensure_reviews(root, [review_paper_id], "codex")

            records = load_jsonl(recorder.usage_log_path)
            self.assertEqual(jobs_run, 0)
            self.assertEqual(len(plans), 1)
            self.assertFalse(shortlist_job_run)
            self.assertEqual(shortlist_job_id, "candidate-shortlist-2026-07-11-arxiv")
            self.assertEqual(
                [(record["job_id"], record["kind"], record["status"]) for record in records],
                [
                    (plans[0].job_id, "applied_candidate_assessment", "reused"),
                    (shortlist_job_id, "candidate_shortlist", "reused"),
                    (f"review-{review_paper_id}", "review", "reused"),
                ],
            )

    def test_candidate_batch_cleanup_rejects_redirected_base_and_date_directories(self):
        for redirect_level in ("base", "date"):
            with self.subTest(redirect_level=redirect_level), tempfile.TemporaryDirectory() as tmp:
                container = Path(tmp)
                root = container / "project"
                external = container / "external"
                (root / "data").mkdir(parents=True)
                external.mkdir()
                victim = external / "arxiv_applied_domain.json"
                victim.write_text("must survive", encoding="utf-8")
                if redirect_level == "base":
                    (root / "data/candidates").symlink_to(
                        external, target_is_directory=True
                    )
                else:
                    (root / "data/candidates").mkdir()
                    (root / "data/candidates/2026-07-11").symlink_to(
                        external, target_is_directory=True
                    )

                candidate_path = root / "data/candidates/2026-07-11/arxiv_applied_domain.json"
                with self.assertRaisesRegex(RuntimeError, "candidate cleanup"):
                    _remove_candidate_batch(root, candidate_path, "2026-07-11")

                self.assertEqual(victim.read_text(encoding="utf-8"), "must survive")

    def test_candidate_batch_cleanup_unlinks_leaf_symlinks_and_removes_normal_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            container = Path(tmp)
            root = container / "project"
            victim_json = container / "victim.json"
            victim_markdown = container / "victim.md"
            victim_json.write_text("must survive", encoding="utf-8")
            victim_markdown.write_text("must survive", encoding="utf-8")
            candidate_path = root / "data/candidates/2026-07-11/arxiv_applied_domain.json"
            candidate_path.parent.mkdir(parents=True)
            candidate_path.symlink_to(victim_json)
            candidate_path.with_suffix(".md").symlink_to(victim_markdown)

            _remove_candidate_batch(root, candidate_path, "2026-07-11")
            self.assertFalse(candidate_path.is_symlink())
            self.assertFalse(candidate_path.with_suffix(".md").is_symlink())
            self.assertEqual(victim_json.read_text(encoding="utf-8"), "must survive")
            self.assertEqual(victim_markdown.read_text(encoding="utf-8"), "must survive")

            candidate_path.write_text("[]", encoding="utf-8")
            candidate_path.with_suffix(".md").write_text("# candidates", encoding="utf-8")
            _remove_candidate_batch(root, candidate_path, "2026-07-11")
            self.assertFalse(candidate_path.exists())
            self.assertFalse(candidate_path.with_suffix(".md").exists())

    def write_candidates(
        self,
        root: Path,
        run_date: str,
        paper_ids: list[str],
        *,
        source: str = "arxiv",
        listing_date: str | None = None,
    ) -> Path:
        listing_date = listing_date or run_date
        schedule = root / "config" / "arxiv_announcement_schedule.yaml"
        schedule.parent.mkdir(parents=True, exist_ok=True)
        schedule.write_text(
            'timezone: "America/New_York"\ncutoff: "14:00"\nclosed_announcement_dates: []\nlisting_overrides: {}\n',
            encoding="utf-8",
        )
        try:
            announcement_batch = resolve_announcement_batch(schedule, listing_date)
            submitted_at_start = announcement_batch.submitted_at_start
            submitted_at_end = announcement_batch.submitted_at_end
            schedule_kind = announcement_batch.schedule_kind
            timezone = announcement_batch.timezone
        except ValueError:
            submitted_at_start = f"{listing_date}T00:00:00Z"
            submitted_at_end = f"{listing_date}T23:59:59Z"
            schedule_kind = "normal"
            timezone = "America/New_York"
        candidate_dir = root / "data" / "candidates" / run_date
        candidate_dir.mkdir(parents=True, exist_ok=True)
        candidate_path = candidate_dir / f"{source}.json"
        candidate_path.write_text(
            json.dumps([make_paper(paper_id).to_dict() for paper_id in paper_ids]),
            encoding="utf-8",
        )
        (candidate_dir / f"{source}.md").write_text("# candidates\n", encoding="utf-8")
        universe_rows = [
            {
                "paper_id": paper_id,
                "query_memberships": [source],
                "exclusion_reason": None,
            }
            for paper_id in sorted(paper_ids)
        ]
        canonical_rows = json.dumps(
            universe_rows,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode("utf-8")
        candidate_path.with_suffix(".universe.json").write_text(
            json.dumps(
                {
                    "schema_version": 1,
                    "listing_date": listing_date,
                    "submitted_at_start": submitted_at_start,
                    "submitted_at_end": submitted_at_end,
                    "schedule_kind": schedule_kind,
                    "timezone": timezone,
                    "preset": {
                        "name": source,
                        "source": source,
                        "config_sha256": "a" * 64,
                    },
                    "queries": [
                        {
                            "name": source,
                            "query_text_sha256": "b" * 64,
                            "raw_count": len(paper_ids),
                        }
                    ],
                    "deduplicated_count": len(universe_rows),
                    "eligible_count": len(universe_rows),
                    "papers": universe_rows,
                    "candidate_id_rows_sha256": hashlib.sha256(canonical_rows).hexdigest(),
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        self.initialize_publication_seed_repository(root)
        return candidate_path

    def initialize_publication_seed_repository(self, root: Path) -> None:
        if not (root / ".git").exists():
            subprocess.run(["git", "init"], cwd=root, check=True, capture_output=True, text=True)
        seed_roots = [relative for relative in (Path("config"), Path("data/memory")) if (root / relative).exists()]
        if seed_roots:
            subprocess.run(
                ["git", "add", "--", *[path.as_posix() for path in seed_roots]],
                cwd=root,
                check=True,
                capture_output=True,
                text=True,
            )

    def write_applied_candidates(
        self,
        root: Path,
        run_date: str,
        *,
        count: int,
        lanes: tuple[str, ...] = (
            "bio_medicine",
            "finance_modeling",
            "chemistry_materials",
        ),
    ) -> Path:
        paper_ids = [f"arxiv-2607.{index:05d}" for index in range(count)]
        path = self.write_candidates(
            root,
            run_date,
            paper_ids,
            source="arxiv_applied_domain",
        )
        rows = json.loads(path.read_text(encoding="utf-8"))
        lane_size = max(1, (count + len(lanes) - 1) // len(lanes))
        for index, row in enumerate(rows):
            lane = lanes[min(index // lane_size, len(lanes) - 1)]
            row["abstract"] = f"Complete applied workflow abstract for {row['paper_id']}"
            row["candidate_queries"] = [lane]
            row["candidate_query_labels"] = [lane.replace("_", " ").title()]
            row["candidate_submitted_date"] = "2026-07-09"
        path.write_text(json.dumps(rows), encoding="utf-8")
        return path

    def write_applied_assessment_record(
        self,
        root: Path,
        candidate_path: Path,
        plan: AppliedAssessmentPlan,
        *,
        outcomes: dict[str, str] | None = None,
        outcome: str = "advance",
    ) -> None:
        candidates = json.loads(candidate_path.read_text(encoding="utf-8"))
        by_id = {row["paper_id"]: row for row in candidates}
        assessments = []
        for paper_id in plan.paper_ids:
            selected_outcome = outcomes.get(paper_id, outcome) if outcomes else outcome
            lanes = by_id[paper_id]["candidate_queries"]
            assessments.append(
                {
                    "paper_id": paper_id,
                    "domain_lanes": lanes,
                    "ai_role": "central" if selected_outcome == "advance" else "unclear",
                    "domain_workflow": ("A domain expert uses the model inside a concrete evidence workflow."),
                    "affected_decision_or_step": ("The model changes which evidence receives expert attention."),
                    "visible_domain_baseline": ("The abstract names an expert or prior-system comparison."),
                    "validation_settings": ["retrospective"],
                    "practical_stakes": ("A wrong result could distort a consequential domain decision."),
                    "risk_flags": ["retrospective validation"],
                    "research_score_estimate": 7.0,
                    "podcast_score_estimate": 7.0,
                    "outcome": selected_outcome,
                    "confidence": "medium",
                    "rationale": ("The abstract supports the assigned applied relevance outcome."),
                }
            )
        relative_candidate_path = candidate_path.relative_to(root).as_posix()
        output_path = root / plan.output_path
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(
                {
                    "candidate_path": relative_candidate_path,
                    "domain_lane": plan.primary_domain_lane,
                    "paper_ids": list(plan.paper_ids),
                    "assessments": assessments,
                    "citations": [relative_candidate_path],
                    "missing_inputs": [],
                }
            ),
            encoding="utf-8",
        )

    def write_applied_shortlist_record(
        self,
        root: Path,
        pool: AppliedPoolSummary,
        selected_ids: list[str],
    ) -> Path:
        candidates = json.loads(pool.pool_path.read_text(encoding="utf-8"))
        by_id = {candidate["paper_id"]: candidate for candidate in candidates}
        candidate_path = pool.pool_path.relative_to(root).as_posix()
        output_path = root / "data" / "triage" / "shortlists" / pool.pool_path.parent.name / pool.pool_path.name
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(
                {
                    "candidate_path": candidate_path,
                    "assessment_paths": list(pool.assessment_paths),
                    "max_selected": 10,
                    "prior_angle_use": ("Prior episode angles were checked to avoid repeating the same comparison."),
                    "selected_papers": [
                        {
                            "paper_id": paper_id,
                            "title": by_id[paper_id]["title"],
                            "domain_lanes": by_id[paper_id]["applied_assessment"]["domain_lanes"],
                            "ai_role": by_id[paper_id]["applied_assessment"]["ai_role"],
                            "applied_workflow_summary": (
                                "Domain experts use the model to prioritize consequential evidence."
                            ),
                            "applied_evidence_rationale": (
                                "The study compares the workflow decision with a visible baseline."
                            ),
                            "research_score_estimate": 7.0,
                            "podcast_score_estimate": 7.0,
                            "selection_rationale": ("The paper offers concrete applied evidence for editorial review."),
                            "expected_episode_value": ("It supports a grounded comparison of operational evidence."),
                            "episode_role": "anchor" if index == 0 else "comparison",
                        }
                        for index, paper_id in enumerate(selected_ids)
                    ],
                    "diversity_exception": {
                        "used": False,
                        "omitted_advance_lanes": [],
                        "stronger_selected_paper_ids": [],
                        "rationale": "",
                    },
                    "portfolio_rationale": (
                        "The portfolio keeps the strongest applied evidence across distinct workflows."
                    ),
                    "notable_rejected_themes": [],
                    "citations": [candidate_path, *pool.assessment_paths],
                    "missing_inputs": [],
                }
            ),
            encoding="utf-8",
        )
        return output_path

    def write_shortlist_record(
        self,
        root: Path,
        run_date: str,
        source: str,
        paper_ids: list[str],
        *,
        episode_type: str,
        candidate_run_date: str | None = None,
    ) -> Path:
        candidate_run_date = candidate_run_date or run_date
        output_path = root / "data" / "triage" / "shortlists" / run_date / f"{source}.json"
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(
                {
                    "candidate_path": f"data/candidates/{candidate_run_date}/{source}.json",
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
                    "citations": [f"data/candidates/{candidate_run_date}/{source}.json"],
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

    def record_test_job(
        self,
        recorder: AgentUsageRecorder,
        manifest_path: Path,
        job_id: str,
    ) -> None:
        job = find_job(manifest_path, job_id)
        recorder.record_executed_job(
            job=job,
            manifest_path=manifest_path,
            agent="codex",
            model=job_contract(str(job["kind"])).codex_model,
            stdout=(
                json.dumps(
                    {
                        "type": "turn.completed",
                        "usage": {"input_tokens": 1, "output_tokens": 1},
                    }
                )
                + "\n"
            ),
            stderr="",
            returncode=0,
            elapsed_seconds=0.1,
        )

    def write_completed_staged_episode_jobs(
        self,
        staging_root: Path,
        episode_path: Path,
        reviewed_ids: list[str],
        selected_count: int,
        recorder: AgentUsageRecorder,
    ) -> list[list[str]]:
        fixture = object.__new__(AuditCapsuleFixture)
        fixture.root = staging_root
        fixture.episode = staging_root / episode_path
        fixture.reviewed_ids = reviewed_ids
        fixture.selected_count = selected_count
        fixture.review_paths = [f"data/reviews/{paper_id}.json" for paper_id in reviewed_ids]
        fixture.selection_path = fixture.episode / "episode_selection.json"
        fixture.write_downstream()
        for relative in ("memory_card_selection.json", "script.json"):
            (fixture.episode / relative).write_text("{}\n", encoding="utf-8")
        episode_id = "episode-2026-07-10-01-frontier-ml-roundup"
        memory_note_path = f"{episode_path.as_posix()}/memory_note.md"
        bundle_path = f"{episode_path.as_posix()}/notebooklm_bundle/research_dossier.md"
        (fixture.episode / "memory_update.json").write_text(
            json.dumps(
                {
                    "episode_id": episode_id,
                    "updates": [
                        {
                            "action": "create",
                            "card_path": "data/memory/cards/red-flag/test-publication-gap.md",
                            "card_type": "red-flag",
                            "tags": ["test-publication"],
                            "aliases": ["publication gap"],
                            "evidence": [episode_id],
                            "updated_at": "2026-07-13",
                            "one_line": (
                                "A completed episode must publish its curated global state together with its capsule."
                            ),
                            "use_when": [
                                "A staged production run creates a durable memory update that future episodes need."
                            ],
                            "do_not_use_when": [
                                "The run is an explicit smoke test with no durable editorial publication."
                            ],
                            "review_questions": [
                                "Did the published episode preserve every curated state update produced by the run?"
                            ],
                            "body_markdown": (
                                "A production transaction is incomplete when it publishes the episode directory but "
                                "drops curated state generated by the same validated run. The episode capsule remains "
                                "the historical source of truth, while the compact series index and memory cards carry "
                                "forward the editorial context needed by the next episode. Publication therefore has "
                                "to "
                                "reconcile those outputs only after the episode is committed. This keeps failed staged "
                                "runs invisible, preserves resumability, and ensures that a later run sees the "
                                "accepted "
                                "angle and reusable review lens instead of silently starting from an empty baseline."
                            ),
                            "changelog_entry": (
                                f"Created from {episode_id} to test durable publication side effects."
                            ),
                        }
                    ],
                    "proposed_new_tags": [
                        {
                            "tag": "test-publication",
                            "aliases": ["publication test"],
                            "rationale": (
                                "The tag identifies durable publication behavior exercised by this integration fixture."
                            ),
                        }
                    ],
                    "no_update_reason": "",
                    "citations": [memory_note_path, bundle_path],
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        for kind, job_id in (
            ("memory_card_selection", f"{episode_id}-memory-card-selection"),
            ("source_dossier", f"{episode_id}-dossier"),
            ("research_ideas", f"{episode_id}-research-ideas"),
            ("promote_memory", f"{episode_id}-promote-memory"),
        ):
            self.record_test_job(
                recorder,
                manifest_path_for_kind(staging_root, kind),
                job_id,
            )
        return []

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

    def publish_unvalidated_test_episode(
        self,
        project_root: Path,
        staged_episode: Path | str,
        final_episode_relative: Path | str,
    ) -> Path:
        staged = Path(staged_episode)
        final_episode = project_root / Path(final_episode_relative)
        final_episode.parent.mkdir(parents=True, exist_ok=True)
        os.replace(staged, final_episode)
        staging_root = staged.parents[2]
        shutil.rmtree(staging_root)
        return final_episode

    def run_transactional_daily_fixture(
        self,
        root: Path,
        episode_assembler: Callable[
            [Path, Path, str, str, list[str], str],
            tuple[EpisodeJobPlan, list[list[str]]],
        ],
        *,
        before_publication: Callable[[Path], None] | None = None,
    ) -> DailyRunReport:
        listing_date = "2026-07-10"
        episode_slug = "01_frontier_ml_roundup"
        title = "Frontier ML roundup for July 10"
        episode_type = "frontier_ml_roundup"
        paper_ids = ["arxiv-2607.00001", "arxiv-2607.00002"] + [
            f"arxiv-2607.100{index:02d}" for index in range(8)
        ]
        schedule = root / "config/arxiv_announcement_schedule.yaml"
        schedule.parent.mkdir(parents=True, exist_ok=True)
        schedule.write_text(
            'timezone: "America/New_York"\ncutoff: "14:00"\nclosed_announcement_dates: []\nlisting_overrides: {}\n',
            encoding="utf-8",
        )
        candidate_path = self.write_candidates(root, listing_date, paper_ids)
        if before_publication is not None:
            before_publication(root)

        def fake_run_job(manifest_path: Path, job_id: str, agent: str, *, root: Path):
            if job_id == "candidate-shortlist-2026-07-10-arxiv":
                self.write_shortlist_record(
                    root,
                    listing_date,
                    "arxiv",
                    paper_ids,
                    episode_type=episode_type,
                )
                return []
            if job_id.startswith("review-"):
                self.write_review_record(root, job_id.removeprefix("review-"))
                return []
            if job_id == "episode-2026-07-10-01-frontier-ml-roundup-selection":
                self.assertIn(".paper-radio/staging", root.as_posix())
                self.write_episode_selection_record(
                    root,
                    listing_date,
                    episode_slug,
                    title,
                    episode_type,
                    paper_ids,
                    [paper_ids[0]],
                    max_selected=10,
                )
                return []
            raise AssertionError(f"unexpected job {job_id}")

        with (
            patch("paper_radio.episodes.daily.run_job", side_effect=fake_run_job),
            patch("paper_radio.episodes.daily.fetch_paper_source", side_effect=self.fake_fetch_source),
        ):
            return run_daily(
                root=root,
                run_date="2026-07-13",
                listing_date=listing_date,
                candidate_path=candidate_path,
                episode_slug=episode_slug,
                title=title,
                episode_type=episode_type,
                agent="codex",
                skip_enrichment=True,
                episode_assembler=episode_assembler,
            )

    def test_next_episode_stages_untracked_published_memory_card(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            card_relative = Path("data/memory/cards/red-flag/from-prior-episode.md")
            private_relative = Path("data/memory/private-notes.md")
            observed_card_paths: list[str] = []
            private_exists = True

            def publish_prior_memory_state(project_root: Path) -> None:
                card = project_root / card_relative
                card.parent.mkdir(parents=True, exist_ok=True)
                card.write_text(
                    """---
id: from-prior-episode
type: red-flag
tags: [\"prior-episode\"]
aliases: [\"prior card\"]
evidence: [\"episode-prior\"]
updated_at: 2026-07-15
one_line: Use this durable lens in the next episode.
use_when: [\"A later episode needs the prior published lens.\"]
do_not_use_when: [\"The prior lens is unrelated.\"]
review_questions: [\"Was the prior published card available?\"]
---

# From prior episode

## Reusable lens

This card represents durable editorial state published by the immediately preceding episode. The next
production transaction must include it even before an operator stages or commits the new file.

## Changelog

Created by the prior episode.
""",
                    encoding="utf-8",
                )
                private = project_root / private_relative
                private.parent.mkdir(parents=True, exist_ok=True)
                private.write_text("local private note\n", encoding="utf-8")

            def inspect_staged_memory_inputs(
                staging_root: Path,
                episode_path: Path,
                title: str,
                episode_type: str,
                selected_ids: list[str],
                agent: str,
            ) -> tuple[EpisodeJobPlan, list[list[str]]]:
                nonlocal private_exists
                daily_module.create_episode_manifest(
                    root=staging_root,
                    episode_path=episode_path.as_posix(),
                    title=title,
                    episode_type=episode_type,
                    paper_ids=selected_ids,
                )
                plan = daily_module.write_episode_job_manifests(
                    staging_root,
                    episode_path.as_posix(),
                    review_source="episode_capsule",
                )
                self.assertIsNotNone(plan.memory_card_selection_job_id)
                assert plan.memory_card_selection_job_id is not None
                job = find_job(
                    manifest_path_for_kind(staging_root, "memory_card_selection"),
                    plan.memory_card_selection_job_id,
                )
                observed_card_paths.extend(str(path) for path in job["candidate_card_paths"])
                private_exists = (staging_root / private_relative).exists()
                raise RuntimeError("staging inspection complete")

            with self.assertRaisesRegex(RuntimeError, "staging inspection complete"):
                self.run_transactional_daily_fixture(
                    root,
                    inspect_staged_memory_inputs,
                    before_publication=publish_prior_memory_state,
                )

            self.assertIn(card_relative.as_posix(), observed_card_paths)
            self.assertFalse(private_exists)

    def test_run_daily_publishes_only_after_real_staged_capsule_validation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            logical_episode = Path("episodes/2026-07-10/01_frontier_ml_roundup")
            staged_tree: dict[str, bytes] = {}

            def assemble(
                staging_root: Path,
                episode_path: Path,
                title: str,
                episode_type: str,
                selected_ids: list[str],
                agent: str,
            ) -> tuple[EpisodeJobPlan, list[list[str]]]:
                self.assertEqual(episode_path, logical_episode)
                self.assertEqual(title, "Frontier ML roundup for July 10")
                self.assertEqual(episode_type, "frontier_ml_roundup")
                self.assertEqual(selected_ids, ["arxiv-2607.00001"])
                self.assertEqual(agent, "codex")
                self.assertFalse((root / logical_episode).exists())
                fixture = object.__new__(AuditCapsuleFixture)
                fixture.root = staging_root
                fixture.episode = staging_root / logical_episode
                fixture.reviewed_ids = ["arxiv-2607.00001", "arxiv-2607.00002"] + [
                    f"arxiv-2607.100{index:02d}" for index in range(8)
                ]
                fixture.selected_count = 1
                fixture.review_paths = [
                    f"data/reviews/{paper_id}.json" for paper_id in fixture.reviewed_ids
                ]
                fixture.selection_path = fixture.episode / "episode_selection.json"
                fixture.write_downstream()
                summary, usage_path = fixture.usage()
                finalize_audit_capsule(
                    staging_root,
                    logical_episode,
                    summary,
                    usage_path,
                    agent,
                )
                staged_tree.update(
                    {
                        path.relative_to(fixture.episode).as_posix(): path.read_bytes()
                        for path in fixture.episode.rglob("*")
                        if path.is_file()
                    }
                )
                return (
                    EpisodeJobPlan(
                        review_job_ids=["review-arxiv-2607.00001"],
                        source_dossier_job_id="episode-2026-07-10-01-frontier-ml-roundup-dossier",
                    ),
                    [],
                )

            report = self.run_transactional_daily_fixture(root, assemble)

            final_episode = root / logical_episode
            self.assertEqual(report.episode_path, logical_episode)
            self.assertEqual(report.episode_selection_path, final_episode / "episode_selection.json")
            self.assertEqual(
                {
                    path.relative_to(final_episode).as_posix(): path.read_bytes()
                    for path in final_episode.rglob("*")
                    if path.is_file()
                },
                staged_tree,
            )
            shutil.rmtree(root / "agent_jobs")
            shutil.rmtree(root / "data/reviews")
            self.assertEqual(validate_audit_capsule(root, logical_episode), [])
            self.assertFalse((root / ".paper-radio/staging").exists())

    def test_run_daily_assembly_failure_keeps_staging_and_never_exposes_partial_final(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            logical_episode = Path("episodes/2026-07-10/01_frontier_ml_roundup")

            def fail_assembly(
                staging_root: Path,
                episode_path: Path,
                title: str,
                episode_type: str,
                selected_ids: list[str],
                agent: str,
            ) -> tuple[EpisodeJobPlan, list[list[str]]]:
                partial = staging_root / episode_path / "partial-output.txt"
                partial.write_text("inspect me\n", encoding="utf-8")
                raise RuntimeError("injected assembly failure")

            with self.assertRaisesRegex(RuntimeError, r"\.paper-radio/staging/.+injected assembly failure"):
                self.run_transactional_daily_fixture(root, fail_assembly)

            self.assertFalse((root / logical_episode).exists())
            staging_roots = list((root / ".paper-radio/staging").iterdir())
            self.assertEqual(len(staging_roots), 1)
            self.assertEqual(
                (staging_roots[0] / logical_episode / "partial-output.txt").read_text(encoding="utf-8"),
                "inspect me\n",
            )

    def test_run_daily_missing_usage_keeps_preliminary_capsule_unpublished(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            logical_episode = Path("episodes/2026-07-10/01_frontier_ml_roundup")
            reviewed_ids = ["arxiv-2607.00001", "arxiv-2607.00002"] + [
                f"arxiv-2607.100{index:02d}" for index in range(8)
            ]

            def assemble_without_usage(
                staging_root: Path,
                episode_path: Path,
                title: str,
                episode_type: str,
                selected_ids: list[str],
                agent: str,
            ) -> tuple[EpisodeJobPlan, list[list[str]]]:
                fixture = object.__new__(AuditCapsuleFixture)
                fixture.root = staging_root
                fixture.episode = staging_root / episode_path
                fixture.reviewed_ids = reviewed_ids
                fixture.selected_count = 1
                fixture.review_paths = [
                    f"data/reviews/{paper_id}.json" for paper_id in reviewed_ids
                ]
                fixture.selection_path = fixture.episode / "episode_selection.json"
                fixture.write_downstream()
                for relative in (
                    "memory_card_selection.json",
                    "script.json",
                    "memory_update.json",
                ):
                    (fixture.episode / relative).write_text("{}\n", encoding="utf-8")
                return (
                    EpisodeJobPlan(
                        review_job_ids=[f"review-{selected_ids[0]}"],
                        source_dossier_job_id="episode-2026-07-10-01-frontier-ml-roundup-dossier",
                    ),
                    [],
                )

            recorder = AgentUsageRecorder(root)
            with (
                activate_agent_usage(recorder),
                self.assertRaisesRegex(RuntimeError, "usage log contains no job records"),
            ):
                self.run_transactional_daily_fixture(root, assemble_without_usage)

            self.assertFalse((root / logical_episode).exists())
            staging_roots = list((root / ".paper-radio/staging").iterdir())
            self.assertEqual(len(staging_roots), 1)
            self.assertEqual(
                sorted(
                    path.name
                    for path in (staging_roots[0] / logical_episode / "audit/reviews").glob("*.json")
                ),
                [f"{paper_id}.json" for paper_id in reviewed_ids],
            )

    def test_run_daily_missing_review_keeps_staging_unpublished(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            logical_episode = Path("episodes/2026-07-10/01_frontier_ml_roundup")

            def stage_without_last_review(
                staging_root: Path,
                episode_path: Path,
                candidate_universe_path: Path,
                reviewed_ids: list[str],
                selection_path: Path,
            ):
                missing_review = staging_root / "data/reviews" / f"{reviewed_ids[-1]}.json"
                missing_review.unlink()
                return stage_audit_capsule_evidence(
                    staging_root,
                    episode_path,
                    candidate_universe_path,
                    reviewed_ids,
                    selection_path,
                )

            def unexpected_assembly(
                staging_root: Path,
                episode_path: Path,
                title: str,
                episode_type: str,
                selected_ids: list[str],
                agent: str,
            ) -> tuple[EpisodeJobPlan, list[list[str]]]:
                raise AssertionError("assembly must not run without every review")

            with (
                patch(
                    "paper_radio.episodes.daily.stage_audit_capsule_evidence",
                    side_effect=stage_without_last_review,
                ),
                self.assertRaisesRegex(RuntimeError, "review source"),
            ):
                self.run_transactional_daily_fixture(root, unexpected_assembly)

            self.assertFalse((root / logical_episode).exists())
            staging_roots = list((root / ".paper-radio/staging").iterdir())
            self.assertEqual(len(staging_roots), 1)
            self.assertTrue((staging_roots[0] / logical_episode / "episode_selection.json").is_file())

    def test_run_daily_seed_failure_reports_existing_staging_for_inspection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            def unexpected_assembly(
                staging_root: Path,
                episode_path: Path,
                title: str,
                episode_type: str,
                selected_ids: list[str],
                agent: str,
            ) -> tuple[EpisodeJobPlan, list[list[str]]]:
                raise AssertionError("assembly must not run after seed failure")

            try:
                with (
                    patch.object(
                        EpisodePublicationTransaction,
                        "_copy_tracked_default_inputs",
                        side_effect=AuditCapsuleError("injected seed failure"),
                    ),
                    self.assertRaisesRegex(RuntimeError, r"staging preserved at .+injected seed failure"),
                ):
                    self.run_transactional_daily_fixture(root, unexpected_assembly)
            except AuditCapsuleError as error:
                self.fail(f"seed failure escaped without staging context: {error}")

            staging_roots = list((root / ".paper-radio/staging").iterdir())
            self.assertEqual(len(staging_roots), 1)
            self.assertTrue(staging_roots[0].is_dir())

    def test_run_daily_fresh_refuses_existing_episode_without_deleting_it(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fixture = AuditCapsuleFixture(root)
            fixture.stage()
            fixture.write_downstream()
            usage_summary, usage_path = fixture.usage()
            finalize_audit_capsule(
                root,
                fixture.episode.relative_to(root),
                usage_summary,
                usage_path,
                "codex",
            )
            memory_path = root / "data/memory/curated.md"
            memory_path.parent.mkdir(parents=True, exist_ok=True)
            memory_path.write_bytes(b"durable curated memory\n")
            episode_before = snapshot_tree(fixture.episode)
            memory_before = memory_path.read_bytes()

            with (
                patch(
                    "paper_radio.episodes.daily._ensure_candidate_batch",
                    side_effect=AssertionError("existing episode must fail before discovery"),
                ),
                self.assertRaisesRegex(FileExistsError, "explicit replacement"),
            ):
                run_daily(
                    root=root,
                    run_date="2026-07-13",
                    listing_date="2026-07-10",
                    fresh=True,
                )

            self.assertEqual(snapshot_tree(fixture.episode), episode_before)
            self.assertEqual(memory_path.read_bytes(), memory_before)
            self.assertEqual(
                validate_audit_capsule(root, fixture.episode.relative_to(root)),
                [],
            )

    def test_run_daily_shortlists_reviews_and_selects_from_full_candidate_pool(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_date = "2026-07-12"
            listing_date = "2026-07-10"
            episode_slug = "01_frontier_ml_roundup"
            title = "Frontier ML roundup for 2026-07-10"
            episode_type = "frontier_ml_roundup"
            paper_ids = [f"arxiv-2605.000{index:02d}" for index in range(1, 11)]
            candidate_path = self.write_candidates(
                root,
                run_date,
                paper_ids,
                listing_date=listing_date,
            )
            reviewed_ids = paper_ids[:3]
            selected_ids = reviewed_ids[:2]

            def fake_run_job(manifest_path: Path, job_id: str, agent: str, *, root: Path):
                if job_id == "candidate-shortlist-2026-07-10-arxiv":
                    self.write_shortlist_record(
                        root,
                        listing_date,
                        "arxiv",
                        reviewed_ids,
                        episode_type=episode_type,
                        candidate_run_date=run_date,
                    )
                    return []
                if job_id.startswith("review-"):
                    self.write_review_record(root, job_id.removeprefix("review-"))
                    return []
                if job_id == "episode-2026-07-10-01-frontier-ml-roundup-selection":
                    self.write_episode_selection_record(
                        root,
                        listing_date,
                        episode_slug,
                        title,
                        episode_type,
                        reviewed_ids,
                        selected_ids,
                        max_selected=3,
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
                patch(
                    "paper_radio.episodes.daily.publish_staged_episode",
                    side_effect=self.publish_unvalidated_test_episode,
                ),
            ):
                plan_episode.return_value = EpisodeJobPlan(
                    review_job_ids=[f"review-{paper_id}" for paper_id in selected_ids],
                    source_dossier_job_id="episode-2026-07-10-01-frontier-ml-roundup-dossier",
                )

                report = run_daily(
                    root=root,
                    run_date=run_date,
                    listing_date=listing_date,
                    candidate_path=candidate_path,
                    page_size=2,
                    episode_slug=episode_slug,
                    episode_type=episode_type,
                    agent="codex",
                    skip_enrichment=True,
                )

            self.assertEqual(report.candidate_path, candidate_path)
            self.assertEqual(report.run_date, run_date)
            self.assertEqual(report.listing_date, listing_date)
            self.assertEqual(
                report.episode_path,
                Path("episodes/2026-07-10/01_frontier_ml_roundup"),
            )
            self.assertEqual(report.to_dict()["run_date"], run_date)
            self.assertEqual(report.to_dict()["listing_date"], listing_date)
            self.assertEqual(
                report.candidate_shortlist_job_id,
                "candidate-shortlist-2026-07-10-arxiv",
            )
            self.assertEqual(
                report.candidate_shortlist_path,
                root / "data/triage/shortlists/2026-07-10/arxiv.json",
            )
            self.assertEqual(
                report.episode_selection_job_id,
                "episode-2026-07-10-01-frontier-ml-roundup-selection",
            )
            manifest = json.loads(
                (root / report.episode_path / "manifest.json").read_text(encoding="utf-8")
            )
            self.assertEqual(manifest["title"], title)
            self.assertEqual(
                manifest["episode_id"],
                "episode-2026-07-10-01-frontier-ml-roundup",
            )
            self.assertEqual(report.preset, "frontier")
            self.assertEqual(report.applied_assessment_job_ids, [])
            self.assertEqual(report.applied_assessment_paths, [])
            self.assertEqual(report.applied_assessment_jobs_run, 0)
            self.assertIsNone(report.applied_pool_path)
            self.assertEqual(report.applied_pool_counts, {})
            self.assertEqual(report.shortlisted_paper_ids, reviewed_ids)
            self.assertEqual(report.selected_paper_ids, selected_ids)
            self.assertEqual(report.fetched_source_paper_ids, reviewed_ids)
            for paper_id in reviewed_ids:
                self.assertTrue((root / "data" / "reviews" / f"{paper_id}.json").exists())

            episode = root / report.episode_path
            self.assertEqual(manifest["paper_ids"], selected_ids)
            self.assertEqual(
                sorted(path.name for path in (episode / "audit" / "reviews").glob("*.json")),
                [f"{paper_id}.json" for paper_id in reviewed_ids],
            )
            selection = json.loads((episode / "audit" / "episode_selection.json").read_text())
            self.assertEqual(
                (episode / "audit" / "episode_selection.json").read_bytes(),
                (episode / "episode_selection.json").read_bytes(),
            )
            self.assertEqual(
                [paper["paper_id"] for paper in selection["selected_papers"]],
                selected_ids,
            )
            self.assertEqual(
                [paper["paper_id"] for paper in selection["rejected_papers"]],
                reviewed_ids[2:],
            )

    def test_default_daily_assembler_finalizes_all_reviewed_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            listing_date = "2026-07-10"
            episode_slug = "01_frontier_ml_roundup"
            title = "Frontier ML roundup for July 10"
            episode_type = "frontier_ml_roundup"
            paper_ids = [f"arxiv-2607.200{index:02d}" for index in range(10)]
            reviewed_ids = paper_ids[:3]
            selected_ids = reviewed_ids[:2]
            candidate_path = self.write_candidates(root, listing_date, paper_ids)
            angle_index = root / "data" / "series" / "episode_angles.jsonl"
            angle_index.parent.mkdir(parents=True)
            angle_index.write_text("", encoding="utf-8")
            vocab_path = root / "data" / "memory" / "vocab.json"
            vocab_path.parent.mkdir(parents=True)
            vocab_path.write_text("{}\n", encoding="utf-8")
            subprocess.run(
                ["git", "config", "user.email", "daily@example.test"],
                cwd=root,
                check=True,
            )
            subprocess.run(
                ["git", "config", "user.name", "Daily Fixture"],
                cwd=root,
                check=True,
            )
            subprocess.run(["git", "add", "-A"], cwd=root, check=True)
            subprocess.run(
                ["git", "commit", "-m", "fixture"],
                cwd=root,
                check=True,
                capture_output=True,
            )
            recorder = AgentUsageRecorder(root)
            staged_review_paths: dict[str, list[str]] = {}

            def fake_run_job(manifest_path: Path, job_id: str, agent: str, *, root: Path):
                if job_id == "candidate-shortlist-2026-07-10-arxiv":
                    self.write_shortlist_record(
                        root,
                        listing_date,
                        "arxiv",
                        reviewed_ids,
                        episode_type=episode_type,
                    )
                elif job_id.startswith("review-"):
                    self.write_review_record(root, job_id.removeprefix("review-"))
                elif job_id == "episode-2026-07-10-01-frontier-ml-roundup-selection":
                    self.write_episode_selection_record(
                        root,
                        listing_date,
                        episode_slug,
                        title,
                        episode_type,
                        reviewed_ids,
                        selected_ids,
                        max_selected=2,
                    )
                else:
                    raise AssertionError(f"unexpected job {job_id}")
                self.record_test_job(recorder, manifest_path, job_id)
                return []

            def fake_run_episode(
                episode_path: str,
                agent: str,
                *,
                root: Path,
                reviews_already_recorded: bool,
            ) -> list[list[str]]:
                self.assertTrue(reviews_already_recorded)
                commands = self.write_completed_staged_episode_jobs(
                    root,
                    Path(episode_path),
                    reviewed_ids,
                    len(selected_ids),
                    recorder,
                )
                for kind, job_id in (
                    (
                        "memory_card_selection",
                        "episode-2026-07-10-01-frontier-ml-roundup-memory-card-selection",
                    ),
                    ("source_dossier", "episode-2026-07-10-01-frontier-ml-roundup-dossier"),
                    (
                        "research_ideas",
                        "episode-2026-07-10-01-frontier-ml-roundup-research-ideas",
                    ),
                ):
                    job = find_job(manifest_path_for_kind(root, kind), job_id)
                    staged_review_paths[kind] = [str(path) for path in job["review_paths"]]
                return commands

            with (
                activate_agent_usage(recorder),
                patch("paper_radio.episodes.daily.run_job", side_effect=fake_run_job),
                patch("paper_radio.episodes.daily.fetch_paper_source", side_effect=self.fake_fetch_source),
                patch("paper_radio.episodes.daily.run_episode", side_effect=fake_run_episode),
            ):
                report = run_daily(
                    root=root,
                    run_date="2026-07-13",
                    listing_date=listing_date,
                    candidate_path=candidate_path,
                    episode_slug=episode_slug,
                    title=title,
                    episode_type=episode_type,
                    agent="codex",
                    episode_paper_limit=2,
                    skip_enrichment=True,
                )

            episode = root / report.episode_path
            self.assertEqual(validate_audit_capsule(root, report.episode_path), [])
            self.assertEqual(
                json.loads((episode / "manifest.json").read_text())["paper_ids"],
                selected_ids,
            )
            self.assertEqual(
                sorted(path.name for path in (episode / "audit/reviews").glob("*.json")),
                [f"{paper_id}.json" for paper_id in reviewed_ids],
            )
            for kind in ("memory_card_selection", "source_dossier", "research_ideas"):
                self.assertEqual(
                    staged_review_paths[kind],
                    [
                        f"episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/{paper_id}.json"
                        for paper_id in selected_ids
                    ],
                )
            angle_rows = load_jsonl(root / "data/series/episode_angles.jsonl")
            self.assertEqual([row["episode_id"] for row in angle_rows], ["episode-2026-07-10-01-frontier-ml-roundup"])
            memory_card = root / "data/memory/cards/red-flag/test-publication-gap.md"
            self.assertTrue(memory_card.is_file())
            self.assertIn("episode-2026-07-10-01-frontier-ml-roundup", memory_card.read_text(encoding="utf-8"))
            self.assertFalse((root / ".paper-radio/staging").exists())

    def test_applied_run_assesses_pools_enriches_and_shortlists_before_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run_date = "2026-07-10"
            episode_slug = "02_applied_domain_ml_roundup"
            title = "Applied-domain ML roundup"
            episode_type = "applied_domain_ml_roundup"
            full_candidate_path = self.write_applied_candidates(
                root,
                run_date,
                count=20,
                lanes=("bio_medicine", "scientific_discovery"),
            )
            candidate_rows = json.loads(full_candidate_path.read_text())
            paper_ids = [row["paper_id"] for row in candidate_rows]
            outcomes = {
                paper_id: ("advance" if index % 10 < 4 else "hold" if index % 10 == 4 else "drop")
                for index, paper_id in enumerate(paper_ids)
            }
            shortlisted_ids = [paper_ids[0], paper_ids[1], paper_ids[10]]
            selected_ids = shortlisted_ids[:2]
            events: list[str] = []
            pool_holder: dict[str, AppliedPoolSummary] = {}
            full_candidate_path.unlink()
            full_candidate_path.with_suffix(".md").unlink()

            def fake_fetch_candidates(
                actual_root: Path,
                preset,
                *,
                run_date: str,
                candidate_date: str | None,
                announcement_batch,
                page_size: int,
                max_candidates_per_query: int | None,
                request_timeout_seconds: float,
            ):
                self.assertEqual(preset.name, "applied")
                self.assertIsNone(candidate_date)
                self.assertEqual(announcement_batch.listing_date, run_date)
                self.assertEqual(page_size, 20)
                self.assertIsNone(max_candidates_per_query)
                self.assertEqual(request_timeout_seconds, 90.0)
                self.assertEqual(actual_root, root)
                full_candidate_path.write_text(json.dumps(candidate_rows), encoding="utf-8")
                full_candidate_path.with_suffix(".md").write_text(
                    "# candidates\n",
                    encoding="utf-8",
                )
                return CandidatePaths(
                    json_path=full_candidate_path,
                    markdown_path=full_candidate_path.with_suffix(".md"),
                )

            def fake_run_job(manifest_path: Path, job_id: str, agent: str, *, root: Path):
                if job_id.startswith("applied-assessment-"):
                    job = find_job(manifest_path, job_id)
                    plan = AppliedAssessmentPlan(
                        job_id=job_id,
                        output_path=str(job["output_path"]),
                        primary_domain_lane=str(job["domain_lane"]),
                        paper_ids=tuple(str(paper_id) for paper_id in job["paper_ids"]),
                    )
                    events.append(f"assessment:{plan.primary_domain_lane}-0001")
                    self.write_applied_assessment_record(
                        root,
                        full_candidate_path,
                        plan,
                        outcomes=outcomes,
                    )
                    return []
                if job_id == "applied-candidate-shortlist-2026-07-10-arxiv_applied_domain":
                    events.append("applied_shortlist")
                    self.write_applied_shortlist_record(
                        root,
                        pool_holder["summary"],
                        shortlisted_ids,
                    )
                    return []
                if job_id.startswith("review-"):
                    paper_id = job_id.removeprefix("review-")
                    events.append(f"review:{paper_id}")
                    self.write_review_record(root, paper_id)
                    return []
                if job_id == "episode-2026-07-10-02-applied-domain-ml-roundup-selection":
                    events.append("episode_selection")
                    self.write_episode_selection_record(
                        root,
                        run_date,
                        episode_slug,
                        title,
                        episode_type,
                        shortlisted_ids,
                        selected_ids,
                        max_selected=3,
                    )
                    return []
                raise AssertionError(f"unexpected job {job_id}")

            def observed_pool(*args, **kwargs):
                events.append("pool")
                summary = build_applied_candidate_pool(*args, **kwargs)
                pool_holder["summary"] = summary
                return summary

            def observed_enrichment(
                actual_root: Path,
                actual_candidate_path: Path,
                *,
                fresh: bool,
                include_hf: bool,
            ) -> None:
                self.assertEqual(actual_root, root)
                self.assertEqual(actual_candidate_path, pool_holder["summary"].pool_path)
                self.assertEqual(len(json.loads(actual_candidate_path.read_text())), 10)
                self.assertFalse(fresh)
                self.assertTrue(include_hf)
                events.append("enrichment")

            with (
                patch(
                    "paper_radio.episodes.daily.fetch_candidates_for_preset",
                    side_effect=fake_fetch_candidates,
                ),
                patch(
                    "paper_radio.episodes.daily.build_applied_candidate_pool",
                    side_effect=observed_pool,
                ),
                patch(
                    "paper_radio.episodes.daily.enrich_candidate_batch",
                    side_effect=observed_enrichment,
                ),
                patch("paper_radio.episodes.daily.run_job", side_effect=fake_run_job),
                patch("paper_radio.episodes.daily.fetch_paper_source", side_effect=self.fake_fetch_source),
                patch("paper_radio.episodes.daily.write_episode_job_manifests") as plan_episode,
                patch(
                    "paper_radio.episodes.daily.run_episode",
                    side_effect=lambda *_args, **_kwargs: events.append("episode_runner") or [],
                ),
                patch(
                    "paper_radio.episodes.daily.publish_staged_episode",
                    side_effect=self.publish_unvalidated_test_episode,
                ),
            ):
                plan_episode.return_value = EpisodeJobPlan(
                    review_job_ids=[f"review-{paper_id}" for paper_id in selected_ids],
                    source_dossier_job_id="episode-2026-07-10-02-applied-domain-ml-roundup-dossier",
                )

                report = run_daily(
                    root=root,
                    run_date=run_date,
                    listing_date=run_date,
                    page_size=20,
                    request_timeout_seconds=90.0,
                    episode_slug=episode_slug,
                    title=title,
                    episode_type=episode_type,
                    agent="codex",
                    preset_name="applied",
                )

            self.assertEqual(
                events,
                [
                    "assessment:bio_medicine-0001",
                    "assessment:scientific_discovery-0001",
                    "pool",
                    "enrichment",
                    "applied_shortlist",
                    *[f"review:{paper_id}" for paper_id in shortlisted_ids],
                    "episode_selection",
                    "episode_runner",
                ],
            )
            self.assertEqual(report.preset, "applied")
            self.assertEqual(report.candidate_path, full_candidate_path)
            self.assertEqual(
                report.candidate_shortlist_job_id,
                "applied-candidate-shortlist-2026-07-10-arxiv_applied_domain",
            )
            self.assertEqual(report.shortlisted_paper_ids, shortlisted_ids)
            self.assertEqual(
                report.episode_selection_job_id,
                "episode-2026-07-10-02-applied-domain-ml-roundup-selection",
            )
            self.assertEqual(report.selected_paper_ids, selected_ids)
            self.assertEqual(report.fetched_source_paper_ids, shortlisted_ids)
            self.assertEqual(report.applied_pool_path, pool_holder["summary"].pool_path)
            self.assertEqual(report.applied_pool_counts, {"advance": 8, "hold": 2, "drop": 10})
            self.assertEqual(report.applied_assessment_jobs_run, 2)
            self.assertEqual(
                report.applied_assessment_job_ids,
                [
                    "applied-assessment-2026-07-10-arxiv_applied_domain-bio_medicine-0001",
                    "applied-assessment-2026-07-10-arxiv_applied_domain-scientific_discovery-0001",
                ],
            )
            self.assertEqual(
                report.applied_assessment_paths,
                [root / path for path in pool_holder["summary"].assessment_paths],
            )
            self.assertEqual(report.to_dict()["applied_pool_counts"], report.applied_pool_counts)
            dropped_ids = [paper_id for paper_id, outcome in outcomes.items() if outcome == "drop"]
            for paper_id in dropped_ids:
                self.assertFalse((root / "data/papers" / f"{paper_id}.json").exists())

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
                announcement_batch,
                page_size: int,
                max_candidates_per_query: int | None,
                request_timeout_seconds: float,
            ):
                self.assertEqual(preset.name, "frontier")
                self.assertIsNone(candidate_date)
                self.assertEqual(announcement_batch.listing_date, run_date)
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
                patch(
                    "paper_radio.episodes.daily.publish_staged_episode",
                    side_effect=self.publish_unvalidated_test_episode,
                ),
            ):
                plan_episode.return_value = EpisodeJobPlan(
                    review_job_ids=[f"review-{paper_id}" for paper_id in selected_ids],
                    source_dossier_job_id="episode-2026-05-25-01-frontier-ml-roundup-dossier",
                )

                report = run_daily(
                    root=root,
                    run_date=run_date,
                    listing_date=run_date,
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
                patch(
                    "paper_radio.episodes.daily.publish_staged_episode",
                    side_effect=self.publish_unvalidated_test_episode,
                ),
            ):
                plan_episode.return_value = EpisodeJobPlan(
                    review_job_ids=[f"review-{paper_id}" for paper_id in selected_ids],
                    source_dossier_job_id="episode-2026-05-25-02-applied-domain-ml-roundup-dossier",
                )

                report = run_daily(
                    root=root,
                    run_date=run_date,
                    listing_date=run_date,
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

    def test_run_daily_fresh_removes_run_date_candidates_and_runtime_candidate_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = [f"arxiv-2605.000{index:02d}" for index in range(1, 11)]
            self.write_candidates(root, "2026-05-13", paper_ids)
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
                announcement_batch,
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
                patch(
                    "paper_radio.episodes.daily.publish_staged_episode",
                    side_effect=self.publish_unvalidated_test_episode,
                ),
            ):
                plan_episode.return_value = EpisodeJobPlan(
                    review_job_ids=["review-arxiv-2605.00001"],
                    source_dossier_job_id="episode-2026-05-13-01-frontier-ml-roundup-dossier",
                )
                run_daily(
                    root=root,
                    run_date="2026-05-13",
                    listing_date="2026-05-13",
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
                announcement_batch,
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

            def fake_applied_pool(
                root: Path,
                candidate_path: Path,
                run_date: str,
                agent: str,
                fresh: bool,
            ):
                self.assertTrue(fresh)
                candidates = json.loads(candidate_path.read_text(encoding="utf-8"))
                pool_path = root / "data/triage/applied-pools" / run_date / "arxiv_applied_domain.json"
                pool_path.parent.mkdir(parents=True, exist_ok=True)
                pool_path.write_text(json.dumps(candidates), encoding="utf-8")
                return (
                    AppliedPoolSummary(
                        pool_path=pool_path,
                        assessment_paths=("data/triage/applied-assessments/resumed.json",),
                        counts={"advance": 10, "hold": 0, "drop": 0},
                    ),
                    [],
                    0,
                )

            def fake_applied_shortlist(
                root: Path,
                pool,
                episode_type: str,
                agent: str,
                fresh: bool,
                *,
                identity_date: str | None,
            ):
                self.assertEqual(identity_date, "2026-05-13")
                paper_ids = [row["paper_id"] for row in json.loads(pool.pool_path.read_text(encoding="utf-8"))]
                return (
                    "applied-candidate-shortlist-2026-05-13-arxiv_applied_domain",
                    root / "data/triage/shortlists/2026-05-13/arxiv_applied_domain.json",
                    True,
                    paper_ids,
                )

            with (
                patch("paper_radio.episodes.daily.fetch_candidates_for_preset", side_effect=fake_fetch_candidates),
                patch(
                    "paper_radio.episodes.daily._ensure_applied_pool",
                    side_effect=fake_applied_pool,
                ),
                patch(
                    "paper_radio.episodes.daily._ensure_applied_shortlist",
                    side_effect=fake_applied_shortlist,
                ),
                patch("paper_radio.episodes.daily.run_job", side_effect=fake_run_job),
                patch("paper_radio.episodes.daily.fetch_paper_source", side_effect=self.fake_fetch_source),
                patch("paper_radio.episodes.daily.write_episode_job_manifests") as plan_episode,
                patch("paper_radio.episodes.daily.run_episode", return_value=[]),
                patch(
                    "paper_radio.episodes.daily.publish_staged_episode",
                    side_effect=self.publish_unvalidated_test_episode,
                ),
            ):
                plan_episode.return_value = EpisodeJobPlan(
                    review_job_ids=["review-arxiv-2605.00002"],
                    source_dossier_job_id="episode-2026-05-13-02-applied-domain-ml-roundup-dossier",
                )
                run_daily(
                    root=root,
                    run_date="2026-05-13",
                    listing_date="2026-05-13",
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

    def test_runtime_candidate_cleanup_with_missing_caches_is_a_noop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            _remove_runtime_candidate_artifacts(root, ["arxiv-2607.12345"])

            self.assertEqual(list(root.rglob("*")), [])

    def test_runtime_candidate_cleanup_removes_stale_cache_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_id = "arxiv-2607.12345"
            stale_paths = [
                root / "data/papers" / f"{paper_id}.json",
                root / "data/papers" / f"{paper_id}.md",
                root / "data/papers/pdfs" / f"{paper_id}.pdf",
                root / "data/papers/fulltext" / f"{paper_id}.txt",
                root / "data/reviews" / f"{paper_id}.json",
            ]
            for path in stale_paths:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"stale runtime cache\n")
            durable_review = (
                root
                / "episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews"
                / f"{paper_id}.json"
            )
            durable_review.parent.mkdir(parents=True)
            durable_review.write_bytes(b"durable review\n")
            curated_memory = root / "data/memory/curated.md"
            curated_memory.parent.mkdir(parents=True)
            curated_memory.write_bytes(b"curated memory\n")

            _remove_runtime_candidate_artifacts(root, [paper_id])

            self.assertTrue(all(not path.exists() for path in stale_paths))
            self.assertEqual(durable_review.read_bytes(), b"durable review\n")
            self.assertEqual(curated_memory.read_bytes(), b"curated memory\n")

    def test_runtime_candidate_cleanup_second_run_is_a_noop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_id = "arxiv-2607.12345"
            stale_review = root / "data/reviews" / f"{paper_id}.json"
            stale_review.parent.mkdir(parents=True)
            stale_review.write_bytes(b"stale runtime review\n")

            _remove_runtime_candidate_artifacts(root, [paper_id])
            after_first_cleanup = snapshot_tree(root)
            _remove_runtime_candidate_artifacts(root, [paper_id])

            self.assertEqual(snapshot_tree(root), after_first_cleanup)

    def test_runtime_candidate_cleanup_is_anchored_to_opened_owned_directories(
        self,
    ) -> None:
        for owned_name in ("papers", "reviews"):
            with self.subTest(owned_name=owned_name), tempfile.TemporaryDirectory() as tmp:
                container = Path(tmp)
                root = container / "project"
                paper_id = "arxiv-2607.12345"
                owned_directory = root / "data" / owned_name
                runtime_file = owned_directory / f"{paper_id}.json"
                runtime_file.parent.mkdir(parents=True)
                runtime_file.write_bytes(b"runtime cache\n")
                displaced_directory = root / "data" / f"{owned_name}-opened"
                external_directory = container / f"external-{owned_name}"
                external_file = external_directory / runtime_file.name
                external_directory.mkdir()
                external_file.write_bytes(b"external sentinel\n")
                swapped = False
                real_open = os.open
                real_remove_path = daily_module._remove_path

                def swap_owned_directory(
                    owned: Path = owned_directory,
                    displaced: Path = displaced_directory,
                    external: Path = external_directory,
                ) -> None:
                    nonlocal swapped
                    if swapped:
                        return
                    owned.rename(displaced)
                    owned.symlink_to(external, target_is_directory=True)
                    swapped = True

                def open_and_swap(
                    path: str | bytes | os.PathLike[str] | os.PathLike[bytes],
                    flags: int,
                    mode: int = 0o777,
                    *,
                    dir_fd: int | None = None,
                    expected_name: str = owned_name,
                    open_function: Callable[..., int] = real_open,
                ) -> int:
                    descriptor = open_function(path, flags, mode, dir_fd=dir_fd)
                    if path == expected_name and dir_fd is not None:
                        swap_owned_directory()
                    return descriptor

                def remove_path_after_swap(
                    path: Path,
                    expected_path: Path = runtime_file,
                    remove_function: Callable[[Path], None] = real_remove_path,
                ) -> None:
                    if path == expected_path:
                        swap_owned_directory()
                    remove_function(path)

                supported_dir_fd = set(os.supports_dir_fd)
                supported_dir_fd.discard(real_open)
                supported_dir_fd.add(open_and_swap)
                with (
                    patch("os.open", new=open_and_swap),
                    patch("os.supports_dir_fd", supported_dir_fd),
                    patch(
                        "paper_radio.episodes.daily._remove_path",
                        side_effect=remove_path_after_swap,
                    ),
                ):
                    _remove_runtime_candidate_artifacts(root, [paper_id])

                self.assertTrue(swapped)
                self.assertEqual(external_file.read_bytes(), b"external sentinel\n")
                self.assertFalse((displaced_directory / runtime_file.name).exists())

    def test_runtime_candidate_cleanup_fails_closed_without_dirfd_capabilities(
        self,
    ) -> None:
        for unavailable in ("directory flag", "dir_fd functions"):
            with self.subTest(unavailable=unavailable), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                paper_id = "arxiv-2607.12345"
                runtime_file = root / "data/reviews" / f"{paper_id}.json"
                runtime_file.parent.mkdir(parents=True)
                runtime_file.write_bytes(b"runtime review must survive\n")
                capability_patch = (
                    patch.object(daily_module.os, "O_DIRECTORY", None)
                    if unavailable == "directory flag"
                    else patch.object(daily_module.os, "supports_dir_fd", set())
                )

                with (
                    capability_patch,
                    self.assertRaisesRegex(RuntimeError, "descriptor-anchored cleanup"),
                ):
                    _remove_runtime_candidate_artifacts(root, [paper_id])

                self.assertEqual(
                    runtime_file.read_bytes(),
                    b"runtime review must survive\n",
                )

    def test_frontier_run_keeps_enrichment_then_generic_shortlist_order(self):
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
                *,
                identity_date: str | None,
            ) -> None:
                self.assertEqual(identity_date, run_date)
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

    def test_applied_run_stops_before_enrichment_when_assessment_has_no_advance(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = self.write_applied_candidates(root, "2026-07-11", count=10)
            with (
                patch(
                    "paper_radio.episodes.daily._ensure_applied_pool",
                    side_effect=RuntimeError("Applied assessment produced no advance candidates"),
                ),
                patch(
                    "paper_radio.episodes.daily.enrich_candidate_batch",
                    side_effect=AssertionError("must not enrich"),
                ),
                self.assertRaisesRegex(RuntimeError, "no advance candidates"),
            ):
                run_daily(
                    root=root,
                    run_date="2026-07-11",
                    candidate_path=candidate_path,
                    preset_name="applied",
                    skip_enrichment=False,
                )

            self.assertFalse((root / "data/triage/evidence/2026-07-11/arxiv_applied_domain.json").exists())

    def test_applied_run_resumes_valid_assessments_without_rerunning_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = self.write_applied_candidates(root, "2026-07-11", count=10)
            plans = write_applied_assessment_job_manifests(
                root,
                candidate_path,
                run_date="2026-07-11",
            )
            for plan in plans:
                self.write_applied_assessment_record(
                    root,
                    candidate_path,
                    plan,
                    outcome="advance",
                )

            with patch(
                "paper_radio.episodes.daily.run_job",
                side_effect=AssertionError("must resume"),
            ):
                summary, resumed_plans, jobs_run = _ensure_applied_pool(
                    root,
                    candidate_path,
                    "2026-07-11",
                    "codex",
                    fresh=False,
                )

            self.assertEqual(
                [plan.job_id for plan in resumed_plans],
                [plan.job_id for plan in plans],
            )
            self.assertEqual(jobs_run, 0)
            self.assertEqual(
                len(json.loads(summary.pool_path.read_text(encoding="utf-8"))),
                10,
            )

    def test_applied_fresh_run_removes_stale_triage_and_candidate_derived_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stale_candidate_path = self.write_applied_candidates(root, "2026-07-10", count=10)
            stale_paper_id = json.loads(stale_candidate_path.read_text())[0]["paper_id"]
            stale_paths = [
                root / "data/triage/applied-assessments/2026-07-10/arxiv_applied_domain/bio-0001.json",
                root / "data/triage/applied-pools/2026-07-10/arxiv_applied_domain.json",
                root / "data/triage/shortlists/2026-07-10/arxiv_applied_domain.json",
                root / "data/triage/evidence/2026-07-10/arxiv_applied_domain.json",
                root / "data/papers" / f"{stale_paper_id}.json",
                root / "data/reviews" / f"{stale_paper_id}.json",
            ]
            for path in stale_paths:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("{}", encoding="utf-8")
            frontier_shortlist = root / "data/triage/shortlists/2026-07-10/arxiv.json"
            frontier_shortlist.parent.mkdir(parents=True, exist_ok=True)
            frontier_shortlist.write_text("frontier", encoding="utf-8")

            def stop_after_cleanup(*_args, **_kwargs):
                self.assertTrue(all(not path.exists() for path in stale_paths))
                self.assertTrue(frontier_shortlist.exists())
                raise RuntimeError("cleanup observed")

            with (
                patch(
                    "paper_radio.episodes.daily.fetch_candidates_for_preset",
                    side_effect=stop_after_cleanup,
                ),
                self.assertRaisesRegex(RuntimeError, "cleanup observed"),
            ):
                run_daily(
                    root=root,
                    run_date="2026-07-11",
                    listing_date="2026-07-10",
                    preset_name="applied",
                    fresh=True,
                )

    def test_run_daily_rejects_noncanonical_date_before_any_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            protected = root / "episodes/2026-07-11/existing.txt"
            protected.parent.mkdir(parents=True)
            protected.write_text("must survive", encoding="utf-8")

            with (
                patch(
                    "paper_radio.episodes.daily.load_discovery_preset",
                    side_effect=AssertionError("date must fail first"),
                ),
                self.assertRaisesRegex(ValueError, "run_date"),
            ):
                run_daily(root=root, run_date="../2026-07-11", fresh=True)

            self.assertEqual(protected.read_text(encoding="utf-8"), "must survive")

    def test_run_daily_rejects_unsafe_episode_slug_before_deletion(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            protected = root / "episodes/2026-07-11/existing.txt"
            protected.parent.mkdir(parents=True)
            protected.write_text("must survive", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "episode_slug"):
                run_daily(
                    root=root,
                    run_date="2026-07-11",
                    listing_date="2026-07-10",
                    episode_slug="../existing",
                    fresh=True,
                )

            self.assertEqual(protected.read_text(encoding="utf-8"), "must survive")

    def test_applied_cleanup_rejects_redirected_base_and_run_date_directories(self):
        for redirect_level in ("base", "run-date"):
            with self.subTest(redirect_level=redirect_level), tempfile.TemporaryDirectory() as tmp:
                container = Path(tmp)
                root = container / "project"
                external = container / "external"
                (root / "data/triage").mkdir(parents=True)
                external.mkdir()
                victim = external / "arxiv_applied_domain.json"
                victim.write_text("must survive", encoding="utf-8")
                if redirect_level == "base":
                    (root / "data/triage/applied-pools").symlink_to(external, target_is_directory=True)
                else:
                    base = root / "data/triage/applied-pools"
                    base.mkdir()
                    (base / "2026-07-11").symlink_to(external, target_is_directory=True)

                with self.assertRaisesRegex(RuntimeError, "applied cleanup"):
                    _remove_applied_triage_artifacts(root, "2026-07-11", "arxiv_applied_domain")

                self.assertEqual(victim.read_text(encoding="utf-8"), "must survive")

    def test_applied_cleanup_unlinks_leaf_symlink_and_removes_owned_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            container = Path(tmp)
            root = container / "project"
            victim = container / "victim.json"
            victim.write_text("must survive", encoding="utf-8")
            leaf = root / "data/triage/applied-pools/2026-07-11/arxiv_applied_domain.json"
            leaf.parent.mkdir(parents=True)
            leaf.symlink_to(victim)
            owned = root / "data/triage/applied-assessments/2026-07-11/arxiv_applied_domain/one.json"
            owned.parent.mkdir(parents=True)
            owned.write_text("stale", encoding="utf-8")

            _remove_applied_triage_artifacts(root, "2026-07-11", "arxiv_applied_domain")

            self.assertFalse(leaf.is_symlink())
            self.assertFalse(owned.exists())
            self.assertEqual(victim.read_text(encoding="utf-8"), "must survive")

    def test_applied_pool_resume_replaces_invalid_output_shapes(self):
        for invalid_kind in ("invalid-utf8", "directory"):
            with self.subTest(invalid_kind=invalid_kind), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                candidate_path = self.write_applied_candidates(root, "2026-07-11", count=1, lanes=("robotics",))
                plan = write_applied_assessment_job_manifests(root, candidate_path, run_date="2026-07-11")[0]
                output_path = root / plan.output_path
                output_path.parent.mkdir(parents=True)
                if invalid_kind == "invalid-utf8":
                    output_path.write_bytes(b"\xff\xfe")
                else:
                    output_path.mkdir()

                def replace_stale_output(
                    *_args,
                    case_root: Path = root,
                    case_candidate_path: Path = candidate_path,
                    case_plan: AppliedAssessmentPlan = plan,
                    **_kwargs,
                ):
                    self.write_applied_assessment_record(case_root, case_candidate_path, case_plan)

                with patch("paper_radio.episodes.daily.run_job", side_effect=replace_stale_output):
                    summary, _, jobs_run = _ensure_applied_pool(
                        root,
                        candidate_path,
                        "2026-07-11",
                        "codex",
                        fresh=False,
                    )

                self.assertEqual(jobs_run, 1)
                self.assertTrue(output_path.is_file())
                self.assertEqual(summary.counts["advance"], 1)

    def test_applied_fresh_cleanup_never_deletes_outside_owned_artifact_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            container = Path(tmp)
            root = container / "project"
            root.mkdir()
            self.write_candidates(
                root,
                "2026-07-10",
                ["../../../victim"],
                source="arxiv_applied_domain",
            )
            (root / "data/papers").mkdir(parents=True)
            victim = container / "victim.json"
            victim.write_text("must survive", encoding="utf-8")

            with (
                patch(
                    "paper_radio.episodes.daily.fetch_candidates_for_preset",
                    side_effect=RuntimeError("cleanup observed"),
                ),
                self.assertRaisesRegex(RuntimeError, "cleanup observed"),
            ):
                run_daily(
                    root=root,
                    run_date="2026-07-11",
                    listing_date="2026-07-10",
                    preset_name="applied",
                    fresh=True,
                )

            self.assertEqual(victim.read_text(encoding="utf-8"), "must survive")

    def test_custom_applied_batch_rejects_unsafe_paper_id_before_cleanup_or_manifest_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            container = Path(tmp)
            root = container / "project"
            root.mkdir()
            candidate_path = self.write_candidates(
                root,
                "2026-07-11",
                ["../../../escaped-paper"],
                source="custom_applied",
            )
            protected = root / "episodes/2026-07-11/unrelated_episode/existing.txt"
            protected.parent.mkdir(parents=True)
            protected.write_text("must survive", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "paper_id"):
                run_daily(
                    root=root,
                    run_date="2026-07-11",
                    candidate_path=candidate_path,
                    preset_name="applied",
                    fresh=True,
                )

            self.assertEqual(protected.read_text(encoding="utf-8"), "must survive")
            self.assertFalse((root / "agent_jobs/manifests/applied-candidate-assessment.jsonl").exists())
            self.assertFalse((container / "escaped-paper.json").exists())

    def test_candidate_cleanup_unlinks_external_leaf_symlink_before_staging(self):
        with tempfile.TemporaryDirectory() as tmp:
            container = Path(tmp)
            root = container / "project"
            root.mkdir()
            paper_id = "arxiv-2607.12345"
            candidate_path = self.write_candidates(root, "2026-07-11", [paper_id])
            victim = container / "victim.json"
            victim.write_text("must survive", encoding="utf-8")
            artifact_path = root / "data/papers" / f"{paper_id}.json"
            artifact_path.parent.mkdir(parents=True)
            artifact_path.symlink_to(victim)

            _remove_runtime_candidate_artifacts(root, [paper_id])

            self.assertFalse(artifact_path.is_symlink())
            self.assertEqual(victim.read_text(encoding="utf-8"), "must survive")
            staged_ids = _stage_shortlisted_candidates_for_review(
                root,
                candidate_path,
                [paper_id],
            )
            self.assertEqual(staged_ids, [paper_id])
            self.assertTrue(artifact_path.is_file())
            self.assertFalse(artifact_path.is_symlink())
            self.assertEqual(victim.read_text(encoding="utf-8"), "must survive")

    def test_candidate_cleanup_fails_closed_when_owned_base_resolves_outside_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            container = Path(tmp)
            root = container / "project"
            (root / "data").mkdir(parents=True)
            external_papers = container / "external-papers"
            external_papers.mkdir()
            paper_id = "arxiv-2607.12345"
            victim = external_papers / f"{paper_id}.json"
            victim.write_text("must survive", encoding="utf-8")
            (root / "data/papers").symlink_to(external_papers, target_is_directory=True)

            with self.assertRaisesRegex(RuntimeError, "owned artifact directory"):
                _remove_runtime_candidate_artifacts(root, [paper_id])

            self.assertEqual(victim.read_text(encoding="utf-8"), "must survive")

    def test_candidate_cleanup_rejects_owned_base_symlink_redirected_inside_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            redirected_papers = root / "unrelated-papers"
            redirected_papers.mkdir(parents=True)
            paper_id = "arxiv-2607.12345"
            victim = redirected_papers / f"{paper_id}.json"
            victim.write_text("must survive", encoding="utf-8")
            (root / "data").mkdir()
            (root / "data/papers").symlink_to(
                redirected_papers,
                target_is_directory=True,
            )

            with self.assertRaisesRegex(RuntimeError, "owned artifact directory"):
                _remove_runtime_candidate_artifacts(root, [paper_id])

            self.assertEqual(victim.read_text(encoding="utf-8"), "must survive")

    def test_candidate_cleanup_rejects_symlinked_owned_base_ancestor(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            redirected_data = root / "unrelated-data"
            redirected_papers = redirected_data / "papers"
            redirected_papers.mkdir(parents=True)
            paper_id = "arxiv-2607.12345"
            victim = redirected_papers / f"{paper_id}.json"
            victim.write_text("must survive", encoding="utf-8")
            (root / "data").symlink_to(
                redirected_data,
                target_is_directory=True,
            )

            with self.assertRaisesRegex(RuntimeError, "owned artifact directory"):
                _remove_runtime_candidate_artifacts(root, [paper_id])

            self.assertEqual(victim.read_text(encoding="utf-8"), "must survive")

    def test_applied_fresh_custom_batch_cleans_only_its_artifact_namespace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            canonical_path = self.write_applied_candidates(root, "2026-07-11", count=10)
            custom_path = root / "data/candidates/2026-07-11/custom_applied.json"
            custom_rows = json.loads(canonical_path.read_text(encoding="utf-8"))
            for index, row in enumerate(custom_rows):
                row["paper_id"] = f"arxiv-2607.9{index:04d}"
                row["source_id"] = f"2607.9{index:04d}"
                row["trusted_orgs"] = ["Stale Lab"]
                row["affiliation_source"] = "stale"
            custom_path.write_text(json.dumps(custom_rows), encoding="utf-8")

            canonical_id = json.loads(canonical_path.read_text())[0]["paper_id"]
            custom_id = custom_rows[0]["paper_id"]
            canonical_paths = [
                canonical_path,
                root / "data/triage/applied-pools/2026-07-11/arxiv_applied_domain.json",
                root / "data/triage/applied-assessments/2026-07-11/arxiv_applied_domain/bio-0001.json",
                root / "data/triage/shortlists/2026-07-11/arxiv_applied_domain.json",
                root / "data/triage/evidence/2026-07-11/arxiv_applied_domain.json",
                root / "data/papers" / f"{canonical_id}.json",
            ]
            custom_paths = [
                root / "data/triage/applied-pools/2026-07-11/custom_applied.json",
                root / "data/triage/applied-assessments/2026-07-11/custom_applied/bio-0001.json",
                root / "data/triage/shortlists/2026-07-11/custom_applied.json",
                root / "data/triage/evidence/2026-07-11/custom_applied.json",
                root / "data/papers" / f"{custom_id}.json",
            ]
            for path in [*canonical_paths[1:], *custom_paths]:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("stale", encoding="utf-8")

            def stop_after_cleanup(*_args, **_kwargs):
                self.assertTrue(all(path.exists() for path in canonical_paths))
                self.assertTrue(all(not path.exists() for path in custom_paths))
                self.assertTrue(custom_path.exists())
                self.assertEqual(
                    json.loads(custom_path.read_text())[0]["trusted_orgs"],
                    ["Stale Lab"],
                )
                raise RuntimeError("custom cleanup observed")

            with (
                patch(
                    "paper_radio.episodes.daily.fetch_candidates_for_preset",
                    side_effect=AssertionError("explicit batch must not fetch"),
                ),
                patch(
                    "paper_radio.episodes.daily._ensure_applied_pool",
                    side_effect=stop_after_cleanup,
                ),
                self.assertRaisesRegex(RuntimeError, "custom cleanup observed"),
            ):
                run_daily(
                    root=root,
                    run_date="2026-07-11",
                    candidate_path=custom_path,
                    preset_name="applied",
                    fresh=True,
                )

    def test_applied_custom_batch_rejects_unsafe_stem_before_deleting_state(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source_path = self.write_applied_candidates(root, "2026-07-11", count=10)
            unsafe_path = source_path.with_name("...json")
            unsafe_path.write_bytes(source_path.read_bytes())
            unsafe_bytes = unsafe_path.read_bytes()
            unsafe_paper_id = json.loads(unsafe_path.read_text())[0]["paper_id"]
            protected_paths = [
                root / "episodes/2026-07-11/02_applied_domain_ml_roundup/existing.txt",
                root / "data/triage/applied-assessments/2026-07-10/arxiv_applied_domain/existing.json",
                root / "data/triage/applied-pools/2026-07-11/arxiv_applied_domain.json",
                root / "data/triage/shortlists/2026-07-11/sibling.json",
                root / "data/papers" / f"{unsafe_paper_id}.json",
            ]
            for path in protected_paths:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("must survive", encoding="utf-8")

            with (
                patch(
                    "paper_radio.episodes.daily._ensure_applied_pool",
                    side_effect=AssertionError("unsafe namespace must stop before planning"),
                ),
                self.assertRaisesRegex(ValueError, "applied artifact namespace"),
            ):
                run_daily(
                    root=root,
                    run_date="2026-07-11",
                    candidate_path=unsafe_path,
                    preset_name="applied",
                    fresh=True,
                )

            self.assertTrue(all(path.read_text(encoding="utf-8") == "must survive" for path in protected_paths))
            self.assertEqual(unsafe_path.read_bytes(), unsafe_bytes)

    def test_applied_run_never_enriches_or_stages_dropped_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            full_path = self.write_applied_candidates(root, "2026-07-11", count=10)
            pool_path = root / "data/triage/applied-pools/2026-07-11/arxiv_applied_domain.json"
            pool_path.parent.mkdir(parents=True)
            retained = json.loads(full_path.read_text(encoding="utf-8"))[:3]
            pool_path.write_text(json.dumps(retained), encoding="utf-8")
            summary = AppliedPoolSummary(
                pool_path=pool_path,
                assessment_paths=("data/triage/applied-assessments/2026-07-11/arxiv_applied_domain/bio-0001.json",),
                counts={"advance": 2, "hold": 1, "drop": 7},
            )
            retained_ids = [row["paper_id"] for row in retained]
            events: list[str] = []

            def inspect_enrichment(_root, actual_path, **_kwargs):
                self.assertEqual(actual_path, pool_path)
                self.assertEqual(
                    [row["paper_id"] for row in json.loads(actual_path.read_text())],
                    retained_ids,
                )
                events.append("enrichment")

            def inspect_staging(_root, actual_path, paper_ids, **_kwargs):
                self.assertEqual(actual_path, pool_path)
                self.assertEqual(paper_ids, retained_ids[:2])
                self.assertEqual(
                    [row["paper_id"] for row in json.loads(actual_path.read_text())],
                    retained_ids,
                )
                events.append("staging")
                raise RuntimeError("pool-only staging observed")

            with (
                patch(
                    "paper_radio.episodes.daily._ensure_applied_pool",
                    return_value=(summary, [], 0),
                ),
                patch(
                    "paper_radio.episodes.daily.enrich_candidate_batch",
                    side_effect=inspect_enrichment,
                ),
                patch(
                    "paper_radio.episodes.daily._ensure_applied_shortlist",
                    return_value=("applied-shortlist", root / "shortlist.json", True, retained_ids[:2]),
                ),
                patch(
                    "paper_radio.episodes.daily._stage_shortlisted_candidates_for_review",
                    side_effect=inspect_staging,
                ),
                self.assertRaisesRegex(RuntimeError, "pool-only staging observed"),
            ):
                run_daily(
                    root=root,
                    run_date="2026-07-11",
                    candidate_path=full_path,
                    preset_name="applied",
                )
            self.assertEqual(events, ["enrichment", "staging"])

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
                    listing_date="2026-05-25",
                    page_size=10,
                    episode_slug="01_frontier_ml_roundup",
                    title="Daily frontier ML",
                    episode_type="frontier_ml_roundup",
                    agent="codex",
                )


class EditorialBaselineResetTest(unittest.TestCase):
    def _write_reset_fixture(self, root: Path) -> None:
        episode = root / "episodes/2026-05-21/01_frontier_ml_roundup"
        episode.mkdir(parents=True)
        (episode / "manifest.json").write_text('{"episode_id":"old"}\n', encoding="utf-8")
        card = root / "data/memory/cards/red-flag/old.md"
        card.parent.mkdir(parents=True)
        card.write_text("old card\n", encoding="utf-8")
        vocab = root / "data/memory/vocab.json"
        vocab.write_text('{"version":1}\n', encoding="utf-8")
        for relative in (
            "data/series/episode_angles.jsonl",
            "data/editorial/paper_decisions.jsonl",
            "data/editorial/episode_reviews.jsonl",
            "data/editorial/research_ideas.jsonl",
            "data/editorial/future_overlay.jsonl",
        ):
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('{"historical":true}\n', encoding="utf-8")
        for relative in (
            "agent_jobs/manifests/reviews.jsonl",
            "data/candidates/2026-05-21/arxiv.json",
            "data/papers/records/old.json",
            "data/reviews/old.json",
            "data/triage/old.json",
            "logs/agent-runs/old/usage.jsonl",
        ):
            path = root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("runtime\n", encoding="utf-8")
        keep = root / "docs/keep.md"
        keep.parent.mkdir(parents=True)
        keep.write_text("keep\n", encoding="utf-8")
        raw_pdf = root / "data/raw/pdfs/keep.pdf"
        raw_pdf.parent.mkdir(parents=True)
        raw_pdf.write_bytes(b"keep raw")

    def test_preview_is_immutable_sorted_and_lists_exact_owned_mutations(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_reset_fixture(root)

            preview = preview_editorial_baseline_reset(root)

            self.assertEqual(
                preview.tracked_paths,
                tuple(
                    sorted(
                        (
                            "data/editorial/episode_reviews.jsonl",
                            "data/editorial/future_overlay.jsonl",
                            "data/editorial/paper_decisions.jsonl",
                            "data/editorial/research_ideas.jsonl",
                            "data/memory/cards/red-flag/old.md",
                            "data/series/episode_angles.jsonl",
                            "episodes/2026-05-21/01_frontier_ml_roundup",
                        )
                    )
                ),
            )
            self.assertEqual(
                preview.ignored_paths,
                tuple(
                    sorted(
                        (
                            "agent_jobs/manifests",
                            "data/candidates",
                            "data/papers",
                            "data/reviews",
                            "data/triage",
                            "logs",
                        )
                    )
                ),
            )
            self.assertEqual(preview.retained_paths, ("data/memory/vocab.json",))
            self.assertRegex(preview.confirmation, r"^[0-9a-f]{64}$")
            with self.assertRaises(FrozenInstanceError):
                preview.confirmation = "0" * 64  # type: ignore[misc]

    def test_confirmed_reset_preserves_unowned_files_and_second_reset_is_noop(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_reset_fixture(root)
            preview = preview_editorial_baseline_reset(root)

            with self.assertRaisesRegex(ResetError, "confirmation"):
                reset_editorial_baseline(root)
            with self.assertRaisesRegex(ResetError, "confirmation"):
                reset_editorial_baseline(root, confirmation="0" * 64)

            result = reset_editorial_baseline(root, confirmation=preview.confirmation)

            self.assertEqual(result.deleted, tuple(sorted((*preview.tracked_paths, *preview.ignored_paths))))
            self.assertEqual(result.already_absent, ())
            self.assertEqual(result.retained, ("data/memory/vocab.json",))
            self.assertTrue((root / "data/memory/vocab.json").is_file())
            self.assertEqual((root / "docs/keep.md").read_text(encoding="utf-8"), "keep\n")
            self.assertEqual((root / "data/raw/pdfs/keep.pdf").read_bytes(), b"keep raw")
            self.assertFalse((root / "episodes/2026-05-21/01_frontier_ml_roundup").exists())
            self.assertFalse((root / "data/memory/cards/red-flag/old.md").exists())
            for relative in (
                "data/series/episode_angles.jsonl",
                "data/editorial/paper_decisions.jsonl",
                "data/editorial/episode_reviews.jsonl",
                "data/editorial/research_ideas.jsonl",
                "data/editorial/future_overlay.jsonl",
            ):
                self.assertEqual((root / relative).read_bytes(), b"")
            quarantine_root = root / ".paper-radio/reset-quarantine"
            quarantine_directories = tuple(quarantine_root.iterdir())
            self.assertEqual(len(quarantine_directories), 1)
            self.assertTrue(quarantine_directories[0].is_dir())
            self.assertEqual(tuple(quarantine_directories[0].iterdir()), ())

            second_preview = preview_editorial_baseline_reset(root)
            second = reset_editorial_baseline(root, confirmation=second_preview.confirmation)

            self.assertEqual(second_preview.tracked_paths, ())
            self.assertEqual(second_preview.ignored_paths, ())
            self.assertEqual(second.deleted, ())
            self.assertIn("data/reviews", second.already_absent)
            self.assertEqual(second.retained, ("data/memory/vocab.json",))
            self.assertEqual(tuple(quarantine_root.iterdir()), quarantine_directories)

    def test_stale_reset_token_fails_before_any_mutation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_reset_fixture(root)
            preview = preview_editorial_baseline_reset(root)
            new_episode = root / "episodes/2026-05-22/01_frontier_ml_roundup"
            new_episode.mkdir(parents=True)
            (new_episode / "manifest.json").write_text("{}\n", encoding="utf-8")

            with self.assertRaisesRegex(ResetError, "stale|confirmation"):
                reset_editorial_baseline(root, confirmation=preview.confirmation)

            self.assertTrue((root / "episodes/2026-05-21/01_frontier_ml_roundup").is_dir())
            self.assertTrue(new_episode.is_dir())
            self.assertTrue((root / "data/reviews/old.json").is_file())

    def test_symlinked_owned_namespace_or_ancestor_fails_before_mutation(self) -> None:
        for case in ("namespace", "ancestor"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp) / "project"
                outside = Path(tmp) / "outside"
                root.mkdir()
                outside.mkdir()
                self._write_reset_fixture(root)
                if case == "namespace":
                    shutil.rmtree(root / "data/reviews")
                    (root / "data/reviews").symlink_to(outside, target_is_directory=True)
                else:
                    shutil.rmtree(root / "data/memory")
                    (outside / "cards").mkdir()
                    (outside / "cards/old.md").write_text("outside\n", encoding="utf-8")
                    (root / "data/memory").symlink_to(outside, target_is_directory=True)

                with self.assertRaisesRegex(ResetError, "symlink"):
                    preview_editorial_baseline_reset(root)

                self.assertTrue((root / "episodes/2026-05-21/01_frontier_ml_roundup").is_dir())
                self.assertTrue((root / "docs/keep.md").is_file())

    def test_tracked_jsonl_rename_swap_cannot_truncate_unapproved_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "data/series/episode_angles.jsonl"
            target.parent.mkdir(parents=True)
            approved_bytes = b'{"episode_id":"approved-history"}\n'
            target.write_bytes(approved_bytes)
            sentinel = root / "docs/unowned-sentinel.jsonl"
            sentinel.parent.mkdir(parents=True)
            sentinel_bytes = b'{"must":"survive"}\n'
            sentinel.write_bytes(sentinel_bytes)
            displaced = target.with_name("approved-history.jsonl")
            preview = preview_editorial_baseline_reset(root)
            original_clear = reset_module._clear_file

            def swap_name_then_clear(*args: object, **kwargs: object) -> None:
                target.rename(displaced)
                sentinel.rename(target)
                original_clear(*args, **kwargs)  # type: ignore[arg-type]

            with (
                patch.object(reset_module, "_clear_file", side_effect=swap_name_then_clear),
                self.assertRaisesRegex(ResetError, "identity|approved|changed"),
            ):
                reset_editorial_baseline(root, confirmation=preview.confirmation)

            self.assertEqual(target.read_bytes(), sentinel_bytes)
            self.assertEqual(displaced.read_bytes(), approved_bytes)

    def test_memory_card_rename_swap_cannot_delete_unapproved_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "data/memory/cards/topic/approved.md"
            target.parent.mkdir(parents=True)
            approved_bytes = b"approved card\n"
            target.write_bytes(approved_bytes)
            sentinel = root / "docs/unowned-sentinel.md"
            sentinel.parent.mkdir(parents=True)
            sentinel_bytes = b"must survive\n"
            sentinel.write_bytes(sentinel_bytes)
            displaced = target.with_name("approved-displaced.md")
            preview = preview_editorial_baseline_reset(root)
            original_remove = reset_module._remove_file

            def swap_name_then_remove(*args: object, **kwargs: object) -> None:
                target.rename(displaced)
                sentinel.rename(target)
                original_remove(*args, **kwargs)  # type: ignore[arg-type]

            with (
                patch.object(reset_module, "_remove_file", side_effect=swap_name_then_remove),
                self.assertRaisesRegex(ResetError, "identity|approved|changed"),
            ):
                reset_editorial_baseline(root, confirmation=preview.confirmation)

            self.assertEqual(target.read_bytes(), sentinel_bytes)
            self.assertEqual(displaced.read_bytes(), approved_bytes)

    def test_runtime_directory_rename_swap_cannot_delete_unapproved_tree(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "data/reviews"
            target.mkdir(parents=True)
            (target / "approved.json").write_bytes(b"approved review\n")
            sentinel = root / "docs/unowned-sentinel-tree"
            sentinel.mkdir(parents=True)
            sentinel_file = sentinel / "must-survive.txt"
            sentinel_bytes = b"must survive\n"
            sentinel_file.write_bytes(sentinel_bytes)
            displaced = target.with_name("reviews-approved-displaced")
            preview = preview_editorial_baseline_reset(root)
            original_remove = reset_module._remove_directory

            def swap_name_then_remove(*args: object, **kwargs: object) -> None:
                target.rename(displaced)
                sentinel.rename(target)
                original_remove(*args, **kwargs)  # type: ignore[arg-type]

            with (
                patch.object(reset_module, "_remove_directory", side_effect=swap_name_then_remove),
                self.assertRaisesRegex(ResetError, "identity|approved|changed"),
            ):
                reset_editorial_baseline(root, confirmation=preview.confirmation)

            self.assertEqual((target / "must-survive.txt").read_bytes(), sentinel_bytes)
            self.assertEqual((displaced / "approved.json").read_bytes(), b"approved review\n")

    def test_top_level_file_swap_at_unlink_boundary_preserves_unapproved_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "data/memory/cards/topic/approved.md"
            target.parent.mkdir(parents=True)
            target.write_bytes(b"approved card\n")
            sentinel = root / "docs/unowned-sentinel.md"
            sentinel.parent.mkdir(parents=True)
            sentinel_bytes = b"must survive\n"
            sentinel.write_bytes(sentinel_bytes)
            displaced = root / "docs/approved-displaced.md"
            preview = preview_editorial_baseline_reset(root)
            original_unlink = os.unlink
            attack_complete = False

            def swap_then_unlink(path: str, *, dir_fd: int | None = None) -> None:
                nonlocal attack_complete
                if not attack_complete:
                    attack_complete = True
                    if target.exists():
                        target.rename(displaced)
                    sentinel.rename(target)
                original_unlink(path, dir_fd=dir_fd)

            with (
                patch.object(reset_module.os, "unlink", side_effect=swap_then_unlink),
                self.assertRaisesRegex(ResetError, "identity|approved|changed"),
            ):
                reset_editorial_baseline(root, confirmation=preview.confirmation)

            self.assertTrue(attack_complete)
            self.assertEqual(target.read_bytes(), sentinel_bytes)

    def test_recursive_file_swap_at_unlink_boundary_preserves_unapproved_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "data/reviews/nested/approved.json"
            target.parent.mkdir(parents=True)
            target.write_bytes(b"approved review\n")
            sentinel = root / "docs/unowned-sentinel.json"
            sentinel.parent.mkdir(parents=True)
            sentinel_bytes = b"must survive\n"
            sentinel.write_bytes(sentinel_bytes)
            displaced = root / "docs/approved-displaced.json"
            preview = preview_editorial_baseline_reset(root)
            original_unlink = os.unlink
            attack_complete = False

            def swap_then_unlink(path: str, *, dir_fd: int | None = None) -> None:
                nonlocal attack_complete
                if not attack_complete:
                    attack_complete = True
                    if target.exists():
                        target.rename(displaced)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    sentinel.rename(target)
                original_unlink(path, dir_fd=dir_fd)

            with (
                patch.object(reset_module.os, "unlink", side_effect=swap_then_unlink),
                self.assertRaisesRegex(ResetError, "identity|approved|changed"),
            ):
                reset_editorial_baseline(root, confirmation=preview.confirmation)

            self.assertTrue(attack_complete)
            self.assertEqual(target.read_bytes(), sentinel_bytes)

    def test_directory_swap_at_rmdir_boundary_preserves_unapproved_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "data/reviews/nested"
            target.mkdir(parents=True)
            sentinel = root / "docs/unowned-sentinel-directory"
            sentinel.mkdir(parents=True)
            displaced = root / "docs/approved-displaced-directory"
            preview = preview_editorial_baseline_reset(root)
            original_rmdir = os.rmdir
            attack_complete = False

            def swap_then_rmdir(path: str, *, dir_fd: int | None = None) -> None:
                nonlocal attack_complete
                if not attack_complete:
                    attack_complete = True
                    if target.exists():
                        target.rename(displaced)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    sentinel.rename(target)
                original_rmdir(path, dir_fd=dir_fd)

            with (
                patch.object(reset_module.os, "rmdir", side_effect=swap_then_rmdir),
                self.assertRaisesRegex(ResetError, "identity|approved|changed"),
            ):
                reset_editorial_baseline(root, confirmation=preview.confirmation)

            self.assertTrue(attack_complete)
            self.assertTrue(target.is_dir())

    def test_wrong_inode_moved_to_quarantine_is_restored_before_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "data/memory/cards/topic/approved.md"
            target.parent.mkdir(parents=True)
            approved_bytes = b"approved card\n"
            target.write_bytes(approved_bytes)
            sentinel = root / "docs/unowned-sentinel.md"
            sentinel.parent.mkdir(parents=True)
            sentinel_bytes = b"must survive\n"
            sentinel.write_bytes(sentinel_bytes)
            displaced = root / "docs/approved-displaced.md"
            preview = preview_editorial_baseline_reset(root)
            original_rename = os.rename
            attack_complete = False

            def swap_then_rename(
                source: str,
                destination: str,
                *,
                src_dir_fd: int | None = None,
                dst_dir_fd: int | None = None,
            ) -> None:
                nonlocal attack_complete
                if not attack_complete and src_dir_fd is not None and dst_dir_fd is not None:
                    attack_complete = True
                    original_rename(target, displaced)
                    original_rename(sentinel, target)
                original_rename(
                    source,
                    destination,
                    src_dir_fd=src_dir_fd,
                    dst_dir_fd=dst_dir_fd,
                )

            with (
                patch.object(reset_module.os, "rename", side_effect=swap_then_rename),
                self.assertRaisesRegex(ResetError, "identity|approved|changed"),
            ):
                reset_editorial_baseline(root, confirmation=preview.confirmation)

            self.assertTrue(attack_complete)
            self.assertEqual(target.read_bytes(), sentinel_bytes)
            self.assertEqual(displaced.read_bytes(), approved_bytes)

    def test_atomic_restore_never_overwrites_recreated_destination(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "data/memory/cards/topic/approved.md"
            target.parent.mkdir(parents=True)
            approved_bytes = b"approved card\n"
            target.write_bytes(approved_bytes)
            wrong = root / "docs/unowned-wrong-inode.md"
            wrong.parent.mkdir(parents=True)
            wrong_bytes = b"wrong inode must survive\n"
            wrong.write_bytes(wrong_bytes)
            displaced = root / "docs/approved-displaced.md"
            recreated_bytes = b"recreated destination must survive\n"
            preview = preview_editorial_baseline_reset(root)
            original_rename = os.rename
            native_no_replace = getattr(reset_module, "_native_rename_no_replace", None)
            moved_wrong_inode = False
            restore_boundary_reached = False

            def swap_then_rename(
                source: str,
                destination: str,
                *,
                src_dir_fd: int | None = None,
                dst_dir_fd: int | None = None,
            ) -> None:
                nonlocal moved_wrong_inode
                if not moved_wrong_inode and src_dir_fd is not None and dst_dir_fd is not None:
                    moved_wrong_inode = True
                    original_rename(target, displaced)
                    original_rename(wrong, target)
                original_rename(
                    source,
                    destination,
                    src_dir_fd=src_dir_fd,
                    dst_dir_fd=dst_dir_fd,
                )

            def recreate_at_restore_boundary(*args: object, **kwargs: object) -> None:
                nonlocal restore_boundary_reached
                restore_boundary_reached = True
                target.write_bytes(recreated_bytes)
                if native_no_replace is None:
                    raise AssertionError("atomic no-replace primitive is missing")
                native_no_replace(*args, **kwargs)

            with (
                patch.object(reset_module.os, "rename", side_effect=swap_then_rename),
                patch.object(
                    reset_module,
                    "_native_rename_no_replace",
                    side_effect=recreate_at_restore_boundary,
                    create=True,
                ),
                self.assertRaisesRegex(ResetError, "restore|changed|replacing"),
            ):
                reset_editorial_baseline(root, confirmation=preview.confirmation)

            self.assertTrue(moved_wrong_inode)
            self.assertTrue(restore_boundary_reached)
            self.assertEqual(target.read_bytes(), recreated_bytes)
            self.assertEqual(displaced.read_bytes(), approved_bytes)
            quarantined_entries = tuple(
                (root / ".paper-radio/reset-quarantine").glob("*/entry-*")
            )
            self.assertEqual(len(quarantined_entries), 1)
            self.assertEqual(quarantined_entries[0].read_bytes(), wrong_bytes)

    def test_empty_quarantine_directory_is_never_removed_by_name(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "data/memory/cards/topic/approved.md"
            target.parent.mkdir(parents=True)
            target.write_bytes(b"approved card\n")
            sentinel = root / "docs/unowned-empty-directory"
            sentinel.mkdir(parents=True)
            displaced = root / "docs/approved-quarantine-displaced"
            preview = preview_editorial_baseline_reset(root)
            original_rmdir = os.rmdir
            cleanup_boundary_reached = False

            def substitute_then_rmdir(path: str, *, dir_fd: int | None = None) -> None:
                nonlocal cleanup_boundary_reached
                cleanup_boundary_reached = True
                quarantine = root / path
                quarantine.rename(displaced)
                sentinel.rename(quarantine)
                original_rmdir(path, dir_fd=dir_fd)

            with patch.object(reset_module.os, "rmdir", side_effect=substitute_then_rmdir):
                reset_editorial_baseline(root, confirmation=preview.confirmation)

            self.assertFalse(cleanup_boundary_reached)
            self.assertTrue(sentinel.is_dir())
            quarantine_directories = tuple(
                (root / ".paper-radio/reset-quarantine").iterdir()
            )
            self.assertEqual(len(quarantine_directories), 1)
            self.assertEqual(tuple(quarantine_directories[0].iterdir()), ())


if __name__ == "__main__":
    unittest.main()
