# Human-in-the-loop Review

Paper Radio should treat automation as a candidate generator and evidence
processor, not as the final editor. The human-in-the-loop layer is where we
decide what is worth an episode, what deserves full review, and what should be
remembered for future runs.

## Goals

- Let a human inspect candidate papers before PDFs and full reviews are fetched.
- Make selection decisions fast: advance, queue, skip, or mark as critique-only.
- Preserve durable decisions and notes separately from generated intermediate
  artifacts.
- Keep the pipeline reproducible: every saved decision should point back to
  candidate, shortlist, review, source, and episode records.
- Support both core CS and applied-domain runs with the same review surface.

## Production Identity and Completion

The editorial console should identify a production batch by its arXiv
`listing_date`, not by the local execution date or one submitted calendar date.
For example, the July 10, 2026 listing is the complete inclusive UTC interval
`2026-07-08T18:00:00Z` through `2026-07-09T17:59:59Z`. `--candidate-date` is a
diagnostic compatibility mode and must not define a production episode.

The human approval boundary is the published episode capsule. An episode is not
complete merely because runtime reviews or a dossier exist. Production must
finalize and validate `episodes/<listing-date>/<slug>/audit/`, preserving the
candidate universe, every selected and rejected full review, the exact
selection, and the run receipt.

## Current Manual Cut

For the 2026-05-21 applied-domain run, use a simple rule:

- sort fresh shortlist records by `podcast_score_estimate`
- exclude papers already used in prior episode manifests
- use human preference to break close ties
- keep the top three for in-depth review

Selected papers:

- `arxiv-2605.18407`: Qumus: Realization of An Embodied AI Quantum Material Experimentalist
- `arxiv-2605.18033`: Real-time Multi-instrument Autonomous Discovery of Novel Phase-change Memory Materials
- `arxiv-2605.19278`: Do Better Volatility Forecasts Lead to Better Portfolios?

The volatility-forecasts paper wins the 7.5-score tie for this run because it
has a strong applied-finance question: whether better predictive accuracy
actually improves portfolio decisions.

## Proposed React Frontend

Build the first frontend as a local editorial console, not a public app.

Primary screens:

- Candidate inbox: table of fresh candidates with title, source, categories,
  applied presets, research score, podcast score, decision, and duplicate status.
- Paper drawer: abstract, source metadata, shortlist rationale, red flags, links to
  arXiv, local paper record, review record, and episode usage.
- Selection board: ranked shortlist with drag/drop ordering, score filters, and
  explicit "keep for review" / "skip" actions.
- Review workspace: full review JSON rendered as readable sections, with human
  notes, verdict override, and "include in episode" decision.
- Episode builder: selected papers, episode title/type, source readiness, review
  status, dossier status, and NotebookLM bundle status.
- Memory curation: proposed memory cards/tags from an episode with accept/edit/reject.

Useful controls:

- score sliders or numeric filters for research and podcast scores
- segmented controls for source lane: CS, applied, all
- checkboxes for `advance_to_review`, `queue_for_review`, `skip`
- buttons for promote, fetch sources, create episode, plan episode, run episode
- side-by-side compare for two or three papers competing for one slot

## Durable Data

Use three explicit artifact tiers.

Published episode evidence is committed under
`episodes/<listing-date>/<slug>/audit/`:

- `candidate_universe.json`, which binds the full announcement interval and
  candidate universe
- `reviewed_papers.json` with a compact paper snapshot for every fully reviewed
  paper, whether selected or rejected
- `reviews/*.json` with the full review for every paper in that snapshot
- the exact episode-selection record and final `run_receipt.json`

Compact human/editorial and memory state is also committed:

- `data/editorial/paper_decisions.jsonl`
- `data/editorial/episode_reviews.jsonl`
- `data/editorial/research_ideas.jsonl`
- `data/series/episode_angles.jsonl`
- `data/memory/cards/...` and `data/memory/vocab.json`

Raw sources and reproducible runtime caches remain ignored:

- `.paper-radio/...` staging and replacement working state
- `data/candidates/...`
- `data/triage/shortlists/...`
- runtime `data/papers/...` and `data/reviews/...`
- `agent_jobs/manifests/...`
- logs, PDFs, extracted full-text sources, `script.json`, and NotebookLM audio

