# Shortlist Stability: Cold-Reader Summary

## What We Tested

We tested whether the metadata shortlist prompt reliably chooses the same 10 papers from the same arXiv candidate batch.

The batch was the frontier ML candidate pull for `2026-05-25`:

- `207` candidate papers
- target output: `10` papers for full review
- model: `gpt-5.5`
- production reasoning effort: `high`

The historical shortlist was used as the reference. Then the same prompt was run three more times on the same unshuffled candidate list. After that, we created shuffled candidate files to test whether early papers were being selected because they appeared near the top of the JSON.

We also ran one extra pass on the original unshuffled JSON with reasoning effort raised from `high` to `xhigh`.

## Main Result

The prompt has a stable core, but the full 10-paper shortlist is not stable.

Overlap with the historical shortlist:

| Rerun | Same Papers as Historical |
| --- | ---: |
| Run 1 | `5/10` |
| Run 2 | `6/10` |
| Run 3 | `7/10` |

Overlap among the reruns was also only moderate:

| Pair | Same Papers |
| --- | ---: |
| Run 1 vs Run 2 | `4/10` |
| Run 1 vs Run 3 | `5/10` |
| Run 2 vs Run 3 | `6/10` |

This means a single shortlist run should not be treated as a reproducible ranking. The model repeatedly finds some strong candidates, but it changes the rest of the portfolio depending on the implicit editorial frame it settles on during that run.

## XHigh Run

The `xhigh` run did not make the shortlist deterministic.

It selected:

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

Overlap:

| Comparison | Same Papers |
| --- | ---: |
| XHigh vs Historical | `5/10` |
| XHigh vs High Run 1 | `4/10` |
| XHigh vs High Run 2 | `5/10` |
| XHigh vs High Run 3 | `5/10` |

So `xhigh` behaved like another plausible editorial rerun, not like a stabilizer. It kept the strongest recurring papers, but it still changed the tail.

## Stable Core

Three papers appeared in all four lists: the historical shortlist plus the three reruns.

| Paper | Why It Seems Stable |
| --- | --- |
| `arxiv-2605.23825` | Strong causal claim about geopolitical bias originating in post-training rather than pretraining data. |
| `arxiv-2605.23628` | Clear benchmark-rigging / leaderboard-robustness framing. |
| `arxiv-2605.23311` | Concrete systems problem around rollback and semantic recoverability for tool agents. |

Three more papers appeared in three of four lists:

| Paper | Why It Seems Relatively Stable |
| --- | --- |
| `arxiv-2605.23857` | Surprising distillation claim: strong teachers may not be needed. |
| `arxiv-2605.23362` | Concrete LLM-judge budget allocation problem. |
| `arxiv-2605.23170` | Clean long-context positional-failure benchmark critique. |

These six are the strongest metadata-level consensus candidates from this batch.

## Volatile Tail

The other slots changed a lot.

Different runs swapped in papers about:

- poisoned instruction-tuning data;
- agent memory auditing;
- formal/program verification;
- KV-cache compression;
- cybersecurity benchmarks;
- renewable-energy inference serving;
- agent planning calibration;
- multilingual jailbreak surfaces.

Most of those choices are defensible. That is the important point: the instability is not garbage output. It is plausible editorial drift.

The prompt gives the model enough freedom to choose among several reasonable portfolio frames. Once the frame changes, the tail of the shortlist changes.

## What Editorial Choice Did Each Run Make?

The most important qualitative finding is that each run made a different editorial decision about what the episode was "really" about.

### Historical Shortlist

The historical run chose an evaluation-controls episode.

It kept the prior frontier theme, but moved toward:

- post-training as a control surface;
- verifier-backed agent persistence;
- positional long-context failures;
- production kernel constraints;
- weak-label benchmark audits;
- LLM judge budget allocation;
- cybersecurity benchmark realism;
- semantic recoverability for tool agents.

It rejected clusters that felt too repetitive or less podcast-legible:

- agent-skill papers with similar skills-as-state framing;
- architecture and optimizer theory without clear empirical stakes;
- applied healthcare, weather, traffic, and scheduling papers that fit applied-domain episodes better.

### Run 1

Run 1 chose a stability-failures episode.

It emphasized:

- benchmark robustness;
- agent recoverability;
- long-context failure;
- distillation assumptions;
- post-training bias;
- privacy leakage;
- poisoned data;
- external verification;
- infrastructure/resource constraints.

This is why it added papers like `PoisonForge`, split-inference privacy leakage, Tamarin proof automation, renewable-energy inference routing, and planning calibration.

### Run 2

Run 2 chose a hidden-control-surfaces episode.

It emphasized:

- post-training versus pretraining;
- weak versus strong teachers;
- metadata predictability versus evidence use;
- benchmark voting rules;
- persistent agent memory;
- rollback state;
- proof gates;
- cache eviction;
- cross-lingual jailbreak surfaces.

