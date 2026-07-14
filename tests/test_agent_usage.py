import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from paper_radio.agents.contracts import CODEX_MODEL
from paper_radio.agents.usage import (
    AgentUsageRecorder,
    activate_agent_usage,
    active_agent_usage,
    parse_codex_usage,
    record_reused_job,
)


class ParseCodexUsageTests(unittest.TestCase):
    def test_last_valid_completed_turn_usage_is_returned_from_mixed_jsonl(self) -> None:
        stdout = "\n".join(
            [
                "Codex startup noise",
                json.dumps(
                    {
                        "type": "turn.completed",
                        "usage": {"input_tokens": 10, "cached_input_tokens": 2},
                    }
                ),
                "{malformed-json",
                json.dumps({"type": "item.completed", "usage": {"input_tokens": 99}}),
                json.dumps(
                    {
                        "type": "turn.completed",
                        "usage": {
                            "input_tokens": 15,
                            "output_tokens": 3,
                            "custom_counter": 7,
                            "zero_counter": 0,
                        },
                    }
                ),
            ]
        )

        self.assertEqual(
            parse_codex_usage(stdout),
            {"input_tokens": 15, "output_tokens": 3, "custom_counter": 7, "zero_counter": 0},
        )

    def test_missing_or_malformed_usage_is_not_captured(self) -> None:
        cases = [
            "",
            "not-json",
            json.dumps({"type": "turn.completed"}),
            json.dumps({"type": "turn.completed", "usage": None}),
            json.dumps({"type": "turn.completed", "usage": []}),
        ]

        for stdout in cases:
            with self.subTest(stdout=stdout):
                self.assertIsNone(parse_codex_usage(stdout))

    def test_empty_usage_mapping_is_not_captured(self) -> None:
        stdout = json.dumps({"type": "turn.completed", "usage": {}})

        self.assertIsNone(parse_codex_usage(stdout))

    def test_invalid_usage_counters_are_not_captured(self) -> None:
        invalid_values = [True, False, -1, "4", 1.5, None]

        for value in invalid_values:
            with self.subTest(value=value):
                stdout = json.dumps(
                    {
                        "type": "turn.completed",
                        "usage": {"input_tokens": 10, "bad_counter": value},
                    }
                )
                self.assertIsNone(parse_codex_usage(stdout))


