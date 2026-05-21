# Paper Radio Refactor Plan

## Purpose

The current package works, but the root `paper_radio/` directory has become too flat. Too many unrelated concerns sit side by side: discovery, episode orchestration, agent jobs, generated-record validation, NotebookLM handoff, source fetching, and CLI glue.

This refactor should make the codebase easier to navigate without changing the production behavior.

## Implementation Status

Implemented. The root package now keeps `paper_radio.cli` as the public entry point and moves the former root-level implementation modules into package groups. No compatibility shim modules were added.

Follow-up contract cleanup is also implemented:

- schema definitions live in `paper_radio/contracts/schemas.py`
- job kind metadata lives in `paper_radio/agents/contracts.py`
- generated job rows do not carry `schema_path`
- `agent_jobs/schemas/*.schema.json` is generated from the registry
- `paper_radio.agents.runner` and `paper_radio.episodes.runner` no longer expose separate parsers; CLI routing stays in `paper_radio.cli`

## Non-Goals

- Do not broaden schemas outside explicit contract changes. Schema source objects live in `paper_radio/contracts/schemas.py`.
- Do not rewrite prompts.
- Do not change the production episode order.
- Do not add a database, framework, plugin layer, or runtime dependency.
- Do not preserve old internal import paths with compatibility shim files unless an external user is known to import them.

The repo is still young enough that clean internal boundaries are more valuable than keeping fossil module names alive.

## Public Surface To Preserve

Keep these stable:

- `paper_radio.cli:main`
- `paper-radio` console entry point
- `scripts/run_episode`
- documented CLI commands and flags
- generated artifact schemas under `agent_jobs/schemas/`, written from `paper_radio.agents.contracts`

Everything else inside `paper_radio/` can move if tests and commands are updated.

## Target Package Layout

```text
paper_radio/
  cli.py

  core/
    __init__.py
    config.py
    io.py
    paths.py

  records/
    __init__.py
    papers.py
    candidates.py

  discovery/
    __init__.py
    arxiv.py
    applied_domains.py
    org_signals.py
    source_fetch.py

  triage/
    __init__.py
    planning.py
    promotion.py

  episodes/
    __init__.py
    audit.py
    audio_review.py
    daily.py
    history.py
    manifest.py
    notebooklm_handoff.py
    planning.py
    runner.py

  agents/
    __init__.py
    contracts.py
    jobs.py
    runner.py

  contracts/
    __init__.py
    schemas.py

  validation/
    __init__.py
    outputs.py

  memory/
    __init__.py
    cards.py
    context.py
    notes.py

  prompts/
    __init__.py
    common.py
    memory.py
    review.py
    source_dossier.py
    triage.py
```

## Module Moves

| Current module | New module |
|---|---|
| `paper_radio.config` | `paper_radio.core.config` |
| `paper_radio.io` | `paper_radio.core.io` |
| `paper_radio.paths` | `paper_radio.core.paths` |
| `paper_radio.papers` | `paper_radio.records.papers` |
| `paper_radio.candidates` | `paper_radio.records.candidates` |
| `paper_radio.arxiv` | `paper_radio.discovery.arxiv` |
| `paper_radio.applied_domains` | `paper_radio.discovery.applied_domains` |
| `paper_radio.org_signals` | `paper_radio.discovery.org_signals` |
| `paper_radio.source_fetch` | `paper_radio.discovery.source_fetch` |
| `paper_radio.triage_planning` | `paper_radio.triage.planning` |
| `paper_radio.triage_promotion` | `paper_radio.triage.promotion` |
| `paper_radio.episode_history` | `paper_radio.episodes.history` |
| `paper_radio.episode_manifest` | `paper_radio.episodes.manifest` |
| `paper_radio.episode_planning` | `paper_radio.episodes.planning` |
| `paper_radio.episode_runner` | `paper_radio.episodes.runner` |
| `paper_radio.daily_run` | `paper_radio.episodes.daily` |
| `paper_radio.episode_audit` | `paper_radio.episodes.audit` |
| `paper_radio.audio_review` | `paper_radio.episodes.audio_review` |
| `paper_radio.notebooklm_handoff` | `paper_radio.episodes.notebooklm_handoff` |
| `paper_radio.agent_jobs` | `paper_radio.agents.jobs` |
| `paper_radio.agent_runner` | `paper_radio.agents.runner` |
| `paper_radio.output_validation` | `paper_radio.validation.outputs` |

## Dependency Direction

Keep imports flowing in this direction:

```text
core
  -> contracts
  -> records
  -> discovery
  -> triage
  -> memory
  -> prompts
  -> validation
  -> agents
  -> episodes
  -> cli
```

This is not a rigid architecture diagram. It is a guardrail. The important rule is that low-level modules should not import orchestration modules.

Expected boundaries:

- `core` imports only standard-library code.
- `contracts.schemas` imports only standard-library typing helpers.
- `records` can use `core`.
- `discovery` can use `core` and `records`.
- `triage` can use `core`, `records`, and `episodes.history`.
- `memory` can use `core`.
- `prompts` can use `memory` and `core`.
- `validation` can use `memory` and episode handoff helpers, but should avoid orchestration.
- `agents` can use `prompts`, `validation`, `memory`, and source validation.
- `episodes` can orchestrate across the other packages.
- `cli` should stay thin and call into workflow modules.

## Execution Plan

### Phase 1: Mechanical Move

Use `git mv` to move modules into the target package layout.

Add `__init__.py` files for new packages.

Do not change behavior in this phase.

### Phase 2: Import Rewrite

Update internal imports and tests to the new package paths.

Examples:

```python
from paper_radio.episodes.daily import run_daily
from paper_radio.agents.runner import run_job
from paper_radio.validation.outputs import validate_job_output
from paper_radio.records.papers import PaperRecord
```

Do not add compatibility shim modules such as `paper_radio/daily_run.py` unless a concrete external caller requires them.

### Phase 3: CLI Check

Keep `paper_radio/cli.py` as the stable entry point.

If it still feels too large after the package move, split command handlers into a follow-up module such as `paper_radio/cli_commands.py`. Do not combine this with the move unless necessary.

### Phase 4: Documentation Update

Update docs only where module paths are mentioned. CLI examples should remain unchanged.

### Phase 4b: Contract Registry Cleanup

Done. Keep job contracts narrow and centralized:

- add or edit schema objects in `paper_radio/contracts/schemas.py`
- register job kinds in `paper_radio/agents/contracts.py`
- derive manifest paths, schema paths, schema objects, and agent defaults from the registry
- keep generated job rows limited to `kind`, `job_id`, input/output paths, and domain fields
- regenerate artifacts with `uv run python -m paper_radio.cli init`, then rerun relevant planning commands

### Phase 5: Validation

Run:

```bash
uv run ruff check .
uv run pyright
uv run python -m unittest discover -s tests -v
uv run python -m paper_radio.cli audit-episodes
```

## Acceptance Criteria

- Root `paper_radio/` contains only `__init__.py`, `cli.py`, and package directories.
- No internal imports use old root-level module paths.
- Prompt builders and runners derive schema paths from `paper_radio.agents.contracts`.
- Generated job manifests under `agent_jobs/manifests/` do not include `schema_path`.
- All tests pass.
- `audit-episodes` passes.
- Existing documented CLI workflows still work.
- No compatibility shim files are introduced without a specific reason.

## Suggested First Commit

Keep the first commit boring:

- move modules
- update imports
- add package `__init__.py` files
- update docs
- run quality gate

Avoid mixing in behavioral fixes. If the move exposes a real bug, fix it in a separate commit or at least a separate section of the change.
