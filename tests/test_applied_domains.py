import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from paper_radio.discovery.applied_domains import (
    DEFAULT_APPLIED_DOMAIN_PRESETS,
    fetch_applied_domain_candidates,
    fetch_applied_domain_portfolio_candidates,
)

SAMPLE_APPLIED_ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2605.11111v1</id>
    <updated>2026-05-20T00:00:00Z</updated>
    <published>2026-05-19T00:00:00Z</published>
    <title>Clinical RAG Agents for Radiology Evidence Workflows</title>
    <summary>
      We evaluate a large language model retrieval workflow for clinical radiology evidence extraction
      with expert comparison.
    </summary>
    <author><name>Example Clinician</name></author>
    <category term="q-bio.QM" />
    <category term="cs.CL" />
  </entry>
  <entry>
    <id>http://arxiv.org/abs/2605.22222v1</id>
    <updated>2026-05-19T00:00:00Z</updated>
    <published>2026-05-18T00:00:00Z</published>
    <title>A Generic Optimization Benchmark</title>
    <summary>No language model or domain workflow signal appears here.</summary>
    <author><name>Example Author</name></author>
    <category term="cs.LG" />
  </entry>
</feed>
"""

EMPTY_ATOM = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
</feed>
"""


def atom_with_categories(source_id: str, title: str, updated: str, categories: list[str]) -> str:
    category_tags = "\n".join(f'    <category term="{category}" />' for category in categories)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/{source_id}v1</id>
    <updated>{updated}</updated>
    <published>{updated}</published>
    <title>{title}</title>
    <summary>Representative category candidate for applied-domain candidate shortlist.</summary>
    <author><name>Example Author</name></author>
{category_tags}
  </entry>
