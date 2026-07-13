from __future__ import annotations

import hashlib
import hmac
import json
import os
import stat
from dataclasses import dataclass
from pathlib import Path

_TRACKED_JSONL_PATHS = (
    Path("data/editorial/episode_reviews.jsonl"),
    Path("data/editorial/paper_decisions.jsonl"),
    Path("data/editorial/research_ideas.jsonl"),
    Path("data/series/episode_angles.jsonl"),
)
_IGNORED_RUNTIME_PATHS = (
    Path("agent_jobs/manifests"),
    Path("data/candidates"),
    Path("data/papers"),
    Path("data/reviews"),
    Path("data/triage"),
    Path("logs"),
)
_RETAINED_PATHS = (Path("data/memory/vocab.json"),)


class ResetError(RuntimeError):
    pass


@dataclass(frozen=True)
class ResetPreview:
    tracked_paths: tuple[str, ...]
    ignored_paths: tuple[str, ...]
    retained_paths: tuple[str, ...]
    confirmation: str

    def to_dict(self) -> dict[str, object]:
        return {
            "tracked_paths": list(self.tracked_paths),
            "ignored_paths": list(self.ignored_paths),
            "retained_paths": list(self.retained_paths),
            "confirmation": self.confirmation,
        }


@dataclass(frozen=True)
class ResetResult:
    deleted: tuple[str, ...]
    already_absent: tuple[str, ...]
    retained: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "deleted": list(self.deleted),
            "already_absent": list(self.already_absent),
            "retained": list(self.retained),
        }


@dataclass(frozen=True)
class _ResetState:
    preview: ResetPreview
    fingerprints: tuple[tuple[str, str], ...]
    already_absent: tuple[str, ...]


def _project_root(root: Path) -> Path:
    project = Path(os.path.abspath(root))
    try:
        metadata = os.lstat(project)
    except OSError as error:
        raise ResetError(f"Reset project root is unavailable: {project}: {error}") from error
    if stat.S_ISLNK(metadata.st_mode):
        raise ResetError("Reset project root must not be a symlink")
    if not stat.S_ISDIR(metadata.st_mode):
        raise ResetError(f"Reset project root must be a directory: {project}")
    return project


def _relative(path: Path) -> str:
    return path.as_posix()


def _validate_path_ancestors(project: Path, relative: Path, label: str) -> Path:
    current = project
    for part in relative.parts:
        current = current / part
        try:
            metadata = os.lstat(current)
        except FileNotFoundError:
            break
        except OSError as error:
            raise ResetError(f"Could not inspect {label} {current}: {error}") from error
        if stat.S_ISLNK(metadata.st_mode):
            raise ResetError(f"Refusing reset because {label} contains a symlink: {current}")
    return project / relative


def _regular_tree_entries(path: Path, label: str) -> list[Path]:
    try:
        root_metadata = os.lstat(path)
    except OSError as error:
        raise ResetError(f"Could not inspect {label}: {error}") from error
    if not stat.S_ISDIR(root_metadata.st_mode):
        raise ResetError(f"{label} must be a directory: {path}")
    files: list[Path] = []
    pending = [path]
    while pending:
        directory = pending.pop()
        try:
            entries = sorted(os.scandir(directory), key=lambda entry: os.fsencode(entry.name))
        except OSError as error:
            raise ResetError(f"Could not scan {label} at {directory}: {error}") from error
        for entry in entries:
            try:
                metadata = entry.stat(follow_symlinks=False)
            except OSError as error:
                raise ResetError(f"Could not inspect {label} entry {entry.path}: {error}") from error
            entry_path = Path(entry.path)
            if stat.S_ISLNK(metadata.st_mode):
                raise ResetError(f"Refusing reset because {label} contains a symlink: {entry_path}")
            if stat.S_ISDIR(metadata.st_mode):
                pending.append(entry_path)
            elif stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 1:
                files.append(entry_path)
            elif stat.S_ISREG(metadata.st_mode):
                raise ResetError(f"Refusing reset because {label} contains a hard-linked file: {entry_path}")
            else:
                raise ResetError(f"Refusing reset because {label} contains a non-regular entry: {entry_path}")
    return sorted(files)


def _regular_file(path: Path, label: str) -> os.stat_result:
    try:
        metadata = os.lstat(path)
    except OSError as error:
        raise ResetError(f"Could not inspect {label}: {error}") from error
    if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
        raise ResetError(f"{label} must be a non-aliased regular file: {path}")
    return metadata


