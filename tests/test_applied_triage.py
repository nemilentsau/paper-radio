import json
import tempfile
import unittest
from pathlib import Path

from paper_radio.agents.contracts import manifest_path_for_kind
from paper_radio.core.io import load_jsonl
from paper_radio.discovery.applied_assessment import (
    APPLIED_ASSESSMENT_BATCH_SIZE,
    candidate_domain_lanes,
    write_applied_assessment_job_manifests,
)
from paper_radio.prompts import build_job_prompt
from paper_radio.prompts.applied_triage import build_applied_candidate_assessment_prompt


class AppliedAssessmentPlanningTest(unittest.TestCase):
    def _write_candidates(self, root: Path, candidates: object) -> Path:
        path = root / "data" / "candidates" / "2026-07-11" / "arxiv_applied_domain.json"
        path.parent.mkdir(parents=True)
        path.write_text(json.dumps(candidates), encoding="utf-8")
        return path

    @staticmethod
    def _candidate(paper_id: str, lanes: list[str]) -> dict[str, object]:
        return {
            "paper_id": paper_id,
            "title": f"Title for {paper_id}",
            "abstract": f"Abstract for {paper_id}",
            "candidate_queries": lanes,
        }

    def test_default_batch_size_splits_41_same_lane_candidates_without_loss(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = self._write_candidates(
                root,
                [self._candidate(f"paper-{index:03d}", ["bio_medicine"]) for index in range(41)],
            )

            plans = write_applied_assessment_job_manifests(
                root,
                candidate_path,
                run_date="2026-07-11",
            )
            repeated_plans = write_applied_assessment_job_manifests(
                root,
                candidate_path,
                run_date="2026-07-11",
            )

            self.assertEqual(APPLIED_ASSESSMENT_BATCH_SIZE, 40)
            self.assertEqual([len(plan.paper_ids) for plan in plans], [40, 1])
            self.assertEqual(len({paper_id for plan in plans for paper_id in plan.paper_ids}), 41)
            self.assertEqual(
                [plan.output_path for plan in plans],
                [
                    "data/triage/applied-assessments/2026-07-11/arxiv_applied_domain/bio_medicine-0001.json",
                    "data/triage/applied-assessments/2026-07-11/arxiv_applied_domain/bio_medicine-0002.json",
                ],
            )
            rows = load_jsonl(manifest_path_for_kind(root, "applied_candidate_assessment"))

        self.assertEqual(repeated_plans, plans)
        self.assertEqual(len(rows), 2)
        self.assertEqual([row["candidate_count"] for row in rows], [40, 1])
        self.assertEqual([row["paper_ids"] for row in rows], [list(plan.paper_ids) for plan in plans])
        self.assertEqual(
            rows[0],
            {
                "job_id": "applied-assessment-2026-07-11-arxiv_applied_domain-bio_medicine-0001",
                "kind": "applied_candidate_assessment",
                "candidate_path": "data/candidates/2026-07-11/arxiv_applied_domain.json",
                "input_paths": ["data/candidates/2026-07-11/arxiv_applied_domain.json"],
                "output_path": (
                    "data/triage/applied-assessments/2026-07-11/arxiv_applied_domain/"
                    "bio_medicine-0001.json"
                ),
                "domain_lane": "bio_medicine",
                "paper_ids": [f"paper-{index:03d}" for index in range(40)],
                "candidate_count": 40,
            },
        )
        self.assertNotIn("schema_path", rows[0])

    def test_exactly_40_candidates_create_one_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = self._write_candidates(
                root,
                [self._candidate(f"paper-{index:03d}", ["robotics"]) for index in range(40)],
            )

            plans = write_applied_assessment_job_manifests(root, candidate_path, run_date="2026-07-11")

        self.assertEqual(len(plans), 1)
        self.assertEqual(len(plans[0].paper_ids), 40)
        self.assertIsInstance(plans[0].paper_ids, tuple)

    def test_empty_candidate_batch_creates_no_jobs_or_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = self._write_candidates(root, [])

            plans = write_applied_assessment_job_manifests(root, candidate_path, run_date="2026-07-11")

            self.assertEqual(plans, [])
            self.assertFalse(manifest_path_for_kind(root, "applied_candidate_assessment").exists())

    def test_lane_groups_and_paper_ids_are_sorted_and_multilane_candidate_uses_primary_lane_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = self._write_candidates(
                root,
                [
                    self._candidate("paper-z", ["science & medicine", "robotics"]),
                    self._candidate("paper-b", ["robotics"]),
                    self._candidate("paper-a", ["robotics"]),
                    self._candidate("paper-c", ["climate-energy"]),
                ],
            )

            plans = write_applied_assessment_job_manifests(root, candidate_path, run_date="2026-07-11")
            rows = load_jsonl(manifest_path_for_kind(root, "applied_candidate_assessment"))

        self.assertEqual(
            [(plan.primary_domain_lane, plan.paper_ids) for plan in plans],
            [
                ("climate-energy", ("paper-c",)),
                ("robotics", ("paper-a", "paper-b")),
                ("science & medicine", ("paper-z",)),
            ],
        )
        self.assertEqual(
            [Path(plan.output_path).name for plan in plans],
            ["climate_energy-0001.json", "robotics-0001.json", "science_medicine-0001.json"],
        )
        self.assertEqual(sum(row["paper_ids"].count("paper-z") for row in rows), 1)

    def test_candidate_lanes_are_nonempty_unique_and_preserve_order(self):
        self.assertEqual(
            candidate_domain_lanes({"candidate_queries": ["robotics", "bio_medicine", "robotics"]}),
            ("robotics", "bio_medicine"),
        )

        for candidate in ({}, {"candidate_queries": "robotics"}, {"candidate_queries": []}):
            with self.subTest(candidate=candidate), self.assertRaisesRegex(ValueError, "candidate_queries"):
                candidate_domain_lanes(candidate)

        with self.assertRaisesRegex(ValueError, "nonempty"):
            candidate_domain_lanes({"candidate_queries": [""]})

    def test_candidate_batch_requires_mapping_objects(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = self._write_candidates(root, ["not-an-object"])

            with self.assertRaisesRegex(ValueError, "candidate object"):
                write_applied_assessment_job_manifests(root, candidate_path, run_date="2026-07-11")

    def test_duplicate_and_empty_paper_ids_are_rejected(self):
        cases = (
            [self._candidate("paper-a", ["robotics"]), self._candidate("paper-a", ["robotics"])],
            [self._candidate("", ["robotics"])],
        )
        for candidates in cases:
            with self.subTest(candidates=candidates), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                candidate_path = self._write_candidates(root, candidates)

                with self.assertRaisesRegex(ValueError, "paper_id"):
                    write_applied_assessment_job_manifests(root, candidate_path, run_date="2026-07-11")

    def test_batch_size_enforces_both_boundaries(self):
        for invalid_size in (0, 41):
            with self.subTest(batch_size=invalid_size), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                candidate_path = self._write_candidates(root, [self._candidate("paper-a", ["robotics"])])

                with self.assertRaisesRegex(ValueError, "between 1 and 40"):
                    write_applied_assessment_job_manifests(
                        root,
                        candidate_path,
                        run_date="2026-07-11",
                        batch_size=invalid_size,
                    )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = self._write_candidates(
                root,
                [self._candidate("paper-b", ["robotics"]), self._candidate("paper-a", ["robotics"])],
            )

            plans = write_applied_assessment_job_manifests(
                root,
                candidate_path,
                run_date="2026-07-11",
                batch_size=1,
            )

        self.assertEqual([plan.paper_ids for plan in plans], [("paper-a",), ("paper-b",)])


class AppliedAssessmentPromptTest(unittest.TestCase):
    def _write_candidate_batch(self, root: Path) -> str:
        candidate_path = root / "data" / "candidates" / "2026-07-11" / "arxiv_applied_domain.json"
        candidate_path.parent.mkdir(parents=True)
        candidate_path.write_text(
            json.dumps(
                [
                    {
                        "paper_id": "paper-matched",
                        "title": "Matched workflow paper",
                        "abstract": "A" * 900,
                        "authors": ["Ada Researcher", "Grace Scientist"],
                        "categories": ["cs.AI", "q-bio.QM"],
                        "candidate_queries": ["bio_medicine", "scientific_discovery"],
                        "candidate_query_labels": ["Biomedicine", "Scientific discovery"],
                        "candidate_submitted_date": "20260710",
                        "pdf_url": "https://example.test/matched.pdf",
                    },
                    {
                        "paper_id": "paper-unrelated",
                        "title": "UNRELATED CANDIDATE TITLE",
                        "abstract": "UNRELATED ABSTRACT",
                        "authors": ["Unrelated Author"],
                        "categories": ["cs.AI"],
                        "candidate_queries": ["robotics"],
                        "candidate_query_labels": ["Robotics"],
                        "candidate_submitted_date": "20260710",
                    },
                ]
            ),
            encoding="utf-8",
        )
        return "data/candidates/2026-07-11/arxiv_applied_domain.json"

    @staticmethod
    def _job(candidate_path: str, paper_ids: list[str]) -> dict[str, object]:
        return {
            "job_id": "applied-assessment-2026-07-11-arxiv_applied_domain-bio_medicine-0001",
            "kind": "applied_candidate_assessment",
            "candidate_path": candidate_path,
            "input_paths": [candidate_path],
            "output_path": (
                "data/triage/applied-assessments/2026-07-11/arxiv_applied_domain/"
                "bio_medicine-0001.json"
            ),
            "domain_lane": "bio_medicine",
            "paper_ids": paper_ids,
            "candidate_count": len(paper_ids),
        }

    def test_prompt_embeds_complete_filtered_candidate_metadata_and_job_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = self._write_candidate_batch(root)
            job = self._job(candidate_path, ["paper-matched"])

            prompt = build_job_prompt(job, root=root)

        self.assertIn(str(job["job_id"]), prompt)
        self.assertIn(candidate_path, prompt)
        self.assertIn(str(job["output_path"]), prompt)
        self.assertIn("agent_jobs/schemas/applied-candidate-assessment.schema.json", prompt)
        self.assertIn('Paper IDs: [\n  "paper-matched"\n]', prompt)
        self.assertIn('"abstract": "' + "A" * 900 + '"', prompt)
        self.assertIn('"candidate_queries": [\n      "bio_medicine",\n      "scientific_discovery"', prompt)
        self.assertIn('"candidate_query_labels": [', prompt)
        self.assertIn('"candidate_submitted_date": "20260710"', prompt)
        self.assertIn('"authors": [', prompt)
        self.assertIn('"categories": [', prompt)
        self.assertNotIn("paper-unrelated", prompt)
        self.assertNotIn("UNRELATED CANDIDATE TITLE", prompt)
        self.assertNotIn("UNRELATED ABSTRACT", prompt)
        self.assertNotIn("pdf_url", prompt)

    def test_prompt_rejects_missing_job_paper_id(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            candidate_path = self._write_candidate_batch(root)
            job = self._job(candidate_path, ["paper-missing"])

            with self.assertRaisesRegex(ValueError, "paper-missing"):
                build_applied_candidate_assessment_prompt(job, root=root)


if __name__ == "__main__":
    unittest.main()
