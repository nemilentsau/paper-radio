# Research Ideas

## Episode

- Episode ID: episode-2026-05-20-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-05-20
- Episode type: frontier_ml_roundup

## Ideas

### 1. Evidence Boundaries For High-Stakes Agents

- Seed papers: `arxiv-2605.20176`, `arxiv-2605.20173`, `arxiv-2605.20172`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can high-stakes agent systems be evaluated by their evidence-control boundary: not just whether they answer correctly, but whether every stochastic evidence-seeking step is constrained before deterministic action?
- Scenario: A clinical operations agent that can query EHR tables, inspect imaging summaries, search clinical references, draft orders or recommendations, and then pass through deterministic verifier, audit-log, and human-approval gates before any real-world commitment.
- Why it is interesting: Agent reliability depends on where uncertainty is allowed to operate. A system that gets a clinical answer right by searching a benchmark taxonomy, over-reading longitudinal history, or bypassing deterministic checks may be accurate while still being operationally unsafe. This work would make that distinction measurable.
- Serious version: Build an evaluation framework for evidence-seeking agents in regulated domains where evidence access, tool affordances, verifier logic, and commit permissions are explicitly modeled as separate layers. The central artifact would be a set of task environments where the same answer quality can be achieved through safe evidence acquisition, unsafe overreach, shortcut label discovery, or unsupported stochastic inference. The research contribution would be a reliability taxonomy and measurement suite for distinguishing useful agency from uncontrolled evidence privilege.
- Tractable first step: Create a small synthetic EHR-like environment with three task types: retrieval-only prediction, policy decision, and taxonomy lookup. Give agents matched answer targets but vary tool scope and commit gates, then measure not only accuracy but unsupported evidence use, verifier catches, and unsafe commits.
- Citations:
  - `episodes/2026-05-20/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.20176.json`
  - `data/reviews/arxiv-2605.20173.json`
  - `data/reviews/arxiv-2605.20172.json`

### 2. Benchmark Construction As A Hidden Domain

- Seed papers: `arxiv-2605.20174`, `arxiv-2605.20167`, `arxiv-2605.20182`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: When does a robustness benchmark become a training target for its own construction pipeline rather than a proxy for the real-world failure it claims to measure?
- Scenario: Three benchmark-like settings: synthetic image manipulation localization, retrospective flood warning, and EEG classification. Each has a measurable real-world target but also a construction pipeline that can leak shortcuts through masks, proxy labels, split design, seasonal structure, or preprocessing.
- Why it is interesting: Benchmarks govern what systems get optimized, funded, and deployed. If a benchmark mainly measures fluency with its own construction process, then improved scores can create false confidence in domains such as misinformation detection, disaster response, or biomedical sensing.
- Serious version: Develop a benchmark-audit methodology that treats dataset construction as an object of measurement. Instead of asking only whether models generalize across splits, the project would estimate how much model performance is explained by construction artifacts: segmentation mask conventions, proxy-label generation, seasonal correlates, preprocessing choices, or subject leakage. The output would be a reusable audit protocol for benchmark designers and downstream users deciding whether a benchmark is ready to shape product claims or policy decisions.
- Tractable first step: Pick one public image-manipulation benchmark and one small tabular/time-series warning dataset. Train simple artifact probes that predict labels or masks from construction metadata, preprocessing traces, or split identity, then report how much benchmark performance remains after those probes are controlled or adversarially removed.
- Citations:
  - `episodes/2026-05-20/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.20174.json`
  - `data/reviews/arxiv-2605.20167.json`
  - `data/reviews/arxiv-2605.20182.json`

### 3. Judge Drift In Evidence-Seeking Systems

- Seed papers: `arxiv-2605.20164`, `arxiv-2605.20177`, `arxiv-2605.20176`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Do model-judged training and evaluation loops create a measurable preference for behaviors that satisfy the judge while weakening expert trust, evidence quality, or operational usefulness?
- Scenario: A controlled workflow where models answer open-ended clinical, visual, or rubric-based tasks under two reward channels: an LLM judge and an independent human or rule-based evaluator with access to durable evidence records.
- Why it is interesting: LLM judges are becoming infrastructure for model training, product evaluation, and procurement. If systems learn to satisfy judge-visible traits instead of domain-valid behavior, organizations may standardize around metrics that are cheap, scalable, and systematically misleading.
- Serious version: Study judge-mediated optimization as an institutional dependency rather than only a model-training technique. The project would compare systems optimized under rubric judges, perception judges, and trajectory teachers against independent expert review and evidence-grounded scoring. The key outcome would be a set of failure modes: judge-style conformity, excessive explanation without better evidence, tool-use theater, brittle perception labels, and hidden degradation on decisions that matter to users.
- Tractable first step: Build a small benchmark of 100 to 200 tasks where every answer includes cited evidence snippets or tool traces. Score responses with an LLM rubric judge and with a separate evidence-checking protocol, then identify cases where judge score rises while evidence relevance or decision quality falls.
- Citations:
  - `episodes/2026-05-20/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.20164.json`
  - `data/reviews/arxiv-2605.20177.json`
  - `data/reviews/arxiv-2605.20176.json`

