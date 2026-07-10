# Reviewer Isolation And GPT-5.6 Sol Design

**Date:** 2026-07-09  
**Status:** Approved for implementation planning
**Branch:** `codex/reviewer-isolation`

## Problem

Paper Radio review jobs currently run from the repository root. The review prompt names the intended paper inputs, but the agent can still discover other review JSON files, prior episode artifacts, memory cards, and unrelated repository context. The 2026-07-09 frontier canary showed this contamination directly: later review agents inspected information outside their assigned paper, including earlier review results. Those reviews were substantive, but their scores were not clean independent measurements.

The Codex job contracts also pin every headless job to `gpt-5.5`. The project should move the complete Codex pipeline to the approved GPT-5.6 Sol model ID, `gpt-5.6-sol`, while preserving the current job-specific reasoning levels.

## Goals

1. Give each paper review a minimal working directory containing only that review's declared inputs and schema.
2. Prevent accidental discovery of earlier reviews and unrelated repository artifacts.
3. Validate a generated review before it can replace the canonical review record.
4. Apply the same practical isolation behavior to Codex and Claude review jobs.
5. Preserve all current manifest paths, prompt paths, output schemas, resumability rules, and downstream episode behavior.
6. Upgrade every headless Codex job contract from `gpt-5.5` to `gpt-5.6-sol` without changing its reasoning effort.

## Non-Goals

- This is not a hostile-process security sandbox. An agent deliberately attempting to read a known absolute path outside its working directory is outside this design's guarantee.
- Non-review jobs will continue to run from the repository root because selection, dossier, research-idea, and memory jobs intentionally combine multiple project artifacts.
- Review schemas and scoring semantics will not change.
- Review concurrency, retries, caching, and token-budget policy will not change.
- Historical documents and experiment records that mention `gpt-5.5` will remain unchanged when they describe a completed run.
- The production runner will not add a separately billed model probe before every job.

## Approaches Considered

### Prompt-only restriction

Add a prompt instruction forbidding unrelated reads and set `--ignore-user-config`. This is inexpensive, but the repository remains discoverable and the restriction is behavioral only. It does not address the root cause observed in the canary: review jobs start in a directory containing other reviews.

### Per-review staged workspace

Copy only the declared inputs and review schema into a temporary directory, run the agent there, validate there, and publish only a valid output. This directly removes the files that caused accidental contamination and works with both supported agents. This is the selected design.

### OS or container sandbox

Use a macOS sandbox profile or container to forbid every undeclared filesystem read. This provides a stronger security boundary but adds platform-specific configuration, authentication mounting, cleanup, and debugging complexity. The current problem does not justify that cost.

## Components

- `paper_radio/agents/review_workspace.py`: a focused staging and publication boundary. It prepares a review workspace, exposes its root to the runner, validates safe relative paths, publishes a validated output atomically, and owns cleanup behavior.
- `paper_radio/agents/runner.py`: routes only review jobs through the staged workspace and continues to execute every other job from the project root.
- `paper_radio/agents/contracts.py`: pins all active Codex contracts to `gpt-5.6-sol` and enables `codex_ignore_user_config` for reviews.
- `paper_radio/prompts/review.py`: makes the staged input list exhaustive and carries the essential Paper Radio review rules that can no longer be inherited from repository-level agent instructions.
- `tests/test_agent_runner.py` and focused workspace tests: prove staging, execution roots, validation-before-publication, failure behavior, and cleanup without relying only on subprocess call assertions.

## Isolation Boundary

Isolation applies only when `job["kind"] == "review"`.

For each review invocation, the runner creates a system temporary directory with a recognizable prefix containing the paper ID. The temporary directory is outside the repository so parent-directory configuration and repository discovery do not apply.

The runner copies, rather than symlinks, exactly these files:

- Every path in the review job's `input_paths`.
- `agent_jobs/schemas/review-record.schema.json`.

Review-job construction must declare both the paper metadata Markdown and extracted full text. When an episode manifest supplies an explicit paper path, the job keeps that path; otherwise it uses the canonical `data/papers/<paper-id>.md` path. This matters for `daily-run`, which creates the first review manifest before the final episode manifest exists. Isolation must not remove metadata that reviewers previously found only by exploring the repository.

The copied files retain their repository-relative paths inside the temporary directory. A prompt that currently names `data/papers/arxiv-2607.07368.md` or `data/papers/fulltext/arxiv-2607.07368.txt` therefore remains correct without a second prompt format.

The staging helper rejects absolute paths, paths that resolve outside the project root, missing inputs, directories, and undeclared extra inputs. It creates the canonical relative output parent, such as `data/reviews/`, inside the temporary directory but does not copy any existing review into it.

The temporary directory deliberately excludes:

- Other review JSON files.
- Candidate and shortlist batches.
- Episode manifests and dossiers.
- Memory cards and series history.
- Git metadata.
- Repository `AGENTS.md` and `CLAUDE.md` files.
- User-provided skills or repository-wide agent configuration.

This is a practical independence boundary: normal agent exploration sees only the assigned paper. It is not represented as protection against a malicious process with prior knowledge of absolute host paths.

## Agent Execution

The existing `run_job` entry point remains the public runner interface.

For non-review jobs, behavior stays unchanged.

