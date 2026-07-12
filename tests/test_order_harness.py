import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from paper_radio.experiments.order_harness import (
    PREEXISTING_OUTPUT_PATHS,
    ExperimentConfig,
    ExperimentPreflightError,
    prepare_experiment_arms,
)
from paper_radio.experiments.order_inputs import candidate_fingerprint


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


if __name__ == "__main__":
    unittest.main()
