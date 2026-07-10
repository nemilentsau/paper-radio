# Reviewer Isolation And GPT-5.6 Sol Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Run every paper review from a minimal staged workspace, validate before atomic publication, and move all headless Codex jobs to `gpt-5.6-sol`.

**Architecture:** Review manifests will explicitly declare paper metadata and full text. A new `review_workspace` module will copy only those inputs and the review schema into a system temporary directory, expose an atomic publication method, and clean up without masking a completed publication. `run_job` will route only `review` jobs through that boundary; all other jobs will keep their repository-root behavior.

**Tech Stack:** Python 3.12, `pathlib`, `tempfile`, `shutil`, `os.replace` via `Path.replace`, headless Codex CLI, Claude Code CLI, `unittest`, Ruff, and Pyright.

---

## File Map

- Create `paper_radio/agents/review_workspace.py`: safe relative-path validation, exact input staging, workspace lifecycle, and atomic canonical publication.
- Create `tests/test_review_workspace.py`: filesystem boundary, cleanup, and publication tests.
- Modify `paper_radio/agents/contracts.py`: global `gpt-5.6-sol` pin and review `codex_ignore_user_config` flag.
- Modify `paper_radio/episodes/planning.py`: always declare metadata Markdown plus full text for review jobs.
- Modify `paper_radio/prompts/review.py`: make the staged input list exhaustive and carry the essential Paper Radio review rules.
- Modify `paper_radio/agents/runner.py`: execute Codex and Claude reviews inside the staged workspace, validate there, and publish only valid output.
- Modify `tests/test_agent_jobs.py`: active model and reasoning contract assertions.
- Modify `tests/test_episode_planning.py`: daily-style review manifest input contract.
- Modify `tests/test_agent_runner.py`: isolated execution, publication, failure preservation, cleanup, and non-review regression tests.
- Modify `README.md`: document isolated reviews and the active Sol model.
- Modify `docs/superpowers/specs/2026-07-09-reviewer-isolation-and-gpt-5-6-sol-design.md`: mark implementation complete only after all verification succeeds.

## Task 1: Make Review Jobs Self-Contained And Pin GPT-5.6 Sol

**Files:**
- Modify: `tests/test_agent_jobs.py:33-52`
- Modify: `tests/test_agent_runner.py:105-129`
- Modify: `tests/test_episode_planning.py:1-90`
- Modify: `paper_radio/agents/contracts.py:17-74`
- Modify: `paper_radio/episodes/planning.py:1-65`
- Modify: `paper_radio/prompts/review.py:7-24`

- [ ] **Step 1: Update the active model contract test and add the review-config assertion**

Change `test_codex_contracts_pin_full_model_and_reasoning_levels` in `tests/test_agent_jobs.py` to:

```python
def test_codex_contracts_pin_full_model_and_reasoning_levels(self):
    contracts = {contract.kind: contract for contract in JOB_CONTRACTS}

    for contract in contracts.values():
        model = str(contract.codex_model)
        self.assertEqual(model, "gpt-5.6-sol")
        self.assertNotIn("mini", model)

    self.assertEqual(contracts["candidate_shortlist"].codex_reasoning_effort, "high")
    self.assertEqual(contracts["episode_selection"].codex_reasoning_effort, "high")
    self.assertEqual(contracts["review"].codex_reasoning_effort, "high")
    self.assertEqual(contracts["source_dossier"].codex_reasoning_effort, "high")
    self.assertEqual(contracts["memory_card_selection"].codex_reasoning_effort, "high")
    self.assertEqual(contracts["research_ideas"].codex_reasoning_effort, "xhigh")
    self.assertEqual(contracts["promote_memory"].codex_reasoning_effort, "high")
    self.assertTrue(contracts["review"].codex_ignore_user_config)
```

Update the two active command assertions in `tests/test_agent_runner.py` from `gpt-5.5` to `gpt-5.6-sol`. In `test_build_codex_command_uses_exec_schema_and_output_file`, also add:

```python
self.assertIn("--ignore-user-config", command)
```

- [ ] **Step 2: Add a failing daily-style review-manifest test**

Import `write_review_job_manifest` in `tests/test_episode_planning.py`:

```python
from paper_radio.episodes.planning import write_episode_job_manifests, write_review_job_manifest
```

Add this test to `EpisodePlanningTest`:

```python
def test_write_review_job_manifest_defaults_to_metadata_and_full_text_inputs(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        paper_id = "arxiv-2604.01694"
        write_paper(root, paper_id)

        write_review_job_manifest(root, [paper_id])

        review_jobs = read_jsonl(root / "agent_jobs" / "manifests" / "reviews.jsonl")
        self.assertEqual(
            review_jobs[0]["input_paths"],
            [
                "data/papers/arxiv-2604.01694.md",
                "data/papers/fulltext/arxiv-2604.01694.txt",
            ],
        )
```

