from __future__ import annotations

import ctypes
import errno
import hashlib
import hmac
import json
import os
import secrets
import stat
import sys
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
class _ApprovedBinding:
    device: int
    inode: int
    kind: str
    tree_sha256: str
    children: tuple[tuple[str, _ApprovedBinding], ...] = ()

    def token_dict(self) -> dict[str, object]:
        return {
            "device": self.device,
            "inode": self.inode,
            "kind": self.kind,
            "tree_sha256": self.tree_sha256,
        }


@dataclass(frozen=True)
class _ResetState:
    preview: ResetPreview
    bindings: tuple[tuple[str, _ApprovedBinding], ...]
    already_absent: tuple[str, ...]


@dataclass(frozen=True)
class _ResetQuarantine:
    root_fd: int
    directory_fd: int
    name: str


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


def _metadata_identity(metadata: os.stat_result) -> tuple[int, int]:
    return metadata.st_dev, metadata.st_ino


def _metadata_stability(metadata: os.stat_result) -> tuple[int, int, int, int, int, int, int]:
    return (
        metadata.st_dev,
        metadata.st_ino,
        metadata.st_mode,
        metadata.st_nlink,
        metadata.st_size,
        metadata.st_mtime_ns,
        metadata.st_ctime_ns,
    )


def _binding_digest(value: object) -> str:
    canonical = json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _regular_binding_from_descriptor(
    descriptor: int,
    expected_metadata: os.stat_result,
    label: str,
) -> _ApprovedBinding:
    opened = os.fstat(descriptor)
    if (
        not stat.S_ISREG(opened.st_mode)
        or opened.st_nlink != 1
        or _metadata_identity(opened) != _metadata_identity(expected_metadata)
    ):
        raise ResetError(f"{label} changed identity before its approved binding was captured")
    content_digest = hashlib.sha256()
    os.lseek(descriptor, 0, os.SEEK_SET)
    while block := os.read(descriptor, 1024 * 1024):
        content_digest.update(block)
    os.lseek(descriptor, 0, os.SEEK_SET)
    after = os.fstat(descriptor)
    if _metadata_stability(after) != _metadata_stability(opened):
        raise ResetError(f"{label} changed while its approved binding was captured")
    tree_sha256 = _binding_digest(
        {
            "device": opened.st_dev,
            "inode": opened.st_ino,
            "kind": "file",
            "mode": stat.S_IMODE(opened.st_mode),
            "size": opened.st_size,
            "content_sha256": content_digest.hexdigest(),
        }
    )
    return _ApprovedBinding(
        device=opened.st_dev,
        inode=opened.st_ino,
        kind="file",
        tree_sha256=tree_sha256,
    )


def _directory_binding_from_descriptor(
    descriptor: int,
    expected_metadata: os.stat_result,
    label: str,
) -> _ApprovedBinding:
    opened = os.fstat(descriptor)
    if not stat.S_ISDIR(opened.st_mode) or _metadata_identity(opened) != _metadata_identity(
        expected_metadata
    ):
        raise ResetError(f"{label} changed identity before its approved binding was captured")
    names = sorted(os.listdir(descriptor), key=os.fsencode)
    children: list[tuple[str, _ApprovedBinding]] = []
    directory_flags = _anchored_directory_flags()
    file_flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, "O_CLOEXEC", 0)
    for name in names:
        metadata = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
        if stat.S_ISDIR(metadata.st_mode):
            child_fd = os.open(name, directory_flags, dir_fd=descriptor)
            try:
                child = _directory_binding_from_descriptor(
                    child_fd,
                    metadata,
                    f"{label}/{name}",
                )
            finally:
                os.close(child_fd)
        elif stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 1:
            child_fd = os.open(name, file_flags, dir_fd=descriptor)
            try:
                child = _regular_binding_from_descriptor(
                    child_fd,
                    metadata,
                    f"{label}/{name}",
                )
            finally:
                os.close(child_fd)
        elif stat.S_ISLNK(metadata.st_mode):
            raise ResetError(f"Refusing reset because {label} contains a symlink: {name}")
        else:
            raise ResetError(f"Refusing reset because {label} contains a non-regular entry: {name}")
        current = os.stat(name, dir_fd=descriptor, follow_symlinks=False)
        if _metadata_identity(current) != (child.device, child.inode):
            raise ResetError(f"{label}/{name} changed identity while its binding was captured")
        children.append((name, child))
    names_after = sorted(os.listdir(descriptor), key=os.fsencode)
    after = os.fstat(descriptor)
    if names_after != names or _metadata_stability(after) != _metadata_stability(opened):
        raise ResetError(f"{label} changed while its approved binding was captured")
    tree_sha256 = _binding_digest(
        {
            "device": opened.st_dev,
            "inode": opened.st_ino,
            "kind": "directory",
            "mode": stat.S_IMODE(opened.st_mode),
            "children": [
                {"name": name, **child.token_dict()}
                for name, child in children
            ],
        }
    )
    return _ApprovedBinding(
        device=opened.st_dev,
        inode=opened.st_ino,
        kind="directory",
        tree_sha256=tree_sha256,
        children=tuple(children),
    )


