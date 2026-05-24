# Research Ideas

## Episode

- Episode ID: episode-2026-05-21-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-05-21
- Episode type: frontier_ml_roundup

## Small Follow-Up Ideas

### 1. Authority Transitions in Structured AI Work

- Seed papers: `arxiv-2605.21470`, `arxiv-2605.21481`, `arxiv-2605.21482`
- Priority: primary
- Estimated effort: small
- Angle: Structured agents often become more dangerous exactly when they become more legible: a compiled plan, cited matrix, or AI review turns a probabilistic judgment into an object that downstream systems may execute, accept, or archive. The interesting unit is not model accuracy but the point where a structured artifact crosses into authority.
- Concrete follow-up: Collect 12 examples across web-agent actions, AI review summaries, and deep-research cells. For each, label the artifact's authority transition: suggestion, executable action, ranking signal, cited claim, final decision input, or archival record. Then identify which fields make reversal or human contestation possible.
- Why it is interesting: It gives researchers a compact vocabulary for studying when AI outputs stop being mere text and start acting as institutional objects. That matters for governance, interface design, and evaluation because the same factual error has different consequences depending on where it enters the workflow.
- Not just fixing the paper: This is not a request for better baselines or more robust experiments in any one system. It abstracts across three domains to study a shared socio-technical mechanism: how structured outputs acquire operational authority.
- Citations:
  - `episodes/2026-05-21/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.21470.json`
  - `data/reviews/arxiv-2605.21481.json`
  - `data/reviews/arxiv-2605.21482.json`

### 2. What Can the Structure Refuse?

- Seed papers: `arxiv-2605.21470`, `arxiv-2605.21482`, `arxiv-2605.21488`, `arxiv-2605.21489`
- Priority: primary
- Estimated effort: tiny
- Angle: Several papers use structure to reduce open-endedness, but the structures differ in what they can say no to. A precondition can reject an invalid web action, a provenance label can downgrade a research cell, a residual can warn about non-convergence, and a Monte Carlo variance estimate can say more sampling may not help. The bridge is 'refusal affordances' for technical structures.
- Concrete follow-up: Make a two-page taxonomy of refusal affordances in four systems: protocol pre/post checks, source provenance and calibration cells, residual convergence diagnostics, and variance-per-compute accounting. For each, list what failure it can detect, what it cannot detect, and what action it should trigger.
- Why it is interesting: Evaluation often asks whether structure improves performance. This asks a sharper systems question: whether structure creates a principled stopping rule. That is useful for designing agents, benchmarks, and scientific workflows where graceful non-action is more valuable than a confident wrong answer.
- Not just fixing the paper: It does not rerun ablations or add missing validators. It compares the epistemic role of different structural devices across domains and treats refusal as a design primitive.
- Citations:
  - `episodes/2026-05-21/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.21470.json`
  - `data/reviews/arxiv-2605.21482.json`
  - `data/reviews/arxiv-2605.21488.json`
  - `data/reviews/arxiv-2605.21489.json`

### 3. Entity Binding Before Reasoning

- Seed papers: `arxiv-2605.21479`, `arxiv-2605.21482`
- Priority: primary
- Estimated effort: small
- Angle: Benchmarks that claim knowledge or research competence often hide a first-stage entity-binding problem. WikiVQABench asks whether a visual entity connects to a fact; DeepWeb-Bench asks whether a metric cell connects to the right company, period, scope, and source. Both can fail before reasoning starts.
- Concrete follow-up: Take 20 WikiVQABench-style examples and 20 DeepWeb-Bench-style cells from public descriptions or local records. Create an 'entity-binding checklist' with fields for object/entity identity, temporal scope, source namespace, unit, and disambiguating context. Mark which failures would look like reasoning errors but are actually binding errors.
- Why it is interesting: It separates two capabilities that are often collapsed in evaluations: identifying the thing being asked about and reasoning over facts once the thing is fixed. That distinction matters for VQA, deep research, retrieval, and tool-using agents.
- Not just fixing the paper: This is not just adding no-image or human analyst baselines. It proposes a reusable diagnostic lens for benchmark items: identify whether the bottleneck is referent binding, evidence retrieval, derivation, or final reasoning.
- Citations:
  - `episodes/2026-05-21/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.21479.json`
  - `data/reviews/arxiv-2605.21482.json`

### 4. First Interface Dominance

