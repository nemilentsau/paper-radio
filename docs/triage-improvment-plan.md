# Triage Improvement Plan

## Premise

The candidate-shortlist prompt is useful as an editorial sensor, but not reliable
as a single-pass final selector.

The stability probe in `docs/triage-shortlist-stability-compact.md` showed:

- a real recurring core of strong metadata-level candidates;
- substantial churn in the remaining shortlist slots;
- coherent but different editorial frames across runs;
- no catastrophic top-of-file bias;
- plausible order sensitivity for marginal papers.

The right response is not to force a deterministic portfolio selector. The final
episode shortlist is an editorial judgment, not a pure ranking problem. Redundancy,
contrast, prior-episode overlap, claim surprise, evidence quality, and podcast
value are coupled in ways that do not reduce cleanly to fixed weights.

The goal is therefore:

```text
make triage evidence more stable, make editorial judgment more explicit, and make
the final choice reviewable.
```

## What Should Change

Split candidate triage into three conceptual stages.

1. Evidence aggregation
2. Editorial framing
3. Reviewable shortlist adjudication

Only the first stage should aspire to stability. The final stage should remain
judgment-based, but its reasons and tradeoffs should be visible.

## Stage 1: Evidence Aggregation

Run one or more metadata-level triage passes to create an evidence table, not a
final answer.

For each candidate, collect structured signals such as:

- inclusion count across shortlist samples;
- rank positions across samples;
- research-quality estimate;
- podcast-value estimate;
- claim surprise;
- evidence specificity;
- evaluation-control strength;
- controversy or critique value;
- redundancy with other candidates in the same batch;
- overlap with recent episode angles;
- likely episode frames the paper could support;
- concerns or failure modes visible from metadata.

This stage should produce a durable, schema-shaped record that can be inspected
without rerunning the model.

Possible output path:

```text
data/triage/evidence/<run-date>/<source>.json
```

The evidence record should cite:

- the candidate batch path;
- every sampled shortlist output used;
- model and reasoning settings;
- candidate order or shuffle seed;
- prior-angle context used by the prompt.

## Stage 2: Editorial Framing

Before choosing the final 10, make the episode frame explicit.

The frame should answer:

- What is this episode about?
- What prior episode should this not repeat?
- Which clusters are central?
- Which clusters are useful only as contrast?
- What kind of paper would be redundant?
- What kind of weak paper would still be useful because it is critique-worthy?

The output should be short, but concrete enough that two shortlist adjudications
can be compared.

Possible output path:

```text
data/triage/frames/<run-date>/<source>.json
```

Example fields:

```json
{
  "episode_frame": "evaluation controls and hidden failure surfaces in frontier ML",
  "central_clusters": ["benchmark robustness", "agent recoverability", "post-training effects"],
  "contrast_clusters": ["serving infrastructure", "security readiness"],
  "avoid_repeating": ["generic long-context benchmark episode"],
  "selection_notes": "Prefer papers that create tension between reported capability and evaluation validity."
}
```

## Stage 3: Reviewable Shortlist Adjudication

The final shortlist should be selected by an explicit editorial adjudication step.
This can be human-led or LLM-assisted, but it should not pretend to be
deterministic.

For every selected paper, record:

- why it was selected;
- which episode frame role it fills;
- which nearby paper it beat;
- whether it is a consensus pick, a contrast pick, or a speculative pick;
- whether it needs full review, critique-only review, or queueing for later.

For every serious rejected neighbor, record:

- why it lost its slot;
- whether it should be queued for a future episode;
- whether it was rejected for redundancy, weak evidence, poor podcast value, or
  prior-episode overlap.

Possible output path:

```text
data/triage/adjudications/<run-date>/<source>.json
```

This adjudication record should be the durable explanation for why downstream
review work was spent on one paper instead of another.

## Prompt Changes

The shortlist prompt should stop behaving as if it is producing a final stable
ranking from metadata alone.

Change the prompt goal from:

```text
select exactly 10 papers for review
```

to something closer to:

```text
identify strong candidates, score visible evidence, propose episode frames, and
explain tradeoffs among neighboring papers.
```

Useful prompt additions:

- Ask for candidate-level rubric fields, not only final selections.
- Ask for cluster labels.
- Ask for redundancy groups.
- Ask for "selected over" notes for marginal selections.
- Ask for "queue for later" candidates.
- Ask the model to state the editorial frame it used.
- Ask the model to flag choices that are unstable from metadata alone.

Avoid asking the model to overstate certainty. Metadata triage should be allowed
to say: "this paper needs source review before it can be ranked."

## Sampling Strategy

Run repeated samples only when the batch is large enough or downstream review
cost is high enough to justify it.

Suggested default for frontier ML batches:

- one normal production pass;
- two additional evidence-only samples;
- one position-stress shuffle sample when investigating bias or instability.

Track:

- inclusion frequency;
- rank variance;
- frame labels;
- cluster coverage;
- candidates promoted only when near the top of the input;
- candidates that survive large position changes.

Do not require all samples to agree. The disagreement is often editorial signal.

## What Determinism Is Still Useful For

Use deterministic logic for bookkeeping and audit surfaces:

- schema validation;
- deduplication;
- joining candidates to shortlist, review, and episode history;
- counting inclusion frequency;
- computing rank variance;
- detecting candidate-order positions;
- grouping exact duplicate paper IDs;
- enforcing generated-artifact paths from `paper_radio.agents.contracts`;
- preventing already-used papers from being silently reused;
- rendering comparison tables for human review.

Do not use deterministic logic to choose the final episode portfolio by hidden
weights. That would make the process look more objective while making it harder
to inspect.

## Data Model Sketch

Add a triage evidence record with candidate-level rows.

```json
{
  "run_date": "2026-05-25",
  "source": "arxiv",
  "candidate_path": "data/candidates/2026-05-25/arxiv.json",
  "sample_paths": [
    "data/triage/shortlists/2026-05-25/arxiv.json",
    "data/triage/shortlists/2026-05-25/stability/arxiv-run-01.json"
  ],
  "candidates": [
    {
      "paper_id": "arxiv-2605.23628",
      "title": "How Hard is it to Rig a Benchmark?",
      "inclusion_count": 4,
      "sample_count": 4,
      "ranks": [8, 3, 4, 7],
      "clusters": ["benchmark robustness", "evaluation controls"],
      "episode_roles": ["central evidence", "critique anchor"],
      "visible_strengths": ["clear evaluation-control claim", "podcast-legible stakes"],
      "visible_concerns": ["metadata cannot verify empirical depth"]
    }
  ]
}
```

Add an adjudication record for the final shortlist.

```json
{
  "run_date": "2026-05-25",
  "source": "arxiv",
  "episode_frame": "evaluation controls and hidden failure surfaces",
  "selected_papers": [
    {
      "paper_id": "arxiv-2605.23628",
      "role": "central benchmark-validity anchor",
      "selection_type": "consensus",
      "selected_because": "It appeared across samples and gives the episode a concrete leaderboard-rigging mechanism.",
      "selected_over": ["arxiv-2605.23701"]
    }
  ],
  "rejected_neighbors": [
    {
      "paper_id": "arxiv-2605.23701",
      "reason": "Useful evidence-audit paper, but overlapped with the benchmark-validity role already filled.",
      "future_status": "queue"
    }
  ]
}
```

## Implementation Path

### Step 1: Keep The Stability Tooling

Keep `scripts/analyze_shortlist_positions.py` or fold its logic into a proper
CLI command.

Useful command shape:

```bash
uv run paper-radio analyze-shortlist-stability \
  --candidates data/candidates/2026-05-25/arxiv.json \
  --shortlist data/triage/shortlists/2026-05-25/arxiv.json
```

### Step 2: Add Evidence Aggregation

Create a command that joins multiple shortlist records into a candidate evidence
table.

Useful command shape:

```bash
uv run paper-radio triage-evidence \
  --candidates data/candidates/2026-05-25/arxiv.json \
  --shortlist data/triage/shortlists/2026-05-25/arxiv.json \
  --shortlist data/triage/shortlists/2026-05-25/stability/arxiv-run-01.json \
  --output data/triage/evidence/2026-05-25/arxiv.json
```

This can be implemented without changing the production episode runner.

### Step 3: Add Frame And Adjudication Prompts

Add two prompt contracts or one combined contract:

- `triage_frame_v1`
- `triage_adjudication_v1`

The adjudication prompt should consume:

- candidate metadata;
- aggregated evidence;
- recent episode-angle memory;
- optional human notes;
- target review budget.

It should output final review candidates plus rejected-neighbor notes.

### Step 4: Add Human Review Surface

The existing direction in `docs/human-in-the-loop.md` fits this plan. The UI
should display:

- candidate metadata;
- sample inclusion count;
- ranks by sample;
- cluster labels;
- model-generated concerns;
- prior-episode overlap;
- final adjudication notes;
- selected-over and rejected-neighbor relationships.

The UI should help a human adjudicate, not just approve a top-10 list.

### Step 5: Preserve Production Simplicity

Do not block normal episode runs on the full triage-improvement workflow at first.

Use the improved workflow for:

- large frontier batches;
- stability investigations;
- batches where review cost is high;
- batches where prior episode overlap is likely;
- applied-domain batches with many weak or ambiguous candidates.

The existing direct shortlist path can remain as a fast lane until the evidence
and adjudication records prove themselves.

## Success Criteria

The improved triage system is working if:

- repeated runs expose disagreement instead of hiding it;
- consensus candidates are easy to identify;
- marginal choices have explicit tradeoff notes;
- rejected strong candidates are queued instead of forgotten;
- downstream review work is easier to justify;
- episode frames are more deliberate and less accidental;
- shuffled-order tests stop being special investigations and become part of the
  audit toolkit.

The goal is not identical shortlists. The goal is better editorial memory.

## Open Questions

- Should evidence aggregation become a production contract or remain a diagnostic
  command first?
- How many samples are worth the added model cost for a normal frontier batch?
- Should adjudication records be committed, ignored, or copied into episode
  folders only after an episode is created?
- Should "critique-only" become a first-class status before full review?
- Should queued-but-rejected candidates feed future episode memory directly?
- How much human input should be allowed before source review?

## Bottom Line

Triage should become less like a one-shot ranking and more like an editorial
workbench.

Use LLM runs to surface candidates, disagreement, clusters, and tradeoffs. Use
humans or explicit LLM adjudication to choose the final episode portfolio. Keep
the decision subjective, but make it legible.
