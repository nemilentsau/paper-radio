# Paper Radio

Paper Radio is a local pipeline for turning daily research papers into
NotebookLM-ready audio episode bundles.

The important idea: Paper Radio does the research judgment, source selection,
critique, and dossier writing. NotebookLM is only the final audio renderer.

The current system can:

1. Pull recent arXiv candidates.
2. Pull applied-domain arXiv candidates from category-bounded presets.
3. Shortlist candidates, review the shortlisted papers, and select the episode from reviews.
4. Fetch PDFs and extracted full text.
5. Generate compact paper review records with separate research and podcast scores.
6. Build one episode-level factual source dossier and compact editorial angle record.
7. Prepare a NotebookLM handoff bundle.

The current memory layer is intentionally lightweight: each completed source
dossier writes a per-episode `memory_note.md`, then a validated promotion job can
create or update small durable cards under `data/memory/`.

## Project Status

Working today:

- arXiv candidate discovery
- headless Codex or Claude Code jobs for shortlist, review, episode selection, and source dossiers
- ordered single-episode production runner
- NotebookLM handoff bundle with recommended sources and prompt
- quality gates for review and dossier outputs
- episode artifact auditing via `validate-episode` and `audit-episodes`
- basic promoted memory: episode notes, durable cards, vocab validation, and
  prompt-time retrieval
- arXiv applied-domain candidate lane with presets for bio/medicine,
  chemistry/materials, finance modeling, and scientific discovery
- lightweight post-audio review templates for listener feedback

Planned next:

- broader discovery lanes after that: Hugging Face papers, research blogs, and non-arXiv domain indexes
- richer portfolio selection across source lanes
- weekly and monthly memory products

See:

- [Product and architecture note](docs/idea.md)
- [Implementation plan](docs/implementation-plan.md)
- [Applied domain LLM plan](docs/applied-domain-plan.md)
- [Python package refactor plan](docs/refactor-plan.md)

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

## Daily Episode Run

The simplest production path is `daily-run`.

For frontier arXiv runs, the candidate batch is stored under `--run-date`, while
the arXiv submitted-date window starts with the previous day. For example,
`--run-date 2026-05-25` first pulls arXiv metadata submitted on `2026-05-24`
and writes `data/candidates/2026-05-25/arxiv.json`. If fewer than 10 candidates
are found, it falls back to `2026-05-23`, then `2026-05-22`, and stores the
combined metadata-only batch under the run date. Use `--candidate-date` for an
exact one-day backfill or rerun.

```bash
uv run python -m paper_radio.cli daily-run \
  --run-date 2026-05-19 \
  --candidate-date 2026-05-18 \
  --source arxiv \
  --category cs.LG \
  --category cs.CL \
  --category cs.AI \
  --max-results 10 \
  --episode-slug 01_frontier_ml_roundup \
  --title "Frontier ML roundup" \
  --episode-type frontier_ml_roundup \
  --agent codex
```

Add `--fresh` when you want to delete the run-date candidate batch, episode
folder, and candidate-derived artifacts before rerunning.

For applied-domain episodes, use the applied source directly:

```bash
uv run python -m paper_radio.cli daily-run \
  --run-date 2026-05-21 \
  --source applied-domain \
  --max-results 25 \
  --keep-results 10 \
  --episode-slug 02_applied_domain_ml_roundup \
  --title "Applied-domain ML roundup" \
  --episode-type applied_domain_ml_roundup \
  --agent codex
```

Use conservative applied-domain fetch sizes. The arXiv Export API is a legacy
API with strict shared limits; Paper Radio serializes those requests and spaces
them by at least three seconds. If a candidate fetch returns HTTP 429 or times
out, stop the run and retry later or reuse a cached candidate batch.

By default, applied-domain discovery uses a ten-preset portfolio. Repeat
`--applied-preset` only when intentionally narrowing the portfolio. In
applied-domain mode, `--max-results` is per preset.
`--keep-results` is also per preset before cross-preset dedupe, so the default
portfolio is not reduced to one globally freshest category slice. Applied-domain
queries use a rolling recent arXiv pool per preset rather than the frontier
roundup's exact submitted-date windows.
Each preset queries arXiv with Boolean `AND` between a non-AI domain category
group and an AI/ML category group. The candidate pull does not hard-filter
abstracts with keyword rules; the shared candidate-shortlist job decides which
category-pulled papers deserve full review.

