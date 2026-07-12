import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from paper_radio.experiments.order_artifacts import ArmArtifactIndex, write_artifact_index
from paper_radio.experiments.order_cli import OrderExperimentOptions, parse_args, run_order_experiment
from paper_radio.experiments.order_harness import (
    ArmExecutionResult,
    ExperimentConfig,
    ExperimentExecutionResult,
    PreparedArm,
    PreparedExperiment,
)
from paper_radio.experiments.order_inputs import CandidateFingerprint


class OrderCliTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.root = Path(self.temporary_directory.name).resolve()
        self.repository_root = self.root / "repository"
        self.harness_root = self.root / "harness"
        self.historical_root = self.root / "historical"
        self.candidate_source = self.root / "candidates.json"
        for path in (self.repository_root, self.harness_root, self.historical_root):
            path.mkdir()
        self.candidate_source.write_text("[]\n", encoding="utf-8")
        self._write_historical()

    def _write_json(self, path: Path, value: object) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")

    def _digest(self, value: str) -> str:
        return hashlib.sha256(value.encode()).hexdigest()

    def _review(self, paper_id: str, score: float) -> dict[str, object]:
        return {
            "paper_id": paper_id,
            "research_score": score,
            "podcast_score": score,
            "overclaim_score": 2.0,
            "replication_interest": "high",
            "one_line_claim": f"Claim {paper_id}",
            "strongest_point": f"Strong {paper_id}",
            "weakest_point": f"Weak {paper_id}",
            "verdict": f"Recommend {paper_id} with limitations.",
            "positive_signals": ["signal"],
            "red_flags": ["flag"],
            "missing_baselines": ["baseline"],
            "missing_ablations": ["ablation"],
        }

    def _write_episode(self, root: Path, *, angle: str, score: float) -> None:
        self._write_json(root / "data/reviews/paper-a.json", self._review("paper-a", score))
        pdf = root / "data/papers/pdfs/paper-a.pdf"
        fulltext = root / "data/papers/fulltext/paper-a.txt"
        pdf.parent.mkdir(parents=True, exist_ok=True)
        fulltext.parent.mkdir(parents=True, exist_ok=True)
        pdf.write_bytes(b"pdf-a")
        fulltext.write_text("text-a", encoding="utf-8")
        episode = root / "episodes/2026-07-10/01_frontier_ml_roundup"
        self._write_json(
            episode / "episode_selection.json",
            {"selected_papers": [{"paper_id": "paper-a", "episode_role": "anchor"}]},
        )
        self._write_json(episode / "manifest.json", {"paper_ids": ["paper-a"]})
        self._write_json(
            episode / "episode_angle.json",
            {
                "lead_angle": angle,
                "supporting_papers": ["paper-a"],
                "angle_reuse_decision": "extend",
                "prior_episode_ids": [],
                "secondary_angles": [],
                "brief_summary": f"Summary {angle}",
                "selection_rationale": f"Rationale {angle}",
                "what_to_vary_next_time": ["Vary evidence"],
            },
        )
        dossier = episode / "notebooklm_bundle/research_dossier.md"
        dossier.parent.mkdir(parents=True, exist_ok=True)
        dossier.write_text("# Dossier\n\n## Claim\nEvidence\n", encoding="utf-8")

    def _write_historical(self) -> None:
        self._write_json(
            self.historical_root / "data/triage/shortlists/2026-07-10/arxiv.json",
            {"selected_papers": [{"paper_id": "paper-a"}]},
        )
        self._write_episode(self.historical_root, angle="Historical angle", score=8.0)
        pdf = self.historical_root / "data/papers/pdfs/paper-a.pdf"
        fulltext = self.historical_root / "data/papers/fulltext/paper-a.txt"
        pdf.parent.mkdir(parents=True, exist_ok=True)
        fulltext.parent.mkdir(parents=True, exist_ok=True)
        pdf.write_bytes(b"pdf-a")
        fulltext.write_text("text-a", encoding="utf-8")

    def _index(self, name: str, root: Path, *, score: float) -> ArmArtifactIndex:
        self._write_episode(root, angle=f"{name} angle", score=score)
        review_path = root / "data/reviews/paper-a.json"
        return ArmArtifactIndex(
            arm_name=name,
            arm_root=str(root),
            valid=True,
            invalid_reasons=(),
            shortlist_paper_ids=("paper-a",),
            reviewed_paper_ids=("paper-a",),
            episode_paper_ids=("paper-a",),
            file_hashes={
                "data/reviews/paper-a.json": hashlib.sha256(review_path.read_bytes()).hexdigest(),
                "data/papers/pdfs/paper-a.pdf": self._digest("pdf-a"),
                "data/papers/fulltext/paper-a.txt": self._digest("text-a"),
            },
            source_hashes={
                "paper-a": {"pdf": self._digest("pdf-a"), "fulltext": self._digest("text-a")}
            },
            review_paths={"paper-a": "data/reviews/paper-a.json"},
            usage={
                "summary_path": f"logs/agent-runs/{name}/summary.json",
                "call_count": 2,
                "token_usage_totals": {"total_tokens": 100},
            },
        )

    def _options(self, *, render_only: bool = False, adjudication: Path | None = None) -> OrderExperimentOptions:
        return OrderExperimentOptions(
            candidate_source=self.candidate_source,
            historical_root=self.historical_root,
            repository_root=self.repository_root,
            experiment_id="fake-order-experiment",
            seed=20260712,
            context_commit="context-commit",
            adjudication=adjudication,
            render_only=render_only,
        )

    def _prepare(self, config: ExperimentConfig) -> PreparedExperiment:
        config.experiment_root.mkdir(parents=True)
        fingerprint = CandidateFingerprint(1, "source", "canonical", "ordered", ("paper-a",))
        control = PreparedArm("control", config.control_root, config.control_candidate_path, fingerprint, "context")
        treatment = PreparedArm(
            "treatment", config.treatment_root, config.treatment_candidate_path, fingerprint, "context"
        )
        for arm in (control, treatment):
            arm.root.mkdir(parents=True)
        return PreparedExperiment(config, config.experiment_root, control, treatment)

    def _execute(self, prepared: PreparedExperiment) -> ExperimentExecutionResult:
        for arm, score in ((prepared.control, 8.0), (prepared.treatment, 8.5)):
            write_artifact_index(
                prepared.experiment_root / arm.name / "artifact-index.json",
                self._index(arm.name, arm.root, score=score),
            )
        result = lambda arm: ArmExecutionResult(  # noqa: E731
            arm.name,
            "completed",
            0,
            prepared.experiment_root / arm.name / "stdout.log",
            prepared.experiment_root / arm.name / "stderr.log",
            {"agent_usage": {}},
        )
        return ExperimentExecutionResult("completed", result(prepared.control), result(prepared.treatment))

    def test_parser_requires_absolute_input_paths_and_safe_mode_pairing(self) -> None:
        with self.assertRaises(SystemExit):
            parse_args(["--candidate-source", "relative.json", "--historical-root", str(self.historical_root)])
        with self.assertRaises(SystemExit):
            parse_args(
                [
                    "--candidate-source",
                    str(self.candidate_source),
                    "--historical-root",
                    str(self.historical_root),
                    "--render-only",
                ]
            )

    def test_fake_two_arm_smoke_and_render_only_are_deterministic(self) -> None:
        first = run_order_experiment(
            self._options(),
            harness_root=self.harness_root,
            harness_commit="harness-commit",
            prepare=self._prepare,
            execute=self._execute,
        )
        report_dir = self.harness_root / "reports/experiments/fake-order-experiment"
        self.assertEqual(first["status"], "pending_human_review")
        first_json = (report_dir / "comparison.json").read_bytes()
        first_markdown = (report_dir / "comparison.md").read_bytes()
        self.assertNotIn("abstract", first_markdown.decode())
        arm_index = self.harness_root / "logs/experiments/fake-order-experiment/control/artifact-index.json"
        arm_bytes = arm_index.read_bytes()

        adjudication = self.harness_root / "logs/experiments/fake-order-experiment/adjudication.json"
        self._write_json(
            adjudication,
            {
                "control_vs_historical_major_reversal_paper_ids": [],
                "control_vs_shuffled_major_reversal_paper_ids": [],
                "control_vs_historical_same_dossier_argument": True,
                "control_vs_shuffled_same_dossier_argument": True,
                "notes": "Both paired verdicts preserve the same practical recommendation.",
            },
        )
        second = run_order_experiment(
            self._options(render_only=True, adjudication=adjudication),
            harness_root=self.harness_root,
            harness_commit="unused",
            prepare=lambda config: self.fail("render-only prepared arms"),
            execute=lambda prepared: self.fail("render-only executed arms"),
        )
        second_json = (report_dir / "comparison.json").read_bytes()
        second_markdown = (report_dir / "comparison.md").read_bytes()
        self.assertEqual(second["status"], "inconclusive")
        self.assertNotEqual(first_json, second_json)
        self.assertNotEqual(first_markdown, second_markdown)
        self.assertEqual(arm_index.read_bytes(), arm_bytes)

        run_order_experiment(
            self._options(render_only=True, adjudication=adjudication),
            harness_root=self.harness_root,
            harness_commit="unused",
        )
        self.assertEqual((report_dir / "comparison.json").read_bytes(), second_json)
        self.assertEqual((report_dir / "comparison.md").read_bytes(), second_markdown)

    def test_normal_mode_refuses_existing_report_before_preparation(self) -> None:
        report_dir = self.harness_root / "reports/experiments/fake-order-experiment"
        report_dir.mkdir(parents=True)
        with self.assertRaises(FileExistsError):
            run_order_experiment(
                self._options(),
                harness_root=self.harness_root,
                harness_commit="harness-commit",
                prepare=lambda config: self.fail("preparation should not start"),
            )

    def test_render_only_rejects_index_identity_or_root_drift(self) -> None:
        run_order_experiment(
            self._options(),
            harness_root=self.harness_root,
            harness_commit="harness-commit",
            prepare=self._prepare,
            execute=self._execute,
        )
        adjudication = self.harness_root / "adjudication.json"
        self._write_json(
            adjudication,
            {
                "control_vs_historical_major_reversal_paper_ids": [],
                "control_vs_shuffled_major_reversal_paper_ids": [],
                "control_vs_historical_same_dossier_argument": True,
                "control_vs_shuffled_same_dossier_argument": True,
                "notes": "Both paired verdicts preserve the same practical recommendation.",
            },
        )
        index_path = self.harness_root / "logs/experiments/fake-order-experiment/control/artifact-index.json"
        record = json.loads(index_path.read_text(encoding="utf-8"))
        record["arm_root"] = str(self.historical_root)
        self._write_json(index_path, record)

        with self.assertRaisesRegex(ValueError, "control artifact index root"):
            run_order_experiment(
                self._options(render_only=True, adjudication=adjudication),
                harness_root=self.harness_root,
                harness_commit="unused",
            )


if __name__ == "__main__":
    unittest.main()
