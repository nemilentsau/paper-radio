import re
import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from paper_radio.discovery.arxiv import build_arxiv_query_url, fetch_text, parse_arxiv_atom
from paper_radio.discovery.org_signals import annotate_trusted_orgs, load_trusted_orgs
from paper_radio.records.candidates import CandidatePaths, write_candidate_batch
from paper_radio.records.papers import PaperRecord


@dataclass(frozen=True)
class AppliedDomainPreset:
    name: str
    label: str
    categories: tuple[str, ...]
    keywords: tuple[str, ...]
    workflow_terms: tuple[str, ...]
    required_terms: tuple[str, ...]
    model_terms: tuple[str, ...]


APPLIED_DOMAIN_PRESETS: dict[str, AppliedDomainPreset] = {
    "bio_medicine": AppliedDomainPreset(
        name="bio_medicine",
        label="Bio, medicine, and clinical workflows",
        categories=("q-bio.QM", "q-bio.GN", "q-bio.NC", "cs.CL", "cs.AI", "cs.CV", "stat.ML"),
        keywords=(
            "large language model",
            "llm",
            "clinical",
            "ehr",
            "medical",
            "radiology",
            "biomedical",
            "rag",
            "retrieval",
            "foundation model",
            "multimodal",
        ),
        workflow_terms=(
            "diagnosis",
            "decision support",
            "evidence",
            "extraction",
            "workflow",
            "expert",
            "patient",
            "records",
            "literature",
        ),
        required_terms=("clinical", "ehr", "medical", "radiology", "biomedical", "patient", "q-bio"),
        model_terms=(
            "large language model",
            "llm",
            "vision language model",
            "large vision language model",
            "lvlm",
            "rag",
            "foundation model",
            "agent",
        ),
    ),
    "chemistry_materials": AppliedDomainPreset(
        name="chemistry_materials",
        label="Chemistry and materials workflows",
        categories=("physics.chem-ph", "cond-mat.mtrl-sci", "cs.LG", "stat.ML"),
        keywords=(
            "large language model",
            "llm",
            "molecule",
            "materials",
            "chemistry",
            "reaction",
            "synthesis",
            "lab",
            "agent",
            "foundation model",
        ),
        workflow_terms=("protocol", "experiment", "optimization", "planning", "screening", "property", "design"),
        required_terms=("molecule", "materials", "chemistry", "reaction", "synthesis", "lab", "cond-mat", "chem-ph"),
        model_terms=("large language model", "llm", "rag", "foundation model", "agent"),
    ),
    "finance_modeling": AppliedDomainPreset(
        name="finance_modeling",
        label="Finance and economic modeling workflows",
        categories=("q-fin.CP", "q-fin.EC", "q-fin.GN", "q-fin.PM", "q-fin.RM", "econ.EM", "stat.ML", "cs.AI"),
        keywords=(
            "large language model",
            "llm",
            "financial",
            "finance",
            "forecasting",
            "portfolio",
            "market",
            "backtesting",
            "economic",
            "econometric",
            "agent",
        ),
        workflow_terms=("forecast", "backtest", "regime", "portfolio", "risk", "analyst", "market", "trading"),
        required_terms=(
            "financial",
            "finance",
            "forecasting",
            "portfolio",
            "market",
            "backtesting",
            "economic",
            "econometric",
            "q-fin",
        ),
        model_terms=("large language model", "llm", "rag", "foundation model", "agent"),
    ),
    "scientific_discovery": AppliedDomainPreset(
        name="scientific_discovery",
        label="Scientific literature and discovery workflows",
        categories=("cs.CL", "cs.AI", "cs.DL", "cs.IR", "stat.ML", "q-bio.QM"),
        keywords=(
            "large language model",
            "llm",
            "scientific discovery",
            "literature review",
            "hypothesis generation",
            "evidence synthesis",
            "knowledge discovery",
            "research agent",
            "foundation model",
            "retrieval",
            "rag",
        ),
        workflow_terms=("hypothesis", "evidence", "literature", "systematic review", "experiment", "expert", "search"),
        required_terms=(
            "scientific discovery",
            "literature",
            "evidence synthesis",
            "knowledge discovery",
            "research agent",
            "systematic review",
        ),
        model_terms=("large language model", "llm", "rag", "foundation model", "agent", "research agent"),
    ),
}

