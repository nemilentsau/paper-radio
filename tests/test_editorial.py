import json
import tempfile
import unittest
from pathlib import Path

from paper_radio.editorial.index import build_editorial_index
from paper_radio.editorial.records import (
    load_episode_reviews,
    load_paper_decisions,
    save_episode_review,
    save_paper_decision,
    save_research_idea,
)
from tests.test_episode_audit import REVIEWED_PAPER_IDS, write_valid_committed_episode


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


class EditorialRecordsTest(unittest.TestCase):
    def test_save_paper_decision_updates_existing_row_without_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            save_paper_decision(root, paper_id="arxiv-1", status="starred", notes="First", tags=["agents"])
            save_paper_decision(root, paper_id="arxiv-1", status="rejected", notes="No longer fits", tags=["agents"])

            decisions = load_paper_decisions(root)
            self.assertEqual(list(decisions), ["arxiv-1"])
            self.assertEqual(decisions["arxiv-1"]["status"], "rejected")
            self.assertEqual(decisions["arxiv-1"]["notes"], "No longer fits")

    def test_save_episode_review_rejects_unknown_status_before_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            with self.assertRaisesRegex(ValueError, "status must be one of"):
                save_episode_review(root, episode_path="episodes/2026-05-12/01_peft", status="maybe")

            self.assertEqual(load_episode_reviews(root), {})

    def test_save_research_idea_cleans_duplicate_papers_and_tags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            row = save_research_idea(
                root,
                idea_id="memory-papers",
                title="Agent memory papers",
                status="collecting_papers",
                paper_ids=["arxiv-1", "arxiv-1", "  ", "arxiv-2"],
                tags=["agents", "agents", ""],
            )

            self.assertEqual(row["paper_ids"], ["arxiv-1", "arxiv-2"])
            self.assertEqual(row["tags"], ["agents"])


class EditorialIndexTest(unittest.TestCase):
    def test_index_joins_episode_paper_and_human_overlays(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_path, _ = write_valid_committed_episode(root)
            episode_ref = episode_path.relative_to(root).as_posix()
            paper_id = REVIEWED_PAPER_IDS[0]
            save_paper_decision(root, paper_id=paper_id, status="starred", notes="Great hook")
            save_episode_review(
                root,
                episode_path=episode_ref,
                status="needs_review",
                notes="Check dossier.",
            )

            index = build_editorial_index(root)

            self.assertEqual(index["counts"]["episodes"], 1)
            self.assertEqual(index["counts"]["papers"], 3)
            self.assertEqual(index["counts"]["starred_papers"], 1)
            self.assertEqual(index["episodes"][0]["editorial"]["status"], "needs_review")
            self.assertTrue(index["episodes"][0]["artifacts"]["research_dossier"]["exists"])
            paper = next(row for row in index["papers"] if row["paper_id"] == paper_id)
            self.assertEqual(paper["editorial"]["status"], "starred")
            self.assertEqual(paper["review"]["podcast_score"], 8.0)
            self.assertEqual(paper["episode_usage"], [episode_ref])
            self.assertEqual(paper["review_snapshots"][0]["episode_path"], episode_ref)

    def test_index_reports_invalid_capsule_paths_and_does_not_read_runtime_papers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_path = root / "episodes" / "2026-07-10" / "01_frontier_ml_roundup"
            write_json(
                episode_path / "manifest.json",
                {
                    "episode_id": "episode-2026-07-10-01-frontier-ml-roundup",
                    "title": "Incomplete episode",
                    "episode_type": "frontier_ml_roundup",
                    "paper_ids": ["arxiv-2607.00001"],
                },
            )
            write_json(
                root / "data" / "papers" / "arxiv-2607.00001.json",
                {"paper_id": "arxiv-2607.00001", "title": "Transient paper"},
            )

            index = build_editorial_index(root)

            self.assertEqual(index["counts"]["episodes"], 1)
            self.assertEqual(index["counts"]["papers"], 0)
            self.assertEqual(index["episodes"][0]["paper_count"], 1)
            self.assertEqual(index["episodes"][0]["reviewed_paper_count"], 0)
            self.assertTrue(
                any(
                    "episodes/2026-07-10/01_frontier_ml_roundup/audit/candidate_universe.json"
                    in error
                    for error in index["episodes"][0]["audit"]["errors"]
                ),
                index["episodes"][0]["audit"]["errors"],
            )

    def test_index_qualifies_corrupt_review_errors_with_episode_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_path, _ = write_valid_committed_episode(root)
            episode_ref = episode_path.relative_to(root).as_posix()
            paper_id = REVIEWED_PAPER_IDS[0]
            (episode_path / "audit" / "reviews" / f"{paper_id}.json").unlink()

            index = build_editorial_index(root)

            errors = index["episodes"][0]["audit"]["errors"]
            self.assertTrue(
                any(error.startswith(f"{episode_ref}: audit review for {paper_id}") for error in errors),
                errors,
            )

    def test_index_exposes_malformed_manifest_audit_error_without_crashing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_path = root / "episodes" / "2026-07-10" / "01_malformed"
            manifest_path = episode_path / "manifest.json"
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_path.write_text("{not-json", encoding="utf-8")

            index = build_editorial_index(root)

            self.assertEqual(index["counts"]["episodes"], 1)
            self.assertEqual(index["counts"]["papers"], 0)
            episode = index["episodes"][0]
            self.assertEqual(episode["paper_count"], 0)
            self.assertEqual(episode["audit"]["status"], "error")
            self.assertTrue(
                any(
                    manifest_path.relative_to(root).as_posix() in error
                    and "valid JSON" in error
                    for error in episode["audit"]["errors"]
                ),
                episode["audit"]["errors"],
            )


if __name__ == "__main__":
    unittest.main()
