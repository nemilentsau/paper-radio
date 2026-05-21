# Variance Reduction for Expectations with Diffusion Teachers

## Metadata
- Paper ID: arxiv-2605.21489
- Source: arxiv
- Source ID: 2605.21489
- Authors: Jesse Bettencourt, Xindi Wu, Matan Atzmon, James Lucas, Jonathan Lorraine
- Published: 2026-05-20T17:59:52Z
- Updated: 2026-05-20T17:59:52Z
- Categories: cs.LG, cs.AI, cs.CV, stat.CO, stat.ML
- Source signals: arxiv_recent
- Triage decision: queue_for_review
- Triage rationale: The paper looks technically substantive and concrete: it introduces a specific estimator framework and reports measured compute gains in applied diffusion-teacher pipelines. I would queue it for review rather than advance immediately because the abstract shows mixed outcome evidence, including a regime where variance drops but downstream quality does not improve.
- Research score estimate: 6.9
- Podcast score estimate: 6.1
- Local PDF path: data/papers/pdfs/arxiv-2605.21489.pdf
- Full text path: data/papers/fulltext/arxiv-2605.21489.txt
- Abstract URL: https://arxiv.org/abs/2605.21489
- PDF URL: https://arxiv.org/pdf/2605.21489

## Abstract
Pretrained diffusion models serve as frozen teachers feeding downstream pipelines such as text-to-3D, single-step distillation, and data attribution. The teacher gradients these pipelines consume are Monte Carlo (MC) expectations over noise levels and Gaussian noise samples; their estimator variance dominates compute cost because each draw requires expensive upstream work (rendering, simulation, encoding). We introduce CARV, a compute-aware variance-accounting framework that motivates a hierarchical MC estimator: amortize the expensive upstream computation over cheap diffusion-noise resamples, sharpened by timestep importance sampling and a stratified-inverse-CDF construction. In our text-to-3D distillation and attribution experiments, CARV delivers 2-3x effective compute multipliers (most from amortized reuse; ~25% additional from IS+stratification) without changing the objective; in single-step distillation, the same techniques cut gradient variance by an order of magnitude but do not improve downstream FID, marking the regime where MC variance is no longer the bottleneck.
