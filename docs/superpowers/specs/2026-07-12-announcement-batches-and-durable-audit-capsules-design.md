# Announcement Batches and Durable Audit Capsules Design

Date: 2026-07-12
Status: Implemented and verified

## Decision

Reset Paper Radio's historical editorial artifacts, correct production discovery
to operate on arXiv announcement batches rather than UTC calendar dates, and
make every completed episode self-contained through a compact audit capsule in
Git.

The reset establishes two new baseline episodes from the complete arXiv daily
listing dated 2026-07-10:

```text
episodes/2026-07-10/01_frontier_ml_roundup/
episodes/2026-07-10/02_applied_domain_ml_roundup/
```

The date identifies the arXiv daily listing. The date on which Paper Radio runs
the pipeline is execution metadata and must not determine the episode path,
title, or editorial identity.

Each completed episode commits the evidence needed to inspect its reviewed
papers, reconstruct the selection decision, validate the candidate universe,
and render the editorial frontend. Raw sources and operational pipeline state
remain untracked.

## Problem

Paper Radio currently combines three incompatible assumptions:

1. review JSON, paper records, candidate batches, and job manifests are ignored
   as generated caches;
2. episode validation requires review files and job-manifest rows; and
3. the editorial frontend builds its paper index from the ignored global paper
   and review directories.

This makes a completed episode valid only in the working directory that ran the
pipeline. A branch merge, clean clone, worktree boundary, cleanup, or cache loss
can preserve the episode dossier while removing the reviews and metadata needed
to inspect it. Recent Frontier episodes appeared healthy only because their
local caches survived in the main worktree. The Applied episode crossed a pull
request boundary and exposed the broken durability contract.

Production discovery also uses the wrong time model. The current
`submitted_date_window()` function treats a candidate date as `00:00` through
`23:59` with no timezone. arXiv daily listings are instead defined by a 14:00
US Eastern cutoff. For the arXiv list dated Friday 2026-07-10, the complete
submission interval is:

```text
2026-07-08T18:00:00Z through 2026-07-09T17:59:59Z
```

The existing July 10 candidate run queried the July 9 UTC calendar day. At run
time, this returned only `2026-07-09T00:00:00Z` through
`2026-07-09T17:59:59Z`. It omitted the preceding six hours that belonged to the
same daily list. After a later announcement, the same query can also begin
returning papers from the next daily list, making a historical run
non-idempotent.

Finally, the ignored episode-selection output prevents commit history from
explaining why a paper was selected or rejected. A durable dossier without the
reviewed set and selection decision is not an auditable editorial artifact.

## Goals

- Make the arXiv daily listing, not the pipeline execution date, the identity
  of a production episode.
- Exhaust the exact arXiv announcement-batch interval for every production
  discovery query before assessment, shortlisting, review, or episode
  selection.
- Preserve a compact ID-level snapshot of the complete candidate universe.
- Preserve the exact validated review for every paper that reached full review,
  including papers rejected during episode selection.
- Preserve the complete episode-selection decision and its rejection reasons.
- Make every committed episode renderable and auditable from tracked files
  alone.
- Keep PDFs, extracted full text, complete candidate records, assessment
  batches, raw logs, and operational job manifests out of Git.
- Prevent `--fresh` and ordinary reruns from deleting or silently replacing
  durable episode evidence.
- Establish a clean editorial baseline by regenerating one Frontier and one
  Applied episode from the 2026-07-10 arXiv list.

## Non-goals

- Do not preserve or migrate pre-reset episodes, reviews, angle history,
  editorial decisions, or curated memory cards.
- Do not commit PDFs, TeX sources, extracted paper full text, candidate
  abstracts, enrichment evidence, applied assessment outputs, raw agent event
  streams, or NotebookLM audio.
- Do not make generated job manifests historical source-of-truth artifacts.
- Do not introduce S3, Git LFS, a remote database, or another artifact service.
- Do not change the substantive Frontier or Applied scoring rubrics except where
  required to make discovery and provenance complete.
- Do not run more than the two explicitly approved baseline episodes.

## Terminology and Date Model

### Listing date

`listing_date` is the date shown on an arXiv daily category list. It is the
canonical episode date and is always an ISO date.

The normal weekly mapping is:

| Listing date | Submission interval, US Eastern | Announcement |
| --- | --- | --- |
| Monday | Thursday 14:00 through Friday 14:00 | Sunday 20:00 |
| Tuesday | Friday 14:00 through Monday 14:00 | Monday 20:00 |
| Wednesday | Monday 14:00 through Tuesday 14:00 | Tuesday 20:00 |
| Thursday | Tuesday 14:00 through Wednesday 14:00 | Wednesday 20:00 |
| Friday | Wednesday 14:00 through Thursday 14:00 | Thursday 20:00 |

