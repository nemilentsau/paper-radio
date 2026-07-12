import argparse
import json
import os
import re
import subprocess
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from paper_radio.experiments.order_artifacts import ArmArtifactIndex, load_artifact_index
from paper_radio.experiments.order_comparison import (
    build_comparison,
    classify_experiment,
    load_adjudication,
    write_comparison_outputs,
)
from paper_radio.experiments.order_harness import (
    EXPERIMENT_ID,
    PRE_EPISODE_CONTEXT_COMMIT,
    ExperimentConfig,
    ExperimentExecutionResult,
    PreparedExperiment,
    prepare_experiment_arms,
    run_prepared_experiment,
)
from paper_radio.experiments.order_inputs import SHUFFLE_SEED

_SAFE_EXPERIMENT_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


@dataclass(frozen=True)
class OrderExperimentOptions:
    candidate_source: Path
    historical_root: Path
    repository_root: Path | None
    experiment_id: str
    seed: int
    context_commit: str
    adjudication: Path | None
    render_only: bool


PrepareExperiment = Callable[[ExperimentConfig], PreparedExperiment]
ExecuteExperiment = Callable[[PreparedExperiment], ExperimentExecutionResult]
LoadIndex = Callable[[Path], ArmArtifactIndex]


def _absolute_path(value: str) -> Path:
    path = Path(value)
    if not path.is_absolute():
        raise argparse.ArgumentTypeError("path must be absolute")
    return path


def parse_args(argv: Sequence[str] | None = None) -> OrderExperimentOptions:
    parser = argparse.ArgumentParser(description="Run the frontier candidate-order robustness experiment.")
    parser.add_argument("--candidate-source", required=True, type=_absolute_path)
    parser.add_argument("--historical-root", required=True, type=_absolute_path)
    parser.add_argument("--repository-root", type=_absolute_path)
    parser.add_argument("--experiment-id", default=EXPERIMENT_ID)
    parser.add_argument("--seed", default=SHUFFLE_SEED, type=int)
    parser.add_argument("--context-commit", default=PRE_EPISODE_CONTEXT_COMMIT)
    parser.add_argument("--adjudication", type=_absolute_path)
    parser.add_argument("--render-only", action="store_true")
    namespace = parser.parse_args(argv)
    if namespace.render_only and namespace.adjudication is None:
        parser.error("--render-only requires --adjudication")
    if namespace.adjudication is not None and not namespace.render_only:
        parser.error("--adjudication is only accepted with --render-only")
    if not _SAFE_EXPERIMENT_ID.fullmatch(namespace.experiment_id):
        parser.error("--experiment-id must be a safe single path segment")
    return OrderExperimentOptions(
        candidate_source=namespace.candidate_source,
        historical_root=namespace.historical_root,
        repository_root=namespace.repository_root,
        experiment_id=namespace.experiment_id,
        seed=namespace.seed,
        context_commit=namespace.context_commit,
        adjudication=namespace.adjudication,
        render_only=namespace.render_only,
    )


def _git_output(cwd: Path, *arguments: str) -> str:
    result = subprocess.run(
        ["git", *arguments],
        cwd=cwd,
        text=True,
        capture_output=True,
        check=True,
    )
    return result.stdout.strip()


def discover_repository_root(harness_root: Path) -> Path:
    common_directory = Path(
        _git_output(harness_root, "rev-parse", "--path-format=absolute", "--git-common-dir")
    ).resolve()
    if common_directory.name != ".git":
        raise ValueError(f"Git common directory is not a .git directory: {common_directory}")
    return common_directory.parent


def discover_harness_commit(harness_root: Path) -> str:
    return _git_output(harness_root, "rev-parse", "HEAD")


