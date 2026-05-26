---
id: hidden-work-accounting
type: red-flag
tags: ["hidden-work-accounting", "agent-evaluation", "proxy-workflow-validation"]
aliases: ["offstage compute accounting", "hidden state is the claim", "under-counted machinery", "compute and state accounting"]
evidence: ["episode-2026-05-26-01-frontier-ml-roundup"]
updated_at: 2026-05-26
---

## Reusable Framing

When a frontier-ML paper improves a headline metric by moving work into a less visible place, the hidden work becomes part of the claim. Future reviews should identify where the real capability moved: structured simulator state, frozen reference models, replay distributions, recurrent passes, shared-loop layers, posterior/decision solvers, label schemas, quantization metadata, or hardware datapaths. The recurring red flag is not that these mechanisms exist. Many are legitimate contributions. The warning appears when the accounting unit used in the paper is easier than the unit that matters for deployment.

## Current Evidence

Episode-2026-05-26-01-frontier-ml-roundup makes this pattern unusually explicit across unrelated papers. MOBILEGYM is strong because structured JSON state enables reset, forked rollout, deterministic judging, side-effect checks, and shaped rewards; its limitation is that real apps add backend dynamics, account state, popups, latency, policy gates, and irreversible operations. The replay paper treats retention as old-distribution output drift and tests KL replay, but deployment retention also includes rare safety, instruction-following, calibration, and long-context behavior. LoopMDM reports matched-training-FLOP gains from looped shared layers, while practical importance depends on wall-clock, sampler, latency, and scale. The recurrent sleep paper preserves wake-time single-pass prediction by spending offline recurrent compute before cache eviction, so token budget is not the same as compute budget. ORPQuant shows an interesting low-critical-path datapath, but a synthesized arithmetic block is not a full accelerator. GoBOED and code-review labeling add adjacent versions: decision value and parseable labels are useful hidden structures, yet synthetic simulator congruence and tiny offline benchmarks do not prove workflow readiness.

## Prior Framing And Future Use

Prior memory already tracked proxy-workflow validation: benchmarks, judges, simulators, and intermediate metrics must not impersonate consequential domain decisions. This card separates a more systems-oriented question: what cost, state, baseline, or infrastructure was moved outside the visible metric? Future Paper Radio reviews should ask for matched wall-clock and latency accounting, end-to-end system measurements, ablations that remove hidden state or scaffolding, distribution-shift tests, real workload transfer, and baseline parity across token, FLOP, parameter, data, simulator, and hardware assumptions.

## Changelog
Created from episode-2026-05-26-01-frontier-ml-roundup to preserve the reusable red flag that hidden compute, state, infrastructure, and accounting units are often the real claim behind frontier-ML metric gains.
