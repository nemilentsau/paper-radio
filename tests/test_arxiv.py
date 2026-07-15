import io
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlparse
from urllib.request import Request

from paper_radio.discovery.arxiv import (
    ARXIV_REQUEST_TIMEOUT_SECONDS,
    ArxivApiError,
    ArxivPaginationError,
    ArxivThrottleError,
    build_arxiv_query_url,
    build_arxiv_search_query_url,
    build_submitted_date_search_query,
    build_submitted_interval_filtered_search_query,
    fetch_arxiv_records,
    fetch_arxiv_records_until_exhausted,
    fetch_text,
    parse_arxiv_atom,
)

SAMPLE_ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom" xmlns:arxiv="http://arxiv.org/schemas/atom">
  <entry>
    <id>http://arxiv.org/abs/2604.01694v2</id>
    <updated>2026-04-04T00:00:00Z</updated>
    <published>2026-04-03T00:00:00Z</published>
    <title>MiCA Learns More Knowledge Than LoRA and Full Fine-Tuning</title>
    <summary>
      A compact PEFT method is evaluated on knowledge injection tasks.
    </summary>
    <author>
      <name>Sten Rüdiger</name>
      <arxiv:affiliation>Research Institute for Machine Learning</arxiv:affiliation>
    </author>
    <author><name>Sebastian Raschka</name></author>
    <category term="cs.LG" />
    <category term="cs.CL" />
    <arxiv:comment>Accepted at
      NeurIPS 2026</arxiv:comment>
    <link href="http://arxiv.org/abs/2604.01694v2" rel="alternate" type="text/html"/>
    <link title="pdf" href="http://arxiv.org/pdf/2604.01694v2" rel="related" type="application/pdf"/>
  </entry>
  <entry>
    <id>http://arxiv.org/abs/2604.09999v1</id>
    <updated>2026-04-04T00:00:00Z</updated>
    <published>2026-04-04T00:00:00Z</published>
    <title>A Benchmark Theater Paper</title>
    <summary>Results look large but the baselines are stale.</summary>
    <author><name>Example Author</name></author>
    <category term="cs.AI" />
    <link href="http://arxiv.org/abs/2604.09999v1" rel="alternate" type="text/html"/>
    <link title="pdf" href="http://arxiv.org/pdf/2604.09999v1" rel="related" type="application/pdf"/>
  </entry>
</feed>
"""

EMPTY_ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
</feed>
"""


