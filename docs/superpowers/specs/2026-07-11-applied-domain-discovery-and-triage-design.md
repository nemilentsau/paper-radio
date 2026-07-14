# Applied-Domain Discovery and Triage Design

Date: 2026-07-11
Status: Implemented and verified

## Decision

Replace the applied preset's AI-category cross-list gate with lossless,
domain-only discovery followed by two explicit metadata triage stages:

1. assess every discovered paper for substantive AI use and applied-workflow
   evidence; and
2. select an editorial portfolio of at most ten papers from the qualified pool.

Frontier discovery and triage remain unchanged. Full-paper review, episode
selection, dossier generation, and memory jobs continue to use the existing
production pipeline.

## Problem

The current applied preset requires each paper to be categorized in both a
non-AI domain group and an AI/ML group. This captures cross-listed papers but
misses AI applications submitted only to medicine, biology, chemistry,
materials, finance, climate, robotics, security, social science, and other
domain categories.

The existing shortlist job is also generic. It estimates research quality and
podcast value, but its prompt and output contract do not require a judgment
about substantive AI involvement, the domain workflow, the affected decision,
domain baselines, validation quality, leakage, practical stakes, or real-use
failure modes. Those questions appear only in the later full-paper review,
after the review budget has already been allocated.

Broadening discovery without adding a new triage boundary would put a much
larger and noisier candidate universe into one compact shortlist prompt. The
first 350 characters of an abstract are not sufficient evidence for this
judgment, and one portfolio-level call would combine relevance filtering,
quality estimation, diversity management, and final selection.

## Goals

- Exhaust the full submitted-date window for every configured non-AI domain
  query without a semantic production cap.
- Preserve every discovered candidate and all matched domain lanes.
- Assess every unique candidate using its complete title and abstract.
- Make substantive AI involvement and applied-workflow evidence explicit,
  schema-validated judgments.
- Prevent clearly irrelevant papers from consuming enrichment, source-fetch,
  or full-review resources.
- Retain uncertain candidates as a visible exploration pool rather than
  silently dropping them.
- Select at most ten papers for isolated full review while keeping research
  quality and podcast value separate.
- Preserve deterministic artifacts, lineage, resumability, and failure
  visibility.
- Leave the frontier pipeline behavior unchanged.

## Non-goals

- Do not add PubMed, OpenAlex, Semantic Scholar, ChemRxiv, lab blogs, or other
  discovery sources.
- Do not implement the proposed 24-paper multi-lane PDF science-check funnel.
- Do not impose trusted-institution, venue, or popularity gates.
- Do not hard-code AI keywords as the final relevance decision.
- Do not cap the production candidate universe or stop arXiv pagination early.
- Do not change full-review isolation, episode selection, dossier generation,
  NotebookLM handoff, or memory promotion contracts.

## Production Data Flow

```text
Full submitted-date domain universe
        |
        v
Applied candidate assessments
        |
        v
Qualified and uncertain applied pool
        |
        v
Affiliation, venue, and popularity enrichment
        |
        v
Applied editorial shortlist (maximum 10)
        |
        v
Isolated PDF reviews -> episode selection -> dossier -> memory
```

### 1. Domain-only discovery

Each configured applied query uses its non-AI domain category group without
requiring an AI/ML cross-list. The current ten domain lanes remain the initial
portfolio:

- bio and medicine;
- clinical and translational work;
- chemistry and materials;
- earth, climate, and weather;
- finance and economic modeling;
- remote sensing and geospatial work;
- robotics, autonomy, and control;
- scientific discovery;
- security, software, and operations; and
- social, policy, education, and human systems.

The runner exhausts every query for the selected submitted-date window. It
deduplicates papers by normalized paper ID and records all matching domain lanes
on the candidate. AI/ML categories remain available in the paper's ordinary
arXiv category metadata as evidence, but they are neither required nor treated
as proof of substantive AI use.

Current production resolves an exact announcement interval from
`--listing-date`. The later announcement-batch design supersedes this design's
original default-date fallback. `--candidate-date` is now diagnostic-only, and
production runs continue to reject tiny candidate universes before any agent
job.

### 2. Applied candidate assessment

Every unique paper is assessed from its complete title, abstract, authors,
categories, and matched domain lanes. Assessment happens before affiliation or
popularity enrichment so that the relevance judgment is not anchored by
institutional prestige.