For review jobs, `run_job` delegates to an isolated-review execution path:

1. Validate the canonical paper inputs before staging.
2. Create and populate the temporary workspace.
3. Build the existing review prompt from the unchanged manifest row.
4. Run the agent with the temporary workspace as `cwd`.
5. Write or capture the result at the staged `output_path`.
6. Validate the staged result against the existing review contract and expected paper ID.
7. Atomically publish the validated bytes to the canonical project output path.
8. Remove the temporary workspace in all success and failure paths.

Codex review jobs will use `--ignore-user-config`, matching the existing shortlist and episode-selection protection. Authentication still comes from `CODEX_HOME`, as supported by the installed Codex CLI. Claude will run from the same staged workspace and its captured structured output will be written there before validation.

The prompt will also state that the staged `Paper inputs to read` list is exhaustive. Because repository `AGENTS.md` and `CLAUDE.md` files are intentionally absent, the prompt will explicitly preserve the essential domain rules: score research quality separately from podcast value, allow weak papers only when analytically useful, and keep the review compact, skeptical, concrete, and source-grounded. These instructions are defense in depth and not the primary isolation mechanism.

## Publication And Failure Semantics

The canonical output is `data/reviews/<paper-id>.json`.

No agent writes directly to that file during review generation. After staged validation succeeds, the runner writes the validated output to a temporary sibling of the canonical destination and replaces the destination atomically.

Consequences:

- A subprocess failure leaves the canonical review unchanged.
- Missing or malformed staged output leaves the canonical review unchanged.
- A schema-valid but semantically invalid review leaves the canonical review unchanged.
- A valid rerun replaces the prior canonical review in one filesystem operation.
- Cleanup failures must not convert a valid review into a failed publication, but they should produce a visible warning.
- Publication failures remain fatal and preserve the prior canonical review whenever the filesystem permits atomic replacement.

The existing resume rule remains: a valid canonical review is reused unless the caller explicitly requests a fresh run through an existing supported workflow.

## Model Upgrade

`paper_radio.agents.contracts.CODEX_MODEL` will change from `gpt-5.5` to the explicit model ID `gpt-5.6-sol`.

The identifier and supported reasoning efforts are documented in the [OpenAI model catalog](https://developers.openai.com/api/docs/models).

The change applies to:

- Candidate shortlist
- Review-backed episode selection
- Paper review
- Source dossier
- Memory-card selection
- Research ideas
- Memory promotion

The existing reasoning efforts remain unchanged: `high` for the main pipeline jobs and `xhigh` for research ideas. The alias `gpt-5.6` will not be used because the explicit Sol ID makes the intended capability tier reviewable and prevents alias drift.

Historical run reports, stability notes, and experiment commands that accurately record `gpt-5.5` will not be rewritten. Active contract tests and current operational documentation will be updated.

Model entitlement cannot be proven by `codex --version`, and the CLI does not expose an offline model catalog. Implementation verification will therefore include one minimal live `gpt-5.6-sol` Codex smoke invocation. Production code will not add a recurring probe because the first real job already provides the same entitlement signal and an extra probe would add cost and latency.

## Testing

Before changing tests, implementation must follow `.claude/skills/testing/SKILL.md`.

Automated coverage must demonstrate:

1. Review contracts use `gpt-5.6-sol` and preserve their reasoning effort.
2. All other active Codex contracts also use `gpt-5.6-sol`.
3. Historical documentation fixtures are not mechanically rewritten.
4. Codex review commands include `--ignore-user-config`.
5. Codex and Claude review subprocesses receive the staged directory as `cwd`.
6. The staged directory contains every declared input and the review schema.
7. An unrelated sentinel file in the project root is not copied into staging.
8. Existing canonical reviews are not copied into staging.
9. A valid staged review is published to the canonical output path.
10. A subprocess failure does not overwrite an existing canonical review.
11. Invalid JSON, schema failure, wrong paper ID, and placeholder output do not overwrite an existing canonical review.
12. Temporary workspaces are cleaned after success and after each failure mode.
13. Non-review jobs retain their existing repository-root execution behavior.

Verification commands remain:

```bash
uv run ruff check .
uv run pyright
uv run python -m unittest discover -s tests -v
```

## Rollout

1. Run the automated quality gate.
2. Run one minimal live Codex invocation with `gpt-5.6-sol` to verify current account access.
3. Use low-level `run-job` only for an explicit one-paper review isolation diagnostic.
4. Inspect the diagnostic output and agent trace for any access to unrelated review or episode files.
5. Run exactly one uncapped frontier canary through the normal `daily-run` production path.
6. Compare review-score spread, output substance, elapsed time, and token use with the 2026-07-09 canary.

## Acceptance Criteria

- A review agent's normal working directory contains only its declared paper inputs, the review schema, and its output directory.
- Later reviewers cannot discover earlier review files through normal relative filesystem exploration.
- Both Codex and Claude review paths validate before canonical publication.
- Failed review attempts leave existing canonical reviews byte-for-byte unchanged.
- Downstream selection and dossier jobs consume the same canonical review paths as before.
- All active Codex job contracts use `gpt-5.6-sol` with unchanged reasoning efforts.
- One live Sol smoke and one isolated review diagnostic succeed before the next production canary.
- Ruff, Pyright, and the full unittest suite pass.
