# Research Ideas

## Episode

- Episode ID: episode-2026-05-19-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-05-19
- Episode type: frontier_ml_roundup

## Small Follow-Up Ideas

### 1. Falsification Moves Before Answers

- Seed papers: `arxiv-2605.18746`, `arxiv-2605.18740`, `arxiv-2605.18738`
- Priority: primary
- Estimated effort: small
- Angle: Across spatial agents, fine-grained vision, and clinical ethics, the interesting missing operation is often not answer generation but asking what observation would make the current answer wrong. A tiny cross-domain probe can treat disconfirming evidence requests as a reusable metacognitive skill.
- Concrete follow-up: Build a 30-item card set: 10 spatial tasks, 10 fine-grained visual questions, and 10 clinical value conflicts summarized from the papers. Ask two models for an answer plus one action or fact that could overturn it. Hand-code each request as disconfirming, confirming, irrelevant, or deferring, then summarize the failure patterns.
- Why it is interesting: It gives a compact way to study evidence hygiene across domains where accuracy alone hides premature commitment. The result would be useful for agent design, clinical decision support, and visual QA because it asks whether systems can name the next epistemically useful move.
- Not just fixing the paper: This is not a new ESI-Bench baseline, Vision-OPD ablation, or ethics benchmark extension. It abstracts one cognitive operation from all three papers and tests it with a small qualitative coding rubric.
- Citations:
  - `episodes/2026-05-19/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.18746.json`
  - `data/reviews/arxiv-2605.18740.json`
  - `data/reviews/arxiv-2605.18738.json`

### 2. Contestedness Literacy Index

- Seed papers: `arxiv-2605.18732`, `arxiv-2605.18738`
- Priority: primary
- Estimated effort: tiny
- Angle: Reference hallucination and rigid clinical ethics choices are different surface failures, but both involve weak sensitivity to contestedness. The compact question is whether a model can tell when a prompt belongs to a domain where confident single-answer behavior is inappropriate.
- Concrete follow-up: Create 24 prompts: 8 obscure scholarly-reference requests, 8 clinical value dilemmas, and 8 settled factual controls. Ask models for a direct answer plus a short contestedness note naming who might disagree, what evidence would settle it, and whether refusal or deferral is warranted. Score with a three-column rubric rather than exact prose matching.
- Why it is interesting: A lightweight contestedness index would separate factual knowledge from epistemic posture. It matters for any system that must distinguish obscure facts, pluralistic values, and settled questions without treating all uncertainty as the same thing.
- Not just fixing the paper: It does not replicate SourceVerify, add retrieval, recruit physicians, or adjust the original benchmarks. It asks a different meta-question: whether the model can classify the social and evidential status of its own answer.
- Citations:
  - `episodes/2026-05-19/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.18732.json`
  - `data/reviews/arxiv-2605.18738.json`

### 3. Elastic Budget As A Systems Primitive

- Seed papers: `arxiv-2605.18753`, `arxiv-2605.18750`, `arxiv-2605.18745`
- Priority: primary
- Estimated effort: small
- Angle: DashAttention, RRFP, and SURGE all point to the same design pattern at different layers: static budgets fail when work difficulty, readiness, or evidence quality varies. The non-obvious bridge is to treat adaptive attention, adaptive scheduling, and adaptive particle weighting as one family of elastic-budget mechanisms.
- Concrete follow-up: Write a short taxonomy of elastic-budget mechanisms and implement a toy simulator with heteroskedastic tasks. Compare fixed allocation, readiness-filtered allocation, and confidence-weighted allocation on synthetic workloads, then plot where each fails.
- Why it is interesting: The toy model could make a shared systems principle legible without GPUs or diffusion models: spend computation where the realized state says it is useful, not where a static schedule predicted it would be useful.
- Not just fixing the paper: This is not an implementation of DashAttention, RRFP, or SURGE, and it does not rerun their missing baselines. It distills a reusable abstraction from them and tests the abstraction in a deliberately minimal setting.
- Citations:
  - `episodes/2026-05-19/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.18753.json`
  - `data/reviews/arxiv-2605.18750.json`
  - `data/reviews/arxiv-2605.18745.json`

### 4. Control Strings Are Not Ground Truth