Candidates are assigned deterministically to a primary domain lane while
retaining every matched lane. Within the primary lane, candidates are sorted by
stable paper ID and partitioned into jobs of at most 40 papers. Forty is an
input-context partition, not a semantic limit: every generated job must run.

The assessment output contains one record per input candidate with:

- `paper_id`;
- `domain_lanes`;
- `ai_role`: `central`, `supporting`, `incidental`, `none`, or `unclear`;
- `domain_workflow`;
- `affected_decision_or_step`;
- `visible_domain_baseline`;
- `validation_settings`, containing one or more of `prospective`,
  `retrospective`, `field`, `human_adjudicated`, `simulation`, `benchmark`,
  `mixed`, or `unclear`;
- `practical_stakes`;
- `risk_flags`;
- `research_score_estimate` from 0 through 10;
- `podcast_score_estimate` from 0 through 10;
- `outcome`: `advance`, `hold`, or `drop`;
- `confidence`: `low`, `medium`, or `high`; and
- `rationale`.

The estimates are preliminary metadata judgments, not substitutes for the
full-paper review.

Assessment decisions use these rules:

- `advance`: AI is central or substantively supporting a real domain workflow,
  and the abstract contains enough concrete evidence to justify further
  inspection.
- `hold`: substantive use is plausible, but AI involvement or workflow evidence
  is too ambiguous to resolve from the abstract.
- `drop`: AI is absent or incidental, or the paper is generic methodology with
  only superficial domain framing.

An AI-category cross-list is a relevance clue, not an automatic advance. A
paper without an AI-category cross-list can advance when its abstract describes
substantive AI use.

### 3. Qualified applied pool

After all assessment jobs validate, the runner writes a derived applied pool
containing the original candidate records for `advance` and `hold` outcomes,
joined with assessment lineage. `drop` records remain in the immutable
candidate universe and assessment artifacts for retrospective audit.

If the assessment set contains no `advance` candidates, the run stops. `hold`
candidates cannot form an episode by themselves, and the runner never backfills
the pool with dropped papers to satisfy a numerical target.

### 4. Pool enrichment

The existing affiliation, trusted-organization, venue, and Hugging Face
enrichment runs against the derived pool rather than the full domain universe.
This preserves the useful priors for final selection without paying enrichment
cost for candidates already judged irrelevant.

Missing or failed enrichment remains visible and is never interpreted as a
negative quality signal.

### 5. Applied editorial shortlist

A distinct applied-shortlist contract consumes the enriched pool, validated
assessment records, and compact prior episode-angle history. It selects at most
ten papers for full review.

Selection rules are:

- draw primarily from `advance` candidates;
- select no more than two `hold` candidates, and only for genuine uncertainty,
  exploration, contrast, or critique value;
- never require a trusted institution or venue;
- treat organization and venue as quality priors among substantively relevant
  papers;
- treat Hugging Face attention as popularity, not quality;
- when at least three distinct domain lanes contain `advance` candidates and
  at least three papers are selected, preserve at least three domain lanes;
- do not force diversity when it would displace clearly stronger applied work;
- keep research quality and podcast value separate;
- allow a weak paper only when it is analytically useful, entertaining to
  critique, or valuable for comparison; and
- select fewer than ten rather than spend full-review budget on irrelevant
  papers.

Each selected record includes:

- paper ID and title;
- domain lane or lanes;
- AI role;
- applied-workflow summary;
- applied-evidence rationale;
- research and podcast estimates;
- selection rationale;
- expected episode value; and
- intended episode role: `anchor`, `comparison`, `critique`, or `supporting`.

The shortlist also records rejected themes, portfolio rationale, prior-angle
use, citations, and missing inputs.

### 6. Existing downstream pipeline

Only shortlisted papers are staged, fetched, and reviewed. The existing
single-paper isolated review jobs remain the source of full research and
podcast scores. Episode selection remains review-backed. The ordered episode
runner, dossier, NotebookLM bundle, research-ideas job, and memory-promotion job
do not change.

## Contracts and Artifacts

Generated artifacts remain untracked and schema-shaped:

