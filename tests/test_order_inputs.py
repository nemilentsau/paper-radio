import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from paper_radio.experiments.order_inputs import (
    EXPECTED_CANDIDATE_COUNT,
    EXPECTED_CANONICAL_SHA256,
    EXPECTED_SOURCE_SHA256,
    candidate_fingerprint,
    hash_context_tree,
    prepare_candidate_arms,
    validate_frozen_source,
)


class OrderInputsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.root = Path(self.temporary_directory.name).resolve()

    def _write_source(self, rows: object, name: str = "source.json") -> Path:
        path = self.root / name
        path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
        return path

    def test_control_is_byte_exact_and_seeded_treatment_preserves_membership(self) -> None:
        source_rows = [
            {"paper_id": "paper-c", "title": "C"},
            {"paper_id": "paper-a", "title": "A"},
            {"paper_id": "paper-d", "title": "D"},
            {"paper_id": "paper-b", "title": "B"},
        ]
        source = self._write_source(source_rows)
        control = self.root / "control.json"
        treatment = self.root / "treatment.json"

        result = prepare_candidate_arms(source, control, treatment, seed=20260712)

        self.assertEqual(control.read_bytes(), source.read_bytes())
        self.assertEqual(result.control.canonical_hash, result.treatment.canonical_hash)
        self.assertNotEqual(result.control.ordered_id_hash, result.treatment.ordered_id_hash)
        self.assertEqual(
            sorted(row["paper_id"] for row in json.loads(treatment.read_text(encoding="utf-8"))),
            ["paper-a", "paper-b", "paper-c", "paper-d"],
        )

    def test_invalid_candidate_shapes_fail_without_writing_destinations(self) -> None:
        cases: list[object] = [
            [{"paper_id": "paper-a"}, {"paper_id": "paper-a"}],
            [{"paper_id": "paper-a"}, {"title": "missing"}],
            [{"paper_id": "paper-a"}, "not-an-object"],
            [{"paper_id": "paper-a"}, {"paper_id": ""}],
            [{"paper_id": "paper-a"}, {"paper_id": True}],
            [],
            {"paper_id": "not-a-list"},
        ]

        for index, rows in enumerate(cases):
            with self.subTest(rows=rows):
                source = self._write_source(rows, f"source-{index}.json")
                control = self.root / f"control-{index}.json"
                treatment = self.root / f"treatment-{index}.json"
                with self.assertRaises(ValueError):
                    prepare_candidate_arms(source, control, treatment, seed=20260712)
                self.assertFalse(control.exists())
                self.assertFalse(treatment.exists())

    def test_one_candidate_is_valid_without_requiring_a_changed_order(self) -> None:
        source = self._write_source([{"paper_id": "paper-a", "title": "A"}])
        result = prepare_candidate_arms(
            source,
            self.root / "control.json",
            self.root / "treatment.json",
            seed=20260712,
        )

        self.assertEqual(result.control.canonical_hash, result.treatment.canonical_hash)
        self.assertEqual(result.control.ordered_id_hash, result.treatment.ordered_id_hash)

    def test_frozen_source_validation_rejects_count_source_and_content_drift(self) -> None:
        source = self._write_source([{"paper_id": "paper-a", "title": "A"}])
        fingerprint = candidate_fingerprint(source)

        with patch("paper_radio.experiments.order_inputs.EXPECTED_CANDIDATE_COUNT", 2):
            with self.assertRaisesRegex(ValueError, "count"):
                validate_frozen_source(source)
        with (
            patch("paper_radio.experiments.order_inputs.EXPECTED_CANDIDATE_COUNT", 1),
            patch("paper_radio.experiments.order_inputs.EXPECTED_SOURCE_SHA256", "wrong"),
        ):
            with self.assertRaisesRegex(ValueError, "source SHA-256"):
                validate_frozen_source(source)
        with (
            patch("paper_radio.experiments.order_inputs.EXPECTED_CANDIDATE_COUNT", 1),
            patch("paper_radio.experiments.order_inputs.EXPECTED_SOURCE_SHA256", fingerprint.source_sha256),
            patch("paper_radio.experiments.order_inputs.EXPECTED_CANONICAL_SHA256", "wrong"),
        ):
            with self.assertRaisesRegex(ValueError, "canonical"):
                validate_frozen_source(source)

    def test_context_hash_changes_for_path_and_content_changes(self) -> None:
        first = self.root / "first"
        second = self.root / "second"
        for root in (first, second):
            (root / "episodes").mkdir(parents=True)
            (root / "episodes" / "episode.md").write_text("same\n", encoding="utf-8")
            (root / "data" / "memory").mkdir(parents=True)
            (root / "data" / "memory" / "card.md").write_text("memory\n", encoding="utf-8")
            (root / "data" / "series").mkdir(parents=True)
            (root / "data" / "series" / "episode_angles.jsonl").write_text("{}\n", encoding="utf-8")

        self.assertEqual(hash_context_tree(first), hash_context_tree(second))
        (second / "episodes" / "episode.md").write_text("changed\n", encoding="utf-8")
        self.assertNotEqual(hash_context_tree(first), hash_context_tree(second))
        (second / "episodes" / "episode.md").write_text("same\n", encoding="utf-8")
        (second / "episodes" / "added.md").write_text("same\n", encoding="utf-8")
        self.assertNotEqual(hash_context_tree(first), hash_context_tree(second))

    def test_context_hash_rejects_missing_paths_and_symlinks(self) -> None:
        missing = self.root / "missing"
        missing.mkdir()
        with self.assertRaisesRegex(ValueError, "missing"):
            hash_context_tree(missing)

        root = self.root / "symlink"
        (root / "episodes").mkdir(parents=True)
        (root / "data" / "memory").mkdir(parents=True)
        (root / "data" / "series").mkdir(parents=True)
        target = root / "target.md"
        target.write_text("target\n", encoding="utf-8")
        os.symlink(target, root / "episodes" / "linked.md")
        (root / "data" / "memory" / "card.md").write_text("memory\n", encoding="utf-8")
        (root / "data" / "series" / "episode_angles.jsonl").write_text("{}\n", encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "symlink"):
            hash_context_tree(root)

    def test_constants_match_the_approved_fixture_contract(self) -> None:
        self.assertEqual(EXPECTED_CANDIDATE_COUNT, 201)
        self.assertEqual(EXPECTED_SOURCE_SHA256, "4c1ae385862806a1142c612bf5627e63914de93ed42e8fd9a7bea608b5b51771")
        self.assertEqual(EXPECTED_CANONICAL_SHA256, "0f20edf1e868e6a239f3ed8f48226ca449a8f192adf8a36c21890a547e703182")


if __name__ == "__main__":
    unittest.main()
