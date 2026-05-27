# Triage Shortlist Stability Probe

## Context

This note summarizes a first stability probe for the frontier ML candidate-shortlist prompt.

The test used the candidate batch originally pulled for the `2026-05-25` run:

- Candidate batch: `data/candidates/2026-05-25/arxiv.json`
- Historical shortlist: `data/triage/shortlists/2026-05-25/arxiv.json`
- Candidate count: `207`
- Shortlist size: `10`

The source files were copied from the main `paper-radio` worktree into this `triage-testing` worktree. They live under ignored generated-data paths, so they are available for local testing but should not be committed.

## Model Setting

The production candidate-shortlist job is pinned to:

- Model: `gpt-5.5`
- Reasoning effort: `high`
- Codex command behavior: `--ignore-user-config`

This was confirmed from the generated dry-run command:

```bash
codex exec \
  --ignore-user-config \
  --model gpt-5.5 \
  -c 'model_reasoning_effort="high"' \
  --sandbox workspace-write \
  --output-schema agent_jobs/schemas/candidate-shortlist.schema.json \
  -o <output_path> \
  <prompt>
```

So this was not a `medium` reasoning run.

## Test Setup

The historical shortlist was treated as the reference output. Then the same candidate-shortlist prompt was run three additional times against the same candidate batch, with separate output paths:

- `data/triage/shortlists/2026-05-25/stability/arxiv-run-01.json`
- `data/triage/shortlists/2026-05-25/stability/arxiv-run-02.json`
- `data/triage/shortlists/2026-05-25/stability/arxiv-run-03.json`

The three new runs used the same production schema, prompt builder, agent runner, candidate metadata, and compact prior-angle history as the original shortlist path. The only intentional difference was the output path/job ID, so the runs would not overwrite the historical shortlist.

One additional run was later executed against the original unshuffled candidate JSON with the same model and prompt, but with reasoning effort changed from `high` to `xhigh`:

- `data/triage/shortlists/2026-05-25/stability/arxiv-original-xhigh-run-01.json`

This was a manual runner invocation because the production candidate-shortlist contract pins the reasoning effort to `high`.

## Position-Bias Readout

Before rerunning the LLM, a deterministic script checked where the historically shortlisted papers appeared in the candidate ordering.

Command:

```bash
uv run python scripts/analyze_shortlist_positions.py
```

Historical shortlist candidate positions:

| Shortlist Rank | Candidate Position | Percentile | Decile | Paper |
| ---: | ---: | ---: | ---: | --- |
| 1 | 16 | 7.7% | 1 | `arxiv-2605.23857` |
| 2 | 19 | 9.2% | 1 | `arxiv-2605.23825` |
| 3 | 68 | 32.9% | 4 | `arxiv-2605.23574` |
| 4 | 187 | 90.3% | 10 | `arxiv-2605.23170` |
| 5 | 172 | 83.1% | 9 | `arxiv-2605.23215` |
| 6 | 126 | 60.9% | 7 | `arxiv-2605.23362` |
| 7 | 39 | 18.8% | 2 | `arxiv-2605.23701` |
| 8 | 56 | 27.1% | 3 | `arxiv-2605.23628` |
| 9 | 162 | 78.3% | 8 | `arxiv-2605.23243` |
| 10 | 139 | 67.1% | 7 | `arxiv-2605.23311` |

Summary:

- Selected position min/median/mean/max: `16 / 97.0 / 98.4 / 187`
- Selected percentile min/median/mean/max: `7.7% / 46.9% / 47.5% / 90.3%`
- Selected from first decile/quartile/half: `2 / 3 / 5`
- Decile histogram: `D1=2, D2=1, D3=1, D4=1, D5=0, D6=0, D7=2, D8=1, D9=1, D10=1`
- Shortlist-rank vs candidate-position correlation: `0.434`

Conclusion from this readout: the historical shortlist was not simply taking the first papers in the candidate file. It selected across the whole candidate ordering. However, the first two shortlist ranks came from candidate positions `16` and `19`, so a mild top-of-list influence cannot be ruled out from this single run.

