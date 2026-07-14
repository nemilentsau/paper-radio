import json
import tempfile
import unittest
from pathlib import Path
from typing import cast

from paper_radio.agents.runner import build_job_prompt
from paper_radio.episodes.planning import (
    episode_review_paths,
    write_episode_job_manifests,
    write_review_job_manifest,
)
from paper_radio.records.papers import PaperRecord, write_paper_record


def read_jsonl(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def write_paper(root: Path, paper_id: str) -> None:
    source_id = paper_id.removeprefix("arxiv-")
    full_text_path = root / "data" / "papers" / "fulltext" / f"{paper_id}.txt"
    full_text_path.parent.mkdir(parents=True, exist_ok=True)
    full_text_path.write_text("full paper text " * 100, encoding="utf-8")
    write_paper_record(
        root,
        PaperRecord(
            paper_id=paper_id,
            source="arxiv",
            source_id=source_id,
            title=f"Paper {paper_id}",
            authors=("Example Author",),
            abstract="Abstract only metadata.",
            published_at="2026-05-11T00:00:00Z",
            updated_at="2026-05-11T00:00:00Z",
            categories=("cs.LG",),
            pdf_url=f"https://arxiv.org/pdf/{source_id}",
            abs_url=f"https://arxiv.org/abs/{source_id}",
            source_types=("arxiv_recent",),
            status="shortlisted",
            full_text_path=f"data/papers/fulltext/{paper_id}.txt",
        ),
    )


class EpisodePlanningTest(unittest.TestCase):
    def test_write_review_job_manifest_defaults_to_metadata_and_full_text_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_id = "arxiv-2604.01694"
            write_paper(root, paper_id)

            write_review_job_manifest(root, [paper_id])

            review_jobs = read_jsonl(root / "agent_jobs" / "manifests" / "reviews.jsonl")
            self.assertEqual(
                review_jobs[0]["input_paths"],
                [
                    "data/papers/arxiv-2604.01694.md",
                    "data/papers/fulltext/arxiv-2604.01694.txt",
                ],
            )

    def test_write_episode_job_manifests_creates_review_and_source_dossier_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_dir = root / "episodes" / "2026-05-12" / "01_peft"
            episode_dir.mkdir(parents=True)
            write_paper(root, "arxiv-2604.01694")
            write_paper(root, "arxiv-2604.09999")
            (episode_dir / "manifest.json").write_text(
                json.dumps(
                    {
                        "episode_id": "episode-2026-05-12-01",
                        "title": "PEFT papers with stale baselines",
                        "episode_type": "comparison",
                        "paper_ids": ["arxiv-2604.01694", "arxiv-2604.09999"],
                        "paper_paths": {
                            "arxiv-2604.01694": "data/papers/arxiv-2604.01694.md",
                            "arxiv-2604.09999": "data/papers/arxiv-2604.09999.md",
                        },
                    }
                ),
                encoding="utf-8",
            )
            angle_index = root / "data/series/episode_angles.jsonl"
            angle_index.parent.mkdir(parents=True)
            angle_index.write_text('{"episode_id":"prior-episode"}\n', encoding="utf-8")
            card_path = root / "data/memory/cards/red-flag/prior-card.md"
            card_path.parent.mkdir(parents=True)
            card_path.write_text("# Prior card\n", encoding="utf-8")

            result = write_episode_job_manifests(root, "episodes/2026-05-12/01_peft")

            review_jobs = read_jsonl(root / "agent_jobs" / "manifests" / "reviews.jsonl")
            source_jobs = read_jsonl(root / "agent_jobs" / "manifests" / "source-dossiers.jsonl")
            memory_selection_jobs = read_jsonl(root / "agent_jobs" / "manifests" / "memory-card-selections.jsonl")
            research_jobs = read_jsonl(root / "agent_jobs" / "manifests" / "research-ideas.jsonl")
            memory_jobs = read_jsonl(root / "agent_jobs" / "manifests" / "memory-updates.jsonl")

            self.assertEqual(result.review_job_ids, ["review-arxiv-2604.01694", "review-arxiv-2604.09999"])
            self.assertEqual(result.memory_card_selection_job_id, "episode-2026-05-12-01-memory-card-selection")
            self.assertEqual(result.source_dossier_job_id, "episode-2026-05-12-01-dossier")
            self.assertEqual(result.research_ideas_job_id, "episode-2026-05-12-01-research-ideas")
            self.assertEqual(result.promote_memory_job_id, "episode-2026-05-12-01-promote-memory")
            self.assertEqual([job["job_id"] for job in review_jobs], result.review_job_ids)
            self.assertEqual(review_jobs[0]["kind"], "review")
            self.assertEqual(review_jobs[0]["paper_id"], "arxiv-2604.01694")
            self.assertEqual(
                review_jobs[0]["input_paths"],
                ["data/papers/arxiv-2604.01694.md", "data/papers/fulltext/arxiv-2604.01694.txt"],
            )
            self.assertEqual(review_jobs[0]["output_path"], "data/reviews/arxiv-2604.01694.json")
            self.assertNotIn("schema_path", review_jobs[0])

            self.assertEqual(len(memory_selection_jobs), 1)
            self.assertEqual(memory_selection_jobs[0]["kind"], "memory_card_selection")
            self.assertEqual(memory_selection_jobs[0]["job_id"], "episode-2026-05-12-01-memory-card-selection")
            runtime_review_paths = [
                "data/reviews/arxiv-2604.01694.json",
                "data/reviews/arxiv-2604.09999.json",
            ]
            self.assertEqual(
                memory_selection_jobs[0]["review_paths"],
                runtime_review_paths,
            )
            self.assertEqual(
                memory_selection_jobs[0]["output_path"],
                "episodes/2026-05-12/01_peft/memory_card_selection.json",
            )
            self.assertNotIn("schema_path", memory_selection_jobs[0])

            self.assertEqual(len(source_jobs), 1)
            self.assertEqual(source_jobs[0]["kind"], "source_dossier")
            self.assertEqual(source_jobs[0]["episode_id"], "episode-2026-05-12-01")
            self.assertEqual(source_jobs[0]["paper_ids"], ["arxiv-2604.01694", "arxiv-2604.09999"])
            self.assertEqual(
                source_jobs[0]["review_paths"],
                runtime_review_paths,
            )
            self.assertEqual(
                source_jobs[0]["bundle_output_path"],
                "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
            )
            self.assertEqual(source_jobs[0]["memory_note_path"], "episodes/2026-05-12/01_peft/memory_note.md")
            self.assertEqual(
                source_jobs[0]["memory_card_selection_path"],
                "episodes/2026-05-12/01_peft/memory_card_selection.json",
            )
            self.assertNotIn(
                "data/series/episode_angles.jsonl",
                cast(list[str], source_jobs[0]["input_paths"]),
            )
            self.assertEqual(source_jobs[0]["angle_history"], [{"episode_id": "prior-episode"}])
            self.assertNotIn("schema_path", source_jobs[0])

            self.assertEqual(len(research_jobs), 1)
            self.assertEqual(research_jobs[0]["kind"], "research_ideas")
            self.assertEqual(research_jobs[0]["job_id"], "episode-2026-05-12-01-research-ideas")
            self.assertEqual(research_jobs[0]["source_output_path"], "episodes/2026-05-12/01_peft/script.json")
            self.assertEqual(research_jobs[0]["output_path"], "episodes/2026-05-12/01_peft/research_ideas.json")
            self.assertEqual(
                research_jobs[0]["research_ideas_markdown_path"],
                "episodes/2026-05-12/01_peft/research_ideas.md",
            )
            self.assertEqual(
                research_jobs[0]["review_paths"],
                runtime_review_paths,
            )
            self.assertNotIn("schema_path", research_jobs[0])

            reviews_dir = root / "data" / "reviews"
            reviews_dir.mkdir(parents=True)
            for review_path in runtime_review_paths:
                (root / review_path).write_text('{"paper_id": "available"}\n', encoding="utf-8")
            source_prompt = build_job_prompt(source_jobs[0], root=root)
            for review_path in runtime_review_paths:
                self.assertNotIn(f"MISSING: {review_path}", source_prompt)

            self.assertEqual(len(memory_jobs), 1)
            self.assertEqual(memory_jobs[0]["kind"], "promote_memory")
            self.assertEqual(memory_jobs[0]["job_id"], "episode-2026-05-12-01-promote-memory")
            self.assertEqual(memory_jobs[0]["memory_note_path"], "episodes/2026-05-12/01_peft/memory_note.md")
            self.assertEqual(memory_jobs[0]["vocab_path"], "data/memory/vocab.json")
            self.assertIn(
                "data/memory/cards/red-flag/prior-card.md",
                cast(list[str], memory_jobs[0]["input_paths"]),
            )
            self.assertNotIn("schema_path", memory_jobs[0])
            self.assertTrue((root / "data" / "memory" / "vocab.json").exists())

            self.assertEqual(
                episode_review_paths(
                    {
                        "paper_ids": [
                            "arxiv-2604.01694",
                            "arxiv-2604.09999",
                        ]
                    },
                    "episodes/2026-05-12/01_peft",
                ),
                [
                    "episodes/2026-05-12/01_peft/audit/reviews/arxiv-2604.01694.json",
                    "episodes/2026-05-12/01_peft/audit/reviews/arxiv-2604.09999.json",
                ],
            )

            write_episode_job_manifests(
                root,
                "episodes/2026-05-12/01_peft",
                review_source="episode_capsule",
            )
            capsule_review_paths = episode_review_paths(
                {"paper_ids": ["arxiv-2604.01694", "arxiv-2604.09999"]},
                "episodes/2026-05-12/01_peft",
            )
            for manifest_name in (
                "memory-card-selections.jsonl",
                "source-dossiers.jsonl",
                "research-ideas.jsonl",
            ):
                jobs = read_jsonl(root / "agent_jobs" / "manifests" / manifest_name)
                self.assertEqual(jobs[0]["review_paths"], capsule_review_paths)

    def test_write_episode_job_manifests_upserts_existing_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_dir = root / "episodes" / "2026-05-12" / "01_peft"
            episode_dir.mkdir(parents=True)
            write_paper(root, "arxiv-2604.01694")
            manifest_path = episode_dir / "manifest.json"
            manifest_path.write_text(
                json.dumps(
                    {
                        "episode_id": "episode-2026-05-12-01",
                        "title": "Old title",
                        "episode_type": "comparison",
                        "paper_ids": ["arxiv-2604.01694"],
                    }
                ),
                encoding="utf-8",
            )

            write_episode_job_manifests(root, "episodes/2026-05-12/01_peft")
            manifest_path.write_text(
                json.dumps(
                    {
                        "episode_id": "episode-2026-05-12-01",
                        "title": "Updated title",
                        "episode_type": "anchor",
                        "paper_ids": ["arxiv-2604.01694"],
                    }
                ),
                encoding="utf-8",
            )

            write_episode_job_manifests(root, "episodes/2026-05-12/01_peft")

            review_jobs = read_jsonl(root / "agent_jobs" / "manifests" / "reviews.jsonl")
            source_jobs = read_jsonl(root / "agent_jobs" / "manifests" / "source-dossiers.jsonl")
            memory_selection_jobs = read_jsonl(root / "agent_jobs" / "manifests" / "memory-card-selections.jsonl")
            research_jobs = read_jsonl(root / "agent_jobs" / "manifests" / "research-ideas.jsonl")
            memory_jobs = read_jsonl(root / "agent_jobs" / "manifests" / "memory-updates.jsonl")

            self.assertEqual(len(review_jobs), 1)
            self.assertEqual(len(source_jobs), 1)
            self.assertEqual(len(memory_selection_jobs), 1)
            self.assertEqual(len(research_jobs), 1)
            self.assertEqual(len(memory_jobs), 1)
            self.assertEqual(source_jobs[0]["title"], "Updated title")
            self.assertEqual(source_jobs[0]["episode_type"], "anchor")
            self.assertEqual(memory_selection_jobs[0]["title"], "Updated title")
            self.assertEqual(memory_selection_jobs[0]["episode_type"], "anchor")
            self.assertEqual(research_jobs[0]["title"], "Updated title")
            self.assertEqual(research_jobs[0]["episode_type"], "anchor")
            self.assertEqual(memory_jobs[0]["title"], "Updated title")
            self.assertEqual(memory_jobs[0]["episode_type"], "anchor")

    def test_write_episode_job_manifests_rejects_missing_full_text_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_dir = root / "episodes" / "2026-05-12" / "01_peft"
            episode_dir.mkdir(parents=True)
            (episode_dir / "manifest.json").write_text(
                json.dumps(
                    {
                        "episode_id": "episode-2026-05-12-01",
                        "title": "Bad source",
                        "episode_type": "comparison",
                        "paper_ids": ["arxiv-2604.01694"],
                        "paper_paths": {"arxiv-2604.01694": "data/papers/arxiv-2604.01694.md"},
                    }
                ),
                encoding="utf-8",
            )
            write_paper_record(
                root,
                PaperRecord(
                    paper_id="arxiv-2604.01694",
                    source="arxiv",
                    source_id="2604.01694",
                    title="Abstract-only paper",
                    authors=("Example Author",),
                    abstract="Abstract only.",
                    published_at="2026-05-11T00:00:00Z",
                    updated_at="2026-05-11T00:00:00Z",
                    categories=("cs.LG",),
                    pdf_url="https://arxiv.org/pdf/2604.01694",
                    abs_url="https://arxiv.org/abs/2604.01694",
                    source_types=("arxiv_recent",),
                    status="shortlisted",
                ),
            )

            with self.assertRaisesRegex(RuntimeError, "full-text source is missing"):
                write_episode_job_manifests(root, "episodes/2026-05-12/01_peft")


if __name__ == "__main__":
    unittest.main()
