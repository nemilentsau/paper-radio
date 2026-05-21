from pathlib import Path
from typing import Any

from paper_radio.core.config import (
    AGENT_JOBS_DIRNAME,
    JOB_MANIFESTS_DIRNAME,
    JOB_SCHEMAS_DIRNAME,
    MEMORY_UPDATE_SCHEMA_PATH,
    PROJECT_ROOT,
    REVIEW_SCHEMA_PATH,
    SOURCE_DOSSIER_SCHEMA_PATH,
    TRIAGE_SCHEMA_PATH,
)
from paper_radio.core.io import load_jsonl
from paper_radio.prompts import (
    build_job_prompt,
    build_promote_memory_prompt,
    build_source_dossier_prompt,
)

__all__ = [
    "build_job_prompt",
    "build_promote_memory_prompt",
    "build_source_dossier_prompt",
    "find_job",
    "load_jsonl",
    "write_agent_job_artifacts",
]

SCHEMA_PATHS = (
    TRIAGE_SCHEMA_PATH,
    REVIEW_SCHEMA_PATH,
    SOURCE_DOSSIER_SCHEMA_PATH,
    MEMORY_UPDATE_SCHEMA_PATH,
)

JOBS_README = """# Paper Radio Agent Jobs

This directory holds the contracts for headless Codex or Claude Code runs.

- `manifests/triage.jsonl`: fast paper triage jobs
- `manifests/reviews.jsonl`: full paper review jobs
- `manifests/source-dossiers.jsonl`: episode-level NotebookLM source dossier jobs
- `manifests/memory-updates.jsonl`: post-dossier durable memory promotion jobs
- `schemas/*.schema.json`: structured output contracts passed to headless agents

Use `scripts/run_episode` for production episode runs so review readiness is checked before a source dossier is created.
"""


def write_agent_job_artifacts(root: Path) -> None:
    agent_jobs_dir = root / AGENT_JOBS_DIRNAME
    schemas_dir = root / JOB_SCHEMAS_DIRNAME
    manifests_dir = root / JOB_MANIFESTS_DIRNAME
    schemas_dir.mkdir(parents=True, exist_ok=True)
    manifests_dir.mkdir(parents=True, exist_ok=True)
    for schema_path in SCHEMA_PATHS:
        source_path = PROJECT_ROOT / schema_path
        target_path = root / schema_path
        if source_path.resolve() != target_path.resolve():
            target_path.write_text(source_path.read_text(encoding="utf-8"), encoding="utf-8")
    (agent_jobs_dir / "README.md").write_text(JOBS_README, encoding="utf-8")


def find_job(manifest_path: Path, job_id: str) -> dict[str, Any]:
    for job in load_jsonl(manifest_path):
        if job.get("job_id") == job_id:
            return job
    raise KeyError(f"No job_id {job_id!r} in {manifest_path}")
