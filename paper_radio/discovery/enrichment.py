import html as html_lib
import re
from dataclasses import dataclass
from io import BytesIO
from urllib.error import HTTPError

from pypdf import PdfReader

from paper_radio.discovery.arxiv import ArxivApiError, ArxivThrottleError, fetch_text

AUTHOR_BLOCK_MAX_CHARS = 1000
_EMAIL_DOMAIN_RE = re.compile(r"[\w.+-]+@([\w.-]+\.[A-Za-z]{2,})")
_EMAIL_SCAN_CHARS = 60000

VENUE_NAMES: tuple[str, ...] = (
    "NeurIPS",
    "ICML",
    "ICLR",
    "NAACL",
    "EMNLP",
    "COLING",
    "AISTATS",
    "COLM",
    "TMLR",
    "JMLR",
    "TACL",
    "CVPR",
    "ICCV",
    "ECCV",
    "AAAI",
    "IJCAI",
    "SIGIR",
    "CoRL",
    "ICRA",
    "IROS",
    "KDD",
    "ACL",
    "UAI",
    "RSS",
    "CHI",
    "Nature",
    "Science",
)
_ACCEPTANCE_MARKERS: tuple[str, ...] = (
    "accepted",
    "to appear",
    "camera-ready",
    "camera ready",
    "oral",
    "spotlight",
    "poster",
    "published in",
    "published at",
)


@dataclass(frozen=True)
class AuthorBlock:
    raw_text: str
    email_domains: tuple[str, ...]


def extract_text_emails(text: str) -> tuple[str, ...]:
    return tuple(dict.fromkeys(match.group(1).casefold() for match in _EMAIL_DOMAIN_RE.finditer(text)))


def extract_author_block(html_text: str) -> AuthorBlock:
    start_attribute = html_text.find('class="ltx_authors"')
    start = html_text.rfind("<", 0, start_attribute) if start_attribute != -1 else -1
    end_attribute = html_text.find('class="ltx_abstract"', start_attribute) if start != -1 else -1
    end = html_text.rfind("<", 0, end_attribute) if end_attribute != -1 else -1
    segment = html_text[start:end] if start != -1 and end != -1 else ""
    plain = html_lib.unescape(re.sub(r"<[^>]+>", " ", segment))
    raw_text = " ".join(plain.split())[:AUTHOR_BLOCK_MAX_CHARS]
    head = html_lib.unescape(html_text[:_EMAIL_SCAN_CHARS])
    return AuthorBlock(raw_text=raw_text, email_domains=extract_text_emails(head))


def extract_pdf_page1_text(pdf_bytes: bytes) -> str:
    reader = PdfReader(BytesIO(pdf_bytes))
    if not reader.pages:
        return ""
    return reader.pages[0].extract_text() or ""


def fetch_arxiv_html(source_id: str) -> str | None:
    url = f"https://arxiv.org/html/{source_id}v1"
    try:
        return fetch_text(url)
    except ArxivThrottleError:
        raise
    except ArxivApiError as error:
        cause = error.__cause__
        if isinstance(cause, HTTPError) and cause.code == 404:
            return None
        raise


def parse_venue_acceptance(comment: str) -> str:
    text = " ".join(comment.split())
    if not text:
        return ""
    lowered = text.casefold()
    if not any(re.search(rf"\b{re.escape(marker)}\b", lowered) for marker in _ACCEPTANCE_MARKERS):
        return ""
    for venue in VENUE_NAMES:
        match = re.search(rf"\b{re.escape(venue)}\b(?:[ '’]*(\d{{4}}))?", text)
        if match:
            year = match.group(1)
            return f"{venue} {year}" if year else venue
    return ""
