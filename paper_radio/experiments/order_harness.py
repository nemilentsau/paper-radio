import json
import os
import re
import selectors
import subprocess
import sys
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Protocol, TextIO, cast

from paper_radio.experiments.order_artifacts import (
    ArmArtifactIndex,
    build_artifact_index,
    write_artifact_index,
)
from paper_radio.experiments.order_inputs import (
    EXPECTED_PYTHON_VERSION,
    SHUFFLE_SEED,
    CandidateFingerprint,
    candidate_fingerprint,
    hash_context_tree,
    prepare_candidate_arms,
    validate_frozen_source,
)

PRE_EPISODE_CONTEXT_COMMIT = "e950fe35a79b53ba90bab8c26e9fe17f3fe90b77"
EXPERIMENT_ID = "2026-07-12-frontier-order-robustness"
RUN_DATE = "2026-07-10"
EPISODE_PATH = Path("episodes/2026-07-10/01_frontier_ml_roundup")
PREEXISTING_OUTPUT_PATHS = (
    Path("agent_jobs/manifests"),
    Path("data/papers"),
    Path("data/reviews"),
    Path("data/triage/shortlists/2026-07-10/arxiv.json"),
    Path("logs/agent-runs"),
    EPISODE_PATH,
)
_SAFE_EXPERIMENT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


class CommandRunner(Protocol):
    def __call__(
        self,
        command: list[str],
        *,
        cwd: Path,
    ) -> subprocess.CompletedProcess[str]: ...


class ProcessRunner(Protocol):
    def __call__(
        self,
        command: list[str],
        *,
        cwd: Path,
        stdout_path: Path,
        stderr_path: Path,
    ) -> int: ...


class ArtifactIndexer(Protocol):
    def __call__(
        self,
        arm_name: str,
        arm_root: Path,
        *,
        cli_result: dict[str, object],
    ) -> ArmArtifactIndex: ...


@dataclass(frozen=True)
class ExperimentConfig:
    repository_root: Path
    harness_root: Path
    harness_commit: str
    historical_root: Path
    candidate_source: Path
    experiment_id: str = EXPERIMENT_ID
    context_commit: str = PRE_EPISODE_CONTEXT_COMMIT
    seed: int = SHUFFLE_SEED

    @property
    def experiment_root(self) -> Path:
        return self.harness_root / "logs" / "experiments" / self.experiment_id

    @property
    def control_root(self) -> Path:
        return self.repository_root / ".worktrees" / f"{self.experiment_id}-control"

    @property
    def treatment_root(self) -> Path:
        return self.repository_root / ".worktrees" / f"{self.experiment_id}-shuffled-{self.seed}"

    @property
    def control_candidate_path(self) -> Path:
        return self.control_root / "data" / "candidates" / RUN_DATE / "arxiv.json"

    @property
    def treatment_candidate_path(self) -> Path:
        return self.treatment_root / "data" / "candidates" / RUN_DATE / "arxiv.json"


@dataclass(frozen=True)
class PreparedArm:
    name: str
    root: Path
    candidate_path: Path
    candidate: CandidateFingerprint
    context_hash: str


@dataclass(frozen=True)
class PreparedExperiment:
    config: ExperimentConfig
    experiment_root: Path
    control: PreparedArm
    treatment: PreparedArm


@dataclass(frozen=True)
class ArmExecutionResult:
    name: str
    status: str
    returncode: int
    stdout_path: Path
    stderr_path: Path
    cli_result: dict[str, object] | None


@dataclass(frozen=True)
class ExperimentExecutionResult:
    status: str
    control: ArmExecutionResult
    treatment: ArmExecutionResult | None


class ExperimentPreflightError(RuntimeError):
    """Raised when an experiment cannot start without contaminating its arms."""


def _default_command_runner(
    command: list[str],
    *,
    cwd: Path,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=cwd,
        text=True,
        capture_output=True,
        check=True,
    )