Runtime `data/reviews` are disposable pipeline outputs; capsule
`episodes/**/audit/reviews` are durable and reviewable. A future frontend can
also export a compact selection-session record such as:

- `selection_sessions/<date>/<run>.json`
- `episodes/<date>/<slug>/selection.md`
- `data/memory/cards/...`

Suggested selection-session shape:

```json
{
  "run_date": "2026-05-21",
  "candidate_path": "data/candidates/2026-05-21/arxiv_applied_domain.json",
  "selection_policy": "top_podcast_score_with_human_tiebreak",
  "selected_paper_ids": [
    "arxiv-2605.18407",
    "arxiv-2605.18033",
    "arxiv-2605.19278"
  ],
  "notes_by_paper_id": {
    "arxiv-2605.19278": "Keep: interesting finance question about forecast accuracy versus portfolio utility."
  }
}
```

## Backend Shape

The React app should call a small local API or CLI-backed service that exposes
existing pipeline operations without requiring shell use from the UI.

Initial endpoints or service commands:

- list candidate batches
- list active candidates with joined shortlist status
- list historical papers and reviews from committed episode capsules
- save human selection notes
- fetch sources for selected papers
- create episode manifest
- plan episode jobs
- run production episode wrapper
- validate episode artifacts

The API should derive schema paths and job contracts from
`paper_radio.agents.contracts`, not from generated rows.

## Open Decisions

- Whether human selection sessions should be committed, ignored, or exported into
  episode folders only after an episode is created.
- Whether the frontend writes directly to repo files or talks to a local service
  that owns all writes.
- Whether scores remain agent-produced fields or become editable human fields
  with provenance.
- Whether "critique-only" should be a first-class decision separate from
  `queue_for_review`.
- Whether episode selection should cap by domain lane, topic diversity, or only
  podcast score.

## Near-term Path

1. Use committed episode capsules as the historical source of truth and runtime
   CLI artifacts only for the active, unpublished run.
2. Add a small selection record once the first repeated manual workflow is clear.
3. Keep the React historical episode and paper views capsule-backed; read
   ignored candidate JSON only for the active inbox.
4. Add human notes and selection persistence.
5. Add safe buttons that call existing CLI commands.
6. Only then add richer review editing and memory curation.

## Initial Editorial Console

The first local console lives in `apps/editorial`. It is a Next.js + Tailwind
app whose server routes call the existing Python pipeline through `uv run
paper-radio ...`.

Canonical pipeline logic remains in Python:

- `uv run paper-radio editorial-index` returns the joined view of episodes,
  capsule-backed paper/review history, readiness, and human overlays.
- `uv run paper-radio editorial-save-paper-decision` persists paper status,
  notes, and tags in `data/editorial/paper_decisions.jsonl`.
- `uv run paper-radio editorial-save-episode-review` persists episode review
  status and notes in `data/editorial/episode_reviews.jsonl`.
- `uv run paper-radio editorial-save-research-idea` persists planning ideas in
  `data/editorial/research_ideas.jsonl`.

Run the console locally with:

```bash
cd apps/editorial
npm install
npm run dev
```

The frontend should keep writes narrow: human editorial records first, structured
episode-angle editing later, and production runs only through the existing
ordered episode runner.

## Storage Direction

The initial console reads from the filesystem because generated artifacts already
live there and the Python pipeline owns their contracts. That is useful for the
first vertical slice, but it should not become the long-term query layer.

Use SQLite once the console needs durable editorial search and calendar-style
navigation beyond simple file scans. The likely split:

- Published episode capsules remain the committed filesystem source of truth;
  ignored runtime artifacts support only work in progress.
- SQLite stores human editorial state, indexed artifact metadata, calendar rows,
  paper decisions, research ideas, and saved searches.
- A Python sync command rebuilds or refreshes historical SQLite rows from
  committed `episodes/` capsules and compact editorial state without requiring
  `agent_jobs/`, runtime `data/papers`, or runtime `data/reviews`.
- Next.js reads calendar/search views from SQLite through Python-backed commands
  or a small local API boundary.

This keeps the pipeline reproducible while giving the review UI real query
semantics instead of treating directory walks as an application database.
