# Shared Agent Usage Accounting Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Persist and aggregate per-job agent usage for every production frontier and applied run.

**Architecture:** Add a focused `paper_radio.agents.usage` module that owns context-local run identity, durable JSONL records, raw Codex event logs, and summaries. The shared job runner captures Codex JSONL and records subprocess outcomes; episode and daily resume paths record reused jobs; CLI commands activate the recorder and expose the aggregate without changing core runner return types.

**Tech Stack:** Python 3.12, standard-library `contextvars`, `dataclasses`, `datetime`, `json`, `pathlib`, `subprocess`, `unittest`, `uv`, Ruff, Pyright.

---

### Task 1: Usage parsing and durable recorder

**Files:**
- Create: `paper_radio/agents/usage.py`
- Create: `tests/test_agent_usage.py`

- [ ] **Step 1: Write failing parser tests**

Add tests that pass mixed JSONL to `parse_codex_usage`, assert the last valid `turn.completed.usage` mapping is returned, and assert malformed or boolean counters produce no captured usage.

```python
def test_last_valid_turn_usage_is_preserved():
    stdout = "\n".join(
        [
            json.dumps({"type": "turn.completed", "usage": {"input_tokens": 10}}),
            json.dumps({"type": "turn.completed", "usage": {"input_tokens": 12, "output_tokens": 3}}),
        ]
    )
    self.assertEqual(parse_codex_usage(stdout), {"input_tokens": 12, "output_tokens": 3})
```

- [ ] **Step 2: Verify the parser tests fail**

Run:

```bash
uv run python -m unittest tests.test_agent_usage.AgentUsageParsingTest -v
```

Expected: import failure because `paper_radio.agents.usage` does not exist.

- [ ] **Step 3: Implement parsing and recorder types**

Create `AgentUsageRecorder`, `AgentUsageSummary`, `parse_codex_usage`, `activate_agent_usage`, `active_agent_usage`, and `record_reused_job`. Preserve arbitrary nonnegative integer usage keys, append one normalized object per job to `usage.jsonl`, write raw Codex stdout/stderr beneath `events/`, and rewrite `summary.json` after each record.

The summary must expose these stable fields:

```python
{
    "run_id": str,
    "usage_log_path": str,
    "summary_path": str,
    "call_count": int,
    "executed_call_count": int,
    "failed_call_count": int,
    "reused_call_count": int,
    "captured_usage_call_count": int,
    "missing_usage_call_count": int,
    "token_usage_totals": dict[str, int],
    "token_usage_by_stage": dict[str, dict[str, int]],
    "elapsed_seconds_total": float,
    "elapsed_seconds_by_stage": dict[str, float],
}
```

- [ ] **Step 4: Add failing persistence and aggregation tests**

Test an executed Codex record with captured usage, an executed Codex record without usage, a failed record, a Claude record, and a reused record. Assert durable files, aggregate counts, per-stage totals, elapsed totals, and duplicate-reuse suppression. Assert a second executed attempt for the same job remains present.

- [ ] **Step 5: Verify red, implement the minimal aggregation, and verify green**

Run:

```bash
uv run python -m unittest tests.test_agent_usage -v
```

Expected after implementation: all usage-module tests pass with no warnings.

- [ ] **Step 6: Commit the recorder**

```bash
git add paper_radio/agents/usage.py tests/test_agent_usage.py
git commit -m "Add durable agent usage recorder"
```

### Task 2: Capture Codex usage in the shared runner

**Files:**
- Modify: `paper_radio/agents/runner.py`
- Modify: `tests/test_agent_runner.py`

- [ ] **Step 1: Write failing command and execution tests**

Extend the command contract test to require `--json`. Add a normal-job test whose fake Codex stdout contains a `turn.completed.usage` event and assert the active recorder writes captured totals. Add the same assertion for an isolated review job. Add a nonzero subprocess case and a successful output with no usage case.

- [ ] **Step 2: Run the focused tests and verify red**

```bash
uv run python -m unittest \
  tests.test_agent_runner.AgentRunnerTest.test_build_codex_command_uses_exec_schema_and_output_file \
  tests.test_agent_runner.AgentRunnerTest.test_codex_job_persists_structured_usage \
  tests.test_agent_runner.AgentRunnerTest.test_isolated_review_persists_structured_usage \
  tests.test_agent_runner.AgentRunnerTest.test_codex_job_records_missing_usage \
  tests.test_agent_runner.AgentRunnerTest.test_codex_failure_is_recorded_before_reraising -v
```

Expected: failures because `--json` and production recording are absent.

- [ ] **Step 3: Implement shared Codex capture**

Add `--json` after the mandatory isolation flags. Invoke `run_codex_command` with `text=True`, `capture_output=True`, and `check=False`; record stdout, stderr, return code, elapsed time, job metadata, and model through the active recorder; then call `check_returncode()` so existing failure semantics remain. Use the same helper in ordinary and isolated review workspaces.

