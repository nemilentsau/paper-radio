import fcntl
import os
import tempfile
import time
from collections.abc import Callable, Collection, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Protocol
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from paper_radio.discovery.org_signals import annotate_trusted_orgs, load_trusted_orgs
from paper_radio.records.candidates import CandidatePaths, write_candidate_batch
from paper_radio.records.deduplication import previously_processed_paper_ids
from paper_radio.records.papers import (
    PaperRecord,
    normalize_arxiv_paper_id,
    normalize_arxiv_source_id,
    write_paper_record,
)

ARXIV_API_URL = "https://export.arxiv.org/api/query"
ARXIV_USER_AGENT = "paper-radio/0.1 (mailto:local@example.invalid)"
ARXIV_REQUEST_TIMEOUT_SECONDS = 30.0
ARXIV_MIN_REQUEST_INTERVAL_SECONDS = 3.0
ARXIV_THROTTLE_STATUS = 429
ARXIV_SUBMITTED_DATE_PAGE_SIZE = 100
DEFAULT_ARXIV_MIN_CANDIDATES = 10
DEFAULT_ARXIV_CANDIDATE_LOOKBACK_DAYS = 3
DEFAULT_ARXIV_RATE_STATE_PATH = Path(
    os.environ.get(
        "PAPER_RADIO_ARXIV_RATE_STATE",
        str(Path(tempfile.gettempdir()) / "paper-radio-arxiv-api.state"),
    )
)
ATOM_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}


class ArxivApiError(RuntimeError):
    pass


class ArxivThrottleError(ArxivApiError):
    pass


class UrlOpen(Protocol):
    def __call__(self, request: Request, timeout: float) -> Any: ...


@dataclass(frozen=True)
class ArxivQuerySpec:
    search_query: str
    source_type: str
    metadata: dict[str, Any]
    source_types: tuple[str, ...] | None = None
    metadata_lines: tuple[str, ...] = ()
    batch_metadata_lines: tuple[str, ...] = ()
    required_category_groups: tuple[tuple[str, ...], ...] = ()
    fetch_until_empty: bool = False
    keep_results: int = 0


def _open_url(request: Request, timeout: float) -> Any:
    return urlopen(request, timeout=timeout)


def build_arxiv_search_query_url(search_query: str, max_results: int, start: int = 0) -> str:
    query = urlencode(
        {
            "search_query": search_query,
            "start": start,
            "max_results": max_results,
            "sortBy": "submittedDate",
            "sortOrder": "descending",
        }
    )
    return f"{ARXIV_API_URL}?{query}"


def build_arxiv_query_url(categories: list[str], max_results: int, start: int = 0) -> str:
    return build_arxiv_search_query_url(
        search_query=" OR ".join(f"cat:{category}" for category in categories),
        max_results=max_results,
        start=start,
    )


def default_candidate_date_for_run(run_date: str) -> str:
    return (date.fromisoformat(run_date) - timedelta(days=1)).isoformat()


def default_candidate_dates_for_run(
    run_date: str,
    lookback_days: int = DEFAULT_ARXIV_CANDIDATE_LOOKBACK_DAYS,
) -> list[str]:
    if lookback_days <= 0:
        raise ValueError("lookback_days must be positive")
    parsed_run_date = date.fromisoformat(run_date)
    return [
        (parsed_run_date - timedelta(days=offset)).isoformat()
        for offset in range(1, lookback_days + 1)
    ]


def submitted_date_window(submitted_date: str) -> tuple[str, str]:
    parsed_date = date.fromisoformat(submitted_date)
    formatted_date = parsed_date.strftime("%Y%m%d")
    return f"{formatted_date}0000", f"{formatted_date}2359"


def build_submitted_date_search_query(categories: list[str], submitted_date: str) -> str:
    if not categories:
        raise ValueError("At least one arXiv category is required")
    start, end = submitted_date_window(submitted_date)
    category_query = " OR ".join(f"cat:{category}" for category in categories)
    return f"({category_query}) AND submittedDate:[{start} TO {end}]"


def build_arxiv_id_url(arxiv_ids: list[str]) -> str:
    query = urlencode({"id_list": ",".join(arxiv_ids)})
    return f"{ARXIV_API_URL}?{query}"


@contextmanager
def _arxiv_rate_lock(state_path: Path) -> Iterator[None]:
    lock_path = state_path.with_suffix(state_path.suffix + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with lock_path.open("a+", encoding="utf-8") as lock_file:
        fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)


def _read_last_request_at(state_path: Path) -> float | None:
    try:
        raw_value = state_path.read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        return None
    try:
        return float(raw_value)
    except ValueError:
        return None


def _write_last_request_at(state_path: Path, timestamp: float) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(f"{timestamp:.6f}\n", encoding="utf-8")


