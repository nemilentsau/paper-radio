import json
import tempfile
import unittest
from pathlib import Path

from paper_radio.episodes.manifest import create_episode_manifest
from paper_radio.records.papers import PaperRecord, write_paper_record


class EpisodeManifestTest(unittest.TestCase):
    def write_paper(self, root: Path, paper_id: str) -> None:
        source_id = paper_id.removeprefix("arxiv-")
        write_paper_record(
            root,
            PaperRecord(
                paper_id=paper_id,
                source="arxiv",
                source_id=source_id,
                title=f"Paper {paper_id}",
                authors=("Sten Rüdiger",),
                abstract="A compact PEFT method is evaluated on knowledge injection tasks.",
                published_at="2026-04-03T00:00:00Z",
                updated_at="2026-04-04T00:00:00Z",
                categories=("cs.LG",),
                pdf_url=f"https://arxiv.org/pdf/{source_id}",
                abs_url=f"https://arxiv.org/abs/{source_id}",
                source_types=("arxiv",),
                status="ingested",
            ),
        )

    def test_create_episode_manifest_from_stored_paper_records(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_paper_record(
                root,
                PaperRecord(
                    paper_id="arxiv-2604.01694",
                    source="arxiv",
                    source_id="2604.01694",
                    title="MiCA Learns More Knowledge Than LoRA and Full Fine-Tuning",
                    authors=("Sten Rüdiger",),
                    abstract="A compact PEFT method is evaluated on knowledge injection tasks.",
                    published_at="2026-04-03T00:00:00Z",
                    updated_at="2026-04-04T00:00:00Z",
                    categories=("cs.LG",),
                    pdf_url="https://arxiv.org/pdf/2604.01694",
                    abs_url="https://arxiv.org/abs/2604.01694",
                    source_types=("arxiv",),
                    status="ingested",
                ),
            )

            manifest_path = create_episode_manifest(
                root=root,
                episode_path="episodes/2026-05-12/01_peft",
                title="PEFT papers with stale baselines",
                episode_type="comparison",
                paper_ids=["arxiv-2604.01694"],
            )

            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["episode_id"], "episode-2026-05-12-01-peft")
            self.assertEqual(manifest["title"], "PEFT papers with stale baselines")
            self.assertEqual(manifest["episode_type"], "comparison")
            self.assertEqual(manifest["paper_ids"], ["arxiv-2604.01694"])
            self.assertEqual(
                manifest["paper_titles"],
                {"arxiv-2604.01694": "MiCA Learns More Knowledge Than LoRA and Full Fine-Tuning"},
            )
            self.assertEqual(
                manifest["paper_paths"],
                {"arxiv-2604.01694": "data/papers/arxiv-2604.01694.md"},
            )

    def test_create_episode_manifest_rejects_papers_used_in_previous_episodes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_paper(root, "arxiv-2605.20176")
            prior_manifest = root / "episodes" / "2026-05-20" / "01_frontier_ml_roundup" / "manifest.json"
            prior_manifest.parent.mkdir(parents=True)
            prior_manifest.write_text(
                json.dumps(
                    {
                        "episode_id": "episode-2026-05-20-01-frontier-ml-roundup",
                        "paper_ids": ["arxiv-2605.20176"],
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "already used in previous episode"):
                create_episode_manifest(
                    root=root,
                    episode_path="episodes/2026-05-20/02_applied_domain_llm_roundup",
                    title="Applied-domain LLM roundup",
                    episode_type="applied_domain_llm_roundup",
                    paper_ids=["arxiv-2605.20176"],
                )

    def test_create_episode_manifest_records_explicit_repeat_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_paper(root, "arxiv-2605.20176")
            prior_manifest = root / "episodes" / "2026-05-20" / "01_frontier_ml_roundup" / "manifest.json"
            prior_manifest.parent.mkdir(parents=True)
            prior_manifest.write_text(
                json.dumps(
                    {
                        "episode_id": "episode-2026-05-20-01-frontier-ml-roundup",
                        "paper_ids": ["arxiv-2605.20176"],
                    }
                ),
                encoding="utf-8",
            )

            manifest_path = create_episode_manifest(
                root=root,
                episode_path="episodes/2026-05-20/02_applied_domain_llm_roundup",
                title="Applied-domain LLM roundup",
                episode_type="applied_domain_llm_roundup",
                paper_ids=["arxiv-2605.20176"],
                allow_repeat_papers=True,
                repeat_reason="This second episode reuses the paper as a clinical evidence-seeking anchor.",
            )

            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(
                manifest["repeat_paper_policy"]["repeat_reason"],
                "This second episode reuses the paper as a clinical evidence-seeking anchor.",
            )
            self.assertEqual(manifest["repeat_paper_policy"]["repeated_paper_ids"], ["arxiv-2605.20176"])
            self.assertEqual(
                manifest["repeat_paper_policy"]["prior_episode_paths"],
                {"arxiv-2605.20176": ["episodes/2026-05-20/01_frontier_ml_roundup"]},
            )

    def test_create_episode_manifest_requires_repeat_reason_for_explicit_repeat(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_paper(root, "arxiv-2605.20176")
            prior_manifest = root / "episodes" / "2026-05-20" / "01_frontier_ml_roundup" / "manifest.json"
            prior_manifest.parent.mkdir(parents=True)
            prior_manifest.write_text(
                json.dumps(
                    {
                        "episode_id": "episode-2026-05-20-01-frontier-ml-roundup",
                        "paper_ids": ["arxiv-2605.20176"],
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "repeat_reason"):
                create_episode_manifest(
                    root=root,
                    episode_path="episodes/2026-05-20/02_applied_domain_llm_roundup",
                    title="Applied-domain LLM roundup",
                    episode_type="applied_domain_llm_roundup",
                    paper_ids=["arxiv-2605.20176"],
                    allow_repeat_papers=True,
                    repeat_reason="too short",
                )

    def test_create_episode_manifest_allows_regenerating_the_same_episode_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_paper(root, "arxiv-2605.20176")
            episode_path = "episodes/2026-05-20/01_frontier_ml_roundup"

            first_manifest_path = create_episode_manifest(
                root=root,
                episode_path=episode_path,
                title="Frontier ML roundup",
                episode_type="frontier_ml_roundup",
                paper_ids=["arxiv-2605.20176"],
            )
            second_manifest_path = create_episode_manifest(
                root=root,
                episode_path=episode_path,
                title="Frontier ML roundup",
                episode_type="frontier_ml_roundup",
                paper_ids=["arxiv-2605.20176"],
            )

            self.assertEqual(second_manifest_path, first_manifest_path)

    def test_create_episode_manifest_rejects_duplicate_paper_ids_in_request(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write_paper(root, "arxiv-2605.20176")

            with self.assertRaisesRegex(ValueError, "Duplicate paper IDs"):
                create_episode_manifest(
                    root=root,
                    episode_path="episodes/2026-05-20/01_frontier_ml_roundup",
                    title="Frontier ML roundup",
                    episode_type="frontier_ml_roundup",
                    paper_ids=["arxiv-2605.20176", "arxiv-2605.20176"],
                )


if __name__ == "__main__":
    unittest.main()
