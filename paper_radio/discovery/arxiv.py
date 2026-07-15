import fcntl
import os
import re
import tempfile
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any, Protocol
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree

from paper_radio.discovery.org_signals import annotate_trusted_orgs, load_trusted_orgs
from paper_radio.records.papers import (
    PaperRecord,
    normalize_arxiv_paper_id,
    normalize_arxiv_source_id,
    write_paper_record,
)

ARXIV_API_URL = "https://export.arxiv.org/api/query"
ARXIV_USER_AGENT = "paper-radio/0.1 (mailto:local@example.invalid)"
ARXIV_MIN_REQUEST_INTERVAL_SECONDS = 3.0
ARXIV_THROTTLE_STATUS = 429
ARXIV_SUBMITTED_DATE_PAGE_SIZE = 100
ARXIV_DATE_BOUND_RE = re.compile(r"[0-9]{12}")


def _positive_float_from_env(name: str, default: float) -> float:
    raw_value = os.environ.get(name)
    if raw_value is None:
        return default
    try:
        value = float(raw_value)
    except ValueError as error:
        raise ValueError(f"{name} must be a positive number") from error
    if value <= 0:
        raise ValueError(f"{name} must be positive")
    return value


ARXIV_REQUEST_TIMEOUT_SECONDS = _positive_float_from_env("PAPER_RADIO_ARXIV_REQUEST_TIMEOUT_SECONDS", 30.0)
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


class ArxivPaginationError(ArxivApiError):
    pass


class UrlOpen(Protocol):
    def __call__(self, request: Request, timeout: float) -> Any: ...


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


def submitted_date_window(submitted_date: str) -> tuple[str, str]:
    parsed_date = date.fromisoformat(submitted_date)
    formatted_date = parsed_date.strftime("%Y%m%d")
    return f"{formatted_date}0000", f"{formatted_date}2359"


def build_submitted_date_search_query(categories: list[str], submitted_date: str) -> str:
    if not categories:
        raise ValueError("At least one arXiv category is required")
    category_query = " OR ".join(f"cat:{category}" for category in categories)
    return build_submitted_date_filtered_search_query(category_query, submitted_date)


def build_submitted_date_filtered_search_query(search_query: str, submitted_date: str) -> str:
    start, end = submitted_date_window(submitted_date)
    return build_submitted_interval_filtered_search_query(search_query, start, end)


def build_submitted_interval_filtered_search_query(search_query: str, start: str, end: str) -> str:
    if not search_query.strip():
        raise ValueError("search_query is required")
    if ARXIV_DATE_BOUND_RE.fullmatch(start) is None or ARXIV_DATE_BOUND_RE.fullmatch(end) is None:
        raise ValueError("submitted-date bounds must be 12 digits")
    if start > end:
        raise ValueError("submitted-date start must not exceed end")
    return f"({search_query}) AND submittedDate:[{start} TO {end}]"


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
    request_timeout_seconds: float = ARXIV_REQUEST_TIMEOUT_SECONDS,
) -> str:
    if request_timeout_seconds <= 0:
        raise ValueError("request_timeout_seconds must be positive")
    request = Request(url, headers={"User-Agent": ARXIV_USER_AGENT})
    with _arxiv_rate_lock(rate_state_path):
        _wait_until_arxiv_request_allowed(rate_state_path, now, sleep, minimum_interval_seconds)
        try:
            with open_url(request, timeout=request_timeout_seconds) as response:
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


def _entry_versioned_source_id(entry: ElementTree.Element) -> str:
    entry_id = _text(entry, "id")
    return entry_id.rsplit("/", 1)[-1]


def _entry_source_id(entry: ElementTree.Element) -> str:
    return normalize_arxiv_source_id(_entry_versioned_source_id(entry))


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


def _entry_comment(entry: ElementTree.Element) -> str:
    value = entry.findtext("arxiv:comment", default="", namespaces=ATOM_NS)
    return " ".join(value.split())


def parse_arxiv_atom(xml_text: str, source_type: str) -> list[PaperRecord]:
    root = ElementTree.fromstring(xml_text)
    papers: list[PaperRecord] = []
    for entry in root.findall("atom:entry", ATOM_NS):
        versioned_source_id = _entry_versioned_source_id(entry)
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
                comment=_entry_comment(entry),
                abstract=_text(entry, "summary"),
                published_at=_text(entry, "published"),
                updated_at=_text(entry, "updated"),
                categories=categories,
                pdf_url=_entry_pdf_url(versioned_source_id),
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
    request_timeout_seconds: float = ARXIV_REQUEST_TIMEOUT_SECONDS,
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
            ),
            request_timeout_seconds=request_timeout_seconds,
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
    max_records: int | None = None,
    page_delay_seconds: float = 0.0,
    sleep: Callable[[float], None] = time.sleep,
    request_timeout_seconds: float = ARXIV_REQUEST_TIMEOUT_SECONDS,
) -> list[PaperRecord]:
    if page_size <= 0:
        raise ValueError("page_size must be positive")
    if max_records is not None and max_records <= 0:
        raise ValueError("max_records must be positive")
    papers_by_id: dict[str, PaperRecord] = {}
    start = 0
    while True:
        if max_records is not None and len(papers_by_id) >= max_records:
            break
        current_page_size = page_size
        if max_records is not None:
            current_page_size = min(current_page_size, max_records - len(papers_by_id))
        xml_text = fetch_text(
            build_arxiv_search_query_url(
                search_query=search_query,
                max_results=current_page_size,
                start=start,
            ),
            request_timeout_seconds=request_timeout_seconds,
        )
        page_papers = parse_arxiv_atom(xml_text, source_type=source_type)
        if not page_papers:
            break
        previous_count = len(papers_by_id)
        for paper in page_papers:
            if max_records is not None and len(papers_by_id) >= max_records:
                break
            papers_by_id.setdefault(paper.paper_id, paper)
        if len(papers_by_id) == previous_count:
            raise ArxivPaginationError(
                "arXiv pagination integrity failure: "
                f"nonempty page at start={start} contained no new paper IDs; "
                "cannot prove query exhaustion"
            )
        start += current_page_size
        if page_delay_seconds > 0:
            sleep(page_delay_seconds)
    return list(papers_by_id.values())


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