```text
data/candidates/<listing-date>/arxiv_applied_domain.json
data/triage/applied-assessments/<listing-date>/arxiv_applied_domain/<lane>-<chunk>.json
data/triage/applied-pools/<listing-date>/arxiv_applied_domain.json
data/triage/shortlists/<listing-date>/arxiv_applied_domain.json
data/reviews/<paper-id>.json
episodes/<listing-date>/02_applied_domain_ml_roundup/
```

The implementation adds two agent job kinds:

- `applied_candidate_assessment` for complete, per-candidate metadata
  judgments; and
- `applied_candidate_shortlist` for the final applied editorial portfolio.

Their schema paths are derived from `paper_radio.agents.contracts`, never from
manifest rows. Prompts embed only the declared inputs. All Codex calls use the
shared clean-home launcher and canonical isolation flags.

Assessment artifact names and job IDs are deterministic from listing-date
identity, source, primary domain lane, and chunk index. Valid completed
assessment jobs are reused unless `--fresh` is requested.

## Validation, Failure Handling, and Resumption

- Every assessment input paper must appear exactly once across validated
  assessment outputs.
- An assessment may not contain an unknown or duplicate paper ID.
- Empty, missing, invalid, truncated, or placeholder assessment output stops
  the run before pool construction.
- All generated assessment jobs must complete before the final shortlist job
  starts.
- Pool construction must preserve the original candidate record and assessment
  lineage for every retained paper.
- A shortlist may select only IDs from the qualified applied pool.
- The hold selection limit and domain-diversity rule are validated rather than
  trusted only to prompt prose.
- A failed job leaves valid prior artifacts intact for resumption.
- `--fresh` removes owned ignored candidate-derived assessment, pool, shortlist,
  source, review, and staging artifacts using the existing ownership rules. It
  never deletes or replaces a published episode.
- Frontier runs never generate applied assessment or applied shortlist jobs.

## Testing Strategy

Before changing tests, implementation must read and follow
`.claude/skills/testing/SKILL.md`.

Unit and integration coverage will include:

- applied domain-only query construction;
- complete pagination without a production candidate cap;
- multi-query overlap and domain-lane deduplication;
- deterministic primary-lane assignment and 40-paper chunk boundaries;
- empty, one-paper, exactly-40, and 41-paper partitions;
- all five AI-role values and all three outcomes;
- unknown, duplicate, missing, invalid, and placeholder assessment records;
- deterministic merge behavior and resumability;
- qualified-pool construction and preservation of original metadata;
- no enrichment or source fetch for dropped candidates;
- applied shortlist hold limits and domain-diversity validation;
- rejection of shortlist IDs outside the qualified pool;
- applied daily-run stage ordering with a fake agent runner;
- `--fresh` cleanup and partial-run resumption;
- clean Codex-home routing for both new job kinds; and
- unchanged frontier behavior.

Before completion, run the repository quality gate:

```bash
uv run ruff check .
uv run pyright
uv run python -m unittest discover -s tests -v
```

## Verification Outcome

The implemented lane was exercised without candidate-universe caps and now has
a published July 10 episode with a validated audit capsule. Current production
commands live in [`docs/applied-domain-plan.md`](../../applied-domain-plan.md)
rather than in this historical design record. Production monitoring covers:

- full candidate count and submitted-date lineage;
- assessment job and candidate counts;
- `advance`, `hold`, and `drop` yield;
- qualified-pool size;
- selected domains and hold count;
- enrichment failures;
- temporary Codex-home contents and cleanup;
- unexpected skill or repository reads;
- per-stage token usage and wall-clock time;
- review validation and placeholder rejection; and
- downstream episode and dossier completion.

If discovery produces a tiny universe, assessment coverage is incomplete, the
qualified pool is empty, or isolation is violated, stop before downstream
production and diagnose the failing boundary.

## Acceptance Criteria

The design is complete when:

1. Applied discovery no longer requires an AI/ML arXiv category.
2. Every domain-discovered paper receives one validated applied assessment.
3. Only `advance` and `hold` candidates enter enrichment and final shortlisting.
4. Final selection uses explicit applied-workflow evidence and enforces the
   hold and diversity policies.
5. At most ten selected papers enter isolated full review.
6. Frontier pipeline outputs and ordering remain unchanged.
7. All generated artifacts are deterministic, resumable, and untracked.
8. Ruff, Pyright, and the full unit-test suite pass.
9. The uncapped July 9 applied canary completes or stops at a documented safety
   gate without reviewing the wrong or an incomplete candidate universe.
