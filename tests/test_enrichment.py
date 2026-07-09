import json
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from paper_radio.discovery.arxiv import ArxivApiError, ArxivThrottleError
from paper_radio.discovery.enrichment import (
    AUTHOR_BLOCK_MAX_CHARS,
    enrich_candidate_batch,
    extract_author_block,
    extract_text_emails,
    fetch_arxiv_html,
    parse_venue_acceptance,
)
from paper_radio.discovery.hf_daily import HFDailyEntry
from paper_radio.records.evidence import load_evidence_record

INTERLEAVED_STYLE_HTML = """
<article class="ltx_document ltx_authors_1line">
<h1 class="ltx_title ltx_title_document">Gen4U: Unifying Video Generation</h1>
<div class="ltx_authors">
<span class="ltx_creator ltx_role_author">
<span class="ltx_personname">Michael King
<br class="ltx_break">Google DeepMind
<br class="ltx_break">&amp;Aravindh Mahendran
<br class="ltx_break">Google DeepMind
</span><span class="ltx_author_notes">corresponding author
<span class="ltx_text ltx_font_typewriter">viorica@google.com</span></span></span>
</div>
<div id="abstract1" class="ltx_abstract">
<h6 class="ltx_title ltx_title_abstract">Abstract</h6>
<p class="ltx_p">Prior work suggests that Google DeepMind should not leak from here.</p>
</div>
</article>
"""

ROLE_AFFILIATION_STYLE_HTML = """
<article class="ltx_document">
<h1 class="ltx_title ltx_title_document">A Second Paper</h1>
<div class="ltx_authors">
<span class="ltx_creator ltx_role_author">
<span class="ltx_personname">Jane Doe</span>
<span class="ltx_contact ltx_role_affiliation">School of Informatics, University of Edinburgh</span>
<span class="ltx_contact ltx_role_email">j.doe@inf.ed.ac.uk</span>
</span>
</div>
<div id="abstract2" class="ltx_abstract"><p class="ltx_p">Abstract body.</p></div>
</article>
"""


class VenueAcceptanceTest(unittest.TestCase):
    def test_accepted_at_known_venue_returns_venue_and_year(self):
        self.assertEqual(parse_venue_acceptance("Accepted as oral at ICML 2026"), "ICML 2026")

    def test_to_appear_without_year_returns_bare_venue(self):
        self.assertEqual(parse_venue_acceptance("To appear in TMLR"), "TMLR")

    def test_submitted_to_is_not_acceptance(self):
        self.assertEqual(parse_venue_acceptance("Submitted to NeurIPS 2026"), "")

    def test_under_review_is_not_acceptance(self):
        self.assertEqual(parse_venue_acceptance("Under review at ICLR 2027"), "")

    def test_acceptance_marker_without_known_venue_returns_empty(self):
        self.assertEqual(parse_venue_acceptance("Accepted at the Workshop on Fun"), "")

    def test_marker_inside_larger_word_does_not_count(self):
        self.assertEqual(parse_venue_acceptance("Unaccepted draft mentioning ICML 2026"), "")

    def test_shorter_venue_name_does_not_capture_suffix_of_longer_venue(self):
        self.assertEqual(parse_venue_acceptance("Accepted at NAACL 2026"), "NAACL 2026")

    def test_empty_comment_returns_empty(self):
        self.assertEqual(parse_venue_acceptance(""), "")


class AuthorBlockTest(unittest.TestCase):
    def test_interleaved_style_captures_affiliation_text_and_emails(self):
        block = extract_author_block(INTERLEAVED_STYLE_HTML)

        self.assertIn("Google DeepMind", block.raw_text)
        self.assertIn("Michael King", block.raw_text)
        self.assertNotIn("should not leak", block.raw_text)
        self.assertNotIn('class="ltx_authors"', block.raw_text)
        self.assertEqual(block.email_domains, ("google.com",))

    def test_role_affiliation_style_captures_affiliation_text_and_emails(self):
        block = extract_author_block(ROLE_AFFILIATION_STYLE_HTML)

        self.assertIn("University of Edinburgh", block.raw_text)
        self.assertEqual(block.email_domains, ("inf.ed.ac.uk",))

    def test_page_without_author_block_returns_empty_raw_text(self):
        block = extract_author_block("<html><body><p>plain page a@b.co</p></body></html>")

        self.assertEqual(block.raw_text, "")
        self.assertEqual(block.email_domains, ("b.co",))

    def test_raw_text_is_capped(self):
        padding = "X" * 5000
        html_text = (
            '<div class="ltx_authors"><span class="ltx_personname">'
            + padding
            + '</span></div><div class="ltx_abstract">a</div>'
        )

        block = extract_author_block(html_text)

        self.assertEqual(len(block.raw_text), AUTHOR_BLOCK_MAX_CHARS)

    def test_email_domains_deduplicate_and_casefold(self):
        emails = extract_text_emails("a@Google.COM b@google.com c@cs.stanford.edu")

        self.assertEqual(emails, ("google.com", "cs.stanford.edu"))