def _assert_name_binding(
    parent_fd: int,
    name: str,
    expected: _ApprovedBinding,
    label: str,
) -> None:
    try:
        metadata = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
    except OSError as error:
        raise ResetError(f"{label} changed before the approved mutation: {error}") from error
    if _metadata_identity(metadata) != (expected.device, expected.inode):
        raise ResetError(f"{label} identity changed before the approved mutation")
    if expected.kind == "file" and not stat.S_ISREG(metadata.st_mode):
        raise ResetError(f"{label} changed from the approved regular file")
    if expected.kind == "directory" and not stat.S_ISDIR(metadata.st_mode):
        raise ResetError(f"{label} changed from the approved directory")


def _capture_approved_binding(project: Path, relative: Path) -> _ApprovedBinding:
    root_fd, parent_fd = _open_parent(project, relative)
    descriptor = -1
    try:
        metadata = os.stat(relative.name, dir_fd=parent_fd, follow_symlinks=False)
        if stat.S_ISDIR(metadata.st_mode):
            descriptor = os.open(relative.name, _anchored_directory_flags(), dir_fd=parent_fd)
            binding = _directory_binding_from_descriptor(
                descriptor,
                metadata,
                f"reset target {relative.as_posix()}",
            )
        elif stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 1:
            descriptor = os.open(
                relative.name,
                os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, "O_CLOEXEC", 0),
                dir_fd=parent_fd,
            )
            binding = _regular_binding_from_descriptor(
                descriptor,
                metadata,
                f"reset target {relative.as_posix()}",
            )
        else:
            raise ResetError(
                f"Reset target must be a non-aliased regular file or directory: {relative.as_posix()}"
            )
        _assert_name_binding(parent_fd, relative.name, binding, f"reset target {relative.as_posix()}")
        return binding
    except ResetError:
        raise
    except OSError as error:
        raise ResetError(f"Could not capture approved reset target {relative.as_posix()}: {error}") from error
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        if parent_fd != root_fd:
            os.close(parent_fd)
        os.close(root_fd)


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
    bindings = tuple((_relative(path), _capture_approved_binding(project, path)) for path in targets)
    payload = {
        "schema_version": 1,
        "tracked_paths": [_relative(path) for path in tracked],
        "ignored_paths": [_relative(path) for path in ignored],
        "retained_paths": [_relative(path) for path in retained],
        "bindings": {path: binding.token_dict() for path, binding in bindings},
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
        bindings=bindings,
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


def _open_or_create_directory(
    parent_fd: int,
    name: str,
    label: str,
    *,
    private: bool,
) -> int:
    try:
        os.mkdir(name, mode=0o700, dir_fd=parent_fd)
    except FileExistsError:
        pass
    except OSError as error:
        raise ResetError(f"Could not create {label}: {error}") from error
    try:
        metadata = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        descriptor = os.open(name, _anchored_directory_flags(), dir_fd=parent_fd)
    except OSError as error:
        raise ResetError(f"Could not open {label}: {error}") from error
    opened = os.fstat(descriptor)
    if (
        not stat.S_ISDIR(metadata.st_mode)
        or not stat.S_ISDIR(opened.st_mode)
        or _metadata_identity(metadata) != _metadata_identity(opened)
        or private
        and stat.S_IMODE(opened.st_mode) & 0o077
    ):
        os.close(descriptor)
        raise ResetError(f"{label} is not a stable private directory")
    return descriptor


def _create_reset_quarantine(project: Path) -> _ResetQuarantine:
    project_fd = os.open(project, _anchored_directory_flags())
    paper_radio_fd = -1
    reset_root_fd = -1
    directory_fd = -1
    name = ""
    try:
        paper_radio_fd = _open_or_create_directory(
            project_fd,
            ".paper-radio",
            "reset infrastructure directory .paper-radio",
            private=False,
        )
        reset_root_fd = _open_or_create_directory(
            paper_radio_fd,
            "reset-quarantine",
            "private reset quarantine root .paper-radio/reset-quarantine",
            private=True,
        )
        for _attempt in range(100):
            name = secrets.token_hex(16)
            try:
                os.mkdir(name, mode=0o700, dir_fd=reset_root_fd)
            except FileExistsError:
                continue
            break
        else:
            raise ResetError("Could not allocate a private reset quarantine")
        directory_fd = os.open(name, _anchored_directory_flags(), dir_fd=reset_root_fd)
        metadata = os.fstat(directory_fd)
        if not stat.S_ISDIR(metadata.st_mode) or stat.S_IMODE(metadata.st_mode) & 0o077:
            raise ResetError("Reset quarantine is not a private directory")
        os.close(paper_radio_fd)
        paper_radio_fd = -1
        os.close(project_fd)
        project_fd = -1
        return _ResetQuarantine(
            root_fd=reset_root_fd,
            directory_fd=directory_fd,
            name=name,
        )
    except Exception:
        if directory_fd >= 0:
            os.close(directory_fd)
        if reset_root_fd >= 0:
            os.close(reset_root_fd)
        if paper_radio_fd >= 0:
            os.close(paper_radio_fd)
        if project_fd >= 0:
            os.close(project_fd)
        raise


def _finish_reset_quarantine(quarantine: _ResetQuarantine) -> None:
    try:
        names = os.listdir(quarantine.directory_fd)
        if names:
            raise ResetError(
                "Reset quarantine retained entries after a failed mutation: "
                f".paper-radio/reset-quarantine/{quarantine.name}"
            )
    except ResetError:
        raise
    except OSError as error:
        raise ResetError(f"Could not inspect the private reset quarantine: {error}") from error
    finally:
        os.close(quarantine.directory_fd)
        os.close(quarantine.root_fd)


def _binding_at(
    parent_fd: int,
    name: str,
    label: str,
) -> _ApprovedBinding:
    try:
        metadata = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        if stat.S_ISDIR(metadata.st_mode):
            descriptor = os.open(name, _anchored_directory_flags(), dir_fd=parent_fd)
            try:
                return _directory_binding_from_descriptor(descriptor, metadata, label)
            finally:
                os.close(descriptor)
        if stat.S_ISREG(metadata.st_mode) and metadata.st_nlink == 1:
            descriptor = os.open(
                name,
                os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, "O_CLOEXEC", 0),
                dir_fd=parent_fd,
            )
            try:
                return _regular_binding_from_descriptor(descriptor, metadata, label)
            finally:
                os.close(descriptor)
        raise ResetError(f"{label} is not a non-aliased regular file or directory")
    except ResetError:
        raise
    except OSError as error:
        raise ResetError(f"Could not inspect {label}: {error}") from error