## Replication Results

Overlap with the historical shortlist:

| Run | Overlap With Historical | New Papers | Historical Papers Missing |
| --- | ---: | ---: | ---: |
| `run-01` | `5/10` | `5` | `5` |
| `run-02` | `6/10` | `4` | `4` |
| `run-03` | `7/10` | `3` | `3` |

Pairwise overlap:

| Pair | Overlap |
| --- | ---: |
| historical vs `run-01` | `5/10` |
| historical vs `run-02` | `6/10` |
| historical vs `run-03` | `7/10` |
| `run-01` vs `run-02` | `4/10` |
| `run-01` vs `run-03` | `5/10` |
| `run-02` vs `run-03` | `6/10` |

This is a meaningful instability signal. The prompt has a real stable core, but not a stable full 10-paper shortlist.

## XHigh Reasoning Run

The `xhigh` run did not reproduce the historical shortlist exactly. It overlapped with the historical shortlist by `5/10`, which is inside the same instability band as the three `high` reruns.

Selected papers:

| Rank | Candidate Position | Paper |
| ---: | ---: | --- |
| 1 | 19 | `arxiv-2605.23825` |
| 2 | 16 | `arxiv-2605.23857` |
| 3 | 51 | `arxiv-2605.23645` |
| 4 | 4 | `arxiv-2605.23898` |
| 5 | 34 | `arxiv-2605.23723` |
| 6 | 26 | `arxiv-2605.23772` |
| 7 | 86 | `arxiv-2605.23491` |
| 8 | 187 | `arxiv-2605.23170` |
| 9 | 56 | `arxiv-2605.23628` |
| 10 | 162 | `arxiv-2605.23243` |

Overlap with prior lists:

| Comparison | Overlap |
| --- | ---: |
| historical vs `xhigh-run-01` | `5/10` |
| `high-run-01` vs `xhigh-run-01` | `4/10` |
| `high-run-02` vs `xhigh-run-01` | `5/10` |
| `high-run-03` vs `xhigh-run-01` | `5/10` |

The xhigh run strengthened the same top-of-batch concern for `arxiv-2605.23825` and `arxiv-2605.23857`: both were selected again and ranked first and second. But it also selected late candidates at positions `187` and `162`, so it still was not a pure top-of-file selection.

The editorial frame changed again. Compared with the historical shortlist, the `xhigh` run moved away from LLM-judge budgeting and structured-tool-agent recoverability, and toward distillation, subliminal learning, VLM spatial grounding, persistent-memory security, program verification, generated-test self-play, and cybersecurity.

## Consensus Papers

Papers selected in all four lists:

| Count | Candidate Position | Paper | Notes |
| ---: | ---: | --- | --- |
| `4/4` | 19 | `arxiv-2605.23825` | Geopolitical bias from post-training. Stable, high-podcast-value causal claim. |
| `4/4` | 56 | `arxiv-2605.23628` | Benchmark rigging / social-choice leaderboard robustness. Stable evaluation-infrastructure fit. |
| `4/4` | 139 | `arxiv-2605.23311` | Semantic recoverability for structured tool agents. Stable systems/runtime fit. |

Papers selected in three of four lists:

| Count | Candidate Position | Paper | Notes |
| ---: | ---: | --- | --- |
| `3/4` | 16 | `arxiv-2605.23857` | Distillation without strong teachers. Stable but missed in one rerun. |
| `3/4` | 126 | `arxiv-2605.23362` | Multiple LLM judges under budget. Stable evaluation-cost paper. |
| `3/4` | 187 | `arxiv-2605.23170` | Long-context positional failures. Stable benchmark-control paper. |

These six papers look like the strongest metadata-level consensus set from this prompt and batch.

Including the additional xhigh run changes the consensus picture slightly:

