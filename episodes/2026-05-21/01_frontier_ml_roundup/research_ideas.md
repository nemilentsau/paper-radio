# Research Ideas

## Episode

- Episode ID: episode-2026-05-21-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-05-21
- Episode type: frontier_ml_roundup

## Ideas

### 1. Authority Transitions in Structured AI Work

- Seed papers: `arxiv-2605.21470`, `arxiv-2605.21481`, `arxiv-2605.21482`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: When AI systems convert uncertain model outputs into structured artifacts such as executable plans, cited matrices, or review scores, which interface and governance controls prevent those artifacts from acquiring more authority than their evidence supports?
- Scenario: An operations team uses compiled web-agent plans for email, checkout, and repository actions; an analyst receives a sourced 8x8 research matrix; and a program chair sees AI review scores inside a publishing workflow. In each setting, the structured output can become a command, ranking signal, archival claim, or decision input.
- Why it is interesting: AI risk often appears at the moment an output stops being text and becomes an institutional object. Studying that transition matters for interface design, auditability, compliance, and organizational decision-making because the same factual error has different consequences depending on whether it is merely suggested, cited, executed, or archived.
- Serious version: Develop a theory and empirical protocol for authority transitions in AI-mediated work. The project would classify artifact states such as draft, recommendation, executable action, cited conclusion, ranking signal, and final decision support; instrument real or realistic workflows to see when users stop contesting the artifact; and test controls such as provenance friction, reversible staging, explicit uncertainty budgets, escalation rules, and delayed execution for side-effecting actions.
- Tractable first step: Build a codebook from 20 concrete artifacts across web-agent actions, AI reviews, and deep-research cells. Label what decision each artifact enables, what fields make it look authoritative, what evidence is missing, and what reversal or contestation path exists. Use the codebook to design a small vignette study before moving to live workflow instrumentation.
- Citations:
  - `episodes/2026-05-21/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.21470.json`
  - `data/reviews/arxiv-2605.21481.json`
  - `data/reviews/arxiv-2605.21482.json`

### 2. What Can the Structure Refuse?

- Seed papers: `arxiv-2605.21470`, `arxiv-2605.21482`, `arxiv-2605.21488`, `arxiv-2605.21489`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Which kinds of technical structure create actionable refusal or pause signals, and which only make failures look more organized?
- Scenario: Compare four structured systems: a web-agent plan with preconditions and postconditions, a research benchmark cell with provenance and calibration labels, an iterative reasoner with residual convergence, and a diffusion-teacher estimator with variance-per-compute measurements.
- Why it is interesting: Many evaluations ask whether structure improves accuracy. In deployment, a more important question is whether structure creates a principled reason not to act. Refusal affordances are central to safe automation, benchmark design, scientific inference, and compute allocation because graceful non-action can be more valuable than a faster wrong answer.
- Serious version: Create a cross-domain evaluation framework for refusal affordances. For each structural device, define the failure classes it can detect, the false comfort it can induce, the appropriate response policy, and the cost of abstention. Then test the framework in small but realistic tasks where failures are injected deliberately: stale web UI contracts, conflicting sources, wrong attractor convergence, and variance reductions that do not improve downstream quality.
- Tractable first step: Write a two-page taxonomy with examples from the four systems. For each example, record the local signal, the failure it can catch, the failure it cannot catch, and the operational response it should trigger: continue, ask for evidence, retry, escalate, abstain, or block execution.
- Citations:
  - `episodes/2026-05-21/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.21470.json`
  - `data/reviews/arxiv-2605.21482.json`
  - `data/reviews/arxiv-2605.21488.json`
  - `data/reviews/arxiv-2605.21489.json`

### 3. Entity Binding Before Reasoning

