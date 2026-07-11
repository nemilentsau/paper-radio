# Clean Codex Home Isolation Design

**Date:** 2026-07-11
**Branch:** `codex/clean-codex-home-isolation`
**Status:** Approved for implementation planning

## Problem

Paper Radio already runs each paper review in a system-temporary workspace containing only the declared paper inputs, the review schema, and the staged output directory. Codex review commands also use `--ignore-user-config`. The July 10 production canary confirmed that this prevents access to unrelated papers, reviews, episode artifacts, and memory records.

The canary also exposed a separate source of process contamination. Headless Codex jobs received the user's global skill catalog and read files under `~/.codex/superpowers/skills`. This added mandatory workflow instructions, intermediate status output, redundant self-validation, and avoidable tool use. The behavior affected reviews and downstream episode jobs.

`codex exec --help` defines `--ignore-user-config` narrowly: it skips `$CODEX_HOME/config.toml`, while authentication still uses `CODEX_HOME`. Diagnostics established the actual discovery boundary:

- A clean `CODEX_HOME` with authenticated `auth.json` still reported `superpowers:using-superpowers` as available.
- A clean `HOME` plus a clean `CODEX_HOME` with the same authenticated `auth.json` reported the global superpowers skill as absent.

The root cause is that skill discovery is not controlled solely by `CODEX_HOME`; it also follows the process `HOME` and finds the user's real `~/.codex` tree.

## Goals

1. Run every Paper Radio `codex exec` job with a fresh temporary `HOME` and `CODEX_HOME`.
2. Preserve the user's existing local Codex authentication without copying the rest of the global Codex state.
3. Prevent global skills, plugins, memories, sessions, rules, and configuration from entering headless Paper Radio jobs.
4. Preserve repository instructions for non-review jobs and the existing staged-input boundary for review jobs.
5. Clean up temporary home state after successful and failed jobs.
6. Keep Claude execution unchanged.

## Non-Goals

- This is practical process isolation, not an adversarial security boundary.
- The change will not containerize Codex or restrict all absolute filesystem reads.
- The change will not remove repository `AGENTS.md` instructions from jobs that run in the repository.
- The change will not alter prompts, schemas, review scoring, model selection, or reasoning effort.
- The change will not change Claude Code authentication or execution.
- The change will not add API-key configuration as an alternative to the locally authenticated Codex CLI.

## Approaches Considered

### 1. Per-job temporary home — selected

Create a unique system-temporary `HOME` and nested `.codex` directory for each Codex job. Link only the existing `auth.json`, launch the job, and remove the temporary home in a `finally` block.

This provides deterministic clean state, supports concurrent jobs, and leaves no reusable skill or session directory that can drift over time.

### 2. Persistent sanitized home

Maintain a reusable Paper Radio-specific home outside the repository. This would avoid recreating directories, but it would accumulate sessions, caches, configuration, or future skill installations. The persistent directory would become another stateful environment requiring maintenance and audits.

### 3. Containerized agent execution

Run the Codex CLI inside a container with explicit mounts. This would create a stronger filesystem boundary but would complicate local authentication, CLI updates, source staging, and macOS operation. It is disproportionate to the observed process-noise problem.

## Architecture

### Isolated environment boundary

Add `paper_radio/agents/codex_home.py` with a focused context manager that owns temporary Codex home preparation and cleanup.

For an inherited environment mapping, the context manager will:

1. Resolve the source Codex home from inherited `CODEX_HOME` when set, otherwise from inherited `HOME/.codex`.
2. Require the source `auth.json` to resolve to a regular file before launching Codex.
3. Create a unique mode-`0700` temporary directory under the system temporary root.
4. Create a mode-`0700` `.codex` directory inside that temporary home.
5. Create `.codex/auth.json` as a symlink to the resolved source authentication file.
6. Copy the inherited environment mapping and replace only `HOME` and `CODEX_HOME` with the temporary paths.
7. Yield the isolated environment and paths to the caller.
8. Recursively remove the temporary home on context exit.

The temporary home will not contain `config.toml`, `AGENTS.md`, skills, superpowers, plugins, rules, memories, session history, browser state, MCP configuration, or caches.

The authentication symlink avoids a second persistent credential copy. If Codex updates the authentication file in place, it retains the existing authentication behavior. If Codex replaces the symlink, the replacement remains temporary and is deleted with the isolated home.

Cleanup failures will be logged as warnings and will not mask a successful output or the original job exception. This matches the existing isolated review-workspace cleanup policy.

### Command invariant

Every command built by `build_codex_command` will include:

- `--ephemeral`, so Codex does not intentionally persist the session.
- `--ignore-user-config`, as an explicit defense even though the temporary `CODEX_HOME` has no configuration file.

