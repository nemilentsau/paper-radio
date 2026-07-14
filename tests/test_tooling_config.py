import os
import subprocess
import tempfile
import tomllib
import unittest
from pathlib import Path

from paper_radio.core.config import PROJECT_ROOT


class ToolingConfigTest(unittest.TestCase):
    def test_gitignore_keeps_episode_capsules_trackable_and_runtime_reviews_local(self):
        with tempfile.TemporaryDirectory() as tmp:
            repository = Path(tmp)
            (repository / ".gitignore").write_bytes(
                (PROJECT_ROOT / ".gitignore").read_bytes()
            )
            subprocess.run(
                ["git", "init", "--quiet"],
                cwd=repository,
                check=True,
            )

            def is_ignored(path: str) -> bool:
                result = subprocess.run(
                    ["git", "check-ignore", "--quiet", "--", path],
                    cwd=repository,
                    check=False,
                )
                self.assertIn(result.returncode, (0, 1))
                return result.returncode == 0

            self.assertTrue(
                is_ignored(".paper-radio/staging/run/data/reviews/paper-a.json")
            )
            self.assertTrue(is_ignored("data/reviews/paper-a.json"))
            self.assertFalse(
                is_ignored(
                    "episodes/2026-07-10/01_frontier_ml_roundup/"
                    "audit/reviews/paper-a.json"
                )
            )
            self.assertTrue(
                is_ignored(
                    "episodes/2026-07-10/01_frontier_ml_roundup/episode_selection.json"
                )
            )
            self.assertFalse(
                is_ignored(
                    "episodes/2026-07-10/01_frontier_ml_roundup/audit/episode_selection.json"
                )
            )

    def test_project_uses_uv_with_repo_venv_and_quality_tools(self):
        pyproject = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        dev_dependencies = set(pyproject["project"]["optional-dependencies"]["dev"])
        pyright = pyproject["tool"]["pyright"]
        package_include = pyproject["tool"]["setuptools"]["packages"]["find"]["include"]

        self.assertEqual(pyproject["project"]["name"], "paper-radio")
        self.assertIn("ruff", dev_dependencies)
        self.assertIn("pyright", dev_dependencies)
        self.assertEqual(package_include, ["paper_radio*"])
        self.assertEqual(pyright["venvPath"], ".")
        self.assertEqual(pyright["venv"], ".venv")
        self.assertIn(".venv/", (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8"))

    def test_claude_instructions_share_agents_contract(self):
        agents = PROJECT_ROOT / "AGENTS.md"
        claude = PROJECT_ROOT / "CLAUDE.md"

        self.assertTrue(agents.exists())
        self.assertTrue(claude.exists())
        self.assertTrue(claude.is_symlink())
        self.assertEqual(os.readlink(claude), "AGENTS.md")
        self.assertEqual(claude.resolve(), agents.resolve())
        self.assertEqual(claude.read_text(encoding="utf-8"), agents.read_text(encoding="utf-8"))

        instructions = agents.read_text(encoding="utf-8")
        self.assertIn("Use `uv` for Python", instructions)
        self.assertIn("dedicated `.venv`", instructions)
        self.assertIn("uv run ruff check .", instructions)
        self.assertIn("uv run pyright", instructions)
        self.assertIn("NotebookLM is only the final audio handoff target", instructions)
        self.assertIn("paper-radio", instructions)
        self.assertIn(".claude/skills/testing/SKILL.md", instructions)
        self.assertIn("Tests should cover branches, boundaries, failure modes", instructions)

    def test_episode_runner_script_uses_uv_cli_command(self):
        script = PROJECT_ROOT / "scripts" / "run_episode"

        self.assertTrue(script.exists())
        self.assertTrue(os.access(script, os.X_OK))
        text = script.read_text(encoding="utf-8")
        self.assertIn("uv run python -m paper_radio.cli run-episode", text)

    def test_order_experiment_script_uses_uv_module_command(self):
        script = PROJECT_ROOT / "scripts" / "run_order_robustness_experiment"

        self.assertTrue(script.exists())
        self.assertTrue(os.access(script, os.X_OK))
        text = script.read_text(encoding="utf-8")
        self.assertIn("uv run python -m paper_radio.experiments.order_cli", text)

    def test_codex_experiment_scripts_use_shared_clean_home_launcher(self):
        codex_scripts = []
        for script in (PROJECT_ROOT / "scripts").glob("*.py"):
            text = script.read_text(encoding="utf-8")
            if '"codex"' not in text or '"exec"' not in text:
                continue
            codex_scripts.append(script.name)
            self.assertIn(
                "from paper_radio.agents.codex_home import run_codex_command",
                text,
                script.name,
            )
            self.assertIn("run_codex_command(", text, script.name)
            self.assertNotIn("subprocess.run(", text, script.name)
            self.assertIn('"--ephemeral"', text, script.name)
            self.assertIn('"--ignore-user-config"', text, script.name)

        self.assertEqual(
            sorted(codex_scripts),
            [
                "frontier_one_paper_science_check_experiment.py",
                "frontier_topic_prioritization_experiment.py",
            ],
        )


if __name__ == "__main__":
    unittest.main()