DEFAULT_APPLIED_DOMAIN_PRESETS = (
    "bio_medicine",
    "chemistry_materials",
    "finance_modeling",
    "scientific_discovery",
)


def get_applied_domain_preset(name: str) -> AppliedDomainPreset:
    try:
        return APPLIED_DOMAIN_PRESETS[name]
    except KeyError as error:
        choices = ", ".join(sorted(APPLIED_DOMAIN_PRESETS))
        raise ValueError(f"Unknown applied-domain preset {name!r}. Expected one of: {choices}") from error


def _folded_text(paper: PaperRecord) -> str:
    return f"{paper.title}\n{paper.abstract}\n{' '.join(paper.categories)}".casefold()


def _term_pattern(term: str) -> re.Pattern[str]:
    escaped = re.escape(term.casefold())
    if re.fullmatch(r"[a-z0-9]+", term.casefold()):
        return re.compile(rf"\b{escaped}s?\b")
    return re.compile(rf"(?<![a-z0-9]){escaped}(?![a-z0-9])")


def _matched_terms(text: str, terms: tuple[str, ...]) -> list[str]:
    return [term for term in terms if _term_pattern(term).search(text)]


def score_applied_domain_candidate(paper: PaperRecord, preset: AppliedDomainPreset) -> dict[str, Any]:
    text = _folded_text(paper)
    matched_keywords = _matched_terms(text, preset.keywords)
    matched_workflow_terms = _matched_terms(text, preset.workflow_terms)
    matched_required_terms = _matched_terms(text, preset.required_terms)
    matched_model_terms = _matched_terms(text, preset.model_terms)
    score = len(matched_model_terms) * 2 + len(matched_required_terms) + len(matched_workflow_terms)
    return {
        "applied_domain": preset.name,
        "applied_domain_label": preset.label,
        "applied_domain_score": score,
        "matched_applied_keywords": matched_keywords,
        "matched_workflow_terms": matched_workflow_terms,
        "matched_required_terms": matched_required_terms,
        "matched_model_terms": matched_model_terms,
        "application_signal": "workflow_terms_present" if matched_workflow_terms else "llm_keyword_only",
        "source_query_categories": list(preset.categories),
    }


def rank_applied_domain_candidates(
    papers: list[PaperRecord],
    preset: AppliedDomainPreset,
    min_score: int = 2,
) -> list[tuple[PaperRecord, dict[str, Any]]]:
    scored = [(paper, score_applied_domain_candidate(paper, preset)) for paper in papers]
    filtered = [
        (paper, metadata)
        for paper, metadata in scored
        if int(metadata["applied_domain_score"]) >= min_score
        and metadata["matched_required_terms"]
        and metadata["matched_model_terms"]
    ]
    return sorted(
        filtered,
        key=lambda item: (
            int(item[1]["applied_domain_score"]),
            item[0].updated_at,
            item[0].published_at,
        ),
        reverse=True,
    )


def _fetch_paged_arxiv_records(
    preset: AppliedDomainPreset,
    max_results: int,
    page_size: int | None,
    page_delay_seconds: float,
    sleep: Callable[[float], None],
) -> list[PaperRecord]:
    if max_results <= 0:
        return []
    resolved_page_size = max_results if page_size is None or page_size <= 0 else page_size
    starts = list(range(0, max_results, resolved_page_size))
    papers_by_id: dict[str, PaperRecord] = {}
    for index, start in enumerate(starts):
        current_page_size = min(resolved_page_size, max_results - start)
        xml_text = fetch_text(
            build_arxiv_query_url(
                categories=list(preset.categories),
                max_results=current_page_size,
                start=start,
            )
        )
        for paper in parse_arxiv_atom(xml_text, source_type="arxiv_applied_domain"):
            papers_by_id.setdefault(paper.paper_id, paper)
        if page_delay_seconds > 0 and index < len(starts) - 1:
            sleep(page_delay_seconds)
    return list(papers_by_id.values())