Clean-home execution is a runner-level invariant, not a per-job contract option. The `codex_ignore_user_config` field and its job-specific values will be removed from `JobContract` so a new job kind cannot accidentally opt out.

Model and reasoning settings will continue to be passed explicitly on the command line.

### Runner integration

Add one internal Codex subprocess helper in `paper_radio/agents/runner.py`. It will enter the isolated-home context and call `subprocess.run` with:

- the existing command;
- the existing job working directory;
- the isolated environment mapping;
- `check=True` and the current output-capture behavior.

Both Codex paths will use this helper:

1. Review jobs running inside `isolated_review_workspace`.
2. Non-review jobs running from the project root.

`check_agent_available("codex")` will continue to run `codex --version` in the ordinary environment because it is a local CLI availability check rather than a content-producing agent job.

Claude commands will continue to run with their current environment and structured-output handling.

## Data Flow

For a Codex review job:

1. Validate the manifest and declared paper sources.
2. Write the generated review schema in the project.
3. Build the Codex command with explicit model, reasoning, schema, sandbox, ephemeral, and user-config flags.
4. Stage the declared review inputs in the isolated review workspace.
5. Create the isolated temporary home and authenticated `.codex` directory.
6. Launch Codex with the review workspace as `cwd` and the isolated environment.
7. Validate the staged review output.
8. Atomically publish the validated review.
9. Remove the temporary Codex home and review workspace.

For every other Codex job, the same temporary home is used while the existing project-root working directory, output validation, sidecar generation, and completion side effects remain unchanged.

## Failure Handling

### Missing authentication

If the inherited Codex home does not contain a readable regular `auth.json`, environment preparation will raise a clear `RuntimeError` before `codex exec` starts. The message will identify the expected authentication path without exposing credential contents.

### Codex subprocess failure

The original `subprocess.CalledProcessError` will propagate. Temporary home cleanup will still run. Existing review behavior will continue to preserve any canonical review when the isolated rerun fails.

### Invalid generated output

Output validation and canonical-output preservation remain unchanged. The temporary home will be removed after validation failure.

### Cleanup failure

An `OSError` during temporary-home removal will produce a warning. It will not replace a successful result or an existing job exception.

## Testing Strategy

### Environment unit tests

Add `tests/test_codex_home.py` to cover distinct branches and durable side effects:

- inherited `CODEX_HOME` selects the source authentication file;
- absent `CODEX_HOME` falls back to inherited `HOME/.codex`;
- missing authentication fails before yielding;
- the yielded environment replaces both `HOME` and `CODEX_HOME` without mutating the source mapping;
- the temporary `.codex` contains only the `auth.json` link at creation time;
- successful exit removes the temporary home;
- exceptional exit removes the temporary home while preserving the original exception;
- cleanup failure logs a warning without masking completed work.

### Runner tests

Update `tests/test_agent_runner.py` to verify:

- every Codex command includes `--ephemeral` and `--ignore-user-config`, including a job kind that previously did not opt into the latter;
- Codex review subprocesses receive the isolated environment;
- Codex non-review subprocesses receive the isolated environment;
- the review and non-review launch paths use the same helper;
- Claude subprocess arguments and environment behavior do not change;
- existing canonical-review preservation tests still pass.

Tests will assert observable environment values, filesystem contents, cleanup, output files, and propagated errors rather than merely asserting that a context manager was called.

### Full quality gate

Run:

```bash
uv run ruff check .
uv run pyright
uv run python -m unittest discover -s tests -v
```

### Live diagnostic

Run one low-cost authenticated Codex diagnostic through the new isolated environment from an empty working directory. The prompt will ask whether `superpowers:using-superpowers` appears in the available skill catalog. Acceptance requires the exact result `SUPERPOWERS_ABSENT`.

The diagnostic will use `--ephemeral`, a low reasoning setting, and no paper or episode inputs. It is not a production episode run.

## Documentation

Update the existing headless-agent documentation to state that all Paper Radio Codex jobs run with temporary clean `HOME` and `CODEX_HOME` values while reusing only local authentication. Clarify that `--ignore-user-config` alone is insufficient for skill isolation.

## Acceptance Criteria

1. Every content-producing `codex exec` launched by Paper Radio receives a unique temporary `HOME` and `CODEX_HOME`.
2. The temporary `.codex` begins with only an `auth.json` symlink.
3. All Codex commands include `--ephemeral` and `--ignore-user-config`.
4. Review jobs preserve their declared-input workspace isolation and atomic publication behavior.
5. Non-review Codex jobs retain their existing project-root inputs and output side effects.
6. Claude jobs are behaviorally unchanged.
7. Temporary Codex homes are removed after success and failure.
8. Missing authentication produces a pre-launch error with no generated output.
9. Ruff, Pyright, and the full unit-test suite pass.
10. The live clean-home diagnostic returns `SUPERPOWERS_ABSENT`.