def atom_with_source_id(source_id: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/{source_id}v1</id>
    <updated>2026-07-09T12:00:00Z</updated>
    <published>2026-07-09T12:00:00Z</published>
    <title>Pagination candidate {source_id}</title>
    <summary>A candidate used to exercise pagination integrity.</summary>
    <author><name>Example Author</name></author>
    <category term="cs.LG" />
  </entry>
</feed>
"""

class FakeResponse:
    def __init__(self, body: bytes) -> None:
        self.body = body

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, exc_type: object, exc_value: object, traceback: object) -> None:
        return None

    def read(self) -> bytes:
        return self.body


class ArxivTest(unittest.TestCase):
    def test_build_arxiv_query_url_uses_categories_and_submitted_date_sort(self):
        url = build_arxiv_query_url(categories=["cs.LG", "cs.CL"], max_results=50)
        parsed = urlparse(url)
        query = parse_qs(parsed.query)

        self.assertIn("https://export.arxiv.org/api/query?", url)
        self.assertEqual(query["search_query"], ["cat:cs.LG OR cat:cs.CL"])
        self.assertEqual(query["max_results"], ["50"])
        self.assertEqual(query["sortBy"], ["submittedDate"])
        self.assertEqual(query["sortOrder"], ["descending"])

    def test_build_arxiv_search_query_url_preserves_grouped_boolean_query(self):
        search_query = "(cat:q-bio.QM OR cat:q-bio.GN) AND (cat:cs.AI OR cat:stat.ML)"
        url = build_arxiv_search_query_url(search_query=search_query, max_results=25, start=10)
        parsed = urlparse(url)
        query = parse_qs(parsed.query)

        self.assertEqual(query["search_query"], [search_query])
        self.assertEqual(query["start"], ["10"])
        self.assertEqual(query["max_results"], ["25"])

    def test_build_submitted_date_search_query_uses_full_target_day_window(self):
        search_query = build_submitted_date_search_query(["cs.LG", "cs.CL", "cs.AI"], "2026-05-24")

        self.assertEqual(
            search_query,
            "(cat:cs.LG OR cat:cs.CL OR cat:cs.AI) AND submittedDate:[202605240000 TO 202605242359]",
        )

    def test_build_submitted_interval_query_uses_exact_announcement_bounds(self):
        search_query = build_submitted_interval_filtered_search_query(
            "cat:cs.LG OR cat:cs.CL OR cat:cs.AI",
            "202607081800",
            "202607091759",
        )

        self.assertEqual(
            search_query,
            "(cat:cs.LG OR cat:cs.CL OR cat:cs.AI) AND submittedDate:[202607081800 TO 202607091759]",
        )

    def test_build_submitted_interval_query_accepts_equal_bounds(self):
        search_query = build_submitted_interval_filtered_search_query(
            "cat:cs.LG",
            "202607081800",
            "202607081800",
        )

        self.assertEqual(search_query, "(cat:cs.LG) AND submittedDate:[202607081800 TO 202607081800]")

    def test_build_submitted_interval_query_rejects_inverted_bounds(self):
        with self.assertRaisesRegex(ValueError, "start must not exceed end"):
            build_submitted_interval_filtered_search_query(
                "cat:cs.LG",
                "202607091759",
                "202607081800",
            )

    def test_build_submitted_interval_query_rejects_malformed_start(self):
        with self.assertRaisesRegex(ValueError, "^submitted-date bounds must be 12 digits$"):
            build_submitted_interval_filtered_search_query(
                "cat:cs.LG",
                "20260708180",
                "202607091759",
            )

    def test_build_submitted_interval_query_rejects_malformed_end(self):
        with self.assertRaisesRegex(ValueError, "^submitted-date bounds must be 12 digits$"):
            build_submitted_interval_filtered_search_query(
                "cat:cs.LG",
                "202607081800",
                "20260709175x",
            )

    def test_build_submitted_interval_query_rejects_blank_search_query(self):
        with self.assertRaisesRegex(ValueError, "^search_query is required$"):
            build_submitted_interval_filtered_search_query(
                " \t",
                "202607081800",
                "202607091759",
            )

    def test_build_submitted_interval_query_rejects_non_ascii_digits(self):
        with self.assertRaisesRegex(ValueError, "^submitted-date bounds must be 12 digits$"):
            build_submitted_interval_filtered_search_query(
                "cat:cs.LG",
                "２０２６０７０８１８００",
                "202607091759",
            )

    def test_parse_arxiv_atom_returns_paper_records(self):
        papers = parse_arxiv_atom(SAMPLE_ATOM, source_type="arxiv_recent")

        self.assertEqual([paper.paper_id for paper in papers], ["arxiv-2604.01694", "arxiv-2604.09999"])
        self.assertEqual(papers[0].source_id, "2604.01694")
        self.assertEqual(papers[0].authors, ("Sten Rüdiger", "Sebastian Raschka"))
        self.assertEqual(papers[0].author_affiliations, ("Research Institute for Machine Learning",))
        self.assertEqual(papers[0].categories, ("cs.LG", "cs.CL"))
        self.assertEqual(papers[0].pdf_url, "https://arxiv.org/pdf/2604.01694v2")
        self.assertEqual(papers[0].abs_url, "https://arxiv.org/abs/2604.01694")
        self.assertEqual(papers[0].source_types, ("arxiv_recent",))
        self.assertEqual(papers[0].status, "candidate")
        self.assertEqual(papers[0].comment, "Accepted at NeurIPS 2026")
        self.assertEqual(papers[1].comment, "")

    def test_fetch_arxiv_records_skips_request_when_max_results_is_zero(self):
        with patch("paper_radio.discovery.arxiv.fetch_text", side_effect=AssertionError("should not fetch")):
            papers = fetch_arxiv_records("cat:cs.LG", source_type="arxiv_recent", max_results=0)

        self.assertEqual(papers, [])

    def test_fetch_arxiv_records_until_exhausted_respects_record_cap(self):
        fetched_urls: list[str] = []

        def fake_fetch_text(url: str, **_kwargs) -> str:
            fetched_urls.append(url)
            return SAMPLE_ATOM

        with patch("paper_radio.discovery.arxiv.fetch_text", side_effect=fake_fetch_text):
            papers = fetch_arxiv_records_until_exhausted(
                "cat:cs.LG",
                source_type="arxiv_recent",
                page_size=50,
                max_records=1,
            )

        query = parse_qs(urlparse(fetched_urls[0]).query)
        self.assertEqual(query["max_results"], ["1"])
        self.assertEqual([paper.paper_id for paper in papers], ["arxiv-2604.01694"])
        self.assertEqual(len(fetched_urls), 1)

    def test_fetch_arxiv_records_until_exhausted_rejects_invalid_record_cap(self):
        with self.assertRaisesRegex(ValueError, "max_records must be positive"):
            fetch_arxiv_records_until_exhausted("cat:cs.LG", source_type="arxiv_recent", max_records=0)

    def test_fetch_arxiv_records_until_exhausted_fails_closed_on_duplicate_only_page(self):
        fetched_starts: list[int] = []
        responses = [
            atom_with_source_id("2607.00001"),
            atom_with_source_id("2607.00001"),
            atom_with_source_id("2607.00002"),
            EMPTY_ATOM,
        ]

        def fake_fetch_text(url: str, **_kwargs) -> str:
            fetched_starts.append(int(parse_qs(urlparse(url).query)["start"][0]))
            return responses.pop(0)

        with (
            patch("paper_radio.discovery.arxiv.fetch_text", side_effect=fake_fetch_text),
            self.assertRaisesRegex(
                ArxivPaginationError,
                "nonempty page at start=1 contained no new paper IDs",
            ),
        ):
            fetch_arxiv_records_until_exhausted(
                "cat:cs.LG",
                source_type="arxiv_recent",
                page_size=1,
            )

        self.assertEqual(fetched_starts, [0, 1])

    def test_fetch_text_waits_between_legacy_api_requests_and_records_completion(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "arxiv.state"
            state_path.write_text("100.0\n", encoding="utf-8")
            sleep_calls: list[float] = []
            clock_values = iter([101.0, 104.25])
            requests: list[tuple[str, float]] = []

            def fake_urlopen(request: Request, timeout: float) -> FakeResponse:
                requests.append((request.full_url, timeout))
                return FakeResponse(b"<feed />")

            text = fetch_text(
                "https://export.arxiv.org/api/query?max_results=1",
                open_url=fake_urlopen,
                rate_state_path=state_path,
                now=lambda: next(clock_values),
                sleep=sleep_calls.append,
            )

            self.assertEqual(text, "<feed />")
            self.assertEqual(sleep_calls, [2.0])
            self.assertEqual(
                requests,
                [("https://export.arxiv.org/api/query?max_results=1", ARXIV_REQUEST_TIMEOUT_SECONDS)],
            )
            self.assertEqual(state_path.read_text(encoding="utf-8"), "104.250000\n")

    def test_fetch_text_accepts_custom_request_timeout(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "arxiv.state"
            requests: list[tuple[str, float]] = []

            def fake_urlopen(request: Request, timeout: float) -> FakeResponse:
                requests.append((request.full_url, timeout))
                return FakeResponse(b"<feed />")

            fetch_text(
                "https://export.arxiv.org/api/query?max_results=1",
                open_url=fake_urlopen,
                rate_state_path=state_path,
                now=lambda: 110.0,
                sleep=lambda seconds: None,
                request_timeout_seconds=90.0,
            )

            self.assertEqual(requests, [("https://export.arxiv.org/api/query?max_results=1", 90.0)])

    def test_fetch_text_rejects_invalid_request_timeout(self):
        with self.assertRaisesRegex(ValueError, "request_timeout_seconds must be positive"):
            fetch_text("https://export.arxiv.org/api/query?max_results=1", request_timeout_seconds=0)

    def test_fetch_text_raises_throttle_error_for_429_and_records_attempt(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "arxiv.state"

            def fail_with_429(request: Request, timeout: float) -> FakeResponse:
                raise HTTPError(
                    request.full_url,
                    429,
                    "Unknown Error",
                    hdrs=Message(),
                    fp=io.BytesIO(b"Rate exceeded."),
                )

            with self.assertRaisesRegex(ArxivThrottleError, "HTTP 429.*Rate exceeded"):
                fetch_text(
                    "https://export.arxiv.org/api/query?max_results=1",
                    open_url=fail_with_429,
                    rate_state_path=state_path,
                    now=lambda: 200.0,
                    sleep=lambda seconds: None,
                )

            self.assertEqual(state_path.read_text(encoding="utf-8"), "200.000000\n")

    def test_fetch_text_wraps_non_throttle_http_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "arxiv.state"

            def fail_with_503(request: Request, timeout: float) -> FakeResponse:
                raise HTTPError(
                    request.full_url,
                    503,
                    "Service Unavailable",
                    hdrs=Message(),
                    fp=io.BytesIO(b"maintenance"),
                )

            with self.assertRaisesRegex(ArxivApiError, "HTTP 503.*maintenance"):
                fetch_text(
                    "https://export.arxiv.org/api/query?max_results=1",
                    open_url=fail_with_503,
                    rate_state_path=state_path,
                    now=lambda: 300.0,
                    sleep=lambda seconds: None,
                )

    def test_fetch_text_wraps_url_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "arxiv.state"

            def fail_with_url_error(request: Request, timeout: float) -> FakeResponse:
                raise URLError("temporary DNS failure")

            with self.assertRaisesRegex(ArxivApiError, "temporary DNS failure"):
                fetch_text(
                    "https://export.arxiv.org/api/query?max_results=1",
                    open_url=fail_with_url_error,
                    rate_state_path=state_path,
                    now=lambda: 400.0,
                    sleep=lambda seconds: None,
                )

    def test_fetch_text_wraps_socket_timeouts(self):
        with tempfile.TemporaryDirectory() as tmp:
            state_path = Path(tmp) / "arxiv.state"

            def fail_with_timeout(request: Request, timeout: float) -> FakeResponse:
                raise TimeoutError("The read operation timed out")

            with self.assertRaisesRegex(ArxivApiError, "timed out"):
                fetch_text(
                    "https://export.arxiv.org/api/query?max_results=1",
                    open_url=fail_with_timeout,
                    rate_state_path=state_path,
                    now=lambda: 500.0,
                    sleep=lambda seconds: None,
                )


if __name__ == "__main__":
    unittest.main()
