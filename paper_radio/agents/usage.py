from __future__ import annotations

import json
import os
import re
import secrets
import stat
import uuid
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from paper_radio.agents.contracts import job_contract
from paper_radio.agents.jobs import find_job

_SAFE_STAGING_RUN_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")


def _snapshot_directory_flags() -> int:
    if not hasattr(os, "O_DIRECTORY") or not hasattr(os, "O_NOFOLLOW"):
        raise ValueError("usage snapshot requires descriptor-anchored directory support")
    return os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, "O_CLOEXEC", 0)


def _open_snapshot_directory(parent_fd: int, name: str, *, create: bool) -> int:
    if create:
        try:
            os.mkdir(name, mode=0o700, dir_fd=parent_fd)
        except FileExistsError:
            pass
    try:
        return os.open(name, _snapshot_directory_flags(), dir_fd=parent_fd)
    except OSError as error:
        raise ValueError(f"usage snapshot path contains unsafe directory component {name!r}: {error}") from error


def _open_snapshot_path(root_fd: int, relative: Path, *, create: bool) -> int:
    current_fd = os.dup(root_fd)
    try:
        for part in relative.parts:
            next_fd = _open_snapshot_directory(current_fd, part, create=create)
            os.close(current_fd)
            current_fd = next_fd
    except BaseException:
        os.close(current_fd)
        raise
    return current_fd


def _validate_snapshot_target(directory_fd: int, target_name: str) -> None:
    try:
        target_metadata = os.stat(target_name, dir_fd=directory_fd, follow_symlinks=False)
    except FileNotFoundError:
        target_metadata = None
    except OSError as error:
        raise ValueError(f"usage snapshot target {target_name!r} cannot be inspected: {error}") from error
    if target_metadata is not None and (
        not stat.S_ISREG(target_metadata.st_mode) or target_metadata.st_nlink != 1
    ):
        raise ValueError(f"usage snapshot target {target_name!r} must be a non-aliased regular file or absent")


def _atomic_snapshot_write(directory_fd: int, target_name: str, contents: bytes) -> None:
    _validate_snapshot_target(directory_fd, target_name)
    temporary_name: str | None = None
    temporary_fd = -1
    flags = (
        os.O_WRONLY
        | os.O_CREAT
        | os.O_EXCL
        | os.O_NOFOLLOW
        | getattr(os, "O_CLOEXEC", 0)
    )
    try:
        for _attempt in range(100):
            candidate = f".{target_name}.{secrets.token_hex(8)}.tmp"
            try:
                temporary_fd = os.open(candidate, flags, 0o600, dir_fd=directory_fd)
            except FileExistsError:
                continue
            temporary_name = candidate
            break
        else:
            raise ValueError(f"usage snapshot could not allocate a temporary file for {target_name!r}")

        remaining = memoryview(contents)
        while remaining:
            written = os.write(temporary_fd, remaining)
            remaining = remaining[written:]
        os.fsync(temporary_fd)
        temporary_metadata = os.fstat(temporary_fd)
        os.close(temporary_fd)
        temporary_fd = -1
        os.replace(
            temporary_name,
            target_name,
            src_dir_fd=directory_fd,
            dst_dir_fd=directory_fd,
        )
        temporary_name = None
        committed_metadata = os.stat(target_name, dir_fd=directory_fd, follow_symlinks=False)
        if (committed_metadata.st_dev, committed_metadata.st_ino) != (
            temporary_metadata.st_dev,
            temporary_metadata.st_ino,
        ):
            raise ValueError(f"usage snapshot target {target_name!r} changed during atomic write")
        os.fsync(directory_fd)
    finally:
        if temporary_fd >= 0:
            os.close(temporary_fd)
        if temporary_name is not None:
            try:
                os.unlink(temporary_name, dir_fd=directory_fd)
            except FileNotFoundError:
                pass


def parse_codex_usage(stdout: str) -> dict[str, int] | None:
    """Return the last complete, valid usage mapping from Codex JSONL output."""
    captured: dict[str, int] | None = None
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except (json.JSONDecodeError, TypeError):
            continue
        if not isinstance(event, Mapping) or event.get("type") != "turn.completed":
            continue
        usage = event.get("usage")
        if not isinstance(usage, Mapping) or not usage:
            continue
        if all(isinstance(value, int) and not isinstance(value, bool) and value >= 0 for value in usage.values()):
            captured = {str(key): value for key, value in usage.items()}
    return captured


