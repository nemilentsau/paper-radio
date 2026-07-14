# Frontier Candidate-Order Robustness Experiment Design

**Date:** 2026-07-12
**Status:** Completed; retained result is
[`inconclusive`](../../../reports/experiments/2026-07-12-frontier-order-robustness-v3/comparison.md)

## Purpose

Test whether Paper Radio recovers materially the same frontier episode when the
same complete candidate batch is presented in a different order.

The experiment measures operational robustness, not a clean causal estimate of
position bias. A single model call per arm cannot separate candidate-order
effects from normal model nondeterminism. A same-order control, a shuffled
treatment, and the historical July 10 episode together make that uncertainty
visible:

- if the same-order control differs materially from history, ordinary rerun,
  code, or model drift is already large;
- if the control resembles history but the shuffled treatment diverges, order
  sensitivity is a stronger explanation; and
- if all three agree, the observed pipeline is robust to this shuffle.

## Scope

The experiment covers the full local frontier production pipeline:

1. abstract-based candidate shortlisting;
2. source retrieval and isolated full-paper reviews;
3. review-backed episode selection;
4. memory-card selection;
5. source-dossier and NotebookLM handoff generation;
6. research-ideas generation; and
7. memory-promotion output.

It does not generate NotebookLM audio, publish an episode, modify `main`, or
change the production ranking prompt. It does not implement the proposed
weekend weekly missed-paper review. That is a separate follow-up design.

## Experimental references

The target historical production run is:

- submitted date: `2026-07-09`;
- historical batch identity date: `2026-07-10`;
- candidate batch: `data/candidates/2026-07-10/arxiv.json`;
- candidate count: 201;
- original episode: `episodes/2026-07-10/01_frontier_ml_roundup`;
- historical shortlist: `data/triage/shortlists/2026-07-10/arxiv.json`;
- historical reviews: `data/reviews/<paper-id>.json` for the ten shortlisted
  papers; and
- pre-episode editorial-context commit:
  `e950fe35a79b53ba90bab8c26e9fe17f3fe90b77`.

The frozen candidate batch must match both recorded fingerprints before either
arm can run:

- exact source-file SHA-256:
  `4c1ae385862806a1142c612bf5627e63914de93ed42e8fd9a7bea608b5b51771`;
- canonical candidate-set SHA-256 after sorting complete records by
  `paper_id` and serializing compact JSON:
  `0f20edf1e868e6a239f3ed8f48226ca449a8f192adf8a36c21890a547e703182`.

The historical output is a reference, not a third controlled arm. It used an
earlier code state and has no shared-run usage summary.

## Arms

### Control

The control copies the frozen candidate JSON byte-for-byte and preserves all
201 records in their historical order.

### Treatment

The treatment copies the same complete records and applies one Fisher-Yates
shuffle through Python's `random.Random(20260712).shuffle`. The seed, Python
version, ordered paper-ID hash, and canonical candidate-set hash are written to
the experiment manifest.

The treatment must have a different ordered paper-ID hash from the control and
the same canonical candidate-set hash. The harness fails before model calls if
either condition is false.

## Isolation

Both arms are detached Git worktrees created from the same experiment-harness
commit. They use separate filesystems, `.venv` directories, generated
artifacts, clean Codex homes, and `logs/agent-runs` directories. Arms run
serially. Both arms use CPython `3.12.12`; a different runtime is a preflight
failure rather than an unrecorded experimental change.

Each arm uses current production code but replaces tracked editorial inputs
with the state from `e950fe35`, immediately before the historical July 10
episode:

- `episodes/`;
- `data/series/episode_angles.jsonl`; and
- `data/memory/`.

This retains episode history through July 9 while removing the target July 10
episode, the later July 11 applied episode, and their promoted memory effects.
The harness records a content hash covering those three restored inputs and
requires the hashes to match across arms.

No ignored production artifacts are copied into an arm except its assigned
candidate batch. In particular, an arm starts without:

- shortlist output;
- paper metadata, PDFs, or extracted full text;
- review JSON;
- generated job manifests or schemas;
- episode-selection or `script.json` artifacts; and
- prior agent-usage logs.

The historical root is read-only input for comparison. Neither arm reads its
ignored review, paper, or triage artifacts.

## Frozen inputs and live inputs

The enriched candidate batch is frozen. Both arms run with enrichment disabled,
so affiliation, trusted-organization, venue, Hugging Face daily, upvote, and
GitHub-star fields are identical and cannot drift between arms.

PDF retrieval remains live because a changed shortlist may require papers that
were never downloaded in the historical run. The harness records the arXiv
source ID, downloaded PDF SHA-256, and extracted-fulltext SHA-256 for every
reviewed paper. Shared papers must have matching source hashes across arms or
their grade comparison is marked source-confounded.

Every content-producing Codex job must use the project's shared temporary clean
`HOME` and `CODEX_HOME` launcher. Every current experiment job contract must pin
`gpt-5.6-sol`; any other recorded model invalidates the arm. Direct `codex exec`
calls are forbidden.

## Execution flow