def _wait_until_arxiv_request_allowed(
    state_path: Path,
    now: Callable[[], float],
    sleep: Callable[[float], None],
    minimum_interval_seconds: float,
) -> None:
    last_request_at = _read_last_request_at(state_path)
    if last_request_at is None:
        return
    remaining_seconds = minimum_interval_seconds - (now() - last_request_at)
    if remaining_seconds > 0:
        sleep(remaining_seconds)


def _http_error_body(error: HTTPError) -> str:
    try:
        body = error.read().decode("utf-8", errors="replace")
    except Exception:
        return ""
    return body.strip()


def fetch_text(
    url: str,
    *,
    open_url: UrlOpen = _open_url,
    rate_state_path: Path = DEFAULT_ARXIV_RATE_STATE_PATH,
    now: Callable[[], float] = time.time,
    sleep: Callable[[float], None] = time.sleep,
    minimum_interval_seconds: float = ARXIV_MIN_REQUEST_INTERVAL_SECONDS,
) -> str:
    request = Request(url, headers={"User-Agent": ARXIV_USER_AGENT})
    with _arxiv_rate_lock(rate_state_path):
        _wait_until_arxiv_request_allowed(rate_state_path, now, sleep, minimum_interval_seconds)
        try:
            with open_url(request, timeout=ARXIV_REQUEST_TIMEOUT_SECONDS) as response:
                return response.read().decode("utf-8")
        except HTTPError as error:
            body = _http_error_body(error)
            detail = f" Response body: {body}" if body else ""
            if error.code == ARXIV_THROTTLE_STATUS:
                raise ArxivThrottleError(
                    "arXiv Export API returned HTTP 429 while fetching "
                    f"{url}.{detail} Stop this run and retry later or use cached candidates."
                ) from error
            raise ArxivApiError(f"arXiv Export API returned HTTP {error.code} while fetching {url}.{detail}") from error
        except OSError as error:
            raise ArxivApiError(f"Failed to fetch arXiv Export API URL {url}: {error}") from error
        finally:
            _write_last_request_at(rate_state_path, now())


def _text(entry: ElementTree.Element, tag: str) -> str:
    value = entry.findtext(f"atom:{tag}", default="", namespaces=ATOM_NS)
    return " ".join(value.split())


def _entry_source_id(entry: ElementTree.Element) -> str:
    entry_id = _text(entry, "id")
    source_id = entry_id.rsplit("/", 1)[-1]
    return normalize_arxiv_source_id(source_id)


def _entry_abs_url(source_id: str) -> str:
    return f"https://arxiv.org/abs/{source_id}"


def _entry_pdf_url(source_id: str) -> str:
    return f"https://arxiv.org/pdf/{source_id}"


def _entry_author_affiliations(entry: ElementTree.Element) -> tuple[str, ...]:
    affiliations: list[str] = []
    for author in entry.findall("atom:author", ATOM_NS):
        affiliation = author.findtext("arxiv:affiliation", default="", namespaces=ATOM_NS)
        if affiliation:
            affiliations.append(" ".join(affiliation.split()))
    return tuple(dict.fromkeys(affiliations))


def parse_arxiv_atom(xml_text: str, source_type: str) -> list[PaperRecord]:
    root = ElementTree.fromstring(xml_text)
    papers: list[PaperRecord] = []
    for entry in root.findall("atom:entry", ATOM_NS):
        source_id = _entry_source_id(entry)
        paper_id = normalize_arxiv_paper_id(source_id)
        authors = tuple(
            " ".join((author.findtext("atom:name", default="", namespaces=ATOM_NS) or "").split())
            for author in entry.findall("atom:author", ATOM_NS)
        )
        categories = tuple(
            str(category.attrib["term"])
            for category in entry.findall("atom:category", ATOM_NS)
            if category.attrib.get("term")
        )
        papers.append(
            PaperRecord(
                paper_id=paper_id,
                source="arxiv",
                source_id=source_id,
                title=_text(entry, "title"),
                authors=authors,
                author_affiliations=_entry_author_affiliations(entry),
                abstract=_text(entry, "summary"),
                published_at=_text(entry, "published"),
                updated_at=_text(entry, "updated"),
                categories=categories,
                pdf_url=_entry_pdf_url(source_id),
                abs_url=_entry_abs_url(source_id),
                source_types=(source_type,),
                status="candidate",
            )
        )
    return papers


def fetch_arxiv_records(
    search_query: str,
    source_type: str,
    max_results: int,
    page_size: int | None = None,
    page_delay_seconds: float = 0.0,
    sleep: Callable[[float], None] = time.sleep,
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
                search_query=search_query,
                max_results=current_page_size,
                start=start,
            )
        )
        for paper in parse_arxiv_atom(xml_text, source_type=source_type):
            papers_by_id.setdefault(paper.paper_id, paper)
        if page_delay_seconds > 0 and index < len(starts) - 1:
            sleep(page_delay_seconds)
    return list(papers_by_id.values())