- Seed papers: `arxiv-2605.21485`, `arxiv-2605.21486`, `arxiv-2605.21475`, `arxiv-2605.21482`, `arxiv-2605.21483`
- Priority: primary
- Estimated effort: tiny
- Angle: The muP embedding-LR result and EvoStruct's PLM-space antibody generator both point to a broader theme: the first representational interface can dominate the downstream system. In one case, token embeddings control training stability; in the other, protein-language space controls amino-acid vocabulary behavior.
- Concrete follow-up: Write a compact comparison table of five 'interface bottlenecks': text-token embeddings, amino-acid vocabularies, relational table roles, source-provenance labels, and line-of-sight encodings. For each, define what information is compressed at the interface and what downstream failure appears when the interface is mis-scaled or mis-specified.
- Why it is interesting: It offers a cross-domain way to reason about why apparently small engineering choices have outsized effects. Many ML systems fail not because the core architecture is weak, but because the first interface into the architecture distorts the problem.
- Not just fixing the paper: It does not ask for more embedding sweeps or antibody ablations. It generalizes the observation into a conceptual tool for inspecting where information first enters a model or evaluation system.
- Citations:
  - `episodes/2026-05-21/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.21485.json`
  - `data/reviews/arxiv-2605.21486.json`

### 5. Honest Diagnostics, False Comfort

- Seed papers: `arxiv-2605.21482`, `arxiv-2605.21488`, `arxiv-2605.21489`
- Priority: primary
- Estimated effort: tiny
- Angle: EqR's residual convergence, DeepWeb-Bench's cited derivations, and CARV's gradient-variance estimates all produce confidence-like signals that can be locally valid while globally misleading. The non-obvious question is how to classify 'honest but insufficient' diagnostics.
- Concrete follow-up: Create a small taxonomy with three columns: diagnostic signal, local truth it supports, and global conclusion it does not support. Fill it with at least nine cases from residuals, source citations, derivation strings, provenance labels, CLIP scores, FID, parameter-gradient variance, and calibration cells.
- Why it is interesting: It helps evaluation designers avoid over-reading their own measurements. A diagnostic can be real, useful, and still not answer the decision question users care about.
- Not just fixing the paper: This is not a request to replace the metrics or run downstream validation. It studies the logical boundary between what a diagnostic establishes and what people are tempted to infer from it.
- Citations:
  - `episodes/2026-05-21/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.21482.json`
  - `data/reviews/arxiv-2605.21488.json`
  - `data/reviews/arxiv-2605.21489.json`

## Backlog Ideas

### 1. Proxy-to-Assay Gap Map

- Seed papers: `arxiv-2605.21483`, `arxiv-2605.21485`
- Why deprioritized: The bridge from simulation metrics to kSZ inference or wet-lab antibody outcomes is highly interesting, but doing it properly needs domain datasets, expert assumptions, and likely more than a few days. A lightweight version risks becoming a shallow restatement of known validation gaps.
- Citations:
  - `data/reviews/arxiv-2605.21483.json`
  - `data/reviews/arxiv-2605.21485.json`

### 2. Compute Diagnostics Cookbook

- Seed papers: `arxiv-2605.21486`, `arxiv-2605.21489`
- Why deprioritized: A general guide for deciding whether transfer metrics, variance metrics, or downstream metrics should govern compute allocation would be useful, but it wants more cases than this episode provides. It is better treated as a longer cross-paper synthesis.
- Citations:
  - `data/reviews/arxiv-2605.21486.json`
  - `data/reviews/arxiv-2605.21489.json`

### 3. Authority Inflation From Structured Outputs

- Seed papers: `arxiv-2605.21481`, `arxiv-2605.21482`
- Why deprioritized: The topic matters: AI reviews and cited research matrices both make uncertain judgments look institutionally finished. But a solid study would need user experiments or archival decision traces, so it exceeds the one-to-three day scope.
- Citations:
  - `data/reviews/arxiv-2605.21481.json`
  - `data/reviews/arxiv-2605.21482.json`

## Local Provenance

- `episodes/2026-05-21/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.21470.json`
- `data/reviews/arxiv-2605.21475.json`
- `data/reviews/arxiv-2605.21479.json`
- `data/reviews/arxiv-2605.21481.json`
- `data/reviews/arxiv-2605.21482.json`
- `data/reviews/arxiv-2605.21483.json`
- `data/reviews/arxiv-2605.21485.json`
- `data/reviews/arxiv-2605.21486.json`
- `data/reviews/arxiv-2605.21488.json`
- `data/reviews/arxiv-2605.21489.json`