def _native_rename_no_replace(
    source_parent_fd: int,
    source_name: str,
    destination_parent_fd: int,
    destination_name: str,
) -> None:
    libc = ctypes.CDLL(None, use_errno=True)
    if sys.platform == "darwin":
        try:
            rename_function = libc.renameatx_np
        except AttributeError as error:
            raise ResetError(
                "Atomic no-replace reset restoration is unavailable on this macOS system"
            ) from error
        rename_function.argtypes = [
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_uint,
        ]
        rename_function.restype = ctypes.c_int
        flags = 0x00000004
    elif sys.platform.startswith("linux"):
        try:
            rename_function = libc.renameat2
        except AttributeError as error:
            raise ResetError(
                "Atomic no-replace reset restoration is unavailable on this Linux system"
            ) from error
        rename_function.argtypes = [
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_int,
            ctypes.c_char_p,
            ctypes.c_uint,
        ]
        rename_function.restype = ctypes.c_int
        flags = 0x00000001
    else:
        raise ResetError(
            f"Atomic no-replace reset restoration is unsupported on {sys.platform}"
        )
    ctypes.set_errno(0)
    result = rename_function(
        source_parent_fd,
        os.fsencode(source_name),
        destination_parent_fd,
        os.fsencode(destination_name),
        flags,
    )
    if result == 0:
        return
    error_number = ctypes.get_errno()
    if error_number in {errno.EEXIST, errno.ENOTEMPTY}:
        raise FileExistsError(error_number, os.strerror(error_number), destination_name)
    unavailable_errors = {errno.ENOSYS, errno.EINVAL}
    for name in ("ENOTSUP", "EOPNOTSUPP"):
        if hasattr(errno, name):
            unavailable_errors.add(getattr(errno, name))
    if error_number in unavailable_errors:
        raise ResetError(
            f"Atomic no-replace reset restoration is unavailable on {sys.platform}"
        )
    raise OSError(error_number, os.strerror(error_number), destination_name)


