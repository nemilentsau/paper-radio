import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from paper_radio.episodes.audio_review import write_audio_review_template
from paper_radio.episodes.audit import audit_episodes, validate_episode_artifacts
from paper_radio.episodes.audit_capsule import finalize_audit_capsule, validate_audit_capsule
from tests.test_audit_capsule import AuditCapsuleFixture

REVIEWED_PAPER_IDS = [
    "arxiv-2607.00001",
    "arxiv-2607.00002",
    "arxiv-2607.00003",
]


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def write_valid_committed_episode(
    root: Path,
    *,
    selection_rationale: str | None = None,
    slug: str = "01_frontier_ml_roundup",
) -> tuple[Path, AuditCapsuleFixture]:
    fixture = AuditCapsuleFixture(root, REVIEWED_PAPER_IDS, selected_count=2)
    episode_path = root / "episodes" / "2026-07-10" / slug
    if episode_path != fixture.episode:
        episode_path.mkdir(parents=True, exist_ok=True)
        fixture.selection_path.replace(episode_path / "episode_selection.json")
        fixture.episode.rmdir()
        fixture.episode = episode_path
        fixture.selection_path = episode_path / "episode_selection.json"
    if selection_rationale is not None:
        selection = fixture.selection()
        selection["selection_rationale"] = selection_rationale
        fixture.write_selection(selection)
    fixture.stage()
    fixture.write_downstream()
    usage_summary, usage_path = fixture.usage()
    finalize_audit_capsule(
        fixture.root,
        fixture.episode.relative_to(fixture.root),
        usage_summary,
        usage_path,
        "codex",
    )

    for runtime_path in (
        root / "agent_jobs" / "manifests",
        root / "data" / "papers",
        root / "data" / "reviews",
        root / "logs",
    ):
        shutil.rmtree(runtime_path, ignore_errors=True)
    for relative_path in (
        "episode_selection.json",
        "script.json",
        "memory_card_selection.json",
        "memory_update.json",
    ):
        (fixture.episode / relative_path).unlink(missing_ok=True)

    if (root / "agent_jobs").exists() and not any((root / "agent_jobs").iterdir()):
        (root / "agent_jobs").rmdir()
    return fixture.episode, fixture


