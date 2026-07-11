from dataclasses import dataclass
from pathlib import Path
from typing import Any

from paper_radio.contracts.schemas import (
    APPLIED_CANDIDATE_ASSESSMENT_SCHEMA,
    APPLIED_CANDIDATE_SHORTLIST_SCHEMA,
    CANDIDATE_SHORTLIST_SCHEMA,
    EPISODE_SELECTION_SCHEMA,
    MEMORY_CARD_SELECTION_SCHEMA,
    MEMORY_UPDATE_SCHEMA,
    RESEARCH_IDEAS_SCHEMA,
    REVIEW_SCHEMA,
    SOURCE_DOSSIER_SCHEMA,
)
from paper_radio.core.config import JOB_MANIFESTS_DIRNAME, JOB_SCHEMAS_DIRNAME
from paper_radio.core.io import write_json

AGENT_CHOICES = ("codex", "claude")
CODEX_MODEL = "gpt-5.6-sol"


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

    @property
    def schema_path(self) -> str:
        return f"{JOB_SCHEMAS_DIRNAME}/{self.schema_name}"

    @property
    def manifest_relpath(self) -> str:
        return f"{JOB_MANIFESTS_DIRNAME}/{self.manifest_name}"

    def manifest_path(self, root: Path) -> Path:
        return root / JOB_MANIFESTS_DIRNAME / self.manifest_name


JOB_CONTRACTS: tuple[JobContract, ...] = (
    JobContract(
        kind="applied_candidate_assessment",
        manifest_name="applied-candidate-assessments.jsonl",
        schema_name="applied-candidate-assessment.schema.json",
        schema=APPLIED_CANDIDATE_ASSESSMENT_SCHEMA,
        prompt_contract="applied_candidate_assessment_v1",
        codex_model=CODEX_MODEL,
        codex_reasoning_effort="high",
    ),
    JobContract(
        kind="applied_candidate_shortlist",
        manifest_name="applied-candidate-shortlists.jsonl",
        schema_name="applied-candidate-shortlist.schema.json",
        schema=APPLIED_CANDIDATE_SHORTLIST_SCHEMA,
        prompt_contract="applied_candidate_shortlist_v1",
        codex_model=CODEX_MODEL,
        codex_reasoning_effort="high",
    ),
    JobContract(
        kind="candidate_shortlist",
        manifest_name="candidate-shortlists.jsonl",
        schema_name="candidate-shortlist.schema.json",
        schema=CANDIDATE_SHORTLIST_SCHEMA,
        prompt_contract="candidate_shortlist_v1",
        codex_model=CODEX_MODEL,
        codex_reasoning_effort="high",
    ),
    JobContract(
        kind="episode_selection",
        manifest_name="episode-selections.jsonl",
        schema_name="episode-selection.schema.json",
        schema=EPISODE_SELECTION_SCHEMA,
        prompt_contract="review_backed_episode_selection_v1",
        codex_model=CODEX_MODEL,
        codex_reasoning_effort="high",
    ),
    JobContract(
        kind="review",
        manifest_name="reviews.jsonl",
        schema_name="review-record.schema.json",
        schema=REVIEW_SCHEMA,
        prompt_contract="paper_review_v1",
        codex_model=CODEX_MODEL,
        codex_reasoning_effort="high",
    ),
    JobContract(
        kind="source_dossier",
        manifest_name="source-dossiers.jsonl",
        schema_name="source-dossier.schema.json",
        schema=SOURCE_DOSSIER_SCHEMA,
        prompt_contract="notebooklm_factual_source_dossier_v1",
        codex_model=CODEX_MODEL,
        codex_reasoning_effort="high",
    ),
    JobContract(
        kind="memory_card_selection",
        manifest_name="memory-card-selections.jsonl",
        schema_name="memory-card-selection.schema.json",
        schema=MEMORY_CARD_SELECTION_SCHEMA,
        prompt_contract="memory_card_selection_v1",
        codex_model=CODEX_MODEL,
        codex_reasoning_effort="high",
    ),
    JobContract(
        kind="research_ideas",
        manifest_name="research-ideas.jsonl",
        schema_name="research-ideas.schema.json",
        schema=RESEARCH_IDEAS_SCHEMA,
        prompt_contract="small_research_ideas_v1",
        codex_model=CODEX_MODEL,
        codex_reasoning_effort="xhigh",
    ),
    JobContract(
        kind="promote_memory",
        manifest_name="memory-updates.jsonl",
        schema_name="memory-update.schema.json",
        schema=MEMORY_UPDATE_SCHEMA,
        prompt_contract="memory_update_v1",
        codex_model=CODEX_MODEL,
        codex_reasoning_effort="high",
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


def schema_path_for_kind(kind: object) -> str:
    return job_contract(kind).schema_path


def write_job_schemas(schemas_dir: Path) -> None:
    for contract in JOB_CONTRACTS:
        write_json(schemas_dir / contract.schema_name, contract.schema, sort_keys=True)
