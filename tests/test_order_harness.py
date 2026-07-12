import io
import json
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from paper_radio.experiments.order_artifacts import ArmArtifactIndex
from paper_radio.experiments.order_harness import (
    PREEXISTING_OUTPUT_PATHS,
    ArmExecutionResult,
    ExperimentConfig,
    ExperimentPreflightError,
    PreparedArm,
    PreparedExperiment,
    daily_run_command,
    prepare_experiment_arms,
    run_prepared_experiment,
    run_streamed_process,
    validate_arm_start,
)
from paper_radio.experiments.order_inputs import (
    CandidateFingerprint,
    candidate_fingerprint,
    hash_context_tree,
)


class OrderHarnessPreparationTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.root = Path(self.temporary_directory.name).resolve()
        self.repository_root = self.root / "repo"
        self.repository_root.mkdir()
        (self.repository_root / ".worktrees").mkdir()
        self.harness_root = self.repository_root / ".worktrees" / "harness"
        self.harness_root.mkdir()
        self.historical_root = self.repository_root / "historical"
        self.historical_root.mkdir()
        self.candidate_source = self.repository_root / "fixtures" / "arxiv.json"
        self.candidate_source.parent.mkdir()
        self.candidate_source.write_text(
            json.dumps(
                [
                    {"paper_id": "paper-c", "title": "C"},
                    {"paper_id": "paper-a", "title": "A"},
                    {"paper_id": "paper-d", "title": "D"},
                    {"paper_id": "paper-b", "title": "B"},
                ],
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    def _config(self, *, experiment_id: str = "experiment") -> ExperimentConfig:
        return ExperimentConfig(
            repository_root=self.repository_root,
            harness_root=self.harness_root,
            harness_commit="harness-commit",
            historical_root=self.historical_root,
            candidate_source=self.candidate_source,
            experiment_id=experiment_id,
            context_commit="context-commit",
            seed=20260712,
        )

    def _write_context(self, root: Path, *, marker: str = "same") -> None:
        july_nine = root / "episodes" / "2026-07-09" / "01_frontier_ml_roundup"
        july_nine.mkdir(parents=True)
        (july_nine / "manifest.json").write_text(f'{{"marker":"{marker}"}}\n', encoding="utf-8")
        (root / "data" / "memory").mkdir(parents=True)
        (root / "data" / "memory" / "vocab.json").write_text("{}\n", encoding="utf-8")
        (root / "data" / "series").mkdir(parents=True)
        (root / "data" / "series" / "episode_angles.jsonl").write_text("{}\n", encoding="utf-8")

    def _fake_git_and_uv(
        self,
        command: list[str],
        *,
        cwd: Path,
    ) -> subprocess.CompletedProcess[str]:
        if command[:3] == ["git", "worktree", "list"]:
            return subprocess.CompletedProcess(command, 0, stdout="", stderr="")
        if command[:3] == ["git", "worktree", "add"]:
            Path(command[4]).mkdir(parents=True)
            return subprocess.CompletedProcess(command, 0, stdout="prepared", stderr="")
        if command[:2] == ["git", "restore"]:
            self._write_context(cwd)
            return subprocess.CompletedProcess(command, 0, stdout="restored", stderr="")
        if command == ["uv", "sync", "--extra", "dev"]:
            (cwd / ".venv").mkdir()
            return subprocess.CompletedProcess(command, 0, stdout="synced", stderr="")
        if command == ["uv", "run", "python", "--version"]:
            return subprocess.CompletedProcess(command, 0, stdout="Python 3.12.12\n", stderr="")
        raise AssertionError(f"Unexpected command: {command}")

    def _with_frozen_fixture(self):
        fingerprint = candidate_fingerprint(self.candidate_source)
        return (
            patch("paper_radio.experiments.order_inputs.EXPECTED_CANDIDATE_COUNT", fingerprint.count),
            patch("paper_radio.experiments.order_inputs.EXPECTED_SOURCE_SHA256", fingerprint.source_sha256),
            patch("paper_radio.experiments.order_inputs.EXPECTED_CANONICAL_SHA256", fingerprint.canonical_hash),
        )

    def test_both_arms_restore_identical_pre_episode_context(self) -> None:
        config = self._config()
        count_patch, source_patch, canonical_patch = self._with_frozen_fixture()
        with count_patch, source_patch, canonical_patch:
            prepared = prepare_experiment_arms(config, run_command=self._fake_git_and_uv)

        self.assertEqual(prepared.control.context_hash, prepared.treatment.context_hash)
        self.assertTrue((prepared.control.root / "episodes/2026-07-09/01_frontier_ml_roundup").is_dir())
        self.assertFalse((prepared.control.root / "episodes/2026-07-10/01_frontier_ml_roundup").exists())
        self.assertEqual(prepared.control.candidate.canonical_hash, prepared.treatment.candidate.canonical_hash)
        state = json.loads((prepared.experiment_root / "experiment.json").read_text(encoding="utf-8"))
        self.assertEqual(state["status"], "prepared")
        self.assertEqual(state["arms"]["control"]["context_hash"], prepared.control.context_hash)
        self.assertNotIn("stdout", state["commands"][0])
        self.assertNotIn("stderr", state["commands"][0])

    def test_existing_experiment_refuses_overwrite_before_arm_creation(self) -> None:
        config = self._config()
        config.experiment_root.mkdir(parents=True)
        sentinel = config.experiment_root / "sentinel.txt"
        sentinel.write_text("preserve\n", encoding="utf-8")

        with self.assertRaisesRegex(ExperimentPreflightError, "experiment root already exists"):
            prepare_experiment_arms(config, run_command=self._fake_git_and_uv)

        self.assertEqual(sentinel.read_text(encoding="utf-8"), "preserve\n")
        self.assertFalse(config.control_root.exists())

    def test_unsafe_experiment_id_fails_before_creating_state(self) -> None:
        config = self._config(experiment_id="../escape")

        with self.assertRaisesRegex(ExperimentPreflightError, "experiment_id"):
            prepare_experiment_arms(config, run_command=self._fake_git_and_uv)

        self.assertFalse((self.harness_root / "logs").exists())

    def test_preexisting_generated_output_marks_preparation_failed(self) -> None:
        config = self._config()

        def runner(command: list[str], *, cwd: Path) -> subprocess.CompletedProcess[str]:
            result = self._fake_git_and_uv(command, cwd=cwd)
            if command[:2] == ["git", "restore"] and cwd == config.control_root:
                output = cwd / PREEXISTING_OUTPUT_PATHS[0]
                output.mkdir(parents=True)
            return result

        count_patch, source_patch, canonical_patch = self._with_frozen_fixture()
        with count_patch, source_patch, canonical_patch:
            with self.assertRaisesRegex(ExperimentPreflightError, "preexisting generated output"):
                prepare_experiment_arms(config, run_command=runner)

        state = json.loads((config.experiment_root / "experiment.json").read_text(encoding="utf-8"))
        self.assertEqual(state["status"], "preparation_failed")
        self.assertFalse(config.control_candidate_path.exists())
        self.assertFalse(config.treatment_root.exists())

    def test_tracked_schema_baseline_is_not_treated_as_generated_contamination(self) -> None:
        config = self._config()

        def runner(command: list[str], *, cwd: Path) -> subprocess.CompletedProcess[str]:
            result = self._fake_git_and_uv(command, cwd=cwd)
            if command[:2] == ["git", "restore"]:
                schema = cwd / "agent_jobs/schemas/review-record.schema.json"
                schema.parent.mkdir(parents=True)
                schema.write_text('{"type":"object"}\n', encoding="utf-8")
            return result

        count_patch, source_patch, canonical_patch = self._with_frozen_fixture()
        with count_patch, source_patch, canonical_patch:
            prepared = prepare_experiment_arms(config, run_command=runner)

        self.assertEqual(prepared.control.context_hash, prepared.treatment.context_hash)
        self.assertTrue(
            (prepared.control.root / "agent_jobs/schemas/review-record.schema.json").is_file()
        )

    def test_context_mismatch_preserves_both_arms_and_fails_before_candidates(self) -> None:
        config = self._config()

        def runner(command: list[str], *, cwd: Path) -> subprocess.CompletedProcess[str]:
            if command[:2] == ["git", "restore"]:
                self._write_context(cwd, marker="treatment" if cwd == config.treatment_root else "control")
                return subprocess.CompletedProcess(command, 0, stdout="restored", stderr="")
            return self._fake_git_and_uv(command, cwd=cwd)

        count_patch, source_patch, canonical_patch = self._with_frozen_fixture()
        with count_patch, source_patch, canonical_patch:
            with self.assertRaisesRegex(ExperimentPreflightError, "context hashes differ"):
                prepare_experiment_arms(config, run_command=runner)

        self.assertTrue(config.control_root.exists())
        self.assertTrue(config.treatment_root.exists())
        self.assertFalse(config.control_candidate_path.exists())
        self.assertFalse(config.treatment_candidate_path.exists())

    def test_wrong_python_version_is_a_durable_preparation_failure(self) -> None:
        config = self._config()

        def runner(command: list[str], *, cwd: Path) -> subprocess.CompletedProcess[str]:
            if command == ["uv", "run", "python", "--version"]:
                return subprocess.CompletedProcess(command, 0, stdout="Python 3.12.11\n", stderr="")
            return self._fake_git_and_uv(command, cwd=cwd)

        count_patch, source_patch, canonical_patch = self._with_frozen_fixture()
        with count_patch, source_patch, canonical_patch:
            with self.assertRaisesRegex(ExperimentPreflightError, "Python 3.12.12"):
                prepare_experiment_arms(config, run_command=runner)

        state = json.loads((config.experiment_root / "experiment.json").read_text(encoding="utf-8"))
        self.assertEqual(state["status"], "preparation_failed")

    def test_python_version_check_ignores_uv_virtual_environment_warning(self) -> None:
        config = self._config()

        def runner(command: list[str], *, cwd: Path) -> subprocess.CompletedProcess[str]:
            if command == ["uv", "run", "python", "--version"]:
                return subprocess.CompletedProcess(
                    command,
                    0,
                    stdout="Python 3.12.12\n",
                    stderr="warning: VIRTUAL_ENV does not match the project environment\n",
                )
            return self._fake_git_and_uv(command, cwd=cwd)

        count_patch, source_patch, canonical_patch = self._with_frozen_fixture()
        with count_patch, source_patch, canonical_patch:
            prepared = prepare_experiment_arms(config, run_command=runner)

        self.assertEqual(prepared.control.context_hash, prepared.treatment.context_hash)

    def test_real_git_worktrees_restore_the_older_editorial_context(self) -> None:
        repository = self.root_for_real_git()
        context_commit = self._git(repository, "rev-parse", "HEAD").stdout.strip()
        target_episode = repository / "episodes" / "2026-07-10" / "01_frontier_ml_roundup"
        target_episode.mkdir(parents=True)
        (target_episode / "manifest.json").write_text("{}\n", encoding="utf-8")
        (repository / "data" / "memory" / "vocab.json").write_text('{"later":true}\n', encoding="utf-8")
        self._git(repository, "add", "episodes", "data")
        self._git(repository, "commit", "-m", "later context")
        harness_commit = self._git(repository, "rev-parse", "HEAD").stdout.strip()
        (repository / ".worktrees").mkdir()
        harness_root = repository / "harness"
        harness_root.mkdir()
        historical_root = repository / "historical"
        historical_root.mkdir()
        candidate_source = repository / "fixture.json"
        candidate_source.write_text(
            json.dumps(
                [
                    {"paper_id": "paper-c"},
                    {"paper_id": "paper-a"},
                    {"paper_id": "paper-d"},
                    {"paper_id": "paper-b"},
                ],
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
        config = ExperimentConfig(
            repository_root=repository,
            harness_root=harness_root,
            harness_commit=harness_commit,
            historical_root=historical_root,
            candidate_source=candidate_source,
            experiment_id="real-git",
            context_commit=context_commit,
        )

        def runner(command: list[str], *, cwd: Path) -> subprocess.CompletedProcess[str]:
            if command[0] == "git":
                return subprocess.run(command, cwd=cwd, text=True, capture_output=True, check=True)
            if command == ["uv", "sync", "--extra", "dev"]:
                (cwd / ".venv").mkdir()
                return subprocess.CompletedProcess(command, 0, stdout="synced", stderr="")
            if command == ["uv", "run", "python", "--version"]:
                return subprocess.CompletedProcess(command, 0, stdout="Python 3.12.12\n", stderr="")
            raise AssertionError(f"Unexpected command: {command}")

        fingerprint = candidate_fingerprint(candidate_source)
        with (
            patch("paper_radio.experiments.order_inputs.EXPECTED_CANDIDATE_COUNT", fingerprint.count),
            patch("paper_radio.experiments.order_inputs.EXPECTED_SOURCE_SHA256", fingerprint.source_sha256),
            patch("paper_radio.experiments.order_inputs.EXPECTED_CANONICAL_SHA256", fingerprint.canonical_hash),
        ):
            prepared = prepare_experiment_arms(config, run_command=runner)

        for arm_root in (prepared.control.root, prepared.treatment.root):
            self.addCleanup(
                subprocess.run,
                ["git", "worktree", "remove", "--force", str(arm_root)],
                cwd=repository,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertTrue((arm_root / "episodes/2026-07-09/01_frontier_ml_roundup").exists())
            self.assertFalse((arm_root / "episodes/2026-07-10/01_frontier_ml_roundup").exists())
            self.assertEqual(
                (arm_root / "data/memory/vocab.json").read_text(encoding="utf-8"),
                "{}\n",
            )

    def root_for_real_git(self) -> Path:
        repository = self.root / "real-git"
        repository.mkdir()
        self._git(repository, "init")
        self._git(repository, "config", "user.email", "paper-radio@example.com")
        self._git(repository, "config", "user.name", "Paper Radio Tests")
        self._write_context(repository)
        self._git(repository, "add", "episodes", "data")
        self._git(repository, "commit", "-m", "pre-episode context")
        return repository

    def _git(self, repository: Path, *arguments: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", *arguments],
            cwd=repository,
            text=True,
            capture_output=True,
            check=True,
        )


class OrderHarnessExecutionTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.root = Path(self.temporary_directory.name).resolve()
        repository_root = self.root / "repo"
        harness_root = self.root / "harness"
        historical_root = self.root / "historical"
        for path in (repository_root, harness_root, historical_root):
            path.mkdir()
        candidate_source = self.root / "source.json"
        candidate_source.write_text('[{"paper_id":"paper-a"}]\n', encoding="utf-8")
        self.config = ExperimentConfig(
            repository_root=repository_root,
            harness_root=harness_root,
            harness_commit="harness-commit",
            historical_root=historical_root,
            candidate_source=candidate_source,
            experiment_id="execution",
        )
        self.experiment_root = self.config.experiment_root
        self.experiment_root.mkdir(parents=True)
        fingerprint = CandidateFingerprint(
            count=1,
            source_sha256="source",
            canonical_hash="canonical",
            ordered_id_hash="ordered",
            first_paper_ids=("paper-a",),
        )
        self.control = self._arm("control", self.root / "control", fingerprint)
        self.treatment = self._arm("treatment", self.root / "treatment", fingerprint)
        self.prepared = PreparedExperiment(
            config=self.config,
            experiment_root=self.experiment_root,
            control=self.control,
            treatment=self.treatment,
        )
        (self.experiment_root / "experiment.json").write_text(
            json.dumps(
                {
                    "experiment_id": "execution",
                    "status": "prepared",
                    "commands": [],
                    "arms": {
                        "control": {"status": "prepared", "root": str(self.control.root)},
                        "treatment": {"status": "prepared", "root": str(self.treatment.root)},
                    },
                },
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )

    def _arm(self, name: str, root: Path, fingerprint: CandidateFingerprint) -> PreparedArm:
        root.mkdir()
        candidate_path = root / "data/candidates/2026-07-10/arxiv.json"
        candidate_path.parent.mkdir(parents=True)
        candidate_path.write_text('[{"paper_id":"paper-a"}]\n', encoding="utf-8")
        episode = root / "episodes/2026-07-09/01_frontier_ml_roundup"
        episode.mkdir(parents=True)
        (episode / "manifest.json").write_text('{}\n', encoding="utf-8")
        memory = root / "data/memory"
        memory.mkdir(parents=True)
        (memory / "index.json").write_text('{}\n', encoding="utf-8")
        series = root / "data/series"
        series.mkdir(parents=True)
        (series / "episode_angles.jsonl").write_text("", encoding="utf-8")
        return PreparedArm(
            name=name,
            root=root,
            candidate_path=candidate_path,
            candidate=candidate_fingerprint(candidate_path),
            context_hash=hash_context_tree(root),
        )

    def _successful_process(
        self,
        command: list[str],
        *,
        cwd: Path,
        stdout_path: Path,
        stderr_path: Path,
    ) -> int:
        arm_name = "control" if cwd == self.control.root else "treatment"
        order_log = self.experiment_root / "execution-order.log"
        with order_log.open("a", encoding="utf-8") as handle:
            handle.write(arm_name + "\n")
        (cwd / "recorded-command.json").write_text(json.dumps(command), encoding="utf-8")
        stdout_path.parent.mkdir(parents=True, exist_ok=True)
        stdout_path.write_text(
            json.dumps(
                {
                    "episode_path": "episodes/2026-07-10/01_frontier_ml_roundup",
                    "agent_usage": {
                        "run_id": f"run-{arm_name}",
                        "summary_path": f"logs/agent-runs/run-{arm_name}/summary.json",
                    },
                }
            ),
            encoding="utf-8",
        )
        stderr_path.write_text(
            f"Agent usage: run_id=run-{arm_name} summary_path=logs/agent-runs/run-{arm_name}/summary.json\n",
            encoding="utf-8",
        )
        return 0

    def _valid_index(
        self,
        arm_name: str,
        arm_root: Path,
        *,
        cli_result: dict[str, object],
    ) -> ArmArtifactIndex:
        usage = cli_result["agent_usage"]
        assert isinstance(usage, dict)
        return ArmArtifactIndex(
            arm_name=arm_name,
            arm_root=str(arm_root),
            valid=True,
            invalid_reasons=(),
            shortlist_paper_ids=("paper-a",),
            reviewed_paper_ids=("paper-a",),
            episode_paper_ids=("paper-a",),
            file_hashes={},
            source_hashes={},
            review_paths={},
            usage=dict(usage),
        )

    def test_arms_run_serially_with_exact_uncapped_production_command(self) -> None:
        result = run_prepared_experiment(
            self.prepared,
            run_process=self._successful_process,
            build_index=self._valid_index,
        )

        self.assertEqual(result.status, "completed")
        self.assertEqual((self.experiment_root / "execution-order.log").read_text(), "control\ntreatment\n")
        for arm in (self.control, self.treatment):
            command = json.loads((arm.root / "recorded-command.json").read_text(encoding="utf-8"))
            self.assertEqual(command, daily_run_command(arm))
            self.assertIn("--skip-enrichment", command)
            self.assertNotIn("--fresh", command)
            self.assertNotIn("--max-candidates-per-query", command)
        state = json.loads((self.experiment_root / "experiment.json").read_text(encoding="utf-8"))
        self.assertEqual(state["status"], "completed")
        self.assertEqual(state["arms"]["control"]["usage_run_id"], "run-control")
        self.assertEqual(state["arms"]["treatment"]["usage_run_id"], "run-treatment")
        self.assertTrue((self.experiment_root / "control/artifact-index.json").is_file())
        self.assertTrue((self.experiment_root / "treatment/artifact-index.json").is_file())

    def test_control_failure_is_durable_and_prevents_treatment(self) -> None:
        def fail_control(
            command: list[str],
            *,
            cwd: Path,
            stdout_path: Path,
            stderr_path: Path,
        ) -> int:
            stdout_path.parent.mkdir(parents=True, exist_ok=True)
            stdout_path.write_text("partial output\n", encoding="utf-8")
            stderr_path.write_text("control failed\n", encoding="utf-8")
            return 9

        result = run_prepared_experiment(
            self.prepared,
            run_process=fail_control,
            build_index=self._valid_index,
        )

        self.assertEqual(result.status, "control_failed")
        self.assertIsInstance(result.control, ArmExecutionResult)
        self.assertIsNone(result.treatment)
        state = json.loads((self.experiment_root / "experiment.json").read_text(encoding="utf-8"))
        self.assertEqual(state["arms"]["control"]["returncode"], 9)
        self.assertEqual(state["arms"]["treatment"]["status"], "not_started")
        self.assertEqual((self.experiment_root / "control/stderr.log").read_text(), "control failed\n")
        self.assertFalse((self.experiment_root / "treatment").exists())

    def test_treatment_input_drift_after_control_prevents_treatment_launch(self) -> None:
        calls: list[str] = []

        def mutate_waiting_treatment(
            command: list[str],
            *,
            cwd: Path,
            stdout_path: Path,
            stderr_path: Path,
        ) -> int:
            calls.append(cwd.name)
            result = self._successful_process(
                command,
                cwd=cwd,
                stdout_path=stdout_path,
                stderr_path=stderr_path,
            )
            if cwd == self.control.root:
                self.treatment.candidate_path.write_text(
                    '[{"paper_id":"paper-b"}]\n', encoding="utf-8"
                )
            return result

        result = run_prepared_experiment(
            self.prepared,
            run_process=mutate_waiting_treatment,
            build_index=self._valid_index,
        )

        self.assertEqual(result.status, "treatment_failed")
        self.assertEqual(calls, ["control"])
        state = json.loads((self.experiment_root / "experiment.json").read_text(encoding="utf-8"))
        self.assertEqual(state["arms"]["treatment"]["status"], "input_drift")
        self.assertIn("candidate fingerprint", state["arms"]["treatment"]["error"])

    def test_arm_start_validation_rejects_context_and_generated_output_drift(self) -> None:
        validate_arm_start(self.control)
        memory = self.control.root / "data/memory/index.json"
        memory.write_text('{"changed":true}\n', encoding="utf-8")
        with self.assertRaisesRegex(ExperimentPreflightError, "context hash"):
            validate_arm_start(self.control)

        memory.write_text('{}\n', encoding="utf-8")
        (self.control.root / "data/reviews").mkdir(parents=True)
        with self.assertRaisesRegex(ExperimentPreflightError, "preexisting generated output"):
            validate_arm_start(self.control)

    def test_missing_agent_usage_is_invalid_and_prevents_treatment(self) -> None:
        def missing_usage(
            command: list[str],
            *,
            cwd: Path,
            stdout_path: Path,
            stderr_path: Path,
        ) -> int:
            stdout_path.parent.mkdir(parents=True, exist_ok=True)
            stdout_path.write_text('{"episode_path":"episode"}\n', encoding="utf-8")
            stderr_path.write_text("no locator\n", encoding="utf-8")
            return 0

        result = run_prepared_experiment(
            self.prepared,
            run_process=missing_usage,
            build_index=self._valid_index,
        )

        self.assertEqual(result.status, "control_failed")
        state = json.loads((self.experiment_root / "experiment.json").read_text(encoding="utf-8"))
        self.assertEqual(state["arms"]["control"]["status"], "invalid_result")
        self.assertIn("agent_usage", state["arms"]["control"]["error"])

    def test_process_exception_is_durable_and_context_is_not_reused(self) -> None:
        def explode(
            command: list[str],
            *,
            cwd: Path,
            stdout_path: Path,
            stderr_path: Path,
        ) -> int:
            stdout_path.parent.mkdir(parents=True, exist_ok=True)
            stdout_path.write_text("", encoding="utf-8")
            stderr_path.write_text("before exception\n", encoding="utf-8")
            raise OSError("process unavailable")

        result = run_prepared_experiment(
            self.prepared,
            run_process=explode,
            build_index=self._valid_index,
        )
        self.assertEqual(result.status, "control_failed")
        state = json.loads((self.experiment_root / "experiment.json").read_text(encoding="utf-8"))
        self.assertEqual(state["arms"]["control"]["status"], "process_exception")
        self.assertIn("process unavailable", state["arms"]["control"]["error"])

        with self.assertRaisesRegex(ExperimentPreflightError, "prepared experiment status"):
            run_prepared_experiment(
                self.prepared,
                run_process=self._successful_process,
                build_index=self._valid_index,
            )

    def test_invalid_control_artifacts_prevent_treatment(self) -> None:
        def invalid_index(
            arm_name: str,
            arm_root: Path,
            *,
            cli_result: dict[str, object],
        ) -> ArmArtifactIndex:
            valid = self._valid_index(arm_name, arm_root, cli_result=cli_result)
            return ArmArtifactIndex(
                **{
                    **valid.__dict__,
                    "valid": False,
                    "invalid_reasons": ("missing raw event log",),
                }
            )

        result = run_prepared_experiment(
            self.prepared,
            run_process=self._successful_process,
            build_index=invalid_index,
        )

        self.assertEqual(result.status, "control_invalid")
        self.assertIsNone(result.treatment)
        state = json.loads((self.experiment_root / "experiment.json").read_text(encoding="utf-8"))
        self.assertEqual(state["arms"]["control"]["status"], "invalid_artifacts")
        self.assertEqual(state["arms"]["control"]["invalid_reasons"], ["missing raw event log"])
        self.assertEqual(state["arms"]["treatment"]["status"], "not_started")

    def test_streamed_process_tees_both_streams_to_terminal_and_files(self) -> None:
        child = self.root / "child.py"
        child.write_text(
            "import sys\nprint('stdout-line', flush=True)\nprint('stderr-line', file=sys.stderr, flush=True)\n",
            encoding="utf-8",
        )
        stdout_path = self.root / "logs/stdout.log"
        stderr_path = self.root / "logs/stderr.log"
        mirrored_stdout = io.StringIO()
        mirrored_stderr = io.StringIO()

        with redirect_stdout(mirrored_stdout), redirect_stderr(mirrored_stderr):
            returncode = run_streamed_process(
                [sys.executable, str(child)],
                cwd=self.root,
                stdout_path=stdout_path,
                stderr_path=stderr_path,
            )

        self.assertEqual(returncode, 0)
        self.assertEqual(stdout_path.read_text(), "stdout-line\n")
        self.assertEqual(stderr_path.read_text(), "stderr-line\n")
        self.assertEqual(mirrored_stdout.getvalue(), "stdout-line\n")
        self.assertEqual(mirrored_stderr.getvalue(), "stderr-line\n")


if __name__ == "__main__":
    unittest.main()
