from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from paper_radio.discovery.applied_domains import fetch_applied_domain_portfolio_candidates
from paper_radio.discovery.arxiv import fetch_recent_candidates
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
    default_episode_paper_limit: int | None = None

    def __post_init__(self) -> None:
        if self.default_episode_paper_limit is not None and self.default_episode_paper_limit < 1:
            raise ValueError("default_episode_paper_limit must be None or a positive integer")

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
    return fetch_applied_domain_portfolio_candidates(
        request.root,
        preset_names=list(request.applied_presets),
        max_results=request.max_results,
        keep_results=request.applied_keep_results,
        run_date=request.run_date,
        page_size=request.applied_page_size,
        page_delay_seconds=request.applied_page_delay_seconds,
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
        default_episode_paper_limit=3,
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


def default_episode_paper_limit_for_source(name: str) -> int | None:
    return candidate_source_contract(name).default_episode_paper_limit
