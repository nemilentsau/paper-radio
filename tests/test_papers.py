import json
import tempfile
import unittest
from pathlib import Path

from paper_radio.records.papers import (
    PaperRecord,
    load_paper_record,
    normalize_arxiv_paper_id,
    paper_json_path,
    paper_markdown_path,
    write_paper_record,
)


class PaperRecordTest(unittest.TestCase):
    def test_paper_artifact_helpers_reject_unsafe_ids_before_filesystem_access(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            root.mkdir()
            escaped = Path(tmp) / "escaped-paper.json"
            for operation in (
                lambda: paper_json_path(root, "../../../escaped-paper"),
                lambda: paper_markdown_path(root, "../../../escaped-paper"),
                lambda: load_paper_record(root, "../../../escaped-paper"),
            ):
                with self.subTest(operation=operation), self.assertRaisesRegex(ValueError, "paper_id"):
                    operation()
            self.assertFalse(escaped.exists())

    def test_write_paper_record_rejects_unsafe_id_before_creating_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            root.mkdir()
            paper = PaperRecord.from_dict(
                {
                    **PaperRecord(
                        paper_id="paper-safe",
                        source="arxiv",
                        source_id="safe",
                        title="Safe",
                        authors=("Ada",),
                        abstract="Abstract",
                        published_at="2026-07-11",
                        updated_at="2026-07-11",
                        categories=("cs.AI",),
                        pdf_url="https://example.test/p.pdf",
                        abs_url="https://example.test/p",
                        source_types=("arxiv",),
                        status="candidate",
                    ).to_dict(),
                    "paper_id": "../../../escaped-paper",
                }
            )

            with self.assertRaisesRegex(ValueError, "paper_id"):
                write_paper_record(root, paper)

            self.assertFalse((root / "data").exists())
            self.assertFalse((Path(tmp) / "escaped-paper.json").exists())

    def test_normalize_arxiv_paper_id_removes_version_and_uses_repo_safe_id(self):
        self.assertEqual(normalize_arxiv_paper_id("2604.01694v2"), "arxiv-2604.01694")
        self.assertEqual(normalize_arxiv_paper_id("cs/0607105v1"), "arxiv-cs-0607105")

    def test_write_paper_record_writes_json_and_markdown_inputs_for_review_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paper = PaperRecord(
                paper_id="arxiv-2604.01694",
                source="arxiv",
                source_id="2604.01694",
                title="MiCA Learns More Knowledge Than LoRA and Full Fine-Tuning",
                authors=("Sten Rüdiger", "Sebastian Raschka"),
                author_affiliations=("Research Institute for Machine Learning",),
                abstract="A compact PEFT method is evaluated on knowledge injection tasks.",
                published_at="2026-04-03T00:00:00Z",
                updated_at="2026-04-04T00:00:00Z",
                categories=("cs.LG",),
                pdf_url="https://arxiv.org/pdf/2604.01694",
                abs_url="https://arxiv.org/abs/2604.01694",
                source_types=("arxiv",),
                status="ingested",
                trusted_orgs=("Research Institute for Machine Learning",),
                research_score_estimate=7.2,
                podcast_score_estimate=8.4,
            )

            paths = write_paper_record(root, paper)

            self.assertEqual(paths.json_path, root / "data" / "papers" / "arxiv-2604.01694.json")
            self.assertEqual(paths.markdown_path, root / "data" / "papers" / "arxiv-2604.01694.md")
            data = json.loads(paths.json_path.read_text(encoding="utf-8"))
            markdown = paths.markdown_path.read_text(encoding="utf-8")
            self.assertEqual(data["paper_id"], "arxiv-2604.01694")
            self.assertEqual(data["authors"], ["Sten Rüdiger", "Sebastian Raschka"])
            self.assertEqual(data["author_affiliations"], ["Research Institute for Machine Learning"])
            self.assertEqual(data["trusted_orgs"], ["Research Institute for Machine Learning"])
            self.assertNotIn("triage_decision", data)
            self.assertNotIn("triage_rationale", data)
            self.assertEqual(data["research_score_estimate"], 7.2)
            self.assertEqual(data["podcast_score_estimate"], 8.4)
            self.assertIn("# MiCA Learns More Knowledge Than LoRA and Full Fine-Tuning", markdown)
            self.assertIn("Research Institute for Machine Learning", markdown)
            self.assertIn("## Abstract", markdown)
            self.assertIn("https://arxiv.org/abs/2604.01694", markdown)

    def test_paper_record_defaults_optional_affiliation_and_signal_fields(self):
        paper = PaperRecord.from_dict(
            {
                "paper_id": "arxiv-2604.01694",
                "source": "arxiv",
                "source_id": "2604.01694",
                "title": "MiCA Learns More Knowledge Than LoRA and Full Fine-Tuning",
                "authors": ["Sten Rüdiger"],
                "abstract": "A compact PEFT method is evaluated on knowledge injection tasks.",
                "published_at": "2026-04-03T00:00:00Z",
                "updated_at": "2026-04-04T00:00:00Z",
                "categories": ["cs.LG"],
                "pdf_url": "https://arxiv.org/pdf/2604.01694",
                "abs_url": "https://arxiv.org/abs/2604.01694",
                "source_types": ["arxiv"],
                "status": "candidate",
            }
        )

        self.assertEqual(paper.author_affiliations, ())
        self.assertEqual(paper.trusted_orgs, ())
        self.assertIsNone(paper.research_score_estimate)
        self.assertIsNone(paper.podcast_score_estimate)
        self.assertEqual(paper.comment, "")
        self.assertEqual(paper.affiliation_source, "")
        self.assertEqual(paper.email_domains, ())
        self.assertEqual(paper.venue_acceptance, "")
        self.assertEqual(paper.hf_daily_date, "")
        self.assertIsNone(paper.hf_daily_upvotes)
        self.assertIsNone(paper.hf_github_stars)

    def test_enrichment_fields_round_trip_through_dict(self):
        paper = PaperRecord.from_dict(
            {
                "paper_id": "arxiv-2607.00002",
                "source": "arxiv",
                "source_id": "2607.00002",
                "title": "Enriched",
                "authors": ["Ada Lovelace"],
                "abstract": "Abstract.",
                "published_at": "2026-07-01T00:00:00Z",
                "updated_at": "2026-07-01T00:00:00Z",
                "categories": ["cs.LG"],
                "pdf_url": "https://arxiv.org/pdf/2607.00002",
                "abs_url": "https://arxiv.org/abs/2607.00002",
                "source_types": ["arxiv_recent"],
                "status": "candidate",
                "comment": "Accepted at ICML 2026",
                "affiliation_source": "html",
                "email_domains": ["google.com"],
                "venue_acceptance": "ICML 2026",
                "hf_daily_date": "2026-07-08",
                "hf_daily_upvotes": 79,
                "hf_github_stars": 1200,
            }
        )

        round_tripped = PaperRecord.from_dict(paper.to_dict())

        self.assertEqual(round_tripped, paper)
        self.assertEqual(round_tripped.email_domains, ("google.com",))


if __name__ == "__main__":
    unittest.main()
