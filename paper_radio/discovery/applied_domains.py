import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from paper_radio.discovery.arxiv import ArxivQuerySpec, fetch_arxiv_query_spec_candidates
from paper_radio.records.candidates import CandidatePaths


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


def _metadata_for_preset(preset: AppliedDomainPreset, *, run_date: str, candidate_date: str | None) -> dict[str, Any]:
    metadata: dict[str, Any] = {
        "candidate_run_date": run_date,
        "applied_domain": preset.name,
        "applied_domain_label": preset.label,
        "applied_domain_presets": [preset.name],
        "applied_domain_labels": [preset.label],
        "applied_domain_selection_policy": "category_pull_for_candidate_shortlist",
        "source_query_categories": list(preset.categories),
        "source_query_domain_categories": list(preset.domain_categories),
        "source_query_ai_categories": list(preset.ai_categories),
    }
    if candidate_date:
        metadata["candidate_target_date"] = candidate_date
    return metadata


def _metadata_markdown_lines(metadata: Mapping[str, Any]) -> Sequence[str]:
    applied_presets = ", ".join(str(value) for value in metadata.get("applied_domain_presets", []))
    applied_labels = ", ".join(str(value) for value in metadata.get("applied_domain_labels", [])) or str(
        metadata.get("applied_domain_label", "")
    )
    source_query_categories = ", ".join(str(value) for value in metadata.get("source_query_categories", []))
    source_query_domain_categories = ", ".join(
        str(value) for value in metadata.get("source_query_domain_categories", [])
    )
    source_query_ai_categories = ", ".join(str(value) for value in metadata.get("source_query_ai_categories", []))
    lines = [
        f"- Applied query presets: {applied_presets or metadata.get('applied_domain', '')}",
        f"- Applied query labels: {applied_labels}",
        f"- Applied selection policy: {metadata.get('applied_domain_selection_policy', '')}",
        f"- Source domain categories: {source_query_domain_categories}",
        f"- Source AI/ML categories: {source_query_ai_categories}",
        f"- Source query categories: {source_query_categories}",
    ]
    if metadata.get("candidate_target_date"):
        lines.append(f"- Candidate target date: {metadata['candidate_target_date']}")
    return tuple(lines)


def _query_spec_for_preset(
    preset: AppliedDomainPreset,
    *,
    run_date: str,
    candidate_date: str | None,
    keep_results: int,
) -> ArxivQuerySpec:
    metadata = _metadata_for_preset(preset, run_date=run_date, candidate_date=candidate_date)
    return ArxivQuerySpec(
        search_query=_preset_search_query(preset),
        source_type="arxiv_applied_domain",
        source_types=("arxiv_applied_domain", f"applied_domain:{preset.name}"),
        metadata=metadata,
        metadata_lines=tuple(_metadata_markdown_lines(metadata)),
        required_category_groups=(preset.domain_categories, preset.ai_categories),
        keep_results=keep_results,
    )


def _source_name_for_presets(preset_names: tuple[str, ...]) -> str:
    if len(preset_names) == 1:
        return f"arxiv_applied_{preset_names[0]}"
    return "arxiv_applied_domain"


def fetch_applied_domain_candidates(
    root: Path,
    preset_name: str,
    max_results: int,
    run_date: str,
    candidate_date: str | None = None,
    keep_results: int = 10,
    page_size: int | None = None,
    page_delay_seconds: float = 0.0,
    sleep: Callable[[float], None] = time.sleep,
    minimum_results: int = 10,
    lookback_days: int = 3,
) -> CandidatePaths:
    del lookback_days
    return fetch_applied_domain_portfolio_candidates(
        root=root,
        preset_names=(preset_name,),
        max_results=max_results,
        run_date=run_date,
        candidate_date=candidate_date,
        keep_results=keep_results,
        page_size=page_size,
        page_delay_seconds=page_delay_seconds,
        sleep=sleep,
        minimum_results=minimum_results,
    )


def fetch_applied_domain_portfolio_candidates(
    root: Path,
    preset_names: list[str] | tuple[str, ...] | None,
    max_results: int,
    run_date: str,
    candidate_date: str | None = None,
    keep_results: int = 10,
    page_size: int | None = None,
    page_delay_seconds: float = 0.0,
    sleep: Callable[[float], None] = time.sleep,
    minimum_results: int = 10,
    lookback_days: int = 3,
) -> CandidatePaths:
    del lookback_days
    resolved_preset_names = tuple(preset_names or DEFAULT_APPLIED_DOMAIN_PRESETS)
    query_specs = [
        _query_spec_for_preset(
            get_applied_domain_preset(preset_name),
            run_date=run_date,
            candidate_date=candidate_date,
            keep_results=keep_results,
        )
        for preset_name in resolved_preset_names
    ]
    batch_metadata_lines = [f"- Run date: {run_date}", "- arXiv query mode: rolling recent applied-domain pool"]
    if candidate_date:
        batch_metadata_lines.append(f"- Candidate target date: {candidate_date}")
    return fetch_arxiv_query_spec_candidates(
        root,
        run_date=run_date,
        source=_source_name_for_presets(resolved_preset_names),
        query_specs=query_specs,
        max_results=max_results,
        page_size=page_size,
        page_delay_seconds=page_delay_seconds,
        sleep=sleep,
        minimum_results=0,
        batch_metadata_lines=batch_metadata_lines,
    )
