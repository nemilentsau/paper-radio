# Research Ideas

## Episode

- Episode ID: episode-2026-05-23-02-applied-domain-ml-roundup
- Title: Paper Radio - Applied-domain ML Roundup - 2026-05-23
- Episode type: applied_domain_ml_roundup

## Ideas

### 1. Mechanism Descriptors With Physical Ground Truth

- Seed papers: `arxiv-2605.20242`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can literature-derived mechanistic descriptors become useful scientific variables only when calibrated against downstream characterization measurements, rather than evaluated by agreement with textual mechanism claims?
- Scenario: A perovskite-additive recommender emits mechanism scores and uncertainty for binding, passivation, hydrophobicity, ion effects, and electronic modulation; the lab compares those scores to FTIR shifts, SCLC trap density, grain morphology, stability, and PCE change.
- Why it is interesting: LLMs can produce plausible mechanistic language, but discovery systems need variables that predict observable physical changes. This turns mechanistic narration into an empirical measurement problem and helps separate useful scientific priors from persuasive explanations.
- Serious version: Build a cross-material mechanism-to-observable benchmark where LLM, expert, and chemical descriptors are scored by their ability to predict blinded characterization outcomes and select experiments that identify mechanism classes, not just high performers. Include uncertainty calibration and descriptor abstention when literature support is thin.
- Tractable first step: Curate a small perovskite additive table with molecule, claimed mechanism, characterization readouts, and device delta from public papers and LEAP-style records; test whether LLM mechanism scores predict observable signatures better than simple literature-rule and molecular-feature descriptors.
- Citations:
  - `episodes/2026-05-23/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.20242.json`

### 2. Commissioning Perturbations For Battery Alarms

- Seed papers: `arxiv-2605.17334`
- Priority: primary
- Project shape: quick_probe
- Estimated effort: small
- Research question: Would small, planned perturbations during battery commissioning make degradation alarms more identifiable by creating negative controls for SOC, protocol, temperature, and sensor artifacts?
- Scenario: A cell-test lab or BMS commissioning sequence includes a few controlled current, rest, and temperature micro-protocols before normal cycling; anomaly detectors must ignore those nuisance signatures while remaining sensitive to real degradation.
- Why it is interesting: Most health monitors treat early telemetry as passive data. Designed perturbations turn commissioning into an identification experiment, which could reduce false alarms and make information-flow features more physically interpretable.
- Serious version: Develop an experimental-design layer for BMS commissioning that chooses low-cost perturbation cycles, learns invariant health features, and produces calibrated alarm thresholds under protocol shifts. Evaluate on lab cells with healthy, mildly aging, and known-failure populations.
- Tractable first step: Use public cycling datasets to synthesize or isolate protocol, temperature, and SOC shifts as negative-control alarm tasks; compare TE/PCMCI-style features, raw telemetry features, and simple residualized features on degradation-versus-nuisance separation.
- Citations:
  - `episodes/2026-05-23/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.17334.json`

### 3. Reweighting Entropy As An Active Simulation Scheduler

- Seed papers: `arxiv-2605.15630`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can phase-space overlap diagnostics decide which target-MLIP umbrella windows need fresh simulation, yielding a hybrid PMF that is cheaper than full reruns and safer than all-source reweighting?
- Scenario: A computational chemist has a source MLIP trajectory for Li+ transport in a solvated zeolite and target energy evaluations from several universal MLIPs; a scheduler marks only low-overlap windows or target-sensitive regions for target umbrella sampling.
- Why it is interesting: The real computational decision is not trust or rerun everything. A scheduler that spends target simulations only where reweighting is unsupported would turn overlap failure into an actionable compute-allocation policy.
- Serious version: Build an active enhanced-sampling controller using local reweighting entropy, energy-gap moments, CV location, and uncertainty propagation to trigger target sampling. Validate across source-target MLIP pairs, materials, temperatures, and cases with target-only basins, with PMF error and compute cost as joint objectives.
- Tractable first step: On the Li-zeolite case, hold out the full MACE-MATPES PMF, simulate a policy that selects a small number of target windows from source-frame diagnostics, and compare hybrid PMF error against uniform short target reruns and pure energy-only reweighting.
- Citations:
  - `episodes/2026-05-23/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.15630.json`

### 4. Counterfactual Provenance For Adaptive Scientific ML

- Seed papers: `arxiv-2605.20242`, `arxiv-2605.17334`, `arxiv-2605.15630`
- Priority: secondary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: How can adaptive scientific ML systems record enough decision provenance to estimate what the model, expert gate, prompt revision, threshold choice, and analysis choices actually contributed?
- Scenario: A materials-discovery, battery-monitoring, or computational-chemistry pipeline logs frozen candidate pools, model versions, expert reasons, rejected alternatives, threshold changes, prompt updates, and estimator choices before each expensive experiment, alarm, or simulation decision.
- Why it is interesting: Many scientific ML workflows are coadaptive: humans change filters, prompts, weights, or estimators after seeing intermediate outcomes. Without provenance design, success can be real but uncreditable, and later users cannot tell whether to trust the model, the expert workflow, or dataset-specific tuning.
- Serious version: Create a provenance and counterfactual logging standard plus causal analysis tools for human-in-the-loop scientific ML. The system would define prospective decision points, log admissible alternatives, randomize small slates where acceptable, and estimate component value under adaptive policies.
- Tractable first step: Reconstruct decision graphs for the three episode workflows from public records: candidate ranking and expert filters for LEAP, detector and fusion choices for CausalHealth, and estimator/window choices for MLIP reweighting. Identify the minimum fields that would have made component attribution estimable.
- Citations:
  - `episodes/2026-05-23/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.20242.json`
  - `data/reviews/arxiv-2605.17334.json`
  - `data/reviews/arxiv-2605.15630.json`

## Local Provenance

- `episodes/2026-05-23/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.20242.json`
- `data/reviews/arxiv-2605.17334.json`
- `data/reviews/arxiv-2605.15630.json`
