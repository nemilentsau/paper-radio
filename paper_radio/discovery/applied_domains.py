import time
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from paper_radio.discovery.arxiv import build_arxiv_search_query_url, fetch_text, parse_arxiv_atom
from paper_radio.discovery.org_signals import annotate_trusted_orgs, load_trusted_orgs
from paper_radio.records.candidates import CandidatePaths, write_candidate_batch
from paper_radio.records.deduplication import filter_previously_processed_papers
from paper_radio.records.papers import PaperRecord


@dataclass(frozen=True)
class AppliedDomainPreset:
    name: str
    label: str
    domain_categories: tuple[str, ...]
    ai_categories: tuple[str, ...]

    @property
    def categories(self) -> tuple[str, ...]:
        return (*self.domain_categories, *self.ai_categories)


APPLIED_DOMAIN_PRESETS: dict[str, AppliedDomainPreset] = {
    "bio_medicine": AppliedDomainPreset(
        name="bio_medicine",
        label="Bio, medicine, and clinical workflows",
        domain_categories=("q-bio.QM", "q-bio.GN", "q-bio.NC"),
        ai_categories=("cs.LG", "cs.CL", "cs.AI", "cs.CV", "stat.ML"),
    ),
    "chemistry_materials": AppliedDomainPreset(
        name="chemistry_materials",
        label="Chemistry and materials workflows",
        domain_categories=("physics.chem-ph", "cond-mat.mtrl-sci"),
        ai_categories=("cs.LG", "cs.AI", "stat.ML"),
    ),
    "finance_modeling": AppliedDomainPreset(
        name="finance_modeling",
        label="Finance and economic modeling workflows",
        domain_categories=("q-fin.CP", "q-fin.EC", "q-fin.GN", "q-fin.PM", "q-fin.RM", "econ.EM"),
        ai_categories=("cs.LG", "cs.AI", "stat.ML"),
    ),
    "scientific_discovery": AppliedDomainPreset(
        name="scientific_discovery",
        label="Scientific literature and discovery workflows",
        domain_categories=("q-bio.QM", "physics.chem-ph", "cond-mat.mtrl-sci", "astro-ph.CO", "physics.comp-ph"),
        ai_categories=("cs.LG", "cs.CL", "cs.AI", "cs.DL", "cs.IR", "stat.ML"),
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


def _category_group_query(categories: tuple[str, ...]) -> str:
    return "(" + " OR ".join(f"cat:{category}" for category in categories) + ")"


def _preset_search_query(preset: AppliedDomainPreset) -> str:
    return f"{_category_group_query(preset.domain_categories)} AND {_category_group_query(preset.ai_categories)}"


def _paper_matches_preset_category_gate(paper: PaperRecord, preset: AppliedDomainPreset) -> bool:
    paper_categories = set(paper.categories)
    return bool(paper_categories.intersection(preset.domain_categories)) and bool(
        paper_categories.intersection(preset.ai_categories)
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
            build_arxiv_search_query_url(
                search_query=_preset_search_query(preset),
                max_results=current_page_size,
                start=start,
            )
        )
        for paper in parse_arxiv_atom(xml_text, source_type="arxiv_applied_domain"):
            papers_by_id.setdefault(paper.paper_id, paper)
        if page_delay_seconds > 0 and index < len(starts) - 1:
            sleep(page_delay_seconds)
    return list(papers_by_id.values())


def _metadata_for_preset(preset: AppliedDomainPreset) -> dict[str, Any]:
    return {
        "applied_domain": preset.name,
        "applied_domain_label": preset.label,
        "applied_domain_presets": [preset.name],
        "applied_domain_labels": [preset.label],
        "applied_domain_selection_policy": "category_pull_for_agent_triage",
        "source_query_categories": list(preset.categories),
        "source_query_domain_categories": list(preset.domain_categories),
        "source_query_ai_categories": list(preset.ai_categories),
    }


def _candidates_for_preset(
    root: Path,
    preset: AppliedDomainPreset,
    max_results: int,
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
        for paper in (
            paper
            for paper in _fetch_paged_arxiv_records(
                preset,
                max_results=max_results,
                page_size=page_size,
                page_delay_seconds=page_delay_seconds,
                sleep=sleep,
            )
            if _paper_matches_preset_category_gate(paper, preset)
        )
    ]
    papers = filter_previously_processed_papers(root, papers)
    return [(paper, _metadata_for_preset(preset)) for paper in papers]


def _merge_metadata(current: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    merged = dict(current)
    current_presets = [str(preset) for preset in merged.get("applied_domain_presets", [])]
    incoming_presets = [str(preset) for preset in incoming.get("applied_domain_presets", [])]
    merged["applied_domain_presets"] = list(dict.fromkeys([*current_presets, *incoming_presets]))

    current_labels = [str(label) for label in merged.get("applied_domain_labels", [])]
    incoming_labels = [str(label) for label in incoming.get("applied_domain_labels", [])]
    merged["applied_domain_labels"] = list(dict.fromkeys([*current_labels, *incoming_labels]))

    current_categories = [str(category) for category in merged.get("source_query_categories", [])]
    incoming_categories = [str(category) for category in incoming.get("source_query_categories", [])]
    merged["source_query_categories"] = list(dict.fromkeys([*current_categories, *incoming_categories]))

    current_domain_categories = [str(category) for category in merged.get("source_query_domain_categories", [])]
    incoming_domain_categories = [str(category) for category in incoming.get("source_query_domain_categories", [])]
    merged["source_query_domain_categories"] = list(
        dict.fromkeys([*current_domain_categories, *incoming_domain_categories])
    )

    current_ai_categories = [str(category) for category in merged.get("source_query_ai_categories", [])]
    incoming_ai_categories = [str(category) for category in incoming.get("source_query_ai_categories", [])]
    merged["source_query_ai_categories"] = list(dict.fromkeys([*current_ai_categories, *incoming_ai_categories]))
    return merged


def _merge_paper_sources(current: PaperRecord, incoming: PaperRecord) -> PaperRecord:
    return replace(
        current,
        source_types=tuple(dict.fromkeys([*current.source_types, *incoming.source_types])),
        trusted_orgs=tuple(dict.fromkeys([*current.trusted_orgs, *incoming.trusted_orgs])),
    )


def _sort_for_agent_triage(
    candidate_records: list[tuple[PaperRecord, dict[str, Any]]],
) -> list[tuple[PaperRecord, dict[str, Any]]]:
    best_by_paper_id: dict[str, tuple[PaperRecord, dict[str, Any]]] = {}
    for paper, metadata in candidate_records:
        current = best_by_paper_id.get(paper.paper_id)
        if current is None:
            best_by_paper_id[paper.paper_id] = (paper, metadata)
        else:
            best_by_paper_id[paper.paper_id] = (
                _merge_paper_sources(current[0], paper),
                _merge_metadata(current[1], metadata),
            )
    return sorted(
        best_by_paper_id.values(),
        key=lambda item: (
            item[0].updated_at,
            item[0].published_at,
            item[0].paper_id,
        ),
        reverse=True,
    )


def _limit_for_agent_triage(
    candidate_records: list[tuple[PaperRecord, dict[str, Any]]],
    keep_results: int,
) -> list[tuple[PaperRecord, dict[str, Any]]]:
    sorted_records = _sort_for_agent_triage(candidate_records)
    if keep_results <= 0:
        return sorted_records
    return sorted_records[:keep_results]


def fetch_applied_domain_candidates(
    root: Path,
    preset_name: str,
    max_results: int,
    run_date: str,
    keep_results: int = 10,
    page_size: int | None = None,
    page_delay_seconds: float = 0.0,
    sleep: Callable[[float], None] = time.sleep,
) -> CandidatePaths:
    preset = get_applied_domain_preset(preset_name)
    candidate_records = _limit_for_agent_triage(
        _candidates_for_preset(
            root,
            preset,
            max_results=max_results,
            page_size=page_size,
            page_delay_seconds=page_delay_seconds,
            sleep=sleep,
        ),
        keep_results=keep_results,
    )
    selected_papers = [paper for paper, _metadata in candidate_records]
    metadata_by_paper_id = {paper.paper_id: metadata for paper, metadata in candidate_records}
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
    page_size: int | None = None,
    page_delay_seconds: float = 0.0,
    sleep: Callable[[float], None] = time.sleep,
) -> CandidatePaths:
    resolved_preset_names = tuple(preset_names or DEFAULT_APPLIED_DOMAIN_PRESETS)
    candidate_records: list[tuple[PaperRecord, dict[str, Any]]] = []
    for preset_name in resolved_preset_names:
        preset_records = _candidates_for_preset(
            root,
            get_applied_domain_preset(preset_name),
            max_results=max_results,
            page_size=page_size,
            page_delay_seconds=page_delay_seconds,
            sleep=sleep,
        )
        candidate_records.extend(_limit_for_agent_triage(preset_records, keep_results=keep_results))
    selected_records = _sort_for_agent_triage(candidate_records)
    selected_papers = [paper for paper, _metadata in selected_records]
    metadata_by_paper_id = {paper.paper_id: metadata for paper, metadata in selected_records}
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