class FetchArxivHtmlTest(unittest.TestCase):
    def test_success_returns_html(self):
        with patch("paper_radio.discovery.enrichment.fetch_text", return_value="<article />"):
            self.assertEqual(fetch_arxiv_html("2607.00001"), "<article />")

    def test_404_returns_none(self):
        http_error = HTTPError("https://arxiv.org/html/2607.00001v1", 404, "Not Found", Message(), None)

        def fail(_url: str) -> str:
            raise ArxivApiError("404") from http_error

        with patch("paper_radio.discovery.enrichment.fetch_text", side_effect=fail):
            self.assertIsNone(fetch_arxiv_html("2607.00001"))

    def test_throttle_is_not_swallowed(self):
        with patch(
            "paper_radio.discovery.enrichment.fetch_text",
            side_effect=ArxivThrottleError("429"),
        ):
            with self.assertRaises(ArxivThrottleError):
                fetch_arxiv_html("2607.00001")

    def test_non_404_api_error_is_not_swallowed(self):
        with patch(
            "paper_radio.discovery.enrichment.fetch_text",
            side_effect=ArxivApiError("503"),
        ):
            with self.assertRaises(ArxivApiError):
                fetch_arxiv_html("2607.00001")


def _candidate(source_id: str, **overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "paper_id": f"arxiv-{source_id}",
        "source": "arxiv",
        "source_id": source_id,
        "title": f"Paper {source_id}",
        "authors": ["Ada Lovelace"],
        "author_affiliations": [],
        "abstract": "An abstract.",
        "published_at": "2026-07-08T00:00:00Z",
        "updated_at": "2026-07-08T00:00:00Z",
        "categories": ["cs.LG"],
        "pdf_url": f"https://arxiv.org/pdf/{source_id}",
        "abs_url": f"https://arxiv.org/abs/{source_id}",
        "source_types": ["arxiv_recent"],
        "status": "candidate",
        "comment": "",
        "candidate_submitted_date": "2026-07-08",
    }
    base.update(overrides)
    return base