There are no normal Saturday or Sunday listing dates. Authors may submit during
the weekend; those submissions enter the Tuesday listing through the
Friday-to-Monday interval.

### Announcement batch

An announcement batch is an immutable value object containing:

- `listing_date`;
- `submitted_at_start` as an inclusive UTC timestamp;
- `submitted_at_end` as an inclusive UTC timestamp;
- `timezone`, fixed to `America/New_York` for schedule resolution;
- `schedule_kind`: `normal` or `deferred`; and
- an optional deferred-schedule reason.

The resolver uses timezone-aware arithmetic through the IANA
`America/New_York` zone. It must not use a fixed UTC offset because arXiv's
14:00 cutoff crosses daylight-saving transitions.

Normal dates are resolved from the weekly table. Deferred or holiday mailings
require an explicit schedule override checked into configuration. Production
must fail closed when a requested listing date is deferred and no override is
available. A caller may not silently fall back to a UTC calendar day.

### Execution date

`executed_at` records when Paper Radio ran. It appears only in the audit run
receipt and usage records. It does not affect the episode ID, episode path,
title, candidate window, or series ordering.

## Clean Baseline Reset

The reset removes editorial history rather than attempting partial migration.

Delete tracked state under:

- all existing `episodes/<date>/<slug>/` directories;
- every existing row in `data/series/episode_angles.jsonl`;
- every curated card under `data/memory/cards/`; and
- every row in `data/editorial/*.jsonl` that refers to historical papers,
  episodes, or research ideas.

Delete ignored local runtime state under:

- `agent_jobs/manifests/`;
- `data/candidates/`;
- `data/papers/`;
- `data/reviews/`;
- `data/triage/`;
- `logs/`; and
- any ignored episode script, selection, memory-update, source, or audio output.

Retain:

- application and pipeline code;
- tests, schemas, prompts, and configuration;
- `data/memory/vocab.json` and the memory-generation infrastructure; and
- durable design, plan, and experiment documentation.

The reset is a deliberate destructive migration. Its implementation must first
print the exact tracked and ignored paths it will remove, reject paths outside
the owned namespaces above, and require an explicit reset command or flag. It
must not be an incidental side effect of `--fresh`.

## Announcement-Batch Discovery

### Production interface

Production discovery accepts `--listing-date YYYY-MM-DD`. The runner resolves
that date to one announcement batch and passes its exact UTC timestamps to every
configured query.

`--candidate-date` retains its existing UTC calendar-day behavior only for
explicit diagnostics, smoke tests, and compatibility tooling. It is not a
production episode option. Production commands must reject a request that mixes
`--listing-date` and `--candidate-date`.

The candidate output path and episode defaults use `listing_date`, not
`executed_at`.

### Query semantics

Each arXiv query uses the exact timestamp bounds:

```text
submittedDate:[<submitted_at_start> TO <submitted_at_end>]
```

Every query is paginated until exhaustion. Page size controls requests only;
candidate caps remain forbidden in production. Frontier and Applied each query
the complete batch using their own configured category portfolio.

The candidate universe is captured before downstream quality selection and
before cross-episode repeat policy. Papers already used by another episode may
be excluded from selection, but they remain visible in the candidate-universe
receipt with an exclusion reason. Prior episode use must never make the source
universe appear smaller than it was.

For two episodes based on the same listing date, discovery may reuse a validated
raw batch only when the listing date, UTC bounds, preset version, query text,
and source response digests match. Reuse is recorded in the run receipt.

### Candidate-universe receipt

Every episode capsule contains `audit/candidate_universe.json`. This is an
ID-level receipt, not a copy of the candidate records. It contains:

- schema version;
- listing date and exact UTC bounds;
- schedule kind and timezone;
- preset name and a digest of the preset configuration;
- normalized query names and query-text digests;
- one row per unique arXiv ID with all matching query memberships;
- explicit pre-selection exclusion reasons, including prior-episode use;
- per-query raw counts, deduplicated total count, and eligible total count; and
- a deterministic digest over the ordered candidate-ID rows.

The ordered ID rows make the universe independently inspectable. A count and
hash without the IDs is insufficient because it cannot reveal which paper was
missed.

## Durable Episode Audit Capsule

Each completed episode contains:

```text
episodes/<listing-date>/<slug>/audit/
  candidate_universe.json
  reviewed_papers.json
  reviews/
    <paper-id>.json
  episode_selection.json
  run_receipt.json
```

The capsule is committed with the episode manifest, angle, research dossier,
research ideas, memory note, and NotebookLM handoff.

