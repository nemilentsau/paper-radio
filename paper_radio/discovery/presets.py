import hashlib
import json
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import yaml

from paper_radio.core.config import PROJECT_ROOT
from paper_radio.discovery.announcement_batches import AnnouncementBatch
from paper_radio.discovery.arxiv import (
    ARXIV_REQUEST_TIMEOUT_SECONDS,
    ARXIV_SUBMITTED_DATE_PAGE_SIZE,
    build_submitted_date_filtered_search_query,
    build_submitted_interval_filtered_search_query,
    fetch_arxiv_records_until_exhausted,
    submitted_date_window,
)
from paper_radio.discovery.org_signals import annotate_trusted_orgs, load_trusted_orgs
from paper_radio.records.candidates import CandidatePaths, write_candidate_batch, write_candidate_generation
from paper_radio.records.deduplication import previously_processed_paper_ids
from paper_radio.records.papers import PaperRecord

DEFAULT_DISCOVERY_PRESET = "frontier"
DEFAULT_DISCOVERY_PRESET_PATH = Path("config/discovery_presets.yaml")
DEFAULT_DISCOVERY_LOOKBACK_DAYS = 3
DEFAULT_DISCOVERY_PAGE_SIZE = ARXIV_SUBMITTED_DATE_PAGE_SIZE
DEFAULT_MAX_CANDIDATES_PER_QUERY: int | None = None
DEFAULT_DISCOVERY_REQUEST_TIMEOUT_SECONDS = ARXIV_REQUEST_TIMEOUT_SECONDS
UNIVERSE_SCHEMA_VERSION = 1


@dataclass(frozen=True)
class DiscoveryQuery:
    name: str
    label: str
    category_groups: tuple[tuple[str, ...], ...]


@dataclass(frozen=True)
class DiscoveryPreset:
    name: str
    output_name: str
    default_episode_slug: str
    default_episode_type: str
    default_title_template: str
    min_candidates: int
    queries: tuple[DiscoveryQuery, ...]

    def title_for_listing_date(self, listing_date: str) -> str:
        return self.default_title_template.format(run_date=listing_date)

    def title_for_run_date(self, run_date: str) -> str:
        return self.title_for_listing_date(run_date)


def _required_mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{label} must be an object")
    return value