def _write_batch(root: Path, run_date: str, candidates: list[dict[str, object]]) -> Path:
    candidate_dir = root / "data" / "candidates" / run_date
    candidate_dir.mkdir(parents=True, exist_ok=True)
    path = candidate_dir / "arxiv.json"
    path.write_text(json.dumps(candidates, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def _write_trusted_orgs(
    root: Path,
    *,
    version: str = "2026-07-09-test-v1",
    topic_groups: tuple[str, ...] = ("frontier_ml",),
) -> None:
    config_path = root / "config" / "trusted-orgs.json"
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(
        json.dumps(
            {
                "registry_version": version,
                "default_topic_groups": list(topic_groups),
                "trusted_orgs": [
                    {
                        "name": "Google (DeepMind / Research)",
                        "aliases": ["Google DeepMind", "DeepMind"],
                        "email_domains": ["google.com"],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )


GOOGLE_HTML = INTERLEAVED_STYLE_HTML


def _no_html(source_id: str) -> str | None:
    raise AssertionError(f"unexpected HTML fetch for {source_id}")


def _no_pdf(url: str) -> str:
    raise AssertionError(f"unexpected PDF fetch for {url}")


def _no_hf(root: Path, date: str) -> dict[str, HFDailyEntry]:
    return {}


class EnrichCandidateBatchTest(unittest.TestCase):
    def test_atom_affiliations_short_circuit_without_fetch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.1", author_affiliations=["DeepMind"])])

            summary = enrich_candidate_batch(
                root, path, fetch_html=_no_html, fetch_pdf_page1=_no_pdf, fetch_hf=_no_hf
            )

            candidates = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(candidates[0]["affiliation_source"], "atom")
            self.assertEqual(candidates[0]["trusted_orgs"], ["Google (DeepMind / Research)"])
            self.assertEqual(summary.by_affiliation_source, {"atom": 1})

    def test_html_extraction_populates_domains_trusted_orgs_and_lineage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.2")])

            summary = enrich_candidate_batch(
                root,
                path,
                fetch_html=lambda source_id: GOOGLE_HTML,
                fetch_pdf_page1=_no_pdf,
                fetch_hf=_no_hf,
            )

            candidates = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(candidates[0]["affiliation_source"], "html")
            self.assertEqual(candidates[0]["email_domains"], ["google.com"])
            self.assertEqual(candidates[0]["trusted_orgs"], ["Google (DeepMind / Research)"])
            self.assertEqual(summary.trusted_org_count, 1)
            evidence = load_evidence_record(root, "2026-07-09", "arxiv")
            assert evidence is not None
            self.assertIn("Google DeepMind", evidence["candidates"][0]["author_block_excerpt"])
            self.assertEqual(evidence["candidates"][0]["registry_version"], "2026-07-09-test-v1")
            self.assertEqual(evidence["candidates"][0]["organization_topic_groups"], ["frontier_ml"])

    def test_skipped_candidate_preserves_original_registry_lineage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.20")])
            enrich_candidate_batch(
                root,
                path,
                fetch_html=lambda source_id: GOOGLE_HTML,
                fetch_pdf_page1=_no_pdf,
                fetch_hf=_no_hf,
            )
            _write_trusted_orgs(root, version="2026-07-10-test-v2", topic_groups=("robotics",))

            enrich_candidate_batch(
                root,
                path,
                fetch_html=_no_html,
                fetch_pdf_page1=_no_pdf,
                fetch_hf=_no_hf,
            )

            evidence = load_evidence_record(root, "2026-07-09", "arxiv")
            assert evidence is not None
            self.assertEqual(evidence["candidates"][0]["registry_version"], "2026-07-09-test-v1")
            self.assertEqual(evidence["candidates"][0]["organization_topic_groups"], ["frontier_ml"])

    def test_html_404_falls_back_to_pdf_page1(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.3")])

            enrich_candidate_batch(
                root,
                path,
                fetch_html=lambda source_id: None,
                fetch_pdf_page1=lambda url: "Jane Doe, DeepMind, j@google.com",
                fetch_hf=_no_hf,
            )

            candidates = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(candidates[0]["affiliation_source"], "pdf_page1")
            self.assertEqual(candidates[0]["email_domains"], ["google.com"])

    def test_html_without_author_block_falls_back_to_pdf_page1(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.30")])

            enrich_candidate_batch(
                root,
                path,
                fetch_html=lambda source_id: "<html><body><p>No author block</p></body></html>",
                fetch_pdf_page1=lambda url: "Jane Doe, DeepMind, j@google.com",
                fetch_hf=_no_hf,
            )

            candidates = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(candidates[0]["affiliation_source"], "pdf_page1")
            self.assertEqual(candidates[0]["trusted_orgs"], ["Google (DeepMind / Research)"])

    def test_fetch_errors_mark_none_and_do_not_stop_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.4"), _candidate("2607.5")])

            def flaky_html(source_id: str) -> str | None:
                if source_id == "2607.4":
                    raise ValueError("boom")
                return GOOGLE_HTML

            summary = enrich_candidate_batch(
                root, path, fetch_html=flaky_html, fetch_pdf_page1=_no_pdf, fetch_hf=_no_hf
            )

            candidates = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(candidates[0]["affiliation_source"], "none")
            self.assertEqual(candidates[1]["affiliation_source"], "html")
            self.assertEqual(summary.error_count, 1)
            evidence = load_evidence_record(root, "2026-07-09", "arxiv")
            assert evidence is not None
            self.assertIn("boom", evidence["candidates"][0]["enrichment_error"])

    def test_throttle_persists_partial_progress_then_reraises(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.6"), _candidate("2607.7")])

            def throttled_html(source_id: str) -> str | None:
                if source_id == "2607.7":
                    raise ArxivThrottleError("429")
                return GOOGLE_HTML

            with self.assertRaises(ArxivThrottleError):
                enrich_candidate_batch(
                    root, path, fetch_html=throttled_html, fetch_pdf_page1=_no_pdf, fetch_hf=_no_hf
                )

            candidates = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(candidates[0]["affiliation_source"], "html")
            self.assertEqual(candidates[1]["affiliation_source"], "")
            evidence = load_evidence_record(root, "2026-07-09", "arxiv")
            assert evidence is not None
            self.assertEqual(evidence["candidates"][0]["paper_id"], "arxiv-2607.6")

    def test_second_run_is_noop_with_identical_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.8")])
            enrich_candidate_batch(
                root, path, fetch_html=lambda source_id: GOOGLE_HTML, fetch_pdf_page1=_no_pdf, fetch_hf=_no_hf
            )
            candidate_bytes = path.read_bytes()
            evidence_file = root / "data" / "triage" / "evidence" / "2026-07-09" / "arxiv.json"
            evidence_bytes = evidence_file.read_bytes()

            summary = enrich_candidate_batch(
                root, path, fetch_html=_no_html, fetch_pdf_page1=_no_pdf, fetch_hf=_no_hf
            )

            self.assertEqual(path.read_bytes(), candidate_bytes)
            self.assertEqual(evidence_file.read_bytes(), evidence_bytes)
            self.assertEqual(summary.skipped, 1)

    def test_fresh_re_enriches_already_enriched_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.9", affiliation_source="none")])

            summary = enrich_candidate_batch(
                root,
                path,
                fresh=True,
                fetch_html=lambda source_id: GOOGLE_HTML,
                fetch_pdf_page1=_no_pdf,
                fetch_hf=_no_hf,
            )

            candidates = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(candidates[0]["affiliation_source"], "html")
            self.assertEqual(summary.enriched, 1)

    def test_hf_entries_annotate_matching_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.10"), _candidate("2607.11")])
            entry = HFDailyEntry(arxiv_source_id="2607.10", upvotes=42, github_repo="", github_stars=None)

            enrich_candidate_batch(
                root,
                path,
                fetch_html=lambda source_id: GOOGLE_HTML,
                fetch_pdf_page1=_no_pdf,
                fetch_hf=lambda root, date: {"2607.10": entry} if date == "2026-07-08" else {},
            )

            candidates = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(candidates[0]["hf_daily_upvotes"], 42)
            self.assertEqual(candidates[0]["hf_daily_date"], "2026-07-08")
            self.assertIsNone(candidates[1]["hf_daily_upvotes"])

    def test_hf_can_be_disabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.14")])

            def unexpected_hf(root: Path, date: str) -> dict[str, HFDailyEntry]:
                raise AssertionError("HF fetch must be disabled")

            enrich_candidate_batch(
                root,
                path,
                include_hf=False,
                fetch_html=lambda source_id: GOOGLE_HTML,
                fetch_pdf_page1=_no_pdf,
                fetch_hf=unexpected_hf,
            )

            candidates = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(candidates[0].get("hf_daily_date", ""), "")

    def test_hf_fetch_failure_is_swallowed_and_leaves_annotations_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(root, "2026-07-09", [_candidate("2607.13")])

            def broken_hf(root: Path, date: str) -> dict[str, HFDailyEntry]:
                raise OSError("hf down")

            summary = enrich_candidate_batch(
                root, path, fetch_html=lambda source_id: GOOGLE_HTML, fetch_pdf_page1=_no_pdf, fetch_hf=broken_hf
            )

            candidates = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(candidates[0].get("hf_daily_date", ""), "")
            self.assertEqual(summary.hf_matched_count, 0)

    def test_venue_acceptance_is_computed_for_skipped_candidate(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_trusted_orgs(root)
            path = _write_batch(
                root,
                "2026-07-09",
                [_candidate("2607.12", comment="Accepted at ICML 2026", affiliation_source="none")],
            )

            summary = enrich_candidate_batch(
                root, path, fetch_html=_no_html, fetch_pdf_page1=_no_pdf, fetch_hf=_no_hf
            )

            candidates = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(candidates[0]["venue_acceptance"], "ICML 2026")
            self.assertEqual(summary.venue_accepted_count, 1)
            self.assertEqual(summary.skipped, 1)

    def test_missing_candidate_file_raises_runtime_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            missing = root / "data" / "candidates" / "2026-07-09" / "arxiv.json"

            with self.assertRaisesRegex(RuntimeError, "Candidate batch not found"):
                enrich_candidate_batch(root, missing, fetch_html=_no_html, fetch_pdf_page1=_no_pdf, fetch_hf=_no_hf)

    def test_non_list_candidate_file_raises_runtime_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = _write_batch(root, "2026-07-09", [])
            path.write_text("{}\n", encoding="utf-8")

            with self.assertRaisesRegex(RuntimeError, "Expected candidate list"):
                enrich_candidate_batch(root, path, fetch_html=_no_html, fetch_pdf_page1=_no_pdf, fetch_hf=_no_hf)

if __name__ == "__main__":
    unittest.main()