### Reviewed paper snapshots

`reviewed_papers.json` contains one compact metadata record for every paper that
reached full review. Each record includes:

- canonical paper ID, source ID, title, and authors;
- categories and source query memberships;
- original submission and update timestamps;
- abstract and PDF URLs;
- source version identifier;
- PDF and extracted-fulltext digests when those inputs were available;
- review path inside the capsule; and
- whether the review was executed or reused during this episode run.

It does not contain the PDF, full text, or complete candidate enrichment record.

### Review snapshots

`audit/reviews/<paper-id>.json` is the exact validated review record used by
episode selection. The capsule contains a review for every fully reviewed paper,
not only selected papers. Reviews are copied without editorial compression or
prose rewriting.

If a review is safely reused across episodes, each episode still stores its own
snapshot. Historical self-containment is more important than deduplicating
small JSON files. The run receipt records the reuse source and the review digest.

### Episode selection

`audit/episode_selection.json` is the exact validated selection record. It must
partition the complete reviewed set into selected and rejected papers, preserve
the ordered review paths, and include a concrete rejection reason for every
rejected paper.

The selected IDs must exactly equal the ordered `paper_ids` in the episode
manifest. No downstream artifact may add or remove a paper after selection.

### Run receipt

`audit/run_receipt.json` contains compact provenance:

- schema version, episode ID, episode type, and listing date;
- `executed_at`;
- source commit and dirty-worktree status;
- agent backend and model identifier for every content-producing stage;
- prompt version and output-schema digest for every stage;
- job IDs and whether each job executed or was reused;
- input and output digests for review, selection, dossier, research-ideas, and
  memory stages;
- aggregate token usage and wall-clock time when available;
- capsule file digests; and
- final validation status.

Raw JSONL agent events and operational job-manifest rows remain ignored.

## Publication Lifecycle

The production runner preserves the existing ordered episode workflow and adds
one final publication boundary:

1. Resolve and exhaust the announcement batch.
2. Complete assessment and shortlist selection.
3. Fetch sources and run every required full review.
4. Validate every review as substantive and schema-correct.
5. Run episode selection and validate the selected/rejected partition.
6. Create the episode manifest and downstream dossier artifacts.
7. Run research-ideas and memory-promotion jobs unless dossier-only mode was
   explicitly requested.
8. Assemble the audit capsule in a temporary sibling directory.
9. Validate the capsule and all cross-artifact invariants.
10. Atomically publish the capsule and episode directory.
11. Declare the episode complete only after tracked-file validation passes.

An episode without a valid capsule is incomplete even when its dossier exists.
The runner must not leave a final episode directory containing a new manifest
and an absent or partial capsule.

Frontier and Applied baseline production run sequentially as two distinct
episodes over the same 2026-07-10 listing batch. The explicit request for these
two episodes authorizes the pair, but each ordered episode run still executes
and validates independently.

## Validation Invariants

Capsule validation fails when any of the following is true:

- the candidate-universe listing date or bounds differ from the episode run;
- a reviewed paper is absent from the candidate universe;
- a reviewed-paper snapshot or review file is missing;
- a review paper ID differs from its path or metadata snapshot;
- the selection record does not account for every reviewed paper exactly once;
- selected and rejected sets overlap;
- manifest paper IDs differ from selected paper IDs or ordering;
- the angle, dossier, research ideas, memory note, or handoff references a paper
  outside the reviewed set where its contract requires a reviewed source;
- source, prompt, schema, review, or capsule digests are malformed;
- a required content-producing stage lacks model or prompt provenance; or
- any capsule path escapes the episode directory.

Historical episode validation reads the capsule and committed downstream
artifacts. Missing operational job manifests are not historical episode errors.

## Fresh Runs and Replacement

`--fresh` clears only the selected run's ignored working caches. It must not
delete:

- a committed episode directory;
- an audit capsule;
- a durable review snapshot;
- the series angle index;
- curated memory cards; or
- human editorial state.

Existing cleanup code must stop treating canonical durable reviews as
candidate-owned disposable artifacts.

Publishing over an existing episode is forbidden by default. Replacement
requires an explicit operation that:

1. stages the complete replacement episode separately;
2. validates it;
3. reports candidate-universe, reviewed-set, selected-set, score, and dossier
   changes;
4. requires explicit confirmation or a purpose-built non-interactive approval
   flag; and
5. atomically replaces the episode only after approval.

A failed replacement leaves the existing episode byte-for-byte unchanged.

## Editorial Frontend and Read Model

The frontend and Python editorial index derive episode paper data from committed
capsules.

