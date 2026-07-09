import html as html_lib
import json
import re
from collections.abc import Callable
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any
from urllib.error import HTTPError

from pypdf import PdfReader

from paper_radio.discovery.arxiv import ArxivApiError, ArxivThrottleError, fetch_text
from paper_radio.discovery.hf_daily import HFDailyEntry, fetch_hf_daily
from paper_radio.discovery.org_signals import (
    TrustedOrg,
    load_trusted_org_registry,
    match_trusted_org_domains,
    match_trusted_orgs,
)
from paper_radio.discovery.source_fetch import download_pdf_bytes
from paper_radio.records.evidence import load_evidence_record, write_evidence_record

AUTHOR_BLOCK_MAX_CHARS = 1000
_EMAIL_DOMAIN_RE = re.compile(r"[\w.+-]+@([\w.-]+\.[A-Za-z]{2,})")
_EMAIL_SCAN_CHARS = 60000
_CODE_LINK_RE = re.compile(r"\b(?:github\.com|gitlab\.com|huggingface\.co)/\S+", re.IGNORECASE)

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


@dataclass(frozen=True)
class EnrichmentSummary:
    run_date: str
    source: str
    candidate_path: Path
    evidence_path: Path
    total: int
    enriched: int
    skipped: int
    by_affiliation_source: dict[str, int]
    trusted_org_count: int
    venue_accepted_count: int
    hf_matched_count: int
    error_count: int

    def to_dict(self) -> dict[str, object]:
        return {
            "run_date": self.run_date,
            "source": self.source,
            "candidate_path": self.candidate_path.as_posix(),
            "evidence_path": self.evidence_path.as_posix(),
            "total": self.total,
            "enriched": self.enriched,
            "skipped": self.skipped,
            "by_affiliation_source": self.by_affiliation_source,
            "trusted_org_count": self.trusted_org_count,
            "venue_accepted_count": self.venue_accepted_count,
            "hf_matched_count": self.hf_matched_count,
            "error_count": self.error_count,
        }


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


def _fetch_pdf_page1(pdf_url: str) -> str:
    return extract_pdf_page1_text(download_pdf_bytes(pdf_url))