- [ ] **Step 3: Run the focused tests and verify the new expectations fail**

Run:

```bash
uv run python -m unittest discover -s tests -p 'test_agent_jobs.py' -v
uv run python -m unittest discover -s tests -p 'test_agent_runner.py' -v
uv run python -m unittest discover -s tests -p 'test_episode_planning.py' -v
```

Expected: failures showing `gpt-5.5` instead of `gpt-5.6-sol`, missing review `--ignore-user-config`, and a daily-style review input list containing only full text.

- [ ] **Step 4: Update the model and review command contract**

In `paper_radio/agents/contracts.py`, change the constant and review contract:

```python
CODEX_MODEL = "gpt-5.6-sol"
```

```python
JobContract(
    kind="review",
    manifest_name="reviews.jsonl",
    schema_name="review-record.schema.json",
    schema=REVIEW_SCHEMA,
    prompt_contract="paper_review_v1",
    codex_model=CODEX_MODEL,
    codex_reasoning_effort="high",
    codex_ignore_user_config=True,
),
```

- [ ] **Step 5: Make review metadata an explicit default input**

Add `paper_markdown_relpath` to the import from `paper_radio.records.papers` in `paper_radio/episodes/planning.py`:

```python
from paper_radio.records.papers import load_paper_record, paper_markdown_relpath
```

Replace `_review_job` with:

```python
def _review_job(root: Path, paper_id: str, paper_paths: dict[str, str]) -> dict[str, Any]:
    paper = load_paper_record(root, paper_id)
    full_text_path = validate_full_text_source(root, paper)
    metadata_path = paper_paths.get(paper_id, paper_markdown_relpath(paper_id))
    return {
        "job_id": review_job_id(paper_id),
        "kind": "review",
        "paper_id": paper_id,
        "input_paths": [metadata_path, full_text_path],
        "output_path": f"data/reviews/{paper_id}.json",
    }
```

- [ ] **Step 6: Make the isolated review prompt self-contained**

Replace the final instruction block in `paper_radio/prompts/review.py` with:

```python
The Paper inputs to read list above is exhaustive. Do not inspect parent directories, other reviews, episode
artifacts, memory cards, or repository history. Score research quality separately from podcast value. A weak paper
may still have podcast value when it is analytically useful, entertaining to critique, or valuable for comparison.

If this is an applied-domain paper, explicitly address the domain workflow, implied user, affected decision or
scientific step, domain baseline, expert or prior-system comparison, validation setting, leakage risk, and the
failure mode that would matter in real use.

Return only JSON matching the schema. Keep the review compact, skeptical, concrete, and source-grounded.
```

Do not add a prose-pinning test. The stable prompt contract remains the embedded input paths and output schema; exact wording is intentionally not a test fixture.

- [ ] **Step 7: Run the focused tests and verify they pass**

Run the three commands from Step 3.

Expected: all three focused test files pass.

- [ ] **Step 8: Commit the self-contained contract change**

```bash
git add paper_radio/agents/contracts.py paper_radio/episodes/planning.py paper_radio/prompts/review.py tests/test_agent_jobs.py tests/test_agent_runner.py tests/test_episode_planning.py
git commit -m "Pin Sol and declare complete review inputs"
```

## Task 2: Stage Only Declared Review Inputs

**Files:**
- Create: `paper_radio/agents/review_workspace.py`
- Create: `tests/test_review_workspace.py`

- [ ] **Step 1: Write the staging boundary tests**

Create `tests/test_review_workspace.py` with:

