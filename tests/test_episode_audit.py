import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from paper_radio.episodes.angles import build_episode_angle_record
from paper_radio.episodes.audio_review import write_audio_review_template
from paper_radio.episodes.audit import validate_episode_artifacts
from paper_radio.episodes.notebooklm_handoff import render_notebooklm_handoff
from paper_radio.episodes.research_ideas import render_research_ideas_markdown

DOSSIER = """## Episode Metadata

- Episode ID: episode-2026-05-12-01
- Papers: arxiv-2604.01694

## Why These Papers Are Grouped

The episode groups papers that expose a concrete comparison axis for Paper Radio.

## Concise Thesis

The source dossier gives NotebookLM factual material, not a performed script.

## Per-Paper Claim Versus Evidence

- arxiv-2604.01694: The review distinguishes a claim from its evidence.

## Strongest Contributions

- The dossier preserves specific critique notes from the review record.

## Serious Weaknesses And Red Flags

- The paper still needs stronger baselines before listeners should trust broad claims.

## Missing Baselines And Ablations

- The review names missing baselines and ablations.

## Comparison Axes

- Research quality.
- Podcast value.

## Verdict For The Listener

NotebookLM should generate a concrete Deep Dive from these facts.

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


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(row) for row in rows) + "\n", encoding="utf-8")


def write_valid_episode(root: Path) -> Path:
    episode_path = root / "episodes" / "2026-05-12" / "01_peft"
    manifest = {
        "episode_id": "episode-2026-05-12-01-peft",
        "title": "PEFT papers with stale baselines",
        "episode_type": "comparison",
        "paper_ids": ["arxiv-2604.01694"],
        "script_job_id": "episode-2026-05-12-01-peft-dossier",
    }
    write_json(episode_path / "manifest.json", manifest)
    write_json(
        root / "data" / "reviews" / "arxiv-2604.01694.json",
        {
            "paper_id": "arxiv-2604.01694",
            "one_line_claim": "The paper claims a compact adaptation method improves knowledge updates.",
            "what_they_tested": "It compares the method against fine-tuning baselines on knowledge tasks.",
            "strongest_point": "The strongest point is a direct comparison against common adapters.",
            "weakest_point": "The weakest point is limited evidence for broad deployment claims.",
            "missing_baselines": ["A matched full fine-tuning baseline under the same compute budget."],
            "missing_ablations": ["Seed variance and sensitivity across the full benchmark suite."],
            "red_flags": ["The evidence may be too narrow for the headline generalization."],
            "positive_signals": ["The main experiment is clearly tied to the stated mechanism."],
            "research_score": 6.0,
            "podcast_score": 7.0,
            "overclaim_score": 5.0,
            "replication_interest": 7.0,
            "verdict": "Worth covering if the episode keeps the baseline limits visible.",
            "citations": ["The main table compares adaptation methods on knowledge tasks."],
        },
    )
    source_job = {
        "job_id": "episode-2026-05-12-01-peft-dossier",
        "kind": "source_dossier",
        "episode_id": "episode-2026-05-12-01-peft",
        "title": "PEFT papers with stale baselines",
        "episode_type": "comparison",
        "paper_ids": ["arxiv-2604.01694"],
        "review_paths": ["data/reviews/arxiv-2604.01694.json"],
        "memory_card_selection_path": "episodes/2026-05-12/01_peft/memory_card_selection.json",
        "output_path": "episodes/2026-05-12/01_peft/script.json",
        "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
    }
    memory_selection_job = {
        "job_id": "episode-2026-05-12-01-peft-memory-card-selection",
        "kind": "memory_card_selection",
        "episode_id": "episode-2026-05-12-01-peft",
        "title": "PEFT papers with stale baselines",
        "episode_type": "comparison",
        "paper_ids": ["arxiv-2604.01694"],
        "review_paths": ["data/reviews/arxiv-2604.01694.json"],
        "candidate_card_paths": [],
        "input_paths": [
            "episodes/2026-05-12/01_peft/manifest.json",
            "data/reviews/arxiv-2604.01694.json",
        ],
        "episode_manifest_path": "episodes/2026-05-12/01_peft/manifest.json",
        "output_path": "episodes/2026-05-12/01_peft/memory_card_selection.json",
    }
    write_json(
        episode_path / "memory_card_selection.json",
        {
            "episode_id": "episode-2026-05-12-01-peft",
            "title": "PEFT papers with stale baselines",
            "episode_type": "comparison",
            "selected_cards": [],
            "rejected_cards": [],
            "missing_lens_candidates": [],
            "citations": ["data/reviews/arxiv-2604.01694.json"],
            "missing_inputs": [],
        },
    )
    write_jsonl(root / "agent_jobs" / "manifests" / "memory-card-selections.jsonl", [memory_selection_job])
    source_output = {
        "episode_id": "episode-2026-05-12-01-peft",
        "title": "PEFT papers with stale baselines",
        "episode_type": "comparison",
        "episode_angle": ANGLE,
        "research_dossier_markdown": DOSSIER,
        "recommended_upload_sources": [],
        "citations": ["data/reviews/arxiv-2604.01694.json"],
        "missing_inputs": [],
    }
    write_json(episode_path / "script.json", source_output)
    bundle_path = episode_path / "notebooklm_bundle" / "research_dossier.md"
    bundle_path.parent.mkdir(parents=True)
    bundle_path.write_text(DOSSIER, encoding="utf-8")
    handoff = render_notebooklm_handoff(source_job, source_output)
    (bundle_path.parent / "HANDOFF.md").write_text(handoff, encoding="utf-8")
    write_json(episode_path / "episode_angle.json", build_episode_angle_record(root, source_job, source_output))
    write_jsonl(root / "agent_jobs" / "manifests" / "source-dossiers.jsonl", [source_job])

    research_job = {
        "job_id": "episode-2026-05-12-01-peft-research-ideas",
        "kind": "research_ideas",
        "episode_id": "episode-2026-05-12-01-peft",
        "title": "PEFT papers with stale baselines",
        "episode_type": "comparison",
        "paper_ids": ["arxiv-2604.01694"],
        "review_paths": ["data/reviews/arxiv-2604.01694.json"],
        "episode_manifest_path": "episodes/2026-05-12/01_peft/manifest.json",
        "source_output_path": "episodes/2026-05-12/01_peft/script.json",
        "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
        "output_path": "episodes/2026-05-12/01_peft/research_ideas.json",
        "research_ideas_markdown_path": "episodes/2026-05-12/01_peft/research_ideas.md",
    }
    research_output = {
        "episode_id": "episode-2026-05-12-01-peft",
        "title": "PEFT papers with stale baselines",
        "episode_type": "comparison",
        "ideas": [
            {
                "title": "Budget language as a claim diagnostic",
                "seed_papers": ["arxiv-2604.01694"],
                "research_question": (
                    "When does comparison budget language carry an adaptation paper's claim?"
                ),
                "scenario": "A review table that compares adaptation claims across several papers.",
                "why_it_is_interesting": (
                    "It turns the review critique into a compact diagnostic for comparing adaptation claims."
                ),
                "serious_version": "Build a reusable claim-framing rubric across adaptation papers.",
                "tractable_first_step": (
                    "Tag five prior adaptation claims by whether budget language carries the argument."
                ),
                "project_shape": "quick_probe",
                "estimated_effort": "tiny",
                "priority": "primary",
                "citations": [
                    "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
                    "data/reviews/arxiv-2604.01694.json",
                ],
            }
        ],
        "citations": [
            "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
            "data/reviews/arxiv-2604.01694.json",
        ],
        "missing_inputs": [],
    }
    write_json(episode_path / "research_ideas.json", research_output)
    (episode_path / "research_ideas.md").write_text(
        render_research_ideas_markdown(research_job, research_output),
        encoding="utf-8",
    )
    write_jsonl(root / "agent_jobs" / "manifests" / "research-ideas.jsonl", [research_job])

    memory_job = {
        "job_id": "episode-2026-05-12-01-peft-promote-memory",
        "kind": "promote_memory",
        "episode_id": "episode-2026-05-12-01-peft",
        "memory_note_path": "episodes/2026-05-12/01_peft/memory_note.md",
        "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
        "output_path": "episodes/2026-05-12/01_peft/memory_update.json",
    }
    write_json(
        episode_path / "memory_update.json",
        {
            "episode_id": "episode-2026-05-12-01-peft",
            "updates": [],
            "proposed_new_tags": [],
            "no_update_reason": "The episode does not promote a reusable durable memory card yet.",
            "citations": [
                "episodes/2026-05-12/01_peft/memory_note.md",
                "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
            ],
        },
    )
    write_jsonl(root / "agent_jobs" / "manifests" / "memory-updates.jsonl", [memory_job])
    return episode_path


class EpisodeAuditTest(unittest.TestCase):
    def test_validate_episode_artifacts_warns_about_missing_audio_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_path = write_valid_episode(root)

            report = validate_episode_artifacts(root, episode_path)

            self.assertEqual(report.status, "ok")
            self.assertEqual(report.errors, [])
            self.assertIn("audio_review.json is missing", report.warnings[0])

    def test_validate_episode_artifacts_accepts_audio_review_template(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_path = write_valid_episode(root)
            write_audio_review_template(root, episode_path)

            report = validate_episode_artifacts(root, episode_path)

            self.assertEqual(report.status, "ok")
            self.assertEqual(report.warnings, [])


if __name__ == "__main__":
    unittest.main()
