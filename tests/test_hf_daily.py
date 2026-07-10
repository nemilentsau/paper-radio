import json
import tempfile
import unittest
from pathlib import Path

from paper_radio.discovery.hf_daily import fetch_hf_daily, hf_daily_snapshot_path

PAYLOAD = [
    {
        "title": "Entry",
        "paper": {"id": "2607.06559v2", "upvotes": 79, "githubRepo": "org/repo", "githubStars": 1200},
    },
    {"paper": {"id": "2607.06560", "upvotes": True, "githubStars": "1200"}},
    {"not_a_paper": True},
    "garbage",
]


class HFDailyTest(unittest.TestCase):
    def test_fetch_parses_entries_and_strips_versions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            entries = fetch_hf_daily(root, "2026-07-08", fetch_json=lambda url: PAYLOAD)

            self.assertEqual(entries["2607.06559"].upvotes, 79)
            self.assertEqual(entries["2607.06559"].github_repo, "org/repo")
            self.assertEqual(entries["2607.06559"].github_stars, 1200)
            self.assertIsNone(entries["2607.06560"].upvotes)
            self.assertIsNone(entries["2607.06560"].github_stars)
            self.assertEqual(set(entries), {"2607.06559", "2607.06560"})

    def test_fetch_writes_snapshot_and_never_refetches_cached_date(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fetch_hf_daily(root, "2026-07-08", fetch_json=lambda url: PAYLOAD)
            snapshot_path = hf_daily_snapshot_path(root, "2026-07-08")
            self.assertTrue(snapshot_path.exists())

            def explode(url: str) -> object:
                raise AssertionError("cached date must not be refetched")

            entries = fetch_hf_daily(root, "2026-07-08", fetch_json=explode)

            self.assertIn("2607.06559", entries)

    def test_non_list_payload_yields_empty_mapping(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            entries = fetch_hf_daily(root, "2026-07-08", fetch_json=lambda url: {"error": "nope"})

            self.assertEqual(entries, {})

    def test_corrupt_cached_snapshot_yields_empty_mapping(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            snapshot_path = hf_daily_snapshot_path(root, "2026-07-08")
            snapshot_path.parent.mkdir(parents=True)
            snapshot_path.write_text(json.dumps({"weird": "shape"}), encoding="utf-8")

            entries = fetch_hf_daily(root, "2026-07-08", fetch_json=lambda url: PAYLOAD)

            self.assertEqual(entries, {})


if __name__ == "__main__":
    unittest.main()