```python
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from paper_radio.agents.review_workspace import isolated_review_workspace
from paper_radio.contracts.schemas import REVIEW_SCHEMA


class ReviewWorkspaceTest(unittest.TestCase):
    def _job(self, input_paths: list[str] | None = None) -> dict[str, object]:
        return {
            "job_id": "review-arxiv-2604.01694",
            "kind": "review",
            "paper_id": "arxiv-2604.01694",
            "input_paths": input_paths
            if input_paths is not None
            else [
                "data/papers/arxiv-2604.01694.md",
                "data/papers/fulltext/arxiv-2604.01694.txt",
            ],
            "output_path": "data/reviews/arxiv-2604.01694.json",
        }

    def _write_inputs(self, root: Path) -> None:
        metadata = root / "data" / "papers" / "arxiv-2604.01694.md"
        full_text = root / "data" / "papers" / "fulltext" / "arxiv-2604.01694.txt"
        schema = root / "agent_jobs" / "schemas" / "review-record.schema.json"
        metadata.parent.mkdir(parents=True)
        full_text.parent.mkdir(parents=True)
        schema.parent.mkdir(parents=True)
        metadata.write_text("# Paper metadata\n", encoding="utf-8")
        full_text.write_text("substantive full text " * 100, encoding="utf-8")
        schema.write_text(json.dumps(REVIEW_SCHEMA), encoding="utf-8")

    def test_workspace_contains_only_declared_inputs_schema_and_output_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_inputs(root)
            unrelated = root / "data" / "reviews" / "earlier-review.json"
            unrelated.parent.mkdir(parents=True)
            unrelated.write_text('{"research_score": 9}', encoding="utf-8")

            with isolated_review_workspace(root, self._job()) as workspace:
                staged_root = workspace.root
                staged_files = {
                    path.relative_to(staged_root).as_posix()
                    for path in staged_root.rglob("*")
                    if path.is_file()
                }
                self.assertEqual(
                    staged_files,
                    {
                        "data/papers/arxiv-2604.01694.md",
                        "data/papers/fulltext/arxiv-2604.01694.txt",
                        "agent_jobs/schemas/review-record.schema.json",
                    },
                )
                self.assertTrue((staged_root / "data" / "reviews").is_dir())
                self.assertFalse((staged_root / "data" / "reviews" / "earlier-review.json").exists())

            self.assertFalse(staged_root.exists())

    def test_workspace_rejects_parent_directory_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            root.mkdir()
            outside = root.parent / "secret.txt"
            outside.write_text("secret", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "project-relative"):
                with isolated_review_workspace(root, self._job(["../secret.txt"])):
                    self.fail("escaped path must not be staged")

    def test_workspace_rejects_symlink_that_resolves_outside_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "project"
            root.mkdir()
            outside = root.parent / "secret.txt"
            outside.write_text("secret", encoding="utf-8")
            link = root / "data" / "papers" / "linked.txt"
            link.parent.mkdir(parents=True)
            link.symlink_to(outside)

            with self.assertRaisesRegex(ValueError, "outside project root"):
                with isolated_review_workspace(root, self._job(["data/papers/linked.txt"])):
                    self.fail("outside symlink must not be staged")

    def test_workspace_rejects_missing_declared_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            with self.assertRaisesRegex(ValueError, "missing file"):
                with isolated_review_workspace(root, self._job(["data/papers/missing.md"])):
                    self.fail("missing input must not be staged")

    def test_workspace_rejects_declared_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            declared_directory = root / "data" / "papers" / "not-a-file"
            declared_directory.mkdir(parents=True)

            with self.assertRaisesRegex(ValueError, "missing file"):
                with isolated_review_workspace(root, self._job(["data/papers/not-a-file"])):
                    self.fail("directory input must not be staged")

    def test_workspace_rejects_empty_input_list(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)

            with self.assertRaisesRegex(ValueError, "non-empty list"):
                with isolated_review_workspace(root, self._job([])):
                    self.fail("empty input list must not create a workspace")

    def test_cleanup_failure_warns_without_masking_completed_work(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._write_inputs(root)
            completed: list[str] = []

            with patch("paper_radio.agents.review_workspace.shutil.rmtree", side_effect=OSError("cleanup denied")):
                with self.assertWarnsRegex(RuntimeWarning, "cleanup denied"):
                    with isolated_review_workspace(root, self._job()) as workspace:
                        self.assertTrue(workspace.root.exists())
                        completed.append("finished")

            self.assertEqual(completed, ["finished"])


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run the new test file and verify it fails at import**

Run:

```bash
uv run python -m unittest discover -s tests -p 'test_review_workspace.py' -v
```

Expected: `ModuleNotFoundError: No module named 'paper_radio.agents.review_workspace'`.

- [ ] **Step 3: Implement safe staging and cleanup**

Create `paper_radio/agents/review_workspace.py` with:

```python
import shutil
import tempfile
import warnings
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from paper_radio.agents.contracts import job_contract


def _relative_job_path(value: object, label: str) -> Path:
    relative = Path(str(value))
    if relative.is_absolute() or relative == Path(".") or ".." in relative.parts:
        raise ValueError(f"{label} must be a non-empty project-relative path: {value!r}")
    return relative


def _resolved_project_path(project_root: Path, relative: Path, label: str) -> Path:
    resolved_root = project_root.resolve()
    resolved = (resolved_root / relative).resolve()
    try:
        resolved.relative_to(resolved_root)
    except ValueError as error:
        raise ValueError(f"{label} resolves outside project root: {relative.as_posix()}") from error
    return resolved


