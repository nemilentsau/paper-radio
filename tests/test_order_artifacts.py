import json
import os
import tempfile
import unittest
from pathlib import Path

from paper_radio.experiments.order_artifacts import (
    REQUIRED_EPISODE_ARTIFACTS,
    build_artifact_index,
    load_artifact_index,
    validate_artifact_index_files,
    write_artifact_index,
)


class OrderArtifactsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.root = Path(self.temporary_directory.name).resolve()
        self.episode_root = self.root / "episodes/2026-07-10/01_frontier_ml_roundup"
        self.shortlist_path = self.root / "data/triage/shortlists/2026-07-10/arxiv.json"
        self.paper_ids = ("paper-a", "paper-b")
        self._write_complete_arm()

    def _write_json(self, path: Path, value: object) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")

    def _write_complete_arm(self) -> None:
        self._write_json(
            self.shortlist_path,
            {"selected_papers": [{"paper_id": paper_id} for paper_id in self.paper_ids]},
        )
        for index, paper_id in enumerate(self.paper_ids):
            pdf = self.root / "data/papers/pdfs" / f"{paper_id}.pdf"
            fulltext = self.root / "data/papers/fulltext" / f"{paper_id}.txt"
            review = self.root / "data/reviews" / f"{paper_id}.json"
            pdf.parent.mkdir(parents=True, exist_ok=True)
            fulltext.parent.mkdir(parents=True, exist_ok=True)
            pdf.write_bytes(f"pdf-{paper_id}".encode())
            fulltext.write_text(f"full text {paper_id}\n", encoding="utf-8")
            self._write_json(
                review,
                {
                    "paper_id": paper_id,
                    "research_score": 8.0 - index,
                    "podcast_score": 7.5 + index,
                    "overclaim_score": 2.0 + index,
                    "verdict": f"Verdict for {paper_id}",
                },
            )

        required_contents: dict[str, object] = {
            "episode_selection.json": {"selected_papers": [{"paper_id": "paper-a"}]},
            "manifest.json": {"paper_ids": ["paper-a"]},
            "memory_card_selection.json": {"selected_card_ids": []},
            "script.json": {"research_dossier_markdown": "dossier"},
            "episode_angle.json": {
                "lead_angle": "Angle",
                "supporting_papers": ["paper-a"],
                "angle_reuse_decision": "extend",
            },
            "notebooklm_bundle/research_dossier.md": "# Dossier\n",
            "notebooklm_bundle/HANDOFF.md": "# Handoff\n",
            "research_ideas.json": {"research_ideas": []},
            "research_ideas.md": "# Ideas\n",
            "memory_note.md": "# Memory\n",
            "memory_update.json": {"new_cards": []},
        }
        for relative_path, content in required_contents.items():
            path = self.episode_root / relative_path
            path.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, str):
                path.write_text(content, encoding="utf-8")
            else:
                self._write_json(path, content)

        events = self.root / "logs/agent-runs/run-control/events"
        events.mkdir(parents=True, exist_ok=True)
        raw_stdout = events / "001-review.jsonl"
        raw_stderr = events / "001-review.stderr.log"
        raw_stdout.write_text('{"type":"turn.completed"}\n', encoding="utf-8")
        raw_stderr.write_text("", encoding="utf-8")
        usage_path = self.root / "logs/agent-runs/run-control/usage.jsonl"
        usage_row = {
            "run_id": "run-control",
            "job_id": "review-paper-a",
            "kind": "review",
            "stage": "review",
            "agent": "codex",
            "model": "gpt-5.6-sol",
            "status": "executed",
            "usage_status": "captured",
            "returncode": 0,
            "usage": {
                "input_tokens": 100,
                "cached_input_tokens": 80,
                "output_tokens": 20,
                "total_tokens": 120,
            },
            "elapsed_seconds": 1.25,
            "raw_stdout_path": str(raw_stdout.relative_to(self.root)),
            "raw_stderr_path": str(raw_stderr.relative_to(self.root)),
        }
        usage_path.write_text(json.dumps(usage_row) + "\n", encoding="utf-8")
        summary = {
            "run_id": "run-control",
            "usage_log_path": str(usage_path.relative_to(self.root)),
            "summary_path": "logs/agent-runs/run-control/summary.json",
            "call_count": 1,
            "executed_call_count": 1,
            "failed_call_count": 0,
            "reused_call_count": 0,
            "captured_usage_call_count": 1,
            "missing_usage_call_count": 0,
            "token_usage_totals": usage_row["usage"],
            "token_usage_by_stage": {"review": usage_row["usage"]},
            "elapsed_seconds_total": 1.25,
            "elapsed_seconds_by_stage": {"review": 1.25},
        }
        self._write_json(self.root / "logs/agent-runs/run-control/summary.json", summary)
        self.cli_result = {"agent_usage": summary, "episode_path": str(self.episode_root.relative_to(self.root))}

    def test_complete_arm_index_is_deterministic_and_usage_valid(self) -> None:
        first = build_artifact_index("control", self.root, cli_result=self.cli_result)
        second = build_artifact_index("control", self.root, cli_result=self.cli_result)

        self.assertEqual(first.to_dict(), second.to_dict())
        self.assertTrue(first.valid)
        self.assertEqual(first.invalid_reasons, ())
        self.assertEqual(first.shortlist_paper_ids, self.paper_ids)
        self.assertEqual(first.reviewed_paper_ids, self.paper_ids)
        self.assertEqual(first.episode_paper_ids, ("paper-a",))
        self.assertEqual(first.usage["reused_call_count"], 0)
        self.assertEqual(first.usage["missing_usage_call_count"], 0)
        totals = first.usage["token_usage_totals"]
        self.assertIsInstance(totals, dict)
        assert isinstance(totals, dict)
        self.assertEqual(totals["cached_input_tokens"], 80)
        jobs = first.usage["jobs"]
        self.assertIsInstance(jobs, list)
        assert isinstance(jobs, list)
        self.assertEqual(jobs[0]["agent"], "codex")
        self.assertEqual(jobs[0]["model"], "gpt-5.6-sol")

        output = self.root / "artifact-index.json"
        write_artifact_index(output, first)
        first_bytes = output.read_bytes()
        write_artifact_index(output, second)
        self.assertEqual(output.read_bytes(), first_bytes)
        self.assertEqual(load_artifact_index(output), first)

    def test_missing_required_episode_artifact_invalidates_arm(self) -> None:
        missing = self.episode_root / REQUIRED_EPISODE_ARTIFACTS[0]
        missing.unlink()

        index = build_artifact_index("control", self.root, cli_result=self.cli_result)

        self.assertFalse(index.valid)
        self.assertTrue(any(REQUIRED_EPISODE_ARTIFACTS[0] in reason for reason in index.invalid_reasons))

    def test_review_change_refreshes_hash_without_changing_other_identity(self) -> None:
        first = build_artifact_index("control", self.root, cli_result=self.cli_result)
        review_path = self.root / "data/reviews/paper-a.json"
        review = json.loads(review_path.read_text(encoding="utf-8"))
        review["research_score"] = 4.0
        self._write_json(review_path, review)

        second = build_artifact_index("control", self.root, cli_result=self.cli_result)

        relative_review = "data/reviews/paper-a.json"
        self.assertNotEqual(first.file_hashes[relative_review], second.file_hashes[relative_review])
        self.assertEqual(first.shortlist_paper_ids, second.shortlist_paper_ids)

    def test_loaded_index_rejects_path_escape_and_stale_file_hashes(self) -> None:
        index = build_artifact_index("control", self.root, cli_result=self.cli_result)
        output = self.root / "artifact-index.json"
        write_artifact_index(output, index)
        record = json.loads(output.read_text(encoding="utf-8"))
        record["review_paths"]["paper-a"] = "../outside.json"
        self._write_json(output, record)

        with self.assertRaisesRegex(ValueError, "review_paths.paper-a"):
            validate_artifact_index_files(load_artifact_index(output))

        write_artifact_index(output, index)
        (self.root / "data/reviews/paper-a.json").write_text('{}\n', encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "hash changed"):
            validate_artifact_index_files(load_artifact_index(output))

    def test_usage_summary_failures_reuse_or_missing_usage_invalidate_arm(self) -> None:
        summary_path = self.root / "logs/agent-runs/run-control/summary.json"
        for field in ("failed_call_count", "reused_call_count", "missing_usage_call_count"):
            with self.subTest(field=field):
                self._write_complete_arm()
                summary = json.loads(summary_path.read_text(encoding="utf-8"))
                summary[field] = 1
                self._write_json(summary_path, summary)
                self.cli_result["agent_usage"] = summary

                index = build_artifact_index("control", self.root, cli_result=self.cli_result)

                self.assertFalse(index.valid)
                self.assertTrue(any(field in reason for reason in index.invalid_reasons))

    def test_usage_stage_elapsed_and_run_identity_mismatches_invalidate_arm(self) -> None:
        summary_path = self.root / "logs/agent-runs/run-control/summary.json"
        usage_path = self.root / "logs/agent-runs/run-control/usage.jsonl"
        mutations = (
            ("row run_id", lambda summary, row: row.update({"run_id": "another-run"})),
            (
                "token_usage_by_stage",
                lambda summary, row: summary.update(
                    {"token_usage_by_stage": {"review": {"total_tokens": 999}}}
                ),
            ),
            (
                "elapsed_seconds_total",
                lambda summary, row: summary.update({"elapsed_seconds_total": 99.0}),
            ),
            (
                "elapsed_seconds_by_stage",
                lambda summary, row: summary.update(
                    {"elapsed_seconds_by_stage": {"review": 99.0}}
                ),
            ),
        )
        for label, mutate in mutations:
            with self.subTest(label=label):
                self._write_complete_arm()
                summary = json.loads(summary_path.read_text(encoding="utf-8"))
                row = json.loads(usage_path.read_text(encoding="utf-8"))
                mutate(summary, row)
                self._write_json(summary_path, summary)
                usage_path.write_text(json.dumps(row) + "\n", encoding="utf-8")
                self.cli_result["agent_usage"] = summary

                index = build_artifact_index("control", self.root, cli_result=self.cli_result)

                self.assertFalse(index.valid)
                self.assertTrue(any(label in reason for reason in index.invalid_reasons))

    def test_wrong_model_or_missing_raw_log_invalidates_arm(self) -> None:
        usage_path = self.root / "logs/agent-runs/run-control/usage.jsonl"
        usage = json.loads(usage_path.read_text(encoding="utf-8"))
        usage["model"] = "wrong-model"
        usage_path.write_text(json.dumps(usage) + "\n", encoding="utf-8")

        wrong_model = build_artifact_index("control", self.root, cli_result=self.cli_result)
        self.assertFalse(wrong_model.valid)
        self.assertTrue(any("gpt-5.6-sol" in reason for reason in wrong_model.invalid_reasons))

        self._write_complete_arm()
        raw_stdout = self.root / "logs/agent-runs/run-control/events/001-review.jsonl"
        raw_stdout.unlink()
        missing_log = build_artifact_index("control", self.root, cli_result=self.cli_result)
        self.assertFalse(missing_log.valid)
        self.assertTrue(any("raw_stdout_path" in reason for reason in missing_log.invalid_reasons))

    def test_usage_path_escape_and_symlink_fail_closed(self) -> None:
        usage_path = self.root / "logs/agent-runs/run-control/usage.jsonl"
        usage = json.loads(usage_path.read_text(encoding="utf-8"))
        usage["raw_stdout_path"] = "../outside.jsonl"
        usage_path.write_text(json.dumps(usage) + "\n", encoding="utf-8")

        escaped = build_artifact_index("control", self.root, cli_result=self.cli_result)
        self.assertFalse(escaped.valid)
        self.assertTrue(any("escapes arm root" in reason for reason in escaped.invalid_reasons))

        self._write_complete_arm()
        raw_stdout = self.root / "logs/agent-runs/run-control/events/001-review.jsonl"
        target = self.root / "outside.jsonl"
        target.write_text("outside\n", encoding="utf-8")
        raw_stdout.unlink()
        os.symlink(target, raw_stdout)
        symlinked = build_artifact_index("control", self.root, cli_result=self.cli_result)
        self.assertFalse(symlinked.valid)
        self.assertTrue(any("symlink" in reason for reason in symlinked.invalid_reasons))


if __name__ == "__main__":
    unittest.main()