def _restore_wrong_quarantine_move(
    quarantine: _ResetQuarantine,
    tombstone: str,
    parent_fd: int,
    original_name: str,
    moved_identity: tuple[int, int],
    label: str,
) -> None:
    try:
        os.stat(original_name, dir_fd=parent_fd, follow_symlinks=False)
    except FileNotFoundError:
        pass
    except OSError as error:
        raise ResetError(f"Could not restore changed {label}: {error}") from error
    else:
        raise ResetError(
            f"Could not restore changed {label} without replacing another filesystem entry"
        )
    try:
        _native_rename_no_replace(
            quarantine.directory_fd,
            tombstone,
            parent_fd,
            original_name,
        )
        restored = os.stat(original_name, dir_fd=parent_fd, follow_symlinks=False)
    except OSError as error:
        raise ResetError(f"Could not restore changed {label}: {error}") from error
    if _metadata_identity(restored) != moved_identity:
        raise ResetError(f"Changed {label} was not restored to its original name")


def _quarantine_approved_target(
    project: Path,
    relative: Path,
    expected: _ApprovedBinding,
    quarantine: _ResetQuarantine,
) -> str:
    root_fd, parent_fd = _open_parent(project, relative)
    tombstone = f"entry-{secrets.token_hex(16)}"
    try:
        _assert_name_binding(parent_fd, relative.name, expected, f"reset target {relative.as_posix()}")
        os.rename(
            relative.name,
            tombstone,
            src_dir_fd=parent_fd,
            dst_dir_fd=quarantine.directory_fd,
        )
        moved_metadata = os.stat(
            tombstone,
            dir_fd=quarantine.directory_fd,
            follow_symlinks=False,
        )
        moved_identity = _metadata_identity(moved_metadata)
        try:
            actual = _binding_at(
                quarantine.directory_fd,
                tombstone,
                f"quarantined reset target {relative.as_posix()}",
            )
        except ResetError as error:
            _restore_wrong_quarantine_move(
                quarantine,
                tombstone,
                parent_fd,
                relative.name,
                moved_identity,
                f"reset target {relative.as_posix()}",
            )
            raise ResetError(
                f"Reset target changed before its approved object was quarantined: {relative.as_posix()}"
            ) from error
        if actual != expected:
            _restore_wrong_quarantine_move(
                quarantine,
                tombstone,
                parent_fd,
                relative.name,
                moved_identity,
                f"reset target {relative.as_posix()}",
            )
            raise ResetError(
                f"Reset target changed before its approved object was quarantined: {relative.as_posix()}"
            )
        return tombstone
    except ResetError:
        raise
    except OSError as error:
        raise ResetError(f"Could not quarantine reset target {relative.as_posix()}: {error}") from error
    finally:
        if parent_fd != root_fd:
            os.close(parent_fd)
        os.close(root_fd)


def _assert_logical_target_absent(project: Path, relative: Path) -> None:
    try:
        root_fd, parent_fd = _open_parent(project, relative)
    except FileNotFoundError:
        return
    except OSError as error:
        raise ResetError(
            f"Reset target changed after its approved object was quarantined: {relative.as_posix()}: {error}"
        ) from error
    try:
        try:
            os.stat(relative.name, dir_fd=parent_fd, follow_symlinks=False)
        except FileNotFoundError:
            return
        except OSError as error:
            raise ResetError(
                f"Could not verify removed reset target {relative.as_posix()}: {error}"
            ) from error
        raise ResetError(
            f"Reset target changed after its approved object was quarantined: {relative.as_posix()}"
        )
    finally:
        if parent_fd != root_fd:
            os.close(parent_fd)
        os.close(root_fd)