def fetch_arxiv_records_until_exhausted(
    search_query: str,
    source_type: str,
    page_size: int = ARXIV_SUBMITTED_DATE_PAGE_SIZE,
    page_delay_seconds: float = 0.0,
    sleep: Callable[[float], None] = time.sleep,
) -> list[PaperRecord]:
    if page_size <= 0:
        raise ValueError("page_size must be positive")
    papers_by_id: dict[str, PaperRecord] = {}
    start = 0
    while True:
        xml_text = fetch_text(
            build_arxiv_search_query_url(
                search_query=search_query,
                max_results=page_size,
                start=start,
            )
        )
        page_papers = parse_arxiv_atom(xml_text, source_type=source_type)
        if not page_papers:
            break
        previous_count = len(papers_by_id)
        for paper in page_papers:
            papers_by_id.setdefault(paper.paper_id, paper)
        if len(papers_by_id) == previous_count:
            break
        start += page_size
        if page_delay_seconds > 0:
            sleep(page_delay_seconds)
    return list(papers_by_id.values())


def _paper_matches_query_spec(paper: PaperRecord, spec: ArxivQuerySpec) -> bool:
    paper_categories = set(paper.categories)
    return all(paper_categories.intersection(group) for group in spec.required_category_groups)


def _merge_unique_values(current: object, incoming: object) -> list[str]:
    current_values = current if isinstance(current, list) else ([] if current is None else [current])
    incoming_values = incoming if isinstance(incoming, list) else ([] if incoming is None else [incoming])
    return list(dict.fromkeys([*(str(value) for value in current_values), *(str(value) for value in incoming_values)]))


