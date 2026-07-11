# Clean Codex Home Isolation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Run every Paper Radio Codex job with a temporary clean `HOME` and `CODEX_HOME` that preserve only local authentication and exclude global skills and state.

**Architecture:** A focused context manager creates and removes the authenticated temporary home. The agent runner uses one shared Codex subprocess helper for review and non-review jobs, while command construction makes ephemeral and user-config isolation unconditional.

**Tech Stack:** Python 3.12, standard-library `contextlib`, `tempfile`, `pathlib`, `subprocess`, `unittest`, Ruff, Pyright, local Codex CLI.

---

## File Structure

- Create `paper_radio/agents/codex_home.py`: resolve local authentication, construct the isolated environment, and own cleanup.
- Create `tests/test_codex_home.py`: test environment branches, filesystem side effects, failure behavior, and cleanup.
- Modify `paper_radio/agents/runner.py`: centralize Codex subprocess execution through the isolated environment.
- Modify `paper_radio/agents/contracts.py`: remove the obsolete per-contract user-config opt-in.
- Modify `tests/test_agent_runner.py`: cover command invariants and both Codex runner paths.
- Modify `README.md`: describe clean per-job Codex homes in current project capabilities.
- Modify `AGENTS.md`: preserve the runner-level isolation invariant for future agent changes.

### Task 1: Isolated Codex environment boundary

**Files:**
- Create: `tests/test_codex_home.py`
- Create: `paper_radio/agents/codex_home.py`

- [ ] **Step 1: Write failing environment tests**

Create `tests/test_codex_home.py` with tests for explicit `CODEX_HOME`, `HOME/.codex` fallback, missing authentication, exceptional cleanup, and cleanup warnings:

```python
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
            shutil.rmtree(temporary_home, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the environment tests and verify RED**

Run:

```bash
uv run python -m unittest tests.test_codex_home -v
```

Expected: FAIL because `paper_radio.agents.codex_home` does not exist.

- [ ] **Step 3: Implement the isolated environment context manager**

Create `paper_radio/agents/codex_home.py`:

```python
import logging
import os
import shutil
import tempfile
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class IsolatedCodexEnvironment:
    home: Path
    codex_home: Path
    environment: dict[str, str]


def _source_codex_home(environment: Mapping[str, str]) -> Path:
    explicit_codex_home = environment.get("CODEX_HOME")
    if explicit_codex_home:
        return Path(explicit_codex_home).expanduser()
    source_home = environment.get("HOME")
    if not source_home:
        raise RuntimeError("Cannot isolate Codex because HOME and CODEX_HOME are both unset")
    return Path(source_home).expanduser() / ".codex"


@contextmanager
def isolated_codex_environment(
    environ: Mapping[str, str] | None = None,
) -> Iterator[IsolatedCodexEnvironment]:
    source_environment = dict(os.environ if environ is None else environ)
    source_auth_path = _source_codex_home(source_environment) / "auth.json"
    try:
        resolved_source_auth = source_auth_path.resolve(strict=True)
    except OSError as error:
        raise RuntimeError(f"Codex authentication file is missing: {source_auth_path}") from error
    if not resolved_source_auth.is_file():
        raise RuntimeError(f"Codex authentication file is missing: {source_auth_path}")

    temporary_home = Path(tempfile.mkdtemp(prefix="paper-radio-codex-home-"))
    try:
        os.chmod(temporary_home, 0o700)
        temporary_codex_home = temporary_home / ".codex"
        temporary_codex_home.mkdir(mode=0o700)
        (temporary_codex_home / "auth.json").symlink_to(resolved_source_auth)
        isolated_environment = dict(source_environment)
        isolated_environment["HOME"] = str(temporary_home)
        isolated_environment["CODEX_HOME"] = str(temporary_codex_home)
        yield IsolatedCodexEnvironment(
            home=temporary_home,
            codex_home=temporary_codex_home,
            environment=isolated_environment,
        )
    finally:
        try:
            shutil.rmtree(temporary_home)
        except OSError as error:
            LOGGER.warning("Failed to remove isolated Codex home %s: %s", temporary_home, error)
