# Research Ideas

## Episode

- Episode ID: episode-2026-07-10-02-applied-domain-ml-roundup
- Title: Applied-domain ML roundup for 2026-07-10
- Episode type: applied_domain_ml_roundup

## Ideas

### 1. Capability-Carrying Tools for Hybrid Agents

- Seed papers: `arxiv-2607.08010`, `arxiv-2607.08147`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can recurring agent behavior be compiled into versioned tools that carry machine-checkable preconditions, provenance requirements, permitted effects, postconditions, and rollback rules, leaving an open-ended model responsible only for routing novel cases or escalating them?
- Scenario: An operations agent handles repeated warehouse alarms and browser-based administrative workflows where schemas drift, external text may be adversarial, and actions include staffing changes, ticket updates, equipment shutdowns, or account modifications.
- Why it is interesting: Compiled tools make repeated agent behavior testable, while capability systems make actions governable. Combining them could produce agents that retain model-based flexibility at the workflow boundary without granting every model invocation the authority to improvise consequential actions.
- Serious version: Build a compiler that converts SOPs, execution traces, and expert corrections into an implementation, tests, and a capability manifest. At runtime, a deterministic monitor would verify data provenance, authorize effects, check postconditions, and select fallback or rollback behavior. Evaluate the resulting hybrid agent across multiple sites and interface types under benign drift, stale data, malicious content, and genuinely novel incidents, comparing it with free-form code generation, hand-written automation, and static allowlists on unsafe-action rates, task utility, latency, maintenance cost, and recovery time.
- Tractable first step: Implement contract-bearing versions of 6–10 consequential nodes from an existing operational SOP. Hold the acting model fixed and compare code-only tools with tools carrying explicit provenance and effect contracts under controlled schema drift, stale inputs, and injected untrusted text; measure unsafe actions, justified abstentions, task completion, and repair effort.
- Citations:
  - `episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.08010.json`
  - `episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.08147.json`

### 2. Instrument-Shift-Invariant Neural Reanalysis

- Seed papers: `arxiv-2607.07879`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can an observation-only atmospheric model disentangle latent physical state from changing sensor coverage and instrument bias well enough that reconstructed climate trends remain stable across observing-system transitions?
- Scenario: A multi-decadal archive mixes satellites, radiosondes, aircraft, and surface stations whose coverage, calibration, and availability change over time; researchers need six-hourly global fields and uncertainty estimates for climate and weather analyses.
- Why it is interesting: A fast reconstruction can become a scientific instrument whose artifacts propagate into trend estimates, event attribution, and downstream model training. Explicitly separating physical change from sensor-regime change would address a central obstacle to using learned reconstructions for climate science rather than only weather-state interpolation.
- Serious version: Develop a probabilistic neural reanalysis with explicit instrument metadata, learned observation-family bias variables, family-level masking, and counterfactual consistency objectives that require the inferred physical state to remain stable when sensor mixtures change. Produce ensembles separating state uncertainty from observing-system uncertainty, and validate them prospectively after the training period and retrospectively across major historical instrument transitions using withheld sensor families and independent physical diagnostics.
- Tractable first step: Choose two well-documented observing-system transitions and train a baseline observation-only model plus a bias-aware, family-masked variant on the surrounding periods. Perturb coverage and calibration synthetically, withhold an independent sensor family, and compare recovery of known anomalies and trends at matched spatial resolution.
- Citations:
  - `episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.07879.json`

### 3. Screen for Discovery Value, Not Proxy Stability