def _copy_exact_atomic(source: Path, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            handle.write(source.read_bytes())
            handle.flush()
            os.fsync(handle.fileno())
            temporary_path = Path(handle.name)
        temporary_path.replace(destination)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def _publish_comparison(
    experiment_root: Path,
    report_dir: Path,
    comparison: dict[str, object],
    adjudication_path: Path | None,
) -> tuple[str, Path, Path]:
    adjudication = load_adjudication(adjudication_path) if adjudication_path is not None else None
    canonical_dir = experiment_root / "comparison"
    canonical_json, canonical_markdown = write_comparison_outputs(
        canonical_dir, comparison, adjudication
    )
    report_json = report_dir / "comparison.json"
    report_markdown = report_dir / "comparison.md"
    _copy_exact_atomic(canonical_json, report_json)
    _copy_exact_atomic(canonical_markdown, report_markdown)
    return classify_experiment(comparison, adjudication), report_json, report_markdown


def _usage_summary_path(index: ArmArtifactIndex) -> str | None:
    value = index.usage.get("summary_path")
    return value if isinstance(value, str) else None


def _validate_index_identity(
    index: ArmArtifactIndex,
    *,
    expected_name: str,
    expected_root: Path,
) -> None:
    if index.arm_name != expected_name:
        raise ValueError(
            f"{expected_name} artifact index name is {index.arm_name!r}"
        )
    if Path(index.arm_root).resolve() != expected_root.resolve():
        raise ValueError(
            f"{expected_name} artifact index root differs from prepared arm root"
        )


def run_order_experiment(
    options: OrderExperimentOptions,
    *,
    harness_root: Path | None = None,
    harness_commit: str | None = None,
    prepare: PrepareExperiment = prepare_experiment_arms,
    execute: ExecuteExperiment = run_prepared_experiment,
    load_index: LoadIndex = load_artifact_index,
) -> dict[str, object]:
    resolved_harness_root = (harness_root or Path.cwd()).resolve()
    repository_root = (
        options.repository_root.resolve()
        if options.repository_root is not None
        else discover_repository_root(resolved_harness_root)
    )
    commit = harness_commit or discover_harness_commit(resolved_harness_root)
    config = ExperimentConfig(
        repository_root=repository_root,
        harness_root=resolved_harness_root,
        harness_commit=commit,
        historical_root=options.historical_root,
        candidate_source=options.candidate_source,
        experiment_id=options.experiment_id,
        context_commit=options.context_commit,
        seed=options.seed,
    )
    report_dir = resolved_harness_root / "reports" / "experiments" / options.experiment_id
    if not options.render_only and report_dir.exists():
        raise FileExistsError(f"report directory already exists: {report_dir}")

    if options.render_only:
        experiment_root = config.experiment_root
    else:
        prepared = prepare(config)
        execution = execute(prepared)
        if execution.status != "completed":
            return {
                "status": execution.status,
                "experiment_root": str(prepared.experiment_root),
                "control_root": str(prepared.control.root),
                "treatment_root": str(prepared.treatment.root),
            }
        experiment_root = prepared.experiment_root

    control_index_path = experiment_root / "control" / "artifact-index.json"
    treatment_index_path = experiment_root / "treatment" / "artifact-index.json"
    control_index = load_index(control_index_path)
    treatment_index = load_index(treatment_index_path)
    _validate_index_identity(
        control_index,
        expected_name="control",
        expected_root=config.control_root,
    )
    _validate_index_identity(
        treatment_index,
        expected_name="treatment",
        expected_root=config.treatment_root,
    )
    control_root = Path(control_index.arm_root)
    treatment_root = Path(treatment_index.arm_root)
    comparison = build_comparison(
        control_root,
        control_index,
        treatment_root,
        treatment_index,
        options.historical_root,
    )
    status, report_json, report_markdown = _publish_comparison(
        experiment_root,
        report_dir,
        comparison,
        options.adjudication,
    )
    return {
        "status": status,
        "experiment_root": str(experiment_root),
        "control_root": str(control_root),
        "treatment_root": str(treatment_root),
        "control_usage_summary_path": _usage_summary_path(control_index),
        "treatment_usage_summary_path": _usage_summary_path(treatment_index),
        "comparison_json": str(report_json),
        "comparison_markdown": str(report_markdown),
    }


def main(argv: Sequence[str] | None = None) -> int:
    result = run_order_experiment(parse_args(argv))
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["status"] in {
        "pending_human_review",
        "inconclusive",
        "exact_recovery",
        "operationally_stable",
        "materially_order_sensitive",
    } else 1


if __name__ == "__main__":
    raise SystemExit(main())
