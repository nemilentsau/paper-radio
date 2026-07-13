# Agent Instructions

## Python Tooling

- Use `uv` for Python dependency management and command execution.
- Keep a dedicated `.venv` in this repo. Create or refresh it with `uv sync --extra dev`.
- Do not rely on a global Python environment for project commands.
- Run Python commands through `uv run`, for example:
  - `uv run python -m paper_radio.cli init`
  - `uv run python -m paper_radio.cli run-episode --episode-path episodes/2026-05-12/01_peft --agent codex`
  - `uv run python -m unittest discover -s tests -v`
  - `uv run ruff check .`
  - `uv run pyright`

## Quality Gate

All Python code must be checked with Ruff and Pyright.

## Testing Skill

- Before writing or changing tests, read `.claude/skills/testing/SKILL.md` and apply its testing discipline.
- Tests should cover branches, boundaries, failure modes, and idempotence for filesystem/startup-style behavior.
- Prefer assertions on return values, written files, validation errors, and durable side effects over assertions that a mock was called.
- For prompt builders, test stable data contracts such as embedded records, paths, schemas, and sanitized inputs. Avoid tests that only pin exact prose phrasing.
- Delete redundant examples when they cover the same branch and boundary as an existing test.
- If the testing skill's generic examples mention `backend` or `pytest`, use this repo's `uv run python -m unittest discover -s tests -v` command instead.

Before claiming Python work is complete, run:

```bash
uv run ruff check .
uv run pyright
uv run python -m unittest discover -s tests -v
```

## Project Notes

- This is the `paper-radio` repo.
- This repo is standalone for now. Reuse proven patterns from `landscape_of_consciousness`, but do not add a runtime dependency on that project until a shared boundary is obvious.
- `agent_jobs/manifests/*.jsonl` and `agent_jobs/schemas/*.json` are generated artifacts. Derive schema paths from `paper_radio.agents.contracts`, not from job rows.
- Do not commit PDFs, extracted paper fulltext, candidate batches, triage records, runtime `data/reviews` JSON, generated job manifests, `script.json`, or NotebookLM audio exports. Commit every published episode's durable evidence under `episodes/<listing-date>/<slug>/audit/`, including the full review JSON for every reviewed paper. Keep shareable episode dossiers, `episode_angle.json`, `data/series/episode_angles.jsonl`, and curated memory in Git.
- NotebookLM is only the final audio handoff target. Research, triage, review, scoring, and source-dossier generation should run through local Python plus headless Codex CLI or Claude Code jobs.
- For NotebookLM audio, use Deep Dive format with Long length. Do not choose Debate as the NotebookLM format; critique and adversarial framing belong in the custom prompt and factual source dossier.
- When asked to generate NotebookLM audio, use the already-open Google Chrome window through Chrome automation so the logged-in NotebookLM session can upload the handoff files and start generation. Do not substitute `open https://notebooklm.google.com`, manual instructions, or a local audio-generation workaround. If Chrome automation is unavailable after the documented extension checks, say that plainly and stop.
- Keep generated paper, review, and episode records schema-shaped so they can be validated, resumed, and used as NotebookLM bundle inputs.
- `script.json` is a historical artifact name borrowed from the reference project. Its content must be factual NotebookLM source material, especially `research_dossier_markdown`; do not create dialogue, host banter, stage directions, or performed scripts.

## Artifact Durability Policy

Use three explicit storage tiers:

1. Commit published episode evidence under `episodes/<listing-date>/<slug>/audit/`. The capsule contains the candidate-universe receipt, compact paper snapshots in `reviewed_papers.json`, full review JSON under `reviews/` for every selected and rejected reviewed paper, the exact episode selection, and the final run receipt.
2. Commit compact editorial and memory state, including `data/editorial/*.jsonl`, `data/series/episode_angles.jsonl`, `data/memory/cards/`, and `data/memory/vocab.json`.
3. Keep raw sources and reproducible runtime state ignored: `.paper-radio/`, `agent_jobs/manifests/`, `data/candidates/`, `data/papers/`, runtime `data/reviews/`, `data/triage/`, `logs/`, PDFs, extracted full text, `script.json`, and NotebookLM audio.

An episode is not production-complete until its audit capsule is finalized, validates successfully, and is published with the episode. `--fresh` may clear ignored runtime caches, but it must never delete or replace a published episode. Use the token-confirmed lifecycle commands for an intentional baseline reset or episode replacement.

## Production Pipeline Rules

- Do not run episode production through inline shell snippets or ad hoc one-off command sequences.
- Use `scripts/run_episode --episode-path <episode-dir> --agent codex|claude` for production episode runs.
- Run exactly one episode unless the user explicitly asks for a batch.
- The ordered runner must preserve this sequence:
  1. run every required `review-<paper-id>` job
  2. validate that review records are substantive and not placeholders
  3. run the memory-card-selection job for the episode
  4. run the single source-dossier job for the episode
  5. prepare the `notebooklm_bundle/research_dossier.md`, `notebooklm_bundle/HANDOFF.md`, and `episode_angle.json` handoff artifacts
  6. run post-dossier research-ideas and memory-promotion jobs unless `--dossier-only` was requested
  7. finalize and validate the audit capsule before publishing the episode
- `run-job` is low-level debugging/comparison only. Do not use it as the production path for a whole episode.

## Candidate Discovery Rules

- Production discovery is identified by the arXiv `--listing-date`, which also defines the episode date. `--candidate-date` is diagnostic compatibility only and must not be used to define a production announcement batch.
- Production discovery must pull the full intended arXiv submitted-date window before any shortlist, review, or episode selection work starts.
- Do not use `--max-candidates-per-query`, `max_candidates_per_query`, `min_candidates`, or any other size setting as a production candidate-universe cap. Size caps are only for explicit smoke tests, diagnostics, or unit tests.
- `--page-size` is only an arXiv pagination/request-size setting. It must not change the semantic candidate universe.
- `min_candidates` is only a fallback threshold after a submitted-date window has been fully exhausted; it is not permission to stop after the first few papers.
- Unless the user explicitly says this is a capped test run, treat frontier/applied `daily-run` and `candidate-preset` work as production discovery. If a normal arXiv day produces a tiny batch such as ~10 papers, stop and inspect the fetch path, flags, and generated candidate JSON before proceeding.
- Review limits, shortlist limits, and episode paper limits are downstream selection controls. They must never shrink the initial candidate batch.

## Paper Radio Domain Rules

- The output unit is an episode, not a paper.
- Keep separate scores for research quality and podcast value.
- Weak papers are allowed into the queue only when they are analytically useful, entertaining to critique, or valuable for comparison.
- Hugging Face trends are popularity signals, not quality signals.
- Review memos should be compact, concrete, and source-grounded. Avoid long generic summaries.
- NotebookLM bundles should contain factual dossiers, critique notes, and source material. NotebookLM generates the conversation.

## Headless Agent Rules

- Use the locally installed/authenticated Codex CLI or Claude Code CLI.
- Run every content-producing Codex job through the project's shared temporary clean `HOME` and `CODEX_HOME` launcher; preserve only the existing local `auth.json`, and do not bypass this boundary with direct `codex exec` calls.
- Do not tell the user to configure API keys for Claude Code headless unless an actual CLI error proves local auth is unavailable.
- Claude Code should run in normal print mode through the project runner; do not use `--bare` unless the user explicitly requests it.