- [ ] **Step 4: Run focused and full runner tests**

```bash
uv run python -m unittest tests.test_agent_runner tests.test_codex_home -v
```

Expected: all runner and isolation tests pass.

- [ ] **Step 5: Commit shared capture**

```bash
git add paper_radio/agents/runner.py tests/test_agent_runner.py
git commit -m "Capture production Codex usage"
```

### Task 3: Record resume decisions across daily and episode flows

**Files:**
- Modify: `paper_radio/episodes/daily.py`
- Modify: `paper_radio/episodes/runner.py`
- Modify: `tests/test_daily_run.py`
- Modify: `tests/test_episode_runner.py`

- [ ] **Step 1: Write failing reuse tests**

Activate a recorder around an applied `_ensure_agent_output` reuse, a frontier shortlist reuse, a valid review reuse, and a fully resumed episode. Assert reused records include job kind and are emitted once even when daily and episode validation touch the same review.

- [ ] **Step 2: Verify the reuse tests fail**

```bash
uv run python -m unittest \
  tests.test_daily_run.DailyRunTest.test_reused_agent_outputs_are_recorded_once \
  tests.test_episode_runner.EpisodeRunnerTest.test_fully_resumed_episode_records_reused_jobs -v
```

Expected: no reuse records exist.

- [ ] **Step 3: Implement reuse recording**

Call `record_reused_job` whenever `_ensure_agent_output`, daily review validation, or episode resume validation accepts an existing current output. The recorder must no-op when no production context is active and must not alter any existing runner return type.

- [ ] **Step 4: Verify daily and episode behavior**

```bash
uv run python -m unittest tests.test_daily_run tests.test_episode_runner -v
```

Expected: all daily, episode, frontier, and applied resume tests pass.

- [ ] **Step 5: Commit resume accounting**

```bash
git add paper_radio/episodes/daily.py paper_radio/episodes/runner.py tests/test_daily_run.py tests/test_episode_runner.py
git commit -m "Record reused production agent jobs"
```

### Task 4: Activate and report usage in production CLI commands

**Files:**
- Modify: `paper_radio/cli.py`
- Modify: `tests/test_cli.py`
- Modify: `README.md`

- [ ] **Step 1: Write failing CLI output tests**

Patch the core runner functions, invoke `cmd_run_job`, `cmd_run_episode`, and `cmd_daily_run`, and assert non-dry output includes an `agent_usage` object with the run ID, durable paths, counts, totals, and per-stage data. Assert dry runs do not create `logs/agent-runs`.

- [ ] **Step 2: Verify CLI tests fail**

```bash
uv run python -m unittest tests.test_cli.CliTest.test_production_commands_report_agent_usage -v
```

Expected: output has no `agent_usage` object.

- [ ] **Step 3: Implement CLI activation**

Wrap non-dry `run-job`, `run-episode`, and `daily-run` execution in `activate_agent_usage(AgentUsageRecorder.create(...))`. Merge `recorder.summary().to_dict()` under `agent_usage` in the printed result. Keep dry-run output byte-compatible with the existing command and ordered-job lists.

- [ ] **Step 4: Document operational paths and semantics**

Add a concise README section explaining `logs/agent-runs/<run-id>`, captured versus missing usage, reused jobs, stage aggregation, and the fact that logs are local ignored artifacts.

- [ ] **Step 5: Run CLI and tooling tests**

```bash
uv run python -m unittest tests.test_cli tests.test_tooling_config -v
```

Expected: all CLI and tooling-contract tests pass.

- [ ] **Step 6: Commit CLI reporting**

```bash
git add paper_radio/cli.py tests/test_cli.py README.md
git commit -m "Report agent usage for production runs"
```

### Task 5: Final verification and review

**Files:**
- Verify all modified files

- [ ] **Step 1: Inspect the final diff and generated-artifact boundary**

```bash
git diff --check main...HEAD
git status --short --untracked-files=all
```

Expected: no whitespace errors and no generated usage logs staged or tracked.

- [ ] **Step 2: Run the complete quality gate**

```bash
uv run ruff check .
uv run pyright
uv run python -m unittest discover -s tests -v
```

Expected: zero Ruff errors, zero Pyright errors, and all unit tests pass.

- [ ] **Step 3: Run a fake local accounting smoke**

Use test-owned fake Codex events through the real recorder and verify `usage.jsonl` and `summary.json` contain executed, reused, missing, and per-stage totals without making a live model call.

- [ ] **Step 4: Request independent code review**

Review `main...HEAD` for data loss, subprocess behavior changes, token double-counting, resume double-counting, ignored-artifact leakage, and compatibility with isolated review workspaces.

- [ ] **Step 5: Commit any review fixes and rerun the complete quality gate**

```bash
uv run ruff check .
uv run pyright
uv run python -m unittest discover -s tests -v
```

Expected: all checks pass after the final reviewed diff.
