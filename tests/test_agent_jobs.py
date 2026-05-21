import json
import tempfile
import unittest
from pathlib import Path

from paper_radio.agents.jobs import (
    MEMORY_UPDATE_SCHEMA,
    REVIEW_RECORD_SCHEMA,
    SOURCE_DOSSIER_SCHEMA,
    TRIAGE_RECORD_SCHEMA,
    build_job_prompt,
    build_source_dossier_prompt,
    write_agent_job_artifacts,
)


class AgentJobsTest(unittest.TestCase):
    def test_schemas_define_standalone_paper_radio_records(self):
        self.assertIn("paper_id", TRIAGE_RECORD_SCHEMA["required"])
        self.assertIn("triage_rationale", TRIAGE_RECORD_SCHEMA["required"])
        self.assertEqual(
            TRIAGE_RECORD_SCHEMA["properties"]["decision"]["enum"],
            ["advance_to_review", "queue_for_review", "skip"],
        )
        self.assertIn("research_score", REVIEW_RECORD_SCHEMA["properties"])
        self.assertIn("podcast_score", REVIEW_RECORD_SCHEMA["properties"])
        self.assertIn("research_dossier_markdown", SOURCE_DOSSIER_SCHEMA["required"])
        self.assertIn("recommended_upload_sources", SOURCE_DOSSIER_SCHEMA["required"])
        self.assertEqual(SOURCE_DOSSIER_SCHEMA["properties"]["recommended_upload_sources"]["maxItems"], 2)
        self.assertIn("updates", MEMORY_UPDATE_SCHEMA["required"])
        self.assertEqual(MEMORY_UPDATE_SCHEMA["properties"]["updates"]["maxItems"], 3)

    def test_write_agent_job_artifacts_creates_schema_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            write_agent_job_artifacts(root)

            self.assertTrue((root / "schemas" / "triage-record.schema.json").exists())
            self.assertTrue((root / "schemas" / "review-record.schema.json").exists())
            self.assertTrue((root / "schemas" / "source-dossier.schema.json").exists())
            self.assertTrue((root / "schemas" / "memory-update.schema.json").exists())
            self.assertTrue((root / "jobs" / "README.md").exists())

            source_schema = json.loads((root / "schemas" / "source-dossier.schema.json").read_text())
            self.assertIn("research_dossier_markdown", source_schema["required"])
            self.assertIn("recommended_upload_sources", source_schema["required"])

    def test_source_dossier_prompt_embeds_review_records_without_citation_noise(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            review_path = root / "data" / "reviews" / "arxiv-2604.01694.json"
            review_path.parent.mkdir(parents=True)
            review_path.write_text(
                json.dumps(
                    {
                        "paper_id": "arxiv-2604.01694",
                        "one_line_claim": "A compact adapter updates factual knowledge.",
                        "citations": ["Noisy local citation that should not be embedded in the prompt block."],
                    }
                ),
                encoding="utf-8",
            )
            job = {
                "job_id": "episode-2026-05-12-01-dossier",
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "comparison",
                "paper_ids": ["arxiv-2604.01694"],
                "review_paths": ["data/reviews/arxiv-2604.01694.json"],
                "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
                "schema_path": "schemas/source-dossier.schema.json",
            }

            prompt = build_source_dossier_prompt(job, root=root)

        self.assertIn("data/reviews/arxiv-2604.01694.json", prompt)
        self.assertIn("A compact adapter updates factual knowledge.", prompt)
        self.assertNotIn("Noisy local citation", prompt)
        self.assertIn("schemas/source-dossier.schema.json", prompt)
        self.assertIn("episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md", prompt)

    def test_triage_prompt_embeds_candidate_json_and_output_contract(self):
        candidate = {
            "paper_id": "arxiv-2604.01694",
            "title": "MiCA Learns More Knowledge Than LoRA and Full Fine-Tuning",
            "abstract": "A compact PEFT method is evaluated on knowledge injection tasks.",
            "categories": ["cs.LG"],
            "author_affiliations": ["Research Institute for Machine Learning"],
            "trusted_orgs": ["Research Institute for Machine Learning"],
        }
        job = {
            "job_id": "triage-arxiv-2604.01694",
            "kind": "triage",
            "paper_id": "arxiv-2604.01694",
            "candidate": candidate,
            "input_paths": ["data/candidates/2026-05-12/arxiv.json"],
            "output_path": "data/triage/arxiv-2604.01694.json",
            "schema_path": "schemas/triage-record.schema.json",
        }

        prompt = build_job_prompt(job)

        self.assertIn(json.dumps(candidate, indent=2, ensure_ascii=False), prompt)
        self.assertIn("data/triage/arxiv-2604.01694.json", prompt)
        self.assertIn("schemas/triage-record.schema.json", prompt)

    def test_promote_memory_prompt_embeds_current_episode_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_dir = root / "episodes" / "2026-05-12" / "01_peft"
            bundle_dir = episode_dir / "notebooklm_bundle"
            bundle_dir.mkdir(parents=True)
            (episode_dir / "memory_note.md").write_text(
                "# Memory Note\n\nReusable benchmark warning.",
                encoding="utf-8",
            )
            (bundle_dir / "research_dossier.md").write_text("# Dossier\n\nCurrent source material.", encoding="utf-8")
            vocab_path = root / "data" / "memory" / "vocab.json"
            vocab_path.parent.mkdir(parents=True)
            vocab_path.write_text('{"tags": {}}\n', encoding="utf-8")
            job = {
                "job_id": "episode-2026-05-12-01-promote-memory",
                "kind": "promote_memory",
                "episode_id": "episode-2026-05-12-01",
                "output_path": "episodes/2026-05-12/01_peft/memory_update.json",
                "schema_path": "schemas/memory-update.schema.json",
                "memory_note_path": "episodes/2026-05-12/01_peft/memory_note.md",
                "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
                "vocab_path": "data/memory/vocab.json",
                "candidate_card_paths": [],
            }

            prompt = build_job_prompt(job, root=root)

        self.assertIn("Reusable benchmark warning.", prompt)
        self.assertIn("Current source material.", prompt)
        self.assertIn('{"tags": {}}', prompt)
        self.assertIn("episodes/2026-05-12/01_peft/memory_update.json", prompt)
        self.assertIn("schemas/memory-update.schema.json", prompt)


if __name__ == "__main__":
    unittest.main()
