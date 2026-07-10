import json
import tempfile
import unittest
from pathlib import Path

from paper_radio.discovery.hf_daily import HFDailyEntry
from paper_radio.triage.report import (
    LOW_RESEARCH_SCORE,
    build_triage_report,
    render_triage_report_markdown,
    write_triage_report,
)


def _write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value), encoding="utf-8")


def _candidate(source_id: str, **overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "paper_id": f"arxiv-{source_id}",
        "source_id": source_id,
        "title": f"Paper {source_id}",
        "trusted_orgs": [],
        "venue_acceptance": "",
        "affiliation_source": "html",
        "candidate_submitted_date": "2026-07-08",
    }
    base.update(overrides)
    return base


def _seed_day(root: Path, run_date: str) -> None:
    _write_json(
        root / "data" / "candidates" / run_date / "arxiv.json",
        [
            _candidate("2607.1", trusted_orgs=["Google (DeepMind / Research)"]),
            _candidate("2607.2", venue_acceptance="ICML 2026"),
            _candidate("2607.3", affiliation_source=""),
        ],
    )
    _write_json(
        root / "data" / "triage" / "evidence" / run_date / "arxiv.json",
        {"run_date": run_date, "source": "arxiv", "candidates": []},
    )
    _write_json(
        root / "data" / "triage" / "shortlists" / run_date / "arxiv.json",
        {"selected_papers": [{"paper_id": "arxiv-2607.2"}, {"paper_id": "arxiv-2607.3"}]},
    )
    _write_json(
        root / "data" / "reviews" / "arxiv-2607.2.json",
        {"paper_id": "arxiv-2607.2", "research_score": 8.0, "podcast_score": 7.0, "verdict": "Solid"},
    )
    _write_json(
        root / "data" / "reviews" / "arxiv-2607.3.json",
        {"paper_id": "arxiv-2607.3", "research_score": 3.0, "podcast_score": 6.0, "verdict": "weak"},
    )
    for snapshot_date in ("2026-07-08", "2026-07-09", "2026-07-10", "2026-07-11"):
        payload = [{"paper": {"id": "2607.1", "upvotes": 10}}] if snapshot_date == "2026-07-09" else []
        _write_json(root / "data" / "triage" / "hf_daily" / f"{snapshot_date}.json", payload)