def _copy_declared_file(project_root: Path, workspace_root: Path, value: object, label: str) -> None:
    relative = _relative_job_path(value, label)
    source = _resolved_project_path(project_root, relative, label)
    if not source.is_file():
        raise ValueError(f"{label} is a missing file: {relative.as_posix()}")
    target = workspace_root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)


@dataclass(frozen=True)
class ReviewWorkspace:
    root: Path
    output_relative_path: Path
    canonical_output_path: Path

    @property
    def staged_output_path(self) -> Path:
        return self.root / self.output_relative_path

@contextmanager
def isolated_review_workspace(
    project_root: Path,
    job: Mapping[str, object],
) -> Iterator[ReviewWorkspace]:
    if str(job.get("kind", "")) != "review":
        raise ValueError("isolated_review_workspace only accepts review jobs")
    raw_input_paths = job.get("input_paths")
    if not isinstance(raw_input_paths, list | tuple) or not raw_input_paths:
        raise ValueError("review job input_paths must be a non-empty list")

    output_relative_path = _relative_job_path(job.get("output_path"), "review output_path")
    canonical_output_path = _resolved_project_path(project_root, output_relative_path, "review output_path")
    paper_id = str(job.get("paper_id", "review")).replace("/", "-")
    workspace_root = Path(tempfile.mkdtemp(prefix=f"paper-radio-review-{paper_id}-"))
    try:
        for index, input_path in enumerate(raw_input_paths):
            _copy_declared_file(project_root, workspace_root, input_path, f"review input_paths[{index}]")
        schema_path = job_contract("review").schema_path
        _copy_declared_file(project_root, workspace_root, schema_path, "review schema")
        (workspace_root / output_relative_path).parent.mkdir(parents=True, exist_ok=True)
        yield ReviewWorkspace(
            root=workspace_root,
            output_relative_path=output_relative_path,
            canonical_output_path=canonical_output_path,
        )
    finally:
        try:
            shutil.rmtree(workspace_root)
        except OSError as error:
            warnings.warn(
                f"Could not remove isolated review workspace {workspace_root}: {error}",
                RuntimeWarning,
                stacklevel=2,
            )
```

- [ ] **Step 4: Run the staging tests and verify they pass**

Run:

```bash
uv run python -m unittest discover -s tests -p 'test_review_workspace.py' -v
```

Expected: 7 tests pass. The cleanup-warning test may leave its inner system-temp directory behind by design; it contains only test fixtures and the patched failure is the behavior under test.

- [ ] **Step 5: Commit the staging boundary**

```bash
git add paper_radio/agents/review_workspace.py tests/test_review_workspace.py
git commit -m "Stage declared inputs for isolated reviews"
```

## Task 3: Publish Validated Reviews Atomically

**Files:**
- Modify: `paper_radio/agents/review_workspace.py`
- Modify: `tests/test_review_workspace.py`

- [ ] **Step 1: Add publication success and failure tests**

Add these tests to `ReviewWorkspaceTest`:

```python
def test_publish_replaces_canonical_review_with_staged_bytes(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        self._write_inputs(root)
        canonical = root / "data" / "reviews" / "arxiv-2604.01694.json"
        canonical.parent.mkdir(parents=True)
        canonical.write_text("old review\n", encoding="utf-8")

        with isolated_review_workspace(root, self._job()) as workspace:
            workspace.staged_output_path.write_text("new validated review\n", encoding="utf-8")
            workspace.publish()

        self.assertEqual(canonical.read_text(encoding="utf-8"), "new validated review\n")
        self.assertEqual(list(canonical.parent.glob(".*.tmp")), [])

def test_missing_staged_output_preserves_existing_canonical_review(self):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        self._write_inputs(root)
        canonical = root / "data" / "reviews" / "arxiv-2604.01694.json"
        canonical.parent.mkdir(parents=True)
        canonical.write_text("old review\n", encoding="utf-8")

        with isolated_review_workspace(root, self._job()) as workspace:
            with self.assertRaises(FileNotFoundError):
                workspace.publish()

        self.assertEqual(canonical.read_text(encoding="utf-8"), "old review\n")
        self.assertEqual(list(canonical.parent.glob(".*.tmp")), [])

@patch("paper_radio.agents.review_workspace.Path.replace", side_effect=OSError("replace denied"))
def test_atomic_replace_failure_preserves_existing_canonical_review(self, _replace):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        self._write_inputs(root)
        canonical = root / "data" / "reviews" / "arxiv-2604.01694.json"
        canonical.parent.mkdir(parents=True)
        canonical.write_text("old review\n", encoding="utf-8")

        with isolated_review_workspace(root, self._job()) as workspace:
            workspace.staged_output_path.write_text("new review\n", encoding="utf-8")
            with self.assertRaisesRegex(OSError, "replace denied"):
                workspace.publish()

        self.assertEqual(canonical.read_text(encoding="utf-8"), "old review\n")
        self.assertEqual(list(canonical.parent.glob(".*.tmp")), [])
```

- [ ] **Step 2: Run the publication tests and verify they fail because `publish` is absent**

Run:

```bash
uv run python -m unittest discover -s tests -p 'test_review_workspace.py' -v
```

Expected: the original staging tests pass and the three new tests fail with `AttributeError: 'ReviewWorkspace' object has no attribute 'publish'`.

- [ ] **Step 3: Implement atomic publication**

Add these imports to `paper_radio/agents/review_workspace.py`:

```python
import os
```

Add this method to `ReviewWorkspace`:

```python
def publish(self) -> None:
    self.canonical_output_path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{self.canonical_output_path.name}.",
        suffix=".tmp",
        dir=self.canonical_output_path.parent,
    )
    os.close(descriptor)
    temporary_path = Path(temporary_name)
    try:
        shutil.copyfile(self.staged_output_path, temporary_path)
        temporary_path.replace(self.canonical_output_path)
    finally:
        temporary_path.unlink(missing_ok=True)
