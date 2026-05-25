import json
import tempfile
import unittest
from pathlib import Path
from typing import Any, cast

from paper_radio.episodes.research_ideas import render_research_ideas_markdown
from paper_radio.validation.outputs import (
    OutputValidationError,
    validate_research_ideas_files,
    validate_research_ideas_record,
)


def research_ideas_job() -> dict[str, object]:
    return {
        "job_id": "episode-2026-05-12-01-research-ideas",
        "kind": "research_ideas",
        "episode_id": "episode-2026-05-12-01",
        "title": "Medical LLM ethics roundup",
        "episode_type": "frontier_ml_roundup",
        "paper_ids": ["arxiv-2605.18738"],
        "review_paths": ["data/reviews/arxiv-2605.18738.json"],
        "bundle_output_path": "episodes/2026-05-12/01_ethics/notebooklm_bundle/research_dossier.md",
        "output_path": "episodes/2026-05-12/01_ethics/research_ideas.json",
        "research_ideas_markdown_path": "episodes/2026-05-12/01_ethics/research_ideas.md",
    }


def valid_research_ideas_output() -> dict[str, object]:
    return {
        "episode_id": "episode-2026-05-12-01",
        "title": "Medical LLM ethics roundup",
        "episode_type": "frontier_ml_roundup",
        "ideas": [
            {
                "title": "LLM philosophy-to-policy",
                "seed_papers": ["arxiv-2605.18738"],
                "research_question": (
                    "How do abstract ethics values become institutional defaults when a model recommends action?"
                ),
                "scenario": (
                    "Hospital-policy committees deciding how autonomy, beneficence, and justice become defaults."
                ),
                "why_it_is_interesting": (
                    "It turns the paper's model rigidity critique into a small institutional design question."
                ),
                "serious_version": (
                    "Compare several clinical governance contexts and map which values become operational defaults."
                ),
                "tractable_first_step": (
                    "Sketch three hospital-policy contexts and map which ethics value gets operationalized."
                ),
                "project_shape": "focused_project",
                "estimated_effort": "small",
                "priority": "primary",
                "citations": [
                    "episodes/2026-05-12/01_ethics/notebooklm_bundle/research_dossier.md",
                    "data/reviews/arxiv-2605.18738.json",
                ],
            }
        ],
        "citations": [
            "episodes/2026-05-12/01_ethics/notebooklm_bundle/research_dossier.md",
            "data/reviews/arxiv-2605.18738.json",
        ],
        "missing_inputs": [],
    }


class ResearchIdeasTest(unittest.TestCase):
    def test_validate_research_ideas_accepts_small_non_method_gap_idea(self):
        validate_research_ideas_record(research_ideas_job(), valid_research_ideas_output(), root=Path("."))

    def test_validate_research_ideas_rejects_unknown_seed_paper(self):
        output = valid_research_ideas_output()
        ideas = list(cast(list[dict[str, Any]], output["ideas"]))
        ideas[0] = {**ideas[0], "seed_papers": ["arxiv-9999.00000"]}
        output["ideas"] = ideas

        with self.assertRaisesRegex(OutputValidationError, "unknown seed_papers"):
            validate_research_ideas_record(research_ideas_job(), output, root=Path("."))

    def test_validate_research_ideas_accepts_large_primary_direction(self):
        output = valid_research_ideas_output()
        ideas = list(cast(list[dict[str, Any]], output["ideas"]))
        ideas[0] = {
            **ideas[0],
            "title": "Ethics defaults in hospital policy",
            "project_shape": "ambitious_direction",
            "estimated_effort": "large",
        }
        output["ideas"] = ideas

        validate_research_ideas_record(research_ideas_job(), output, root=Path("."))

    def test_validate_research_ideas_rejects_invalid_project_shape(self):
        output = valid_research_ideas_output()
        ideas = list(cast(list[dict[str, Any]], output["ideas"]))
        ideas[0] = {**ideas[0], "project_shape": "misc"}
        output["ideas"] = ideas

        with self.assertRaisesRegex(OutputValidationError, "invalid project_shape"):
            validate_research_ideas_record(research_ideas_job(), output, root=Path("."))

    def test_validate_research_ideas_rejects_internal_episode_justification(self):
        output = valid_research_ideas_output()
        ideas = list(cast(list[dict[str, Any]], output["ideas"]))
        ideas[0] = {
            **ideas[0],
            "why_it_is_interesting": (
                "It gives future episodes a portable way to talk about overconfident systems."
            ),
        }
        output["ideas"] = ideas

        with self.assertRaisesRegex(OutputValidationError, "internal episode framing"):
            validate_research_ideas_record(research_ideas_job(), output, root=Path("."))

    def test_validate_research_ideas_files_requires_markdown_sidecar(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            job = research_ideas_job()
            output_path = root / str(job["output_path"])
            output_path.parent.mkdir(parents=True)
            output_path.write_text(json.dumps(valid_research_ideas_output()), encoding="utf-8")

            with self.assertRaisesRegex(OutputValidationError, "research_ideas.md"):
                validate_research_ideas_files(root, job)

    def test_render_research_ideas_markdown_preserves_human_section(self):
        markdown = render_research_ideas_markdown(research_ideas_job(), valid_research_ideas_output())

        self.assertIn("# Research Ideas", markdown)
        self.assertIn("## Ideas", markdown)
        self.assertIn("LLM philosophy-to-policy", markdown)
        self.assertIn("Tractable first step", markdown)


if __name__ == "__main__":
    unittest.main()
