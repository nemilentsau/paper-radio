import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from paper_radio.agents.contracts import schema_for_kind
from paper_radio.agents.runner import (
    build_claude_command,
    build_codex_command,
    check_agent_available,
    run_job,
)
from paper_radio.validation.outputs import GeneratedArtifactDriftError, UnsupportedJobKindError, validate_job_output

SUBSTANTIVE_DOSSIER = """## Episode Metadata

- Episode ID: episode-2026-05-12-01
- Papers: arxiv-2604.01694, arxiv-2604.09999

## Why These Papers Are Grouped

These papers are grouped because they test whether small adaptation changes can create useful gains.
The grouping is evidence-focused and highlights the common risk of overclaiming narrow experiments.

## Concise Thesis

The episode thesis is that PEFT claims need careful budget matching, stronger baselines, and direct ablations.

## Per-Paper Claim Versus Evidence

- arxiv-2604.01694: The claim is grounded in an ablation over singular directions and narrow task evidence.
- arxiv-2604.09999: The claim is useful but needs stronger comparisons before broad deployment claims.

## Strongest Contributions

- The reviews identify concrete experiments rather than relying on abstract-only summaries.
- The episode can compare evidence maturity across both papers.

## Serious Weaknesses And Red Flags

- The papers rely on narrow benchmarks and do not fully pin down variance.
- Some deployment claims require stronger baselines.

## Missing Baselines And Ablations

- Full fine-tuning and common PEFT baselines under matched compute.
- Seed variance and task-family sensitivity.

## Comparison Axes

- Evidence maturity.
- Budget matching.
- Replication value.

## Verdict For The Listener

These are useful but incomplete papers. The listener should ask which baseline was matched and what evidence
would change the conclusion.

## Source Notes And Local Input Paths

- data/reviews/arxiv-2604.01694.json
- data/reviews/arxiv-2604.09999.json
"""

ANGLE = {
    "lead_angle": "Budget-matched PEFT evidence",
    "brief_summary": (
        "This episode frames the papers around whether compact adaptation claims survive fair baselines, "
        "direct ablations, and evidence that reaches the knowledge-update decision."
    ),
    "secondary_angles": ["baseline freshness", "claim versus evidence"],
    "angle_reuse_decision": "rotate",
    "prior_episode_ids": [],
    "selection_rationale": (
        "The current reviews support a baseline-centered frame more strongly than a generic proxy critique, "
        "because both papers hinge on whether the comparison budget and ablations justify the conclusion."
    ),
    "supporting_papers": ["arxiv-2604.01694", "arxiv-2604.09999"],
    "what_to_vary_next_time": ["Do not force PEFT baseline framing unless the next batch is also comparison-driven."],
}


