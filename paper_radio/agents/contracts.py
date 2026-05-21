import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from paper_radio.contracts.schemas import (
    MEMORY_UPDATE_SCHEMA,
    REVIEW_SCHEMA,
    SOURCE_DOSSIER_SCHEMA,
    TRIAGE_SCHEMA,
)
from paper_radio.core.config import JOB_MANIFESTS_DIRNAME, JOB_SCHEMAS_DIRNAME

AGENT_CHOICES = ("codex", "claude")


@dataclass(frozen=True)
class JobContract:
    kind: str
    manifest_name: str
    schema_name: str
    schema: dict[str, Any]
    prompt_contract: str
    agents: tuple[str, ...] = AGENT_CHOICES
    codex_model: str | None = None
    codex_reasoning_effort: str | None = None
    codex_ignore_user_config: bool = False

    @property
    def schema_path(self) -> str:
        return f"{JOB_SCHEMAS_DIRNAME}/{self.schema_name}"

    def manifest_path(self, root: Path) -> Path:
        return root / JOB_MANIFESTS_DIRNAME / self.manifest_name


JOB_CONTRACTS: tuple[JobContract, ...] = (
    JobContract(
        kind="triage",
        manifest_name="triage.jsonl",
        schema_name="triage-record.schema.json",
        schema=TRIAGE_SCHEMA,
        prompt_contract="paper_triage_v1",
        codex_model="gpt-5.4-mini",
        codex_reasoning_effort="low",
        codex_ignore_user_config=True,
    ),
    JobContract(
        kind="review",
        manifest_name="reviews.jsonl",
        schema_name="review-record.schema.json",
        schema=REVIEW_SCHEMA,
        prompt_contract="paper_review_v1",
    ),
    JobContract(
        kind="source_dossier",
        manifest_name="source-dossiers.jsonl",
        schema_name="source-dossier.schema.json",
        schema=SOURCE_DOSSIER_SCHEMA,
        prompt_contract="notebooklm_factual_source_dossier_v1",
    ),
    JobContract(
        kind="promote_memory",
        manifest_name="memory-updates.jsonl",
        schema_name="memory-update.schema.json",
        schema=MEMORY_UPDATE_SCHEMA,
        prompt_contract="memory_update_v1",
    ),
)

JOB_CONTRACTS_BY_KIND = {contract.kind: contract for contract in JOB_CONTRACTS}


def job_contract(kind: object) -> JobContract:
    kind_text = str(kind)
    try:
        return JOB_CONTRACTS_BY_KIND[kind_text]
    except KeyError as error:
        raise ValueError(f"Unsupported job kind: {kind_text}") from error


def manifest_path_for_kind(root: Path, kind: object) -> Path:
    return job_contract(kind).manifest_path(root)


def schema_for_kind(kind: object) -> dict[str, Any]:
    return job_contract(kind).schema


def schema_for_job(job: Mapping[str, object]) -> dict[str, Any]:
    return schema_for_kind(job["kind"])


def schema_path_for_kind(kind: object) -> str:
    return job_contract(kind).schema_path


def schema_path_for_job(job: Mapping[str, object]) -> str:
    return schema_path_for_kind(job["kind"])


def write_job_schemas(schemas_dir: Path) -> None:
    schemas_dir.mkdir(parents=True, exist_ok=True)
    for contract in JOB_CONTRACTS:
        path = schemas_dir / contract.schema_name
        path.write_text(
            json.dumps(contract.schema, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )

