import json
import tempfile
import unittest
from pathlib import Path

from paper_radio.episodes.notebooklm_handoff import render_notebooklm_handoff
from paper_radio.validation.outputs import (
    OutputValidationError,
    validate_source_dossier_files,
    validate_source_dossier_record,
)

SUBSTANTIVE_DOSSIER = """## Episode Metadata

- Episode ID: episode-2026-05-12-01
- Papers: arxiv-2604.01694

## Why These Papers Are Grouped

The episode groups papers that share a concrete research and podcast comparison.

## Concise Thesis

The source dossier is factual and gives NotebookLM material rather than a performed script.

## Per-Paper Claim Versus Evidence

- arxiv-2604.01694: The paper makes a testable claim and the review highlights evidence.

## Strongest Contributions

- The dossier preserves critique notes and source-grounded comparisons for NotebookLM.

## Serious Weaknesses And Red Flags

- The papers require careful baseline checking and should not be treated as settled.

## Missing Baselines And Ablations

- The dossier names missing baselines and ablations from the local reviews.

## Comparison Axes

- Research quality.
- Podcast value.
- Replication interest.

## Verdict For The Listener

NotebookLM should generate a Deep Dive discussion from factual notes, not a staged script.

## Source Notes And Local Input Paths

- data/reviews/arxiv-2604.01694.json
""" + ("Additional factual dossier sentence. " * 40)

ANGLE = {
    "lead_angle": "Baseline freshness for PEFT claims",
    "brief_summary": (
        "This episode frames the roundup around whether adaptation papers earn their claims through fresh, "
        "budget-matched baselines rather than broad language about compact updates."
    ),
    "secondary_angles": ["claim versus evidence"],
    "angle_reuse_decision": "rotate",
    "prior_episode_ids": [],
    "selection_rationale": (
        "The current batch is best organized around baseline freshness because the reviews focus on comparison "
        "quality and ablations rather than a repeated generic workflow-proxy frame."
    ),
    "supporting_papers": ["arxiv-2604.01694"],
    "what_to_vary_next_time": ["Revisit this angle only when the candidate set is comparison-heavy."],
}


def lineage_job(prior_episode_ids: tuple[str, ...] = ()) -> dict[str, object]:
    return {
        "episode_id": "episode-2026-05-12-01",
        "title": "PEFT papers with stale baselines",
        "episode_type": "paper_roundup",
        "paper_ids": ["arxiv-2604.01694"],
        "review_paths": ["data/reviews/arxiv-2604.01694.json"],
        "input_paths": [
            "data/reviews/arxiv-2604.01694.json",
            "data/series/episode_angles.jsonl",
        ],
        "angle_history": [
            {
                "episode_id": episode_id,
                "brief_summary": "Prior episode summary retained for dossier framing.",
            }
            for episode_id in prior_episode_ids
        ],
    }


def lineage_output(prior_episode_ids: list[str]) -> dict[str, object]:
    return {
        "episode_id": "episode-2026-05-12-01",
        "title": "PEFT papers with stale baselines",
        "episode_type": "paper_roundup",
        "episode_angle": {**ANGLE, "prior_episode_ids": prior_episode_ids},
        "research_dossier_markdown": SUBSTANTIVE_DOSSIER,
        "recommended_upload_sources": [],
        "citations": ["data/reviews/arxiv-2604.01694.json"],
        "missing_inputs": [],
    }


