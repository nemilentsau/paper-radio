import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from paper_radio.experiments.order_artifacts import ArmArtifactIndex
from paper_radio.experiments.order_comparison import (
    HumanAdjudication,
    build_comparison,
    classify_experiment,
    load_adjudication,
    position_metrics,
    set_metrics,
    write_comparison_outputs,
    write_output_pair_atomic,
)


class OrderComparisonMetricsTest(unittest.TestCase):
    def _adjudication(
        self,
        *,
        historical_reversals: tuple[str, ...] = (),
        shuffled_reversals: tuple[str, ...] = (),
    ) -> HumanAdjudication:
        return HumanAdjudication(
            control_vs_historical_major_reversal_paper_ids=historical_reversals,
            control_vs_shuffled_major_reversal_paper_ids=shuffled_reversals,
            control_vs_historical_same_dossier_argument=True,
            control_vs_shuffled_same_dossier_argument=True,
            notes="The paired verdicts preserve the same practical recommendation.",
        )

    def _comparison(
        self,
        *,
        shortlist_overlap: int = 8,
        episode_overlap: int = 6,
        median_delta: float = 0.5,
        historical_shortlist_overlap: int = 8,
        historical_episode_overlap: int = 6,
        valid: bool = True,
        confounds: list[str] | None = None,
        exact: bool = False,
    ) -> dict[str, object]:
        return {
            "valid": valid,
            "comparison_confounds": confounds or [],
            "shortlist": {
                "control_vs_treatment": {
                    "overlap_count": 10 if exact else shortlist_overlap,
                    "exact_match": exact,
                },
                "control_vs_historical": {
                    "overlap_count": historical_shortlist_overlap,
                    "exact_match": historical_shortlist_overlap == 10,
                },
            },
            "episode": {
                "control_vs_treatment": {
                    "overlap_count": 7 if exact else episode_overlap,
                    "exact_match": exact,
                },
                "control_vs_historical": {
                    "overlap_count": historical_episode_overlap,
                    "exact_match": historical_episode_overlap == 7,
                },
            },
            "reviews": {
                "control_vs_treatment": {
                    "median_abs_research_score_delta": median_delta,
                    "median_abs_podcast_score_delta": median_delta,
                    "shared_paper_ids": ["paper-a"],
                },
                "control_vs_historical": {
                    "median_abs_research_score_delta": 0.5,
                    "median_abs_podcast_score_delta": 0.5,
                    "shared_paper_ids": ["paper-a"],
                },
            },
        }

    def test_set_and_position_metrics_preserve_raw_overlap_evidence(self) -> None:
        metrics = set_metrics(["a", "b", "c"], ["c", "a", "d"])
        positions = position_metrics(["a", "b", "c"], ["c", "a", "d"])

        self.assertEqual(metrics["intersection"], ["a", "c"])
        self.assertEqual(metrics["union"], ["a", "b", "c", "d"])
        self.assertEqual(metrics["overlap_count"], 2)
        self.assertEqual(metrics["jaccard"], 0.5)
        self.assertFalse(metrics["exact_match"])
        self.assertEqual(
            positions,
            [
                {"paper_id": "a", "left_position": 0, "right_position": 1, "absolute_delta": 1},
                {"paper_id": "c", "left_position": 2, "right_position": 0, "absolute_delta": 2},
            ],
        )

    def test_thresholds_are_exhaustive_after_human_review(self) -> None:
        stable = self._comparison(shortlist_overlap=8, episode_overlap=6, median_delta=0.5)
        sensitive = self._comparison(shortlist_overlap=8, episode_overlap=6, median_delta=0.51)
        adjudication = self._adjudication()

        self.assertEqual(classify_experiment(stable, adjudication), "operationally_stable")
        self.assertEqual(classify_experiment(sensitive, adjudication), "materially_order_sensitive")

    def test_classification_precedence_is_invalid_pending_inconclusive_exact_then_stable(self) -> None:
        adjudication = self._adjudication()
        self.assertEqual(classify_experiment(self._comparison(valid=False), adjudication), "invalid")
        self.assertEqual(classify_experiment(self._comparison(), None), "pending_human_review")
        self.assertEqual(
            classify_experiment(self._comparison(historical_shortlist_overlap=7), adjudication),
            "inconclusive",
        )
        self.assertEqual(classify_experiment(self._comparison(exact=True), adjudication), "exact_recovery")
        self.assertEqual(classify_experiment(self._comparison(), adjudication), "operationally_stable")

    def test_confounds_or_human_reversals_prevent_a_stability_claim(self) -> None:
        self.assertEqual(
            classify_experiment(self._comparison(confounds=["source mismatch"]), self._adjudication()),
            "inconclusive",
        )

    def test_multiple_large_shared_paper_score_moves_are_material(self) -> None:
        comparison = self._comparison()
        reviews = comparison["reviews"]
        assert isinstance(reviews, dict)
        large_moves = [
            {
                "paper_id": "paper-a",
                "scores": {"research_score": {"absolute_delta": 1.1}},
            },
            {
                "paper_id": "paper-b",
                "scores": {"podcast_score": {"absolute_delta": 1.2}},
            },
        ]
        control_treatment = reviews["control_vs_treatment"]
        assert isinstance(control_treatment, dict)
        control_treatment["papers"] = large_moves
        self.assertEqual(
            classify_experiment(comparison, self._adjudication()),
            "materially_order_sensitive",
        )

        control_treatment["papers"] = []
        control_history = reviews["control_vs_historical"]
        assert isinstance(control_history, dict)
        control_history["papers"] = large_moves
        self.assertEqual(
            classify_experiment(comparison, self._adjudication()),
            "inconclusive",
        )
        self.assertEqual(
            classify_experiment(self._comparison(), self._adjudication(shuffled_reversals=("paper-a",))),
            "materially_order_sensitive",
        )
        self.assertEqual(
            classify_experiment(self._comparison(), self._adjudication(historical_reversals=("paper-a",))),
            "inconclusive",
        )


class OrderComparisonArtifactTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.root = Path(self.temporary_directory.name).resolve()
        self.control_root = self.root / "control"
        self.treatment_root = self.root / "treatment"
        self.historical_root = self.root / "historical"
        for path in (self.control_root, self.treatment_root, self.historical_root):
            path.mkdir()
        self._write_arm(self.control_root, score_shift=0.0, angle="Shared angle")
        self._write_arm(self.treatment_root, score_shift=0.5, angle="Shuffled angle")
        self._write_historical()
        self.control_index = self._index("control", self.control_root, source_b_hash=self._digest("pdf-b"))
        self.treatment_index = self._index(
            "treatment",
            self.treatment_root,
            source_b_hash=self._digest("changed-pdf-b"),
        )

    def _write_json(self, path: Path, value: object) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")

    def _digest(self, value: str) -> str:
        return hashlib.sha256(value.encode()).hexdigest()

    def _review(self, paper_id: str, score: float) -> dict[str, object]:
        return {
            "paper_id": paper_id,
            "research_score": score,
            "podcast_score": score + 0.5,
            "overclaim_score": 2.0,
            "replication_interest": "high",
            "one_line_claim": f"Claim {paper_id}",
            "strongest_point": f"Strong {paper_id}",
            "weakest_point": f"Weak {paper_id}",
            "verdict": f"Recommend {paper_id} with limitations.",
            "positive_signals": ["signal-a"],
            "red_flags": ["flag-a"],
            "missing_baselines": ["baseline-a"],
            "missing_ablations": ["ablation-a"],
        }

    def _write_arm(self, root: Path, *, score_shift: float, angle: str) -> None:
        for paper_id, score in (("paper-a", 8.0 + score_shift), ("paper-b", 6.0 + score_shift * 10)):
            self._write_json(root / "data/reviews" / f"{paper_id}.json", self._review(paper_id, score))
        episode = root / "episodes/2026-07-10/01_frontier_ml_roundup"
        self._write_json(
            episode / "episode_selection.json",
            {
                "selected_papers": [
                    {"paper_id": "paper-a", "episode_role": "anchor"},
                    {"paper_id": "paper-b", "episode_role": "supporting"},
                ]
            },
        )
        self._write_json(episode / "manifest.json", {"paper_ids": ["paper-a", "paper-b"]})
        self._write_json(
            episode / "episode_angle.json",
            {
                "lead_angle": angle,
                "supporting_papers": ["paper-a", "paper-b"],
                "angle_reuse_decision": "extend",
                "prior_episode_ids": ["prior"],
                "secondary_angles": ["secondary"],
                "brief_summary": f"Summary {angle}",
                "selection_rationale": f"Rationale {angle}",
                "what_to_vary_next_time": ["Vary evidence"],
            },
        )
        dossier = episode / "notebooklm_bundle/research_dossier.md"
        dossier.parent.mkdir(parents=True, exist_ok=True)
        dossier.write_text("# Dossier\n\n## Claim\nEvidence\n\n## Critique\nLimits\n", encoding="utf-8")

    def _write_historical(self) -> None:
        self._write_json(
            self.historical_root / "data/triage/shortlists/2026-07-10/arxiv.json",
            {"selected_papers": [{"paper_id": "paper-a"}, {"paper_id": "paper-b"}]},
        )
        self._write_arm(self.historical_root, score_shift=0.0, angle="Historical angle")
        for paper_id in ("paper-a", "paper-b"):
            pdf = self.historical_root / "data/papers/pdfs" / f"{paper_id}.pdf"
            fulltext = self.historical_root / "data/papers/fulltext" / f"{paper_id}.txt"
            pdf.parent.mkdir(parents=True, exist_ok=True)
            fulltext.parent.mkdir(parents=True, exist_ok=True)
            pdf.write_bytes(f"pdf-{paper_id[-1]}".encode())
            fulltext.write_text(f"text-{paper_id[-1]}", encoding="utf-8")

    def _index(self, name: str, root: Path, *, source_b_hash: str) -> ArmArtifactIndex:
        return ArmArtifactIndex(
            arm_name=name,
            arm_root=str(root),
            valid=True,
            invalid_reasons=(),
            shortlist_paper_ids=("paper-a", "paper-b"),
            reviewed_paper_ids=("paper-a", "paper-b"),
            episode_paper_ids=("paper-a", "paper-b"),
            file_hashes={},
            source_hashes={
                "paper-a": {"pdf": self._digest("pdf-a"), "fulltext": self._digest("text-a")},
                "paper-b": {"pdf": source_b_hash, "fulltext": self._digest("text-b")},
            },
            review_paths={
                "paper-a": "data/reviews/paper-a.json",
                "paper-b": "data/reviews/paper-b.json",
            },
            usage={
                "token_usage_totals": {
                    "input_tokens": 100,
                    "cached_input_tokens": 80,
                    "output_tokens": 20,
                    "total_tokens": 120,
                },
                "token_usage_by_stage": {"review": {"input_tokens": 100}},
                "elapsed_seconds_total": 1.0,
                "elapsed_seconds_by_stage": {"review": 1.0},
            },
        )

    def test_output_pair_failure_restores_previous_complete_pair(self) -> None:
        parent = self.root / "atomic-output"
        output = parent / "comparison"
        output.mkdir(parents=True)
        (output / "comparison.json").write_bytes(b"old-json")
        (output / "comparison.md").write_bytes(b"old-markdown")
        calls = 0

        def fail_new_directory(source: Path, destination: Path) -> None:
            nonlocal calls
            calls += 1
            if calls == 2:
                raise OSError("simulated publish failure")
            source.replace(destination)

        with self.assertRaisesRegex(OSError, "simulated publish failure"):
            write_output_pair_atomic(
                output,
                {"comparison.json": b"new-json", "comparison.md": b"new-markdown"},
                replace=fail_new_directory,
            )

        self.assertEqual((output / "comparison.json").read_bytes(), b"old-json")
        self.assertEqual((output / "comparison.md").read_bytes(), b"old-markdown")
        self.assertEqual([path.name for path in parent.iterdir()], ["comparison"])

    def test_comparison_excludes_source_confounded_scores_and_preserves_usage_maps(self) -> None:
        comparison = build_comparison(
            self.control_root,
            self.control_index,
            self.treatment_root,
            self.treatment_index,
            self.historical_root,
        )

        review_groups = comparison["reviews"]
        usage_groups = comparison["usage"]
        editorial_groups = comparison["editorial"]
        assert isinstance(review_groups, dict)
        assert isinstance(usage_groups, dict)
        assert isinstance(editorial_groups, dict)
        reviews = review_groups["control_vs_treatment"]
        control_usage = usage_groups["control"]
        editorial = editorial_groups["control_vs_treatment"]
        assert isinstance(reviews, dict)
        assert isinstance(control_usage, dict)
        assert isinstance(editorial, dict)
        totals = control_usage["token_usage_totals"]
        lead_angle = editorial["lead_angle"]
        assert isinstance(totals, dict)
        assert isinstance(lead_angle, dict)
        self.assertEqual(reviews["source_confounded_paper_ids"], ["paper-b"])
        self.assertEqual(reviews["median_abs_research_score_delta"], 0.5)
        self.assertEqual(comparison["comparison_confounds"], ["control_vs_treatment source mismatch: paper-b"])
        self.assertEqual(totals["cached_input_tokens"], 80)
        self.assertEqual(totals["total_tokens"], 120)
        self.assertEqual(lead_angle["right"], "Shuffled angle")

    def test_adjudication_is_strict_and_reports_are_idempotent(self) -> None:
        comparison = build_comparison(
            self.control_root,
            self.control_index,
            self.treatment_root,
            self.treatment_index,
            self.historical_root,
        )
        adjudication_path = self.root / "adjudication.json"
        self._write_json(
            adjudication_path,
            {
                "control_vs_historical_major_reversal_paper_ids": [],
                "control_vs_shuffled_major_reversal_paper_ids": [],
                "control_vs_historical_same_dossier_argument": True,
                "control_vs_shuffled_same_dossier_argument": False,
                "notes": "The verdicts remain aligned, while the shuffled dossier changes emphasis.",
            },
        )
        adjudication = load_adjudication(adjudication_path)
        output_dir = self.root / "report"

        json_path, markdown_path = write_comparison_outputs(output_dir, comparison, adjudication)
        first_json = json_path.read_bytes()
        first_markdown = markdown_path.read_bytes()
        write_comparison_outputs(output_dir, comparison, adjudication)

        self.assertEqual(json_path.read_bytes(), first_json)
        self.assertEqual(markdown_path.read_bytes(), first_markdown)
        self.assertNotIn("abstract", markdown_path.read_text(encoding="utf-8").lower())
        self.assertIn("source-confounded", markdown_path.read_text(encoding="utf-8"))

    def test_adjudication_rejects_extra_fields_short_notes_and_unknown_ids(self) -> None:
        base = {
            "control_vs_historical_major_reversal_paper_ids": [],
            "control_vs_shuffled_major_reversal_paper_ids": [],
            "control_vs_historical_same_dossier_argument": True,
            "control_vs_shuffled_same_dossier_argument": True,
            "notes": "This note is sufficiently concrete for review.",
        }
        for name, value in (
            ("extra", {**base, "extra": True}),
            ("short", {**base, "notes": "too short"}),
            ("wrong_type", {**base, "control_vs_shuffled_same_dossier_argument": "yes"}),
        ):
            with self.subTest(name=name):
                path = self.root / f"{name}.json"
                self._write_json(path, value)
                with self.assertRaises(ValueError):
                    load_adjudication(path)

        comparison = build_comparison(
            self.control_root,
            self.control_index,
            self.treatment_root,
            self.treatment_index,
            self.historical_root,
        )
        unknown = HumanAdjudication(
            control_vs_historical_major_reversal_paper_ids=(),
            control_vs_shuffled_major_reversal_paper_ids=("unknown-paper",),
            control_vs_historical_same_dossier_argument=True,
            control_vs_shuffled_same_dossier_argument=True,
            notes="This note is sufficiently concrete for review.",
        )
        with self.assertRaisesRegex(ValueError, "unknown-paper"):
            classify_experiment(comparison, unknown)


if __name__ == "__main__":
    unittest.main()