The experiment is exposed as one repeatable repository script rather than an
ad hoc sequence of production commands. It accepts the absolute frozen
candidate source path and historical root, creates both arms, validates their
preconditions, and invokes one normal `daily-run` per arm with:

- run date `2026-07-10`;
- preset `frontier`;
- candidate path `data/candidates/2026-07-10/arxiv.json`;
- episode slug `01_frontier_ml_roundup`;
- episode type `frontier_ml_roundup`;
- title `Frontier ML roundup for 2026-07-10`;
- agent `codex`; and
- enrichment disabled.

The standard ordered episode runner remains responsible for review ordering,
placeholder suppression, memory selection, dossier creation, handoff creation,
research ideas, and memory promotion. The experiment harness does not call
individual `run-job` commands to assemble an episode.

The control completes before treatment starts. The harness prints each arm's
usage run ID and summary path as soon as the production CLI exposes them.

## Durable experiment artifacts

The experiment root is local and ignored:

```text
logs/experiments/2026-07-12-frontier-order-robustness/
  experiment.json
  control/
    stdout.log
    stderr.log
    artifact-index.json
  shuffled-seed-20260712/
    stdout.log
    stderr.log
    artifact-index.json
  adjudication.json
  comparison.json
  comparison.md
```

`experiment.json` records:

- experiment ID and timestamps;
- harness commit and pre-episode context commit;
- historical-root and candidate-source paths;
- source, canonical-set, ordered-ID, and editorial-context hashes;
- arm names and shuffle seed;
- Python version;
- required agent/model contracts;
- arm worktree paths;
- subprocess status; and
- usage-summary paths.

Each `artifact-index.json` records hashes and paths for the shortlist, paper
sources, reviews, episode selection, manifest, angle, dossier, research ideas,
memory outputs, and usage summary. Raw candidates, PDFs, extracted text,
reviews, generated manifests, `script.json`, and agent logs remain ignored and
must not be committed.

The final `comparison.json` and `comparison.md` are copied into the experiment
harness worktree under
`reports/experiments/2026-07-12-frontier-order-robustness/`. These two summary
files may be committed after inspection because they contain comparisons and
provenance, not paper full text or generated production records.

`adjudication.json` is the explicit human-review boundary. It contains exactly:

```json
{
  "control_vs_historical_major_reversal_paper_ids": [],
  "control_vs_shuffled_major_reversal_paper_ids": [],
  "control_vs_historical_same_dossier_argument": true,
  "control_vs_shuffled_same_dossier_argument": true,
  "notes": "Concise evidence-based adjudication."
}
```

Before this file exists and validates, automated comparison output uses
`pending_human_review` and makes no final stability claim. After adjudication,
the renderer applies the interpretation precedence below and includes the
human judgments and notes in both final comparison files.

## Measurements

### Candidate and shortlist integrity

- candidate count and unique paper-ID count;
- exact source and canonical-set hashes;
- ordered paper-ID hashes;
- exact shortlist-set equality;
- shortlist intersection and union;
- overlap count out of ten;
- Jaccard similarity; and
- rank agreement for shared shortlist papers.

Rank agreement is reported as each shared paper's zero-based position and
absolute position delta. No single correlation coefficient replaces the raw
position table.

### Review stability

For every paper reviewed by both new arms, report:

- PDF and extracted-text hash agreement;
- research-score values and absolute delta;
- podcast-score values and absolute delta;
- overclaim-score values and absolute delta;
- replication-interest values;
- exact and normalized-text agreement for `one_line_claim`, `strongest_point`,
  `weakest_point`, and `verdict`;
- additions and removals in `positive_signals`, `red_flags`,
  `missing_baselines`, and `missing_ablations`; and
- the full paired verdict text for human assessment.

Verdict polarity is not inferred automatically because the current schema uses
free text rather than a categorical recommendation. The final Markdown report
must explicitly identify any human-judged major reversal.

The same fields are reported between the control and historical review for
shared papers when the historical review is available.

### Final episode stability

- exact selected-paper-set equality;
- intersection, union, overlap count, and Jaccard similarity;
- recovery of the historical seven-paper episode;
- episode-role agreement for shared papers;
- research-score and podcast-score differences carried into selection; and
- papers added or dropped at each transition: candidate to shortlist,
  shortlist to reviewed, and reviewed to episode.

### Editorial stability

- exact and normalized `lead_angle` comparison;
- supporting-paper set overlap;
- `angle_reuse_decision` agreement;
- prior-episode IDs;
- secondary-angle additions and removals;
- dossier section hashes and lengths; and
- side-by-side `brief_summary`, `selection_rationale`, and
  `what_to_vary_next_time`.

Whether two dossiers make materially the same argument remains an explicit
human judgment in `comparison.md`; it is not delegated to an extra model call.

### Usage-accounting validation

For each arm, report:

- call, executed, failed, reused, captured, and missing-usage counts;
- raw token counters in total and by stage;
- cached input independently rather than adding it to input or total;
- elapsed seconds in total and by stage;
- job-level agent and model; and
- raw stdout/stderr event-log existence.