@dataclass
class AgentUsageSummary:
    run_id: str
    usage_log_path: str
    summary_path: str
    call_count: int = 0
    executed_call_count: int = 0
    failed_call_count: int = 0
    reused_call_count: int = 0
    captured_usage_call_count: int = 0
    missing_usage_call_count: int = 0
    token_usage_totals: dict[str, int] = field(default_factory=dict)
    token_usage_by_stage: dict[str, dict[str, int]] = field(default_factory=dict)
    elapsed_seconds_total: float = 0.0
    elapsed_seconds_by_stage: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class AgentUsageRecorder:
    """Append-only per-run agent accounting with a current durable summary."""

    def __init__(self, project_root: Path) -> None:
        self.project_root = project_root.resolve()
        self.run_id = _new_run_id()
        self.run_dir = self.project_root / "logs" / "agent-runs" / self.run_id
        self.events_dir = self.run_dir / "events"
        self.usage_log_path = self.run_dir / "usage.jsonl"
        self.summary_path = self.run_dir / "summary.json"
        self.events_dir.mkdir(parents=True, exist_ok=False)
        self._ordinal = 0
        self._executed_job_identities: set[tuple[Path, str]] = set()
        self._reused_job_identities: set[tuple[Path, str]] = set()
        self.summary = AgentUsageSummary(
            run_id=self.run_id,
            usage_log_path=self._stored_path(self.usage_log_path),
            summary_path=self._stored_path(self.summary_path),
        )
        self.usage_log_path.touch(exist_ok=False)
        self._write_summary()

    def record_executed_job(
        self,
        *,
        job: Mapping[str, object],
        manifest_path: Path,
        agent: str,
        model: str | None,
        stdout: str,
        stderr: str,
        returncode: int | None,
        elapsed_seconds: float,
    ) -> dict[str, Any]:
        job_id = str(job.get("job_id", ""))
        kind = _job_kind(job)
        stage = _job_stage(job, kind)
        usage = parse_codex_usage(stdout) if agent == "codex" else None
        usage_status = "captured" if usage is not None else "missing"
        if agent != "codex":
            usage_status = "not_available"
        self._ordinal += 1
        event_stem = f"{self._ordinal:04d}-{_safe_job_slug(job_id)}"
        stdout_suffix = ".stdout.jsonl" if agent == "codex" else ".stdout.log"
        raw_stdout_path = self.events_dir / f"{event_stem}{stdout_suffix}"
        raw_stderr_path = self.events_dir / f"{event_stem}.stderr.log"
        raw_stdout_path.write_text(stdout, encoding="utf-8")
        raw_stderr_path.write_text(stderr, encoding="utf-8")
        record = self._base_record(
            job=job,
            manifest_path=manifest_path,
            agent=agent,
            model=model,
            status="executed" if returncode == 0 else "subprocess_failed",
            usage_status=usage_status,
            usage=usage or {},
            elapsed_seconds=elapsed_seconds,
            kind=kind,
            stage=stage,
        )
        record["returncode"] = returncode
        record["raw_stdout_path"] = self._stored_path(raw_stdout_path)
        record["raw_stderr_path"] = self._stored_path(raw_stderr_path)
        self._append(record)
        self._executed_job_identities.add(self._job_identity(manifest_path, job_id))
        return record

    def record_reused_job(
        self,
        *,
        job: Mapping[str, object],
        manifest_path: Path,
        agent: str,
        model: str | None = None,
    ) -> dict[str, Any] | None:
        job_id = str(job.get("job_id", ""))
        identity = self._job_identity(manifest_path, job_id)
        if identity in self._executed_job_identities or identity in self._reused_job_identities:
            return None
        kind = _job_kind(job)
        record = self._base_record(
            job=job,
            manifest_path=manifest_path,
            agent=agent,
            model=model,
            status="reused",
            usage_status="reused",
            usage={},
            elapsed_seconds=0.0,
            kind=kind,
            stage=_job_stage(job, kind),
        )
        self._append(record)
        self._reused_job_identities.add(identity)
        return record

    def snapshot_for_project(self, project_root: Path) -> tuple[dict[str, object], Path]:
        """Write a path-rebased usage snapshot inside a staged project tree."""

        destination_root = project_root.absolute()
        resolved_destination_root = destination_root.resolve()
        if project_root.is_symlink() or not resolved_destination_root.is_dir():
            raise ValueError("usage snapshot project root must be an existing non-symlink directory")
        try:
            resolved_destination_root.relative_to(self.project_root)
        except ValueError as error:
            raise ValueError("usage snapshot project root must be inside the recorder project") from error

        destination_run_dir = destination_root / "logs" / "agent-runs" / self.run_id
        destination_usage_path = destination_run_dir / "usage.jsonl"
        records: list[dict[str, Any]] = []
        for line in self.usage_log_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            record = json.loads(line)
            if not isinstance(record, dict):
                raise ValueError("usage snapshot source record must be an object")
            manifest_value = record.get("manifest_path")
            if not isinstance(manifest_value, str) or not manifest_value:
                raise ValueError("usage snapshot source record has no manifest_path")
            manifest_path = Path(manifest_value)
            resolved_manifest = (
                manifest_path.resolve()
                if manifest_path.is_absolute()
                else (self.project_root / manifest_path).resolve()
            )
            try:
                record["manifest_path"] = resolved_manifest.relative_to(
                    resolved_destination_root
                ).as_posix()
            except ValueError:
                try:
                    record["manifest_path"] = resolved_manifest.relative_to(self.project_root).as_posix()
                except ValueError as error:
                    raise ValueError("usage snapshot manifest_path escapes recorder and staged projects") from error
            records.append(record)
        usage_contents = "".join(
            json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n" for record in records
        ).encode("utf-8")
        summary = self.summary.to_dict()
        summary["usage_log_path"] = destination_usage_path.relative_to(destination_root).as_posix()
        destination_summary_path = destination_run_dir / "summary.json"
        summary["summary_path"] = destination_summary_path.relative_to(destination_root).as_posix()
        summary_contents = (
            json.dumps(summary, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
        ).encode("utf-8")

        destination_relative = resolved_destination_root.relative_to(self.project_root)
        root_fd = os.open(self.project_root, _snapshot_directory_flags())
        destination_fd = -1
        run_dir_fd = -1
        try:
            destination_fd = _open_snapshot_path(root_fd, destination_relative, create=False)
            run_dir_fd = _open_snapshot_path(
                destination_fd,
                Path("logs") / "agent-runs" / self.run_id,
                create=True,
            )
            _validate_snapshot_target(run_dir_fd, "usage.jsonl")
            _validate_snapshot_target(run_dir_fd, "summary.json")
            _atomic_snapshot_write(run_dir_fd, "usage.jsonl", usage_contents)
            _atomic_snapshot_write(run_dir_fd, "summary.json", summary_contents)
        finally:
            if run_dir_fd >= 0:
                os.close(run_dir_fd)
            if destination_fd >= 0:
                os.close(destination_fd)
            os.close(root_fd)
        return summary, destination_usage_path

    def _job_identity(self, manifest_path: Path, job_id: str) -> tuple[Path, str]:
        resolved_manifest_path = (
            manifest_path.resolve()
            if manifest_path.is_absolute()
            else (self.project_root / manifest_path).resolve()
        )
        return resolved_manifest_path, job_id

    def _base_record(
        self,
        *,
        job: Mapping[str, object],
        manifest_path: Path,
        agent: str,
        model: str | None,
        status: str,
        usage_status: str,
        usage: Mapping[str, int],
        elapsed_seconds: float,
        kind: str,
        stage: str,
    ) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "timestamp": datetime.now(UTC).isoformat(),
            "job_id": str(job.get("job_id", "")),
            "kind": kind,
            "stage": stage,
            "agent": agent,
            "model": model,
            "manifest_path": self._stored_manifest_path(manifest_path, kind),
            "output_path": self._stored_job_path(job.get("output_path")),
            "status": status,
            "elapsed_seconds": elapsed_seconds,
            "usage_status": usage_status,
            "usage": dict(usage),
        }

    def _stored_job_path(self, value: object) -> str | None:
        if value is None:
            return None
        return self._stored_path(Path(str(value)))

    def _stored_manifest_path(self, manifest_path: Path, kind: str) -> str:
        try:
            contract_path = Path(job_contract(kind).manifest_relpath)
        except ValueError:
            return self._stored_path(manifest_path)
        resolved = (
            manifest_path.resolve()
            if manifest_path.is_absolute()
            else (self.project_root / manifest_path).resolve()
        )
        if resolved == self.project_root / contract_path:
            return contract_path.as_posix()
        staging_root = self.project_root / ".paper-radio" / "staging"
        try:
            staged_relative = resolved.relative_to(staging_root)
        except ValueError:
            staged_relative = None
        if staged_relative is not None:
            expected_parts = (staged_relative.parts[0], *contract_path.parts) if staged_relative.parts else ()
            if (
                len(staged_relative.parts) == len(contract_path.parts) + 1
                and _SAFE_STAGING_RUN_ID_RE.fullmatch(staged_relative.parts[0]) is not None
                and staged_relative.parts == expected_parts
            ):
                return contract_path.as_posix()
        return self._stored_path(manifest_path)

    def _stored_path(self, path: Path) -> str:
        resolved = path.resolve() if path.is_absolute() else (self.project_root / path).resolve()
        try:
            return resolved.relative_to(self.project_root).as_posix()
        except ValueError:
            return str(resolved)

    def _append(self, record: dict[str, Any]) -> None:
        with self.usage_log_path.open("a", encoding="utf-8") as usage_log:
            usage_log.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
        self._update_summary(record)
        self._write_summary()

    def _update_summary(self, record: Mapping[str, Any]) -> None:
        self.summary.call_count += 1
        status = record["status"]
        if status == "reused":
            self.summary.reused_call_count += 1
        else:
            self.summary.executed_call_count += 1
        if status == "subprocess_failed":
            self.summary.failed_call_count += 1
        usage_status = record["usage_status"]
        if usage_status == "captured":
            self.summary.captured_usage_call_count += 1
        elif usage_status == "missing":
            self.summary.missing_usage_call_count += 1
        stage = str(record["stage"])
        elapsed_seconds = float(record["elapsed_seconds"])
        self.summary.elapsed_seconds_total += elapsed_seconds
        self.summary.elapsed_seconds_by_stage[stage] = (
            self.summary.elapsed_seconds_by_stage.get(stage, 0.0) + elapsed_seconds
        )
        if usage_status != "captured":
            return
        stage_usage = self.summary.token_usage_by_stage.setdefault(stage, {})
        for key, value in record["usage"].items():
            self.summary.token_usage_totals[key] = self.summary.token_usage_totals.get(key, 0) + value
            stage_usage[key] = stage_usage.get(key, 0) + value

    def _write_summary(self) -> None:
        temporary_path = self.summary_path.with_suffix(".json.tmp")
        temporary_path.write_text(
            json.dumps(self.summary.to_dict(), indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        temporary_path.replace(self.summary_path)


_ACTIVE_AGENT_USAGE: ContextVar[AgentUsageRecorder | None] = ContextVar("active_agent_usage", default=None)


@contextmanager
def activate_agent_usage(recorder: AgentUsageRecorder) -> Iterator[AgentUsageRecorder]:
    token = _ACTIVE_AGENT_USAGE.set(recorder)
    try:
        yield recorder
    finally:
        _ACTIVE_AGENT_USAGE.reset(token)


def active_agent_usage() -> AgentUsageRecorder | None:
    return _ACTIVE_AGENT_USAGE.get()


def record_reused_job(
    root: Path,
    manifest_path: Path,
    job_id: str,
    agent: str,
) -> dict[str, Any] | None:
    recorder = active_agent_usage()
    if recorder is None:
        return None
    resolved_manifest_path = manifest_path if manifest_path.is_absolute() else root / manifest_path
    job = find_job(resolved_manifest_path, job_id)
    model = job_contract(job["kind"]).codex_model if agent == "codex" else None
    return recorder.record_reused_job(
        job=job,
        manifest_path=resolved_manifest_path,
        agent=agent,
        model=model,
    )


def _new_run_id() -> str:
    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S.%fZ")
    return f"{timestamp}-{uuid.uuid4().hex[:12]}"


def _job_kind(job: Mapping[str, object]) -> str:
    value = job.get("kind")
    return str(value) if value not in (None, "") else "unknown"


def _job_stage(job: Mapping[str, object], kind: str) -> str:
    value = job.get("stage")
    return str(value) if value not in (None, "") else kind


def _safe_job_slug(job_id: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", job_id).strip("._-")
    return (slug or "job")[:100]
