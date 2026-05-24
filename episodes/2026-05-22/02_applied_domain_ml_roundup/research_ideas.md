# Research Ideas

## Episode

- Episode ID: episode-2026-05-22-02-applied-domain-ml-roundup
- Title: Applied-domain ML roundup for 2026-05-22
- Episode type: applied_domain_ml_roundup

## Ideas

### 1. Handoff Regret for Expensive Domain Actions

- Seed papers: `arxiv-2605.19014`, `arxiv-2605.19050`, `arxiv-2605.21820`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Do proxy metrics in applied ML predict the quality of the costly downstream action that the model is meant to trigger?
- Scenario: A decision harness where a model recommends one of three scarce next actions: run a production tax microsimulation, send a molecule to physical relaxation and expert chemistry review, or allocate live microscope time to a region of a sample.
- Why it is interesting: Many applied systems are useful only if they change what an institution, scientist, or engineer does next. A handoff-centered evaluation would make visible the gap between making a controllable intermediate artifact and improving the expensive action that follows.
- Serious version: Build a decision-first evaluation framework for before-handoff models. The framework would define handoff regret, action calibration, abstention value, budget sensitivity, and failure-cost weighting, then test whether conventional proxy metrics such as annual forecast loss, RDKit validity, or visual utility maps actually rank systems the same way as downstream decisions under realistic resource constraints.
- Tractable first step: Create a small open suite with cheap surrogates for three handoffs: a simulated tax-policy panel with reform-loss metrics, generated molecules passed through force-field relaxation and stability filters, and microscopy-map replay with hidden target regions. Measure how often proxy winners remain winners under handoff regret.
- Citations:
  - `episodes/2026-05-22/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.19014.json`
  - `data/reviews/arxiv-2605.19050.json`
  - `data/reviews/arxiv-2605.21820.json`

### 2. Future-State Debt in Public Forecasting

- Seed papers: `arxiv-2605.19014`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: When do rich administrative forecasters shift uncertainty from model error into hidden future-state assumptions that policy users cannot inspect?
- Scenario: A finance ministry uses a longitudinal earnings model inside a tax-benefit simulator to estimate distributional effects of a reform for cohorts whose future household structure, migration, employers, occupations, benefits, and macro years are not yet observed.
- Why it is interesting: Public forecasting systems can become institutionally persuasive while hiding the assumptions that make their long-horizon predictions possible. The research question matters for accountability because better retrospective accuracy may coexist with fragile or politically consequential future-state modeling.
- Serious version: Develop a governance and measurement framework for future-state debt in official predictive systems. The project would distinguish historically observed features from deployable future features, quantify policy-loss sensitivity to each assumed future-state generator, and propose rules for feature admissibility, scenario documentation, and subgroup uncertainty reporting in public models.
- Tractable first step: Build a synthetic administrative panel with earnings, household states, migration, occupations, and policy reforms. Compare a feature-rich historical predictor with a deployment-constrained predictor under structural breaks, then report how policy conclusions change when future covariates are generated inconsistently.
- Citations:
  - `episodes/2026-05-22/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.19014.json`

### 3. Preference Interfaces as Scientific Instruments

- Seed papers: `arxiv-2605.21820`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: When expert pairwise preferences become the control surface for an active scientific instrument, does the system discover phenomena or stabilize a learned version of expert-visible heuristics?
- Scenario: A semi-autonomous microscopy workflow where multiple experts compare candidate spectra or image patches, mark ties and confidence, and an active learner uses those judgments to decide which nanoscale regions to measure next.
- Why it is interesting: Preference interfaces do not merely collect labels; they shape what scientists attend to and what an automated instrument treats as valuable. This is a design and epistemology problem for self-driving labs, where the learned objective may become part of the evidence chain.
- Serious version: Run a human-in-the-loop study of preference-guided scientific instruments with blinding, multiple experts, repeated sessions, fatigue measurement, and live or high-fidelity replay acquisition budgets. The main outcomes would be discovery yield, inter-rater stability, consensus drift, missed rare structures, and whether utility maps are interpreted as physical evidence beyond what the preference protocol supports.
- Tractable first step: Use offline microscopy or scientific image maps with hidden labels and recruit several annotators with different expertise levels. Compare interface designs with ties, no ties, confidence weights, explanations, and different acquisition policies, then measure both target recovery and how expert agreement changes over rounds.
- Citations:
  - `episodes/2026-05-22/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.21820.json`

### 4. Validity Badges and False Confidence in Molecular Editors

- Seed papers: `arxiv-2605.19050`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Do cheap validity signals in scientific generation tools create false confidence that changes which candidates users spend expensive validation resources on?
- Scenario: A 3D molecular design editor proposes structures and displays staged badges such as parseable molecule, relaxed by force field, low strain, synthesizable, docking-compatible, and expert-approved while users choose a limited number of candidates to send downstream.
- Why it is interesting: Scientific generators increasingly become interactive products, not just model papers. The interface can launder a weak syntactic check into a strong-seeming scientific signal, affecting compute budgets, expert attention, and downstream experimental queues.
- Serious version: Build and evaluate validation displays for generative scientific tools. The project would combine molecular generators, conventional cheminformatics, force-field relaxation, synthetic-accessibility checks, and user studies with chemists or chemistry-trained evaluators to test whether different UI defaults reduce wasted downstream compute and overconfident candidate selection.
- Tractable first step: Assemble a panel of generated and conventional conformer candidates with deliberately mixed RDKit validity, force-field stability, strain, novelty, and synthesizability. Run a blinded selection task comparing plain validity labels against staged validation badges and uncertainty warnings.
- Citations:
  - `episodes/2026-05-22/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.19050.json`

### 5. Handoff Manifests for Applied ML Components

- Seed papers: `arxiv-2605.19014`, `arxiv-2605.19050`, `arxiv-2605.21820`
- Priority: secondary
- Project shape: quick_probe
- Estimated effort: small
- Research question: Can a structured handoff manifest make the unvalidated dependencies of applied ML components visible before they become operational dependencies?
- Scenario: An ML component is proposed for a production workflow: a policy forecaster feeding a tax simulator, a geometry generator feeding a chemistry validation queue, or a preference learner feeding a microscope scheduler.
- Why it is interesting: Model cards often describe a model, while deployment failures often happen at the boundary between a model and a costly workflow. A handoff manifest would focus review on the operational contract: what the model asks humans or institutions to do, and what remains unproven before that action is taken.
- Serious version: Design a machine-readable and human-reviewable handoff manifest for applied ML systems. It would specify the downstream action, user role, unavailable future variables, required validators, acceptable proxy metrics, uncertainty contract, human override points, resource costs, and evidence needed before deployment. The manifest could become a review gate for labs, agencies, or product teams adopting domain ML.
- Tractable first step: Draft a minimal JSON schema and fill it for three contrasting systems: policy forecasting, molecular generation, and active microscopy. Ask domain reviewers to identify missing dependencies from the manifest alone, then revise the fields that fail to expose consequential assumptions.
- Citations:
  - `episodes/2026-05-22/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.19014.json`
  - `data/reviews/arxiv-2605.19050.json`
  - `data/reviews/arxiv-2605.21820.json`

## Local Provenance

- `episodes/2026-05-22/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.19014.json`
- `data/reviews/arxiv-2605.19050.json`
- `data/reviews/arxiv-2605.21820.json`
