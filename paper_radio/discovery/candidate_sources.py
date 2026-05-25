from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from paper_radio.discovery.applied_domains import applied_domain_query_specs
from paper_radio.discovery.arxiv import fetch_arxiv_query_spec_candidates, fetch_recent_candidates
from paper_radio.records.candidates import CandidatePaths

CANDIDATE_SOURCE_CHOICES = ("arxiv", "applied-domain")


@dataclass(frozen=True)
class CandidateSourceRequest:
    root: Path
    run_date: str
    candidate_date: str | None
    categories: tuple[str, ...]
    max_results: int
    applied_presets: tuple[str, ...]
    applied_keep_results: int
    applied_page_size: int | None
    applied_page_delay_seconds: float


@dataclass(frozen=True)
class CandidateSourceContract:
    name: str
    output_name: Callable[[CandidateSourceRequest], str]
    fetch: Callable[[CandidateSourceRequest], CandidatePaths]

    def candidate_path(self, request: CandidateSourceRequest) -> Path:
        return request.root / "data" / "candidates" / request.run_date / f"{self.output_name(request)}.json"


def _arxiv_output_name(_request: CandidateSourceRequest) -> str:
    return "arxiv"


def _fetch_arxiv_candidates(request: CandidateSourceRequest) -> CandidatePaths:
    return fetch_recent_candidates(
        request.root,
        categories=list(request.categories),
        max_results=request.max_results,
        run_date=request.run_date,
        candidate_date=request.candidate_date,
    )


def _applied_output_name(request: CandidateSourceRequest) -> str:
    if len(request.applied_presets) == 1:
        return f"arxiv_applied_{request.applied_presets[0]}"
    return "arxiv_applied_domain"


def _fetch_applied_candidates(request: CandidateSourceRequest) -> CandidatePaths:
    batch_metadata_lines = [f"- Run date: {request.run_date}", "- arXiv query mode: rolling recent applied-domain pool"]
    if request.candidate_date:
        batch_metadata_lines.append(f"- Candidate target date: {request.candidate_date}")
    return fetch_arxiv_query_spec_candidates(
        request.root,
        run_date=request.run_date,
        source=_applied_output_name(request),
        query_specs=applied_domain_query_specs(
            request.applied_presets,
            run_date=request.run_date,
            candidate_date=request.candidate_date,
            keep_results=request.applied_keep_results,
        ),
        max_results=request.max_results,
        page_size=request.applied_page_size,
        page_delay_seconds=request.applied_page_delay_seconds,
        minimum_results=0,
        batch_metadata_lines=batch_metadata_lines,
    )


CANDIDATE_SOURCE_CONTRACTS: tuple[CandidateSourceContract, ...] = (
    CandidateSourceContract(
        name="arxiv",
        output_name=_arxiv_output_name,
        fetch=_fetch_arxiv_candidates,
    ),
    CandidateSourceContract(
        name="applied-domain",
        output_name=_applied_output_name,
        fetch=_fetch_applied_candidates,
    ),
)

CANDIDATE_SOURCE_CONTRACTS_BY_NAME = {
    contract.name: contract for contract in CANDIDATE_SOURCE_CONTRACTS
}


def candidate_source_contract(name: str) -> CandidateSourceContract:
    try:
        return CANDIDATE_SOURCE_CONTRACTS_BY_NAME[name]
    except KeyError as error:
        choices = ", ".join(CANDIDATE_SOURCE_CHOICES)
        raise ValueError(f"candidate_source must be one of: {choices}") from error


def candidate_path_for_source(name: str, request: CandidateSourceRequest) -> Path:
    return candidate_source_contract(name).candidate_path(request)


def fetch_candidate_source(name: str, request: CandidateSourceRequest) -> CandidatePaths:
    return candidate_source_contract(name).fetch(request)
