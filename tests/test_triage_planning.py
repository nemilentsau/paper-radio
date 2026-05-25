import json
import tempfile
import unittest
from pathlib import Path
from typing import Any

from paper_radio.triage.planning import write_triage_job_manifest
from paper_radio.triage.shortlist import write_candidate_shortlist_job_manifest


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


class TriagePlanningTest(unittest.TestCase):
    def write_candidate_file(self, root: Path) -> Path:
        candidate_path = root / "data" / "candidates" / "2026-05-12" / "arxiv.json"
        candidate_path.parent.mkdir(parents=True)
        candidate_path.write_text(
            json.dumps(
                [
                    {
                        "paper_id": "arxiv-2604.01694",
                        "title": "MiCA Learns More Knowledge Than LoRA and Full Fine-Tuning",
                        "abstract": "A compact PEFT method is evaluated on knowledge injection tasks.",
                    }
                ]
            ),
            encoding="utf-8",
        )
        return candidate_path

    def test_write_triage_job_manifest_creates_idempotent_jobs_from_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = self.write_candidate_file(root)

            result = write_triage_job_manifest(root, candidate_path)
            write_triage_job_manifest(root, candidate_path)

            jobs = read_jsonl(root / "agent_jobs" / "manifests" / "triage.jsonl")
            self.assertEqual(result.job_ids, ["triage-arxiv-2604.01694"])
            self.assertEqual(
                result.output_paths,
                {"triage-arxiv-2604.01694": "data/triage/arxiv-2604.01694.json"},
            )
            self.assertEqual(len(jobs), 1)
            self.assertEqual(jobs[0]["kind"], "triage")
            self.assertEqual(jobs[0]["paper_id"], "arxiv-2604.01694")
            self.assertEqual(jobs[0]["candidate"]["title"], "MiCA Learns More Knowledge Than LoRA and Full Fine-Tuning")
            self.assertEqual(
                jobs[0]["candidate"]["abstract"],
                "A compact PEFT method is evaluated on knowledge injection tasks.",
            )
            self.assertEqual(jobs[0]["input_paths"], ["data/candidates/2026-05-12/arxiv.json"])
            self.assertEqual(jobs[0]["output_path"], "data/triage/arxiv-2604.01694.json")
            self.assertNotIn("schema_path", jobs[0])

    def test_write_triage_job_manifest_can_limit_jobs_to_shortlisted_papers(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = root / "data" / "candidates" / "2026-05-12" / "arxiv.json"
            candidate_path.parent.mkdir(parents=True)
            candidate_path.write_text(
                json.dumps(
                    [
                        {"paper_id": "arxiv-2604.00001", "title": "First"},
                        {"paper_id": "arxiv-2604.00002", "title": "Second"},
                        {"paper_id": "arxiv-2604.00003", "title": "Third"},
                    ]
                ),
                encoding="utf-8",
            )

            result = write_triage_job_manifest(
                root,
                candidate_path,
                paper_ids=["arxiv-2604.00003", "arxiv-2604.00001"],
            )

            jobs = read_jsonl(root / "agent_jobs" / "manifests" / "triage.jsonl")

        self.assertEqual(result.job_ids, ["triage-arxiv-2604.00001", "triage-arxiv-2604.00003"])
        self.assertEqual([job["paper_id"] for job in jobs], ["arxiv-2604.00001", "arxiv-2604.00003"])

    def test_write_triage_job_manifest_rejects_shortlist_ids_missing_from_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = self.write_candidate_file(root)

            with self.assertRaisesRegex(ValueError, "missing"):
                write_triage_job_manifest(root, candidate_path, paper_ids=["arxiv-missing"])

    def test_write_candidate_shortlist_job_manifest_creates_one_batch_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = self.write_candidate_file(root)

            result = write_candidate_shortlist_job_manifest(root, candidate_path, max_selected=10)
            write_candidate_shortlist_job_manifest(root, candidate_path, max_selected=10)

            jobs = read_jsonl(root / "agent_jobs" / "manifests" / "candidate-shortlists.jsonl")

        self.assertEqual(result.job_id, "candidate-shortlist-2026-05-12-arxiv")
        self.assertEqual(result.output_path, "data/triage/shortlists/2026-05-12/arxiv.json")
        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["kind"], "candidate_shortlist")
        self.assertEqual(jobs[0]["candidate_path"], "data/candidates/2026-05-12/arxiv.json")
        self.assertEqual(jobs[0]["output_path"], "data/triage/shortlists/2026-05-12/arxiv.json")
        self.assertEqual(jobs[0]["max_selected"], 10)
        self.assertEqual(jobs[0]["candidate_count"], 1)
        self.assertIn("data/series/episode_angles.jsonl", jobs[0]["input_paths"])
        self.assertNotIn("schema_path", jobs[0])

    def test_write_candidate_shortlist_job_manifest_rejects_limits_outside_schema_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = self.write_candidate_file(root)

            with self.assertRaisesRegex(ValueError, "max_selected"):
                write_candidate_shortlist_job_manifest(root, candidate_path, max_selected=11)


if __name__ == "__main__":
    unittest.main()
