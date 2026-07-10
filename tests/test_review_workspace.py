import json
import os
import shutil
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest import mock

from paper_radio.agents.review_workspace import isolated_review_workspace
from paper_radio.contracts.schemas import REVIEW_SCHEMA


class ReviewWorkspaceTest(unittest.TestCase):
    paper_id = "arxiv-2604.01694"
    metadata_path = Path(f"data/papers/{paper_id}.md")
    fulltext_path = Path(f"data/papers/fulltext/{paper_id}.txt")
    schema_path = Path("agent_jobs/schemas/review-record.schema.json")

    def _review_job(self, *, input_paths: object | None = None) -> dict[str, object]:
        return {
            "job_id": f"review-{self.paper_id}",
            "kind": "review",
            "paper_id": self.paper_id,
            "input_paths": (
                [self.metadata_path.as_posix(), self.fulltext_path.as_posix()]
                if input_paths is None
                else input_paths
            ),
            "output_path": f"data/reviews/{self.paper_id}.json",
        }

    def _write_metadata(self, root: Path) -> None:
        path = root / self.metadata_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# Paper metadata\n", encoding="utf-8")

    def _write_fulltext(self, root: Path) -> None:
        path = root / self.fulltext_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("Full paper text.\n", encoding="utf-8")

    def _write_review_schema(self, root: Path) -> None:
        path = root / self.schema_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(REVIEW_SCHEMA), encoding="utf-8")

    def test_workspace_stages_only_declared_inputs_schema_and_output_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_metadata(root)
            self._write_fulltext(root)
            self._write_review_schema(root)
            unrelated_review = root / "data" / "reviews" / "arxiv-prior.json"
            unrelated_review.parent.mkdir(parents=True, exist_ok=True)
            unrelated_review.write_text('{"paper_id": "arxiv-prior"}', encoding="utf-8")

            with isolated_review_workspace(root, self._review_job()) as workspace:
                workspace_root = workspace.root
                self.assertNotEqual(workspace.root, root)
                self.assertNotIn(root.resolve(), workspace.root.resolve().parents)
                staged_files = sorted(
                    path.relative_to(workspace.root).as_posix()
                    for path in workspace.root.rglob("*")
                    if path.is_file()
                )
                self.assertEqual(
                    staged_files,
                    sorted(
                        [
                            self.metadata_path.as_posix(),
                            self.fulltext_path.as_posix(),
                            self.schema_path.as_posix(),
                        ]
                    ),
                )
                self.assertTrue((workspace.root / "data" / "reviews").is_dir())
                self.assertFalse((workspace.root / "data" / "reviews" / "arxiv-prior.json").exists())
                self.assertEqual(workspace.output_relative_path, Path(str(self._review_job()["output_path"])))
                self.assertEqual(workspace.canonical_output_path, root.resolve() / workspace.output_relative_path)
                self.assertEqual(workspace.staged_output_path, workspace.root / workspace.output_relative_path)

            self.assertFalse(workspace_root.exists())

    def test_workspace_created_inside_project_root_is_rejected_and_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_metadata(root)
            self._write_fulltext(root)
            self._write_review_schema(root)
            workspace_root = root / "forced-review-workspace"
            workspace_root.mkdir()

            with mock.patch(
                "paper_radio.agents.review_workspace.tempfile.mkdtemp",
                return_value=str(workspace_root),
            ):
                with self.assertRaisesRegex(ValueError, "outside project root|outside repository"):
                    with isolated_review_workspace(root, self._review_job()):
                        self.fail("workspace should not be yielded")

            self.assertFalse(workspace_root.exists())

    def test_parent_escape_is_rejected_as_not_project_relative(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_review_schema(root)

            with self.assertRaisesRegex(ValueError, "project-relative"):
                with isolated_review_workspace(root, self._review_job(input_paths=["../secret.txt"])):
                    self.fail("workspace should not be yielded")

    def test_symlink_resolving_outside_project_root_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "project"
            root.mkdir()
            outside_file = base / "secret.txt"
            outside_file.write_text("secret", encoding="utf-8")
            declared_path = root / "data" / "papers" / "linked.txt"
            declared_path.parent.mkdir(parents=True)
            declared_path.symlink_to(outside_file)
            self._write_review_schema(root)

            with self.assertRaisesRegex(ValueError, "outside project root"):
                with isolated_review_workspace(root, self._review_job(input_paths=["data/papers/linked.txt"])):
                    self.fail("workspace should not be yielded")

    def test_missing_declared_input_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "project"
            root.mkdir()
            self._write_metadata(root)
            self._write_review_schema(root)
            workspace_root = base / "forced-review-workspace"
            workspace_root.mkdir()

            with mock.patch(
                "paper_radio.agents.review_workspace.tempfile.mkdtemp",
                return_value=str(workspace_root),
            ):
                with self.assertRaisesRegex(ValueError, "missing file"):
                    with isolated_review_workspace(root, self._review_job()):
                        self.fail("workspace should not be yielded")

            self.assertFalse(workspace_root.exists())

    def test_declared_directory_is_rejected_as_a_missing_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_metadata(root)
            (root / self.fulltext_path).mkdir(parents=True)
            self._write_review_schema(root)

            with self.assertRaisesRegex(ValueError, "missing file"):
                with isolated_review_workspace(root, self._review_job()):
                    self.fail("workspace should not be yielded")

    def test_empty_input_paths_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_review_schema(root)

            with self.assertRaisesRegex(ValueError, "non-empty list"):
                with isolated_review_workspace(root, self._review_job(input_paths=[])):
                    self.fail("workspace should not be yielded")

    def test_missing_output_path_is_rejected_as_not_project_relative(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_metadata(root)
            self._write_fulltext(root)
            self._write_review_schema(root)
            job = self._review_job()
            del job["output_path"]

            with self.assertRaisesRegex(ValueError, "non-empty project-relative path"):
                with isolated_review_workspace(root, job):
                    self.fail("workspace should not be yielded")

    def test_non_string_declared_input_is_rejected_as_not_project_relative(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_review_schema(root)

            with self.assertRaisesRegex(ValueError, "non-empty project-relative path"):
                with isolated_review_workspace(root, self._review_job(input_paths=[123])):
                    self.fail("workspace should not be yielded")

    def test_cleanup_failure_logs_without_masking_published_work_under_warnings_as_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root = base / "project"
            root.mkdir()
            self._write_metadata(root)
            self._write_fulltext(root)
            self._write_review_schema(root)
            canonical_output_path = root / str(self._review_job()["output_path"])
            canonical_output_path.parent.mkdir(parents=True, exist_ok=True)
            canonical_output_path.write_bytes(b"old review\n")
            workspace_root = base / "forced-review-workspace"
            workspace_root.mkdir()

            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("error")
                    try:
                        with self.assertLogs("paper_radio.agents.review_workspace", level="WARNING") as captured:
                            with (
                                mock.patch(
                                    "paper_radio.agents.review_workspace.tempfile.mkdtemp",
                                    return_value=str(workspace_root),
                                ),
                                mock.patch(
                                    "paper_radio.agents.review_workspace.shutil.rmtree",
                                    side_effect=OSError("cleanup denied"),
                                ),
                            ):
                                with isolated_review_workspace(root, self._review_job()) as workspace:
                                    workspace.staged_output_path.write_bytes(b"new validated review\n")
                                    workspace.publish()
                    except RuntimeWarning as error:
                        self.fail(f"cleanup warning escaped as an exception: {error}")

                self.assertEqual(canonical_output_path.read_bytes(), b"new validated review\n")
                self.assertTrue(workspace_root.exists())
                self.assertIn("cleanup denied", "\n".join(captured.output))
            finally:
                if workspace_root.exists():
                    shutil.rmtree(workspace_root)

            self.assertFalse(workspace_root.exists())

    def test_publish_atomically_replaces_existing_canonical_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_metadata(root)
            self._write_fulltext(root)
            self._write_review_schema(root)
            canonical_output_path = root / str(self._review_job()["output_path"])
            canonical_output_path.parent.mkdir(parents=True, exist_ok=True)
            canonical_output_path.write_bytes(b"old review\n")

            with isolated_review_workspace(root, self._review_job()) as workspace:
                workspace.staged_output_path.write_bytes(b"new validated review\n")
                workspace.publish()

            self.assertEqual(canonical_output_path.read_bytes(), b"new validated review\n")
            self.assertEqual(list(canonical_output_path.parent.glob(".*.tmp")), [])

    def test_publish_without_staged_output_preserves_existing_canonical_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_metadata(root)
            self._write_fulltext(root)
            self._write_review_schema(root)
            canonical_output_path = root / str(self._review_job()["output_path"])
            canonical_output_path.parent.mkdir(parents=True, exist_ok=True)
            canonical_output_path.write_bytes(b"old review\n")

            with isolated_review_workspace(root, self._review_job()) as workspace:
                with self.assertRaises(FileNotFoundError):
                    workspace.publish()

            self.assertEqual(canonical_output_path.read_bytes(), b"old review\n")
            self.assertEqual(list(canonical_output_path.parent.glob(".*.tmp")), [])

    def test_publish_close_failure_preserves_existing_canonical_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_metadata(root)
            self._write_fulltext(root)
            self._write_review_schema(root)
            canonical_output_path = root / str(self._review_job()["output_path"])
            canonical_output_path.parent.mkdir(parents=True, exist_ok=True)
            canonical_output_path.write_bytes(b"old review\n")

            with isolated_review_workspace(root, self._review_job()) as workspace:
                workspace.staged_output_path.write_bytes(b"new validated review\n")
                real_close = os.close

                def close_then_fail(descriptor: int) -> None:
                    real_close(descriptor)
                    raise OSError("close denied")

                with mock.patch(
                    "paper_radio.agents.review_workspace.os.close",
                    side_effect=close_then_fail,
                ):
                    with self.assertRaisesRegex(OSError, "close denied"):
                        workspace.publish()

            self.assertEqual(canonical_output_path.read_bytes(), b"old review\n")
            self.assertEqual(list(canonical_output_path.parent.glob(".*.tmp")), [])

    def test_publish_replace_failure_preserves_existing_canonical_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_metadata(root)
            self._write_fulltext(root)
            self._write_review_schema(root)
            canonical_output_path = root / str(self._review_job()["output_path"])
            canonical_output_path.parent.mkdir(parents=True, exist_ok=True)
            canonical_output_path.write_bytes(b"old review\n")

            with isolated_review_workspace(root, self._review_job()) as workspace:
                workspace.staged_output_path.write_bytes(b"new validated review\n")
                with mock.patch(
                    "paper_radio.agents.review_workspace.Path.replace",
                    side_effect=OSError("replace denied"),
                ):
                    with self.assertRaisesRegex(OSError, "replace denied"):
                        workspace.publish()

            self.assertEqual(canonical_output_path.read_bytes(), b"old review\n")
            self.assertEqual(list(canonical_output_path.parent.glob(".*.tmp")), [])