```

- [ ] **Step 4: Run the complete workspace test file**

Run:

```bash
uv run python -m unittest discover -s tests -p 'test_review_workspace.py' -v
```

Expected: 10 tests pass.

- [ ] **Step 5: Commit atomic publication**

```bash
git add paper_radio/agents/review_workspace.py tests/test_review_workspace.py
git commit -m "Publish validated reviews atomically"
```

## Task 4: Route Codex And Claude Reviews Through Isolation

**Files:**
- Modify: `tests/test_agent_runner.py`
- Modify: `paper_radio/agents/runner.py`

- [ ] **Step 1: Add reusable review fixtures to `tests/test_agent_runner.py`**

Add these helpers above `AgentRunnerTest`:

```python
def substantive_review(paper_id: str) -> dict[str, object]:
    return {
        "paper_id": paper_id,
        "one_line_claim": "The paper claims a concrete improvement under a narrow evaluation.",
        "what_they_tested": "The experiments compare the proposed mechanism with several relevant baselines.",
        "strongest_point": "The central ablation directly tests the mechanism behind the claim.",
        "weakest_point": "The evaluation is too narrow to justify the broad deployment language.",
        "missing_baselines": ["A matched prior-system baseline under the same budget."],
        "missing_ablations": ["A seed and workload sensitivity analysis for the main result."],
        "red_flags": ["The headline generalizes beyond the evaluated distribution."],
        "positive_signals": ["The paper exposes enough detail for a focused replication."],
        "research_score": 6.5,
        "podcast_score": 8.0,
        "overclaim_score": 6.0,
        "replication_interest": 7.0,
        "verdict": "Useful evidence with clear limits that should remain central to the discussion.",
        "citations": ["Table 2 and Section 4 support the mechanism comparison."],
    }


def write_review_job(root: Path, paper_id: str = "arxiv-2604.01694") -> tuple[Path, dict[str, object]]:
    metadata_path = root / "data" / "papers" / f"{paper_id}.md"
    full_text_path = root / "data" / "papers" / "fulltext" / f"{paper_id}.txt"
    manifest_path = root / "agent_jobs" / "manifests" / "reviews.jsonl"
    metadata_path.parent.mkdir(parents=True)
    full_text_path.parent.mkdir(parents=True)
    manifest_path.parent.mkdir(parents=True)
    metadata_path.write_text("# Paper metadata\n", encoding="utf-8")
    full_text_path.write_text("substantive paper text " * 100, encoding="utf-8")
    job: dict[str, object] = {
        "job_id": f"review-{paper_id}",
        "kind": "review",
        "paper_id": paper_id,
        "input_paths": [
            f"data/papers/{paper_id}.md",
            f"data/papers/fulltext/{paper_id}.txt",
        ],
        "output_path": f"data/reviews/{paper_id}.json",
    }
    manifest_path.write_text(json.dumps(job) + "\n", encoding="utf-8")
    return manifest_path, job
