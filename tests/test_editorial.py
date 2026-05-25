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
            episode_path = root / "episodes" / "2026-05-12" / "01_peft"
            write_json(
                episode_path / "manifest.json",
                {
                    "episode_id": "episode-2026-05-12-01-peft",
                    "title": "PEFT papers",
                    "episode_type": "comparison",
                    "paper_ids": ["arxiv-1"],
                },
            )
            write_json(
                episode_path / "episode_angle.json",
                {
                    "lead_angle": "Baseline freshness",
                    "brief_summary": "A compact angle summary.",
                },
            )
            write_json(
                root / "data" / "papers" / "arxiv-1.json",
                {
                    "paper_id": "arxiv-1",
                    "title": "A paper",
                    "source": "arxiv",
                    "research_score_estimate": 7.0,
                    "podcast_score_estimate": 8.0,
                },
            )
            write_json(
                root / "data" / "reviews" / "arxiv-1.json",
                {
                    "paper_id": "arxiv-1",
                    "research_score": 7.2,
                    "podcast_score": 8.1,
                    "verdict": "Worth covering.",
                },
            )
            save_paper_decision(root, paper_id="arxiv-1", status="starred", notes="Great hook")
            save_episode_review(
                root,
                episode_path="episodes/2026-05-12/01_peft",
                status="needs_review",
                notes="Check dossier.",
            )

            index = build_editorial_index(root)

            self.assertEqual(index["counts"]["episodes"], 1)
            self.assertEqual(index["counts"]["papers"], 1)
            self.assertEqual(index["counts"]["starred_papers"], 1)
            self.assertEqual(index["episodes"][0]["editorial"]["status"], "needs_review")
            self.assertEqual(index["episodes"][0]["lead_angle"], "Baseline freshness")
            self.assertFalse(index["episodes"][0]["artifacts"]["research_dossier"]["exists"])
            self.assertEqual(index["papers"][0]["editorial"]["status"], "starred")
            self.assertEqual(index["papers"][0]["review"]["podcast_score"], 8.1)
            self.assertEqual(index["papers"][0]["episode_usage"], ["episodes/2026-05-12/01_peft"])


if __name__ == "__main__":
    unittest.main()

