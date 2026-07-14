# Paper Relevance Filtering Strategy

Date: 2026-07-09
Status: adopted project direction; Phase 1 implemented, shadow measurement pending
Scope: candidate discovery through selection for full-paper review

## Executive Decision

Paper Radio should not attempt to identify the best papers with one ranking of
arXiv metadata. It should use a staged, multi-lane funnel:

```text
full submitted-date candidate universe
-> artifact and external-signal enrichment
-> metadata evidence pool
-> cheap one-paper science checks
-> full-paper reviews
-> episode portfolio selection
```

Affiliations from arXiv HTML or the first PDF page should be used to recognize
papers from trusted research organizations. Every on-topic match should be
considered explicitly through reserved capacity in the organization lane. When
that lane has more candidates than capacity, content evidence decides which ones
advance. A match should not receive an automatic full review, and organization
prestige should not be folded into an opaque global quality score.

The production funnel must also audit a small sample of rejected papers. Without
quality labels for any rejected papers, the project can measure shortlist yield
and signal coverage but cannot measure whether strong papers are being missed.

## Current State

The production system already has a sound operational foundation:

- discovery pulls the complete intended arXiv submitted-date window;
- production candidate caps have been removed;
- previously used papers are excluded before the candidate batch is written;
- the same shortlist, review, episode-selection, and dossier pipeline supports
  frontier and applied runs;
- full-paper reviews keep research quality and podcast value separate;
- generated artifacts are schema-shaped and resumable;
- Phase 1 enrichment, evidence records, and retrospective reporting are now
  implemented behind the existing production boundaries.

The weak point is the transition from candidate discovery to full review.

For the measured 2026-05-25 frontier batch:

- the candidate universe contained 207 papers;
- a single LLM shortlist pass selected at most 10 papers;
- the prompt received at most four displayed authors and 350 abstract
  characters per candidate;
- only the selected papers were fetched and given full-paper reviews.

The shortlist stability probe found overlap of 5/10, 6/10, and 7/10 between the
historical shortlist and three reruns. Six papers formed a useful recurring
core, while the remaining positions changed with the editorial frame chosen by
the model. The current shortlist is therefore a useful semantic sensor, but it
is not reliable enough to be the sole gatekeeper for expensive review work.

Before Phase 1, trusted-organization matching had effectively empty input: the
optional Atom affiliation field covered 1/10 and 0/10 papers in two real-batch
probes, with no trusted-organization matches. Phase 1 now enriches the complete
candidate batch from arXiv HTML with a page-one PDF fallback, matches both names
and email domains against a versioned registry, captures venue and Hugging Face
signals, and writes deterministic evidence records before shortlisting. A live
Google DeepMind smoke check confirmed the HTML, email-domain, registry-lineage,
and resumability paths. The next step is to accumulate roughly two weeks of
production shadow evidence and run the retrospective report; later funnel
changes remain unimplemented by design.

## What “Worth Exploring” Means

Paper Radio does not have one relevance objective. A paper can be valuable for
different reasons, and those reasons must remain separate in the evidence.

### Topical relevance

Does the paper belong in the current source lane and episode type? This is the
first eligibility requirement. Organization reputation must never rescue an
off-topic paper.

### Research quality

Does the paper make a concrete claim and provide evidence capable of supporting
it? Important signals include evaluation design, baselines, ablations, controls,
failure analysis, and whether the paper's conclusions match its experiments.

### Podcast value

Does the paper create a clear, consequential, surprising, or contestable story?
A technically competent paper can still have low episode value, while a weak
paper may be useful when it exposes an important failure mode or supports a
comparison.

### Editorial portfolio value

Does the paper add something the other candidates do not? Redundancy, contrast,
recent episode history, and the role a paper could play in an episode are
portfolio decisions, not intrinsic paper-quality attributes.

### Priors and salience

Institution, venue acceptance, code availability, and Hugging Face attention can
help decide which uncertain papers deserve inspection. They are not substitutes
for evidence from the paper.

## Approaches Considered

### 1. Hard filter by institution

This would be cheap and would surface work from obvious frontier organizations.
It would also create severe prestige lock-in, favor large institutions across
every topic, and systematically suppress potentially important outsider work.

Decision: reject.

### 2. One weighted relevance score

This would combine content, institution, venue, popularity, and podcast signals
into a deterministic ranking. It would be easy to sort but difficult to justify.
The weights would imply more precision than the evidence supports, and one strong
signal could silently compensate for a serious weakness elsewhere.

