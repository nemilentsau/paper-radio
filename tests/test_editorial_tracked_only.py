import json
import shutil
import tempfile
import unittest
from pathlib import Path
from typing import Any

import paper_radio.editorial.index as editorial_index
from paper_radio.discovery.announcement_batches import resolve_announcement_batch
from paper_radio.editorial.index import build_editorial_index
from paper_radio.episodes.audit_capsule import finalize_audit_capsule
from tests.test_audit_capsule import AuditCapsuleFixture


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def _finalize_episode(
    root: Path,
    *,
    listing_date: str,
    slug: str,
    reviewed_ids: list[str],
    selected_count: int,
    shared_score: float,
) -> Path:
    fixture = AuditCapsuleFixture(root, reviewed_ids, selected_count=selected_count)
    default_episode = fixture.episode
    episode = root / "episodes" / listing_date / slug
    if episode != default_episode:
        episode.mkdir(parents=True, exist_ok=True)
        fixture.selection_path.replace(episode / "episode_selection.json")
        try:
            default_episode.rmdir()
        except OSError:
            pass
        fixture.episode = episode
        fixture.selection_path = episode / "episode_selection.json"

    batch = resolve_announcement_batch(root / "config" / "arxiv_announcement_schedule.yaml", listing_date)
    universe = fixture.universe()
    universe.update(
        {
            "listing_date": batch.listing_date,
            "submitted_at_start": batch.submitted_at_start,
            "submitted_at_end": batch.submitted_at_end,
            "schedule_kind": batch.schedule_kind,
            "timezone": batch.timezone,
        }
    )
    fixture.write_universe(universe)

    shared_id = "arxiv-2607.00001"
    if shared_id in reviewed_ids:
        review_path = root / "data" / "reviews" / f"{shared_id}.json"
        review = json.loads(review_path.read_text(encoding="utf-8"))
        review["research_score"] = shared_score
        review["verdict"] = f"Shared-paper verdict from {listing_date}/{slug}."
        _write_json(review_path, review)

    fixture.stage()
    fixture.write_downstream()
    usage_summary, usage_path = fixture.usage()
    finalize_audit_capsule(root, episode.relative_to(root), usage_summary, usage_path, "codex")
    return episode


class EditorialTrackedOnlyIndexTest(unittest.TestCase):
    def test_index_aggregates_all_reviews_and_latest_snapshot_without_runtime_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shared = "arxiv-2607.00001"
            older_only = "arxiv-2607.00002"
            newer_only = "arxiv-2607.00003"
            older = _finalize_episode(
                root,
                listing_date="2026-07-09",
                slug="01_frontier_ml_roundup",
                reviewed_ids=[shared, older_only],
                selected_count=2,
                shared_score=4.0,
            )
            shutil.rmtree(root / "logs", ignore_errors=True)
            newer = _finalize_episode(
                root,
                listing_date="2026-07-10",
                slug="02_applied_domain_ml_roundup",
                reviewed_ids=[newer_only, shared],
                selected_count=1,
                shared_score=9.0,
            )
            for runtime_path in (
                root / "agent_jobs",
                root / "data" / "papers",
                root / "data" / "reviews",
                root / "logs",
            ):
                shutil.rmtree(runtime_path, ignore_errors=True)
            for episode in (older, newer):
                for transient_name in (
                    "episode_selection.json",
                    "script.json",
                    "memory_card_selection.json",
                    "memory_update.json",
                ):
                    (episode / transient_name).unlink(missing_ok=True)

            index = build_editorial_index(root)

            self.assertEqual(index["counts"]["episodes"], 2)
            self.assertEqual(index["counts"]["papers"], 3)
            self.assertEqual(
                index["episodes"][0]["paper_ids"],
                [shared, older_only],
            )
            self.assertEqual(index["episodes"][0]["reviewed_paper_count"], 2)
            self.assertEqual(index["episodes"][1]["reviewed_paper_count"], 2)
            self.assertEqual(index["episodes"][1]["paper_count"], 1)
            self.assertEqual(index["episodes"][1]["usage"]["call_count"], 7)
            self.assertEqual(
                [row["episode_decision"]["status"] for row in index["episodes"][1]["reviewed_papers"]],
                ["selected", "rejected"],
            )
            self.assertEqual(
                index["episodes"][1]["capsule"]["reviewed_papers_path"],
                "episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviewed_papers.json",
            )

            paper_by_id: dict[str, dict[str, Any]] = {
                str(paper["paper_id"]): paper for paper in index["papers"]
            }
            shared_row = paper_by_id[shared]
            self.assertEqual(shared_row["review"]["research_score"], 9.0)
            self.assertTrue(shared_row["selected"])
            self.assertEqual(
                [snapshot["episode_path"] for snapshot in shared_row["review_snapshots"]],
                [
                    "episodes/2026-07-10/02_applied_domain_ml_roundup",
                    "episodes/2026-07-09/01_frontier_ml_roundup",
                ],
            )
            self.assertEqual(
                [snapshot["episode_decision"]["status"] for snapshot in shared_row["review_snapshots"]],
                ["rejected", "selected"],
            )
            self.assertEqual(
                shared_row["episode_usage"],
                ["episodes/2026-07-09/01_frontier_ml_roundup"],
            )
            self.assertEqual(
                shared_row["paths"]["review_json"],
                "episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.00001.json",
            )

    def test_latest_snapshot_tie_is_broken_by_episode_path(self) -> None:
        chooser = getattr(editorial_index, "_latest_review_snapshot", None)
        self.assertIsNotNone(chooser)
        assert chooser is not None
        snapshots = [
            {
                "episode_path": "episodes/2026-07-10/01_frontier_ml_roundup",
                "listing_date": "2026-07-10",
            },
            {
                "episode_path": "episodes/2026-07-10/02_applied_domain_ml_roundup",
                "listing_date": "2026-07-10",
            },
        ]

        latest = chooser(snapshots)

        self.assertEqual(latest["episode_path"], "episodes/2026-07-10/02_applied_domain_ml_roundup")

    def test_invalid_manifest_does_not_count_as_episode_usage(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_id = "arxiv-2607.00001"
            valid_episode = _finalize_episode(
                root,
                listing_date="2026-07-10",
                slug="01_frontier_ml_roundup",
                reviewed_ids=[paper_id, "arxiv-2607.00002"],
                selected_count=2,
                shared_score=7.0,
            )
            for runtime_path in (
                root / "agent_jobs",
                root / "data" / "papers",
                root / "data" / "reviews",
                root / "logs",
            ):
                shutil.rmtree(runtime_path, ignore_errors=True)
            _write_json(
                root / "episodes" / "2026-07-09" / "99_incomplete" / "manifest.json",
                {
                    "episode_id": "episode-incomplete",
                    "title": "Incomplete episode",
                    "episode_type": "frontier_ml_roundup",
                    "paper_ids": [paper_id],
                },
            )

            index = build_editorial_index(root)

            paper = next(row for row in index["papers"] if row["paper_id"] == paper_id)
            self.assertEqual(paper["episode_usage"], [valid_episode.relative_to(root).as_posix()])

if __name__ == "__main__":
    unittest.main()
