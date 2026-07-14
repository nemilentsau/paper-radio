# Paper Radio

Paper Radio is a local pipeline for turning daily research papers into
NotebookLM-ready audio episode bundles.

The important idea: Paper Radio does the research judgment, source selection,
critique, and dossier writing. NotebookLM is only the final audio renderer.

The current system can:

1. Pull arXiv candidates through discovery presets.
2. Assess every applied-domain candidate from its complete abstract before spending enrichment or review budget.
3. Shortlist candidates, review the shortlisted papers in isolation, and select the episode from reviews.
4. Fetch PDFs and extracted full text.
5. Generate compact paper review records with separate research and podcast scores.
6. Select which durable memory cards should guide the episode.
7. Build one episode-level factual source dossier and compact editorial angle record.
8. Prepare a NotebookLM handoff bundle.

The current memory layer is intentionally lightweight: each completed source
dossier writes a per-episode `memory_note.md`, then a validated promotion job can
create or update small durable cards under `data/memory/`.

## Project Status

Working today:

- arXiv candidate discovery
- headless Codex or Claude Code jobs for shortlist, review, episode selection, and source dossiers
- per-paper review isolation through temporary workspaces containing only declared paper inputs and the review schema
- clean per-job `HOME` and `CODEX_HOME` isolation for every headless Codex job, preserving only local authentication
- `gpt-5.6-sol` as the pinned model for all contract-backed headless Codex pipeline jobs, with job-specific reasoning levels preserved
- ordered single-episode production runner
- NotebookLM handoff bundle with recommended sources and prompt
- quality gates for review and dossier outputs
- durable per-episode audit capsules containing the complete candidate receipt,
  a compact snapshot and full review for every reviewed paper, the exact
  selection, and the run receipt
- episode artifact auditing via `validate-episode` and `audit-episodes`, without
  relying on ignored runtime caches
- basic promoted memory: episode notes, durable cards, vocab validation, and
  explicit memory-card selection before dossier generation
- arXiv discovery presets for frontier ML and applied-domain ML
- complete applied-domain abstract assessment with explicit `advance`, `hold`, and `drop` outcomes
- a validated applied editorial shortlist of at most ten papers, including at most two `hold` papers
- lightweight post-audio review templates for listener feedback

Planned next:

- collect the Phase 1 enrichment shadow window and use the retrospective report
  to design the next review-funnel experiment
- broader discovery lanes after that: Hugging Face papers, research blogs, and non-arXiv domain indexes
- richer portfolio selection across source lanes
- weekly and monthly memory products

Current sources of truth:

- [Product and architecture note](docs/idea.md)
- [Applied-domain production guide](docs/applied-domain-plan.md)
- [Paper relevance filtering strategy](docs/paper-relevance-filtering-strategy.md):
  adopted staged funnel and the gate for future review-funnel changes.
- [Human-in-the-loop review](docs/human-in-the-loop.md): implemented editorial
  console, durable decisions, and remaining human-review work.
- [Cleanup plan](docs/cleanup-plan.md): the one open structural cleanup item,
  replacing global review-job manifest state.

Durable evidence and design records:

- [Shortlist stability summary](docs/triage-shortlist-stability-compact.md):
  compact readout of the 2026-05-25 shortlist-stability probe.
- [Shortlist stability full notes](docs/triage-shortlist-stability.md):
  detailed run notes and position-bias analysis from the same probe.
- [Announcement-batch and audit-capsule design](docs/superpowers/specs/2026-07-12-announcement-batches-and-durable-audit-capsules-design.md):
  implemented production identity and evidence policy.
- [Frontier order-robustness result](reports/experiments/2026-07-12-frontier-order-robustness-v3/comparison.md):
  completed comparison, classified `inconclusive`.

## Setup

Use `uv` and keep dependencies inside this repo's `.venv`.

```bash
uv sync --extra dev
uv run python -m paper_radio.cli init
```

## Quality Gate

Before claiming Python changes are complete, run:

```bash
uv run ruff check .
uv run pyright
uv run python -m unittest discover -s tests -v
```

## Artifact Policy

Paper Radio uses three storage tiers:

1. **Committed episode evidence.** Every published episode keeps its audit
   capsule under `episodes/<listing-date>/<slug>/audit/`. This includes the
   candidate-universe receipt, compact paper snapshots in
   `reviewed_papers.json`, full review JSON under `reviews/` for every selected
   and rejected reviewed paper, the exact episode selection, and the final run
   receipt.
2. **Committed compact editorial and memory state.** Human decisions under
   `data/editorial/`, compact episode-angle history, memory cards, and memory
   vocabulary remain reviewable in Git.
3. **Ignored raw and runtime state.** `.paper-radio/` staging, candidate batches,
   runtime paper and review caches, triage output, generated job manifests,
   logs, PDFs, extracted full text, `script.json`, and NotebookLM audio are local
   reproducible artifacts.