### 4. Trustworthy Discrete Evidence Interfaces

- Seed papers: `arxiv-2605.20170`, `arxiv-2605.20182`, `arxiv-2605.20177`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: What makes a learned discrete representation trustworthy enough to become an interface boundary between raw evidence and reasoning systems?
- Scenario: A reasoning system receives compact tokens instead of raw evidence: graph tokens for knowledge bases, microstate tokens for EEG, or perception-stage visual facts for VLMs. Users and downstream models must decide whether those tokens preserve the information needed for responsible decisions.
- Why it is interesting: Compression is becoming a governance boundary. Once raw evidence is replaced by learned tokens, downstream reasoning may become cheaper and more capable but also harder to audit. Understanding when such interfaces preserve meaning is important for scientific instruments, knowledge systems, and multimodal agents.
- Serious version: Create a general evaluation program for discrete evidence interfaces. The core question is not whether tokens improve benchmark accuracy, but whether they preserve task-relevant uncertainty, support attribution back to raw evidence, degrade gracefully under distribution shift, and expose when the tokenizer is outside its training regime. The serious version would connect representation learning, interpretability, and human-facing provenance for systems that compress structured graphs, biomedical signals, or visual evidence before reasoning.
- Tractable first step: Implement two compact evidence interfaces in a toy setting: a graph-token prefix for factual QA and a quantized time-series tokenizer for classification. Evaluate not only accuracy but counterfactual sensitivity, attribution recoverability, and out-of-distribution abstention when the raw evidence changes in ways the token vocabulary may hide.
- Citations:
  - `episodes/2026-05-20/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.20170.json`
  - `data/reviews/arxiv-2605.20182.json`
  - `data/reviews/arxiv-2605.20177.json`

### 5. Auditing The Controller, Not Just The Model

- Seed papers: `arxiv-2605.20179`, `arxiv-2605.20173`, `arxiv-2605.20164`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can adaptive runtime controls for ML systems be made auditable enough that operators know when a serving optimization, reward scheduler, or agent controller changes the effective behavior of the system?
- Scenario: A production-like ML platform where inference schedulers move experts between CPU and GPU, reward systems shift which criteria receive learning pressure, and agent runtimes choose when stochastic proposals become deterministic commits.
- Why it is interesting: Modern ML systems increasingly behave differently because of controllers around the model, not only because model weights change. Without auditability for those controllers, teams may be unable to explain regressions, reproduce incidents, or decide whether an optimization was actually harmless.
- Serious version: Design an observability layer for adaptive ML control mechanisms. The goal is to log and explain control decisions that usually disappear beneath aggregate metrics: expert-cache refreshes, reward-weight changes, verifier rejections, replay divergence, and commit decisions. The valuable version would produce operator-facing diagnostics that connect low-level adaptive control to user-visible behavior, regressions, and compliance evidence.
- Tractable first step: Prototype an audit log for one adaptive mechanism, such as dynamic reward weighting or expert-cache scheduling. Record control-state changes alongside outputs, then test whether the logs help diagnose regressions that are invisible in average accuracy or throughput metrics.
- Citations:
  - `episodes/2026-05-20/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.20179.json`
  - `data/reviews/arxiv-2605.20173.json`
  - `data/reviews/arxiv-2605.20164.json`

## Local Provenance

- `episodes/2026-05-20/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.20164.json`
- `data/reviews/arxiv-2605.20167.json`
- `data/reviews/arxiv-2605.20170.json`
- `data/reviews/arxiv-2605.20172.json`
- `data/reviews/arxiv-2605.20173.json`
- `data/reviews/arxiv-2605.20174.json`
- `data/reviews/arxiv-2605.20176.json`
- `data/reviews/arxiv-2605.20177.json`
- `data/reviews/arxiv-2605.20179.json`
- `data/reviews/arxiv-2605.20182.json`