def _write_candidates(candidate_path: Path, candidates: list[dict[str, Any]]) -> None:
    candidate_path.write_text(json.dumps(candidates, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _topic_groups_for_matches(matched_orgs: list[str], orgs: tuple[TrustedOrg, ...]) -> list[str]:
    matched_names = set(matched_orgs)
    return sorted(
        {
            group
            for org in orgs
            if org.name in matched_names
            for group in org.topic_groups
        }
    )


def _evidence_row(
    candidate: dict[str, Any],
    excerpt: str,
    error: str,
    *,
    registry_version: str,
    organization_topic_groups: list[str],
) -> dict[str, Any]:
    comment = str(candidate.get("comment") or "")
    abstract = str(candidate.get("abstract") or "")
    return {
        "paper_id": str(candidate.get("paper_id", "")),
        "affiliation_source": str(candidate.get("affiliation_source") or ""),
        "author_block_excerpt": excerpt,
        "extracted_affiliations": list(candidate.get("author_affiliations") or []),
        "email_domains": list(candidate.get("email_domains") or []),
        "trusted_orgs": list(candidate.get("trusted_orgs") or []),
        "registry_version": registry_version,
        "organization_topic_groups": organization_topic_groups,
        "comment": comment,
        "venue_acceptance": str(candidate.get("venue_acceptance") or ""),
        "code_link": bool(_CODE_LINK_RE.search(comment) or _CODE_LINK_RE.search(abstract)),
        "hf_daily": (
            {
                "date": str(candidate.get("hf_daily_date") or ""),
                "upvotes": candidate.get("hf_daily_upvotes"),
                "github_stars": candidate.get("hf_github_stars"),
            }
            if candidate.get("hf_daily_date")
            else None
        ),
        "enrichment_error": error,
    }


def enrich_candidate_batch(
    root: Path,
    candidate_path: Path,
    *,
    fresh: bool = False,
    include_hf: bool = True,
    fetch_html: Callable[[str], str | None] = fetch_arxiv_html,
    fetch_pdf_page1: Callable[[str], str] = _fetch_pdf_page1,
    fetch_hf: Callable[[Path, str], dict[str, HFDailyEntry]] = fetch_hf_daily,
) -> EnrichmentSummary:
    if not candidate_path.exists():
        raise RuntimeError(f"Candidate batch not found: {candidate_path}")
    run_date = candidate_path.parent.name
    source = candidate_path.stem
    loaded = json.loads(candidate_path.read_text(encoding="utf-8"))
    if not isinstance(loaded, list):
        raise RuntimeError(f"Expected candidate list in {candidate_path}")
    candidates: list[dict[str, Any]] = [dict(candidate) for candidate in loaded]
    registry_version, orgs = load_trusted_org_registry(root)

    hf_entries: dict[str, tuple[str, HFDailyEntry]] = {}
    if include_hf:
        submitted_dates = {str(candidate.get("candidate_submitted_date") or "") for candidate in candidates}
        hf_dates = sorted((submitted_dates - {""}) | {run_date})
        for hf_date in hf_dates:
            try:
                for source_id, entry in fetch_hf(root, hf_date).items():
                    hf_entries.setdefault(source_id, (hf_date, entry))
            except Exception:  # noqa: BLE001 - HF is optional and must never fail the run
                continue

    previous_evidence = load_evidence_record(root, run_date, source)
    previous_rows: dict[str, dict[str, Any]] = {}
    if previous_evidence:
        for row in previous_evidence.get("candidates", []):
            if isinstance(row, dict) and row.get("paper_id"):
                previous_rows[str(row["paper_id"])] = row

    rows: list[dict[str, Any]] = []
    enriched = skipped = errors = 0
    by_affiliation_source: dict[str, int] = {}
    throttle: ArxivThrottleError | None = None

    for candidate in candidates:
        candidate.setdefault("affiliation_source", "")
        candidate.setdefault("email_domains", [])
        candidate.setdefault("trusted_orgs", [])
        candidate.setdefault("hf_daily_date", "")
        candidate.setdefault("hf_daily_upvotes", None)
        candidate.setdefault("hf_github_stars", None)
        candidate["venue_acceptance"] = parse_venue_acceptance(str(candidate.get("comment") or ""))
        hf_hit = hf_entries.get(str(candidate.get("source_id") or ""))
        if hf_hit is not None:
            hf_date, entry = hf_hit
            candidate["hf_daily_date"] = hf_date
            candidate["hf_daily_upvotes"] = entry.upvotes
            candidate["hf_github_stars"] = entry.github_stars

        already_enriched = bool(str(candidate.get("affiliation_source") or ""))
        if already_enriched and not fresh:
            skipped += 1
            previous_row = previous_rows.get(str(candidate.get("paper_id", "")))
            excerpt = str(previous_row.get("author_block_excerpt", "")) if previous_row else ""
            error = str(previous_row.get("enrichment_error", "")) if previous_row else ""
            previous_registry_version = str(previous_row.get("registry_version", "")) if previous_row else ""
            previous_topic_groups = (
                [str(group) for group in previous_row.get("organization_topic_groups", [])]
                if previous_row
                else []
            )
            affiliation_source = str(candidate["affiliation_source"])
            by_affiliation_source[affiliation_source] = by_affiliation_source.get(affiliation_source, 0) + 1
            rows.append(
                _evidence_row(
                    candidate,
                    excerpt,
                    error,
                    registry_version=previous_registry_version,
                    organization_topic_groups=previous_topic_groups,
                )
            )
            continue

        excerpt = ""
        error = ""
        if throttle is not None:
            candidate["affiliation_source"] = ""
            rows.append(
                _evidence_row(
                    candidate,
                    "",
                    "",
                    registry_version=registry_version,
                    organization_topic_groups=[],
                )
            )
            continue
        if fresh:
            candidate["email_domains"] = []
            candidate["trusted_orgs"] = []
        if candidate.get("author_affiliations"):
            candidate["affiliation_source"] = "atom"
        else:
            try:
                html_text = fetch_html(str(candidate.get("source_id") or ""))
                block = extract_author_block(html_text) if html_text is not None else AuthorBlock("", ())
                if block.raw_text:
                    excerpt = block.raw_text
                    candidate["email_domains"] = list(block.email_domains)
                    candidate["affiliation_source"] = "html"
                else:
                    page1 = fetch_pdf_page1(str(candidate.get("pdf_url") or ""))
                    excerpt = " ".join(page1.split())[:AUTHOR_BLOCK_MAX_CHARS]
                    candidate["email_domains"] = list(
                        dict.fromkeys([*block.email_domains, *extract_text_emails(page1)])
                    )
                    candidate["affiliation_source"] = "pdf_page1"
            except ArxivThrottleError as caught:
                throttle = caught
                candidate["affiliation_source"] = ""
                rows.append(
                    _evidence_row(
                        candidate,
                        "",
                        "",
                        registry_version=registry_version,
                        organization_topic_groups=[],
                    )
                )
                continue
            except Exception as caught:  # noqa: BLE001 - one paper must not kill the batch
                candidate["affiliation_source"] = "none"
                error = str(caught)
                errors += 1

        alias_texts = [*list(candidate.get("author_affiliations") or []), excerpt]
        matched = list(
            dict.fromkeys(
                [
                    *match_trusted_orgs([text for text in alias_texts if text], orgs),
                    *match_trusted_org_domains(list(candidate.get("email_domains") or []), orgs),
                ]
            )
        )
        candidate["trusted_orgs"] = matched
        organization_topic_groups = _topic_groups_for_matches(matched, orgs)
        enriched += 1
        affiliation_source = str(candidate["affiliation_source"])
        by_affiliation_source[affiliation_source] = by_affiliation_source.get(affiliation_source, 0) + 1
        rows.append(
            _evidence_row(
                candidate,
                excerpt,
                error,
                registry_version=registry_version,
                organization_topic_groups=organization_topic_groups,
            )
        )

    _write_candidates(candidate_path, candidates)
    record = {
        "run_date": run_date,
        "source": source,
        "candidate_path": f"data/candidates/{run_date}/{source}.json",
        "candidates": rows,
    }
    written_evidence_path = write_evidence_record(root, run_date, source, record)
    if throttle is not None:
        raise throttle

    return EnrichmentSummary(
        run_date=run_date,
        source=source,
        candidate_path=candidate_path,
        evidence_path=written_evidence_path,
        total=len(candidates),
        enriched=enriched,
        skipped=skipped,
        by_affiliation_source=by_affiliation_source,
        trusted_org_count=sum(1 for candidate in candidates if candidate.get("trusted_orgs")),
        venue_accepted_count=sum(1 for candidate in candidates if candidate.get("venue_acceptance")),
        hf_matched_count=sum(1 for candidate in candidates if candidate.get("hf_daily_date")),
        error_count=errors,
    )