Decision: do not use as the final selector. Component scores may still be shown
individually for comparison and calibration.

### 3. Staged multi-lane funnel

This approach uses separate promotion lanes for content consensus, trusted
organizations and venues, exploration, and popularity or editorial contrast.
The union proceeds to a cheap science check before full review.

Decision: adopt. It makes the value of each signal visible, protects discovery
of unknown organizations, and creates measurable boundaries between stages.

## Recommended Funnel

### Stage 0: Preserve the Full Candidate Universe

Production discovery must continue to exhaust the full submitted-at interval
resolved from the arXiv listing date before filtering begins. Category and
announcement-batch rules define the universe; shortlist budgets must not shrink
it upstream.

Deterministic processing at this stage should be limited to:

- exact paper-ID deduplication;
- exclusion of papers already used in an episode, subject to the explicit repeat
  policy;
- validation of required metadata;
- source-query and announcement-batch lineage.

Soft quality, popularity, organization, and editorial signals should not delete
candidates at this boundary.

### Stage 1: Enrich Every Candidate

Enrichment should run between candidate discovery and metadata triage so that an
institutional signal can rescue a paper that a content-only pass might miss.

### Affiliation extraction

For each arXiv candidate:

1. Keep Atom affiliations when they exist.
2. Otherwise fetch the native arXiv HTML page and extract the author block.
3. If HTML is unavailable, fetch the PDF and extract only page one.
4. Extract explicit organization names, lab names, and author email domains.
5. Match both organization aliases and email-domain suffixes against the trusted
   organization registry.
6. Record the evidence source as `atom`, `html`, `pdf_page1`, or `none`.
7. Preserve a bounded author-block excerpt in the evidence record for audit.

Native arXiv HTML should be preferred over PDF download because it is cheaper to
fetch and easier to parse. Page-one PDF extraction is a sufficient fallback for
affiliation discovery; complete paper text is reserved for the science-check and
review stages.

### Organization registry policy

The registry should represent an editorial prior, not a claim of objective
institution quality.

- Match specific labs and research groups when possible, not only parent
  universities or companies.
- Support email domains as corroborating evidence.
- Keep topic-specific organization groups. Frontier LLMs, robotics, medicine,
  climate, and materials should not inherit an identical definition of “top.”
- Record which registry version and topic group produced each match.
- Review the registry periodically and retain a visible change history.
- Do not use author citation counts or name-based author disambiguation as a
  primary fresh-paper signal; both are lagged and unreliable for new authors.

The 2026-07-09 probe found that OpenAlex did not supply useful affiliation data
for fresh arXiv preprints. It should not be added as the primary enrichment path.
Scholarly graph sources may be reconsidered later for older-paper citation and
author-history analysis, where ingestion lag is less damaging.

### Other enrichment signals

Capture the arXiv comment field and derive conservative annotations for:

- explicit accepted or published venue claims;
- code, dataset, and project-page links;
- Hugging Face daily-papers appearance, upvotes, and repository stars.

These signals require explicit labels:

- organization and accepted venue: quality priors;
- code or dataset availability: inspectability signals;
- Hugging Face attention and repository stars: popularity signals;
- abstract claims and evaluation descriptions: content evidence.

Self-reported venue comments must not be treated as verified acceptance, and
popularity must not be described as paper quality.

### Stage 2: Build Metadata Evidence, Not a Final Top Ten

The metadata stage should produce candidate-level evidence rows rather than ask
one model call to construct the final portfolio.

Each row should preserve separate judgments for:

- topic fit;
- claim concreteness;
- visible evaluation specificity;
- visible control or baseline strength;
- likely overclaim risk;
- research-quality estimate;
- podcast-value estimate;
- novelty or surprise;
- overlap with recent episode angles;
- organization and venue priors;
- popularity signals;
- uncertainty and “needs source inspection” flags;
- candidate order, model settings, and prompt lineage.

Topic-bounded batches and independent candidate assessments are two approaches
to test, not a production commitment. A single 207-paper portfolio prompt asks
the model to score papers, choose an episode frame, manage redundancy, and
allocate ten slots at once. Separating evidence collection from portfolio
selection may make the stable part of the decision more reproducible, but it can
also increase daily LLM calls from one to somewhere between roughly 20 and 200.

Before choosing the Stage 2 shape, bounded experiments must report call count,
input and output tokens, wall-clock time, and incremental candidate yield against
the current one-call baseline. The existing topic-bucket experiments and their
token-usage logs are the starting point. Phase 1 keeps the current shortlist
shape while gathering enrichment evidence.