class TriageReportTest(unittest.TestCase):
    def test_recall_counts_missed_lists_and_enrichment_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_day(root, "2026-07-09")

            report = build_triage_report(root, "2026-07-09", "2026-07-09")

            day = report["days"][0]
            self.assertEqual(day["candidates"], 3)
            self.assertEqual(day["enriched_by_source"], {"html": 2, "none": 1})
            self.assertEqual(day["recall"]["trusted_org"]["total"], 1)
            self.assertEqual(day["recall"]["trusted_org"]["shortlisted"], 0)
            self.assertEqual(
                day["recall"]["trusted_org"]["missed"][0],
                {
                    "paper_id": "arxiv-2607.1",
                    "title": "Paper 2607.1",
                    "signals": ["trusted_org:Google (DeepMind / Research)"],
                },
            )
            self.assertEqual(day["recall"]["venue_accepted"]["shortlisted"], 1)
            self.assertEqual(day["recall"]["venue_accepted"]["missed"], [])
            self.assertEqual(day["recall"]["hf_daily"]["total"], 1)
            self.assertEqual(day["recall"]["hf_daily"]["shortlisted"], 0)
            self.assertEqual(day["recall"]["hf_daily"]["missed"][0]["signals"], ["hf_daily:2026-07-09"])

    def test_precision_aggregates_reviews_of_shortlisted_papers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_day(root, "2026-07-09")

            report = build_triage_report(root, "2026-07-09", "2026-07-09")

            precision = report["precision"]
            self.assertEqual(precision["reviewed"], 2)
            self.assertEqual(precision["research_scores"], [8.0, 3.0])
            self.assertEqual(precision["podcast_scores"], [7.0, 6.0])
            self.assertEqual(precision["low_research_reviews"], 1)
            self.assertEqual(precision["verdicts"], {"solid": 1, "weak": 1})
            self.assertLess(3.0, LOW_RESEARCH_SCORE)

    def test_date_range_is_inclusive_and_dates_without_candidates_are_gaps(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_day(root, "2026-07-09")

            report = build_triage_report(root, "2026-07-08", "2026-07-10")

            self.assertEqual(report["gap_dates"], ["2026-07-08", "2026-07-10"])
            self.assertEqual([day["run_date"] for day in report["days"]], ["2026-07-09"])

    def test_reverse_date_range_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "until must not be before since"):
                build_triage_report(Path(tmp), "2026-07-10", "2026-07-09")

    def test_missing_evidence_is_reported_as_gap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_day(root, "2026-07-09")
            (root / "data" / "triage" / "evidence" / "2026-07-09" / "arxiv.json").unlink()

            report = build_triage_report(root, "2026-07-09", "2026-07-09")

            self.assertIn("no evidence record", report["days"][0]["gaps"])

    def test_missing_shortlist_is_gap_without_grading_missed_papers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_day(root, "2026-07-09")
            (root / "data" / "triage" / "shortlists" / "2026-07-09" / "arxiv.json").unlink()

            report = build_triage_report(root, "2026-07-09", "2026-07-09")

            day = report["days"][0]
            self.assertIn("no shortlist", day["gaps"])
            self.assertEqual(day["shortlisted"], 0)
            self.assertEqual(day["recall"]["trusted_org"]["total"], 1)
            self.assertEqual(day["recall"]["trusted_org"]["missed"], [])

    def test_any_hf_fetch_failure_is_a_gap_and_zeroes_hf_recall(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_day(root, "2026-07-09")

            def partially_broken(root_arg: Path, snapshot_date: str) -> dict[str, HFDailyEntry]:
                self.assertEqual(root_arg, root)
                if snapshot_date == "2026-07-10":
                    raise OSError("down")
                if snapshot_date == "2026-07-09":
                    return {
                        "2607.1": HFDailyEntry(
                            arxiv_source_id="2607.1",
                            upvotes=10,
                            github_repo="",
                            github_stars=None,
                        )
                    }
                return {}

            report = build_triage_report(
                root,
                "2026-07-09",
                "2026-07-09",
                fetch_hf=partially_broken,
            )

            day = report["days"][0]
            self.assertIn("hf fetch failed", day["gaps"])
            self.assertEqual(day["recall"]["hf_daily"], {"total": 0, "shortlisted": 0, "missed": []})

    def test_hf_recall_uses_submitted_date_through_three_day_lookahead(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_day(root, "2026-07-09")
            calls: list[str] = []

            def delayed_match(root_arg: Path, snapshot_date: str) -> dict[str, HFDailyEntry]:
                self.assertEqual(root_arg, root)
                calls.append(snapshot_date)
                if snapshot_date != "2026-07-11":
                    return {}
                return {
                    "2607.1": HFDailyEntry(
                        arxiv_source_id="2607.1",
                        upvotes=4,
                        github_repo="",
                        github_stars=None,
                    )
                }

            report = build_triage_report(root, "2026-07-09", "2026-07-09", fetch_hf=delayed_match)

            self.assertEqual(calls, ["2026-07-08", "2026-07-09", "2026-07-10", "2026-07-11"])
            missed = report["days"][0]["recall"]["hf_daily"]["missed"]
            self.assertEqual(missed[0]["signals"], ["hf_daily:2026-07-11"])

    def test_report_markdown_is_deterministic_and_written_to_reports_dir(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _seed_day(root, "2026-07-09")
            report = build_triage_report(root, "2026-07-09", "2026-07-09")

            path = write_triage_report(root, report)
            first = path.read_text(encoding="utf-8")
            second = render_triage_report_markdown(report)
            write_triage_report(root, report)

            self.assertEqual(
                path,
                root / "data" / "triage" / "reports" / "2026-07-09__2026-07-09__arxiv.md",
            )
            self.assertEqual(first, second)
            self.assertEqual(path.read_text(encoding="utf-8"), first)
            self.assertIn("trusted_org", first)


if __name__ == "__main__":
    unittest.main()