def _open_approved_regular(
    project: Path,
    relative: Path,
    expected: _ApprovedBinding,
    *,
    writable: bool,
) -> tuple[int, int, int]:
    if expected.kind != "file":
        raise ResetError(f"Approved reset binding is not a regular file: {relative.as_posix()}")
    root_fd, parent_fd = _open_parent(project, relative)
    descriptor = -1
    try:
        _assert_name_binding(parent_fd, relative.name, expected, f"reset target {relative.as_posix()}")
        metadata = os.stat(relative.name, dir_fd=parent_fd, follow_symlinks=False)
        access_mode = os.O_RDWR if writable else os.O_RDONLY
        descriptor = os.open(
            relative.name,
            access_mode | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, "O_CLOEXEC", 0),
            dir_fd=parent_fd,
        )
        actual = _regular_binding_from_descriptor(
            descriptor,
            metadata,
            f"reset target {relative.as_posix()}",
        )
        if actual != expected:
            raise ResetError(f"Reset target changed from its approved binding: {relative.as_posix()}")
        _assert_name_binding(parent_fd, relative.name, expected, f"reset target {relative.as_posix()}")
        return root_fd, parent_fd, descriptor
    except Exception:
        if descriptor >= 0:
            os.close(descriptor)
        if parent_fd != root_fd:
            os.close(parent_fd)
        os.close(root_fd)
        raise


def _open_approved_directory(
    project: Path,
    relative: Path,
    expected: _ApprovedBinding,
) -> tuple[int, int, int]:
    if expected.kind != "directory":
        raise ResetError(f"Approved reset binding is not a directory: {relative.as_posix()}")
    root_fd, parent_fd = _open_parent(project, relative)
    descriptor = -1
    try:
        _assert_name_binding(parent_fd, relative.name, expected, f"reset target {relative.as_posix()}")
        metadata = os.stat(relative.name, dir_fd=parent_fd, follow_symlinks=False)
        descriptor = os.open(relative.name, _anchored_directory_flags(), dir_fd=parent_fd)
        actual = _directory_binding_from_descriptor(
            descriptor,
            metadata,
            f"reset target {relative.as_posix()}",
        )
        if actual != expected:
            raise ResetError(f"Reset target changed from its approved binding: {relative.as_posix()}")
        _assert_name_binding(parent_fd, relative.name, expected, f"reset target {relative.as_posix()}")
        return root_fd, parent_fd, descriptor
    except Exception:
        if descriptor >= 0:
            os.close(descriptor)
        if parent_fd != root_fd:
            os.close(parent_fd)
        os.close(root_fd)
        raise


def _remove_directory_contents(
    directory_fd: int,
    expected: _ApprovedBinding,
    label: str,
) -> None:
    current_names = sorted(os.listdir(directory_fd), key=os.fsencode)
    expected_names = [name for name, _binding in expected.children]
    if current_names != expected_names:
        raise ResetError(f"{label} changed before its approved contents could be removed")
    for name, child in expected.children:
        _assert_name_binding(directory_fd, name, child, f"{label}/{name}")
        metadata = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
        if child.kind == "directory":
            child_fd = os.open(name, _anchored_directory_flags(), dir_fd=directory_fd)
            try:
                actual = _directory_binding_from_descriptor(child_fd, metadata, f"{label}/{name}")
                if actual != child:
                    raise ResetError(f"{label}/{name} changed from its approved binding")
                _remove_directory_contents(child_fd, child, f"{label}/{name}")
                _assert_name_binding(directory_fd, name, child, f"{label}/{name}")
                os.rmdir(name, dir_fd=directory_fd)
            finally:
                os.close(child_fd)
        elif child.kind == "file":
            child_fd = os.open(
                name,
                os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, "O_CLOEXEC", 0),
                dir_fd=directory_fd,
            )
            try:
                actual = _regular_binding_from_descriptor(child_fd, metadata, f"{label}/{name}")
                if actual != child:
                    raise ResetError(f"{label}/{name} changed from its approved binding")
                _assert_name_binding(directory_fd, name, child, f"{label}/{name}")
                os.unlink(name, dir_fd=directory_fd)
            finally:
                os.close(child_fd)
        else:
            raise ResetError(f"{label}/{name} has an unknown approved binding kind")


