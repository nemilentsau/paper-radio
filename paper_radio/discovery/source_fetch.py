import re
from collections.abc import Callable
from dataclasses import dataclass, replace
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlsplit, urlunsplit
from urllib.request import Request, urlopen

from pypdf import PdfReader

from paper_radio.core.paths import display_path
from paper_radio.discovery.arxiv import build_arxiv_id_url, fetch_text, parse_arxiv_atom
from paper_radio.records.papers import PaperRecord, load_paper_record, paper_pdf_relpath, write_paper_record

MIN_FULL_TEXT_CHARS = 1000


class SourceFetchError(RuntimeError):
    pass


@dataclass(frozen=True)
class PaperSourcePaths:
    pdf_path: Path
    full_text_path: Path


def paper_pdf_path(root: Path, paper_id: str) -> Path:
    return root / paper_pdf_relpath(paper_id)


def paper_full_text_path(root: Path, paper_id: str) -> Path:
    return root / "data" / "papers" / "fulltext" / f"{paper_id}.txt"


def download_pdf_bytes(url: str) -> bytes:
    request = Request(url, headers={"User-Agent": "paper-radio/0.1"})
    with urlopen(request, timeout=60) as response:
        data = response.read()
    if not data.startswith(b"%PDF"):
        raise SourceFetchError(f"Downloaded source from {url} is not a PDF")
    return data


def resolve_latest_arxiv_pdf_url(paper: PaperRecord) -> str:
    if paper.source != "arxiv":
        raise SourceFetchError(f"Cannot resolve an arXiv PDF URL for source {paper.source!r}")
    try:
        xml_text = fetch_text(build_arxiv_id_url([paper.source_id]))
        records = parse_arxiv_atom(xml_text, source_type="arxiv")
    except Exception as error:  # noqa: BLE001 - resolution failure falls back to the official latest alias
        raise SourceFetchError(f"Failed to resolve the latest arXiv version for {paper.paper_id}: {error}") from error
    for record in records:
        if record.paper_id == paper.paper_id and record.pdf_url:
            return record.pdf_url
    raise SourceFetchError(f"arXiv metadata did not return {paper.paper_id}")


def _export_mirror_pdf_url(url: str) -> str | None:
    parsed = urlsplit(url)
    if parsed.scheme not in {"http", "https"} or parsed.hostname not in {"arxiv.org", "www.arxiv.org"}:
        return None
    if not parsed.path.startswith("/pdf/"):
        return None
    return urlunsplit(("https", "export.arxiv.org", parsed.path, parsed.query, ""))


def _fetch_arxiv_pdf_with_fallbacks(
    paper: PaperRecord,
    fetch_pdf_bytes: Callable[[str], bytes],
) -> tuple[bytes, str]:
    attempted_urls: list[str] = []
    failures: list[str] = []

    def attempt(url: str) -> bytes | None:
        if not url or url in attempted_urls:
            return None
        attempted_urls.append(url)
        try:
            return fetch_pdf_bytes(url)
        except (OSError, URLError, SourceFetchError) as error:
            failures.append(f"{url}: {error}")
            return None

    pdf_bytes = attempt(paper.pdf_url)
    if pdf_bytes is not None:
        return pdf_bytes, paper.pdf_url
    if paper.source != "arxiv":
        raise SourceFetchError("; ".join(failures))

    try:
        latest_url = resolve_latest_arxiv_pdf_url(paper)
    except SourceFetchError as error:
        failures.append(str(error))
        latest_url = paper.pdf_url

    pdf_bytes = attempt(latest_url)
    if pdf_bytes is not None:
        return pdf_bytes, latest_url

    mirror_url = _export_mirror_pdf_url(latest_url)
    if mirror_url is not None:
        pdf_bytes = attempt(mirror_url)
        if pdf_bytes is not None:
            return pdf_bytes, mirror_url

    raise SourceFetchError("; ".join(failures))


def extract_pdf_text(pdf_path: Path) -> str:
    reader = PdfReader(str(pdf_path))
    page_text = [page.extract_text() or "" for page in reader.pages]
    return "\n\n".join(text.strip() for text in page_text if text.strip())


def _clean_extracted_text(text: str) -> str:
    return re.sub(r"[\ud800-\udfff]", "\ufffd", text)


def _write_atomic(path: Path, data: bytes | str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    if isinstance(data, bytes):
        temporary_path.write_bytes(data)
    else:
        temporary_path.write_text(data, encoding="utf-8")
    temporary_path.replace(path)


def _validate_full_text(text: str, paper_id: str) -> None:
    if len(text.strip()) < MIN_FULL_TEXT_CHARS:
        raise SourceFetchError(
            f"Extracted full text for {paper_id} is too short; refusing to review abstract-only source"
        )


def fetch_paper_source(
    root: Path,
    paper_id: str,
    fetch_pdf_bytes: Callable[[str], bytes] = download_pdf_bytes,
    extract_pdf_text: Callable[[Path], str] = extract_pdf_text,
) -> PaperSourcePaths:
    paper = load_paper_record(root, paper_id)
    pdf_path = paper_pdf_path(root, paper_id)
    full_text_path = paper_full_text_path(root, paper_id)
    try:
        pdf_bytes, resolved_pdf_url = _fetch_arxiv_pdf_with_fallbacks(paper, fetch_pdf_bytes)
    except (OSError, URLError, SourceFetchError) as error:
        raise SourceFetchError(f"Failed to fetch PDF for {paper_id} from {paper.pdf_url}: {error}") from error

    _write_atomic(pdf_path, pdf_bytes)
    try:
        full_text = _clean_extracted_text(extract_pdf_text(pdf_path))
        _validate_full_text(full_text, paper_id)
    except Exception as error:
        if isinstance(error, SourceFetchError):
            raise
        raise SourceFetchError(f"Failed to extract full text for {paper_id}: {error}") from error

    _write_atomic(full_text_path, full_text.rstrip() + "\n")
    write_paper_record(
        root,
        replace(
            paper,
            pdf_url=resolved_pdf_url,
            local_pdf_path=display_path(pdf_path, root),
            full_text_path=display_path(full_text_path, root),
        ),
    )
    return PaperSourcePaths(pdf_path=pdf_path, full_text_path=full_text_path)


def validate_full_text_source(root: Path, paper: PaperRecord) -> str:
    if not paper.full_text_path:
        raise RuntimeError(f"{paper.paper_id} full-text source is missing; run `fetch-sources` before reviews")
    path = root / paper.full_text_path
    if not path.exists():
        raise RuntimeError(f"{paper.paper_id} full-text source is missing at {paper.full_text_path}")
    text = path.read_text(encoding="utf-8")
    _validate_full_text(text, paper.paper_id)
    return paper.full_text_path


def validate_review_job_sources(root: Path, job: dict[str, object]) -> None:
    if str(job.get("kind", "")) != "review":
        return
    raw_input_paths = job.get("input_paths", [])
    input_paths = [str(path) for path in raw_input_paths] if isinstance(raw_input_paths, list) else []
    full_text_inputs = [path for path in input_paths if path.startswith("data/papers/fulltext/")]
    if not full_text_inputs:
        raise RuntimeError(f"{job.get('job_id', 'review job')} has no full-text source input")
    for input_path in full_text_inputs:
        path = root / input_path
        if not path.exists():
            raise RuntimeError(f"{job.get('job_id', 'review job')} full-text source is missing at {input_path}")
        _validate_full_text(path.read_text(encoding="utf-8"), str(job.get("paper_id", "unknown")))