class EpisodeAuditTest(unittest.TestCase):
    def test_committed_capsule_validates_without_runtime_job_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_path, _ = write_valid_committed_episode(root)

            self.assertFalse((root / "agent_jobs" / "manifests").exists())
            self.assertFalse((root / "data" / "papers").exists())
            self.assertFalse((root / "data" / "reviews").exists())

            report = validate_episode_artifacts(root, episode_path.relative_to(root))

            self.assertEqual(report.status, "ok")
            self.assertEqual(report.errors, [])
            self.assertEqual(report.paper_count, 2)
            self.assertEqual(len(report.warnings), 1)
            self.assertIn("audio_review.json is missing", report.warnings[0])
            self.assertNotIn("job", report.warnings[0])

    def test_audit_episodes_validates_committed_capsule_without_runtime_job_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write_valid_committed_episode(root)

            reports = audit_episodes(root)

            self.assertEqual(len(reports), 1)
            self.assertEqual(reports[0].status, "ok")
            self.assertEqual(reports[0].errors, [])
            self.assertEqual(reports[0].paper_count, 2)

    def test_audit_episodes_invalid_prior_manifest_does_not_contaminate_valid_repeat_history(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            valid_episode, _ = write_valid_committed_episode(root)
            invalid_episode = root / "episodes" / "2026-07-09" / "01_incomplete"
            write_json(
                invalid_episode / "manifest.json",
                {
                    "episode_id": "episode-2026-07-09-01-incomplete",
                    "title": "Incomplete episode",
                    "episode_type": "frontier_ml_roundup",
                    "paper_ids": [REVIEWED_PAPER_IDS[0]],
                },
            )

            reports = audit_episodes(root)
            direct_report = validate_episode_artifacts(root, valid_episode)

            report_by_path = {report.episode_path: report for report in reports}
            valid_report = report_by_path[valid_episode.relative_to(root).as_posix()]
            invalid_report = report_by_path[invalid_episode.relative_to(root).as_posix()]
            self.assertEqual(valid_report.status, "ok")
            self.assertEqual(valid_report.errors, [])
            self.assertEqual(valid_report.paper_count, 2)
            self.assertEqual(len(valid_report.warnings), 1)
            self.assertEqual(direct_report.status, "ok")
            self.assertEqual(direct_report.errors, [])
            self.assertEqual(invalid_report.status, "error")
            self.assertTrue(any("audit/candidate_universe.json is missing" in error for error in invalid_report.errors))

    def test_audit_episodes_non_object_manifest_is_isolated_to_its_report(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            valid_episode, _ = write_valid_committed_episode(root)
            malformed_episode = root / "episodes" / "2026-07-09" / "01_malformed"
            write_json(malformed_episode / "manifest.json", ["not", "an", "object"])

            reports = audit_episodes(root)
            direct_report = validate_episode_artifacts(root, valid_episode)

            report_by_path = {report.episode_path: report for report in reports}
            valid_report = report_by_path[valid_episode.relative_to(root).as_posix()]
            malformed_report = report_by_path[malformed_episode.relative_to(root).as_posix()]
            self.assertEqual(valid_report.status, "ok")
            self.assertEqual(valid_report.errors, [])
            self.assertEqual(direct_report.status, "ok")
            self.assertEqual(direct_report.errors, [])
            self.assertEqual(malformed_report.status, "error")
            self.assertEqual(malformed_report.paper_count, 0)
            self.assertTrue(any("manifest.json must contain an object" in error for error in malformed_report.errors))

    def test_malformed_json_manifest_is_isolated_for_batch_and_direct_audit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            malformed_episode = root / "episodes" / "2026-07-09" / "01_malformed"
            manifest_path = malformed_episode / "manifest.json"
            manifest_path.parent.mkdir(parents=True, exist_ok=True)
            manifest_path.write_text("{not-json", encoding="utf-8")

            reports = audit_episodes(root)
            direct_report = validate_episode_artifacts(root, malformed_episode)

            self.assertEqual(len(reports), 1)
            for report in (reports[0], direct_report):
                self.assertEqual(report.status, "error")
                self.assertEqual(report.paper_count, 0)
                self.assertTrue(
                    any(
                        manifest_path.relative_to(root).as_posix() in error
                        and "valid JSON" in error
                        for error in report.errors
                    ),
                    report.errors,
                )

    def test_each_required_capsule_file_is_reported_when_missing(self) -> None:
        missing_cases = (
            ("candidate-universe", "audit/candidate_universe.json", "audit/candidate_universe.json"),
            ("reviewed-papers", "audit/reviewed_papers.json", "audit/reviewed_papers.json"),
            ("selection", "audit/episode_selection.json", "audit/episode_selection.json"),
            ("receipt", "audit/run_receipt.json", "audit/run_receipt.json"),
            *(
                (
                    f"review-{paper_id}",
                    f"audit/reviews/{paper_id}.json",
                    f"audit review for {paper_id}",
                )
                for paper_id in REVIEWED_PAPER_IDS
            ),
        )
        for name, relative_path, expected_evidence in missing_cases:
            with self.subTest(case=name), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                episode_path, _ = write_valid_committed_episode(root)
                (episode_path / relative_path).unlink()

                report = validate_episode_artifacts(root, episode_path)

                self.assertEqual(report.status, "error")
                self.assertTrue(
                    any(expected_evidence in error for error in report.errors),
                    report.errors,
                )

    def test_corrupt_committed_review_names_the_durable_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_path, _ = write_valid_committed_episode(root)
            paper_id = REVIEWED_PAPER_IDS[0]
            review_path = episode_path / "audit" / "reviews" / f"{paper_id}.json"
            review_path.write_text("{not-json", encoding="utf-8")

            report = validate_episode_artifacts(root, episode_path)

            self.assertEqual(report.status, "error")
            self.assertTrue(
                any(f"audit review for {paper_id}" in error and "valid JSON" in error for error in report.errors),
                report.errors,
            )

    def test_manifest_selection_order_mismatch_fails_closed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_path, _ = write_valid_committed_episode(root)
            manifest_path = episode_path / "manifest.json"
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest["paper_ids"] = list(reversed(manifest["paper_ids"]))
            write_json(manifest_path, manifest)

            report = validate_episode_artifacts(root, episode_path)

            self.assertEqual(report.status, "error")
            self.assertEqual(report.paper_count, 0)
            self.assertTrue(
                any(
                    "manifest paper_ids must exactly equal selection selected IDs in order" in error
                    for error in report.errors
                ),
                report.errors,
            )

    def test_fifo_durable_selection_returns_non_regular_error_without_blocking(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_path, _ = write_valid_committed_episode(root)
            selection_path = episode_path / "audit" / "episode_selection.json"
            selection_path.unlink()
            os.mkfifo(selection_path)

            command = [
                sys.executable,
                "-c",
                (
                    "import json, sys; "
                    "from pathlib import Path; "
                    "from paper_radio.episodes.audit import validate_episode_artifacts; "
                    "report = validate_episode_artifacts(Path(sys.argv[1]), sys.argv[2]); "
                    "print(json.dumps(report.to_dict()))"
                ),
                str(root),
                episode_path.relative_to(root).as_posix(),
            ]
            try:
                completed = subprocess.run(
                    command,
                    check=True,
                    capture_output=True,
                    text=True,
                    timeout=2,
                )
            except subprocess.TimeoutExpired:
                self.fail("validate_episode_artifacts blocked while reading a FIFO selection")

            report = json.loads(completed.stdout)
            self.assertEqual(report["status"], "error")
            self.assertEqual(report["paper_count"], 0)
            self.assertTrue(
                any(
                    "audit/episode_selection.json must be a regular file" in error
                    for error in report["errors"]
                ),
                report["errors"],
            )

    def test_large_valid_durable_selection_preserves_selected_paper_count(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_path, _ = write_valid_committed_episode(
                root,
                selection_rationale=(
                    "This evidence-backed comparison remains concrete and editorially useful. "
                    * 20_000
                ),
            )

            self.assertGreater(
                (episode_path / "audit" / "episode_selection.json").stat().st_size,
                1024 * 1024,
            )
            self.assertEqual(
                validate_audit_capsule(root, episode_path.relative_to(root)),
                [],
            )

            report = validate_episode_artifacts(root, episode_path)

            self.assertEqual(report.status, "ok")
            self.assertEqual(report.errors, [])
            self.assertEqual(report.paper_count, 2)

    def test_malformed_manifest_paper_ids_fail_closed(self) -> None:
        for malformed in (
            None,
            "arxiv-2607.00001",
            {"paper": "arxiv-2607.00001"},
            [True],
            ["arxiv-2607.00001", "arxiv-2607.00001"],
        ):
            with self.subTest(value=malformed), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                episode_path, _ = write_valid_committed_episode(root)
                manifest_path = episode_path / "manifest.json"
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                manifest["paper_ids"] = malformed
                write_json(manifest_path, manifest)

                report = validate_episode_artifacts(root, episode_path)

                self.assertEqual(report.status, "error")
                self.assertEqual(report.paper_count, 0)
                self.assertTrue(any("manifest" in error and "paper_ids" in error for error in report.errors))

    def test_missing_downstream_committed_artifact_remains_an_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_path, _ = write_valid_committed_episode(root)
            (episode_path / "episode_angle.json").unlink()

            report = validate_episode_artifacts(root, episode_path)

            self.assertEqual(report.status, "error")
            self.assertEqual(report.paper_count, 2)
            self.assertTrue(any("episode_angle.json is missing" in error for error in report.errors), report.errors)

    def test_repeat_policy_validation_is_preserved(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            prior_episode, _ = write_valid_committed_episode(root, slug="00_prior_frontier_ml_roundup")
            episode_path, _ = write_valid_committed_episode(root)
            (prior_episode / "episode_angle.json").unlink()

            prior_report = validate_episode_artifacts(root, prior_episode)
            report = validate_episode_artifacts(root, episode_path)

            self.assertEqual(prior_report.paper_count, 2)
            self.assertTrue(any("episode_angle.json is missing" in error for error in prior_report.errors))
            self.assertEqual(report.status, "error")
            self.assertTrue(
                any("repeated papers without repeat_paper_policy" in error for error in report.errors),
                report.errors,
            )

    def test_zero_count_prior_episode_identity_does_not_contaminate_repeat_history(self) -> None:
        for episode_id in (None, "   "):
            with self.subTest(episode_id=episode_id), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                prior_episode, _ = write_valid_committed_episode(
                    root,
                    slug="00_prior_frontier_ml_roundup",
                )
                episode_path, _ = write_valid_committed_episode(root)
                prior_manifest_path = prior_episode / "manifest.json"
                prior_manifest = json.loads(prior_manifest_path.read_text(encoding="utf-8"))
                if episode_id is None:
                    prior_manifest.pop("episode_id")
                else:
                    prior_manifest["episode_id"] = episode_id
                write_json(prior_manifest_path, prior_manifest)

                prior_report = validate_episode_artifacts(root, prior_episode)
                report = validate_episode_artifacts(root, episode_path)

                self.assertEqual(prior_report.paper_count, 0)
                self.assertTrue(any("manifest is missing episode_id" in error for error in prior_report.errors))
                self.assertFalse(
                    any("repeated papers without repeat_paper_policy" in error for error in report.errors),
                    report.errors,
                )

    def test_validate_episode_artifacts_requires_audio_review_when_requested(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_path, _ = write_valid_committed_episode(root)

            report = validate_episode_artifacts(root, episode_path, require_audio_review=True)

            self.assertEqual(report.status, "error")
            self.assertTrue(any("audio_review.json is missing" in error for error in report.errors))
            self.assertEqual(report.warnings, [])

    def test_validate_episode_artifacts_accepts_audio_review_template(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            episode_path, _ = write_valid_committed_episode(root)
            write_audio_review_template(root, episode_path)

            report = validate_episode_artifacts(root, episode_path)

            self.assertEqual(report.status, "ok")
            self.assertEqual(report.paper_count, 2)
            self.assertEqual(report.warnings, [])


if __name__ == "__main__":
    unittest.main()
