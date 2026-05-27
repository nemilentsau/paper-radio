import json
import tempfile
import unittest
from pathlib import Path

from paper_radio.memory.cards import (
    MemoryValidationError,
    apply_memory_update_record,
    ensure_memory_scaffold,
    parse_card_frontmatter,
    validate_memory_update_record,
)
from paper_radio.memory.context import build_memory_context
from paper_radio.memory.notes import write_memory_note
from paper_radio.memory.selection import (
    MemoryCardSelectionError,
    build_memory_card_index,
    validate_memory_card_selection_record,
)

CARD_BODY = (
    "This card captures a reusable evaluation pattern rather than a single paper summary. "
    "The current episode shows that benchmark claims become more useful when the dossier separates the stated "
    "headline from the actual evidence, names the missing comparisons, and records whether the paper is valuable "
    "for critique even when the research score is modest. Future episodes should use this card as framing only: "
    "it can remind the reviewer to inspect baseline freshness, benchmark coverage, ablations, contamination risk, "
    "and whether a popular result is actually measuring the capability it claims to measure. It should not be used "
    "as evidence about any new paper unless the new paper's own sources and review record support the connection."
)


def memory_job() -> dict[str, object]:
    return {
        "job_id": "episode-2026-05-12-01-promote-memory",
        "kind": "promote_memory",
        "episode_id": "episode-2026-05-12-01",
        "memory_note_path": "episodes/2026-05-12/01_peft/memory_note.md",
        "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
        "output_path": "episodes/2026-05-12/01_peft/memory_update.json",
    }


def memory_update() -> dict[str, object]:
    return {
        "episode_id": "episode-2026-05-12-01",
        "updates": [
            {
                "action": "create",
                "card_path": "data/memory/cards/benchmark/baseline-freshness.md",
                "card_type": "benchmark",
                "tags": ["baseline-freshness"],
                "aliases": ["stale baselines"],
                "evidence": ["episode-2026-05-12-01"],
                "updated_at": "2026-05-12",
                "one_line": "Use when adaptation claims depend on stale or incomplete baseline comparisons.",
                "use_when": ["A paper's main claim rests on baseline freshness or comparison coverage."],
                "do_not_use_when": ["The paper is not making a comparative benchmark or method-quality claim."],
                "review_questions": ["Which baseline would most directly change the paper's conclusion?"],
                "body_markdown": CARD_BODY,
                "changelog_entry": "- 2026-05-12: initial card from episode-2026-05-12-01",
            }
        ],
        "proposed_new_tags": [
            {
                "tag": "baseline-freshness",
                "aliases": ["stale baselines"],
                "rationale": "Reusable benchmark tag for episodes that critique stale or incomplete baselines.",
            }
        ],
        "no_update_reason": "",
        "citations": [
            "episodes/2026-05-12/01_peft/memory_note.md",
            "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
        ],
    }