class AgentUsageRecorderTests(unittest.TestCase):
    def test_snapshot_rejects_symlinked_output_components_without_external_writes(self) -> None:
        cases = ("logs", "agent-runs", "run-id", "usage-target", "summary-target")
        for case in cases:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as temporary_directory:
                container = Path(temporary_directory)
                root = (container / "project").resolve()
                root.mkdir()
                staging_root = root / ".paper-radio" / "staging" / "daily-run"
                staging_root.mkdir(parents=True)
                external = container / "external"
                external.mkdir()
                recorder = AgentUsageRecorder(root)
                original_usage = recorder.usage_log_path.read_bytes()

                snapshot_logs = staging_root / "logs"
                snapshot_agent_runs = snapshot_logs / "agent-runs"
                snapshot_run_dir = snapshot_agent_runs / recorder.run_id
                target_name: str | None = None
                if case == "logs":
                    snapshot_logs.symlink_to(external, target_is_directory=True)
                elif case == "agent-runs":
                    snapshot_logs.mkdir()
                    snapshot_agent_runs.symlink_to(external, target_is_directory=True)
                elif case == "run-id":
                    snapshot_agent_runs.mkdir(parents=True)
                    snapshot_run_dir.symlink_to(external, target_is_directory=True)
                else:
                    snapshot_run_dir.mkdir(parents=True)
                    target_name = "usage.jsonl" if case == "usage-target" else "summary.json"
                    external_target = external / target_name
                    external_target.write_bytes(b"outside sentinel")
                    (snapshot_run_dir / target_name).symlink_to(external_target)

                with self.assertRaisesRegex(ValueError, "usage snapshot"):
                    recorder.snapshot_for_project(staging_root)

                self.assertEqual(recorder.usage_log_path.read_bytes(), original_usage)
                if case.endswith("target"):
                    assert target_name is not None
                    self.assertEqual((external / target_name).read_bytes(), b"outside sentinel")
                    if case == "summary-target":
                        self.assertFalse((snapshot_run_dir / "usage.jsonl").exists())
                else:
                    self.assertEqual(list(external.iterdir()), [])

    def test_snapshot_atomic_failure_preserves_existing_files_and_cleans_temporaries(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory).resolve()
            staging_root = root / ".paper-radio" / "staging" / "daily-run"
            staging_root.mkdir(parents=True)
            manifest_path = root / "agent_jobs" / "manifests" / "reviews.jsonl"
            recorder = AgentUsageRecorder(root)
            job = {
                "job_id": "review-arxiv-1234.5678",
                "kind": "review",
                "output_path": "data/reviews/arxiv-1234.5678.json",
            }
            recorder.record_reused_job(job=job, manifest_path=manifest_path, agent="codex")
            _, usage_path = recorder.snapshot_for_project(staging_root)
            summary_path = usage_path.with_name("summary.json")
            original_usage = usage_path.read_bytes()
            original_summary = summary_path.read_bytes()

            _, repeated_usage_path = recorder.snapshot_for_project(staging_root)
            self.assertEqual(repeated_usage_path, usage_path)
            self.assertEqual(usage_path.read_bytes(), original_usage)
            self.assertEqual(summary_path.read_bytes(), original_summary)

            recorder.record_executed_job(
                job=job,
                manifest_path=manifest_path,
                agent="codex",
                model=CODEX_MODEL,
                stdout="",
                stderr="",
                returncode=0,
                elapsed_seconds=1.0,
            )
            with (
                patch.object(os, "replace", side_effect=OSError("injected atomic replace failure")),
                self.assertRaisesRegex(OSError, "injected atomic replace failure"),
            ):
                recorder.snapshot_for_project(staging_root)

            self.assertEqual(usage_path.read_bytes(), original_usage)
            self.assertEqual(summary_path.read_bytes(), original_summary)
            self.assertEqual(list(usage_path.parent.glob(".*.tmp")), [])

    def test_absolute_contract_manifest_is_not_suffix_normalized_and_snapshot_rejects_it(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            container = Path(temporary_directory)
            root = (container / "project").resolve()
            external = (container / "external").resolve()
            root.mkdir()
            external_manifest = external / "agent_jobs" / "manifests" / "reviews.jsonl"
            external_manifest.parent.mkdir(parents=True)
            job = {
                "job_id": "review-arxiv-1234.5678",
                "kind": "review",
                "output_path": "data/reviews/arxiv-1234.5678.json",
            }
            external_manifest.write_text(json.dumps(job) + "\n", encoding="utf-8")
            recorder = AgentUsageRecorder(root)

            record = recorder.record_executed_job(
                job=job,
                manifest_path=external_manifest,
                agent="codex",
                model=CODEX_MODEL,
                stdout="",
                stderr="",
                returncode=0,
                elapsed_seconds=1.0,
            )

            self.assertEqual(record["manifest_path"], external_manifest.as_posix())
            staging_root = root / ".paper-radio" / "staging" / "daily-run"
            staging_root.mkdir(parents=True)
            with self.assertRaisesRegex(ValueError, "escapes recorder and staged projects"):
                recorder.snapshot_for_project(staging_root)

    def test_contract_manifest_suffix_lookalikes_keep_their_actual_internal_paths(self) -> None:
        lookalikes = (
            Path("unrelated/agent_jobs/manifests/reviews.jsonl"),
            Path(".paper-radio/staging/bad run/agent_jobs/manifests/reviews.jsonl"),
            Path(".paper-radio/staging/daily-run/nested/agent_jobs/manifests/reviews.jsonl"),
        )
        for relative_manifest in lookalikes:
            with self.subTest(path=relative_manifest), tempfile.TemporaryDirectory() as temporary_directory:
                root = Path(temporary_directory).resolve()
                recorder = AgentUsageRecorder(root)
                record = recorder.record_reused_job(
                    job={
                        "job_id": "review-arxiv-1234.5678",
                        "kind": "review",
                        "output_path": "data/reviews/arxiv-1234.5678.json",
                    },
                    manifest_path=root / relative_manifest,
                    agent="codex",
                )

                assert record is not None
                self.assertEqual(record["manifest_path"], relative_manifest.as_posix())

    def test_records_durable_statuses_logs_and_summary_aggregates(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory).resolve()
            manifest_path = root / "agent_jobs" / "manifests" / "reviews.jsonl"
            job = {
                "job_id": "review-arxiv-1234.5678",
                "kind": "review",
                "output_path": "data/reviews/arxiv-1234.5678.json",
            }
            other_job = {
                "job_id": "episode-dossier",
                "kind": "source_dossier",
                "output_path": "episodes/episode/script.json",
            }
            reused_job = {
                "job_id": "candidate-shortlist",
                "kind": "candidate_shortlist",
                "output_path": "data/triage/shortlists/current.json",
            }
            manifest_path.parent.mkdir(parents=True)
            manifest_path.write_text(
                "\n".join([json.dumps(job), json.dumps(other_job), json.dumps(reused_job)]) + "\n",
                encoding="utf-8",
            )
            recorder = AgentUsageRecorder(root)
            captured_stdout = "\n".join(
                [
                    json.dumps({"type": "thread.started"}),
                    json.dumps(
                        {
                            "type": "turn.completed",
                            "usage": {
                                "input_tokens": 100,
                                "output_tokens": 20,
                                "cached_input_tokens": 40,
                                "novel_counter": 3,
                            },
                        }
                    ),
                ]
            )

            first = recorder.record_executed_job(
                job=job,
                manifest_path=manifest_path,
                agent="codex",
                model="gpt-test",
                stdout=captured_stdout,
                stderr="first warning\n",
                returncode=0,
                elapsed_seconds=1.25,
            )
            partial_summary = json.loads(recorder.summary_path.read_text(encoding="utf-8"))
            self.assertEqual(partial_summary["call_count"], 1)
            self.assertEqual(partial_summary["token_usage_totals"]["input_tokens"], 100)
            failed = recorder.record_executed_job(
                job=job,
                manifest_path=manifest_path,
                agent="codex",
                model="gpt-test",
                stdout=json.dumps({"type": "turn.failed", "error": "boom"}),
                stderr="boom\n",
                returncode=7,
                elapsed_seconds=2.5,
            )
            claude = recorder.record_executed_job(
                job=other_job,
                manifest_path=manifest_path,
                agent="claude",
                model="claude-test",
                stdout="Claude result\n",
                stderr="",
                returncode=0,
                elapsed_seconds=3.0,
            )
            with activate_agent_usage(recorder):
                self.assertIs(active_agent_usage(), recorder)
                record_reused_job(root, manifest_path, reused_job["job_id"], "codex")
                record_reused_job(root, manifest_path, reused_job["job_id"], "codex")
            self.assertIsNone(active_agent_usage())
            second = recorder.record_executed_job(
                job=job,
                manifest_path=manifest_path,
                agent="codex",
                model="gpt-test",
                stdout=captured_stdout,
                stderr="",
                returncode=0,
                elapsed_seconds=0.75,
            )

            rows = [json.loads(line) for line in recorder.usage_log_path.read_text(encoding="utf-8").splitlines()]
            summary = json.loads(recorder.summary_path.read_text(encoding="utf-8"))

            self.assertEqual(len(rows), 5)
            self.assertEqual([row["status"] for row in rows], [
                "executed",
                "subprocess_failed",
                "executed",
                "reused",
                "executed",
            ])
            self.assertEqual(first["usage_status"], "captured")
            self.assertEqual(failed["usage_status"], "missing")
            self.assertEqual(claude["usage_status"], "not_available")
            self.assertEqual(claude["usage"], {})
            self.assertEqual(second["usage_status"], "captured")
            self.assertEqual(rows[3]["usage_status"], "reused")
            self.assertEqual(first["usage"]["novel_counter"], 3)
            self.assertEqual(first["kind"], "review")
            self.assertEqual(first["stage"], "review")
            self.assertEqual(first["manifest_path"], "agent_jobs/manifests/reviews.jsonl")
            self.assertEqual(first["output_path"], "data/reviews/arxiv-1234.5678.json")
            self.assertEqual(first["run_id"], recorder.run_id)
            self.assertRegex(first["timestamp"], r"^\d{4}-\d{2}-\d{2}T")
            self.assertNotEqual(first["raw_stdout_path"], second["raw_stdout_path"])
            self.assertEqual((root / first["raw_stdout_path"]).read_text(encoding="utf-8"), captured_stdout)
            self.assertEqual((root / first["raw_stderr_path"]).read_text(encoding="utf-8"), "first warning\n")
            self.assertEqual(summary["run_id"], recorder.run_id)
            self.assertEqual(
                set(summary),
                {
                    "run_id",
                    "usage_log_path",
                    "summary_path",
                    "call_count",
                    "executed_call_count",
                    "failed_call_count",
                    "reused_call_count",
                    "captured_usage_call_count",
                    "missing_usage_call_count",
                    "token_usage_totals",
                    "token_usage_by_stage",
                    "elapsed_seconds_total",
                    "elapsed_seconds_by_stage",
                },
            )
            self.assertEqual(summary["usage_log_path"], str(recorder.usage_log_path.relative_to(root)))
            self.assertEqual(summary["summary_path"], str(recorder.summary_path.relative_to(root)))
            self.assertEqual(summary["call_count"], 5)
            self.assertEqual(summary["executed_call_count"], 4)
            self.assertEqual(summary["failed_call_count"], 1)
            self.assertEqual(summary["reused_call_count"], 1)
            self.assertEqual(summary["captured_usage_call_count"], 2)
            self.assertEqual(summary["missing_usage_call_count"], 1)
            self.assertEqual(
                summary["token_usage_totals"],
                {"input_tokens": 200, "output_tokens": 40, "cached_input_tokens": 80, "novel_counter": 6},
            )
            self.assertEqual(summary["token_usage_by_stage"]["review"], summary["token_usage_totals"])
            self.assertEqual(summary["elapsed_seconds_total"], 7.5)
            self.assertEqual(
                summary["elapsed_seconds_by_stage"],
                {"review": 4.5, "source_dossier": 3.0, "candidate_shortlist": 0.0},
            )

    def test_executed_identity_suppresses_later_reuse_but_not_repeated_execution(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory).resolve()
            manifest_path = root / "agent_jobs" / "manifests" / "reviews.jsonl"
            job = {
                "job_id": "review-arxiv-1234.5678",
                "kind": "review",
                "output_path": "data/reviews/arxiv-1234.5678.json",
            }
            manifest_path.parent.mkdir(parents=True)
            manifest_path.write_text(json.dumps(job) + "\n", encoding="utf-8")
            recorder = AgentUsageRecorder(root)

            recorder.record_executed_job(
                job=job,
                manifest_path=manifest_path,
                agent="codex",
                model=CODEX_MODEL,
                stdout="",
                stderr="",
                returncode=0,
                elapsed_seconds=1.0,
            )
            with activate_agent_usage(recorder):
                reused = record_reused_job(root, manifest_path, job["job_id"], "codex")
            recorder.record_executed_job(
                job=job,
                manifest_path=manifest_path,
                agent="codex",
                model=CODEX_MODEL,
                stdout="",
                stderr="",
                returncode=0,
                elapsed_seconds=2.0,
            )

            rows = [json.loads(line) for line in recorder.usage_log_path.read_text().splitlines()]
            self.assertIsNone(reused)
            self.assertEqual([row["status"] for row in rows], ["executed", "executed"])
            self.assertEqual(recorder.summary.executed_call_count, 2)
            self.assertEqual(recorder.summary.reused_call_count, 0)

    def test_reused_model_and_dedupe_use_agent_contract_and_manifest_identity(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory).resolve()
            first_manifest = root / "agent_jobs" / "manifests" / "first.jsonl"
            second_manifest = root / "agent_jobs" / "manifests" / "second.jsonl"
            job = {
                "job_id": "shared-job-id",
                "kind": "review",
                "output_path": "data/reviews/arxiv-1234.5678.json",
            }
            first_manifest.parent.mkdir(parents=True)
            for manifest_path in (first_manifest, second_manifest):
                manifest_path.write_text(json.dumps(job) + "\n", encoding="utf-8")
            recorder = AgentUsageRecorder(root)

            with activate_agent_usage(recorder):
                first = record_reused_job(root, first_manifest, job["job_id"], "codex")
                second = record_reused_job(root, second_manifest, job["job_id"], "codex")

            self.assertIsNotNone(first)
            self.assertIsNotNone(second)
            assert first is not None
            assert second is not None
            self.assertEqual(first["model"], CODEX_MODEL)
            self.assertEqual(second["model"], CODEX_MODEL)
            self.assertNotEqual(first["manifest_path"], second["manifest_path"])
            self.assertEqual(recorder.summary.reused_call_count, 2)

    def test_reused_claude_job_has_no_pinned_model(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory).resolve()
            manifest_path = root / "agent_jobs" / "manifests" / "reviews.jsonl"
            job = {
                "job_id": "review-arxiv-1234.5678",
                "kind": "review",
                "output_path": "data/reviews/arxiv-1234.5678.json",
            }
            manifest_path.parent.mkdir(parents=True)
            manifest_path.write_text(json.dumps(job) + "\n", encoding="utf-8")
            recorder = AgentUsageRecorder(root)

            with activate_agent_usage(recorder):
                record = record_reused_job(root, manifest_path, job["job_id"], "claude")

            self.assertIsNotNone(record)
            assert record is not None
            self.assertIsNone(record["model"])

    def test_run_ids_are_unique_and_event_names_cannot_escape_the_run_directory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory).resolve()
            first_recorder = AgentUsageRecorder(root)
            second_recorder = AgentUsageRecorder(root)
            self.assertTrue(first_recorder.usage_log_path.is_file())
            self.assertTrue(first_recorder.summary_path.is_file())
            self.assertTrue(first_recorder.events_dir.is_dir())
            hostile_job = {
                "job_id": "../../outside/../hostile job",
                "kind": "review",
                "output_path": str(root / "data" / "result.json"),
            }

            record = first_recorder.record_executed_job(
                job=hostile_job,
                manifest_path=root / "manifest.jsonl",
                agent="codex",
                model=None,
                stdout="",
                stderr="",
                returncode=None,
                elapsed_seconds=0.0,
            )

            self.assertNotEqual(first_recorder.run_id, second_recorder.run_id)
            self.assertIsNotNone(re.fullmatch(r"[A-Za-z0-9._-]+", first_recorder.run_id))
            self.assertEqual(record["status"], "subprocess_failed")
            self.assertEqual(record["output_path"], "data/result.json")
            for key in ("raw_stdout_path", "raw_stderr_path"):
                raw_path = (root / record[key]).resolve()
                self.assertTrue(raw_path.is_relative_to(first_recorder.events_dir.resolve()))
                self.assertTrue(raw_path.is_file())
            self.assertFalse((root / "outside").exists())

    def test_reused_helper_without_active_recorder_is_a_no_op(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory).resolve()

            result = record_reused_job(
                root,
                root / "missing-manifest.jsonl",
                "missing-job",
                "codex",
            )

            self.assertIsNone(result)
            self.assertFalse((root / "logs").exists())


if __name__ == "__main__":
    unittest.main()