All candidate lanes exclude papers that already appear in prior episode
manifests before writing `data/candidates/...`. This applies to core CS pulls
and applied-domain pulls alike; intentional repeats must be handled later with
the episode repeat-paper policy.

For broader applied-domain discovery, fetch candidates in smaller pages first,
then run the episode from the cached candidate file:

```bash
uv run python -m paper_radio.cli candidate-applied-domain \
  --max-results 100 \
  --page-size 20 \
  --page-delay 5 \
  --keep-results 10 \
  --run-date 2026-05-21
```

You can also reuse an existing candidate batch:

```bash
uv run python -m paper_radio.cli daily-run \
  --run-date 2026-05-21 \
  --candidate-path data/candidates/2026-05-21/arxiv_applied_domain.json \
  --episode-slug 02_applied_domain_ml_roundup \
  --title "Applied-domain ML roundup" \
  --episode-type applied_domain_ml_roundup \
  --agent codex
```

## Production Episode Runner

For an existing episode directory, use the ordered runner:

```bash
scripts/run_episode --episode-path episodes/2026-05-19/01_frontier_ml_roundup --agent codex
```

The runner deliberately executes exactly one episode:

1. Run every required `review-<paper-id>` job.
2. Validate that review records are substantive and not placeholders.
3. Run the source-dossier job.
4. Prepare `notebooklm_bundle/research_dossier.md` and `HANDOFF.md`.

Use `run-job` only for low-level debugging or comparison. Do not use it as the
normal production path for a whole episode.

Audit finished episode artifacts:

```bash
uv run python -m paper_radio.cli validate-episode \
  --episode-path episodes/2026-05-19/01_frontier_ml_roundup

uv run python -m paper_radio.cli audit-episodes
```

When the NotebookLM audio has been listened to, create a feedback scaffold:

```bash
uv run python -m paper_radio.cli init-audio-review \
  --episode-path episodes/2026-05-19/01_frontier_ml_roundup
```

## Manual Workflow

The pieces can also be run manually.

Discover recent arXiv candidates:

```bash
uv run python -m paper_radio.cli candidate-arxiv \
  --category cs.LG \
  --category cs.CL \
  --category cs.AI \
  --run-date 2026-05-25 \
  --candidate-date 2026-05-24 \
  --max-results 100
```

Discover applied-domain LLM/foundation-model candidates:

```bash
uv run python -m paper_radio.cli candidate-applied-domain \
  --max-results 100 \
  --keep-results 10 \
  --run-date 2026-05-20
```

Available presets:

- `bio_medicine`
- `clinical_translational`
- `chemistry_materials`
- `earth_climate_weather`
- `finance_modeling`
- `remote_sensing_geospatial`
- `robotics_autonomy`
- `scientific_discovery`
- `security_software_operations`
- `social_policy_human_systems`

Create a candidate shortlist job:

```bash
uv run python -m paper_radio.cli plan-shortlist \
  --candidate-path data/candidates/2026-05-19/arxiv.json \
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
  --episode-path episodes/2026-05-19/01_frontier_ml_roundup \
  --title "Frontier ML roundup" \
  --episode-type frontier_ml_roundup \
  --paper-id arxiv-2604.01694
```

Create or update episode job manifests:

```bash
uv run python -m paper_radio.cli plan-episode \
  --episode-path episodes/2026-05-19/01_frontier_ml_roundup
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
data/             local caches plus curated memory cards
episodes/         dated episode manifests, dossiers, and NotebookLM bundles
docs/             product notes and implementation planning
tests/            unit tests
```

## Artifact Policy

Keep shareable episode outputs in Git, especially episode manifests, memory notes,
`episode_angle.json`, and `notebooklm_bundle/*.md`. Keep durable curated memory
under `data/memory/`, and keep the compact angle index under `data/series/`.

Do not commit raw or easily reproduced pipeline caches: arXiv PDFs, extracted
paper fulltext, candidate batches, shortlist records, review JSON, generated job
manifests, `script.json`, or NotebookLM audio exports. These remain local and
can be regenerated from the production runner.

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

## Current Refactor Direction

Before expanding source lanes further, keep the structure pass narrow:

- shared JSON/JSONL helpers live in `paper_radio/core/io.py`
- project path helpers live in `paper_radio/core/paths.py`
- job prompt text lives in `paper_radio/prompts/`
- keep `paper_radio/memory/` focused on notes, cards, retrieval, and validation
- keep the production runner explicit and ordered

Avoid broad framework work for now. The system is still small enough that clear
files and stable data contracts matter more than deep abstraction.
