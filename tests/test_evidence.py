import tempfile
import unittest
from pathlib import Path

from paper_radio.records.evidence import evidence_path, load_evidence_record, write_evidence_record


class EvidenceRecordTest(unittest.TestCase):
    def test_round_trip_and_deterministic_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            record = {"run_date": "2026-07-09", "source": "arxiv", "candidates": [{"paper_id": "arxiv-1"}]}

            path = write_evidence_record(root, "2026-07-09", "arxiv", record)
            first_bytes = path.read_bytes()
            write_evidence_record(root, "2026-07-09", "arxiv", record)

            self.assertEqual(path, evidence_path(root, "2026-07-09", "arxiv"))
            self.assertEqual(path.read_bytes(), first_bytes)
            self.assertEqual(load_evidence_record(root, "2026-07-09", "arxiv"), record)

    def test_load_missing_record_returns_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(load_evidence_record(Path(tmp), "2026-07-09", "arxiv"))

    def test_load_non_object_record_returns_none(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = evidence_path(root, "2026-07-09", "arxiv")
            path.parent.mkdir(parents=True)
            path.write_text("[]\n", encoding="utf-8")

            self.assertIsNone(load_evidence_record(root, "2026-07-09", "arxiv"))


if __name__ == "__main__":
    unittest.main()