An individual or topic-bounded assessment should receive the complete abstract.
If compaction is necessary, it should extract explicit claim, method, evaluation,
and limitation fields rather than keep only the first 350 characters, which can
discard the evidence-bearing part of the abstract.

Repeated or shuffled metadata samples can still be useful. Their purpose is to
measure inclusion frequency, rank variance, and order sensitivity—not to declare
that majority vote is ground truth.

### Stage 3: Promote a Multi-Lane Science-Check Pool

An approximately 24-paper frontier science-check pool is an experimental scenario
to price and test, not an approved production target. Its purpose is to make the
multi-lane proposal concrete enough for cost and yield measurement.

| Lane | Illustrative slots | Purpose |
| --- | ---: | --- |
| Content consensus | 12 | Strong claim, evidence, relevance, and episode signals across metadata assessments |
| Organization or venue rescue | 5 | On-topic papers from trusted labs or with credible acceptance evidence that content-only selection might miss |
| Exploration | 4 | High-uncertainty, novel, or unknown-organization papers with plausible content value |
| Popularity or editorial contrast | 3 | Hugging Face attention, unusual critique value, or a needed contrasting position |

Candidates selected by multiple lanes occupy one slot. Empty slots are
backfilled within the same lane first, then from the strongest remaining content
evidence. The evidence record must preserve every lane that promoted the paper.

The governing institution rule is:

> Every on-topic trusted-organization match is evaluated explicitly within the
> organization lane. Reserved lane capacity promotes the strongest of those
> candidates to the science-check pool. No match guarantees a full review or
> episode inclusion.

If the organization lane regularly exceeds its budget, the system should
adjudicate within that lane using content evidence. It should not displace the
exploration lane.

### Stage 4: Run Cheap One-Paper Science Checks

The repository already contains an experimental one-paper check with four useful
decisions:

- `priority_review`;
- `review_candidate`;
- `hold_for_context`;
- `drop`.

This stage should inspect papers independently and answer a narrower question:
does the paper body contain enough scientific or engineering evidence to justify
spending the full review budget?

This stage changes the current source boundary: Paper Radio now fetches full text
for roughly 10 shortlisted papers, while the illustrative pool would fetch full
text and run an LLM check for roughly 24. Network cost is not the main concern;
24 full-text model calls per day are. Before Phase 3 is designed, the existing
science-check token logs must establish per-paper and per-day token use,
wall-clock time, and how often the check changes the eventual review decision.

The check should examine complete extracted text or a deterministic set of
relevant sections, and record:

- scope: core, adjacent, or off-topic;
- scientific support: good, mixed, or weak;
- claim support: substantiated, partial, overclaimed, or unsupported;
- podcast value: high, medium, or low;
- evidence checked;
- failure modes and confidence;
- the promotion lanes and enrichment signals, retained for later analysis but
  hidden from the scientific judgment when running bias-sensitive comparisons.

The default full-review pool should be the union of `priority_review` papers and
the strongest `review_candidate` papers, capped by the daily review budget.
`hold_for_context` papers may enter the dossier later as background but should
not consume full-review budget by default.

### Stage 5: Perform Full Reviews

Full reviews remain source-grounded and preserve the existing separate scores
for research quality and podcast value. The review must not inherit the science
check's conclusion as fact; the preliminary decision is lineage, not an
instruction.

Review output should continue to capture:

- the paper's actual claim and experiment;
- strongest and weakest points;
- missing baselines and ablations;
- positive signals and red flags;
- research, podcast, overclaim, and replication-interest scores;
- a concrete verdict with citations.

### Stage 6: Select an Episode Portfolio

Only after full reviews should Paper Radio make the final episode-level choice.
This stage optimizes the portfolio rather than re-ranking isolated papers.
Evidence aggregation should be reproducible and as stable as practical;
episode framing and final adjudication remain explicit editorial judgments.
Do not hide those judgments behind deterministic weights that imply false
objectivity.

For each selected paper, the adjudication should record:

- its episode role;
- the evidence and review outcome that earned the slot;
- which nearby candidate it displaced and why;
- whether it is an anchor, contrast, critique target, or supporting paper;
- whether recent episode history affected the choice.

Serious rejected neighbors should be queued with explicit rejection reasons
instead of disappearing from the pipeline.

## Evidence and Lineage