</feed>
"""


class AppliedDomainsTest(unittest.TestCase):
    def test_fetch_applied_domain_candidates_keeps_raw_category_batch_for_shortlist(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("paper_radio.discovery.arxiv.fetch_text", return_value=SAMPLE_APPLIED_ATOM):
                paths = fetch_applied_domain_candidates(
                    root,
                    preset_name="bio_medicine",
                    max_results=20,
                    keep_results=10,
                    run_date="2026-05-20",
                    minimum_results=1,
                )

            candidates = json.loads(paths.json_path.read_text(encoding="utf-8"))
            markdown = paths.markdown_path.read_text(encoding="utf-8")

        self.assertEqual(paths.json_path.name, "arxiv_applied_bio_medicine.json")
        self.assertEqual([candidate["paper_id"] for candidate in candidates], ["arxiv-2605.11111"])
        self.assertEqual(candidates[0]["applied_domain"], "bio_medicine")
        self.assertEqual(candidates[0]["candidate_run_date"], "2026-05-20")
        self.assertEqual(candidates[0]["candidate_submitted_date"], "2026-05-19")
        self.assertIn("arxiv_applied_domain", candidates[0]["source_types"])
        self.assertEqual(candidates[0]["applied_domain_selection_policy"], "category_pull_for_candidate_shortlist")
        self.assertEqual(candidates[0]["source_query_domain_categories"], ["q-bio.QM", "q-bio.GN", "q-bio.NC"])
        self.assertIn("cs.CL", candidates[0]["source_query_ai_categories"])
        self.assertNotIn("applied_domain_score", candidates[0])
        self.assertNotIn("matched_required_terms", candidates[0])
        self.assertIn("Clinical RAG Agents", markdown)
        self.assertIn("Run date: 2026-05-20", markdown)
        self.assertIn("arXiv submitted-date window: 202605190000 TO 202605192359", markdown)
        self.assertIn("Applied selection policy", markdown)
        self.assertIn("Source domain categories", markdown)
        self.assertNotIn("Heuristic", markdown)

    def test_fetch_applied_domain_candidates_can_page_arxiv_requests(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fetched_urls: list[str] = []
            delays: list[float] = []

            def fake_fetch_text(url: str) -> str:
                fetched_urls.append(url)
                return SAMPLE_APPLIED_ATOM

            with patch("paper_radio.discovery.arxiv.fetch_text", side_effect=fake_fetch_text):
                paths = fetch_applied_domain_candidates(
                    root,
                    preset_name="bio_medicine",
                    max_results=40,
                    keep_results=10,
                    run_date="2026-05-20",
                    page_size=20,
                    page_delay_seconds=5.0,
                    sleep=delays.append,
                    minimum_results=1,
                )

            queries = [parse_qs(urlparse(url).query) for url in fetched_urls]
            candidates = json.loads(paths.json_path.read_text(encoding="utf-8"))

        self.assertEqual([query["start"] for query in queries], [["0"], ["20"]])
        self.assertEqual([query["max_results"] for query in queries], [["20"], ["20"]])
        expected_query = (
            "(cat:q-bio.QM OR cat:q-bio.GN OR cat:q-bio.NC) "
            "AND (cat:cs.LG OR cat:cs.CL OR cat:cs.AI OR cat:cs.CV OR cat:stat.ML) "
            "AND submittedDate:[202605190000 TO 202605192359]"
        )
        self.assertEqual(
            queries[0]["search_query"],
            [expected_query],
        )
        self.assertEqual(delays, [5.0])
        self.assertEqual([candidate["paper_id"] for candidate in candidates], ["arxiv-2605.11111"])

    def test_fetch_applied_domain_candidates_excludes_prior_episode_papers_before_keep_limit(self):
        duplicate_first_atom = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2605.11111v1</id>
    <updated>2026-05-21T00:00:00Z</updated>
    <published>2026-05-21T00:00:00Z</published>
    <title>Already Used Clinical Workflow Candidate</title>
    <summary>Representative category candidate for applied-domain candidate shortlist.</summary>
    <author><name>Example Author</name></author>
    <category term="q-bio.QM" />
    <category term="cs.CL" />
  </entry>
  <entry>
    <id>http://arxiv.org/abs/2605.33333v1</id>
    <updated>2026-05-20T00:00:00Z</updated>
    <published>2026-05-20T00:00:00Z</published>
    <title>Fresh Clinical Workflow Candidate</title>
    <summary>Representative category candidate for applied-domain candidate shortlist.</summary>
    <author><name>Example Author</name></author>
    <category term="q-bio.QM" />
    <category term="cs.CL" />
  </entry>
</feed>
"""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_dir = root / "episodes" / "2026-05-20" / "02_applied"
            episode_dir.mkdir(parents=True)
            (episode_dir / "manifest.json").write_text(
                json.dumps({"paper_ids": ["arxiv-2605.11111"]}),
                encoding="utf-8",
            )

            with patch("paper_radio.discovery.arxiv.fetch_text", return_value=duplicate_first_atom):
                paths = fetch_applied_domain_candidates(
                    root,
                    preset_name="bio_medicine",
                    max_results=2,
                    keep_results=1,
                    run_date="2026-05-21",
                    minimum_results=1,
                )

            candidates = json.loads(paths.json_path.read_text(encoding="utf-8"))

        self.assertEqual([candidate["paper_id"] for candidate in candidates], ["arxiv-2605.33333"])

    def test_fetch_applied_domain_portfolio_defaults_to_all_presets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fetched_urls: list[str] = []

            def fake_fetch_text(url: str) -> str:
                fetched_urls.append(url)
                return SAMPLE_APPLIED_ATOM

            with patch("paper_radio.discovery.arxiv.fetch_text", side_effect=fake_fetch_text):
                paths = fetch_applied_domain_portfolio_candidates(
                    root,
                    preset_names=None,
                    max_results=1,
                    keep_results=10,
                    run_date="2026-05-20",
                    minimum_results=1,
                )

            candidates = json.loads(paths.json_path.read_text(encoding="utf-8"))

        self.assertEqual(paths.json_path.name, "arxiv_applied_domain.json")
        self.assertEqual(len(fetched_urls), len(DEFAULT_APPLIED_DOMAIN_PRESETS) * 2)
        self.assertEqual([candidate["paper_id"] for candidate in candidates], ["arxiv-2605.11111"])
        self.assertEqual(candidates[0]["applied_domain_presets"], ["bio_medicine", "scientific_discovery"])
        self.assertNotIn("applied_domain_score_by_preset", candidates[0])

    def test_fetch_applied_domain_portfolio_keeps_candidates_per_preset_for_shortlist(self):
        atoms = [
            atom_with_categories(
                "2605.30001",
                "Clinical Workflow Candidate",
                "2026-05-20T00:00:00Z",
                ["q-bio.QM", "cs.CL"],
            ),
            EMPTY_ATOM,
            atom_with_categories(
                "2605.30002",
                "Materials Workflow Candidate",
                "2026-05-20T00:00:00Z",
                ["cond-mat.mtrl-sci", "cs.LG"],
            ),
            EMPTY_ATOM,
            atom_with_categories(
                "2605.30003",
                "Finance Workflow Candidate",
                "2026-05-20T00:00:00Z",
                ["q-fin.CP", "cs.AI"],
            ),
            EMPTY_ATOM,
            atom_with_categories(
                "2605.30004",
                "Scientific Discovery Candidate",
                "2026-05-20T00:00:00Z",
                ["astro-ph.CO", "cs.IR"],
            ),
            EMPTY_ATOM,
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("paper_radio.discovery.arxiv.fetch_text", side_effect=atoms):
                paths = fetch_applied_domain_portfolio_candidates(
                    root,
                    preset_names=None,
                    max_results=10,
                    keep_results=1,
                    run_date="2026-05-20",
                    minimum_results=4,
                )

            candidates = json.loads(paths.json_path.read_text(encoding="utf-8"))

        self.assertEqual(len(candidates), len(DEFAULT_APPLIED_DOMAIN_PRESETS))
        self.assertCountEqual(
            [candidate["paper_id"] for candidate in candidates],
            ["arxiv-2605.30001", "arxiv-2605.30002", "arxiv-2605.30003", "arxiv-2605.30004"],
        )

    def test_fetch_applied_domain_portfolio_falls_back_to_older_submitted_dates_until_minimum_is_met(self):
        atoms = [
            EMPTY_ATOM,
            atom_with_categories(
                "2605.23001",
                "Clinical Workflow Candidate",
                "2026-05-23T00:00:00Z",
                ["q-bio.QM", "cs.CL"],
            ),
            EMPTY_ATOM,
            atom_with_categories(
                "2605.22001",
                "Older Clinical Workflow Candidate",
                "2026-05-22T00:00:00Z",
                ["q-bio.QM", "cs.CL"],
            ),
            EMPTY_ATOM,
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fetched_urls: list[str] = []

            def fake_fetch_text(url: str) -> str:
                fetched_urls.append(url)
                return atoms.pop(0)

            with patch("paper_radio.discovery.arxiv.fetch_text", side_effect=fake_fetch_text):
                paths = fetch_applied_domain_portfolio_candidates(
                    root,
                    preset_names=("bio_medicine",),
                    max_results=10,
                    keep_results=1,
                    run_date="2026-05-25",
                    minimum_results=2,
                )

            queries = [parse_qs(urlparse(url).query)["search_query"][0] for url in fetched_urls]
            candidates = json.loads(paths.json_path.read_text(encoding="utf-8"))
            markdown = paths.markdown_path.read_text(encoding="utf-8")

        self.assertTrue(any("submittedDate:[202605240000 TO 202605242359]" in query for query in queries))
        self.assertTrue(any("submittedDate:[202605230000 TO 202605232359]" in query for query in queries))
        self.assertTrue(any("submittedDate:[202605220000 TO 202605222359]" in query for query in queries))
        self.assertEqual([candidate["paper_id"] for candidate in candidates], ["arxiv-2605.23001", "arxiv-2605.22001"])
        self.assertIn("arXiv submitted-date window: 202605240000 TO 202605242359", markdown)
        self.assertIn("arXiv submitted-date window: 202605230000 TO 202605232359", markdown)
        self.assertIn("arXiv submitted-date window: 202605220000 TO 202605222359", markdown)


if __name__ == "__main__":
    unittest.main()
