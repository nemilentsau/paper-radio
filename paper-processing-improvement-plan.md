# Paper Processing Improvement Plan

Status: implemented. This document is retained as the historical plan for the
date-window candidate-pull and shallow-triage/deep-review split.

## Goal

Change the daily frontier ML pipeline from "pull the latest N arXiv results" to "pull all metadata for the target day, triage locally, then fetch full text only for selected papers."

The output unit remains an episode. The daily candidate pool should be broad enough to cover the full previous arXiv day, while the review workload should stay bounded by a flexible selected-paper limit that defaults to 10.

## Original Problem

The frontier daily run used to treat `--max-results` as the arXiv candidate pull size. By default this pulled 10 latest papers across the configured categories:

- `cs.LG`
- `cs.CL`
- `cs.AI`

That means the system may miss papers from the same arXiv day before triage starts. Raising `--max-results` helps only indirectly, and conflates two different concepts:

- how many metadata records to pull from arXiv
- how many papers to promote into an episode

Those should be separate controls.

## Desired Daily Flow

1. Determine the target arXiv day.
   - For a run on date `D`, default to pulling papers submitted on `D - 1`.
   - Allow an explicit target date override for backfills and reruns.
   - Store the candidate batch under the run date, not the submitted date:
     - run date `2026-05-25`
     - default submitted-date window `2026-05-24`
     - candidate files under `data/candidates/2026-05-25/`

2. Pull all matching arXiv metadata for that target day.
   - Fetch only metadata needed for triage: title, abstract, authors, affiliations when available, categories, arXiv ID, published/updated timestamps, abs URL, PDF URL, source signals, and trusted-org annotations.
   - Do not fetch PDFs, extracted full text, or full paper markdown during this stage.
   - Query by submitted-date window, not by latest-N:

     ```text
     (cat:cs.LG OR cat:cs.CL OR cat:cs.AI)
     AND submittedDate:[YYYYMMDD0000 TO YYYYMMDD2359]
     ```

3. Write the complete local candidate batch.
   - Keep using:
     - `data/candidates/<run-date>/arxiv.json`
     - `data/candidates/<run-date>/arxiv.md`
   - The batch should represent all candidate metadata found for the target day after prior-paper filtering.
   - The candidate markdown should explicitly show both:
     - the run date
     - the submitted-date window used for the arXiv pull
   - The candidate batch is the boundary between network fetch and local processing.

4. Triage locally.
   - Create one triage job per candidate in the local candidate JSON.
   - The triage prompt should continue to use only embedded candidate JSON.
   - No web browsing, PDF fetching, repository inspection, or full-text reading during triage.

5. Select episode papers from local triage outputs.
   - Keep `episode_paper_limit` separate from candidate pulling.
   - Default `episode_paper_limit` to 10 for frontier ML.
   - Allow overrides:
     - `--episode-paper-limit 5`
     - `--episode-paper-limit 15`
     - `--episode-paper-limit 0` or negative to disable the cap
   - Rank selected candidates by podcast score, then research score, then stable candidate order.
   - Continue excluding papers already used in prior episodes unless explicitly backfilling the same episode path.

6. Fetch full text only for promoted papers.
   - Once papers are selected for review, fetch PDFs/full text for those paper IDs only.
   - Do not fetch full text for skipped, unrecognized, or low-priority candidates.

7. Run reviews and episode production.
   - Review every promoted paper.
   - Validate substantive review records.
   - Select applicable durable memory cards.
   - Generate the source dossier.
   - Prepare the NotebookLM bundle and episode angle artifacts.

## CLI Shape

Keep the existing distinction but make it clearer:

- `--episode-paper-limit`: final selected-paper cap; default 10 for frontier ML.
- `--candidate-date`: optional explicit arXiv submitted-date window date.
- `--max-results`: should no longer be the normal frontier daily control once date-window pulling exists.

Possible command:

```bash
uv run python -m paper_radio.cli daily-run \
  --run-date 2026-05-25 \
  --candidate-date 2026-05-24 \
  --episode-paper-limit 10 \
  --agent codex
```

For the normal daily run, `--candidate-date` can default to yesterday relative to `--run-date`.

## Implementation Notes

- Add a date-window candidate fetch path for frontier arXiv runs.
- Keep candidate output paths keyed by run date.
- Include the submitted-date window in candidate metadata and candidate markdown.
- Page through arXiv results until the date-window result set is exhausted or no new entries are returned.
- Respect arXiv rate limits. On HTTP 429, stop cleanly and tell the operator to use cached candidates or retry later.
- Do not retry immediately inside the same run after a 429.
- Keep candidate metadata writes idempotent.
- Preserve the local candidate batch if it already exists and `--fresh` is not set.
- Keep generated raw artifacts out of Git per existing ignore rules.
- For frontier ML category matching, keep the existing broad behavior: include papers when any arXiv category matches the configured frontier categories (`cs.LG`, `cs.CL`, or `cs.AI`). Do not add a primary-category-only filter.

## Acceptance Criteria

- A default daily frontier run pulls all metadata for yesterday's arXiv day, not just the latest 10 papers.
- Triage runs over the complete local candidate batch.
- Full text is fetched only for papers selected after triage.
- The selected-paper limit defaults to 10 and is configurable.
- Existing production episode order remains intact:
  1. triage local metadata candidates
  2. promote selected papers
  3. fetch selected full text
  4. review selected papers
  5. validate substantive reviews
  6. select applicable durable memory cards
  7. generate the source dossier
  8. prepare NotebookLM handoff artifacts

## Fixed Decisions

- `data/candidates/<run-date>/arxiv.json` uses the run date. The submitted-date window is metadata about what was pulled.
- The candidate markdown displays both run date and submitted-date window.
- Frontier ML includes papers where any arXiv category matches `cs.LG`, `cs.CL`, or `cs.AI`; it does not require the matching category to be primary.