def _fingerprint(project: Path, relative: Path) -> str:
    path = _validate_path_ancestors(project, relative, "reset target")
    digest = hashlib.sha256()
    digest.update(_relative(relative).encode("utf-8"))
    try:
        metadata = os.lstat(path)
    except FileNotFoundError:
        digest.update(b"\0absent")
        return digest.hexdigest()
    if stat.S_ISDIR(metadata.st_mode):
        digest.update(b"\0directory")
        for file_path in _regular_tree_entries(path, "reset target"):
            file_relative = file_path.relative_to(path).as_posix()
            file_metadata = _regular_file(file_path, "reset target file")
            digest.update(file_relative.encode("utf-8"))
            digest.update(stat.S_IMODE(file_metadata.st_mode).to_bytes(4, "big"))
            with file_path.open("rb") as handle:
                while block := handle.read(1024 * 1024):
                    digest.update(block)
        return digest.hexdigest()
    if stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 1:
        digest.update(b"\0file")
        digest.update(stat.S_IMODE(metadata.st_mode).to_bytes(4, "big"))
        with path.open("rb") as handle:
            while block := handle.read(1024 * 1024):
                digest.update(block)
        return digest.hexdigest()
    raise ResetError(f"Reset target must be a non-aliased regular file or directory: {path}")


def _episode_directories(project: Path) -> list[Path]:
    episodes_relative = Path("episodes")
    episodes_root = _validate_path_ancestors(project, episodes_relative, "episode namespace")
    if not episodes_root.exists():
        return []
    _regular_tree_entries(episodes_root, "episode namespace")
    episode_paths: list[Path] = []
    for date_path in sorted(episodes_root.iterdir()):
        if not date_path.is_dir():
            continue
        for episode_path in sorted(date_path.iterdir()):
            if episode_path.is_dir():
                episode_paths.append(episode_path.relative_to(project))
    return episode_paths


def _card_files(project: Path) -> list[Path]:
    cards_relative = Path("data/memory/cards")
    cards_root = _validate_path_ancestors(project, cards_relative, "memory-card namespace")
    if not cards_root.exists():
        return []
    return [path.relative_to(project) for path in _regular_tree_entries(cards_root, "memory-card namespace")]


def _scan_reset_state(root: Path) -> _ResetState:
    project = _project_root(root)
    tracked: list[Path] = [*_episode_directories(project), *_card_files(project)]
    editorial_relative = Path("data/editorial")
    editorial_root = _validate_path_ancestors(project, editorial_relative, "editorial reset namespace")
    jsonl_paths = set(_TRACKED_JSONL_PATHS)
    if editorial_root.exists():
        _regular_tree_entries(editorial_root, "editorial reset namespace")
        jsonl_paths.update(
            path.relative_to(project)
            for path in editorial_root.glob("*.jsonl")
        )
    already_absent: list[Path] = []
    for relative in sorted(jsonl_paths, key=_relative):
        path = _validate_path_ancestors(project, relative, "tracked reset infrastructure")
        if not path.exists():
            already_absent.append(relative)
            continue
        metadata = _regular_file(path, "tracked reset infrastructure")
        if metadata.st_size:
            tracked.append(relative)
        else:
            already_absent.append(relative)

    ignored: list[Path] = []
    for relative in _IGNORED_RUNTIME_PATHS:
        path = _validate_path_ancestors(project, relative, "ignored runtime namespace")
        if not path.exists():
            already_absent.append(relative)
            continue
        _regular_tree_entries(path, "ignored runtime namespace")
        ignored.append(relative)

    retained: list[Path] = []
    for relative in _RETAINED_PATHS:
        path = _validate_path_ancestors(project, relative, "retained reset path")
        if path.exists():
            _regular_file(path, "retained reset path")
            retained.append(relative)

    tracked = sorted(set(tracked), key=_relative)
    ignored = sorted(set(ignored), key=_relative)
    targets = [*tracked, *ignored]
    fingerprints = tuple((_relative(path), _fingerprint(project, path)) for path in targets)
    payload = {
        "schema_version": 1,
        "tracked_paths": [_relative(path) for path in tracked],
        "ignored_paths": [_relative(path) for path in ignored],
        "retained_paths": [_relative(path) for path in retained],
        "fingerprints": dict(fingerprints),
    }
    canonical = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    confirmation = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return _ResetState(
        preview=ResetPreview(
            tracked_paths=tuple(payload["tracked_paths"]),
            ignored_paths=tuple(payload["ignored_paths"]),
            retained_paths=tuple(payload["retained_paths"]),
            confirmation=confirmation,
        ),
        fingerprints=fingerprints,
        already_absent=tuple(sorted(_relative(path) for path in already_absent)),
    )


