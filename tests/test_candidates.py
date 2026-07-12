import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from paper_radio.records.candidates import write_candidate_batch, write_candidate_generation
from paper_radio.records.papers import PaperRecord


def make_paper(paper_id: str = "arxiv-2604.01694") -> PaperRecord:
    return PaperRecord(
        paper_id=paper_id,
        source="arxiv",
        source_id=paper_id.removeprefix("arxiv-").replace("-", "/"),
        title="MiCA Learns More Knowledge Than LoRA and Full Fine-Tuning",
        authors=("Sten Rüdiger",),
        author_affiliations=("Research Institute for Machine Learning",),
        abstract="A compact PEFT method is evaluated on knowledge injection tasks.",
        published_at="2026-04-03T00:00:00Z",
        updated_at="2026-04-04T00:00:00Z",
        categories=("cs.LG",),
        pdf_url="https://arxiv.org/pdf/2604.01694",
        abs_url="https://arxiv.org/abs/2604.01694",
        source_types=("arxiv_recent",),
        status="candidate",
        trusted_orgs=("Research Institute for Machine Learning",),
    )


class CandidateTest(unittest.TestCase):
    def test_write_candidate_batch_writes_json_and_markdown_for_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            paths = write_candidate_batch(root, run_date="2026-05-12", source="arxiv", papers=[make_paper()])

            self.assertEqual(paths.json_path, root / "data" / "candidates" / "2026-05-12" / "arxiv.json")
            self.assertEqual(paths.markdown_path, root / "data" / "candidates" / "2026-05-12" / "arxiv.md")
            candidates = json.loads(paths.json_path.read_text(encoding="utf-8"))
            markdown = paths.markdown_path.read_text(encoding="utf-8")
            self.assertEqual(candidates[0]["paper_id"], "arxiv-2604.01694")
            self.assertEqual(candidates[0]["author_affiliations"], ["Research Institute for Machine Learning"])
            self.assertEqual(candidates[0]["trusted_orgs"], ["Research Institute for Machine Learning"])
            self.assertNotIn("candidate_score", candidates[0])
            self.assertNotIn("decision", candidates[0])
            self.assertIn("arxiv-2604.01694", markdown)
            self.assertIn("MiCA Learns More Knowledge", markdown)
            self.assertIn("Research Institute for Machine Learning", markdown)

    def test_write_candidate_batch_excludes_papers_already_used_in_episode_manifests(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_dir = root / "episodes" / "2026-05-11" / "01_previous"
            episode_dir.mkdir(parents=True)
            (episode_dir / "manifest.json").write_text(
                json.dumps({"paper_ids": ["arxiv-2604.01694"]}),
                encoding="utf-8",
            )

            paths = write_candidate_batch(
                root,
                run_date="2026-05-12",
                source="arxiv",
                papers=[
                    make_paper("arxiv-2604.01694"),
                    make_paper("arxiv-2604.09999"),
                ],
            )

            candidates = json.loads(paths.json_path.read_text(encoding="utf-8"))
            markdown = paths.markdown_path.read_text(encoding="utf-8")

        self.assertEqual([candidate["paper_id"] for candidate in candidates], ["arxiv-2604.09999"])
        self.assertNotIn("arxiv-2604.01694", markdown)
        self.assertIn("arxiv-2604.09999", markdown)

    def test_write_candidate_batch_can_filter_with_supplied_processed_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            paths = write_candidate_batch(
                root,
                run_date="2026-05-12",
                source="arxiv",
                papers=[
                    make_paper("arxiv-2604.01694"),
                    make_paper("arxiv-2604.09999"),
                ],
                processed_paper_ids={"arxiv-2604.01694"},
            )

            candidates = json.loads(paths.json_path.read_text(encoding="utf-8"))

        self.assertEqual([candidate["paper_id"] for candidate in candidates], ["arxiv-2604.09999"])

    def test_write_candidate_batch_can_skip_processed_filter_after_upstream_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            paths = write_candidate_batch(
                root,
                run_date="2026-05-12",
                source="arxiv",
                papers=[make_paper("arxiv-2604.01694")],
                processed_paper_ids={"arxiv-2604.01694"},
                filter_processed=False,
            )

            candidates = json.loads(paths.json_path.read_text(encoding="utf-8"))

        self.assertEqual([candidate["paper_id"] for candidate in candidates], ["arxiv-2604.01694"])

    def test_write_candidate_batch_renders_source_specific_markdown_without_json_bloat(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            paths = write_candidate_batch(
                root,
                run_date="2026-05-12",
                source="arxiv_applied_domain",
                papers=[make_paper()],
                metadata_by_paper_id={
                    "arxiv-2604.01694": {
                        "candidate_preset": "applied",
                        "candidate_queries": ["bio_medicine"],
                        "candidate_query_labels": ["Bio, medicine, and clinical workflows"],
                    }
                },
                metadata_lines_by_paper_id={
                    "arxiv-2604.01694": ["- Candidate query label: Bio, medicine, and clinical workflows"]
                },
            )

            candidates = json.loads(paths.json_path.read_text(encoding="utf-8"))
            markdown = paths.markdown_path.read_text(encoding="utf-8")

        self.assertEqual(candidates[0]["candidate_queries"], ["bio_medicine"])
        self.assertEqual(candidates[0]["candidate_query_labels"], ["Bio, medicine, and clinical workflows"])
        self.assertNotIn("Candidate query label", json.dumps(candidates))
        self.assertIn("Candidate query label", markdown)

    def test_candidate_generation_staging_failure_preserves_previous_three_file_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            universe_path = (
                root / "data" / "candidates" / "2026-07-10" / "arxiv_applied_domain.universe.json"
            )
            paths = write_candidate_generation(
                root,
                run_date="2026-07-12",
                source="arxiv_applied_domain",
                papers=[make_paper("arxiv-2607.00001")],
                universe_path=universe_path,
                universe_contents=b'{"generation":"old"}\n',
            )
            previous = {
                paths.json_path: paths.json_path.read_bytes(),
                paths.markdown_path: paths.markdown_path.read_bytes(),
                universe_path: universe_path.read_bytes(),
            }

            with (
                patch("paper_radio.records.candidates.os.fsync", side_effect=OSError("injected staging failure")),
                self.assertRaisesRegex(OSError, "injected staging failure"),
            ):
                write_candidate_generation(
                    root,
                    run_date="2026-07-12",
                    source="arxiv_applied_domain",
                    papers=[make_paper("arxiv-2607.00002")],
                    universe_path=universe_path,
                    universe_contents=b'{"generation":"new"}\n',
                )

            self.assertEqual({path: path.read_bytes() for path in previous}, previous)
            self.assertEqual(self._transaction_residue(root), [])

    def test_candidate_generation_replacement_failure_rolls_back_partial_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            universe_path = (
                root / "data" / "candidates" / "2026-07-10" / "arxiv_applied_domain.universe.json"
            )
            paths = write_candidate_generation(
                root,
                run_date="2026-07-12",
                source="arxiv_applied_domain",
                papers=[make_paper("arxiv-2607.00001")],
                universe_path=universe_path,
                universe_contents=b'{"generation":"old"}\n',
            )
            previous = {
                paths.json_path: paths.json_path.read_bytes(),
                paths.markdown_path: paths.markdown_path.read_bytes(),
                universe_path: universe_path.read_bytes(),
            }
            real_replace = os.replace
            published_destinations: list[Path] = []

            def fail_after_partial_publication(source: str | Path, destination: str | Path) -> None:
                source_path = Path(source)
                destination_path = Path(destination)
                if source_path.suffix == ".tmp":
                    if published_destinations:
                        raise OSError("injected replacement failure")
                    published_destinations.append(destination_path)
                real_replace(source_path, destination_path)

            with (
                patch("paper_radio.records.candidates.os.replace", side_effect=fail_after_partial_publication),
                self.assertRaisesRegex(OSError, "injected replacement failure"),
            ):
                write_candidate_generation(
                    root,
                    run_date="2026-07-12",
                    source="arxiv_applied_domain",
                    papers=[make_paper("arxiv-2607.00002")],
                    universe_path=universe_path,
                    universe_contents=b'{"generation":"new"}\n',
                )

            self.assertEqual(len(published_destinations), 1)
            self.assertEqual({path: path.read_bytes() for path in previous}, previous)
            self.assertEqual(self._transaction_residue(root), [])

    @staticmethod
    def _transaction_residue(root: Path) -> list[Path]:
        return sorted(
            path
            for path in root.rglob(".*")
            if path.is_file() and path.suffix in {".tmp", ".bak"}
        )


if __name__ == "__main__":
    unittest.main()