def _write_json_atomic(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
            temporary_path = Path(handle.name)
        temporary_path.replace(path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def _require_descendant(parent: Path, candidate: Path, label: str) -> Path:
    resolved_parent = parent.resolve()
    resolved_candidate = candidate.resolve()
    try:
        resolved_candidate.relative_to(resolved_parent)
    except ValueError as error:
        raise ExperimentPreflightError(f"{label} must stay beneath {resolved_parent}") from error
    return resolved_candidate


def _initial_state(config: ExperimentConfig) -> dict[str, object]:
    return {
        "experiment_id": config.experiment_id,
        "status": "preparing",
        "harness_commit": config.harness_commit,
        "context_commit": config.context_commit,
        "candidate_source": str(config.candidate_source.resolve()),
        "historical_root": str(config.historical_root.resolve()),
        "seed": config.seed,
        "commands": [],
        "arms": {
            "control": {"status": "not_started", "root": str(config.control_root.resolve())},
            "treatment": {"status": "not_started", "root": str(config.treatment_root.resolve())},
        },
    }


def _record_command(
    state: dict[str, object],
    command: list[str],
    cwd: Path,
    returncode: int,
) -> None:
    commands = state.get("commands")
    if not isinstance(commands, list):
        raise AssertionError("experiment commands state must be a list")
    commands.append(
        {
            "command": list(command),
            "cwd": str(cwd.resolve()),
            "returncode": returncode,
        }
    )


def _run_setup_command(
    config: ExperimentConfig,
    state: dict[str, object],
    command: list[str],
    *,
    cwd: Path,
    run_command: CommandRunner,
) -> subprocess.CompletedProcess[str]:
    try:
        result = run_command(command, cwd=cwd)
    except subprocess.CalledProcessError as error:
        _record_command(state, command, cwd, error.returncode)
        _write_json_atomic(config.experiment_root / "experiment.json", state)
        raise ExperimentPreflightError(
            f"setup command failed with exit {error.returncode}: {' '.join(command[:3])}"
        ) from error
    _record_command(state, command, cwd, result.returncode)
    _write_json_atomic(config.experiment_root / "experiment.json", state)
    if result.returncode != 0:
        raise ExperimentPreflightError(
            f"setup command failed with exit {result.returncode}: {' '.join(command[:3])}"
        )
    return result


def _registered_worktrees(output: str) -> set[Path]:
    paths: set[Path] = set()
    for line in output.splitlines():
        if line.startswith("worktree "):
            paths.add(Path(line.removeprefix("worktree ")).resolve())
    return paths


def _validate_no_generated_outputs(root: Path) -> None:
    for relative_path in PREEXISTING_OUTPUT_PATHS:
        path = root / relative_path
        if path.exists() or path.is_symlink():
            raise ExperimentPreflightError(f"preexisting generated output found: {relative_path.as_posix()}")


def _validate_context(root: Path) -> str:
    july_nine = root / "episodes" / "2026-07-09" / "01_frontier_ml_roundup"
    if not july_nine.is_dir():
        raise ExperimentPreflightError("restored context is missing the July 9 frontier episode")
    for relative_path in (
        EPISODE_PATH,
        Path("episodes/2026-07-11/02_applied_domain_ml_roundup"),
    ):
        if (root / relative_path).exists():
            raise ExperimentPreflightError(f"restored context retained later episode: {relative_path.as_posix()}")
    _validate_no_generated_outputs(root)
    return hash_context_tree(root)


def _python_version(result: subprocess.CompletedProcess[str]) -> str:
    for stream in (result.stdout or "", result.stderr or ""):
        match = re.search(r"(?m)^Python \d+\.\d+\.\d+\s*$", stream)
        if match is not None:
            return match.group(0).strip()
    return ""


def _prepare_arm_root(
    config: ExperimentConfig,
    state: dict[str, object],
    *,
    name: str,
    root: Path,
    run_command: CommandRunner,
) -> str:
    arms = state.get("arms")
    if not isinstance(arms, dict) or not isinstance(arms.get(name), dict):
        raise AssertionError(f"missing arm state for {name}")
    arm_state = arms[name]
    assert isinstance(arm_state, dict)
    arm_state["status"] = "creating"
    _write_json_atomic(config.experiment_root / "experiment.json", state)

    _run_setup_command(
        config,
        state,
        ["git", "worktree", "add", "--detach", str(root), config.harness_commit],
        cwd=config.repository_root,
        run_command=run_command,
    )
    arm_state["status"] = "restoring_context"
    _write_json_atomic(config.experiment_root / "experiment.json", state)
    _run_setup_command(
        config,
        state,
        [
            "git",
            "restore",
            f"--source={config.context_commit}",
            "--staged",
            "--worktree",
            "--",
            "episodes",
            "data/memory",
            "data/series/episode_angles.jsonl",
        ],
        cwd=root,
        run_command=run_command,
    )
    context_hash = _validate_context(root)
    arm_state["context_hash"] = context_hash
    arm_state["status"] = "syncing"
    _write_json_atomic(config.experiment_root / "experiment.json", state)
    _run_setup_command(
        config,
        state,
        ["uv", "sync", "--extra", "dev"],
        cwd=root,
        run_command=run_command,
    )
    version_result = _run_setup_command(
        config,
        state,
        ["uv", "run", "python", "--version"],
        cwd=root,
        run_command=run_command,
    )
    expected_version = "Python " + ".".join(str(part) for part in EXPECTED_PYTHON_VERSION)
    actual_version = _python_version(version_result)
    if actual_version != expected_version:
        raise ExperimentPreflightError(f"arm requires {expected_version}, got {actual_version or 'no version'}")
    arm_state["python_version"] = actual_version
    arm_state["status"] = "root_prepared"
    _write_json_atomic(config.experiment_root / "experiment.json", state)
    return context_hash


def prepare_experiment_arms(
    config: ExperimentConfig,
    *,
    run_command: CommandRunner = _default_command_runner,
) -> PreparedExperiment:
    if not _SAFE_EXPERIMENT_ID.fullmatch(config.experiment_id):
        raise ExperimentPreflightError("experiment_id must be a safe single path segment")
    repository_root = config.repository_root.resolve()
    harness_root = config.harness_root.resolve()
    experiment_root = _require_descendant(
        harness_root / "logs" / "experiments",
        config.experiment_root,
        "experiment root",
    )
    control_root = _require_descendant(repository_root / ".worktrees", config.control_root, "control worktree")
    treatment_root = _require_descendant(
        repository_root / ".worktrees",
        config.treatment_root,
        "treatment worktree",
    )
    if experiment_root.exists():
        raise ExperimentPreflightError(f"experiment root already exists: {experiment_root}")
    for root in (control_root, treatment_root):
        if root.exists() or root.is_symlink():
            raise ExperimentPreflightError(f"arm worktree path already exists: {root}")
    if not config.candidate_source.is_absolute() or not config.historical_root.is_absolute():
        raise ExperimentPreflightError("candidate source and historical root must be absolute paths")

    state = _initial_state(config)
    experiment_root.mkdir(parents=True)
    _write_json_atomic(experiment_root / "experiment.json", state)
    try:
        validate_frozen_source(config.candidate_source)
        worktree_result = _run_setup_command(
            config,
            state,
            ["git", "worktree", "list", "--porcelain"],
            cwd=repository_root,
            run_command=run_command,
        )
        registered = _registered_worktrees(worktree_result.stdout or "")
        for root in (control_root, treatment_root):
            if root in registered:
                raise ExperimentPreflightError(f"arm worktree is already registered: {root}")

        control_context_hash = _prepare_arm_root(
            config,
            state,
            name="control",
            root=control_root,
            run_command=run_command,
        )
        treatment_context_hash = _prepare_arm_root(
            config,
            state,
            name="treatment",
            root=treatment_root,
            run_command=run_command,
        )
        if control_context_hash != treatment_context_hash:
            raise ExperimentPreflightError("control and treatment context hashes differ")

        candidates = prepare_candidate_arms(
            config.candidate_source,
            config.control_candidate_path,
            config.treatment_candidate_path,
            seed=config.seed,
        )
        control = PreparedArm(
            name="control",
            root=control_root,
            candidate_path=config.control_candidate_path,
            candidate=candidates.control,
            context_hash=control_context_hash,
        )
        treatment = PreparedArm(
            name="treatment",
            root=treatment_root,
            candidate_path=config.treatment_candidate_path,
            candidate=candidates.treatment,
            context_hash=treatment_context_hash,
        )
        arms = state["arms"]
        assert isinstance(arms, dict)
        for arm in (control, treatment):
            arm_state = arms[arm.name]
            assert isinstance(arm_state, dict)
            arm_state.update(
                {
                    "status": "prepared",
                    "candidate_path": str(arm.candidate_path),
                    "candidate": asdict(arm.candidate),
                    "context_hash": arm.context_hash,
                }
            )
        state["status"] = "prepared"
        _write_json_atomic(experiment_root / "experiment.json", state)
        return PreparedExperiment(
            config=config,
            experiment_root=experiment_root,
            control=control,
            treatment=treatment,
        )
    except Exception as error:
        state["status"] = "preparation_failed"
        state["error"] = str(error)
        _write_json_atomic(experiment_root / "experiment.json", state)
        if isinstance(error, ExperimentPreflightError):
            raise
        raise ExperimentPreflightError(str(error)) from error


def daily_run_command(arm: PreparedArm) -> list[str]:
    candidate_path = arm.candidate_path.relative_to(arm.root).as_posix()
    return [
        "uv",
        "run",
        "python",
        "-m",
        "paper_radio.cli",
        "daily-run",
        "--run-date",
        RUN_DATE,
        "--preset",
        "frontier",
        "--candidate-path",
        candidate_path,
        "--episode-slug",
        "01_frontier_ml_roundup",
        "--title",
        "Frontier ML roundup for 2026-07-10",
        "--episode-type",
        "frontier_ml_roundup",
        "--agent",
        "codex",
        "--skip-enrichment",
    ]


def validate_arm_start(arm: PreparedArm) -> None:
    current_candidate = candidate_fingerprint(arm.candidate_path)
    if current_candidate != arm.candidate:
        raise ExperimentPreflightError(f"{arm.name} candidate fingerprint changed after preparation")
    current_context_hash = hash_context_tree(arm.root)
    if current_context_hash != arm.context_hash:
        raise ExperimentPreflightError(f"{arm.name} context hash changed after preparation")
    _validate_no_generated_outputs(arm.root)


def run_streamed_process(
    command: list[str],
    *,
    cwd: Path,
    stdout_path: Path,
    stderr_path: Path,
) -> int:
    stdout_path.parent.mkdir(parents=True, exist_ok=True)
    stderr_path.parent.mkdir(parents=True, exist_ok=True)
    with (
        stdout_path.open("w", encoding="utf-8") as stdout_log,
        stderr_path.open("w", encoding="utf-8") as stderr_log,
    ):
        process = subprocess.Popen(
            command,
            cwd=cwd,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            bufsize=1,
        )
        if process.stdout is None or process.stderr is None:
            process.kill()
            process.wait()
            raise RuntimeError("streamed subprocess did not expose stdout and stderr pipes")
        selector = selectors.DefaultSelector()
        selector.register(process.stdout, selectors.EVENT_READ, (stdout_log, sys.stdout))
        selector.register(process.stderr, selectors.EVENT_READ, (stderr_log, sys.stderr))
        try:
            while selector.get_map():
                for key, _ in selector.select():
                    stream = cast(TextIO, key.fileobj)
                    line = stream.readline()
                    if not line:
                        selector.unregister(key.fileobj)
                        continue
                    log_file, mirror = key.data
                    log_file.write(line)
                    log_file.flush()
                    mirror.write(line)
                    mirror.flush()
        finally:
            selector.close()
            process.stdout.close()
            process.stderr.close()
        return process.wait()


def _load_experiment_state(path: Path) -> dict[str, object]:
    loaded = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ExperimentPreflightError("experiment state must be a JSON object")
    return loaded


def _arm_state(state: dict[str, object], name: str) -> dict[str, object]:
    arms = state.get("arms")
    if not isinstance(arms, dict) or not isinstance(arms.get(name), dict):
        raise ExperimentPreflightError(f"experiment state is missing arm {name!r}")
    arm_state = arms[name]
    assert isinstance(arm_state, dict)
    return arm_state


def _parse_cli_result(stdout_path: Path) -> dict[str, object]:
    try:
        loaded = json.loads(stdout_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"production stdout is not one JSON object: {error}") from error
    if not isinstance(loaded, dict):
        raise ValueError("production stdout must be a JSON object")
    usage = loaded.get("agent_usage")
    if not isinstance(usage, dict):
        raise ValueError("production result is missing agent_usage")
    for field in ("run_id", "summary_path"):
        if not isinstance(usage.get(field), str) or not str(usage[field]).strip():
            raise ValueError(f"production agent_usage is missing {field}")
    return loaded


def _execute_arm(
    prepared: PreparedExperiment,
    arm: PreparedArm,
    state: dict[str, object],
    *,
    run_process: ProcessRunner,
    build_index: ArtifactIndexer,
) -> ArmExecutionResult:
    state_path = prepared.experiment_root / "experiment.json"
    arm_state = _arm_state(state, arm.name)
    log_root = prepared.experiment_root / arm.name
    stdout_path = log_root / "stdout.log"
    stderr_path = log_root / "stderr.log"
    command = daily_run_command(arm)
    try:
        validate_arm_start(arm)
    except (OSError, ValueError, ExperimentPreflightError) as error:
        arm_state.update(
            {
                "status": "input_drift",
                "returncode": -1,
                "error": str(error),
            }
        )
        _write_json_atomic(state_path, state)
        return ArmExecutionResult(
            name=arm.name,
            status="input_drift",
            returncode=-1,
            stdout_path=stdout_path,
            stderr_path=stderr_path,
            cli_result=None,
        )
    arm_state.update(
        {
            "status": "running",
            "production_command": command,
            "stdout_path": str(stdout_path),
            "stderr_path": str(stderr_path),
        }
    )
    _write_json_atomic(state_path, state)
    try:
        returncode = run_process(
            command,
            cwd=arm.root,
            stdout_path=stdout_path,
            stderr_path=stderr_path,
        )
    except Exception as error:
        arm_state.update(
            {
                "status": "process_exception",
                "returncode": -1,
                "error": str(error),
            }
        )
        _write_json_atomic(state_path, state)
        return ArmExecutionResult(
            name=arm.name,
            status="process_exception",
            returncode=-1,
            stdout_path=stdout_path,
            stderr_path=stderr_path,
            cli_result=None,
        )

    arm_state["returncode"] = returncode
    if returncode != 0:
        arm_state["status"] = "subprocess_failed"
        _write_json_atomic(state_path, state)
        return ArmExecutionResult(
            name=arm.name,
            status="subprocess_failed",
            returncode=returncode,
            stdout_path=stdout_path,
            stderr_path=stderr_path,
            cli_result=None,
        )
    try:
        cli_result = _parse_cli_result(stdout_path)
    except ValueError as error:
        arm_state.update({"status": "invalid_result", "error": str(error)})
        _write_json_atomic(state_path, state)
        return ArmExecutionResult(
            name=arm.name,
            status="invalid_result",
            returncode=returncode,
            stdout_path=stdout_path,
            stderr_path=stderr_path,
            cli_result=None,
        )

    usage = cli_result["agent_usage"]
    assert isinstance(usage, dict)
    artifact_index_path = log_root / "artifact-index.json"
    try:
        artifact_index = build_index(arm.name, arm.root, cli_result=cli_result)
        write_artifact_index(artifact_index_path, artifact_index)
    except Exception as error:
        arm_state.update(
            {
                "status": "invalid_artifacts",
                "error": str(error),
                "invalid_reasons": [str(error)],
                "artifact_index_path": str(artifact_index_path),
            }
        )
        _write_json_atomic(state_path, state)
        return ArmExecutionResult(
            name=arm.name,
            status="invalid_artifacts",
            returncode=returncode,
            stdout_path=stdout_path,
            stderr_path=stderr_path,
            cli_result=cli_result,
        )
    if not artifact_index.valid:
        arm_state.update(
            {
                "status": "invalid_artifacts",
                "error": "; ".join(artifact_index.invalid_reasons),
                "invalid_reasons": list(artifact_index.invalid_reasons),
                "artifact_index_path": str(artifact_index_path),
            }
        )
        _write_json_atomic(state_path, state)
        return ArmExecutionResult(
            name=arm.name,
            status="invalid_artifacts",
            returncode=returncode,
            stdout_path=stdout_path,
            stderr_path=stderr_path,
            cli_result=cli_result,
        )
    arm_state.update(
        {
            "status": "completed",
            "usage_run_id": usage["run_id"],
            "usage_summary_path": usage["summary_path"],
            "artifact_index_path": str(artifact_index_path),
        }
    )
    _write_json_atomic(state_path, state)
    return ArmExecutionResult(
        name=arm.name,
        status="completed",
        returncode=returncode,
        stdout_path=stdout_path,
        stderr_path=stderr_path,
        cli_result=cli_result,
    )


def run_prepared_experiment(
    prepared: PreparedExperiment,
    *,
    run_process: ProcessRunner = run_streamed_process,
    build_index: ArtifactIndexer = build_artifact_index,
) -> ExperimentExecutionResult:
    state_path = prepared.experiment_root / "experiment.json"
    state = _load_experiment_state(state_path)
    if state.get("status") != "prepared":
        raise ExperimentPreflightError(
            f"prepared experiment status must be 'prepared', got {state.get('status')!r}"
        )
    state["status"] = "running"
    _arm_state(state, "control")["status"] = "not_started"
    _arm_state(state, "treatment")["status"] = "not_started"
    _write_json_atomic(state_path, state)

    control = _execute_arm(
        prepared,
        prepared.control,
        state,
        run_process=run_process,
        build_index=build_index,
    )
    if control.status != "completed":
        state["status"] = "control_invalid" if control.status == "invalid_artifacts" else "control_failed"
        _write_json_atomic(state_path, state)
        return ExperimentExecutionResult(status=str(state["status"]), control=control, treatment=None)

    treatment = _execute_arm(
        prepared,
        prepared.treatment,
        state,
        run_process=run_process,
        build_index=build_index,
    )
    if treatment.status != "completed":
        state["status"] = "treatment_invalid" if treatment.status == "invalid_artifacts" else "treatment_failed"
        _write_json_atomic(state_path, state)
        return ExperimentExecutionResult(status=str(state["status"]), control=control, treatment=treatment)

    state["status"] = "completed"
    _write_json_atomic(state_path, state)
    return ExperimentExecutionResult(status="completed", control=control, treatment=treatment)