```

- [ ] **Step 2: Add Codex and Claude isolated-success tests**

Add these tests to `AgentRunnerTest`:

```python
@patch("paper_radio.agents.runner.subprocess.run")
def test_codex_review_runs_in_isolated_workspace_and_publishes_valid_output(self, run):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        manifest_path, job = write_review_job(root)
        unrelated = root / "data" / "reviews" / "earlier.json"
        unrelated.parent.mkdir(parents=True)
        unrelated.write_text(json.dumps(substantive_review("arxiv-earlier")), encoding="utf-8")
        staged_roots: list[Path] = []

        def fake_run(command, **kwargs):
            if command == ["codex", "--version"]:
                return subprocess.CompletedProcess(args=command, returncode=0, stdout="codex 0.142.5", stderr="")
            staged_root = Path(kwargs["cwd"])
            staged_roots.append(staged_root)
            self.assertNotEqual(staged_root, root)
            self.assertTrue((staged_root / "data" / "papers" / "arxiv-2604.01694.md").exists())
            self.assertTrue((staged_root / "data" / "papers" / "fulltext" / "arxiv-2604.01694.txt").exists())
            self.assertTrue((staged_root / "agent_jobs" / "schemas" / "review-record.schema.json").exists())
            self.assertFalse((staged_root / "data" / "reviews" / "earlier.json").exists())
            staged_output = staged_root / str(job["output_path"])
            staged_output.write_text(json.dumps(substantive_review(str(job["paper_id"]))) + "\n", encoding="utf-8")
            return subprocess.CompletedProcess(args=command, returncode=0)

        run.side_effect = fake_run
        run_job(manifest_path, str(job["job_id"]), "codex", root=root)

        canonical = root / str(job["output_path"])
        self.assertEqual(json.loads(canonical.read_text(encoding="utf-8"))["paper_id"], job["paper_id"])
        self.assertEqual(len(staged_roots), 1)
        self.assertFalse(staged_roots[0].exists())

@patch("paper_radio.agents.runner.subprocess.run")
def test_claude_review_runs_in_isolated_workspace_and_publishes_valid_output(self, run):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        manifest_path, job = write_review_job(root)
        staged_roots: list[Path] = []

        def fake_run(command, **kwargs):
            if command == ["claude", "--version"]:
                return subprocess.CompletedProcess(args=command, returncode=0, stdout="2.1.138", stderr="")
            staged_root = Path(kwargs["cwd"])
            staged_roots.append(staged_root)
            self.assertNotEqual(staged_root, root)
            return subprocess.CompletedProcess(
                args=command,
                returncode=0,
                stdout=json.dumps({"result": substantive_review(str(job["paper_id"]))}),
                stderr="",
            )

        run.side_effect = fake_run
        run_job(manifest_path, str(job["job_id"]), "claude", root=root)

        canonical = root / str(job["output_path"])
        self.assertEqual(json.loads(canonical.read_text(encoding="utf-8"))["paper_id"], job["paper_id"])
        self.assertEqual(len(staged_roots), 1)
        self.assertFalse(staged_roots[0].exists())
```

- [ ] **Step 3: Strengthen the existing non-review regression test**

Inside the non-version branch of `fake_run` in `test_run_codex_job_creates_output_parent_before_running_agent`, add:

```python
self.assertEqual(Path(kwargs["cwd"]), root)
```

This proves isolation is review-only.

- [ ] **Step 4: Run the runner tests and verify the two new review tests fail**

Run:

```bash
uv run python -m unittest discover -s tests -p 'test_agent_runner.py' -v
```

Expected: the new review tests fail because the current runner uses the project root as `cwd`; existing tests continue to pass.

- [ ] **Step 5: Implement isolated review execution**

Add this import to `paper_radio/agents/runner.py`:

```python
from paper_radio.agents.review_workspace import isolated_review_workspace
```

Add this helper above `run_job`:

```python
def _run_isolated_review_job(
    job: Mapping[str, object],
    agent: str,
    command: list[str],
    root: Path,
) -> None:
    with isolated_review_workspace(root, job) as workspace:
        if agent == "codex":
            subprocess.run(command, cwd=workspace.root, check=True)
            _write_codex_sidecar_outputs(job, workspace.root)
        else:
            result = subprocess.run(
                command,
                cwd=workspace.root,
                text=True,
                capture_output=True,
                check=True,
            )
            output = _extract_claude_output(result.stdout)
            output = _normalize_job_output(job, output)
            _write_structured_output(job, output, workspace.root)
        _validate_written_job_output(job, workspace.root)
        workspace.publish()
```

In `run_job`, immediately after the `dry_run` return and before creating the canonical output parent, add:

```python
if str(job.get("kind", "")) == "review":
    _run_isolated_review_job(job, agent, command, root)
    return command