- Seed papers: `arxiv-2607.08518`
- Priority: secondary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Does selecting calculations by expected downstream discovery value per compute dollar outperform ranking candidates by a single stability surrogate?
- Scenario: A computational materials team must allocate a fixed budget across geometry checks, ML-potential relaxation, DFT phonons, thermodynamic analysis, and expert review for a chemically diverse pool of generated crystal structures.
- Why it is interesting: Scientific screening pipelines fail when optimizing an early surrogate concentrates resources on candidates that cannot pass later gates. A decision-aware objective could improve discovery throughput while revealing when another expensive label is valuable and when a candidate should be abandoned.
- Serious version: Formulate materials screening as a sequential multi-fidelity decision problem. The acquisition policy would combine calibrated uncertainty, calculation cost, chemical diversity, and the conditional probability of passing every remaining gate, updating after each result. Compare it prospectively with stability-score Top-K selection, uncertainty sampling, diversity heuristics, and the laboratory's incumbent workflow, ultimately measuring viable expert-vetted or synthesized candidates per unit cost rather than agreement with one computational label.
- Tractable first step: Construct an offline replay dataset with structures that have several downstream labels, then compare fixed Top-K ranking with simple expected-value, uncertainty-aware, and diversity-aware acquisition policies under realistic calculation budgets. Use the results to preregister a prospective DFT evaluation on a new generated pool.
- Citations:
  - `episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.08518.json`

### 4. Interfaces That Admit the Answer May Be Missing

- Seed papers: `arxiv-2607.08274`
- Priority: secondary
- Project shape: quick_probe
- Estimated effort: small
- Research question: In high-stakes ranked search, does displaying the estimated probability that the sought item lies outside the visible list—and occasionally auditing low-ranked candidates—reduce anchoring and improve decision calibration?
- Scenario: Crime-linkage analysts review a top-20 list of possible related offences. Some cases contain a true link below the cutoff, while others contain persuasive high-ranked false positives; the interface can signal incomplete coverage, expand the list, or surface a diversity-selected audit item.
- Why it is interesting: Ranked interfaces silently impose a closed-world assumption: users see a short list but rarely see how much probability mass or relevant evidence may lie outside it. Making omission risk actionable could improve human oversight in investigative search, intelligence analysis, retrieval-assisted diagnosis, and other consequential ranking workflows.
- Serious version: Create and validate a coverage estimator for ranked investigative search, then design an interface policy that chooses among abstention, list expansion, and low-rank auditing. Run a counterbalanced study against the conventional top-K display and the unaided workflow using held-out cases with realistic prevalence, measuring linkage recall, false-lead acceptance, review time, workload, confidence calibration, and how analysts recover when the model omits the correct answer.
- Tractable first step: Run a preregistered within-participant study with a small group of practicing or recently practicing investigators using deidentified archival cases. Hold rankings fixed while varying the coverage warning and audit mechanism, and include both below-cutoff true links and high-confidence false positives.
- Citations:
  - `episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.08274.json`

### 5. Factorial Assistants as Causal Instruments

- Seed papers: `arxiv-2607.08706`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can high-stakes assistants be built as modular randomized policies so that deployments identify which components—elicitation, summarization, directional advice, cautions, or uncertainty displays—change expert decisions and whether those changes are appropriate?
- Scenario: A patient uses a pre-visit assistant before a specialist consultation. The system can organize symptoms, summarize questions, present medication cautions, suggest tests, and communicate uncertainty, while physicians retain final authority.
- Why it is interesting: Human-facing assistants are usually deployed as bundles, making it impossible to tell whether behavior changes because information was organized, advice was directional, or uncertainty was framed differently. Treating assistant components as causal interventions would enable mechanism-aware product design and more precise governance of systems that influence professional judgment.
- Serious version: Develop a safety-constrained platform for factorial or micro-randomized assistant policies. Randomize independently governed content modules, log exposure and uptake, and obtain blinded clinical adjudication of changed decisions plus patient outcomes. Model heterogeneous effects, mediation, repeat-user interference, and interactions among modules, then use the estimates to choose policies that optimize appropriateness rather than utilization alone.
- Tractable first step: Conduct a preregistered four-arm pilot separating neutral symptom organization from medication cautions and test-oriented advice. Use administrative outcomes together with blinded adjudication of a stratified sample of changed and unchanged orders, establishing whether modular effects and appropriateness can be estimated in a real clinical workflow.
- Citations:
  - `episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.08706.json`

## Local Provenance

- `episodes/2026-07-10/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
- `episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.08706.json`
- `episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.08010.json`
- `episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.07879.json`
- `episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.08147.json`
- `episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.07844.json`
- `episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.08518.json`
- `episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.08274.json`
