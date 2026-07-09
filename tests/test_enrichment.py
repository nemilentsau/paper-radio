import unittest
from email.message import Message
from unittest.mock import patch
from urllib.error import HTTPError

from paper_radio.discovery.arxiv import ArxivApiError, ArxivThrottleError
from paper_radio.discovery.enrichment import (
    AUTHOR_BLOCK_MAX_CHARS,
    extract_author_block,
    extract_text_emails,
    fetch_arxiv_html,
    parse_venue_acceptance,
)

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


if __name__ == "__main__":
    unittest.main()