Every candidate should have a durable evidence row that can be joined to later
outcomes without mutating the original record. At minimum, it should include:

```json
{
  "paper_id": "arxiv-2607.06856",
  "candidate_path": "data/candidates/2026-07-09/arxiv.json",
  "affiliation_source": "html",
  "author_block_excerpt": "... Google DeepMind ...",
  "trusted_orgs": ["Google DeepMind"],
  "registry_version": "2026-07-09-v1",
  "organization_topic_groups": ["frontier_ml"],
  "venue_signal": "",
  "code_link": true,
  "hf_daily": {"date": "2026-07-08", "upvotes": 79},
  "metadata_assessments": [],
  "promotion_lanes": ["organization_or_venue_rescue"],
  "science_check_path": null,
  "enrichment_errors": []
}
```

Evidence records should include stable model and prompt version identifiers,
candidate order or shuffle seeds, registry version, source paths, and all
recoverable errors. They should not include wall-clock timestamps: unchanged
inputs must produce byte-identical evidence files. Execution timestamps belong
in run summaries, report metadata, or operational logs. Missing enrichment
should remain visible rather than silently becoming a negative signal.

## Measurement Strategy

### What the Current Proposed Report Can Measure

The existing enrichment design proposes:

- affiliation extraction coverage;
- trusted-organization, venue, and Hugging Face hit counts;
- the fraction of each signal group reaching the shortlist;
- research-score, podcast-score, and verdict distributions among reviewed
  papers;
- low-value full reviews as a precision or cost proxy.

These are useful metrics, but trusted-organization, venue, and Hugging Face
coverage are signal-recall proxies. They do not establish paper-quality recall.

### Blind Rejected-Pool Audit

To detect missed quality, Paper Radio should audit six rejected papers per week
during the Phase 2 shadow rollout:

- two high-content-evidence papers that lost the promotion cutoff;
- two missed signal papers, drawn from organization, venue, or popularity
  groups;
- two randomly sampled unknown-organization papers from the remaining eligible
  universe.

The audit science check must hide:

- whether the paper was selected or rejected;
- its promotion lane;
- trusted-organization labels;
- popularity counts;
- the original shortlist rationale.

The audit output should use the same scientific-support, claim-support, podcast,
and four-way decision contract as the production science check. This makes
selected and rejected outcomes comparable without telling the evaluator which
answer the pipeline previously preferred.

Because this is a stratified sample, results must be reported separately by
sampling stratum. A single unweighted “miss rate” would not estimate the entire
candidate universe correctly. Evidence rows should record the stratum, eligible
population size, and selection probability so a weighted estimate can be added
later if the sample becomes large enough.

Six audits per week are a smoke detector, not a short-term estimator. The first
weeks should be read as concrete missed-paper cases only. Do not use audit rates
to change lane budgets until each stratum has at least 20 completed audits; even
then, report sample counts and uncertainty alongside every rate.

### Core Metrics

Track the following by date, episode type, topic, and promotion lane:

- enrichment coverage and enrichment failure rate;
- metadata-assessment coverage;
- promotion count and overlap by lane;
- science-check yield: `priority_review` plus `review_candidate` outcomes divided
  by checked papers;
- full-review score and verdict distributions by promotion lane;
- full-review cost spent on low-value outcomes;
- audit-positive rate within each rejected-pool stratum;
- trusted-organization promotion yield;
- unknown-organization discovery yield;
- topic and organization concentration;
- candidate-order sensitivity and repeated-assessment variance;
- queue retention and later reuse of strong rejected neighbors.

The report should compare a content-only counterfactual with the enriched
multi-lane selection. The key question is not whether trusted organizations are
selected more often. It is whether the organization lane adds worthwhile papers
that content-only selection missed without materially reducing outsider
discovery.

### Decision Gates

After the Phase 1 enrichment shadow period:

- verify affiliation coverage, enrichment failures, signal prevalence, shortlist
  coverage of each signal, and full-review outcomes for selected papers;
- price the experimental science check from its captured token usage and
  wall-clock time;
- write a separate Phase 2 design that chooses the metadata-assessment shape,
  promotion pool size, lane budgets, audit contract, and counterfactual report.

Phase 2 decision gates apply only after that design is implemented in shadow
mode and the audit sample reaches the minimum described above:

- If strong-signal and audit-positive papers are frequently missed before the
  science check, widen the metadata pool, improve topic batching, or adjust lane
  capacity.
- If science checks reject many promoted papers, improve metadata evidence or
  reduce low-yield lane capacity.