Runtime `data/reviews/<paper-id>.json` files are disposable. Published
`episodes/**/audit/reviews/<paper-id>.json` files are durable evidence and must
be committed. An episode is not production-complete until its capsule is
finalized, validates successfully, and is published with the episode.

## Daily Episode Run

The simplest production path is `daily-run`.

Production discovery starts from the arXiv `--listing-date`. That date defines
the episode identity and resolves to one exact submitted-at interval using
`config/arxiv_announcement_schedule.yaml`; candidate artifacts are stored under
the same listing date. `--run-date` records when the pipeline executed and
defaults to today.

For example, the July 10, 2026 listing covers the inclusive UTC interval
`2026-07-08T18:00:00Z` through `2026-07-09T17:59:59Z`. The production command is:

```bash
uv run python -m paper_radio.cli daily-run \
  --run-date 2026-07-13 \
  --listing-date 2026-07-10 \
  --preset frontier \
  --episode-slug 01_frontier_ml_roundup \
  --title "Frontier ML roundup for 2026-07-10" \
  --episode-type frontier_ml_roundup \
  --agent codex
```

`--candidate-date` is diagnostic compatibility for an explicit submitted-date
window. It does not carry production announcement-batch or episode-date
semantics and must not be used for production discovery.

Add `--fresh` to clear the listing-date candidate batch and ignored
candidate-derived runtime caches before a new run. It never deletes or replaces
a published episode. If the final episode path already exists, the run stops
before discovery and directs the operator to the explicit replacement flow.

For applied-domain episodes, switch the preset. The production path is:

```text
domain-only submitted-date discovery
-> complete abstract assessment for every candidate
-> advance/hold pool
-> affiliation/venue/popularity enrichment
-> applied editorial shortlist (maximum 10)
-> isolated PDF reviews
-> review-backed episode selection and dossier
```

The assessment jobs partition candidates into deterministic groups of at most
40 for context management. **Forty is not a production candidate cap:** every
candidate in the exhausted submitted-date window must appear exactly once in a
validated assessment before the pool is built. `drop` candidates do not enter
enrichment or review, but remain auditable in the original candidate batch and
assessment outputs. The shortlist may send at most two `hold` candidates and
at most ten total papers to isolated full review.

The corresponding July 10 applied-domain production run uses the same complete
announcement batch:

```bash
uv run python -m paper_radio.cli daily-run \
  --run-date 2026-07-13 \
  --listing-date 2026-07-10 \
  --preset applied \
  --episode-slug 02_applied_domain_ml_roundup \
  --title "Applied-domain ML roundup for 2026-07-10" \
  --episode-type applied_domain_ml_roundup \
  --agent codex
```

Use conservative page sizes when needed, but do not cap the production candidate
universe. `--max-candidates-per-query` is only for smoke tests and diagnostics.
If arXiv is slow but not throttling, increase `--request-timeout-seconds`, for
example `--request-timeout-seconds 90`; the default can also be set with
`PAPER_RADIO_ARXIV_REQUEST_TIMEOUT_SECONDS`.
The arXiv Export API is a legacy API with strict
shared limits; Paper Radio serializes those requests and spaces them by at least
three seconds. If a candidate fetch returns HTTP 429 or times out, stop the run
and retry later or reuse a cached candidate batch.

Discovery presets live in `config/discovery_presets.yaml`. Production
`frontier` and `applied` discovery both resolve one exact submitted-at interval
from `--listing-date`; neither falls back to a different announcement batch.
The applied preset has ten domain-only category queries and does not require an
AI/ML arXiv cross-list. AI relevance is decided from each paper's complete title
and abstract through the structured applied assessment, not by a keyword filter
or category gate. The generic frontier enrichment and shortlist path is
unchanged and never creates applied assessment or applied-shortlist jobs.

All candidate lanes exclude papers that already appear in prior episode
manifests before writing `data/candidates/...`. This applies to core CS pulls
and applied-domain pulls alike; intentional repeats must be handled later with
the episode repeat-paper policy.

To fetch candidates without running an episode:

```bash
uv run python -m paper_radio.cli candidate-preset \
  --preset applied \
  --listing-date 2026-07-10
```

You can also reuse an existing candidate batch:

```bash
uv run python -m paper_radio.cli daily-run \
  --run-date 2026-07-14 \
  --listing-date 2026-07-10 \
  --preset applied \
  --candidate-path data/candidates/2026-07-10/arxiv_applied_domain.json \
  --episode-slug 02_applied_domain_ml_roundup \
  --title "Applied-domain ML roundup for 2026-07-10" \
  --episode-type applied_domain_ml_roundup \
  --agent codex
```

## Production Episode Runner

For an existing episode directory, use the ordered runner:

```bash
scripts/run_episode --episode-path episodes/2026-07-10/01_frontier_ml_roundup --agent codex
```

The runner deliberately executes exactly one episode:

1. Run every required `review-<paper-id>` job.
2. Validate that review records are substantive and not placeholders.
3. Run the memory-card-selection job for the episode.
4. Run the source-dossier job.
5. Prepare `notebooklm_bundle/research_dossier.md`, `HANDOFF.md`, and
   `episode_angle.json`.
6. Run post-dossier research-ideas and memory-promotion jobs unless
   `--dossier-only` was requested.

If an episode directory was created before memory-card-selection jobs existed,
regenerate its job manifests before resuming production:

```bash
uv run python -m paper_radio.cli plan-episode \
  --episode-path episodes/<date>/<episode-slug>
```

Use `run-job` only for low-level debugging or comparison. Do not use it as the
normal production path for a whole episode.

### Agent usage accounting

Every non-dry `daily-run`, `run-episode`, and `run-job` creates a local run
directory at `logs/agent-runs/<run-id>/` and reports its aggregate under
`agent_usage` in the command's JSON output. `run-job` and `run-episode` report
compact execution metadata under `result`, including the executed command
count, without serializing agent argv or prompts. `daily-run` preserves its
report fields at the top level. At startup, each command also prints the run ID
and summary path to stderr so the durable record remains discoverable if
production fails before the final JSON is printed. The directory contains:

- `usage.jsonl`: one structured record for each executed attempt or reused job;
- `summary.json`: current call counts, elapsed time, token totals, and per-stage
  aggregates;
- `events/`: the raw stdout and stderr captured for each executed agent job.

Codex records have `usage_status: captured` when a valid structured usage event
was returned and `missing` when the job ran without one. Other agents are
reported as `not_available`. Resume paths record valid existing outputs as
`reused`, without pretending they consumed tokens in the current run. Repeated
execution attempts remain separate records, while the same reused job is
counted once per production run.

Token counters are aggregated exactly as Codex reports them. In particular,
cached input tokens are reported independently and are not added again to
`total_tokens`. These accounting files live under the ignored `logs/` tree and
are local operational artifacts; do not commit them.

## Frontier Candidate-Order Experiment

The completed July 12 frontier order-robustness experiment reran the complete
local episode pipeline twice against one frozen 201-paper batch: once in source
order and once with a deterministic shuffle. The retained comparison is
[`inconclusive`](reports/experiments/2026-07-12-frontier-order-robustness-v3/comparison.md):
the same-order control recovered only 7 of 10 historical shortlist papers, so
the shuffled-arm differences cannot be attributed specifically to candidate
order. See the [experiment design](docs/superpowers/specs/2026-07-12-frontier-order-robustness-experiment-design.md)
for the classification thresholds and isolation controls.

To repeat this diagnostic, run it from a dedicated experiment branch or
worktree:

```bash
scripts/run_order_robustness_experiment \
  --candidate-source /Users/andreinemilentsau/Projects/paper-radio/data/candidates/2026-07-10/arxiv.json \
  --historical-root /Users/andreinemilentsau/Projects/paper-radio
```

The runner creates serial control and shuffled worktrees under `.worktrees/`
and keeps raw logs and arm indexes under the ignored `logs/experiments/` tree.
It does not generate NotebookLM audio. The first report is explicitly marked
`pending_human_review`; a final classification requires strict human
adjudication and a `--render-only --adjudication <absolute-path>` invocation.
Only the compact comparison files under `reports/experiments/` are shareable.

Audit finished episode artifacts:

```bash
uv run python -m paper_radio.cli validate-episode \
  --episode-path episodes/2026-07-10/01_frontier_ml_roundup

uv run python -m paper_radio.cli audit-episodes
```

`validate-episode` must succeed before an episode is considered complete. The
validation reads the committed capsule, not runtime `data/papers`,
`data/reviews`, or generated job manifests.

### Explicit reset and replacement

Destructive lifecycle operations require a fresh preview token. To clear the
owned editorial baseline, first inspect the exact tracked and ignored paths:

```bash
uv run python -m paper_radio.cli reset-editorial-baseline --preview
```

If the manifest is correct, pass its `confirmation` value unchanged:

```bash
uv run python -m paper_radio.cli reset-editorial-baseline --confirm "$TOKEN"
```

The token is bound to the previewed filesystem state and becomes stale if a
target changes. Reset removes published episode directories, memory cards,
compact editorial history, and owned ignored runtime namespaces; it retains
`data/memory/vocab.json`.

Replacing one published episode is a separate operation. Build and validate the
new capsule under `.paper-radio/staging/<run-id>/`, then preview the exact old
and new trees:

```bash
uv run python -m paper_radio.cli replace-episode \
  --episode-path episodes/2026-07-10/01_frontier_ml_roundup \
  --staged-episode-path ".paper-radio/staging/$RUN_ID/episodes/2026-07-10/01_frontier_ml_roundup" \
  --preview
```

Commit only the token-bound replacement:

```bash
uv run python -m paper_radio.cli replace-episode \
  --episode-path episodes/2026-07-10/01_frontier_ml_roundup \
  --staged-episode-path ".paper-radio/staging/$RUN_ID/episodes/2026-07-10/01_frontier_ml_roundup" \
  --confirm "$TOKEN"
```

When the NotebookLM audio has been listened to, create a feedback scaffold:

```bash
uv run python -m paper_radio.cli init-audio-review \
  --episode-path episodes/2026-07-10/01_frontier_ml_roundup
```

## Manual Workflow

The pieces can also be run manually.

Discover recent arXiv candidates:

```bash
uv run python -m paper_radio.cli candidate-preset \
  --preset frontier \
  --listing-date 2026-07-10
```

Discover the complete domain-only applied candidate universe without running
assessment or episode production:

```bash
uv run python -m paper_radio.cli candidate-preset \
  --preset applied \
  --listing-date 2026-07-10
```

Available discovery presets are `frontier` and `applied`.

Create a candidate shortlist job:

```bash
uv run python -m paper_radio.cli plan-shortlist \
  --candidate-path data/candidates/2026-07-10/arxiv.json \
  --episode-type frontier_ml_roundup
```

Ingest known arXiv IDs:

```bash
uv run python -m paper_radio.cli ingest-arxiv --id 2604.01694
```

Fetch PDFs and full text:

```bash
uv run python -m paper_radio.cli fetch-sources --paper-id arxiv-2604.01694
```

Create an episode manifest:

```bash
uv run python -m paper_radio.cli create-episode \
  --episode-path episodes/2026-07-10/03_manual_comparison \
  --title "Manual comparison for 2026-07-10" \
  --episode-type comparison_cluster \
  --paper-id arxiv-2604.01694
```

Create or update episode job manifests:

```bash
uv run python -m paper_radio.cli plan-episode \
  --episode-path episodes/2026-07-10/01_frontier_ml_roundup
```

## NotebookLM Handoff

NotebookLM receives factual source material, not a performed script.

The final bundle lives under:

```text
episodes/<date>/<episode-slug>/notebooklm_bundle/
```

Key files:

- `research_dossier.md`: the main factual source for NotebookLM
- `HANDOFF.md`: upload instructions, recommended sources, custom prompt, and checklist

Each completed episode also keeps `episode_angle.json` next to `manifest.json`.
The series-wide compact index lives at `data/series/episode_angles.jsonl`.
These files let future source-dossier prompts compare the current batch against
prior lead angles without rereading every full dossier.

NotebookLM settings:

- format: Deep Dive
- length: Long
- do not use Debate

When generating NotebookLM audio from an agent session, use the already-open
Google Chrome window through Chrome automation so the logged-in NotebookLM
session can upload the handoff files and start generation. Do not substitute
`open https://notebooklm.google.com`, manual instructions, or a local audio
generation workaround. If Chrome automation is unavailable after the documented
extension checks, say that plainly and stop.

Critique and adversarial framing belong in the source dossier and custom prompt,
not in a separate debate-format audio mode.

## Repository Layout

```text
paper_radio/      Python package
scripts/          thin production command wrappers
agent_jobs/       headless agent contracts and generated output schemas
  manifests/      local generated JSONL manifests for headless agent jobs
  schemas/        generated JSON schemas for generated records
config/           source-signal configuration
data/             local caches plus compact editorial and memory state
episodes/         published manifests, audit capsules, dossiers, and NotebookLM bundles
docs/             product direction, strategy, design records, and evidence
tests/            unit tests
```

## Generated Job Contracts

Generated job manifests should not carry schema paths; the runner derives them
from `paper_radio.agents.contracts`.

## Design Principles

- The output unit is an episode, not a paper.
- Keep research quality and podcast value as separate scores.
- Weak papers can be useful when they are revealing, entertaining to critique,
  or valuable for comparison.
- Hugging Face trends should be treated as salience signals, not quality signals.
- Memory should be curated compression, not an ever-growing context dump.
- Current paper sources and review records remain the evidence; memory is only
  framing guidance.

## Current Code Organization

Before expanding source lanes further, keep the structure pass narrow:

- shared JSON/JSONL helpers live in `paper_radio/core/io.py`
- project path helpers live in `paper_radio/core/paths.py`
- job prompt text lives in `paper_radio/prompts/`
- keep `paper_radio/memory/` focused on notes, cards, retrieval, and validation
- keep the production runner explicit and ordered

Avoid broad framework work for now. The system is still small enough that clear
files and stable data contracts matter more than deep abstraction.
