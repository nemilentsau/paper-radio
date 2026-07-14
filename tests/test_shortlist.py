import json
import tempfile
import unittest
from pathlib import Path

from paper_radio.agents.contracts import manifest_path_for_kind
from paper_radio.core.io import load_jsonl
from paper_radio.discovery.shortlist import write_candidate_shortlist_job_manifest


class CandidateShortlistPlanningTest(unittest.TestCase):
    def test_explicit_identity_date_overrides_candidate_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = root / "data/candidates/2026-07-12/arxiv.json"
            candidate_path.parent.mkdir(parents=True)
            candidate_path.write_text(json.dumps([]), encoding="utf-8")

            plan = write_candidate_shortlist_job_manifest(
                root,
                candidate_path,
                identity_date="2026-07-10",
            )

            self.assertEqual(plan.job_id, "candidate-shortlist-2026-07-10-arxiv")
            self.assertEqual(
                plan.output_path,
                "data/triage/shortlists/2026-07-10/arxiv.json",
            )
            row = load_jsonl(manifest_path_for_kind(root, "candidate_shortlist"))[0]
            self.assertEqual(row["candidate_path"], "data/candidates/2026-07-12/arxiv.json")
            self.assertEqual(row["output_path"], plan.output_path)

    def test_omitted_identity_date_preserves_candidate_directory_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = root / "data/candidates/2026-07-12/arxiv.json"
            candidate_path.parent.mkdir(parents=True)
            candidate_path.write_text(json.dumps([]), encoding="utf-8")

            plan = write_candidate_shortlist_job_manifest(root, candidate_path)

            self.assertEqual(plan.job_id, "candidate-shortlist-2026-07-12-arxiv")
            self.assertEqual(
                plan.output_path,
                "data/triage/shortlists/2026-07-12/arxiv.json",
            )


if __name__ == "__main__":
    unittest.main()
