# Shared Agent Usage Accounting Design

**Date:** 2026-07-11
**Status:** Implemented and verified

## Problem

Paper Radio production jobs currently stream Codex usage to the terminal but do not persist it. The older frontier experiment scripts use `codex exec --json`, save per-call logs, parse `turn.completed.usage`, and aggregate totals. The shared production runner does none of those things, so both frontier and applied production runs lose exact token totals after terminal output disappears. Applied exposed the gap because its assessment stage creates many more Codex calls.

## Decision

Move usage accounting into the shared production execution boundary. Every production CLI run of `run-job`, `run-episode`, or `daily-run` will activate one usage recorder. Every Codex subprocess executed inside that context will use JSONL output, persist its raw event stream locally, and append a normalized job record immediately after the subprocess finishes. Higher-level runners will also record jobs that were reused rather than executed.

This is shared infrastructure. Frontier and applied must not have separate accounting implementations.

## Runtime artifacts

Each production invocation receives a unique run ID and writes under:

```text
logs/agent-runs/<run-id>/
  usage.jsonl
  summary.json
  events/
    <ordinal>-<job-slug>.jsonl
    <ordinal>-<job-slug>.stderr.log
```

`logs/` is already ignored by Git. These artifacts are durable local operational records, not shareable episode artifacts.

The event stream is retained because it is the only reliable recovery source if usage parsing changes. The normalized JSONL record contains:

- run ID and record timestamp;
- job ID and job kind, which serves as the stage name;
- agent and model;
- manifest and output paths;
- execution status: `executed`, `subprocess_failed`, or `reused`;
- elapsed subprocess seconds;
- usage status: `captured`, `missing`, `not_available`, or `reused`;
- the integer usage mapping emitted by the CLI; and
- local stdout/stderr event-log paths when applicable.

The recorder will preserve all usage keys emitted by Codex instead of assuming a fixed schema. This keeps `input_tokens`, `cached_input_tokens`, `output_tokens`, `total_tokens`, or future counters independently recoverable and prevents double-counting cached tokens as additive input.

## Execution boundary

`paper_radio.agents.runner.build_codex_command` will add `--json`. Both normal jobs and isolated review jobs will run Codex with text output captured. The runner will write the raw JSONL and stderr files, parse the last valid `turn.completed.usage` object, append the normalized record, and then preserve the current output-validation and publication behavior.

Usage instrumentation must not make a valid research job fail solely because usage is absent or malformed. Such a call is recorded with `usage_status: missing`, appears in the summary's missing-usage count, and remains auditable through the raw event log. A nonzero Codex exit remains a production failure and is recorded as `subprocess_failed` before the existing exception propagates.

Claude jobs will record elapsed time and status, with `usage_status: not_available`, until a separate Claude usage normalization is deliberately designed.

## Run context and resumption

A context-local recorder will be activated by the three production CLI commands. This avoids threading telemetry parameters through every pipeline function while remaining safe for concurrent contexts.

Higher-level resume checks will append one `reused` record for a job when an existing valid artifact is accepted. A recorder will suppress duplicate reuse records when the same review is validated first by `daily-run` and again by the nested episode runner. Executed attempts are never deduplicated.

Dry runs do not create usage directories because they execute no agent calls.

## Aggregation and user-visible output

`summary.json` will be rewritten after every appended record so a stopped run still has a current aggregate. It will contain:

- total, executed, failed, reused, captured-usage, and missing-usage call counts;
- raw token totals summed by usage key;
- token totals grouped by job kind/stage;
- elapsed subprocess seconds in total and by stage; and
- paths to the usage JSONL and summary.

On successful non-dry CLI completion, `run-job` and `run-episode` will print an object containing their existing result plus `agent_usage`. `daily-run` will add `agent_usage` beside the existing daily report fields. A concise stderr line at run start will expose the run ID and summary path for live monitoring and failure recovery.

## Compatibility

- `run_job` continues returning the command list.
- `run_episode` continues returning the executed command lists.
- `run_daily` continues returning `DailyRunReport`.
- Existing output schemas and research artifacts do not change.
- Existing frontier experiment accounting remains in place; production no longer depends on it.
- Raw usage artifacts remain ignored and are never committed with episode dossiers.

## Testing

Tests will cover:

1. extraction of the last valid Codex usage event and rejection of malformed usage values;
2. durable per-job JSONL, raw event logs, and summary aggregation;
3. captured, missing, failed, reused, and Claude-not-available states;
4. duplicate reuse suppression without suppressing executed attempts;
5. `--json` and captured subprocess output in normal and isolated-review paths;
6. CLI output for `run-job`, `run-episode`, and `daily-run`;
7. frontier and applied jobs flowing through the same recorder; and
8. the complete Ruff, Pyright, and unittest quality gate.

## Acceptance criteria

The implementation is complete when every executed production Codex job leaves a recoverable raw event log and normalized usage record, every reused job is visible once, missing usage is explicit, summaries aggregate by stage for both frontier and applied runs, and all existing production behavior remains green.