def _remove_directory(
    project: Path,
    relative: Path,
    expected: _ApprovedBinding,
    quarantine: _ResetQuarantine,
) -> None:
    tombstone = _quarantine_approved_target(project, relative, expected, quarantine)
    metadata = os.stat(tombstone, dir_fd=quarantine.directory_fd, follow_symlinks=False)
    directory_fd = os.open(
        tombstone,
        _anchored_directory_flags(),
        dir_fd=quarantine.directory_fd,
    )
    try:
        actual = _directory_binding_from_descriptor(
            directory_fd,
            metadata,
            f"quarantined reset target {relative.as_posix()}",
        )
        if actual != expected:
            raise ResetError(
                f"Quarantined reset target changed from its approved binding: {relative.as_posix()}"
            )
        _remove_directory_contents(
            directory_fd,
            expected,
            f"quarantined reset target {relative.as_posix()}",
        )
        _assert_name_binding(
            quarantine.directory_fd,
            tombstone,
            expected,
            f"quarantined reset target {relative.as_posix()}",
        )
        os.rmdir(tombstone, dir_fd=quarantine.directory_fd)
    except ResetError:
        raise
    except OSError as error:
        raise ResetError(f"Could not remove approved reset target {relative.as_posix()}: {error}") from error
    finally:
        os.close(directory_fd)
    _assert_logical_target_absent(project, relative)


def _remove_file(
    project: Path,
    relative: Path,
    expected: _ApprovedBinding,
    quarantine: _ResetQuarantine,
) -> None:
    tombstone = _quarantine_approved_target(project, relative, expected, quarantine)
    try:
        actual = _binding_at(
            quarantine.directory_fd,
            tombstone,
            f"quarantined reset target {relative.as_posix()}",
        )
        if actual != expected:
            raise ResetError(
                f"Quarantined reset target changed from its approved binding: {relative.as_posix()}"
            )
        os.unlink(tombstone, dir_fd=quarantine.directory_fd)
    except ResetError:
        raise
    except OSError as error:
        raise ResetError(f"Could not remove approved reset target {relative.as_posix()}: {error}") from error
    _assert_logical_target_absent(project, relative)


def _clear_file(project: Path, relative: Path, expected: _ApprovedBinding) -> None:
    root_fd, parent_fd, descriptor = _open_approved_regular(
        project,
        relative,
        expected,
        writable=True,
    )
    try:
        _assert_name_binding(parent_fd, relative.name, expected, f"reset target {relative.as_posix()}")
        os.ftruncate(descriptor, 0)
        os.fsync(descriptor)
        _assert_name_binding(parent_fd, relative.name, expected, f"reset target {relative.as_posix()}")
    finally:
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

    approved = dict(state.bindings)
    raw_paths = (*state.preview.tracked_paths, *state.preview.ignored_paths)
    deletion_paths = tuple(
        raw_path
        for raw_path in raw_paths
        if not (
            Path(raw_path) == Path("data/series/episode_angles.jsonl")
            or Path(raw_path).parent == Path("data/editorial")
            and Path(raw_path).suffix == ".jsonl"
        )
    )
    quarantine = _create_reset_quarantine(project) if deletion_paths else None
    try:
        for raw_path in raw_paths:
            relative = Path(raw_path)
            expected = approved[raw_path]
            if (
                relative == Path("data/series/episode_angles.jsonl")
                or relative.parent == Path("data/editorial")
                and relative.suffix == ".jsonl"
            ):
                _clear_file(project, relative, expected)
            elif expected.kind == "directory":
                if quarantine is None:
                    raise ResetError("Reset quarantine is unavailable for an approved directory")
                _remove_directory(project, relative, expected, quarantine)
            else:
                if quarantine is None:
                    raise ResetError("Reset quarantine is unavailable for an approved file")
                _remove_file(project, relative, expected, quarantine)
    except BaseException as error:
        if quarantine is not None:
            try:
                _finish_reset_quarantine(quarantine)
            except ResetError as cleanup_error:
                error.add_note(str(cleanup_error))
        raise
    else:
        if quarantine is not None:
            _finish_reset_quarantine(quarantine)

    return ResetResult(
        deleted=tuple(sorted((*state.preview.tracked_paths, *state.preview.ignored_paths))),
        already_absent=state.already_absent,
        retained=state.preview.retained_paths,
    )