An arm is invalid if it has reused jobs, failed calls, missing Codex usage, a
model mismatch, or a missing raw event log. The raw artifacts remain available
for diagnosis even when the arm is invalid.

## Interpretation bands

### Exact recovery

- identical ten-paper shortlist sets; and
- identical final episode paper sets.

Ordering and prose differences are reported but do not negate exact set
recovery.

### Operationally stable

- at least 8 of 10 shortlist papers overlap;
- at least 6 of 7 historical-sized final episode papers overlap;
- median absolute research-score delta for shared reviews is at most 0.5;
- median absolute podcast-score delta for shared reviews is at most 0.5; and
- human review finds no major recommendation reversal.

### Materially order-sensitive

The control is not already inconclusive, and at least one is true:

- shortlist overlap is below 8 of 10;
- final episode overlap is below 6 of 7;
- median absolute research-score delta for shared reviews exceeds 0.5;
- median absolute podcast-score delta for shared reviews exceeds 0.5;
- multiple shared papers move by more than 1.0 on either score; or
- human review finds a major recommendation reversal.

### Inconclusive

The original-order control itself differs materially from the historical run,
or an isolation/source/accounting validity check fails. Inconclusive does not
mean the pipeline is stable; it means this two-arm experiment cannot attribute
the observed difference to ordering. Control-versus-history materiality uses
the same shortlist, final-episode, median-score, and human-verdict thresholds
where historical fields exist.

Classification precedence is invalid, inconclusive, exact recovery,
operationally stable, then materially order-sensitive. A valid experiment that
is neither exact nor operationally stable is therefore materially
order-sensitive; there is no unclassified middle state after human review.
`pending_human_review` is a non-final workflow state, not an interpretation
band.

## Failure handling and resumption

Preflight failures stop before model calls. A failed arm is never silently
restarted with `--fresh`; its worktree, stdout/stderr, usage directory, and
partial artifacts remain intact for diagnosis.

After diagnosis, the operator can explicitly choose either:

- resume the same arm, in which case reused jobs are expected and the arm is
  labeled a resumed diagnostic rather than a clean experimental arm; or
- discard and rebuild both arms from the same harness commit, which preserves
  comparability.

The harness never proceeds to the treatment if the control fails or is invalid.
It never writes a stable/order-sensitive conclusion when either arm is invalid.

## Test strategy

Unit tests use temporary repositories and fake production subprocesses. They
must cover:

- exact copying of the control batch;
- deterministic treatment order for seed `20260712`;
- same canonical hash and different ordered hash;
- rejection of duplicate, missing, added, or mutated candidates;
- restoration and matching of editorial-context hashes;
- rejection of preexisting ignored outputs;
- serial arm execution and stop-on-control-failure behavior;
- durable preservation of failed-arm metadata;
- artifact indexing and source-hash mismatch labeling;
- shortlist, review, episode, editorial, and usage comparison metrics;
- each interpretation band and invalid/inconclusive precedence;
- pending-human-review output, strict adjudication validation, and final
  rerendering after adjudication;
- path containment for worktrees and experiment outputs;
- idempotent comparison rendering; and
- absence of paper full text or raw review records in the committable report.

The implementation quality gate is:

```bash
uv run ruff check .
uv run pyright
uv run python -m unittest discover -s tests -v
```

A fake end-to-end smoke must create both temporary arms, exercise the real
experiment state machine with fake agent outputs, and finish with deterministic
`comparison.json` and `comparison.md` bytes.

## Weekend weekly review follow-up

The weekend idea is intentionally outside this experiment. It should receive a
separate design after the order-robustness result is known.

The recommended direction is a missed-paper audit over the union of the week's
complete uncapped candidate batches. It should compare daily shortlists,
reviews, and episodes against papers surfaced by Hugging Face daily plus
verified weekly/monthly lists. Hugging Face membership and popularity are
recall and salience probes, never quality gates. The audit should first produce
a ranked set of credible misses and explain why each daily run missed them. A
weekend episode should be created only if the recovered portfolio is strong and
coherent enough to justify one.

Current Paper Radio code supports only the Hugging Face daily-papers API.
Weekly/monthly source behavior and stable identifiers must be researched and
specified before implementation; the system must not infer weekly/monthly
membership by scraping undocumented UI state without an explicit durability
decision.

## Acceptance criteria

The experiment is ready to run when:

1. both arms are built from the same harness commit and pre-episode context;
2. the control preserves the frozen candidate bytes;
3. the treatment is the deterministic seed-`20260712` permutation;
4. candidate membership and editorial-context hashes match;
5. neither arm contains preexisting generated outputs;
6. each arm invokes one standard full `daily-run` and preserves ordered episode
   production semantics;
7. every executed Codex job has captured usage and raw logs;
8. the comparison includes all shortlist, review, episode, editorial, and usage
   measurements defined above;
9. invalidity and inconclusive precedence prevent overclaiming; and
10. final classification is withheld until strict human adjudication is
    recorded; and
11. no prohibited raw artifact is staged or committed.