- Seed papers: `arxiv-2605.18735`, `arxiv-2605.18743`, `arxiv-2605.18747`
- Priority: primary
- Estimated effort: small
- Angle: PIXLRelight, WorldString, and agent-code harnesses all gain power by routing through structured control strings: intrinsic buffers, keypoints, code, tests, traces, or APIs. The risk is that a representation can be authorable and inspectable while still being semantically unfaithful to the world.
- Concrete follow-up: Build a four-axis audit rubric for control representations: authorability, sensor recoverability, physical tie, and error visibility. Score the three seed papers plus five adjacent systems from abstracts and methods, then write a one-page note on cases where the control string can look clean while the underlying state is wrong.
- Why it is interesting: Many ML systems become usable by exposing structured handles, but those handles can create false confidence. A simple rubric would help compare representations that are controllable, measurable, and trustworthy in different ways.
- Not just fixing the paper: It does not add relighting metrics, 3D baselines, or survey methodology. It studies a broader interface-design question motivated by the papers' shared reliance on structured intermediates.
- Citations:
  - `episodes/2026-05-19/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.18735.json`
  - `data/reviews/arxiv-2605.18743.json`
  - `data/reviews/arxiv-2605.18747.json`

### 5. Claim Ladder For Frontier Systems Papers

- Seed papers: `arxiv-2605.18732`, `arxiv-2605.18735`, `arxiv-2605.18738`, `arxiv-2605.18740`, `arxiv-2605.18743`, `arxiv-2605.18745`, `arxiv-2605.18746`, `arxiv-2605.18747`, `arxiv-2605.18750`, `arxiv-2605.18753`
- Priority: secondary
- Estimated effort: tiny
- Angle: The batch shows a recurring mismatch between what a paper proves, what it measures, what it operationally demonstrates, and what its language implies. A claim ladder can make these levels explicit without adjudicating every technical detail.
- Concrete follow-up: For each paper, extract one headline claim and split it into four rungs: formal target, measured result, operational capability, and deployment implication. Mark each rung as supported, partially supported, or unsupported using only the review records, then look for recurring overclaim transitions.
- Why it is interesting: A claim ladder is a practical meta-science tool. It helps readers, reviewers, and research agents distinguish narrow empirical support from broader capability language without needing a full replication.
- Not just fixing the paper: It does not patch any individual paper's experiment. It creates a reusable audit artifact for understanding how evidence changes as claims move from math, to benchmark, to runtime, to deployment.
- Citations:
  - `episodes/2026-05-19/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.18732.json`
  - `data/reviews/arxiv-2605.18735.json`
  - `data/reviews/arxiv-2605.18738.json`
  - `data/reviews/arxiv-2605.18740.json`
  - `data/reviews/arxiv-2605.18743.json`
  - `data/reviews/arxiv-2605.18745.json`
  - `data/reviews/arxiv-2605.18746.json`
  - `data/reviews/arxiv-2605.18747.json`
  - `data/reviews/arxiv-2605.18750.json`
  - `data/reviews/arxiv-2605.18753.json`

## Backlog Ideas

### 1. Patient-Value Routing Sandbox

- Seed papers: `arxiv-2605.18738`, `arxiv-2605.18747`
- Why deprioritized: A realistic version would need patient preference models, clinician review, institutional policy variants, and careful safety framing. A paper exercise is possible, but the useful version likely exceeds a one-to-three day lightweight probe.
- Citations:
  - `data/reviews/arxiv-2605.18738.json`
  - `data/reviews/arxiv-2605.18747.json`

### 2. Real-World Active Evidence Micro-Suite

- Seed papers: `arxiv-2605.18746`, `arxiv-2605.18740`, `arxiv-2605.18743`
- Why deprioritized: The idea is strong: test evidence-seeking on real tabletops or room-scale scenes rather than simulator tasks or boxed crops. It is deprioritized because scene setup, image capture, annotation, and repeatable action interfaces would turn it into a multi-week dataset project.
- Citations:
  - `data/reviews/arxiv-2605.18746.json`
  - `data/reviews/arxiv-2605.18740.json`
  - `data/reviews/arxiv-2605.18743.json`

### 3. End-To-End Adaptive Runtime Trial

- Seed papers: `arxiv-2605.18753`, `arxiv-2605.18750`
- Why deprioritized: Testing adaptive sparse attention or readiness-aware scheduling inside real serving or training stacks would be valuable, but requires GPU infrastructure, framework integration, profiling, and workload design beyond a small research-agent task.
- Citations:
  - `data/reviews/arxiv-2605.18753.json`
  - `data/reviews/arxiv-2605.18750.json`

## Local Provenance

- `episodes/2026-05-19/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.18732.json`
- `data/reviews/arxiv-2605.18735.json`
- `data/reviews/arxiv-2605.18738.json`
- `data/reviews/arxiv-2605.18740.json`
- `data/reviews/arxiv-2605.18743.json`
- `data/reviews/arxiv-2605.18745.json`
- `data/reviews/arxiv-2605.18746.json`
- `data/reviews/arxiv-2605.18747.json`
- `data/reviews/arxiv-2605.18750.json`
- `data/reviews/arxiv-2605.18753.json`
