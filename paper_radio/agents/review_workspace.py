import logging
import os
import shutil
import tempfile
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from paper_radio.agents.contracts import job_contract

LOGGER = logging.getLogger(__name__)


def _relative_job_path(value: object, label: str) -> Path:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{label} must be a non-empty project-relative path: {value!r}")
    relative = Path(value)
    if relative.is_absolute() or relative == Path(".") or ".." in relative.parts:
        raise ValueError(f"{label} must be a non-empty project-relative path: {value!r}")
    return relative


def _resolved_project_path(project_root: Path, relative: Path, label: str) -> Path:
    resolved_root = project_root.resolve()
    resolved_path = (resolved_root / relative).resolve()
    try:
        resolved_path.relative_to(resolved_root)
    except ValueError as error:
        raise ValueError(f"{label} resolves outside project root: {relative.as_posix()}") from error
    return resolved_path


def _copy_declared_file(
    project_root: Path,
    workspace_root: Path,
    value: object,
    label: str,
) -> None:
    relative = _relative_job_path(value, label)
    source = _resolved_project_path(project_root, relative, label)
    if not source.is_file():
        raise ValueError(f"{label} is a missing file: {relative.as_posix()}")
    target = workspace_root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


@dataclass(frozen=True)
class ReviewWorkspace:
    root: Path
    output_relative_path: Path
    canonical_output_path: Path

    @property
    def staged_output_path(self) -> Path:
        return self.root / self.output_relative_path

    def publish(self) -> None:
        self.canonical_output_path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            dir=self.canonical_output_path.parent,
            prefix=f".{self.canonical_output_path.name}.",
            suffix=".tmp",
        )
        temporary_path = Path(temporary_name)
        try:
            os.close(descriptor)
            shutil.copyfile(self.staged_output_path, temporary_path)
            temporary_path.replace(self.canonical_output_path)
        finally:
            temporary_path.unlink(missing_ok=True)


@contextmanager
def isolated_review_workspace(
    project_root: Path,
    job: Mapping[str, object],
) -> Iterator[ReviewWorkspace]:
    if job.get("kind") != "review":
        raise ValueError("isolated review workspace requires a review job")

    input_paths = job.get("input_paths")
    if not isinstance(input_paths, (list, tuple)) or not input_paths:
        raise ValueError("review input_paths must be a non-empty list")

    output_relative_path = _relative_job_path(job.get("output_path"), "review output_path")
    canonical_output_path = _resolved_project_path(
        project_root,
        output_relative_path,
        "review output_path",
    )
    paper_id = "".join(
        character if character.isalnum() or character in "-_" else "-"
        for character in str(job.get("paper_id", "review"))
    ).strip("-")
    if not paper_id:
        paper_id = "review"
    system_temp_root = Path(tempfile.gettempdir()).resolve()
    workspace_root = Path(
        tempfile.mkdtemp(
            prefix=f"paper-radio-review-{paper_id}-",
            dir=system_temp_root,
        )
    )

    try:
        resolved_workspace_root = workspace_root.resolve()
        resolved_project_root = project_root.resolve()
        try:
            resolved_workspace_root.relative_to(resolved_project_root)
        except ValueError:
            pass
        else:
            raise ValueError(f"review workspace must be outside project root: {resolved_workspace_root}")

        for index, input_path in enumerate(input_paths):
            _copy_declared_file(
                project_root,
                workspace_root,
                input_path,
                f"review input_paths[{index}]",
            )
        _copy_declared_file(
            project_root,
            workspace_root,
            job_contract("review").schema_path,
            "review schema_path",
        )
        staged_output_path = workspace_root / output_relative_path
        staged_output_path.parent.mkdir(parents=True, exist_ok=True)
        yield ReviewWorkspace(
            root=workspace_root,
            output_relative_path=output_relative_path,
            canonical_output_path=canonical_output_path,
        )
    finally:
        try:
            shutil.rmtree(workspace_root)
        except OSError as error:
            LOGGER.warning(
                "Failed to remove isolated review workspace %s: %s",
                workspace_root,
                error,
            )