class AgentRunnerTest(unittest.TestCase):
    def test_build_codex_command_uses_exec_schema_and_output_file(self):
        job = {
            "kind": "review",
            "output_path": "data/reviews/2604.01694.json",
        }
        prompt = "Review the paper and return JSON."

        command = build_codex_command(job, prompt)

        self.assertEqual(command[:2], ["codex", "exec"])
        self.assertIn("--sandbox", command)
        self.assertIn("workspace-write", command)
        self.assertIn("--output-schema", command)
        self.assertIn("agent_jobs/schemas/review-record.schema.json", command)
        self.assertIn("-o", command)
        self.assertIn("data/reviews/2604.01694.json", command)
        self.assertEqual(command[-1], prompt)

    def test_build_codex_command_uses_full_model_medium_reasoning_for_triage(self):
        job = {
            "kind": "triage",
            "output_path": "data/triage/arxiv-2604.01694.json",
        }
        prompt = "Triage the embedded candidate."

        command = build_codex_command(job, prompt)

        self.assertIn("--ignore-user-config", command)
        self.assertIn("--model", command)
        self.assertIn("gpt-5.5", command)
        self.assertNotIn("mini", " ".join(command))
        self.assertIn("-c", command)
        self.assertIn('model_reasoning_effort="medium"', command)
        self.assertIn("data/triage/arxiv-2604.01694.json", command)

    def test_build_codex_command_pins_high_reasoning_for_review_jobs(self):
        job = {
            "kind": "review",
            "output_path": "data/reviews/arxiv-2604.01694.json",
        }
        prompt = "Review the paper."

        command = build_codex_command(job, prompt)

        self.assertIn("--model", command)
        self.assertIn("gpt-5.5", command)
        self.assertIn('model_reasoning_effort="high"', command)

    def test_build_codex_command_pins_xhigh_reasoning_for_research_ideas(self):
        job = {
            "kind": "research_ideas",
            "output_path": "episodes/2026-05-12/01_peft/research_ideas.json",
        }
        prompt = "Suggest research ideas."

        command = build_codex_command(job, prompt)

        self.assertIn("--model", command)
        self.assertIn("gpt-5.5", command)
        self.assertIn('model_reasoning_effort="xhigh"', command)

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_run_codex_job_creates_output_parent_before_running_agent(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path = root / "agent_jobs" / "manifests" / "triage.jsonl"
            manifest_path.parent.mkdir(parents=True)
            output_path = root / "data" / "triage" / "arxiv-2604.01694.json"
            job = {
                "job_id": "triage-arxiv-2604.01694",
                "kind": "triage",
                "paper_id": "arxiv-2604.01694",
                "candidate": {
                    "paper_id": "arxiv-2604.01694",
                    "title": "A Useful Paper",
                },
                "output_path": "data/triage/arxiv-2604.01694.json",
            }
            manifest_path.write_text(json.dumps(job) + "\n", encoding="utf-8")

            def fake_run(command, **kwargs):
                if command == ["codex", "--version"]:
                    return subprocess.CompletedProcess(args=command, returncode=0, stdout="codex 0.130.0", stderr="")
                self.assertTrue(output_path.parent.exists())
                output_path.write_text(
                    json.dumps(
                        {
                            "paper_id": "arxiv-2604.01694",
                            "title": "A Useful Paper",
                            "core_claim": "The paper makes a concrete claim.",
                            "triage_rationale": "This candidate has enough signal for review.",
                            "topic_tags": ["agents"],
                            "likely_red_flags": ["Only abstract-level evidence is available."],
                            "research_score_estimate": 6.5,
                            "podcast_score_estimate": 6.0,
                            "decision": "queue_for_review",
                        }
                    )
                    + "\n",
                    encoding="utf-8",
                )
                return subprocess.CompletedProcess(args=command, returncode=0)

            run.side_effect = fake_run

            run_job(manifest_path, "triage-arxiv-2604.01694", "codex", root=root)

            self.assertTrue(output_path.exists())
            output = json.loads(output_path.read_text(encoding="utf-8"))
            self.assertEqual(output["decision"], "queue_for_review")

    def test_build_claude_command_uses_print_mode_and_json_schema(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            schema = schema_for_kind("source_dossier")
            job = {"kind": "source_dossier"}
            prompt = "Write a factual NotebookLM source dossier."

            command = build_claude_command(job, prompt, root)

            self.assertEqual(command[:2], ["claude", "-p"])
            self.assertIn(prompt, command)
            self.assertNotIn("--bare", command)
            self.assertIn("--output-format", command)
            self.assertIn("json", command)
            self.assertIn("--json-schema", command)
            self.assertIn(json.dumps(schema, ensure_ascii=False), command)

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_run_claude_source_dossier_job_writes_json_and_notebooklm_bundle(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path = root / "agent_jobs" / "manifests" / "source-dossiers.jsonl"
            manifest_path.parent.mkdir(parents=True)
            job = {
                "job_id": "episode-2026-05-12-01-dossier",
                "kind": "source_dossier",
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "paper_roundup",
                "paper_ids": ["arxiv-2604.01694", "arxiv-2604.09999"],
                "review_paths": ["data/reviews/arxiv-2604.01694.json", "data/reviews/arxiv-2604.09999.json"],
                "output_path": "episodes/2026-05-12/01_peft/script.json",
                "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
            }
            manifest_path.write_text(json.dumps(job) + "\n", encoding="utf-8")
            raw_structured_output = {
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "paper_roundup",
                "episode_angle": ANGLE,
                "research_dossier_markdown": SUBSTANTIVE_DOSSIER,
                "recommended_upload_sources": [],
                "citations": [],
                "missing_inputs": [],
            }
            structured_output = {
                **raw_structured_output,
                "citations": ["data/reviews/arxiv-2604.01694.json", "data/reviews/arxiv-2604.09999.json"],
            }
            run.side_effect = [
                subprocess.CompletedProcess(args=["claude", "--version"], returncode=0, stdout="2.1.138", stderr=""),
                subprocess.CompletedProcess(
                    args=["claude", "-p"],
                    returncode=0,
                    stdout=json.dumps({"result": raw_structured_output}),
                    stderr="",
                ),
            ]

            run_job(manifest_path, "episode-2026-05-12-01-dossier", "claude", root=root)

            script_path = root / "episodes" / "2026-05-12" / "01_peft" / "script.json"
            dossier_path = (
                root
                / "episodes"
                / "2026-05-12"
                / "01_peft"
                / "notebooklm_bundle"
                / "research_dossier.md"
            )
            handoff_path = root / "episodes" / "2026-05-12" / "01_peft" / "notebooklm_bundle" / "HANDOFF.md"
            angle_path = root / "episodes" / "2026-05-12" / "01_peft" / "episode_angle.json"
            angle_index_path = root / "data" / "series" / "episode_angles.jsonl"
            schema_path = root / "agent_jobs" / "schemas" / "source-dossier.schema.json"
            self.assertEqual(json.loads(script_path.read_text(encoding="utf-8")), structured_output)
            self.assertEqual(dossier_path.read_text(encoding="utf-8"), structured_output["research_dossier_markdown"])
            angle_record = json.loads(angle_path.read_text(encoding="utf-8"))
            self.assertEqual(angle_record["lead_angle"], "Budget-matched PEFT evidence")
            self.assertIn("episode-2026-05-12-01", angle_index_path.read_text(encoding="utf-8"))
            self.assertEqual(json.loads(schema_path.read_text(encoding="utf-8")), schema_for_kind("source_dossier"))
            handoff = handoff_path.read_text(encoding="utf-8")
            self.assertIn("## Episode Angle", handoff)
            self.assertIn("Budget-matched PEFT evidence", handoff)
            self.assertIn("Deep Dive", handoff)
            self.assertIn("Long", handoff)
            self.assertIn("Do not choose Debate", handoff)
            self.assertIn("research_dossier.md", handoff)
            self.assertIn("data/reviews/arxiv-2604.01694.json", handoff)

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_run_claude_source_dossier_job_rejects_thin_dossier(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path = root / "agent_jobs" / "manifests" / "source-dossiers.jsonl"
            manifest_path.parent.mkdir(parents=True)
            job = {
                "job_id": "episode-2026-05-12-01-dossier",
                "kind": "source_dossier",
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "paper_roundup",
                "paper_ids": ["arxiv-2604.01694"],
                "review_paths": ["data/reviews/arxiv-2604.01694.json"],
                "output_path": "episodes/2026-05-12/01_peft/script.json",
                "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
            }
            manifest_path.write_text(json.dumps(job) + "\n", encoding="utf-8")
            structured_output = {
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "paper_roundup",
                "episode_angle": ANGLE,
                "research_dossier_markdown": "Too thin.",
                "recommended_upload_sources": [],
                "citations": [],
                "missing_inputs": [],
            }
            run.side_effect = [
                subprocess.CompletedProcess(args=["claude", "--version"], returncode=0, stdout="2.1.138", stderr=""),
                subprocess.CompletedProcess(
                    args=["claude", "-p"],
                    returncode=0,
                    stdout=json.dumps({"result": structured_output}),
                    stderr="",
                ),
            ]

            with self.assertRaisesRegex(RuntimeError, "source dossier output"):
                run_job(manifest_path, "episode-2026-05-12-01-dossier", "claude", root=root)

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_run_claude_research_ideas_job_writes_json_and_markdown(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path = root / "agent_jobs" / "manifests" / "research-ideas.jsonl"
            manifest_path.parent.mkdir(parents=True)
            job = {
                "job_id": "episode-2026-05-12-01-research-ideas",
                "kind": "research_ideas",
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "paper_roundup",
                "paper_ids": ["arxiv-2604.01694"],
                "review_paths": ["data/reviews/arxiv-2604.01694.json"],
                "source_output_path": "episodes/2026-05-12/01_peft/script.json",
                "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
                "output_path": "episodes/2026-05-12/01_peft/research_ideas.json",
                "research_ideas_markdown_path": "episodes/2026-05-12/01_peft/research_ideas.md",
            }
            manifest_path.write_text(json.dumps(job) + "\n", encoding="utf-8")
            raw_output = {
                "episode_id": "episode-2026-05-12-01",
                "title": "Small Research Follow-Ups For PEFT",
                "episode_type": "paper_roundup",
                "ideas": [
                    {
                        "title": "Budget pressure as a model-behavior diagnostic",
                        "seed_papers": ["arxiv-2604.01694"],
                        "research_question": (
                            "When does comparison budget language carry an adaptation paper's claim?"
                        ),
                        "scenario": "A review table that compares adaptation claims across several papers.",
                        "why_it_is_interesting": (
                            "It turns review critique into a compact diagnostic for comparing adaptation claims."
                        ),
                        "serious_version": (
                            "Build a reusable claim-framing diagnostic across adaptation papers."
                        ),
                        "tractable_first_step": (
                            "Tag five prior claims by whether budget language carries the argument."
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
                "citations": [],
                "missing_inputs": [],
            }
            output = {
                **raw_output,
                "title": "PEFT papers with stale baselines",
                "citations": [
                    "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
                    "data/reviews/arxiv-2604.01694.json",
                ],
            }
            run.side_effect = [
                subprocess.CompletedProcess(args=["claude", "--version"], returncode=0, stdout="2.1.138", stderr=""),
                subprocess.CompletedProcess(
                    args=["claude", "-p"],
                    returncode=0,
                    stdout=json.dumps({"result": raw_output}),
                ),
            ]

            run_job(manifest_path, "episode-2026-05-12-01-research-ideas", "claude", root=root)

            output_path = root / "episodes" / "2026-05-12" / "01_peft" / "research_ideas.json"
            markdown_path = root / "episodes" / "2026-05-12" / "01_peft" / "research_ideas.md"
            schema_path = root / "agent_jobs" / "schemas" / "research-ideas.schema.json"
            self.assertEqual(json.loads(output_path.read_text(encoding="utf-8")), output)
            self.assertIn("# Research Ideas", markdown_path.read_text(encoding="utf-8"))
            self.assertEqual(json.loads(schema_path.read_text(encoding="utf-8")), schema_for_kind("research_ideas"))

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_check_agent_available_reports_broken_cli_stderr(self, run):
        run.return_value = subprocess.CompletedProcess(
            args=["codex", "--version"],
            returncode=1,
            stdout="",
            stderr="spawn missing vendored binary ENOENT",
        )

        with self.assertRaisesRegex(RuntimeError, "codex CLI is not usable"):
            check_agent_available("codex")

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_run_review_job_rejects_manifest_without_full_text_source(self, run):
        run.side_effect = AssertionError("subprocess should not run when review sources are invalid")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path = root / "agent_jobs" / "manifests" / "reviews.jsonl"
            manifest_path.parent.mkdir(parents=True)
            manifest_path.write_text(
                json.dumps(
                    {
                        "job_id": "review-arxiv-2605.10933",
                        "kind": "review",
                        "paper_id": "arxiv-2605.10933",
                        "input_paths": ["data/papers/arxiv-2605.10933.md"],
                        "output_path": "data/reviews/arxiv-2605.10933.json",
                    }
                )
                + "\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(RuntimeError, "full-text source"):
                run_job(manifest_path, "review-arxiv-2605.10933", "codex", root=root)

            self.assertFalse((root / "data" / "reviews" / "arxiv-2605.10933.json").exists())

    def test_validate_job_output_rejects_unknown_job_kind(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            with self.assertRaisesRegex(UnsupportedJobKindError, "Unsupported job kind"):
                validate_job_output(root, {"kind": "source_dossier ", "output_path": "missing.json"})

    def test_validate_job_output_rejects_invalid_triage_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output_path = root / "data" / "triage" / "arxiv-2604.01694.json"
            output_path.parent.mkdir(parents=True)
            output_path.write_text(
                json.dumps(
                    {
                        "paper_id": "arxiv-2604.01694",
                        "title": "Paper title",
                        "core_claim": "Concrete abstract claim.",
                        "triage_rationale": "Specific enough for triage.",
                        "topic_tags": ["ml"],
                        "likely_red_flags": ["abstract-only"],
                        "research_score_estimate": True,
                        "podcast_score_estimate": 6.0,
                        "decision": "garbage",
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(RuntimeError, "invalid 0-10 score"):
                validate_job_output(
                    root,
                    {
                        "kind": "triage",
                        "paper_id": "arxiv-2604.01694",
                        "output_path": "data/triage/arxiv-2604.01694.json",
                    },
                )

    def test_validate_job_output_accepts_candidate_shortlist_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = root / "data" / "candidates" / "2026-05-25" / "arxiv.json"
            output_path = root / "data" / "triage" / "shortlists" / "2026-05-25" / "arxiv.json"
            candidate_path.parent.mkdir(parents=True)
            output_path.parent.mkdir(parents=True)
            candidate_path.write_text(
                json.dumps(
                    [
                        {
                            "paper_id": "arxiv-2605.23904",
                            "title": "SkillOpt: Executive Strategy for Self-Evolving Agent Skills",
                        }
                    ]
                ),
                encoding="utf-8",
            )
            output_path.write_text(
                json.dumps(
                    {
                        "candidate_path": "data/candidates/2026-05-25/arxiv.json",
                        "max_selected": 10,
                        "selection_mode": "independent",
                        "prior_angle_use": "Prior angles were considered as context, not as a required theme.",
                        "selected_papers": [
                            {
                                "paper_id": "arxiv-2605.23904",
                                "title": "SkillOpt: Executive Strategy for Self-Evolving Agent Skills",
                                "selection_rationale": "The abstract makes a concrete optimization claim.",
                                "expected_episode_value": "It can anchor a useful discussion of agent skill training.",
                                "relation_to_prior_angles": "independent",
                                "research_score_estimate": 7.0,
                                "podcast_score_estimate": 8.0,
                            }
                        ],
                        "portfolio_rationale": (
                            "The shortlist starts with concrete claims and leaves room for contrast."
                        ),
                        "notable_rejected_themes": [],
                        "citations": ["data/candidates/2026-05-25/arxiv.json"],
                        "missing_inputs": [],
                    }
                ),
                encoding="utf-8",
            )

            validate_job_output(
                root,
                {
                    "kind": "candidate_shortlist",
                    "candidate_path": "data/candidates/2026-05-25/arxiv.json",
                    "output_path": "data/triage/shortlists/2026-05-25/arxiv.json",
                    "max_selected": 10,
                },
            )

    def test_validate_job_output_rejects_candidate_shortlist_unknown_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = root / "data" / "candidates" / "2026-05-25" / "arxiv.json"
            output_path = root / "data" / "triage" / "shortlists" / "2026-05-25" / "arxiv.json"
            candidate_path.parent.mkdir(parents=True)
            output_path.parent.mkdir(parents=True)
            candidate_path.write_text(json.dumps([{"paper_id": "arxiv-2605.23904"}]), encoding="utf-8")
            output_path.write_text(
                json.dumps(
                    {
                        "candidate_path": "data/candidates/2026-05-25/arxiv.json",
                        "max_selected": 10,
                        "selection_mode": "independent",
                        "prior_angle_use": "Prior angles were considered as context, not as a required theme.",
                        "selected_papers": [
                            {
                                "paper_id": "arxiv-unknown",
                                "title": "Unknown paper selected from nowhere",
                                "selection_rationale": "This should be rejected because the ID is absent.",
                                "expected_episode_value": "It cannot be reviewed from the candidate batch.",
                                "relation_to_prior_angles": "independent",
                                "research_score_estimate": 7.0,
                                "podcast_score_estimate": 8.0,
                            }
                        ],
                        "portfolio_rationale": "The shortlist contains an unknown candidate identifier.",
                        "notable_rejected_themes": [],
                        "citations": ["data/candidates/2026-05-25/arxiv.json"],
                        "missing_inputs": [],
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(RuntimeError, "unknown paper_id"):
                validate_job_output(
                    root,
                    {
                        "kind": "candidate_shortlist",
                        "candidate_path": "data/candidates/2026-05-25/arxiv.json",
                        "output_path": "data/triage/shortlists/2026-05-25/arxiv.json",
                        "max_selected": 10,
                    },
                )

    def test_validate_job_output_accepts_review_backed_episode_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output_path = root / "episodes" / "2026-05-25" / "01_frontier_ml_roundup" / "episode_selection.json"
            output_path.parent.mkdir(parents=True)
            review_paths = ["data/reviews/arxiv-2605.23904.json", "data/reviews/arxiv-2605.23905.json"]
            output_path.write_text(
                json.dumps(
                    {
                        "episode_id": "episode-2026-05-25-01-frontier-ml-roundup",
                        "title": "Daily frontier ML",
                        "episode_type": "frontier_ml_roundup",
                        "review_paths": review_paths,
                        "max_selected": 1,
                        "selection_rationale": (
                            "The selected paper is the stronger reviewed anchor; the other paper is less central "
                            "after comparing full review evidence."
                        ),
                        "selected_papers": [
                            {
                                "paper_id": "arxiv-2605.23904",
                                "episode_role": "anchor",
                                "selection_rationale": "The review shows strong evidence and clear episode value.",
                                "research_score": 8.0,
                                "podcast_score": 8.5,
                            }
                        ],
                        "rejected_papers": [
                            {
                                "paper_id": "arxiv-2605.23905",
                                "rejection_rationale": "The review makes this one less central to the final episode.",
                            }
                        ],
                        "citations": review_paths,
                        "missing_inputs": [],
                    }
                ),
                encoding="utf-8",
            )

            validate_job_output(
                root,
                {
                    "kind": "episode_selection",
                    "episode_id": "episode-2026-05-25-01-frontier-ml-roundup",
                    "title": "Daily frontier ML",
                    "episode_type": "frontier_ml_roundup",
                    "paper_ids": ["arxiv-2605.23904", "arxiv-2605.23905"],
                    "review_paths": review_paths,
                    "output_path": "episodes/2026-05-25/01_frontier_ml_roundup/episode_selection.json",
                    "max_selected": 1,
                },
            )

    def test_validate_job_output_rejects_episode_selection_without_every_reviewed_paper(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            output_path = root / "episodes" / "2026-05-25" / "01_frontier_ml_roundup" / "episode_selection.json"
            output_path.parent.mkdir(parents=True)
            review_paths = ["data/reviews/arxiv-2605.23904.json", "data/reviews/arxiv-2605.23905.json"]
            output_path.write_text(
                json.dumps(
                    {
                        "episode_id": "episode-2026-05-25-01-frontier-ml-roundup",
                        "title": "Daily frontier ML",
                        "episode_type": "frontier_ml_roundup",
                        "review_paths": review_paths,
                        "max_selected": 1,
                        "selection_rationale": (
                            "The selection rationale is long enough, but it forgets to make a decision for one "
                            "reviewed paper."
                        ),
                        "selected_papers": [
                            {
                                "paper_id": "arxiv-2605.23904",
                                "episode_role": "anchor",
                                "selection_rationale": "The review shows strong evidence and clear episode value.",
                                "research_score": 8.0,
                                "podcast_score": 8.5,
                            }
                        ],
                        "rejected_papers": [],
                        "citations": review_paths,
                        "missing_inputs": [],
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(RuntimeError, "select or reject every reviewed paper"):
                validate_job_output(
                    root,
                    {
                        "kind": "episode_selection",
                        "episode_id": "episode-2026-05-25-01-frontier-ml-roundup",
                        "title": "Daily frontier ML",
                        "episode_type": "frontier_ml_roundup",
                        "paper_ids": ["arxiv-2605.23904", "arxiv-2605.23905"],
                        "review_paths": review_paths,
                        "output_path": "episodes/2026-05-25/01_frontier_ml_roundup/episode_selection.json",
                        "max_selected": 1,
                    },
                )

    @patch("paper_radio.agents.runner.subprocess.run")
    def test_run_job_preserves_drifted_source_sidecars(self, run):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest_path = root / "agent_jobs" / "manifests" / "source-dossiers.jsonl"
            manifest_path.parent.mkdir(parents=True)
            job = {
                "job_id": "episode-2026-05-12-01-dossier",
                "kind": "source_dossier",
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "paper_roundup",
                "paper_ids": ["arxiv-2604.01694", "arxiv-2604.09999"],
                "review_paths": ["data/reviews/arxiv-2604.01694.json", "data/reviews/arxiv-2604.09999.json"],
                "output_path": "episodes/2026-05-12/01_peft/script.json",
                "bundle_output_path": "episodes/2026-05-12/01_peft/notebooklm_bundle/research_dossier.md",
            }
            manifest_path.write_text(json.dumps(job) + "\n", encoding="utf-8")
            output = {
                "episode_id": "episode-2026-05-12-01",
                "title": "PEFT papers with stale baselines",
                "episode_type": "paper_roundup",
                "episode_angle": ANGLE,
                "research_dossier_markdown": SUBSTANTIVE_DOSSIER,
                "recommended_upload_sources": [],
                "citations": ["data/reviews/arxiv-2604.01694.json", "data/reviews/arxiv-2604.09999.json"],
                "missing_inputs": [],
            }
            run.side_effect = [
                subprocess.CompletedProcess(args=["claude", "--version"], returncode=0, stdout="2.1.138", stderr=""),
                subprocess.CompletedProcess(args=["claude", "-p"], returncode=0, stdout=json.dumps({"result": output})),
            ]

            with patch(
                "paper_radio.agents.runner.validate_job_output",
                side_effect=GeneratedArtifactDriftError("manual drift"),
            ):
                with self.assertRaises(GeneratedArtifactDriftError):
                    run_job(manifest_path, "episode-2026-05-12-01-dossier", "claude", root=root)

            self.assertTrue((root / "episodes" / "2026-05-12" / "01_peft" / "script.json").exists())
            self.assertTrue(
                (root / "episodes" / "2026-05-12" / "01_peft" / "notebooklm_bundle" / "research_dossier.md").exists()
            )


if __name__ == "__main__":
    unittest.main()