def _rank_for_preset(
    root: Path,
    preset: AppliedDomainPreset,
    max_results: int,
    min_score: int,
    page_size: int | None,
    page_delay_seconds: float,
    sleep: Callable[[float], None],
) -> list[tuple[PaperRecord, dict[str, Any]]]:
    trusted_orgs = load_trusted_orgs(root)
    papers = [
        annotate_trusted_orgs(
            replace(paper, source_types=("arxiv_applied_domain", f"applied_domain:{preset.name}")),
            trusted_orgs,
        )
        for paper in _fetch_paged_arxiv_records(
            preset,
            max_results=max_results,
            page_size=page_size,
            page_delay_seconds=page_delay_seconds,
            sleep=sleep,
        )
    ]
    return rank_applied_domain_candidates(papers, preset, min_score=min_score)


def _dedupe_ranked_candidates(
    ranked_candidates: list[tuple[PaperRecord, dict[str, Any]]],
) -> list[tuple[PaperRecord, dict[str, Any]]]:
    best_by_paper_id: dict[str, tuple[PaperRecord, dict[str, Any]]] = {}
    for paper, metadata in ranked_candidates:
        current = best_by_paper_id.get(paper.paper_id)
        if current is None or int(metadata["applied_domain_score"]) > int(current[1]["applied_domain_score"]):
            best_by_paper_id[paper.paper_id] = (paper, metadata)
    return sorted(
        best_by_paper_id.values(),
        key=lambda item: (
            int(item[1]["applied_domain_score"]),
            item[0].updated_at,
            item[0].published_at,
        ),
        reverse=True,
    )


def fetch_applied_domain_candidates(
    root: Path,
    preset_name: str,
    max_results: int,
    run_date: str,
    keep_results: int = 10,
    min_score: int = 2,
    page_size: int | None = None,
    page_delay_seconds: float = 0.0,
    sleep: Callable[[float], None] = time.sleep,
) -> CandidatePaths:
    preset = get_applied_domain_preset(preset_name)
    ranked = _rank_for_preset(
        root,
        preset,
        max_results=max_results,
        min_score=min_score,
        page_size=page_size,
        page_delay_seconds=page_delay_seconds,
        sleep=sleep,
    )[:keep_results]
    selected_papers = [paper for paper, _metadata in ranked]
    metadata_by_paper_id = {paper.paper_id: metadata for paper, metadata in ranked}
    return write_candidate_batch(
        root,
        run_date=run_date,
        source=f"arxiv_applied_{preset.name}",
        papers=selected_papers,
        metadata_by_paper_id=metadata_by_paper_id,
    )


def fetch_applied_domain_portfolio_candidates(
    root: Path,
    preset_names: list[str] | tuple[str, ...] | None,
    max_results: int,
    run_date: str,
    keep_results: int = 10,
    min_score: int = 2,
    page_size: int | None = None,
    page_delay_seconds: float = 0.0,
    sleep: Callable[[float], None] = time.sleep,
) -> CandidatePaths:
    resolved_preset_names = tuple(preset_names or DEFAULT_APPLIED_DOMAIN_PRESETS)
    ranked_candidates: list[tuple[PaperRecord, dict[str, Any]]] = []
    for preset_name in resolved_preset_names:
        ranked_candidates.extend(
            _rank_for_preset(
                root,
                get_applied_domain_preset(preset_name),
                max_results=max_results,
                min_score=min_score,
                page_size=page_size,
                page_delay_seconds=page_delay_seconds,
                sleep=sleep,
            )
        )
    ranked = _dedupe_ranked_candidates(ranked_candidates)[:keep_results]
    selected_papers = [paper for paper, _metadata in ranked]
    metadata_by_paper_id = {paper.paper_id: metadata for paper, metadata in ranked}
    source = (
        f"arxiv_applied_{resolved_preset_names[0]}"
        if len(resolved_preset_names) == 1
        else "arxiv_applied_domain"
    )
    return write_candidate_batch(
        root,
        run_date=run_date,
        source=source,
        papers=selected_papers,
        metadata_by_paper_id=metadata_by_paper_id,
    )