```

- [ ] **Step 4: Run the environment tests and verify GREEN**

Run:

```bash
uv run python -m unittest tests.test_codex_home -v
```

Expected: 6 tests pass.

- [ ] **Step 5: Run focused static checks**

Run:

```bash
uv run ruff check paper_radio/agents/codex_home.py tests/test_codex_home.py
uv run pyright paper_radio/agents/codex_home.py tests/test_codex_home.py
```

Expected: both commands exit 0.

- [ ] **Step 6: Commit the environment boundary**

```bash
git add paper_radio/agents/codex_home.py tests/test_codex_home.py
git commit -m "Add isolated Codex home environment"
```

### Task 2: Route every Codex job through the clean environment

**Files:**
- Modify: `tests/test_agent_runner.py`
- Modify: `paper_radio/agents/runner.py`
- Modify: `paper_radio/agents/contracts.py`

- [ ] **Step 1: Add failing command and runner tests**

In `tests/test_agent_runner.py`:

1. Import `os`.
2. Add `setUp` and `tearDown` methods to `AgentRunnerTest` that create an authenticated temporary source Codex home and expose it through `os.environ`:

```python
def setUp(self):
    self.codex_user_home = tempfile.TemporaryDirectory()
    self.addCleanup(self.codex_user_home.cleanup)
    source_home = Path(self.codex_user_home.name)
    source_codex_home = source_home / ".codex"
    source_codex_home.mkdir()
    (source_codex_home / "auth.json").write_text("{}\n", encoding="utf-8")
    self.environment_patch = patch.dict(
        os.environ,
        {"HOME": str(source_home), "CODEX_HOME": str(source_codex_home)},
    )
    self.environment_patch.start()
    self.addCleanup(self.environment_patch.stop)
```

3. Extend `test_build_codex_command_uses_exec_schema_and_output_file` with:

```python
self.assertIn("--ephemeral", command)
```

4. Add a command-invariant test using a job kind that did not previously opt into `--ignore-user-config`:

```python
def test_build_codex_command_isolates_every_codex_job_kind(self):
    command = build_codex_command(
        {
            "kind": "source_dossier",
            "output_path": "episodes/2026-05-12/01_peft/script.json",
        },
        "Build a factual source dossier.",
    )

    self.assertIn("--ephemeral", command)
    self.assertIn("--ignore-user-config", command)
```

5. In the fake Codex subprocess for `test_run_codex_job_creates_output_parent_before_running_agent`, assert the isolated environment and record its home for post-run cleanup verification:

```python
isolated_homes: list[Path] = []

# Inside the non-version fake subprocess branch:
isolated_home = Path(kwargs["env"]["HOME"])
isolated_codex_home = Path(kwargs["env"]["CODEX_HOME"])
isolated_homes.append(isolated_home)
self.assertNotEqual(isolated_home, Path(os.environ["HOME"]))
self.assertEqual(isolated_codex_home, isolated_home / ".codex")
self.assertEqual([path.name for path in isolated_codex_home.iterdir()], ["auth.json"])

# After run_job:
self.assertEqual(len(isolated_homes), 1)
self.assertFalse(isolated_homes[0].exists())
```

6. Add the same environment assertions and cleanup check to `test_run_codex_review_job_uses_isolated_workspace_and_publishes_valid_output`.

- [ ] **Step 2: Run focused tests and verify RED**

Run:

```bash
uv run python -m unittest \
  tests.test_agent_runner.AgentRunnerTest.test_build_codex_command_uses_exec_schema_and_output_file \
  tests.test_agent_runner.AgentRunnerTest.test_build_codex_command_isolates_every_codex_job_kind \
  tests.test_agent_runner.AgentRunnerTest.test_run_codex_job_creates_output_parent_before_running_agent \
  tests.test_agent_runner.AgentRunnerTest.test_run_codex_review_job_uses_isolated_workspace_and_publishes_valid_output \
  -v
```

Expected: FAIL because `--ephemeral` is absent, source-dossier commands omit `--ignore-user-config`, and Codex subprocesses do not receive `env`.

- [ ] **Step 3: Make command isolation unconditional**

In `paper_radio/agents/contracts.py`:

- remove `codex_ignore_user_config` from `JobContract`;
- remove all explicit `codex_ignore_user_config=True` arguments.

In `build_codex_command` in `paper_radio/agents/runner.py`, replace the conditional flag with the runner-level invariant:

```python
command = [
    "codex",
    "exec",
    "--ephemeral",
    "--ignore-user-config",
]
```

Keep `--skip-git-repo-check` review-only and preserve existing model, reasoning, sandbox, schema, output, and prompt arguments.

- [ ] **Step 4: Add the shared Codex subprocess helper**

Import the new context manager in `paper_radio/agents/runner.py`:

```python
from paper_radio.agents.codex_home import isolated_codex_environment
```

Add:

```python
def _run_codex_command(command: list[str], cwd: Path) -> subprocess.CompletedProcess[Any]:
    with isolated_codex_environment() as isolated:
        return subprocess.run(
            command,
            cwd=cwd,
            env=isolated.environment,
            check=True,
        )