```

Do not call `_apply_valid_job_side_effects` for this path; review jobs have no completion side effects beyond their validated canonical record.

- [ ] **Step 6: Run the runner and workspace tests**

Run:

```bash
uv run python -m unittest discover -s tests -p 'test_agent_runner.py' -v
uv run python -m unittest discover -s tests -p 'test_review_workspace.py' -v
```

Expected: both files pass, including Codex isolation, Claude isolation, and non-review repository-root execution.

- [ ] **Step 7: Commit runner isolation**

```bash
git add paper_radio/agents/runner.py tests/test_agent_runner.py
git commit -m "Run paper reviews in isolated workspaces"
```

## Task 5: Preserve Canonical Reviews Across Every Failure Class

**Files:**
- Modify: `tests/test_agent_runner.py`

- [ ] **Step 1: Add a subprocess-failure preservation test**

Add:

```python
@patch("paper_radio.agents.runner.subprocess.run")
def test_review_subprocess_failure_preserves_existing_canonical_review(self, run):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        manifest_path, job = write_review_job(root)
        canonical = root / str(job["output_path"])
        canonical.parent.mkdir(parents=True)
        original = json.dumps(substantive_review(str(job["paper_id"]))) + "\n"
        canonical.write_text(original, encoding="utf-8")
        staged_roots: list[Path] = []

        def fake_run(command, **kwargs):
            if command == ["codex", "--version"]:
                return subprocess.CompletedProcess(args=command, returncode=0, stdout="codex 0.142.5", stderr="")
            staged_roots.append(Path(kwargs["cwd"]))
            raise subprocess.CalledProcessError(1, command)

        run.side_effect = fake_run
        with self.assertRaises(subprocess.CalledProcessError):
            run_job(manifest_path, str(job["job_id"]), "codex", root=root)

        self.assertEqual(canonical.read_text(encoding="utf-8"), original)
        self.assertFalse(staged_roots[0].exists())
```

- [ ] **Step 2: Add malformed and semantically invalid output preservation tests**

Add a helper inside `AgentRunnerTest` or repeat the small fake runner explicitly. Cover two distinct validation branches:

```python
@patch("paper_radio.agents.runner.subprocess.run")
def test_malformed_review_output_preserves_existing_canonical_review(self, run):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        manifest_path, job = write_review_job(root)
        canonical = root / str(job["output_path"])
        canonical.parent.mkdir(parents=True)
        original = json.dumps(substantive_review(str(job["paper_id"]))) + "\n"
        canonical.write_text(original, encoding="utf-8")

        def fake_run(command, **kwargs):
            if command == ["codex", "--version"]:
                return subprocess.CompletedProcess(args=command, returncode=0, stdout="codex 0.142.5", stderr="")
            staged_output = Path(kwargs["cwd"]) / str(job["output_path"])
            staged_output.write_text("{not valid json", encoding="utf-8")
            return subprocess.CompletedProcess(args=command, returncode=0)

        run.side_effect = fake_run
        with self.assertRaises(OutputValidationError):
            run_job(manifest_path, str(job["job_id"]), "codex", root=root)

        self.assertEqual(canonical.read_text(encoding="utf-8"), original)

@patch("paper_radio.agents.runner.subprocess.run")
def test_wrong_paper_review_output_preserves_existing_canonical_review(self, run):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        manifest_path, job = write_review_job(root)
        canonical = root / str(job["output_path"])
        canonical.parent.mkdir(parents=True)
        original = json.dumps(substantive_review(str(job["paper_id"]))) + "\n"
        canonical.write_text(original, encoding="utf-8")

        def fake_run(command, **kwargs):
            if command == ["codex", "--version"]:
                return subprocess.CompletedProcess(args=command, returncode=0, stdout="codex 0.142.5", stderr="")
            staged_output = Path(kwargs["cwd"]) / str(job["output_path"])
            staged_output.write_text(json.dumps(substantive_review("arxiv-wrong-paper")) + "\n", encoding="utf-8")
            return subprocess.CompletedProcess(args=command, returncode=0)

        run.side_effect = fake_run
        with self.assertRaises(OutputValidationError):
            run_job(manifest_path, str(job["job_id"]), "codex", root=root)

        self.assertEqual(canonical.read_text(encoding="utf-8"), original)
