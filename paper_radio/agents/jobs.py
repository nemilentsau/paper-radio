from pathlib import Path
from typing import Any

from paper_radio.agents.contracts import JOB_CONTRACTS, write_job_schemas
from paper_radio.core.config import (
    AGENT_JOBS_DIRNAME,
    JOB_MANIFESTS_DIRNAME,
    JOB_SCHEMAS_DIRNAME,
)
from paper_radio.core.io import load_jsonl, write_jsonl


def review_job_id(paper_id: str) -> str:
    return f"review-{paper_id}"


def source_dossier_job_id(episode_id: str) -> str:
    return f"{episode_id}-dossier"


def memory_card_selection_job_id(episode_id: str) -> str:
    return f"{episode_id}-memory-card-selection"


def research_ideas_job_id(episode_id: str) -> str:
    return f"{episode_id}-research-ideas"


def promote_memory_job_id(episode_id: str) -> str:
    return f"{episode_id}-promote-memory"


JOBS_README = """# Paper Radio Agent Jobs

This generated directory holds the contracts for headless Codex or Claude Code runs.

- `manifests/candidate-shortlists.jsonl`: batch jobs that choose the most promising metadata candidates
- `manifests/applied-candidate-assessments.jsonl`: lane-specific jobs that assess applied-domain candidates
- `manifests/applied-candidate-shortlists.jsonl`: jobs that choose applied candidates from structured assessments
- `manifests/episode-selections.jsonl`: review-backed jobs that choose final episode papers
- `manifests/reviews.jsonl`: full paper review jobs
- `manifests/memory-card-selections.jsonl`: jobs that choose which durable memory lenses apply
- `manifests/source-dossiers.jsonl`: episode-level NotebookLM source dossier jobs
- `manifests/research-ideas.jsonl`: small, episode-level follow-up idea jobs
- `manifests/memory-updates.jsonl`: post-dossier durable memory promotion jobs
- `schemas/*.schema.json`: generated structured output contracts passed to headless agents

The `manifests/` files are local regenerated work queues and are intentionally
ignored by Git. The schema files are deterministic generated contracts and stay
reviewable. Generated job rows should not carry schema paths; runners derive
them from `paper_radio.agents.contracts`.

Use `scripts/run_episode` for production episode runs so review readiness is checked before a source dossier is created.
"""


def _strip_generated_schema_paths(root: Path) -> None:
    for contract in JOB_CONTRACTS:
        manifest_path = root / JOB_MANIFESTS_DIRNAME / contract.manifest_name
        rows = load_jsonl(manifest_path)
        if not rows:
            continue
        cleaned: list[dict[str, Any]] = []
        changed = False
        for row in rows:
            if "schema_path" in row:
                updated = dict(row)
                updated.pop("schema_path", None)
                cleaned.append(updated)
                changed = True
            else:
                cleaned.append(row)
        if changed:
            write_jsonl(manifest_path, cleaned)


def write_agent_job_artifacts(root: Path) -> None:
    agent_jobs_dir = root / AGENT_JOBS_DIRNAME
    schemas_dir = root / JOB_SCHEMAS_DIRNAME
    manifests_dir = root / JOB_MANIFESTS_DIRNAME
    schemas_dir.mkdir(parents=True, exist_ok=True)
    manifests_dir.mkdir(parents=True, exist_ok=True)
    write_job_schemas(schemas_dir)
    _strip_generated_schema_paths(root)
    (agent_jobs_dir / "README.md").write_text(JOBS_README, encoding="utf-8")


def find_job(manifest_path: Path, job_id: str) -> dict[str, Any]:
    for job in load_jsonl(manifest_path):
        if job.get("job_id") == job_id:
            return job
    raise KeyError(f"No job_id {job_id!r} in {manifest_path}")