- If full reviews frequently overturn positive science checks, improve the
  science-check evidence contract before increasing its volume.
- If the organization lane has low incremental yield, retain organization as a
  visible prior but reduce its reserved capacity.
- If unknown-organization audits regularly find strong papers, preserve or
  expand the exploration lane.
- If popularity adds little beyond content consensus, keep it as annotation and
  remove its dedicated capacity.

The initial budgets should change only from accumulated evidence, not from one
memorable paper or one weak day.

## Risks and Controls

### Prestige bias

Control: keep a protected exploration lane, audit unknown-organization rejects,
and never encode institution as automatic paper quality.

### Topic-dependent reputation

Control: maintain topic-specific organization groups and record which group
produced each match.

### Self-reported or ambiguous metadata

Control: retain source excerpts, distinguish explicit organization text from
email-domain inference, and label venue comments as unverified claims.

### Popularity leakage

Control: label Hugging Face and repository statistics as popularity, keep them
out of scientific-support judgments, and evaluate their incremental yield.

### Missing enrichment interpreted as negative evidence

Control: distinguish `none`, `not attempted`, and `failed`; preserve errors and
never treat a failed fetch as evidence that no trusted organization is present.

### Network cost and rate limits

Control: cache every completed enrichment, resume idempotently, and keep the
existing arXiv request spacing. The current design estimates roughly 25 minutes
for a 500-paper day at three-second spacing.

### Selection leakage into evaluation

Control: blind rejected-pool audits and, when testing organization effects, hide
institution and popularity fields from the science evaluator.

## Rollout

### Phase 1: Collect enrichment shadow evidence

HTML and page-one PDF affiliation extraction, trusted-organization and
email-domain matching, arXiv comment capture, venue annotations, Hugging Face
snapshots, deterministic evidence records, registry/topic lineage, and the
retrospective report are implemented. Run the existing production selection
with these annotations visible, without changing its review budget, until the
shadow window is large enough for the first decision report.

### Phase 2: Design, then shadow-test the review funnel

After Phase 1 reports and science-check costs are available, write a separate
design for candidate-level metadata evidence, multi-lane promotion, blind
rejected-pool audits, and content-only counterfactuals. That design must choose
the metadata call shape and pool budget from measured cost and yield. Only then
run the proposed funnel in shadow mode and compare it with historical selection.

### Phase 3: Production science-check gate

Only after the Phase 2 shadow run demonstrates acceptable cost and better review
coverage should Paper Radio move the one-paper science check into production.
The pool size may be 24, smaller, or larger depending on the measured tradeoff.

### Phase 4: Calibrate lane budgets

Use promotion yield, full-review outcomes, blind-audit results, runtime, and
editorial diversity to adjust the pool size and lane capacities. Preserve raw
evidence so future policy changes can be evaluated retrospectively.

## Relationship to Existing Project Documents

This strategy is the project-level decision record for how Paper Radio should
identify papers worth full review. It incorporates the former triage-improvement
plan's evidence, framing, and adjudication direction while retaining these
supporting evidence and design records:

- `docs/triage-shortlist-stability-compact.md` provides the empirical case that
  one shortlist pass is not a stable final selector.
- `docs/superpowers/specs/2026-07-09-candidate-enrichment-and-triage-measurement-design.md`
  specifies affiliation, venue, Hugging Face, evidence-record, and report
  implementation behavior.
- `scripts/frontier_one_paper_science_check_experiment.py` is the current
  experimental foundation for the proposed intermediate science-check gate.

The Phase 1 implementation includes topic-specific organization-group support
and registry-version lineage. This prevents ambiguity about which editorial
registry produced each match while keeping evidence files regenerable and
byte-idempotent.

The following belong in a separate Phase 2 design after shadow reports and
science-check cost measurements exist:

1. explicit multi-lane promotion semantics rather than a global prestige score;
2. the blind rejected-pool audit contract and sampling lineage;
3. content-only versus enriched counterfactual reporting;
4. the metadata-assessment call shape and production science-check pool budget.

## Final Policy

Paper Radio should use research reputation to decide what deserves a closer
look, not to decide what is true or valuable. The system should be deliberately
good at recognizing obvious high-signal work and deliberately capable of finding
important papers from outside the obvious institutions.

The goal is not a perfectly deterministic ranking. The goal is a review funnel
whose coverage, cost, uncertainty, and editorial choices can be inspected and
improved with evidence.