class NotebookLMHandoffTest(unittest.TestCase):
    def test_render_handoff_uses_llm_recommended_upload_sources(self):
        job = {
            "episode_id": "episode-2026-05-12-01",
            "title": "PEFT papers with stale baselines",
            "episode_type": "paper_roundup",
            "paper_ids": ["arxiv-2604.01694", "arxiv-2604.09999"],
            "review_paths": ["data/reviews/arxiv-2604.01694.json", "data/reviews/arxiv-2604.09999.json"],
            "output_path": "episodes/2026-05-12/01_peft/script.json",
            "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
        }
        output = {
            "episode_angle": ANGLE,
            "recommended_upload_sources": [
                {
                    "paper_id": "arxiv-2604.01694",
                    "source_path": "data/papers/pdfs/arxiv-2604.01694.pdf",
                    "source_type": "paper_pdf",
                    "rationale": "This paper is the central mechanism anchor for the episode.",
                }
            ],
            "citations": ["data/reviews/arxiv-2604.01694.json", "data/reviews/arxiv-2604.09999.json"],
        }

        handoff = render_notebooklm_handoff(job, output)

        self.assertIn("## Recommended NotebookLM Upload Set", handoff)
        self.assertIn("## Episode Angle", handoff)
        self.assertIn("Baseline freshness for PEFT claims", handoff)
        self.assertIn("Reuse decision: rotate", handoff)
        self.assertIn("Respect this editorial continuity decision: rotate", handoff)
        self.assertIn("episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md", handoff)
        self.assertIn("data/papers/pdfs/arxiv-2604.01694.pdf", handoff)
        self.assertIn("## LLM Upload Decision", handoff)
        self.assertIn("central mechanism anchor", handoff)
        self.assertIn("## Optional Focus Papers", handoff)
        self.assertIn("may recommend at most two original paper sources", handoff)
        self.assertIn("## Local Provenance", handoff)
        self.assertIn("Do not upload these provenance files by default.", handoff)
        self.assertIn("not uploaded as raw JSON", handoff)
        self.assertIn("data/reviews/arxiv-2604.01694.json", handoff)

    def test_validate_source_dossier_files_requires_handoff_markdown(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bundle_dir = root / "episodes" / "2026-05-12" / "01_peft" / "notebooklm_bundle"
            bundle_dir.mkdir(parents=True)
            output_path = root / "episodes" / "2026-05-12" / "01_peft" / "script.json"
            bundle_output_path = bundle_dir / "research_dossier.md"
            output = {
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "paper_roundup",
                "episode_angle": ANGLE,
                "research_dossier_markdown": SUBSTANTIVE_DOSSIER,
                "recommended_upload_sources": [],
                "citations": ["data/reviews/arxiv-2604.01694.json"],
                "missing_inputs": [],
            }
            output_path.write_text(json.dumps(output), encoding="utf-8")
            bundle_output_path.write_text(SUBSTANTIVE_DOSSIER, encoding="utf-8")
            angle_path = root / "episodes" / "2026-05-12" / "01_peft" / "episode_angle.json"
            angle_path.write_text(
                json.dumps(
                    {
                        "episode_id": "episode-2026-05-12-01",
                        "title": "PEFT papers with stale baselines",
                        "episode_type": "paper_roundup",
                        "episode_path": "episodes/2026-05-12/01_peft",
                        "dossier_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
                        **ANGLE,
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            job = {
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "paper_roundup",
                "paper_ids": ["arxiv-2604.01694"],
                "review_paths": ["data/reviews/arxiv-2604.01694.json"],
                "output_path": "episodes/2026-05-12/01_peft/script.json",
                "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
            }

            with self.assertRaisesRegex(OutputValidationError, "HANDOFF.md is missing"):
                validate_source_dossier_files(root, job)

    def test_validate_source_dossier_angle_requires_future_variation_guidance(self):
        output = {
            "episode_id": "episode-2026-05-12-01",
            "title": "PEFT papers with stale baselines",
            "episode_type": "paper_roundup",
            "episode_angle": {**ANGLE, "what_to_vary_next_time": []},
            "research_dossier_markdown": SUBSTANTIVE_DOSSIER,
            "recommended_upload_sources": [],
            "citations": ["data/reviews/arxiv-2604.01694.json"],
            "missing_inputs": [],
        }
        job = {
            "episode_id": "episode-2026-05-12-01",
            "title": "PEFT papers with stale baselines",
            "episode_type": "paper_roundup",
            "paper_ids": ["arxiv-2604.01694"],
            "review_paths": ["data/reviews/arxiv-2604.01694.json"],
        }

        with self.assertRaisesRegex(OutputValidationError, "what_to_vary_next_time must not be empty"):
            validate_source_dossier_record(job, output, root=Path("."))

    def test_validate_source_dossier_angle_requires_explicit_reuse_decision(self):
        output = {
            "episode_id": "episode-2026-05-12-01",
            "title": "PEFT papers with stale baselines",
            "episode_type": "paper_roundup",
            "episode_angle": {**ANGLE, "angle_reuse_decision": ""},
            "research_dossier_markdown": SUBSTANTIVE_DOSSIER,
            "recommended_upload_sources": [],
            "citations": ["data/reviews/arxiv-2604.01694.json"],
            "missing_inputs": [],
        }
        job = {
            "episode_id": "episode-2026-05-12-01",
            "title": "PEFT papers with stale baselines",
            "episode_type": "paper_roundup",
            "paper_ids": ["arxiv-2604.01694"],
            "review_paths": ["data/reviews/arxiv-2604.01694.json"],
        }

        with self.assertRaisesRegex(OutputValidationError, "angle_reuse_decision is invalid"):
            validate_source_dossier_record(job, output, root=Path("."))

    def test_validate_source_dossier_supporting_papers_accepts_short_known_ids(self):
        output = {
            "episode_id": "episode-short-id",
            "title": "Legacy paper ID roundup",
            "episode_type": "paper_roundup",
            "episode_angle": {
                **ANGLE,
                "supporting_papers": ["cs/0123"],
                "what_to_vary_next_time": ["Keep the legacy identifier path covered in future validation passes."],
            },
            "research_dossier_markdown": SUBSTANTIVE_DOSSIER.replace("arxiv-2604.01694", "cs/0123"),
            "recommended_upload_sources": [],
            "citations": ["data/reviews/cs-0123.json"],
            "missing_inputs": [],
        }
        job = {
            "episode_id": "episode-short-id",
            "title": "Legacy paper ID roundup",
            "episode_type": "paper_roundup",
            "paper_ids": ["cs/0123"],
            "review_paths": ["data/reviews/cs-0123.json"],
        }

        with tempfile.TemporaryDirectory() as tmp:
            validate_source_dossier_record(job, output, root=Path(tmp))

    def test_source_dossier_accepts_empty_prior_episode_ids_without_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            validate_source_dossier_record(lineage_job(), lineage_output([]), root=Path(tmp))

    def test_source_dossier_requires_prior_episode_id_when_history_exists(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            with self.assertRaisesRegex(
                OutputValidationError,
                "prior_episode_ids must reference supplied history",
            ):
                validate_source_dossier_record(
                    lineage_job(("episode-2026-05-10-01",)),
                    lineage_output([]),
                    root=root,
                )

    def test_source_dossier_uses_snapshotted_history_when_live_index_is_corrupt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            angle_index = root / "data" / "series" / "episode_angles.jsonl"
            angle_index.parent.mkdir(parents=True)
            angle_index.write_text("{not valid json\n", encoding="utf-8")

            with self.assertRaisesRegex(
                OutputValidationError,
                "prior_episode_ids must reference supplied history",
            ):
                validate_source_dossier_record(
                    lineage_job(("episode-2026-05-10-01",)),
                    lineage_output([]),
                    root=root,
                )

    def test_source_dossier_rejects_blank_prior_episode_id_without_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(OutputValidationError, "prior_episode_ids has blank item"):
                validate_source_dossier_record(
                    lineage_job(),
                    lineage_output(["   "]),
                    root=Path(tmp),
                )

    def test_source_dossier_rejects_malformed_angle_history_snapshot(self):
        malformed_snapshots: tuple[object, ...] = (
            "not-a-list",
            ["not-an-object"],
            [{}],
            [{"episode_id": "   "}],
            [{"episode_id": 42}],
        )
        for snapshot in malformed_snapshots:
            with self.subTest(snapshot=snapshot), tempfile.TemporaryDirectory() as tmp:
                job = lineage_job()
                job["angle_history"] = snapshot
                with self.assertRaisesRegex(OutputValidationError, "angle_history"):
                    validate_source_dossier_record(job, lineage_output([]), root=Path(tmp))

    def test_source_dossier_rejects_unknown_prior_episode_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            with self.assertRaisesRegex(OutputValidationError, "unknown prior episode_ids"):
                validate_source_dossier_record(
                    lineage_job(("episode-2026-05-10-01",)),
                    lineage_output(["episode-unknown"]),
                    root=root,
                )

    def test_source_dossier_accepts_known_prior_episode_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prior_episode_id = "episode-2026-05-10-01"

            validate_source_dossier_record(
                lineage_job((prior_episode_id,)),
                lineage_output([prior_episode_id]),
                root=root,
            )


if __name__ == "__main__":
    unittest.main()
