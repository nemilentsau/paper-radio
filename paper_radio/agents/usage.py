from __future__ import annotations

import json
import re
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
            "manifest_path": self._stored_path(manifest_path),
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