- Seed papers: `arxiv-2605.21479`, `arxiv-2605.21482`, `arxiv-2605.21475`, `arxiv-2605.21485`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: How often do apparent reasoning failures in multimodal, research-agent, relational, and scientific-design systems begin as failures to bind the right entity, scope, table role, or target interface?
- Scenario: A VQA model must bind an image to the correct Wikipedia entity before answering a fact question; a research agent must bind a company, period, unit, source, and denominator before filling a matrix cell; a relational model must bind tables to node-like or edge-like roles; and an antibody generator must bind an antigen and epitope to the intended CDR design problem.
- Why it is interesting: Evaluation often collapses referent selection and reasoning into a single score. Separating them matters because the remedy for a binding failure is usually not a larger model or more chain-of-thought, but better entity resolution, schema specification, scope control, or user clarification.
- Serious version: Build an entity-binding diagnostic layer for AI evaluations. The layer would decompose tasks into referent identity, temporal scope, schema role, unit, source namespace, and target-condition binding before scoring reasoning. Across domains, it would distinguish mistakes caused by bad referent setup from mistakes caused by derivation, model inference, or generation quality, making evaluation reports more useful for system design.
- Tractable first step: Create a 40-item diagnostic set from public examples and local review descriptions: 10 visual-knowledge questions, 10 deep-research cells, 10 relational-schema cases, and 10 antigen or epitope conditioning cases. Annotate the binding contract for each item and mark which plausible errors would be misdiagnosed as reasoning failures.
- Citations:
  - `episodes/2026-05-21/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.21475.json`
  - `data/reviews/arxiv-2605.21479.json`
  - `data/reviews/arxiv-2605.21482.json`
  - `data/reviews/arxiv-2605.21485.json`

### 4. First Interface Dominance

- Seed papers: `arxiv-2605.21486`, `arxiv-2605.21485`, `arxiv-2605.21483`, `arxiv-2605.21475`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Do first-interface choices, such as embedding learning rates, protein-language vocabulary space, line-of-sight encodings, and relational table-role gates, dominate downstream reliability more than later architectural sophistication?
- Scenario: A language-model training run depends on how token embeddings are updated; an antibody design model depends on the space where amino-acid choices are represented; a cosmology model depends on how the observational line of sight enters the network; and a relational predictor depends on whether tables enter as entities, relations, or mixed roles.
- Why it is interesting: ML systems often fail at the boundary where a real domain is first translated into model coordinates. A theory of interface bottlenecks would help engineers decide where to spend attention before adding larger models, deeper architectures, or more expensive training.
- Serious version: Run a comparative program on interface bottlenecks across several ML domains. For each system, define the first interface where raw domain structure is converted into learnable representation, then perturb that interface while holding the downstream model roughly fixed. The goal is not a universal law, but an engineering discipline for identifying when a small front-door convention controls stability, calibration, diversity, or physical validity.
- Tractable first step: Produce a structured audit table for five interfaces: token embeddings, amino-acid vocabulary heads, line-of-sight encodings, relational table roles, and provenance labels. For each, specify what information is compressed, what failure appears when the interface is wrong, and what minimal intervention would test whether the interface is the bottleneck.
- Citations:
  - `episodes/2026-05-21/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.21475.json`
  - `data/reviews/arxiv-2605.21483.json`
  - `data/reviews/arxiv-2605.21485.json`
  - `data/reviews/arxiv-2605.21486.json`

### 5. Honest Diagnostics, False Comfort

- Seed papers: `arxiv-2605.21486`, `arxiv-2605.21488`, `arxiv-2605.21489`, `arxiv-2605.21483`
- Priority: secondary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Under what conditions do local compute and convergence diagnostics remain honest measurements while still failing to predict the user-facing decision outcome?
- Scenario: An LLM engineer trusts a width-transfer metric, a neural solver selects the lowest-residual trajectory, a diffusion researcher optimizes gradient variance per unit compute, and a cosmologist treats simulated line-of-sight velocity correlation as a proxy for downstream kSZ inference quality.
- Why it is interesting: Good diagnostics are essential, but they are often over-read. Distinguishing local measurement validity from decision validity would improve model evaluation, scientific-ML pipelines, and compute budgeting by making clear when a metric supports action and when it only supports further investigation.
- Serious version: Develop a decision-theoretic map from diagnostic signals to deployment claims. The project would classify each diagnostic by its local truth, its assumed causal bridge to the real objective, and the conditions under which that bridge breaks. Empirically, it would use small simulations and literature case studies to show how improving a diagnostic can leave the downstream decision unchanged or worse.
- Tractable first step: Build a matrix of 12 diagnostics from the episode material. For each, write three fields: what the diagnostic genuinely measures, what users are tempted to infer, and what extra evidence is needed before making that inference. Add one simple toy simulation where variance reduction improves an estimator metric but not final selection quality because another variance source dominates.
- Citations:
  - `episodes/2026-05-21/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.21483.json`
  - `data/reviews/arxiv-2605.21486.json`
  - `data/reviews/arxiv-2605.21488.json`
  - `data/reviews/arxiv-2605.21489.json`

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