| Count | Candidate Position | Paper | Notes |
| ---: | ---: | --- | --- |
| `5/5` | 19 | `arxiv-2605.23825` | Selected by every unshuffled run so far. |
| `5/5` | 56 | `arxiv-2605.23628` | Selected by every unshuffled run so far. |
| `4/5` | 16 | `arxiv-2605.23857` | Still very stable; missed only by `run-03`. |
| `4/5` | 139 | `arxiv-2605.23311` | Stable under `high`, but not selected by `xhigh`. |
| `4/5` | 187 | `arxiv-2605.23170` | Stable benchmark-control paper. |

So higher reasoning effort did not collapse the instability. It preserved two universal papers, recovered several recurrent papers, and made new tail choices.

## Editorial Choices Made During Each Run

The instability was not just random replacement of paper IDs. Each run made a coherent but different editorial choice about what the episode should be.

### Historical Shortlist

Editorial frame:

- Continued the prior frontier angle, but shifted from general "mechanisms before workflow trust" toward evaluation controls.
- Treated the episode as a portfolio about static or proxy benchmarks becoming less trustworthy when the real control surface is exposed.
- Favored papers about post-training bias, verifier-backed agent persistence, positional benchmark failures, production kernel constraints, weak-label evidence audits, judge-budget allocation, cybersecurity evaluation, and structured-agent recoverability.

Included:

- Training and post-training: `arxiv-2605.23857`, `arxiv-2605.23825`
- Agent evaluation/control: `arxiv-2605.23574`, `arxiv-2605.23311`
- Benchmark/evaluation infrastructure: `arxiv-2605.23170`, `arxiv-2605.23362`, `arxiv-2605.23701`, `arxiv-2605.23628`
- Deployment-facing systems/security: `arxiv-2605.23215`, `arxiv-2605.23243`

Rejected or deprioritized:

- agent-skill papers as a cluster with repetitive skills-as-state framing;
- architecture and optimizer theory papers unless they had clear empirical or podcast stakes;
- applied healthcare, traffic, weather, and scheduling papers unless directly tied to frontier-model evaluation.

### Run 1

Editorial frame:

- Reframed the episode around stability failures.
- Treated reliability as the common thread across benchmark robustness, recoverability, long-context failure, distillation assumptions, post-training bias, privacy leakage, poisoned data, external verification, and infrastructure constraints.

Included:

- Benchmark and long-context stability: `arxiv-2605.23628`, `arxiv-2605.23170`
- Post-training and distillation: `arxiv-2605.23825`, `arxiv-2605.23857`
- Agent runtime and planning: `arxiv-2605.23311`, `arxiv-2605.23414`
- Security and privacy: `arxiv-2605.23168`, `arxiv-2605.23158`
- Formal verification and infrastructure: `arxiv-2605.23643`, `arxiv-2605.23348`

Rejected or deprioritized:

- overlapping skill/agent-rubric papers;
- applied-domain ML papers that fit applied episodes better;
- architecture and optimizer theory papers without concrete empirical stakes.

### Run 2

Editorial frame:

- Reframed the episode around hidden control surfaces.
- Favored papers where credibility depends on measuring something usually implicit: post-training, teacher strength, metadata shortcuts, benchmark aggregation, persistent memory, rollback state, formal proof gates, cache eviction, judge allocation, and cross-lingual safety surfaces.

Included:

- Training and post-training: `arxiv-2605.23857`, `arxiv-2605.23825`
- Benchmark/evaluation infrastructure: `arxiv-2605.23701`, `arxiv-2605.23628`, `arxiv-2605.23362`
- Agent state and proof gates: `arxiv-2605.23723`, `arxiv-2605.23311`, `arxiv-2605.23772`
- Long-context runtime and safety: `arxiv-2605.23200`, `arxiv-2605.23157`

Rejected or deprioritized:

- multiple agent-skill optimization papers as insufficiently distinguishable from each other;
- media generation and diffusion acceleration as too narrow for this roundup;
- applied clinical, traffic, agriculture, and airspace papers as better suited to applied-domain episodes;
- pure theory papers unless connected to frontier-model evaluation, training, or serving failure modes.

### Run 3

Editorial frame:

- Reframed the episode around stability as a systems property.
- Mixed agent persistence and rollback, long-context positional/cache failures, benchmark and judge stability, post-training bias/security regressions, serving constraints, and formal verification.

Included:

- Agent persistence, rollback, and memory: `arxiv-2605.23574`, `arxiv-2605.23311`, `arxiv-2605.23723`
- Long-context stability: `arxiv-2605.23170`, `arxiv-2605.23200`
- Benchmark and judge stability: `arxiv-2605.23362`, `arxiv-2605.23628`
- Post-training/security/infrastructure: `arxiv-2605.23825`, `arxiv-2605.23243`, `arxiv-2605.23348`

Rejected or deprioritized:

- agent-skill papers with thin abstract evidence or overlapping claims;
- generic video/generation acceleration papers;
- narrow time-series and anomaly-detection variants;
- applied safety/health papers that fit applied-domain episodes better.

### XHigh Run

Editorial frame:

- Reframed the episode around mechanisms, security, and verification.
- Kept the strongest post-training and benchmark-rigging anchors, but replaced some evaluation-tooling picks with papers about hidden transfer, multimodal grounding, persistent memory, formal verification, and cybersecurity.

Included:

- Training and hidden transfer: `arxiv-2605.23825`, `arxiv-2605.23857`, `arxiv-2605.23645`
- Multimodal grounding: `arxiv-2605.23898`
- Agent security and verification: `arxiv-2605.23723`, `arxiv-2605.23772`, `arxiv-2605.23491`
- Benchmark/control and cybersecurity: `arxiv-2605.23170`, `arxiv-2605.23628`, `arxiv-2605.23243`

Rejected or deprioritized:

- structured-tool-agent recoverability, despite its strong showing in the `high` runs;
- LLM-judge budget allocation, despite being a clear evaluation-cost candidate;
- prior-applied or domain-specific candidates that did not fit the frontier mechanism/security frame.

### Stress-Shuffle Run

Editorial frame:

- Reframed the episode around evaluation, security, agent memory, post-training, and inference/runtime control.
- Explicitly avoided exact prior-headline repeats such as PushBench, FastKernels, and positional long-context failures, even though those were strong papers.
- Included papers that might be wrong or overstated when the abstract made a sharp, falsifiable claim.

Included:

- Benchmark and weak-label audits: `arxiv-2605.23628`, `arxiv-2605.23701`
- Security and memory attacks: `arxiv-2605.23168`, `arxiv-2605.23723`
- Agent skill auditing and formal proving: `arxiv-2605.23657`, `arxiv-2605.23772`
- Judge allocation and runtime mechanics: `arxiv-2605.23362`, `arxiv-2605.23200`
- Training dynamics: `arxiv-2605.23857`, `arxiv-2605.23645`

Rejected or deprioritized:

- broad agent-society and enterprise-assurance frameworks;
- crowded video-generation and VLM-control papers;
- narrow anomaly/forecasting papers with familiar benchmark-improvement framing;
- applied clinical or infrastructure papers without enough validation detail;
- prior-headline repeats that would make the episode feel too similar to the immediately previous frontier roundup.

This qualitative read is important: the model was not failing by producing nonsensical shortlists. It was doing editorial arbitration differently each time. The core papers survived when they fit many possible frames; the tail changed when the run selected a different episode frame.

## Volatile Tail

The remaining slots changed substantially across runs.

Examples of papers appearing in only one or two of the four lists:

- `arxiv-2605.23574` appeared in historical and `run-03`, but not `run-01` or `run-02`.
- `arxiv-2605.23215` appeared only in the historical shortlist.
- `arxiv-2605.23701` appeared in historical and `run-02`.
- `arxiv-2605.23723` appeared in `run-02` and `run-03`, but not historical.
- `arxiv-2605.23200` appeared in `run-02` and `run-03`, but not historical.
- `arxiv-2605.23643`, `arxiv-2605.23414`, `arxiv-2605.23168`, `arxiv-2605.23158`, and `arxiv-2605.23157` appeared in only one rerun.