- Episode pages read paper identity from `reviewed_papers.json`, selected paper
  order from the manifest, and review detail from `audit/reviews/`.
- The Papers page aggregates reviewed-paper snapshots and review records across
  capsules, joining human editorial overlays by paper ID.
- Multiple historical reviews of the same paper remain distinct snapshots tied
  to their episode and run receipt.
- The frontend may show whether a review executed or was reused, but it does not
  require the runtime cache to exist.
- Audit health indicators describe durable evidence problems. They do not show
  missing transient job-manifest rows as episode failures.

A clean clone with no ignored data directories must render both baseline
episodes, every selected paper, every rejected full review, review scores,
selection reasons, and capsule health.

## Memory After Reset

The reset retains `data/memory/vocab.json` but removes all existing curated
cards. The two new baseline episodes rebuild memory through the ordinary ordered
pipeline.

Memory-card selection and promotion may read runtime review paths during the
active run. Before publication, their durable episode outputs must cite capsule
review paths or otherwise remain resolvable from tracked episode files. New
cards and their evidence must reference the new baseline episode IDs.

The rebuilt `data/series/episode_angles.jsonl` contains exactly the two new
baseline rows in listing-date and episode order.

## Error Handling

- An invalid or unsupported listing date fails before network access.
- A deferred listing without an explicit override fails before discovery.
- Any arXiv throttle, pagination error, or incomplete query leaves the episode
  unpublished and preserves resumable ignored state.
- A tiny or empty universe stops before assessment and reports the listing date,
  bounds, query counts, and candidate receipt staging path.
- Missing review, selection, or provenance data stops capsule publication.
- A capsule validation failure preserves the staging directory for inspection
  and leaves any existing published episode unchanged.
- Git tracking checks fail completion when a required capsule file is ignored or
  absent from the proposed tracked set.

## Testing Strategy

### Announcement schedule

Test:

- every normal Monday-through-Friday listing mapping;
- rejection of normal Saturday and Sunday listing dates;
- Eastern-to-UTC conversion in both standard and daylight time;
- a daylight-saving transition week;
- a configured deferred or holiday mailing;
- failure when a deferred date lacks an override; and
- the exact 2026-07-10 interval of `2026-07-08T18:00:00Z` through
  `2026-07-09T17:59:59Z`.

### Discovery completeness

Use paginated fixtures spanning both sides of UTC midnight and the 14:00
Eastern cutoff. Assert that:

- every in-window paper is present exactly once;
- every out-of-window paper is absent;
- all query memberships survive deduplication;
- page size does not alter the semantic universe;
- production caps are rejected;
- prior episode use is recorded but does not erase source-universe membership;
- a later announcement cannot change a persisted batch receipt; and
- a run cannot stop after merely satisfying `min_candidates` before every query
  in the chosen batch is exhausted.

### Capsule publication

Test branches, boundaries, failures, and idempotence:

- selected and rejected reviews are both captured;
- missing or invalid reviews block publication;
- selection must partition the reviewed set;
- manifest order must match selected order;
- source and capsule digests are deterministic;
- a failed atomic rename leaves no partial final capsule;
- a failed replacement preserves the original capsule;
- a valid rerun with identical inputs is idempotent; and
- `--fresh` never deletes durable episode evidence.

### Tracked-files-only integration

Create a temporary project containing only tracked files, with all ignored
runtime directories absent. Assert that:

- episode validation succeeds;
- the editorial index exposes both episodes;
- every selected paper renders;
- every reviewed but rejected paper remains inspectable;
- review scores and verdicts are available;
- selection reasons are available; and
- no read path attempts to require `agent_jobs/manifests/`, `data/papers/`, or
  `data/reviews/`.

Use this repository's required `unittest`, Ruff, and Pyright quality gates.

## Acceptance Criteria

The design is implemented when:

1. production episode identity uses arXiv listing date, not execution date;
2. the July 10 batch resolves to the exact approved UTC interval;
3. Frontier and Applied exhaust their complete uncapped batch queries;
4. each episode commits an ID-level candidate-universe receipt;
5. each episode commits exact reviews for every fully reviewed paper;
6. each episode commits its complete selection decision and run receipt;
7. frontend and historical audit succeed with ignored runtime directories
   absent;
8. `--fresh` cannot delete durable episode evidence;
9. historical episodes, angle rows, editorial rows, and curated memory cards are
   reset as approved;
10. exactly the two approved 2026-07-10 baseline episodes are regenerated;
11. the rebuilt angle index contains exactly those two episodes;
12. new memory cards cite only the new baseline episodes;
13. Ruff, Pyright, and the full unittest suite pass; and
14. a clean tracked-files-only checkout renders and audits the complete baseline.
