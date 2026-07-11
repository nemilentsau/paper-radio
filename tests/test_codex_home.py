import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from paper_radio.agents import codex_home
from paper_radio.agents.codex_home import isolated_codex_environment


class CodexHomeTest(unittest.TestCase):
    def _write_auth(self, codex_home_path: Path) -> Path:
        codex_home_path.mkdir(parents=True)
        auth_path = codex_home_path / "auth.json"
        auth_path.write_text("{}\n", encoding="utf-8")
        return auth_path

    def test_explicit_codex_home_yields_only_linked_auth_and_cleans_up(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source_codex_home = root / "source-codex"
            source_auth = self._write_auth(source_codex_home)
            source_environment = {
                "HOME": str(root / "ordinary-home"),
                "CODEX_HOME": str(source_codex_home),
                "PATH": os.environ["PATH"],
            }
            original_environment = dict(source_environment)

            with isolated_codex_environment(source_environment) as isolated:
                temporary_home = isolated.home
                self.assertEqual(isolated.codex_home, temporary_home / ".codex")
                self.assertEqual(isolated.environment["HOME"], str(temporary_home))
                self.assertEqual(isolated.environment["CODEX_HOME"], str(isolated.codex_home))
                self.assertEqual(source_environment, original_environment)
                self.assertEqual([path.name for path in isolated.codex_home.iterdir()], ["auth.json"])
                linked_auth = isolated.codex_home / "auth.json"
                self.assertTrue(linked_auth.is_symlink())
                self.assertEqual(linked_auth.resolve(), source_auth.resolve())
                self.assertEqual(temporary_home.stat().st_mode & 0o777, 0o700)
                self.assertEqual(isolated.codex_home.stat().st_mode & 0o777, 0o700)

            self.assertFalse(temporary_home.exists())

    def test_missing_codex_home_uses_home_dot_codex(self):
        with tempfile.TemporaryDirectory() as tmp:
            source_home = Path(tmp)
            source_auth = self._write_auth(source_home / ".codex")

            with isolated_codex_environment({"HOME": str(source_home)}) as isolated:
                self.assertEqual((isolated.codex_home / "auth.json").resolve(), source_auth.resolve())

    def test_missing_authentication_fails_before_yielding(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing_codex_home = Path(tmp) / "missing"

            with self.assertRaisesRegex(RuntimeError, "Codex authentication file is missing"):
                with isolated_codex_environment({"CODEX_HOME": str(missing_codex_home)}):
                    self.fail("environment must not be yielded without authentication")

    def test_job_exception_is_preserved_and_temporary_home_is_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            source_codex_home = Path(tmp) / "source-codex"
            self._write_auth(source_codex_home)
            temporary_home: Path | None = None

            with self.assertRaisesRegex(ValueError, "job failed"):
                with isolated_codex_environment({"CODEX_HOME": str(source_codex_home)}) as isolated:
                    temporary_home = isolated.home
                    raise ValueError("job failed")

            self.assertIsNotNone(temporary_home)
            if temporary_home is None:
                self.fail("temporary home was not captured")
            self.assertFalse(temporary_home.exists())

    def test_setup_failure_removes_partially_created_temporary_home(self):
        with tempfile.TemporaryDirectory() as tmp:
            source_codex_home = Path(tmp) / "source-codex"
            self._write_auth(source_codex_home)
            created_homes: list[Path] = []
            real_mkdtemp = tempfile.mkdtemp

            def record_mkdtemp(*args, **kwargs):
                path = Path(real_mkdtemp(*args, **kwargs))
                created_homes.append(path)
                return str(path)

            with patch.object(codex_home.tempfile, "mkdtemp", side_effect=record_mkdtemp):
                with patch.object(Path, "symlink_to", side_effect=OSError("link blocked")):
                    with self.assertRaisesRegex(OSError, "link blocked"):
                        with isolated_codex_environment({"CODEX_HOME": str(source_codex_home)}):
                            self.fail("environment must not be yielded after setup failure")

            self.assertEqual(len(created_homes), 1)
            self.assertFalse(created_homes[0].exists())

    def test_cleanup_failure_logs_without_masking_completed_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            source_codex_home = Path(tmp) / "source-codex"
            self._write_auth(source_codex_home)
            temporary_home: Path | None = None

            with self.assertLogs("paper_radio.agents.codex_home", level="WARNING") as logs:
                with patch.object(codex_home.shutil, "rmtree", side_effect=OSError("cleanup blocked")):
                    with isolated_codex_environment({"CODEX_HOME": str(source_codex_home)}) as isolated:
                        temporary_home = isolated.home

            self.assertIn("Failed to remove isolated Codex home", "\n".join(logs.output))
            self.assertIsNotNone(temporary_home)
            if temporary_home is not None:
                shutil.rmtree(temporary_home, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