```

Use `_run_codex_command(command, workspace.root)` for Codex reviews and `_run_codex_command(command, root)` for non-review Codex jobs.

- [ ] **Step 5: Run focused tests and verify GREEN**

Run the four-test command from Step 2.

Expected: all four tests pass.

- [ ] **Step 6: Run all agent contract and runner tests**

Run:

```bash
uv run python -m unittest tests.test_agent_jobs tests.test_agent_runner -v
```

Expected: all agent-job and runner tests pass, including existing review-output preservation behavior.

- [ ] **Step 7: Run focused static checks**

Run:

```bash
uv run ruff check paper_radio/agents/contracts.py paper_radio/agents/runner.py tests/test_agent_runner.py
uv run pyright paper_radio/agents/contracts.py paper_radio/agents/runner.py tests/test_agent_runner.py
```

Expected: both commands exit 0.

- [ ] **Step 8: Commit runner integration**

```bash
git add paper_radio/agents/contracts.py paper_radio/agents/runner.py tests/test_agent_runner.py
git commit -m "Isolate every Codex job home"
```

### Task 3: Document, smoke-test, and verify the completed change

**Files:**
- Modify: `README.md`
- Modify: `AGENTS.md`

- [ ] **Step 1: Document the runner invariant**

In `README.md`, extend the project-status list with:

```markdown
- clean per-job `HOME` and `CODEX_HOME` isolation for every headless Codex job, preserving only local authentication
```

In `AGENTS.md` under `Headless Agent Rules`, add:

```markdown
- Run every content-producing Codex job through the project runner's temporary clean `HOME` and `CODEX_HOME`; preserve only the existing local `auth.json`, and do not bypass this boundary with direct `codex exec` calls.
```

- [ ] **Step 2: Run a live clean-home diagnostic**

Use `isolated_codex_environment` to launch one low-cost, read-only, ephemeral Codex job from an empty temporary working directory. Use `gpt-5.4-mini`, low reasoning, and this prompt:

```text
Do not use tools or read files. Return exactly SUPERPOWERS_PRESENT if the available skills catalog contains superpowers:using-superpowers. Otherwise return exactly SUPERPOWERS_ABSENT.
```

Expected: command exits 0 and the final output is `SUPERPOWERS_ABSENT`.

- [ ] **Step 3: Verify no temporary homes remain**

Run:

```bash
find "${TMPDIR:-/tmp}" -maxdepth 1 -type d -name 'paper-radio-codex-home-*' -print
```

Expected: no output from the completed implementation or diagnostic.

- [ ] **Step 4: Run the full quality gate**

Run:

```bash
uv run ruff check .
uv run pyright
uv run python -m unittest discover -s tests -v
```

Expected: Ruff and Pyright exit 0; the entire unit-test suite passes.

- [ ] **Step 5: Review the final diff against the design**

Run:

```bash
git diff --check
git diff --stat 3ed7c94...HEAD
git status --short
```

Confirm every acceptance criterion in `docs/superpowers/specs/2026-07-11-clean-codex-home-isolation-design.md` is either covered by code/tests or explicitly verified by the live diagnostic.

- [ ] **Step 6: Commit documentation**

```bash
git add README.md AGENTS.md
git commit -m "Document clean Codex job homes"
```

- [ ] **Step 7: Request final code review**

Review the complete branch diff from `3ed7c94` to `HEAD`. Fix every Critical or Important finding, rerun the relevant targeted tests, and repeat the full quality gate after any code change.

- [ ] **Step 8: Push and create the requested PR**

```bash
git push -u origin codex/clean-codex-home-isolation
gh pr create --base main --head codex/clean-codex-home-isolation \
  --title "Isolate Codex jobs from global home state" \
  --body "## Summary

- run every content-producing Codex job with a temporary clean HOME and CODEX_HOME
- preserve only the existing local auth.json while excluding global skills and state
- make ephemeral and user-config isolation unconditional and cover success, failure, and cleanup paths

## Verification

- uv run ruff check .
- uv run pyright
- uv run python -m unittest discover -s tests -v
- live isolated diagnostic: SUPERPOWERS_ABSENT"
```

The PR body must summarize the temporary `HOME`/`CODEX_HOME` boundary, unconditional command flags, test coverage, live `SUPERPOWERS_ABSENT` diagnostic, and full quality-gate results.