def preview_editorial_baseline_reset(root: Path) -> ResetPreview:
    return _scan_reset_state(root).preview


def _anchored_directory_flags() -> int:
    return os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)


def _open_parent(project: Path, relative: Path) -> tuple[int, int]:
    flags = _anchored_directory_flags()
    root_fd = os.open(project, flags)
    parent_fd = root_fd
    try:
        for part in relative.parent.parts:
            next_fd = os.open(part, flags, dir_fd=parent_fd)
            if parent_fd != root_fd:
                os.close(parent_fd)
            parent_fd = next_fd
        return root_fd, parent_fd
    except Exception:
        if parent_fd != root_fd:
            os.close(parent_fd)
        os.close(root_fd)
        raise


def _remove_directory_contents(directory_fd: int) -> None:
    flags = _anchored_directory_flags()
    for name in sorted(os.listdir(directory_fd), key=os.fsencode):
        metadata = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
        if stat.S_ISDIR(metadata.st_mode):
            child_fd = os.open(name, flags, dir_fd=directory_fd)
            try:
                _remove_directory_contents(child_fd)
            finally:
                os.close(child_fd)
            os.rmdir(name, dir_fd=directory_fd)
        elif stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 1:
            os.unlink(name, dir_fd=directory_fd)
        elif stat.S_ISLNK(metadata.st_mode):
            raise ResetError(f"Refusing reset because a target changed into a symlink: {name}")
        else:
            raise ResetError(f"Refusing reset because a target changed into a non-regular entry: {name}")


def _remove_directory(project: Path, relative: Path) -> None:
    root_fd, parent_fd = _open_parent(project, relative)
    try:
        flags = _anchored_directory_flags()
        directory_fd = os.open(relative.name, flags, dir_fd=parent_fd)
        try:
            _remove_directory_contents(directory_fd)
        finally:
            os.close(directory_fd)
        os.rmdir(relative.name, dir_fd=parent_fd)
    finally:
        if parent_fd != root_fd:
            os.close(parent_fd)
        os.close(root_fd)


def _remove_file(project: Path, relative: Path) -> None:
    root_fd, parent_fd = _open_parent(project, relative)
    try:
        metadata = os.stat(relative.name, dir_fd=parent_fd, follow_symlinks=False)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
            raise ResetError(f"Reset file changed into an unsafe entry: {relative.as_posix()}")
        os.unlink(relative.name, dir_fd=parent_fd)
    finally:
        if parent_fd != root_fd:
            os.close(parent_fd)
        os.close(root_fd)


def _clear_file(project: Path, relative: Path) -> None:
    root_fd, parent_fd = _open_parent(project, relative)
    descriptor = -1
    try:
        descriptor = os.open(
            relative.name,
            os.O_WRONLY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0),
            dir_fd=parent_fd,
        )
        metadata = os.fstat(descriptor)
        if not stat.S_ISREG(metadata.st_mode) or metadata.st_nlink != 1:
            raise ResetError(f"Tracked reset file changed into an unsafe entry: {relative.as_posix()}")
        os.ftruncate(descriptor, 0)
        os.fsync(descriptor)
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        if parent_fd != root_fd:
            os.close(parent_fd)
        os.close(root_fd)


def reset_editorial_baseline(root: Path, *, confirmation: str | None = None) -> ResetResult:
    if confirmation is None:
        raise ResetError("Editorial baseline reset requires the preview confirmation token")
    project = _project_root(root)
    state = _scan_reset_state(project)
    if not hmac.compare_digest(confirmation, state.preview.confirmation):
        raise ResetError("Editorial baseline reset confirmation is wrong or stale; run --preview again")

    expected = dict(state.fingerprints)
    for raw_path in (*state.preview.tracked_paths, *state.preview.ignored_paths):
        relative = Path(raw_path)
        if _fingerprint(project, relative) != expected[raw_path]:
            raise ResetError(f"Reset target changed after confirmation validation: {raw_path}")
        path = project / relative
        if (
            relative == Path("data/series/episode_angles.jsonl")
            or relative.parent == Path("data/editorial")
            and relative.suffix == ".jsonl"
        ):
            _clear_file(project, relative)
        elif path.is_dir():
            _remove_directory(project, relative)
        else:
            _remove_file(project, relative)

    return ResetResult(
        deleted=tuple(sorted((*state.preview.tracked_paths, *state.preview.ignored_paths))),
        already_absent=state.already_absent,
        retained=state.preview.retained_paths,
    )
