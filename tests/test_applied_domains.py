import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

from paper_radio.discovery.applied_domains import (
    APPLIED_DOMAIN_PRESETS,
    DEFAULT_APPLIED_DOMAIN_PRESETS,
    fetch_applied_domain_candidates,
    fetch_applied_domain_portfolio_candidates,
    rank_applied_domain_candidates,
    score_applied_domain_candidate,
)
from paper_radio.records.papers import PaperRecord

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


def make_paper(title: str, abstract: str) -> PaperRecord:
    return PaperRecord(
        paper_id="arxiv-2605.11111",
        source="arxiv",
        source_id="2605.11111",
        title=title,
        authors=("Example Author",),
        abstract=abstract,
        published_at="2026-05-19T00:00:00Z",
        updated_at="2026-05-20T00:00:00Z",
        categories=("cs.CL",),
        pdf_url="https://arxiv.org/pdf/2605.11111",
        abs_url="https://arxiv.org/abs/2605.11111",
        source_types=("arxiv_applied_domain",),
        status="candidate",
    )


class AppliedDomainsTest(unittest.TestCase):
    def test_score_applied_domain_candidate_records_keywords_and_workflow_terms(self):
        preset = APPLIED_DOMAIN_PRESETS["bio_medicine"]
        paper = make_paper(
            "Clinical RAG Agents for Radiology Evidence Workflows",
            "A large language model extracts evidence from EHR notes for expert decision support.",
        )

        metadata = score_applied_domain_candidate(paper, preset)

        self.assertEqual(metadata["applied_domain"], "bio_medicine")
        self.assertGreaterEqual(metadata["applied_domain_score"], 6)
        self.assertIn("clinical", metadata["matched_applied_keywords"])
        self.assertIn("evidence", metadata["matched_workflow_terms"])
        self.assertIn("clinical", metadata["matched_required_terms"])
        self.assertIn("large language model", metadata["matched_model_terms"])
        self.assertEqual(metadata["application_signal"], "workflow_terms_present")

    def test_rank_applied_domain_candidates_filters_weak_and_generic_domain_vocab(self):
        preset = APPLIED_DOMAIN_PRESETS["bio_medicine"]
        strong = make_paper(
            "Clinical RAG Agents for Radiology Evidence Workflows",
            "A large language model retrieval workflow extracts medical evidence for expert review.",
        )
        weak = make_paper("A Generic Benchmark", "A baseline model is tested on unrelated tasks.")
        generic_rag = make_paper(
            "BalanceRAG for Calibrated Retrieval",
            "Large language models can enhance factuality through RAG and retrieval.",
        )
        non_llm_medical = make_paper(
            "Cardiac Fat Segmentation With Classical Imaging",
            "A clinical medical segmentation model estimates cardiac risk from computed tomography.",
        )

        ranked = rank_applied_domain_candidates([weak, generic_rag, non_llm_medical, strong], preset, min_score=2)

        self.assertEqual([paper.paper_id for paper, _metadata in ranked], ["arxiv-2605.11111"])

    def test_fetch_applied_domain_candidates_writes_filtered_metadata_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("paper_radio.discovery.applied_domains.fetch_text", return_value=SAMPLE_APPLIED_ATOM):
                paths = fetch_applied_domain_candidates(
                    root,
                    preset_name="bio_medicine",
                    max_results=20,
                    keep_results=10,
                    min_score=2,
                    run_date="2026-05-20",
                )

            candidates = json.loads(paths.json_path.read_text(encoding="utf-8"))
            markdown = paths.markdown_path.read_text(encoding="utf-8")

        self.assertEqual(paths.json_path.name, "arxiv_applied_bio_medicine.json")
        self.assertEqual([candidate["paper_id"] for candidate in candidates], ["arxiv-2605.11111"])
        self.assertEqual(candidates[0]["applied_domain"], "bio_medicine")
        self.assertIn("arxiv_applied_domain", candidates[0]["source_types"])
        self.assertIn("Clinical RAG Agents", markdown)
        self.assertIn("Applied-domain score", markdown)

    def test_fetch_applied_domain_candidates_can_page_arxiv_requests(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fetched_urls: list[str] = []
            delays: list[float] = []

            def fake_fetch_text(url: str) -> str:
                fetched_urls.append(url)
                return SAMPLE_APPLIED_ATOM

            with patch("paper_radio.discovery.applied_domains.fetch_text", side_effect=fake_fetch_text):
                paths = fetch_applied_domain_candidates(
                    root,
                    preset_name="bio_medicine",
                    max_results=40,
                    keep_results=10,
                    min_score=2,
                    run_date="2026-05-20",
                    page_size=20,
                    page_delay_seconds=5.0,
                    sleep=delays.append,
                )

            queries = [parse_qs(urlparse(url).query) for url in fetched_urls]
            candidates = json.loads(paths.json_path.read_text(encoding="utf-8"))

        self.assertEqual([query["start"] for query in queries], [["0"], ["20"]])
        self.assertEqual([query["max_results"] for query in queries], [["20"], ["20"]])
        self.assertEqual(delays, [5.0])
        self.assertEqual([candidate["paper_id"] for candidate in candidates], ["arxiv-2605.11111"])

    def test_fetch_applied_domain_portfolio_defaults_to_all_presets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fetched_urls: list[str] = []

            def fake_fetch_text(url: str) -> str:
                fetched_urls.append(url)
                return SAMPLE_APPLIED_ATOM

            with patch("paper_radio.discovery.applied_domains.fetch_text", side_effect=fake_fetch_text):
                paths = fetch_applied_domain_portfolio_candidates(
                    root,
                    preset_names=None,
                    max_results=1,
                    keep_results=10,
                    min_score=2,
                    run_date="2026-05-20",
                )

            candidates = json.loads(paths.json_path.read_text(encoding="utf-8"))

        self.assertEqual(paths.json_path.name, "arxiv_applied_domain.json")
        self.assertEqual(len(fetched_urls), len(DEFAULT_APPLIED_DOMAIN_PRESETS))
        self.assertEqual([candidate["paper_id"] for candidate in candidates], ["arxiv-2605.11111"])


if __name__ == "__main__":
    unittest.main()