class MemoryTest(unittest.TestCase):
    def test_write_memory_note_extracts_dossier_sections_and_review_signals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            review_dir = root / "data" / "reviews"
            review_dir.mkdir(parents=True)
            (review_dir / "arxiv-2604.01694.json").write_text(
                json.dumps(
                    {
                        "paper_id": "arxiv-2604.01694",
                        "one_line_claim": "The paper claims better adaptation from minor directions.",
                        "research_score": 4.5,
                        "podcast_score": 8.0,
                        "verdict": "Useful as a critique of narrow PEFT evidence.",
                    }
                ),
                encoding="utf-8",
            )
            job = {
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "comparison",
                "paper_ids": ["arxiv-2604.01694"],
                "review_paths": ["data/reviews/arxiv-2604.01694.json"],
                "output_path": "episodes/2026-05-12/01_peft/script.json",
                "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
            }
            output = {
                "research_dossier_markdown": (
                    "## Episode Metadata\n\nmetadata\n\n"
                    "## Concise Thesis\n\nThe episode is about stale PEFT baselines.\n\n"
                    "## Verdict For The Listener\n\nListen for claim versus evidence gaps.\n\n"
                    "## Source Notes And Local Input Paths\n\npaths"
                )
            }

            path = write_memory_note(root, job, output)

            note = path.read_text(encoding="utf-8")
            self.assertIn("The episode is about stale PEFT baselines.", note)
            self.assertIn("Listen for claim versus evidence gaps.", note)
            self.assertIn("research 4.5, podcast 8.0", note)

    def test_apply_memory_update_writes_vocab_and_card(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ensure_memory_scaffold(root)
            output = memory_update()

            written = apply_memory_update_record(memory_job(), output, root)

            self.assertEqual(written, [root / "data" / "memory" / "cards" / "benchmark" / "baseline-freshness.md"])
            vocab = json.loads((root / "data" / "memory" / "vocab.json").read_text(encoding="utf-8"))
            self.assertIn("baseline-freshness", vocab["tags"])
            card_text = written[0].read_text(encoding="utf-8")
            frontmatter = parse_card_frontmatter(card_text)
            self.assertEqual(frontmatter["type"], "benchmark")
            self.assertEqual(frontmatter["tags"], ["baseline-freshness"])
            self.assertEqual(
                frontmatter["one_line"],
                "Use when adaptation claims depend on stale or incomplete baseline comparisons.",
            )
            self.assertEqual(
                frontmatter["review_questions"],
                ["Which baseline would most directly change the paper's conclusion?"],
            )
            self.assertEqual(frontmatter["evidence"], ["episode-2026-05-12-01"])
            self.assertIn("## Changelog", card_text)

    def test_validate_memory_update_rejects_unproposed_tags(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ensure_memory_scaffold(root)
            output = memory_update()
            output["proposed_new_tags"] = []

            with self.assertRaisesRegex(MemoryValidationError, "not in vocab or proposed_new_tags"):
                validate_memory_update_record(memory_job(), output, root)

    def test_build_memory_card_index_summarizes_cards_for_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            apply_memory_update_record(memory_job(), memory_update(), root)

            entries = build_memory_card_index(root)

            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0].card_id, "baseline-freshness")
            self.assertEqual(entries[0].card_path, "data/memory/cards/benchmark/baseline-freshness.md")
            self.assertEqual(
                entries[0].one_line,
                "Use when adaptation claims depend on stale or incomplete baseline comparisons.",
            )
            self.assertEqual(
                entries[0].use_when,
                ["A paper's main claim rests on baseline freshness or comparison coverage."],
            )

    def test_validate_memory_card_selection_rejects_unknown_selected_card(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            apply_memory_update_record(memory_job(), memory_update(), root)
            job = {
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "comparison",
                "review_paths": ["data/reviews/arxiv-2604.01694.json"],
                "candidate_card_paths": ["data/memory/cards/benchmark/baseline-freshness.md"],
            }
            output = {
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "comparison",
                "selected_cards": [
                    {
                        "card_id": "missing-card",
                        "card_path": "data/memory/cards/benchmark/missing-card.md",
                        "reason": "The current reviews clearly need this missing benchmark lens.",
                        "confidence": "high",
                    }
                ],
                "rejected_cards": [],
                "missing_lens_candidates": [],
                "citations": [
                    "data/reviews/arxiv-2604.01694.json",
                    "data/memory/cards/benchmark/missing-card.md",
                ],
                "missing_inputs": [],
            }

            with self.assertRaisesRegex(MemoryCardSelectionError, "unknown card_path"):
                validate_memory_card_selection_record(job, output, root)

    def test_build_memory_context_injects_only_selected_cards_and_recent_dossiers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            apply_memory_update_record(memory_job(), memory_update(), root)
            other_update = memory_update()
            updates = other_update["updates"]
            if not isinstance(updates, list):
                raise AssertionError("memory update fixture must contain update rows")
            other_card = updates[0]
            if not isinstance(other_card, dict):
                raise AssertionError("memory update fixture row must be an object")
            other_card["card_path"] = "data/memory/cards/red-flag/proxy-workflow-validation.md"
            other_card["card_type"] = "red-flag"
            other_card["tags"] = ["proxy-workflow-validation"]
            other_card["one_line"] = "Use when a workflow claim is validated only by a proxy metric."
            other_card["use_when"] = ["A paper claims workflow value from proxy benchmark evidence."]
            other_card["do_not_use_when"] = ["The paper only makes a narrow mechanism claim."]
            other_card["review_questions"] = ["What is the measured unit and what is the action unit?"]
            other_update["proposed_new_tags"] = [
                {
                    "tag": "proxy-workflow-validation",
                    "aliases": ["workflow proxy"],
                    "rationale": "Reusable red-flag tag for workflow claims validated by proxy metrics.",
                }
            ]
            apply_memory_update_record(memory_job(), other_update, root)
            review_dir = root / "data" / "reviews"
            review_dir.mkdir(parents=True)
            (review_dir / "arxiv-2604.01694.json").write_text(
                json.dumps(
                    {
                        "paper_id": "arxiv-2604.01694",
                        "one_line_claim": "The key issue is stale baselines and baseline freshness.",
                    }
                ),
                encoding="utf-8",
            )
            selection_path = root / "episodes" / "2026-05-12" / "01_peft" / "memory_card_selection.json"
            selection_path.parent.mkdir(parents=True)
            selection_path.write_text(
                json.dumps(
                    {
                        "episode_id": "episode-2026-05-12-01",
                        "title": "Baseline freshness roundup",
                        "episode_type": "comparison",
                        "selected_cards": [
                            {
                                "card_id": "baseline-freshness",
                                "card_path": "data/memory/cards/benchmark/baseline-freshness.md",
                                "reason": "The current review centers on stale baselines.",
                                "confidence": "high",
                            }
                        ],
                        "rejected_cards": [
                            {
                                "card_id": "proxy-workflow-validation",
                                "card_path": "data/memory/cards/red-flag/proxy-workflow-validation.md",
                                "reason": "The reviewed paper does not make a workflow-deployment claim.",
                            }
                        ],
                        "missing_lens_candidates": [],
                        "citations": [
                            "data/reviews/arxiv-2604.01694.json",
                            "data/memory/cards/benchmark/baseline-freshness.md",
                        ],
                        "missing_inputs": [],
                    }
                ),
                encoding="utf-8",
            )
            prior_dossier = root / "episodes" / "2026-05-10" / "01_prior" / "notebooklm_bundle" / "research_dossier.md"
            prior_dossier.parent.mkdir(parents=True)
            prior_dossier.write_text(
                "## Concise Thesis\n\nPrior thesis about evaluation drift.\n\n"
                "## Verdict For The Listener\n\nPrior verdict about benchmark caution.\n",
                encoding="utf-8",
            )
            job = {
                "title": "Baseline freshness roundup",
                "episode_type": "comparison",
                "paper_ids": ["arxiv-2604.01694"],
                "review_paths": ["data/reviews/arxiv-2604.01694.json"],
                "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
                "memory_card_selection_path": "episodes/2026-05-12/01_peft/memory_card_selection.json",
            }

            context = build_memory_context(root, job)

            self.assertIn("baseline-freshness.md", context)
            self.assertIn("The current review centers on stale baselines.", context)
            self.assertNotIn("proxy-workflow-validation.md", context)
            self.assertIn("Prior thesis about evaluation drift.", context)
            self.assertIn("Memory is framing guidance, not evidence", context)


if __name__ == "__main__":
    unittest.main()