```

Do not add separate integration examples for every too-short review field. `validate_review_record` already covers those semantic branches; the wrong-paper record proves that any semantic validation failure blocks publication.

- [ ] **Step 3: Run the runner tests**

Run:

```bash
uv run python -m unittest discover -s tests -p 'test_agent_runner.py' -v
```

Expected: all runner tests pass. `validate_review_file` converts malformed JSON into `OutputValidationError`, so both malformed and semantic failures must preserve the canonical bytes.

- [ ] **Step 4: Run the complete unittest suite to catch resumability regressions**

Run:

```bash
uv run python -m unittest discover -s tests -v
```

Expected: all tests pass, including existing review readiness, resume, stale-output, and downstream dossier refresh behavior.

- [ ] **Step 5: Commit the failure-mode coverage**

```bash
git add tests/test_agent_runner.py
git commit -m "Protect canonical reviews from failed reruns"
```

## Task 6: Document, Verify, And Smoke The New Boundary

**Files:**
- Modify: `README.md:27-39`
- Modify: `docs/superpowers/specs/2026-07-09-reviewer-isolation-and-gpt-5-6-sol-design.md:1-6`

- [ ] **Step 1: Update current operational documentation**

Add these bullets under `What Works Today` in `README.md`:

```markdown
- per-paper review isolation through temporary workspaces containing only declared paper inputs and the review schema
- `gpt-5.6-sol` as the pinned model for all headless Codex jobs, with job-specific reasoning levels preserved
```

Do not rewrite `docs/triage-shortlist-stability.md`, `docs/triage-shortlist-stability-compact.md`, or historical command examples that document completed `gpt-5.5` experiments.

- [ ] **Step 2: Run static and unit quality gates**

Run:

```bash
uv run ruff check .
uv run pyright
uv run python -m unittest discover -s tests -v
```

Expected:

- Ruff: `All checks passed!`
- Pyright: `0 errors, 0 warnings, 0 informations`
- Unittest: every test passes with `OK`

- [ ] **Step 3: Verify live GPT-5.6 Sol entitlement once**

Run:

```bash
rm -f /private/tmp/paper-radio-gpt56-sol-smoke.txt
codex exec \
  --model gpt-5.6-sol \
  -c 'model_reasoning_effort="high"' \
  --ignore-user-config \
  --sandbox read-only \
  --ephemeral \
  --skip-git-repo-check \
  -o /private/tmp/paper-radio-gpt56-sol-smoke.txt \
  'Return exactly SOL_OK and do not use tools.'
rg -x 'SOL_OK' /private/tmp/paper-radio-gpt56-sol-smoke.txt
```

Expected: Codex exits 0 and `rg` prints `SOL_OK`. If access is unavailable, stop before any production run and report the exact model-access error; do not silently fall back to `gpt-5.5` or the `gpt-5.6` alias.

- [ ] **Step 4: Run one explicit one-paper isolation diagnostic**

Use the existing `arxiv-2607.07368` canary paper, whose metadata, full text, and review manifest row are already present in this workspace. Run only its low-level debugging job:

```bash
uv run python -m paper_radio.cli run-job \
  --manifest agent_jobs/manifests/reviews.jsonl \
  --job-id review-arxiv-2607.07368 \
  --agent codex
```

Expected:

- The job exits 0.
- The resulting `data/reviews/arxiv-2607.07368.json` validates.
- The trace shows reads only from the staged metadata Markdown, staged full text, staged schema, and ordinary CLI/auth configuration—not `data/reviews/<other-paper>.json`, episode dossiers, or memory cards.

This is an explicit debugging use of `run-job`, not the production path for an episode.

- [ ] **Step 5: Validate the diagnostic review and repository state**

Run:

```bash
uv run python -m paper_radio.cli run-job \
  --manifest agent_jobs/manifests/reviews.jsonl \
  --job-id review-arxiv-2607.07368 \
  --agent codex \
  --dry-run
git status --short
```

Expected: the dry run shows `gpt-5.6-sol`, `--ignore-user-config`, `workspace-write`, the review schema, and the canonical relative output path. Generated review data remains ignored; only intended source, test, and documentation changes appear in Git status.

- [ ] **Step 6: Mark the design implemented after all evidence is green**

Change the design header to:

```markdown
**Status:** Implemented and verified  
```

Do this only after Steps 2-5 succeed.

- [ ] **Step 7: Commit documentation and verified status**

```bash
git add README.md docs/superpowers/specs/2026-07-09-reviewer-isolation-and-gpt-5-6-sol-design.md
git commit -m "Document isolated Sol review pipeline"
```

- [ ] **Step 8: Record final evidence for handoff**

Run:

```bash
git status --short --branch
git log --oneline --decorate -6
```

Expected: clean `codex/reviewer-isolation` worktree with the design, focused implementation commits, and no committed generated review or paper data.

## Post-Implementation Production Gate

Do not run another full episode as part of implementation verification. After this branch is reviewed and integrated, run exactly one uncapped frontier `daily-run` canary through the normal production path. Compare it with the 2026-07-09 canary on review independence, score spread, output substance, elapsed time, and token use.