def _merge_candidate_metadata(current: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:
    merged = dict(current)
    for key, incoming_value in incoming.items():
        if key not in merged:
            merged[key] = incoming_value
        elif isinstance(merged[key], list) or isinstance(incoming_value, list):
            merged[key] = _merge_unique_values(merged[key], incoming_value)
    return merged


def _merge_paper_record(current: PaperRecord, incoming: PaperRecord) -> PaperRecord:
    return replace(
        current,
        source_types=tuple(dict.fromkeys([*current.source_types, *incoming.source_types])),
        trusted_orgs=tuple(dict.fromkeys([*current.trusted_orgs, *incoming.trusted_orgs])),
    )


def _sort_candidate_records(
    candidate_records: list[tuple[PaperRecord, dict[str, Any], tuple[str, ...]]],
) -> list[tuple[PaperRecord, dict[str, Any], tuple[str, ...]]]:
    best_by_paper_id: dict[str, tuple[PaperRecord, dict[str, Any], tuple[str, ...]]] = {}
    for paper, metadata, metadata_lines in candidate_records:
        current = best_by_paper_id.get(paper.paper_id)
        if current is None:
            best_by_paper_id[paper.paper_id] = (paper, metadata, metadata_lines)
        else:
            best_by_paper_id[paper.paper_id] = (
                _merge_paper_record(current[0], paper),
                _merge_candidate_metadata(current[1], metadata),
                tuple(dict.fromkeys([*current[2], *metadata_lines])),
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


def _limit_query_records(
    candidate_records: list[tuple[PaperRecord, dict[str, Any], tuple[str, ...]]],
    keep_results: int,
) -> list[tuple[PaperRecord, dict[str, Any], tuple[str, ...]]]:
    sorted_records = _sort_candidate_records(candidate_records)
    if keep_results <= 0:
        return sorted_records
    return sorted_records[:keep_results]


def _fetch_records_for_query_spec(
    spec: ArxivQuerySpec,
    *,
    max_results: int,
    page_size: int | None,
    page_delay_seconds: float,
    sleep: Callable[[float], None],
) -> list[PaperRecord]:
    if max_results <= 0:
        return []
    if spec.fetch_until_empty:
        resolved_page_size = page_size if page_size is not None and page_size > 0 else max_results
        if resolved_page_size <= 0:
            resolved_page_size = ARXIV_SUBMITTED_DATE_PAGE_SIZE
        return fetch_arxiv_records_until_exhausted(
            search_query=spec.search_query,
            source_type=spec.source_type,
            page_size=resolved_page_size,
            page_delay_seconds=page_delay_seconds,
            sleep=sleep,
        )
    return fetch_arxiv_records(
        search_query=spec.search_query,
        source_type=spec.source_type,
        max_results=max_results,
        page_size=page_size,
        page_delay_seconds=page_delay_seconds,
        sleep=sleep,
    )


def fetch_arxiv_query_spec_candidates(
    root: Path,
    *,
    run_date: str,
    source: str,
    query_specs: list[ArxivQuerySpec],
    max_results: int,
    page_size: int | None = None,
    page_delay_seconds: float = 0.0,
    sleep: Callable[[float], None] = time.sleep,
    minimum_results: int = DEFAULT_ARXIV_MIN_CANDIDATES,
    processed_paper_ids: Collection[str] | None = None,
    batch_metadata_lines: list[str] | None = None,
) -> CandidatePaths:
    trusted_orgs = load_trusted_orgs(root)
    processed_ids = set(
        processed_paper_ids if processed_paper_ids is not None else previously_processed_paper_ids(root)
    )
    candidate_records: list[tuple[PaperRecord, dict[str, Any], tuple[str, ...]]] = []
    used_batch_metadata_lines = list(batch_metadata_lines or [f"- Run date: {run_date}"])
    for spec in query_specs:
        used_batch_metadata_lines.extend(spec.batch_metadata_lines)
        spec_records: list[tuple[PaperRecord, dict[str, Any], tuple[str, ...]]] = []
        for paper in _fetch_records_for_query_spec(
            spec,
            max_results=max_results,
            page_size=page_size,
            page_delay_seconds=page_delay_seconds,
            sleep=sleep,
        ):
            if paper.paper_id in processed_ids or not _paper_matches_query_spec(paper, spec):
                continue
            source_types = spec.source_types or (spec.source_type,)
            annotated = annotate_trusted_orgs(replace(paper, source_types=source_types), trusted_orgs)
            spec_records.append((annotated, dict(spec.metadata), spec.metadata_lines))
        candidate_records.extend(_limit_query_records(spec_records, spec.keep_results))
        if minimum_results > 0 and len(_sort_candidate_records(candidate_records)) >= minimum_results:
            break

    selected_records = _sort_candidate_records(candidate_records)
    selected_papers = [paper for paper, _metadata, _metadata_lines in selected_records]
    metadata_by_paper_id = {paper.paper_id: metadata for paper, metadata, _metadata_lines in selected_records}
    metadata_lines_by_paper_id = {
        paper.paper_id: metadata_lines for paper, _metadata, metadata_lines in selected_records
    }
    return write_candidate_batch(
        root,
        run_date=run_date,
        source=source,
        papers=selected_papers,
        metadata_by_paper_id=metadata_by_paper_id,
        metadata_lines_by_paper_id=metadata_lines_by_paper_id,
        batch_metadata_lines=used_batch_metadata_lines,
        processed_paper_ids=processed_ids,
    )


def fetch_recent_candidates(
    root: Path,
    categories: list[str],
    max_results: int,
    run_date: str,
    candidate_date: str | None = None,
    page_size: int | None = None,
    page_delay_seconds: float = 0.0,
    sleep: Callable[[float], None] = time.sleep,
    processed_paper_ids: Collection[str] | None = None,
    minimum_results: int = DEFAULT_ARXIV_MIN_CANDIDATES,
    lookback_days: int = DEFAULT_ARXIV_CANDIDATE_LOOKBACK_DAYS,
) -> CandidatePaths:
    submitted_dates = [candidate_date] if candidate_date else default_candidate_dates_for_run(run_date, lookback_days)
    query_specs: list[ArxivQuerySpec] = []
    for submitted_date in submitted_dates:
        submitted_date_start, submitted_date_end = submitted_date_window(submitted_date)
        query_specs.append(
            ArxivQuerySpec(
                search_query=build_submitted_date_search_query(categories, submitted_date),
                source_type="arxiv_recent",
                metadata={
                    "candidate_run_date": run_date,
                    "candidate_submitted_date": submitted_date,
                    "candidate_submitted_date_window": {
                        "start": submitted_date_start,
                        "end": submitted_date_end,
                    },
                },
                batch_metadata_lines=(
                    f"- arXiv submitted-date window: {submitted_date_start} TO {submitted_date_end}",
                ),
                fetch_until_empty=True,
            )
        )
    return fetch_arxiv_query_spec_candidates(
        root,
        run_date=run_date,
        source="arxiv",
        query_specs=query_specs,
        max_results=max_results,
        page_size=page_size,
        page_delay_seconds=page_delay_seconds,
        sleep=sleep,
        minimum_results=minimum_results,
        processed_paper_ids=processed_paper_ids,
        batch_metadata_lines=[f"- Run date: {run_date}"],
    )


def ingest_arxiv_ids(root: Path, arxiv_ids: list[str]) -> list[PaperRecord]:
    xml_text = fetch_text(build_arxiv_id_url(arxiv_ids))
    trusted_orgs = load_trusted_orgs(root)
    papers = [
        annotate_trusted_orgs(replace(paper, source_types=("arxiv",), status="ingested"), trusted_orgs)
        for paper in parse_arxiv_atom(xml_text, source_type="arxiv")
    ]
    for paper in papers:
        write_paper_record(root, paper)
    return papers