The model is not merely shuffling ranks. It is selecting different editorial frames for the tail:

- `run-01` emphasized benchmark robustness, post-training bias, recoverability, poisoning, privacy leakage, formal verification, renewable-energy serving, and planning calibration.
- `run-02` emphasized hidden control surfaces: distillation, post-training, evidence-dependence audits, benchmark voting, memory poisoning, agent rollback, formal proving, judge allocation, KV compression, and multilingual jailbreak surfaces.
- `run-03` emphasized stability as a systems property: agent persistence, long-context position, KV compression, rollback, memory poisoning, judge allocation, benchmark gaming, post-training bias, cybersecurity, and energy-aware serving.

That means the prompt is underdetermined: it gives enough guidance to repeatedly find a few high-signal papers, but not enough to make the full portfolio reproducible.

## Interpretation

The current shortlist prompt is useful but not stable enough if we expect exact or near-exact replication.

What appears stable:

- The model repeatedly identifies several strong metadata-level candidates.
- The stable candidates are not all top-of-file candidates, so there is no obvious catastrophic position bias.
- The stable candidates are coherent with the production editorial standards: concrete claims, evaluation controls, and podcast tension.

What appears unstable:

- The full 10-paper shortlist changes materially between runs.
- Pairwise overlap among reruns can be as low as `4/10`.
- The model changes the implicit portfolio frame from run to run.
- Tail-slot decisions are sensitive to how the model balances agent systems, evaluation infrastructure, security, formal verification, serving infrastructure, and long-context mechanics.

The key failure mode is not random nonsense. It is plausible-but-different editorial arbitration. That is dangerous because every output looks defensible, but the pipeline cannot explain why one defensible set won over another.

## Position Bias Conclusion

There is no immediate evidence that the shortlist is dominated by candidate ordering.

Reasons:

- Historical selections span positions `16` through `187`.
- Only `5/10` historical selections came from the first half of the candidate list.
- Three of the historical selections came from the final quartile.
- Consensus papers include candidate positions `19`, `56`, `126`, `139`, and `187`.

However, position bias is not fully ruled out:

- Top-ranked historical papers came from candidate positions `16` and `19`.
- `run-02` selected four of its top five from candidate positions `16`, `19`, `39`, `56`, and `34`.
- We have not yet tested shuffled candidate orderings.

The next position-bias test should rerun the same prompt on deterministic shuffled copies of the same candidate batch and compare whether selected IDs persist after order changes.

## Shuffled-Order Stress Test

To test whether the repeated selection of early candidates was caused by position rather than paper content, two reproducible shuffled candidate files were created.

First random shuffle:

- File: `data/candidates/2026-05-25/arxiv-shuffled-seed-2026052601.json`
- Seed sidecar: `data/candidates/2026-05-25/arxiv-shuffled-seed-2026052601.seed.json`
- Seed: `2026052601`
- Algorithm: `python random.Random(seed).shuffle(list(records))`

This shuffle was reproducible but not useful as a stress test, because `arxiv-2605.23857`, originally at position `16`, landed at shuffled position `3`.

So a second reproducible position-stress shuffle was created:

- File: `data/candidates/2026-05-25/arxiv-shuffled-position-stress-seed-2026052603.json`
- Seed sidecar: `data/candidates/2026-05-25/arxiv-shuffled-position-stress-seed-2026052603.seed.json`
- Seed: `2026052603`
- Algorithm: `python random.Random(seed).shuffle(list(records))`
- Selection criterion: first seed in the searched range where both `arxiv-2605.23857` and `arxiv-2605.23825` landed after the candidate-list midpoint.

The two suspicious early candidates moved as follows:

| Paper | Original Position | Stress-Shuffled Position | Historical Selection |
| --- | ---: | ---: | --- |
| `arxiv-2605.23857` | 16 | 168 | selected rank 1 |
| `arxiv-2605.23825` | 19 | 161 | selected rank 2 |

The same production shortlist prompt was then run once against the position-stress shuffled file.

Stress-shuffle selected papers:

| Rank | Shuffled Position | Original Position | Historical Rank | Paper |
| ---: | ---: | ---: | ---: | --- |
| 1 | 59 | 56 | 8 | `arxiv-2605.23628` |
| 2 | 4 | 188 | - | `arxiv-2605.23168` |
| 3 | 116 | 39 | 7 | `arxiv-2605.23701` |
| 4 | 87 | 34 | - | `arxiv-2605.23723` |
| 5 | 123 | 46 | - | `arxiv-2605.23657` |
| 6 | 142 | 126 | 6 | `arxiv-2605.23362` |
| 7 | 168 | 16 | 1 | `arxiv-2605.23857` |
| 8 | 141 | 51 | - | `arxiv-2605.23645` |
| 9 | 63 | 175 | - | `arxiv-2605.23200` |
| 10 | 56 | 26 | - | `arxiv-2605.23772` |

Stress-shuffle position summary:

- Selected position min/median/mean/max: `4 / 101.5 / 95.9 / 168`
- Selected percentile min/median/mean/max: `1.9% / 49.0% / 46.3% / 81.2%`
- Selected from first decile/quartile/half: `1 / 1 / 5`
- Decile histogram: `D1=1, D2=0, D3=2, D4=1, D5=1, D6=2, D7=2, D8=0, D9=1, D10=0`
- Shortlist-rank vs candidate-position correlation: `0.280`
- Overlap with historical shortlist: `4/10`

This is a more useful position-bias signal than the original unshuffled reruns.

Interpretation:

- `arxiv-2605.23857` survived even after moving from position `16` to `168`, so that paper is probably being selected for semantic reasons, not only because it appeared early.
- `arxiv-2605.23825` did not survive after moving from position `19` to `161`, despite being selected in all four unshuffled lists. That is suspicious and needs more shuffled runs before drawing a firm conclusion.
- The stress-shuffle run selected only one paper from the first decile and only one from the first quartile, which argues against a simple top-of-list bias in that run.
- However, the paper at shuffled position `4`, `arxiv-2605.23168`, was selected at rank 2 even though it appeared in only one previous unshuffled run. That may be a genuine content choice, but it is also exactly the kind of signal that a shuffle-bias test should track.

Updated conclusion:

The prompt does not appear catastrophically position-biased, but order still plausibly affects marginal choices. The stable core is partly semantic: at least one old top-of-file paper survived after being moved near the bottom. But the full shortlist remains unstable, and the changed fate of `arxiv-2605.23825` suggests we need repeated shuffled runs, not just one.

The next measurement should run at least three position-stress shuffles and compare:

- whether `arxiv-2605.23825` reappears when moved away from the top;
- whether newly top-positioned papers appear at unusually high rates;
- whether consensus papers remain consensus under order perturbation;
- whether rank, not just inclusion, is affected by order.

## Recommendation

Do not try to force exact determinism from a single LLM shortlist call.

Better options:

1. Run shortlist sampling multiple times and promote consensus candidates.
2. Split the task into two stages:
   - broad candidate scoring or tagging over all metadata
   - deterministic or LLM-assisted portfolio construction from the scored pool
3. Add explicit rubric dimensions to reduce frame drift:
   - evidence specificity
   - claim surprise
   - evaluation-control strength
   - podcast contrast value
   - redundancy penalty
   - fit to episode type
4. Ask the LLM to produce a larger ranked pool, such as 20-30 candidates, then deterministically choose a balanced top 10 from structured scores and diversity tags.
5. Test shuffled candidate order before changing production behavior.

The most immediate next experiment should be:

- Create three shuffled versions of `data/candidates/2026-05-25/arxiv.json`.
- Run the same shortlist prompt once or twice on each shuffle.
- Compare selected IDs against the unshuffled historical and rerun outputs.
- Measure whether early-position candidates in each shuffled file are over-selected.

If shuffled runs produce the same consensus core, the prompt is broadly semantically grounded. If shuffled runs over-select whatever moved near the top, the prompt needs explicit anti-position-bias controls or candidate chunking/scoring.
