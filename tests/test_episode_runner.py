import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from paper_radio.agents.usage import AgentUsageRecorder, activate_agent_usage
from paper_radio.core.io import load_jsonl
from paper_radio.episodes.angles import series_angle_index_path, write_episode_angle_file
from paper_radio.episodes.daily import _ensure_reviews
from paper_radio.episodes.notebooklm_handoff import handoff_path_for_bundle, render_notebooklm_handoff
from paper_radio.episodes.research_ideas import render_research_ideas_markdown
from paper_radio.episodes.runner import (
    ReviewReadinessError,
    plan_episode_jobs,
    run_episode,
    validate_reviews_ready,
)


class EpisodeRunnerTest(unittest.TestCase):
    def _write_substantive_review(self, root: Path, paper_id: str) -> None:
        review_dir = root / "data" / "reviews"
        review_dir.mkdir(parents=True, exist_ok=True)
        (review_dir / f"{paper_id}.json").write_text(
            json.dumps(
                {
                    "paper_id": paper_id,
                    "one_line_claim": "The paper claims minor singular directions improve PEFT.",
                    "what_they_tested": "It compares minor, major, and random singular-vector adaptations.",
                    "strongest_point": "It directly ablates minor, major, and random directions.",
                    "weakest_point": "The central empirical comparison is too thin for an optimizer paper.",
                    "missing_baselines": ["Full fine-tuning under a matched compute budget."],
                    "missing_ablations": ["Seed variance across all reported tasks."],
                    "red_flags": ["The benchmark mix is too narrow for the headline claim."],
                    "positive_signals": ["The central ablation directly targets the mechanism."],
                    "research_score": 4.5,
                    "podcast_score": 8.0,
                    "overclaim_score": 6.0,
                    "replication_interest": 7.0,
                    "verdict": "Flawed but interesting enough to discuss if the review foregrounds limits.",
                    "citations": ["Table 2 compares minor, major, and random directions."],
                }
            ),
            encoding="utf-8",
        )

    def _write_episode_manifest(self, root: Path, paper_ids: list[str]) -> None:
        episode_dir = root / "episodes" / "2026-05-12" / "01_peft"
        episode_dir.mkdir(parents=True, exist_ok=True)
        (episode_dir / "manifest.json").write_text(
            json.dumps(
                {
                    "episode_id": "episode-2026-05-12-01",
                    "title": "PEFT papers with stale baselines",
                    "episode_type": "paper_roundup",
                    "paper_ids": paper_ids,
                    "script_job_id": "episode-2026-05-12-01-dossier",
                }
            ),
            encoding="utf-8",
        )

    def _source_dossier_job(self, paper_ids: list[str]) -> dict[str, object]:
        review_paths = [f"data/reviews/{paper_id}.json" for paper_id in paper_ids]
        return {
            "job_id": "episode-2026-05-12-01-dossier",
            "kind": "source_dossier",
            "episode_id": "episode-2026-05-12-01",
            "title": "PEFT papers with stale baselines",
            "episode_type": "paper_roundup",
            "paper_ids": paper_ids,
            "review_paths": review_paths,
            "input_paths": [
                "episodes/2026-05-12/01_peft/manifest.json",
                *review_paths,
                "episodes/2026-05-12/01_peft/memory_card_selection.json",
            ],
            "episode_manifest_path": "episodes/2026-05-12/01_peft/manifest.json",
            "output_path": "episodes/2026-05-12/01_peft/script.json",
            "notebooklm_bundle_dir": "episodes/2026-05-12/01_peft/notebooklm_bundle",
            "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
            "memory_note_path": "episodes/2026-05-12/01_peft/memory_note.md",
            "memory_card_selection_path": "episodes/2026-05-12/01_peft/memory_card_selection.json",
        }

    def _memory_card_selection_job(self, paper_ids: list[str]) -> dict[str, object]:
        review_paths = [f"data/reviews/{paper_id}.json" for paper_id in paper_ids]
        return {
            "job_id": "episode-2026-05-12-01-memory-card-selection",
            "kind": "memory_card_selection",
            "episode_id": "episode-2026-05-12-01",
            "title": "PEFT papers with stale baselines",
            "episode_type": "paper_roundup",
            "paper_ids": paper_ids,
            "review_paths": review_paths,
            "candidate_card_paths": [],
            "input_paths": ["episodes/2026-05-12/01_peft/manifest.json", *review_paths],
            "episode_manifest_path": "episodes/2026-05-12/01_peft/manifest.json",
            "output_path": "episodes/2026-05-12/01_peft/memory_card_selection.json",
        }

    def _memory_job(self, paper_ids: list[str]) -> dict[str, object]:
        return {
            "job_id": "episode-2026-05-12-01-promote-memory",
            "kind": "promote_memory",
            "episode_id": "episode-2026-05-12-01",
            "title": "PEFT papers with stale baselines",
            "episode_type": "paper_roundup",
            "paper_ids": paper_ids,
            "episode_manifest_path": "episodes/2026-05-12/01_peft/manifest.json",
            "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
            "memory_note_path": "episodes/2026-05-12/01_peft/memory_note.md",
            "vocab_path": "data/memory/vocab.json",
            "cards_dir": "data/memory/cards",
            "candidate_card_paths": [],
            "input_paths": [
                "episodes/2026-05-12/01_peft/manifest.json",
                "episodes/2026-05-12/01_peft/script.json",
                "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
                "episodes/2026-05-12/01_peft/memory_note.md",
                "data/memory/vocab.json",
            ],
            "output_path": "episodes/2026-05-12/01_peft/memory_update.json",
        }

    def _research_ideas_job(self, paper_ids: list[str]) -> dict[str, object]:
        review_paths = [f"data/reviews/{paper_id}.json" for paper_id in paper_ids]
        return {
            "job_id": "episode-2026-05-12-01-research-ideas",
            "kind": "research_ideas",
            "episode_id": "episode-2026-05-12-01",
            "title": "PEFT papers with stale baselines",
            "episode_type": "paper_roundup",
            "paper_ids": paper_ids,
            "review_paths": review_paths,
            "input_paths": [
                "episodes/2026-05-12/01_peft/manifest.json",
                "episodes/2026-05-12/01_peft/script.json",
                "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
                *review_paths,
            ],
            "episode_manifest_path": "episodes/2026-05-12/01_peft/manifest.json",
            "source_output_path": "episodes/2026-05-12/01_peft/script.json",
            "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
            "output_path": "episodes/2026-05-12/01_peft/research_ideas.json",
            "research_ideas_markdown_path": "episodes/2026-05-12/01_peft/research_ideas.md",
        }

    def _write_job_manifests(
        self,
        root: Path,
        source_job: dict[str, object],
        memory_card_selection_job: dict[str, object],
        research_ideas_job: dict[str, object],
        memory_job: dict[str, object],
    ) -> None:
        manifests_dir = root / "agent_jobs" / "manifests"
        manifests_dir.mkdir(parents=True, exist_ok=True)
        (manifests_dir / "memory-card-selections.jsonl").write_text(
            json.dumps(memory_card_selection_job) + "\n",
            encoding="utf-8",
        )
        (manifests_dir / "source-dossiers.jsonl").write_text(json.dumps(source_job) + "\n", encoding="utf-8")
        (manifests_dir / "research-ideas.jsonl").write_text(
            json.dumps(research_ideas_job) + "\n",
            encoding="utf-8",
        )
        (manifests_dir / "memory-updates.jsonl").write_text(json.dumps(memory_job) + "\n", encoding="utf-8")

    def _substantive_dossier(self, paper_ids: list[str]) -> str:
        paper_lines = "\n".join(
            f"- {paper_id}: The review describes a concrete claim, evidence limits, and baseline pressure."
            for paper_id in paper_ids
        )
        filler = " ".join(
            [
                "This factual dossier compares claim strength, evidence maturity, missing baselines, ablation gaps, "
                "and podcast value without adding dialogue or host narration."
            ]
            * 40
        )
        return f"""## Episode Metadata

- Episode ID: episode-2026-05-12-01
- Papers: {', '.join(paper_ids)}

## Why These Papers Are Grouped

The papers are grouped because their adaptation claims depend on whether the empirical comparison is fair.

## Concise Thesis

The episode thesis is that compact adaptation claims need budget-matched baselines and direct ablations.

## Per-Paper Claim Versus Evidence

{paper_lines}

## Strongest Contributions

- The reviews identify concrete experiments rather than relying on abstract-only summaries.
- The grouping supports a comparison across evidence maturity and podcast value.

## Serious Weaknesses And Red Flags

- Several claims require stronger baselines before broad conclusions are justified.
- Narrow benchmark evidence leaves deployment and generalization questions open.

## Missing Baselines And Ablations

- Full fine-tuning under matched compute and parameter budgets.
- Seed variance, task-family sensitivity, and robustness checks.

## Comparison Axes

- Evidence maturity.
- Budget matching.
- Replication value.

## Verdict For The Listener

These papers are useful but incomplete. The listener should ask which comparison actually bears the claim.

## Source Notes And Local Input Paths

{paper_lines}

{filler}
"""

    def _source_output(self, paper_ids: list[str], review_paths: list[str]) -> dict[str, object]:
        return {
            "episode_id": "episode-2026-05-12-01",
            "title": "PEFT papers with stale baselines",
            "episode_type": "paper_roundup",
            "episode_angle": {
                "lead_angle": "Budget-matched PEFT evidence",
                "brief_summary": (
                    "This episode frames the papers around whether compact adaptation claims survive fair baselines, "
                    "direct ablations, and evidence that reaches the listener's decision."
                ),
                "secondary_angles": ["baseline freshness", "claim versus evidence"],
                "angle_reuse_decision": "rotate",
                "prior_episode_ids": [],
                "selection_rationale": (
                    "The current reviews support a baseline-centered frame more strongly than a generic "
                    "proxy critique, "
                    "because the paper claims hinge on comparison budget and ablation coverage."
                ),
                "supporting_papers": paper_ids,
                "what_to_vary_next_time": ["Do not force PEFT framing unless the next batch is comparison-driven."],
            },
            "research_dossier_markdown": self._substantive_dossier(paper_ids),
            "recommended_upload_sources": [],
            "citations": review_paths,
            "missing_inputs": [],
        }

    def _write_memory_card_selection_output(
        self,
        root: Path,
        memory_card_selection_job: dict[str, object],
    ) -> None:
        raw_review_paths = memory_card_selection_job.get("review_paths", [])
        review_paths = [str(path) for path in raw_review_paths] if isinstance(raw_review_paths, list) else []
        output = {
            "episode_id": "episode-2026-05-12-01",
            "title": "PEFT papers with stale baselines",
            "episode_type": "paper_roundup",
            "selected_cards": [],
            "rejected_cards": [],
            "missing_lens_candidates": [],
            "citations": review_paths,
            "missing_inputs": [],
        }
        output_path = root / str(memory_card_selection_job["output_path"])
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")

    def _write_source_outputs(self, root: Path, source_job: dict[str, object]) -> None:
        raw_paper_ids = source_job["paper_ids"]
        raw_review_paths = source_job["review_paths"]
        if not isinstance(raw_paper_ids, list) or not isinstance(raw_review_paths, list):
            raise TypeError("source job fixture needs list paper_ids and review_paths")
        paper_ids = [str(paper_id) for paper_id in raw_paper_ids]
        review_paths = [str(path) for path in raw_review_paths]
        output = self._source_output(paper_ids, review_paths)
        script_path = root / str(source_job["output_path"])
        bundle_path = root / str(source_job["bundle_output_path"])
        script_path.parent.mkdir(parents=True, exist_ok=True)
        bundle_path.parent.mkdir(parents=True, exist_ok=True)
        script_path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
        bundle_path.write_text(str(output["research_dossier_markdown"]), encoding="utf-8")
        handoff_path_for_bundle(bundle_path).write_text(render_notebooklm_handoff(source_job, output), encoding="utf-8")
        write_episode_angle_file(root, source_job, output)
        (root / str(source_job["memory_note_path"])).write_text(
            "# Memory Note\n\nNo durable memory update is required for this fixture.\n",
            encoding="utf-8",
        )

    def _write_memory_output(self, root: Path, memory_job: dict[str, object]) -> None:
        output = {
            "episode_id": "episode-2026-05-12-01",
            "updates": [],
            "proposed_new_tags": [],
            "no_update_reason": "No durable memory update is required for this test episode.",
            "citations": [memory_job["memory_note_path"], memory_job["bundle_output_path"]],
        }
        output_path = root / str(memory_job["output_path"])
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")

    def _research_ideas_output(self, paper_ids: list[str], review_paths: list[str]) -> dict[str, object]:
        return {
            "episode_id": "episode-2026-05-12-01",
            "title": "PEFT papers with stale baselines",
            "episode_type": "paper_roundup",
            "ideas": [
                {
                    "title": "Budget language as a claim diagnostic",
                    "seed_papers": paper_ids[:1],
                    "research_question": (
                        "When does comparison budget language carry an adaptation paper's claim?"
                    ),
                    "scenario": "A review table that compares adaptation claims across several papers.",
                    "why_it_is_interesting": (
                        "It makes an abstract critique portable without rerunning any paper's experiments."
                    ),
                    "serious_version": "Build a reusable claim-framing artifact across adaptation papers.",
                    "tractable_first_step": (
                        "Collect five adaptation claims and tag whether budget language carries the argument."
                    ),
                    "project_shape": "quick_probe",
                    "estimated_effort": "tiny",
                    "priority": "primary",
                    "citations": ["episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md", *review_paths],
                }
            ],
            "citations": ["episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md", *review_paths],
            "missing_inputs": [],
        }

    def _write_research_ideas_output(self, root: Path, research_ideas_job: dict[str, object]) -> None:
        raw_paper_ids = research_ideas_job["paper_ids"]
        raw_review_paths = research_ideas_job["review_paths"]
        if not isinstance(raw_paper_ids, list) or not isinstance(raw_review_paths, list):
            raise TypeError("research ideas job fixture needs list paper_ids and review_paths")
        paper_ids = [str(paper_id) for paper_id in raw_paper_ids]
        review_paths = [str(path) for path in raw_review_paths]
        output = self._research_ideas_output(paper_ids, review_paths)
        output_path = root / str(research_ideas_job["output_path"])
        markdown_path = root / str(research_ideas_job["research_ideas_markdown_path"])
        output_path.parent.mkdir(parents=True, exist_ok=True)
        markdown_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
        markdown_path.write_text(render_research_ideas_markdown(research_ideas_job, output), encoding="utf-8")

    def _write_valid_episode_outputs(
        self, root: Path, paper_ids: list[str]
    ) -> tuple[dict[str, object], dict[str, object], dict[str, object], dict[str, object]]:
        memory_card_selection_job = self._memory_card_selection_job(paper_ids)
        source_job = self._source_dossier_job(paper_ids)
        research_ideas_job = self._research_ideas_job(paper_ids)
        memory_job = self._memory_job(paper_ids)
        self._write_job_manifests(root, source_job, memory_card_selection_job, research_ideas_job, memory_job)
        self._write_memory_card_selection_output(root, memory_card_selection_job)
        self._write_source_outputs(root, source_job)
        self._write_research_ideas_output(root, research_ideas_job)
        self._write_memory_output(root, memory_job)
        return source_job, memory_card_selection_job, research_ideas_job, memory_job

    def _write_review_manifest(self, root: Path, paper_ids: list[str]) -> None:
        manifest_path = root / "agent_jobs" / "manifests" / "reviews.jsonl"
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(
            "".join(
                json.dumps(
                    {
                        "job_id": f"review-{paper_id}",
                        "kind": "review",
                        "paper_id": paper_id,
                        "input_paths": [],
                        "output_path": f"data/reviews/{paper_id}.json",
                    }
                )
                + "\n"
                for paper_id in paper_ids
            ),
            encoding="utf-8",
        )

    def test_plan_episode_jobs_runs_reviews_before_source_dossier(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_dir = root / "episodes" / "2026-05-12" / "01_peft"
            episode_dir.mkdir(parents=True)
            (episode_dir / "manifest.json").write_text(
                json.dumps(
                    {
                        "episode_id": "episode-2026-05-12-01",
                        "paper_ids": ["arxiv-2604.01694", "arxiv-2604.09999"],
                        "script_job_id": "episode-2026-05-12-01-dossier",
                    }
                ),
                encoding="utf-8",
            )

            plan = plan_episode_jobs("episodes/2026-05-12/01_peft", root=root)

            self.assertEqual(
                [step["job_id"] for step in plan],
                [
                    "review-arxiv-2604.01694",
                    "review-arxiv-2604.09999",
                    "episode-2026-05-12-01-memory-card-selection",
                    "episode-2026-05-12-01-dossier",
                    "episode-2026-05-12-01-research-ideas",
                    "episode-2026-05-12-01-promote-memory",
                ],
            )

    def test_plan_episode_jobs_can_stop_after_source_dossier(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_dir = root / "episodes" / "2026-05-12" / "01_peft"
            episode_dir.mkdir(parents=True)
            (episode_dir / "manifest.json").write_text(
                json.dumps(
                    {
                        "episode_id": "episode-2026-05-12-01",
                        "paper_ids": ["arxiv-2604.01694", "arxiv-2604.09999"],
                        "script_job_id": "episode-2026-05-12-01-dossier",
                    }
                ),
                encoding="utf-8",
            )

            plan = plan_episode_jobs("episodes/2026-05-12/01_peft", root=root, dossier_only=True)

            self.assertEqual(
                [step["job_id"] for step in plan],
                [
                    "review-arxiv-2604.01694",
                    "review-arxiv-2604.09999",
                    "episode-2026-05-12-01-memory-card-selection",
                    "episode-2026-05-12-01-dossier",
                ],
            )

    def test_validate_reviews_ready_rejects_placeholders_before_dossier_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            review_dir = root / "data" / "reviews"
            review_dir.mkdir(parents=True)
            (review_dir / "arxiv-2604.01694.json").write_text(
                json.dumps(
                    {
                        "paper_id": "arxiv-2604.01694",
                        "one_line_claim": "Review incomplete",
                        "strongest_point": "Review incomplete",
                        "weakest_point": "Review incomplete",
                        "research_score": 0,
                        "podcast_score": 0,
                        "verdict": "review_incomplete",
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ReviewReadinessError, "not production-ready"):
                validate_reviews_ready(root, ["arxiv-2604.01694"])

    def test_validate_reviews_ready_rejects_schema_shaped_but_empty_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            review_dir = root / "data" / "reviews"
            review_dir.mkdir(parents=True)
            (review_dir / "arxiv-2604.01694.json").write_text(
                json.dumps(
                    {
                        "paper_id": "wrong-paper-id",
                        "one_line_claim": "Thin claim.",
                        "what_they_tested": "Thin methods.",
                        "strongest_point": "Thin strength.",
                        "weakest_point": "Thin weakness.",
                        "missing_baselines": [],
                        "missing_ablations": [],
                        "red_flags": [],
                        "positive_signals": [],
                        "research_score": 0,
                        "podcast_score": 0,
                        "overclaim_score": 0,
                        "replication_interest": 0,
                        "verdict": "Thin verdict.",
                        "citations": [],
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ReviewReadinessError, "not production-ready"):
                validate_reviews_ready(root, ["arxiv-2604.01694"])

    def test_validate_reviews_ready_rejects_accidental_placeholder_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            review_dir = root / "data" / "reviews"
            review_dir.mkdir(parents=True)
            (review_dir / "arxiv-2604.01694.json").write_text(
                json.dumps(
                    {
                        "paper_id": "arxiv-2604.01694",
                        "one_line_claim": "The paper claims minor singular directions improve PEFT.",
                        "what_they_tested": "It compares minor, major, and random singular-vector adaptations.",
                        "strongest_point": "It directly ablates minor, major, and random directions.",
                        "weakest_point": "The central empirical comparison is too thin for an optimizer paper.",
                        "missing_baselines": ["Full fine-tuning under a matched compute budget."],
                        "missing_ablations": ["Seed variance across all reported tasks."],
                        "red_flags": [
                            "I have not yet read the paper inputs; this placeholder was emitted accidentally."
                        ],
                        "positive_signals": ["The central ablation directly targets the mechanism."],
                        "research_score": 4.5,
                        "podcast_score": 8.0,
                        "overclaim_score": 6.0,
                        "replication_interest": 7.0,
                        "verdict": "Flawed but interesting enough to discuss if the review foregrounds limits.",
                        "citations": ["Table 2 compares minor, major, and random directions."],
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ReviewReadinessError, "not production-ready"):
                validate_reviews_ready(root, ["arxiv-2604.01694"])

    def test_validate_reviews_ready_accepts_substantive_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            review_dir = root / "data" / "reviews"
            review_dir.mkdir(parents=True)
            (review_dir / "arxiv-2604.01694.json").write_text(
                json.dumps(
                    {
                        "paper_id": "arxiv-2604.01694",
                        "one_line_claim": "The paper claims minor singular directions improve PEFT.",
                        "what_they_tested": "It compares minor, major, and random singular-vector adaptations.",
                        "strongest_point": "It directly ablates minor, major, and random directions.",
                        "weakest_point": "The evaluation is too narrow to support broad claims.",
                        "missing_baselines": ["Full fine-tuning under a matched compute budget."],
                        "missing_ablations": ["Seed variance across all reported tasks."],
                        "red_flags": ["The benchmark mix is too narrow for the headline claim."],
                        "positive_signals": ["The central ablation directly targets the mechanism."],
                        "research_score": 4.5,
                        "podcast_score": 8.0,
                        "overclaim_score": 6.0,
                        "replication_interest": 7.0,
                        "verdict": "Flawed but interesting enough to discuss if the review foregrounds limits.",
                        "citations": ["Table 2 compares minor, major, and random directions."],
                    }
                ),
                encoding="utf-8",
            )

            validate_reviews_ready(root, ["arxiv-2604.01694"])

    def test_validate_reviews_ready_accepts_substantive_placeholder_critique(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            review_dir = root / "data" / "reviews"
            review_dir.mkdir(parents=True)
            (review_dir / "arxiv-2604.01694.json").write_text(
                json.dumps(
                    {
                        "paper_id": "arxiv-2604.01694",
                        "one_line_claim": "The paper claims minor singular directions improve PEFT.",
                        "what_they_tested": "It compares minor, major, and random singular-vector adaptations.",
                        "strongest_point": "It directly ablates minor, major, and random directions.",
                        "weakest_point": "The central empirical comparison is too thin for an optimizer paper.",
                        "missing_baselines": [
                            "A production placeholder replacement baseline that keeps token budget fixed."
                        ],
                        "missing_ablations": ["Seed variance across all reported tasks."],
                        "red_flags": ["The benchmark mix is too narrow for the headline claim."],
                        "positive_signals": ["The central ablation directly targets the mechanism."],
                        "research_score": 4.5,
                        "podcast_score": 8.0,
                        "overclaim_score": 6.0,
                        "replication_interest": 7.0,
                        "verdict": "Flawed but interesting enough to discuss if the review foregrounds limits.",
                        "citations": ["Table 2 compares minor, major, and random directions."],
                    }
                ),
                encoding="utf-8",
            )

            validate_reviews_ready(root, ["arxiv-2604.01694"])

    def test_validate_reviews_ready_accepts_too_thin_as_substantive_critique(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            review_dir = root / "data" / "reviews"
            review_dir.mkdir(parents=True)
            (review_dir / "arxiv-2604.01694.json").write_text(
                json.dumps(
                    {
                        "paper_id": "arxiv-2604.01694",
                        "one_line_claim": "The paper claims minor singular directions improve PEFT.",
                        "what_they_tested": "It compares minor, major, and random singular-vector adaptations.",
                        "strongest_point": "It directly ablates minor, major, and random directions.",
                        "weakest_point": "The central empirical comparison is too thin for an optimizer paper.",
                        "missing_baselines": ["Full fine-tuning under a matched compute budget."],
                        "missing_ablations": ["Seed variance across all reported tasks."],
                        "red_flags": ["The benchmark mix is too narrow for the headline claim."],
                        "positive_signals": ["The central ablation directly targets the mechanism."],
                        "research_score": 4.5,
                        "podcast_score": 8.0,
                        "overclaim_score": 6.0,
                        "replication_interest": 7.0,
                        "verdict": "Flawed but interesting enough to discuss if the review foregrounds limits.",
                        "citations": ["Table 2 compares minor, major, and random directions."],
                    }
                ),
                encoding="utf-8",
            )

            validate_reviews_ready(root, ["arxiv-2604.01694"])

    def test_run_episode_resumes_by_skipping_existing_valid_reviews(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_dir = root / "episodes" / "2026-05-12" / "01_peft"
            episode_dir.mkdir(parents=True)
            (episode_dir / "manifest.json").write_text(
                json.dumps(
                    {
                        "episode_id": "episode-2026-05-12-01",
                        "paper_ids": ["arxiv-2604.01694", "arxiv-2604.09999"],
                        "script_job_id": "episode-2026-05-12-01-dossier",
                    }
                ),
                encoding="utf-8",
            )
            self._write_substantive_review(root, "arxiv-2604.01694")

            def fake_run_job(manifest: Path, job_id: str, agent: str, *, root: Path) -> list[str]:
                if job_id == "review-arxiv-2604.09999":
                    self._write_substantive_review(root, "arxiv-2604.09999")
                return [str(manifest), job_id, agent]

            with patch("paper_radio.episodes.runner.run_job", side_effect=fake_run_job):
                commands = run_episode("episodes/2026-05-12/01_peft", "codex", root=root)

            self.assertEqual(
                [command[1] for command in commands],
                [
                    "review-arxiv-2604.09999",
                    "episode-2026-05-12-01-memory-card-selection",
                    "episode-2026-05-12-01-dossier",
                    "episode-2026-05-12-01-research-ideas",
                    "episode-2026-05-12-01-promote-memory",
                ],
            )

    def test_run_episode_resumes_by_skipping_existing_valid_episode_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = ["arxiv-2604.01694"]
            self._write_episode_manifest(root, paper_ids)
            self._write_substantive_review(root, paper_ids[0])
            self._write_valid_episode_outputs(root, paper_ids)

            def fail_run_job(*args, **kwargs):
                raise AssertionError("valid episode-level outputs should be reused")

            with patch("paper_radio.episodes.runner.run_job", side_effect=fail_run_job):
                commands = run_episode("episodes/2026-05-12/01_peft", "codex", root=root)

            self.assertEqual(commands, [])

    def test_fully_resumed_episode_records_reused_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = ["arxiv-2604.01694"]
            self._write_episode_manifest(root, paper_ids)
            self._write_substantive_review(root, paper_ids[0])
            self._write_review_manifest(root, paper_ids)
            self._write_valid_episode_outputs(root, paper_ids)

            recorder = AgentUsageRecorder(root)
            with (
                activate_agent_usage(recorder),
                patch(
                    "paper_radio.episodes.runner.run_job",
                    side_effect=AssertionError("fully resumed episode should not execute jobs"),
                ),
            ):
                _ensure_reviews(root, paper_ids, "codex")
                commands = run_episode("episodes/2026-05-12/01_peft", "codex", root=root)

            records = load_jsonl(recorder.usage_log_path)
            self.assertEqual(commands, [])
            self.assertEqual(
                [(record["job_id"], record["kind"], record["status"]) for record in records],
                [
                    ("review-arxiv-2604.01694", "review", "reused"),
                    (
                        "episode-2026-05-12-01-memory-card-selection",
                        "memory_card_selection",
                        "reused",
                    ),
                    ("episode-2026-05-12-01-dossier", "source_dossier", "reused"),
                    ("episode-2026-05-12-01-research-ideas", "research_ideas", "reused"),
                    ("episode-2026-05-12-01-promote-memory", "promote_memory", "reused"),
                ],
            )

    def test_daily_episode_run_does_not_record_selected_reviews_twice(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = ["arxiv-2604.01694"]
            self._write_episode_manifest(root, paper_ids)
            self._write_substantive_review(root, paper_ids[0])
            self._write_review_manifest(root, paper_ids)
            self._write_valid_episode_outputs(root, paper_ids)

            recorder = AgentUsageRecorder(root)
            with (
                activate_agent_usage(recorder),
                patch(
                    "paper_radio.episodes.runner.run_job",
                    side_effect=AssertionError("fully resumed episode should not execute jobs"),
                ),
            ):
                commands = run_episode(
                    "episodes/2026-05-12/01_peft",
                    "codex",
                    root=root,
                    reviews_already_recorded=True,
                )

            records = load_jsonl(recorder.usage_log_path)
            self.assertEqual(commands, [])
            self.assertEqual(
                [record["kind"] for record in records],
                [
                    "memory_card_selection",
                    "source_dossier",
                    "research_ideas",
                    "promote_memory",
                ],
            )

    def test_nested_episode_validation_does_not_reclassify_executed_review_as_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = ["arxiv-2604.01694"]
            self._write_episode_manifest(root, paper_ids)
            self._write_substantive_review(root, paper_ids[0])
            self._write_review_manifest(root, paper_ids)
            self._write_valid_episode_outputs(root, paper_ids)
            review_manifest = root / "agent_jobs" / "manifests" / "reviews.jsonl"
            review_job = load_jsonl(review_manifest)[0]

            recorder = AgentUsageRecorder(root)
            recorder.record_executed_job(
                job=review_job,
                manifest_path=review_manifest,
                agent="codex",
                model="gpt-5.6-sol",
                stdout="",
                stderr="",
                returncode=0,
                elapsed_seconds=1.0,
            )
            with (
                activate_agent_usage(recorder),
                patch(
                    "paper_radio.episodes.runner.run_job",
                    side_effect=AssertionError("current nested episode should not execute jobs"),
                ),
            ):
                commands = run_episode("episodes/2026-05-12/01_peft", "codex", root=root)

            records = load_jsonl(recorder.usage_log_path)
            review_records = [record for record in records if record["kind"] == "review"]
            self.assertEqual(commands, [])
            self.assertEqual(len(review_records), 1)
            self.assertEqual(review_records[0]["status"], "executed")

    def test_run_episode_repairs_missing_source_side_effects_without_rerunning_dossier(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = ["arxiv-2604.01694"]
            self._write_episode_manifest(root, paper_ids)
            self._write_substantive_review(root, paper_ids[0])
            self._write_valid_episode_outputs(root, paper_ids)
            (root / "episodes" / "2026-05-12" / "01_peft" / "memory_note.md").unlink()
            angle_index = series_angle_index_path(root)
            if angle_index.exists():
                angle_index.unlink()

            def fail_run_job(*args, **kwargs):
                raise AssertionError("valid dossier output should repair side effects without rerunning")

            with patch("paper_radio.episodes.runner.run_job", side_effect=fail_run_job):
                commands = run_episode("episodes/2026-05-12/01_peft", "codex", root=root)

            self.assertEqual(commands, [])
            self.assertTrue((root / "episodes" / "2026-05-12" / "01_peft" / "memory_note.md").exists())
            self.assertEqual(
                [row["episode_id"] for row in load_jsonl(angle_index)],
                ["episode-2026-05-12-01"],
            )

    def test_run_episode_reruns_when_source_output_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = ["arxiv-2604.01694"]
            self._write_episode_manifest(root, paper_ids)
            self._write_substantive_review(root, paper_ids[0])
            memory_card_selection_job = self._memory_card_selection_job(paper_ids)
            source_job = self._source_dossier_job(paper_ids)
            research_ideas_job = self._research_ideas_job(paper_ids)
            memory_job = self._memory_job(paper_ids)
            self._write_job_manifests(root, source_job, memory_card_selection_job, research_ideas_job, memory_job)

            def fake_run_job(manifest: Path, job_id: str, agent: str, *, root: Path) -> list[str]:
                if job_id == memory_card_selection_job["job_id"]:
                    self._write_memory_card_selection_output(root, memory_card_selection_job)
                elif job_id == source_job["job_id"]:
                    self._write_source_outputs(root, source_job)
                elif job_id == research_ideas_job["job_id"]:
                    self._write_research_ideas_output(root, research_ideas_job)
                elif job_id == memory_job["job_id"]:
                    self._write_memory_output(root, memory_job)
                return [str(manifest), job_id, agent]

            with patch("paper_radio.episodes.runner.run_job", side_effect=fake_run_job):
                commands = run_episode("episodes/2026-05-12/01_peft", "codex", root=root)

            self.assertEqual(
                [command[1] for command in commands],
                [
                    "episode-2026-05-12-01-memory-card-selection",
                    "episode-2026-05-12-01-dossier",
                    "episode-2026-05-12-01-research-ideas",
                    "episode-2026-05-12-01-promote-memory",
                ],
            )
            self.assertTrue((root / "episodes" / "2026-05-12" / "01_peft" / "script.json").exists())

    def test_run_episode_dossier_only_stops_after_missing_source_output_is_generated(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = ["arxiv-2604.01694"]
            self._write_episode_manifest(root, paper_ids)
            self._write_substantive_review(root, paper_ids[0])
            memory_card_selection_job = self._memory_card_selection_job(paper_ids)
            source_job = self._source_dossier_job(paper_ids)
            research_ideas_job = self._research_ideas_job(paper_ids)
            memory_job = self._memory_job(paper_ids)
            self._write_job_manifests(root, source_job, memory_card_selection_job, research_ideas_job, memory_job)

            def fake_run_job(manifest: Path, job_id: str, agent: str, *, root: Path) -> list[str]:
                if job_id == memory_card_selection_job["job_id"]:
                    self._write_memory_card_selection_output(root, memory_card_selection_job)
                elif job_id == source_job["job_id"]:
                    self._write_source_outputs(root, source_job)
                else:
                    raise AssertionError("dossier-only run should not execute post-dossier jobs")
                return [str(manifest), job_id, agent]

            with patch("paper_radio.episodes.runner.run_job", side_effect=fake_run_job):
                commands = run_episode("episodes/2026-05-12/01_peft", "codex", root=root, dossier_only=True)

            episode_dir = root / "episodes" / "2026-05-12" / "01_peft"
            self.assertEqual(
                [command[1] for command in commands],
                ["episode-2026-05-12-01-memory-card-selection", "episode-2026-05-12-01-dossier"],
            )
            self.assertTrue((episode_dir / "script.json").exists())
            self.assertFalse((episode_dir / "research_ideas.json").exists())
            self.assertFalse((episode_dir / "memory_update.json").exists())

    def test_run_episode_dossier_only_reuses_current_source_output_without_memory_manifests(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = ["arxiv-2604.01694"]
            self._write_episode_manifest(root, paper_ids)
            self._write_substantive_review(root, paper_ids[0])
            memory_card_selection_job = self._memory_card_selection_job(paper_ids)
            source_job = self._source_dossier_job(paper_ids)
            manifests_dir = root / "agent_jobs" / "manifests"
            manifests_dir.mkdir(parents=True, exist_ok=True)
            (manifests_dir / "memory-card-selections.jsonl").write_text(
                json.dumps(memory_card_selection_job) + "\n",
                encoding="utf-8",
            )
            (manifests_dir / "source-dossiers.jsonl").write_text(json.dumps(source_job) + "\n", encoding="utf-8")
            self._write_memory_card_selection_output(root, memory_card_selection_job)
            self._write_source_outputs(root, source_job)

            def fail_run_job(*args, **kwargs):
                raise AssertionError("current dossier-only outputs should be reused")

            with patch("paper_radio.episodes.runner.run_job", side_effect=fail_run_job):
                commands = run_episode("episodes/2026-05-12/01_peft", "codex", root=root, dossier_only=True)

            episode_dir = root / "episodes" / "2026-05-12" / "01_peft"
            self.assertEqual(commands, [])
            self.assertFalse((episode_dir / "research_ideas.json").exists())
            self.assertFalse((episode_dir / "memory_update.json").exists())

    def test_run_episode_reruns_when_research_ideas_output_is_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = ["arxiv-2604.01694"]
            self._write_episode_manifest(root, paper_ids)
            self._write_substantive_review(root, paper_ids[0])
            self._write_valid_episode_outputs(root, paper_ids)
            ideas_path = root / "episodes" / "2026-05-12" / "01_peft" / "research_ideas.json"
            ideas_path.unlink()
            research_ideas_job = self._research_ideas_job(paper_ids)

            def fake_run_job(manifest: Path, job_id: str, agent: str, *, root: Path) -> list[str]:
                if job_id == research_ideas_job["job_id"]:
                    self._write_research_ideas_output(root, research_ideas_job)
                return [str(manifest), job_id, agent]

            with patch("paper_radio.episodes.runner.run_job", side_effect=fake_run_job):
                commands = run_episode("episodes/2026-05-12/01_peft", "codex", root=root)

            self.assertEqual([command[1] for command in commands], ["episode-2026-05-12-01-research-ideas"])
            self.assertTrue(ideas_path.exists())

    def test_run_episode_repairs_stale_angle_index_without_rerunning_dossier(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = ["arxiv-2604.01694"]
            self._write_episode_manifest(root, paper_ids)
            self._write_substantive_review(root, paper_ids[0])
            self._write_valid_episode_outputs(root, paper_ids)
            angle_index = series_angle_index_path(root)
            angle_index.parent.mkdir(parents=True, exist_ok=True)
            angle_index.write_text(
                json.dumps({"episode_id": "episode-2026-05-12-01", "lead_angle": "Stale angle"}) + "\n",
                encoding="utf-8",
            )

            def fail_run_job(*args, **kwargs):
                raise AssertionError("stale generated index should repair without rerunning")

            with patch("paper_radio.episodes.runner.run_job", side_effect=fail_run_job):
                commands = run_episode("episodes/2026-05-12/01_peft", "codex", root=root)

            self.assertEqual(commands, [])
            self.assertEqual(load_jsonl(angle_index)[0]["lead_angle"], "Budget-matched PEFT evidence")

    def test_run_episode_repairs_missing_angle_sidecar_without_rerunning_dossier(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = ["arxiv-2604.01694"]
            self._write_episode_manifest(root, paper_ids)
            self._write_substantive_review(root, paper_ids[0])
            self._write_valid_episode_outputs(root, paper_ids)
            angle_path = root / "episodes" / "2026-05-12" / "01_peft" / "episode_angle.json"
            angle_path.unlink()

            def fail_run_job(*args, **kwargs):
                raise AssertionError("valid script.json should repair missing angle sidecar without rerunning")

            with patch("paper_radio.episodes.runner.run_job", side_effect=fail_run_job):
                commands = run_episode("episodes/2026-05-12/01_peft", "codex", root=root)

            self.assertEqual(commands, [])
            self.assertTrue(angle_path.exists())

    def test_run_episode_repairs_corrupt_angle_index_without_rerunning_dossier(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = ["arxiv-2604.01694"]
            self._write_episode_manifest(root, paper_ids)
            self._write_substantive_review(root, paper_ids[0])
            self._write_valid_episode_outputs(root, paper_ids)
            angle_index = series_angle_index_path(root)
            angle_index.parent.mkdir(parents=True, exist_ok=True)
            angle_index.write_text("{not valid json\n", encoding="utf-8")

            def fail_run_job(*args, **kwargs):
                raise AssertionError("valid dossier output should repair corrupt angle index without rerunning")

            with patch("paper_radio.episodes.runner.run_job", side_effect=fail_run_job):
                commands = run_episode("episodes/2026-05-12/01_peft", "codex", root=root)

            self.assertEqual(commands, [])
            self.assertEqual(
                [row["episode_id"] for row in load_jsonl(angle_index)],
                ["episode-2026-05-12-01"],
            )
            self.assertTrue(angle_index.with_suffix(angle_index.suffix + ".corrupt").exists())

    def test_run_episode_reports_manual_dossier_drift_without_rerunning(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = ["arxiv-2604.01694"]
            self._write_episode_manifest(root, paper_ids)
            self._write_substantive_review(root, paper_ids[0])
            self._write_valid_episode_outputs(root, paper_ids)
            bundle_path = (
                root
                / "episodes"
                / "2026-05-12"
                / "01_peft"
                / "notebooklm_bundle"
                / "research_dossier.md"
            )
            bundle_path.write_text(bundle_path.read_text(encoding="utf-8") + "\nManual typo fix.\n", encoding="utf-8")

            def fail_run_job(*args, **kwargs):
                raise AssertionError("manual drift should stop before rerunning jobs")

            with patch("paper_radio.episodes.runner.run_job", side_effect=fail_run_job):
                with self.assertRaisesRegex(RuntimeError, "Generated artifact drift"):
                    run_episode("episodes/2026-05-12/01_peft", "codex", root=root)

            self.assertIn("Manual typo fix.", bundle_path.read_text(encoding="utf-8"))

    def test_run_episode_refreshes_episode_outputs_when_a_review_reruns(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = ["arxiv-2604.01694", "arxiv-2604.09999"]
            self._write_episode_manifest(root, paper_ids)
            self._write_substantive_review(root, "arxiv-2604.01694")
            self._write_valid_episode_outputs(root, paper_ids)

            def fake_run_job(manifest: Path, job_id: str, agent: str, *, root: Path) -> list[str]:
                if job_id == "review-arxiv-2604.09999":
                    self._write_substantive_review(root, "arxiv-2604.09999")
                return [str(manifest), job_id, agent]

            with patch("paper_radio.episodes.runner.run_job", side_effect=fake_run_job):
                commands = run_episode("episodes/2026-05-12/01_peft", "codex", root=root)

            self.assertEqual(
                [command[1] for command in commands],
                [
                    "review-arxiv-2604.09999",
                    "episode-2026-05-12-01-memory-card-selection",
                    "episode-2026-05-12-01-dossier",
                    "episode-2026-05-12-01-research-ideas",
                    "episode-2026-05-12-01-promote-memory",
                ],
            )

    def test_run_episode_refreshes_episode_outputs_when_review_file_is_newer_than_dossier(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = ["arxiv-2604.01694"]
            self._write_episode_manifest(root, paper_ids)
            self._write_substantive_review(root, paper_ids[0])
            self._write_valid_episode_outputs(root, paper_ids)
            review_path = root / "data" / "reviews" / f"{paper_ids[0]}.json"
            future = time.time() + 10
            os.utime(review_path, (future, future))

            def fake_run_job(manifest: Path, job_id: str, agent: str, *, root: Path) -> list[str]:
                return [str(manifest), job_id, agent]

            with patch("paper_radio.episodes.runner.run_job", side_effect=fake_run_job):
                commands = run_episode("episodes/2026-05-12/01_peft", "codex", root=root)

            self.assertEqual(
                [command[1] for command in commands],
                [
                    "episode-2026-05-12-01-memory-card-selection",
                    "episode-2026-05-12-01-dossier",
                    "episode-2026-05-12-01-research-ideas",
                    "episode-2026-05-12-01-promote-memory",
                ],
            )

    def test_run_episode_reports_corrupt_episode_job_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = ["arxiv-2604.01694"]
            self._write_episode_manifest(root, paper_ids)
            self._write_substantive_review(root, paper_ids[0])
            manifests_dir = root / "agent_jobs" / "manifests"
            manifests_dir.mkdir(parents=True)
            (manifests_dir / "memory-card-selections.jsonl").write_text("{not valid json\n", encoding="utf-8")
            (manifests_dir / "source-dossiers.jsonl").write_text("{not valid json\n", encoding="utf-8")

            with self.assertRaisesRegex(RuntimeError, "Cannot read episode job manifest"):
                run_episode("episodes/2026-05-12/01_peft", "codex", root=root)

    def test_run_episode_reports_malformed_episode_job_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper_ids = ["arxiv-2604.01694"]
            self._write_episode_manifest(root, paper_ids)
            self._write_substantive_review(root, paper_ids[0])
            memory_card_selection_job = self._memory_card_selection_job(paper_ids)
            source_job = self._source_dossier_job(paper_ids)
            research_ideas_job = self._research_ideas_job(paper_ids)
            memory_job = self._memory_job(paper_ids)
            source_job.pop("bundle_output_path")
            self._write_job_manifests(root, source_job, memory_card_selection_job, research_ideas_job, memory_job)
            self._write_memory_card_selection_output(root, memory_card_selection_job)

            with self.assertRaisesRegex(RuntimeError, "missing required field"):
                run_episode("episodes/2026-05-12/01_peft", "codex", root=root)


if __name__ == "__main__":
    unittest.main()