This run added `MemAudit`, `Agentic Proving`, KV-cache compression, and multilingual jailbreaks.

### Run 3

Run 3 chose a systems-stability episode.

It emphasized:

- agent persistence;
- rollback and committed side effects;
- long-context positional/cache failures;
- benchmark and judge stability;
- post-training bias;
- cybersecurity readiness;
- serving infrastructure.

This run brought back `Push Your Agent`, long-context positional failures, KV compression, cybersecurity benchmarks, and renewable-energy inference routing.

### XHigh Run

The xhigh run chose a mechanism/security/verification episode.

It emphasized:

- geopolitical bias as a post-training effect;
- pretraining distillation;
- subliminal learning;
- VLM spatial grounding;
- persistent agent-memory poisoning;
- agentic program verification;
- self-generated code tests;
- long-context position failures;
- benchmark rigging;
- cybersecurity readiness.

It dropped some previously stable or semi-stable evaluation-tooling choices, especially structured-tool-agent recoverability and LLM-judge budget allocation. That is useful evidence: more reasoning did not remove editorial freedom. It just produced a more elaborate version of a different frame.

### Stress-Shuffle Run

The shuffled stress run chose an evaluation/security/runtime-control episode.

It explicitly avoided some strong prior-headline repeats, including PushBench, FastKernels, and positional long-context failures, because they made the new shortlist feel too much like the previous frontier episode.

It emphasized:

- benchmark rigging;
- weak-label evidence audits;
- poisoned instruction tuning;
- poisoned agent memory;
- open skill ecosystem auditing;
- LLM judge budget allocation;
- distillation;
- subliminal learning;
- KV-cache failure;
- agentic program verification.

This run is important because it shows the model can make an editorial decision to avoid repetition even when the repeated papers are strong. That is useful editorial behavior, but it also increases instability if the pipeline expects exact reproducibility.

The stable papers are papers that fit many frames. The unstable papers are not necessarily weak; they are papers whose inclusion depends on which episode frame the model chooses.

## Position Bias Check

The historical shortlist was not simply drawn from the top of the candidate file.

The 10 selected papers came from candidate positions:

`16, 19, 68, 187, 172, 126, 39, 56, 162, 139`

That means:

- only `2/10` were from the first decile;
- only `3/10` were from the first quartile;
- `5/10` came from the first half;
- several came from very late in the file.

So there is no obvious catastrophic top-of-list bias.

But two suspicious facts remained:

- the historical rank 1 paper was candidate position `16`;
- the historical rank 2 paper was candidate position `19`;
- both appeared very often in unshuffled reruns.

So we created a shuffled stress test.

## Shuffled Stress Test

We created a reproducible shuffle where the two suspicious early papers were moved far down the list:

| Paper | Original Position | Shuffled Position |
| --- | ---: | ---: |
| `arxiv-2605.23857` | `16` | `168` |
| `arxiv-2605.23825` | `19` | `161` |

Then we ran the same shortlist prompt once on the shuffled file.

Result:

- `arxiv-2605.23857` was still selected, despite moving to position `168`.
- `arxiv-2605.23825` was not selected after moving to position `161`.

The shuffled run selected papers from across the list:

- first decile: `1/10`
- first quartile: `1/10`
- first half: `5/10`

This weakens the “pure position bias” hypothesis, because the model did not simply over-select the top of the shuffled JSON. But it does not eliminate order effects, because one of the previously most stable papers disappeared after being moved late.

## Best Current Interpretation

The shortlist prompt is semantically useful but not reproducible enough.

It seems to do three things:

1. It identifies a real stable core of strong candidates.
2. It changes the remaining choices based on the editorial frame it chooses during the run.
3. It may have some order sensitivity for marginal candidates, but it is not blindly selecting from the top of the JSON.

The practical risk is that every output looks reasonable, but a different run can lead to a different episode.

That matters because downstream review work is expensive. If the shortlist is unstable, we may review different papers simply because one LLM pass framed the batch differently.

## Recommendation

Do not rely on one shortlist run as the final arbiter.

Better options:

1. Run the shortlist prompt multiple times and promote consensus papers.
2. Ask the model for a larger ranked pool, such as 20-30 papers, then use deterministic rules to choose a balanced 10.
3. Split the step into scoring first, portfolio selection second.
4. Add explicit rubric fields for:
   - evidence specificity;
   - claim surprise;
   - evaluation quality;
   - podcast value;
   - redundancy;
   - episode-type fit.
5. Run more shuffled-order tests before changing production behavior.

The most promising next experiment is to run several shuffled candidate orders and track whether:

- the same consensus papers keep appearing;
- newly top-positioned papers become over-selected;
- rank changes even when inclusion stays stable;
- marginal papers like `arxiv-2605.23825` depend on where they appear in the input.

## Bottom Line

The prompt is good enough to surface strong candidates, but not good enough to produce a stable final shortlist by itself.

Use it as a sampler or scorer, not as a single-pass decision-maker.