def _required_string(value: object, label: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValueError(f"{label} must be a non-empty string")
    return value


def _optional_positive_int(value: object, default: int, label: str) -> int:
    if value is None:
        return default
    if not isinstance(value, int) or value <= 0:
        raise ValueError(f"{label} must be a positive integer")
    return value


def _category_groups(value: object, label: str) -> tuple[tuple[str, ...], ...]:
    if not isinstance(value, list) or not value:
        raise ValueError(f"{label} must be a non-empty list")
    groups: list[tuple[str, ...]] = []
    for index, group in enumerate(value):
        if not isinstance(group, list) or not group:
            raise ValueError(f"{label}[{index}] must be a non-empty list")
        categories = tuple(_required_string(category, f"{label}[{index}] category") for category in group)
        groups.append(categories)
    return tuple(groups)


def load_discovery_presets(root: Path, config_path: Path = DEFAULT_DISCOVERY_PRESET_PATH) -> dict[str, DiscoveryPreset]:
    if config_path.is_absolute():
        resolved_path = config_path
    else:
        root_path = root / config_path
        resolved_path = root_path if root_path.exists() else PROJECT_ROOT / config_path
    raw = yaml.safe_load(resolved_path.read_text(encoding="utf-8"))
    config = _required_mapping(raw, resolved_path.as_posix())
    presets_raw = _required_mapping(config.get("presets"), "presets")
    presets: dict[str, DiscoveryPreset] = {}
    for preset_name, preset_value in presets_raw.items():
        name = _required_string(preset_name, "preset name")
        preset = _required_mapping(preset_value, f"presets.{name}")
        queries_raw = preset.get("queries")
        if not isinstance(queries_raw, list) or not queries_raw:
            raise ValueError(f"presets.{name}.queries must be a non-empty list")
        queries: list[DiscoveryQuery] = []
        for index, query_value in enumerate(queries_raw):
            query = _required_mapping(query_value, f"presets.{name}.queries[{index}]")
            queries.append(
                DiscoveryQuery(
                    name=_required_string(query.get("name"), f"presets.{name}.queries[{index}].name"),
                    label=_required_string(query.get("label"), f"presets.{name}.queries[{index}].label"),
                    category_groups=_category_groups(
                        query.get("category_groups"),
                        f"presets.{name}.queries[{index}].category_groups",
                    ),
                )
            )
        presets[name] = DiscoveryPreset(
            name=name,
            output_name=_required_string(preset.get("output_name"), f"presets.{name}.output_name"),
            default_episode_slug=_required_string(
                preset.get("default_episode_slug"),
                f"presets.{name}.default_episode_slug",
            ),
            default_episode_type=_required_string(
                preset.get("default_episode_type"),
                f"presets.{name}.default_episode_type",
            ),
            default_title_template=_required_string(
                preset.get("default_title_template"),
                f"presets.{name}.default_title_template",
            ),
            min_candidates=_optional_positive_int(
                preset.get("min_candidates"),
                10,
                f"presets.{name}.min_candidates",
            ),
            queries=tuple(queries),
        )
    return presets


def load_discovery_preset(root: Path, preset_name: str) -> DiscoveryPreset:
    presets = load_discovery_presets(root)
    try:
        return presets[preset_name]
    except KeyError as error:
        choices = ", ".join(sorted(presets))
        raise ValueError(f"Unknown discovery preset {preset_name!r}. Expected one of: {choices}") from error


def default_candidate_dates_for_run(run_date: str, lookback_days: int = DEFAULT_DISCOVERY_LOOKBACK_DAYS) -> list[str]:
    if lookback_days <= 0:
        raise ValueError("lookback_days must be positive")
    parsed_run_date = date.fromisoformat(run_date)
    return [(parsed_run_date - timedelta(days=offset)).isoformat() for offset in range(1, lookback_days + 1)]


def candidate_path_for_preset(root: Path, preset: DiscoveryPreset, run_date: str) -> Path:
    return root / "data" / "candidates" / run_date / f"{preset.output_name}.json"


def _cat_or(categories: Sequence[str]) -> str:
    return "(" + " OR ".join(f"cat:{category}" for category in categories) + ")"


def _query_search(query: DiscoveryQuery) -> str:
    return " AND ".join(_cat_or(group) for group in query.category_groups)


def _paper_matches_query(paper: PaperRecord, query: DiscoveryQuery) -> bool:
    paper_categories = set(paper.categories)
    return all(paper_categories.intersection(group) for group in query.category_groups)


def _merge_unique(current: object, incoming: object) -> list[Any]:
    current_values = current if isinstance(current, list) else ([] if current is None else [current])
    incoming_values = incoming if isinstance(incoming, list) else ([] if incoming is None else [incoming])
    merged: list[Any] = []
    seen: set[str] = set()
    for value in [*current_values, *incoming_values]:
        key = repr(value)
        if key not in seen:
            seen.add(key)
            merged.append(value)
    return merged


def _merge_metadata(current: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    merged = dict(current)
    for key, value in incoming.items():
        if key not in merged:
            merged[key] = value
        elif isinstance(merged[key], list) or isinstance(value, list):
            merged[key] = _merge_unique(merged[key], value)
    return merged


def _merge_paper(current: PaperRecord, incoming: PaperRecord) -> PaperRecord:
    return PaperRecord.from_dict(
        {
            **current.to_dict(),
            "source_types": list(dict.fromkeys([*current.source_types, *incoming.source_types])),
            "trusted_orgs": list(dict.fromkeys([*current.trusted_orgs, *incoming.trusted_orgs])),
        }
    )


def _sort_records(
    records: list[tuple[PaperRecord, dict[str, Any], tuple[str, ...]]],
) -> list[tuple[PaperRecord, dict[str, Any], tuple[str, ...]]]:
    merged: dict[str, tuple[PaperRecord, dict[str, Any], tuple[str, ...]]] = {}
    for paper, metadata, metadata_lines in records:
        existing = merged.get(paper.paper_id)
        if existing is None:
            merged[paper.paper_id] = (paper, metadata, metadata_lines)
        else:
            merged[paper.paper_id] = (
                _merge_paper(existing[0], paper),
                _merge_metadata(existing[1], metadata),
                tuple(dict.fromkeys([*existing[2], *metadata_lines])),
            )
    return sorted(
        merged.values(),
        key=lambda item: (item[0].updated_at, item[0].published_at, item[0].paper_id),
        reverse=True,
    )


def _metadata_for_query(
    *,
    preset: DiscoveryPreset,
    query: DiscoveryQuery,
    run_date: str,
    submitted_date: str,
) -> tuple[dict[str, Any], tuple[str, ...]]:
    submitted_date_start, submitted_date_end = submitted_date_window(submitted_date)
    categories = [category for group in query.category_groups for category in group]
    metadata = {
        "candidate_run_date": run_date,
        "candidate_submitted_date": submitted_date,
        "candidate_submitted_date_window": {"start": submitted_date_start, "end": submitted_date_end},
        "candidate_preset": preset.name,
        "candidate_queries": [query.name],
        "candidate_query_labels": [query.label],
        "source_query_categories": categories,
        "source_query_category_groups": [list(group) for group in query.category_groups],
    }
    lines = (
        f"- Candidate preset: {preset.name}",
        f"- Candidate query: {query.name}",
        f"- Candidate query label: {query.label}",
        f"- Source query categories: {', '.join(categories)}",
        f"- arXiv submitted-date window: {submitted_date_start} TO {submitted_date_end}",
    )
    return metadata, lines


def _metadata_for_announcement_query(
    *,
    preset: DiscoveryPreset,
    query: DiscoveryQuery,
    run_date: str,
    announcement_batch: AnnouncementBatch,
) -> tuple[dict[str, Any], tuple[str, ...]]:
    submitted_date_start, submitted_date_end = announcement_batch.arxiv_bounds()
    categories = [category for group in query.category_groups for category in group]
    metadata = {
        "candidate_run_date": run_date,
        "candidate_listing_date": announcement_batch.listing_date,
        "candidate_submitted_date_window": {"start": submitted_date_start, "end": submitted_date_end},
        "candidate_submitted_at_start": announcement_batch.submitted_at_start,
        "candidate_submitted_at_end": announcement_batch.submitted_at_end,
        "candidate_preset": preset.name,
        "candidate_queries": [query.name],
        "candidate_query_labels": [query.label],
        "source_query_categories": categories,
        "source_query_category_groups": [list(group) for group in query.category_groups],
    }
    lines = (
        f"- Candidate preset: {preset.name}",
        f"- Candidate query: {query.name}",
        f"- Candidate query label: {query.label}",
        f"- Source query categories: {', '.join(categories)}",
        f"- arXiv submitted-date window: {submitted_date_start} TO {submitted_date_end}",
    )
    return metadata, lines


def _canonical_sha256(value: object) -> str:
    canonical = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _preset_discovery_config(preset: DiscoveryPreset) -> dict[str, Any]:
    return {
        "name": preset.name,
        "source": preset.output_name,
        "min_candidates": preset.min_candidates,
        "queries": [
            {
                "name": query.name,
                "label": query.label,
                "category_groups": [list(group) for group in query.category_groups],
            }
            for query in preset.queries
        ],
    }


def _render_universe_receipt(
    root: Path,
    *,
    preset: DiscoveryPreset,
    announcement_batch: AnnouncementBatch,
    query_receipts: list[dict[str, Any]],
    memberships_by_paper_id: Mapping[str, Sequence[str]],
    processed_ids: set[str],
) -> tuple[Path, bytes]:
    papers = [
        {
            "paper_id": paper_id,
            "query_memberships": list(memberships_by_paper_id[paper_id]),
            "exclusion_reason": "prior_episode_use" if paper_id in processed_ids else None,
        }
        for paper_id in sorted(memberships_by_paper_id)
    ]
    receipt = {
        "schema_version": UNIVERSE_SCHEMA_VERSION,
        "listing_date": announcement_batch.listing_date,
        "submitted_at_start": announcement_batch.submitted_at_start,
        "submitted_at_end": announcement_batch.submitted_at_end,
        "schedule_kind": announcement_batch.schedule_kind,
        "timezone": announcement_batch.timezone,
        "preset": {
            "name": preset.name,
            "source": preset.output_name,
            "config_sha256": _canonical_sha256(_preset_discovery_config(preset)),
        },
        "queries": query_receipts,
        "deduplicated_count": len(papers),
        "eligible_count": sum(row["exclusion_reason"] is None for row in papers),
        "papers": papers,
        "candidate_id_rows_sha256": _canonical_sha256(papers),
    }
    universe_path = (
        root
        / "data"
        / "candidates"
        / announcement_batch.listing_date
        / f"{preset.output_name}.universe.json"
    )
    universe_contents = (
        json.dumps(receipt, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    ).encode("utf-8")
    return universe_path, universe_contents


def _fetch_candidates_for_announcement_batch(
    root: Path,
    preset: DiscoveryPreset,
    *,
    run_date: str,
    announcement_batch: AnnouncementBatch,
    page_size: int,
    request_timeout_seconds: float,
    page_delay_seconds: float,
    sleep: Callable[[float], None],
    processed_ids: set[str],
) -> CandidatePaths:
    submitted_date_start, submitted_date_end = announcement_batch.arxiv_bounds()
    trusted_orgs = load_trusted_orgs(root)
    records: list[tuple[PaperRecord, dict[str, Any], tuple[str, ...]]] = []
    memberships_by_paper_id: dict[str, list[str]] = {}
    query_receipts: list[dict[str, Any]] = []

    for query in preset.queries:
        search_query = build_submitted_interval_filtered_search_query(
            _query_search(query),
            submitted_date_start,
            submitted_date_end,
        )
        query_papers = fetch_arxiv_records_until_exhausted(
            search_query,
            source_type=preset.output_name,
            page_size=page_size,
            max_records=None,
            page_delay_seconds=page_delay_seconds,
            sleep=sleep,
            request_timeout_seconds=request_timeout_seconds,
        )
        query_receipts.append(
            {
                "name": query.name,
                "query_text_sha256": hashlib.sha256(search_query.encode("utf-8")).hexdigest(),
                "raw_count": len(query_papers),
            }
        )
        metadata, metadata_lines = _metadata_for_announcement_query(
            preset=preset,
            query=query,
            run_date=run_date,
            announcement_batch=announcement_batch,
        )
        for paper in query_papers:
            memberships = memberships_by_paper_id.setdefault(paper.paper_id, [])
            if query.name not in memberships:
                memberships.append(query.name)
            records.append((annotate_trusted_orgs(paper, trusted_orgs), metadata, metadata_lines))

    selected_records = [
        record for record in _sort_records(records) if record[0].paper_id not in processed_ids
    ]
    selected_papers = [paper for paper, _metadata, _metadata_lines in selected_records]
    metadata_by_paper_id = {paper.paper_id: metadata for paper, metadata, _metadata_lines in selected_records}
    metadata_lines_by_paper_id = {
        paper.paper_id: metadata_lines for paper, _metadata, metadata_lines in selected_records
    }
    batch_metadata_lines = [
        f"- Run date: {run_date}",
        f"- Listing date: {announcement_batch.listing_date}",
        "- arXiv query mode: announcement batch",
        f"- arXiv submitted-date window: {submitted_date_start} TO {submitted_date_end}",
        f"- arXiv page size: {page_size}",
        f"- arXiv request timeout seconds: {request_timeout_seconds}",
    ]
    universe_path, universe_contents = _render_universe_receipt(
        root,
        preset=preset,
        announcement_batch=announcement_batch,
        query_receipts=query_receipts,
        memberships_by_paper_id=memberships_by_paper_id,
        processed_ids=processed_ids,
    )
    return write_candidate_generation(
        root,
        run_date=run_date,
        source=preset.output_name,
        papers=selected_papers,
        universe_path=universe_path,
        universe_contents=universe_contents,
        metadata_by_paper_id=metadata_by_paper_id,
        metadata_lines_by_paper_id=metadata_lines_by_paper_id,
        batch_metadata_lines=batch_metadata_lines,
        filter_processed=False,
    )


def fetch_candidates_for_preset(
    root: Path,
    preset: DiscoveryPreset,
    *,
    run_date: str,
    candidate_date: str | None = None,
    announcement_batch: AnnouncementBatch | None = None,
    page_size: int = DEFAULT_DISCOVERY_PAGE_SIZE,
    max_candidates_per_query: int | None = DEFAULT_MAX_CANDIDATES_PER_QUERY,
    request_timeout_seconds: float = DEFAULT_DISCOVERY_REQUEST_TIMEOUT_SECONDS,
    page_delay_seconds: float = 0.0,
    sleep: Callable[[float], None] | None = None,
    processed_paper_ids: Collection[str] | None = None,
) -> CandidatePaths:
    import time

    if candidate_date is not None and announcement_batch is not None:
        raise ValueError("candidate_date and announcement_batch are mutually exclusive")
    if page_size <= 0:
        raise ValueError("page_size must be positive")
    if max_candidates_per_query is not None and max_candidates_per_query <= 0:
        raise ValueError("max_candidates_per_query must be positive")
    if request_timeout_seconds <= 0:
        raise ValueError("request_timeout_seconds must be positive")
    sleep_fn = sleep or time.sleep
    processed_ids = set(
        processed_paper_ids if processed_paper_ids is not None else previously_processed_paper_ids(root)
    )
    if announcement_batch is not None:
        return _fetch_candidates_for_announcement_batch(
            root,
            preset,
            run_date=run_date,
            announcement_batch=announcement_batch,
            page_size=page_size,
            request_timeout_seconds=request_timeout_seconds,
            page_delay_seconds=page_delay_seconds,
            sleep=sleep_fn,
            processed_ids=processed_ids,
        )
    trusted_orgs = load_trusted_orgs(root)
    submitted_dates = [candidate_date] if candidate_date else default_candidate_dates_for_run(run_date)
    records: list[tuple[PaperRecord, dict[str, Any], tuple[str, ...]]] = []
    batch_metadata_lines = [
        f"- Run date: {run_date}",
        "- arXiv query mode: submitted-date preset windows",
        f"- arXiv page size: {page_size}",
        f"- Max candidates per query: {max_candidates_per_query or 'unbounded'}",
        f"- arXiv request timeout seconds: {request_timeout_seconds}",
    ]

    for submitted_date in submitted_dates:
        submitted_date_start, submitted_date_end = submitted_date_window(submitted_date)
        batch_metadata_lines.append(f"- arXiv submitted-date window: {submitted_date_start} TO {submitted_date_end}")
        for query in preset.queries:
            search_query = build_submitted_date_filtered_search_query(_query_search(query), submitted_date)
            for paper in fetch_arxiv_records_until_exhausted(
                search_query,
                source_type=preset.output_name,
                page_size=page_size,
                max_records=max_candidates_per_query,
                page_delay_seconds=page_delay_seconds,
                sleep=sleep_fn,
                request_timeout_seconds=request_timeout_seconds,
            ):
                if paper.paper_id in processed_ids or not _paper_matches_query(paper, query):
                    continue
                metadata, metadata_lines = _metadata_for_query(
                    preset=preset,
                    query=query,
                    run_date=run_date,
                    submitted_date=submitted_date,
                )
                annotated = annotate_trusted_orgs(paper, trusted_orgs)
                records.append((annotated, metadata, metadata_lines))
        # This is only a date-fallback threshold. The submitted-date window above
        # has already been exhausted; production size caps must stay downstream.
        if len(_sort_records(records)) >= preset.min_candidates:
            break

    selected_records = _sort_records(records)
    selected_papers = [paper for paper, _metadata, _metadata_lines in selected_records]
    metadata_by_paper_id = {paper.paper_id: metadata for paper, metadata, _metadata_lines in selected_records}
    metadata_lines_by_paper_id = {
        paper.paper_id: metadata_lines for paper, _metadata, metadata_lines in selected_records
    }
    return write_candidate_batch(
        root,
        run_date=run_date,
        source=preset.output_name,
        papers=selected_papers,
        metadata_by_paper_id=metadata_by_paper_id,
        metadata_lines_by_paper_id=metadata_lines_by_paper_id,
        batch_metadata_lines=batch_metadata_lines,
        processed_paper_ids=processed_ids,
    )
