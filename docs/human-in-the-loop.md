# Human-in-the-loop Editorial Review

Paper Radio treats automation as an evidence processor and candidate generator,
not as the final editor. Human state is stored separately from generated
pipeline artifacts and remains traceable to committed episode evidence.

## Production Identity and Completion

A production batch is identified by its arXiv `listing_date`, not the local
execution date or one submitted calendar date. For example, the July 10, 2026
listing is the complete inclusive UTC interval `2026-07-08T18:00:00Z` through
`2026-07-09T17:59:59Z`. `--candidate-date` is diagnostic compatibility and does
not define production or episode identity.

The human approval boundary is the published episode capsule. An episode is not
complete merely because runtime reviews or a dossier exist. Production must
finalize and validate `episodes/<listing-date>/<slug>/audit/`, preserving the
candidate universe, every selected and rejected full review, the exact
selection, and the run receipt.

## Implemented Editorial Console

The local Next.js console lives in `apps/editorial`. It currently provides:

- an episode calendar backed by published episode manifests and audit capsules;
- episode pages for the research dossier, selected papers and full durable
  reviews, research ideas, and NotebookLM handoff;
- capsule-validation errors and audio-review warnings on episode pages;
- human episode status and notes;
- paper queues for explicitly starred, saved, and rejected papers, filterable by
  frontier or applied stream;
- human paper decisions, notes, and tags; and
- research-idea creation and status tracking over starred papers.

The console does not yet implement an active candidate inbox, drag-and-drop
shortlist adjudication, episode construction, or memory-card editing. Those are
remaining product work, not current capabilities.

Run the console locally with:

```bash
cd apps/editorial
npm ci
npm run dev
```

## Canonical Python Boundary

Pipeline contracts and filesystem writes remain in Python. The frontend reads
or updates state through these commands:

- `uv run paper-radio editorial-index` builds the joined episode, capsule-backed
  paper/review, readiness, and human-overlay view.
- `uv run paper-radio editorial-save-paper-decision` upserts paper status,
  notes, and tags in `data/editorial/paper_decisions.jsonl`.
- `uv run paper-radio editorial-save-episode-review` upserts episode review
  status and notes in `data/editorial/episode_reviews.jsonl`.
- `uv run paper-radio editorial-save-research-idea` upserts planning ideas in
  `data/editorial/research_ideas.jsonl`.
- `uv run paper-radio validate-episode` validates committed episode evidence.
- `scripts/run_episode` is the ordered production runner for an existing
  episode directory.

The Next.js app has narrow server routes for the editorial commands plus episode
validation and execution. Production logic, schema paths, and job contracts stay
in Python and derive from `paper_radio.agents.contracts` rather than generated
manifest rows.

## Durable Data

Published episode evidence is committed under
`episodes/<listing-date>/<slug>/audit/`:

- `candidate_universe.json`, binding the complete announcement interval and
  candidate universe;
- `reviewed_papers.json`, with a compact snapshot for every fully reviewed
  paper, selected or rejected;
- `reviews/*.json`, with the full review for every paper in that snapshot;
- `episode_selection.json`, with the exact selected and rejected partition; and
- `run_receipt.json`, with the finalized production lineage.

Compact human/editorial and memory state is also committed:

- `data/editorial/paper_decisions.jsonl`;
- `data/editorial/episode_reviews.jsonl`;
- `data/editorial/research_ideas.jsonl`;
- `data/series/episode_angles.jsonl`; and
- `data/memory/cards/...` plus `data/memory/vocab.json`.

Raw sources and reproducible runtime state remain ignored:

- `.paper-radio/...` staging and replacement state;
- `data/candidates/...` and `data/triage/...`;
- runtime `data/papers/...` and `data/reviews/...`;
- `agent_jobs/manifests/...` and `logs/...`; and
- PDFs, extracted full text, `script.json`, and NotebookLM audio.

Runtime `data/reviews` files are disposable pipeline outputs. Capsule
`episodes/**/audit/reviews` files are durable editorial evidence.

## Remaining Editorial Work

The next useful vertical slice is an active-run adjudication surface:

1. Read ignored candidate and triage artifacts only for the active unpublished
   listing.
2. Show metadata evidence, assessment outcomes, shortlist rationales, recent
   episode overlap, and nearby rejected candidates together.
3. Save explicit human decisions such as advance, hold, reject, critique-only,
   and queue-for-later with provenance.
4. Preserve the final selected-over and rejected-neighbor reasoning in the
   published episode evidence or another compact committed editorial record.
5. Add production controls only through the existing ordered runner and
   lifecycle boundaries.

Open decisions are limited to the durable shape of active-run adjudication,
whether score overrides need separate provenance, and when the filesystem index
needs a SQLite projection for richer search. Published capsules remain the
committed historical source of truth even if a query database is added later.
