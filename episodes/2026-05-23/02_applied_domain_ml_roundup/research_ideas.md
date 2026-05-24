# Research Ideas

## Episode

- Episode ID: episode-2026-05-23-02-applied-domain-ml-roundup
- Title: Paper Radio - Applied-domain ML Roundup - 2026-05-23
- Episode type: applied_domain_ml_roundup

## Ideas

### 1. False-Action Calibration for Scientific Triage

- Seed papers: `arxiv-2605.20242`, `arxiv-2605.17334`, `arxiv-2605.15630`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can applied scientific ML systems be evaluated by the costly actions they trigger, rather than by intermediate proxy accuracy, and does this change which systems are considered reliable?
- Scenario: A cross-domain scientific triage board that decides among three expensive actions: fabricate a perovskite additive, send a battery cell to deeper diagnostics or derating, or rerun target-potential enhanced sampling instead of trusting reweighting.
- Why it is interesting: Many scientific ML systems are sold as accelerators, but the harm comes from the wrong expensive action: wasting fabrication slots, alarming on healthy assets, or skipping a simulation that would have found a new state. A decision-centered evaluation would make operational reliability visible in a way ordinary model metrics often hide.
- Serious version: Build a decision-centered evaluation framework for scientific triage models. Each model output would be mapped to an action, an uncertainty state, a false-action cost, and a delayed ground-truth observation. The framework would compare models using regret, avoidable expense, missed discoveries, false alarms, and deferred evidence quality rather than only benchmark scores, PCE gains, alarm lead time, or PMF error. The valuable version would produce reusable evaluation protocols for experimental labs, battery monitoring groups, and computational materials teams that need to decide when a cheap signal is actionable.
- Tractable first step: Create a small retrospective decision simulator from the three episode workflows. Define explicit action menus and cost matrices, then compare naive proxy-threshold policies against uncertainty-aware policies and human-review policies under plausible false-positive and false-negative costs.
- Citations:
  - `episodes/2026-05-23/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.20242.json`
  - `data/reviews/arxiv-2605.17334.json`
  - `data/reviews/arxiv-2605.15630.json`

### 2. The Expert Gate as an Attribution Machine

- Seed papers: `arxiv-2605.20242`, `arxiv-2605.17334`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: When a model recommendation passes through expert filtering, does the resulting workflow improve decisions or mainly launder responsibility for uncertain model outputs?
- Scenario: A lab or operations interface where an ML system produces ranked candidates or alarms, experts can accept, reject, rerank, or annotate them, and the final decision is logged with enough structure to reconstruct who changed what and why.
- Why it is interesting: Expert review is often invoked as a deployment safeguard, but it can obscure whether the model is genuinely useful. Better attribution would matter for lab management, safety governance, procurement of scientific AI tools, and deciding when automation should be trusted or restrained.
- Serious version: Study expert-in-the-loop triage as a socio-technical system rather than a vague safety layer. The project would design audit logs, attribution metrics, and counterfactual review protocols that distinguish model contribution, expert contribution, and workflow contribution. It would test whether expert gates reduce bad actions, improve calibration, or simply make failures harder to attribute because every final decision is a hybrid artifact.
- Tractable first step: Prototype an audit schema for ranked scientific recommendations: original model rank, expert action, stated rationale, feasibility constraint, final action, and later outcome. Apply it retrospectively to additive selection and battery alarm examples to show which causal claims become answerable.
- Citations:
  - `episodes/2026-05-23/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.20242.json`
  - `data/reviews/arxiv-2605.17334.json`

### 3. Alarm Rights for Battery Health Models

- Seed papers: `arxiv-2605.17334`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: What governance and interface rules are needed when early-warning models become operational defaults for physical assets with costly false alarms and costly misses?
- Scenario: A battery fleet-health dashboard where anomaly scores from telemetry are used to recommend inspection, derating, warranty review, second-life exclusion, or retirement for cells and packs.
- Why it is interesting: Early alarms can improve safety and reduce losses, but they can also create unnecessary maintenance, warranty disputes, and premature retirement of useful assets. The research value is in connecting model evidence to permissible operational action, not just improving detection metrics.
- Serious version: Develop a deployment governance model for early-warning ML in battery systems. The full project would combine alarm calibration, negative-control testing, human override design, audit logs, and policy thresholds for different action severities. It would ask which alarms are allowed to trigger automated derating, which require confirmatory diagnostics, and how model uncertainty should be communicated when the evidence is statistical dependency rather than physical causation.
- Tractable first step: Build a tabletop policy exercise around a small set of battery alarm traces. Give engineers several possible actions with different costs, then test how recommendations change when the interface shows lead time, false-alarm uncertainty, missing negative controls, and possible protocol confounds.
- Citations:
  - `episodes/2026-05-23/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.17334.json`

### 4. Support Warnings for Cheap Free Energies

- Seed papers: `arxiv-2605.15630`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can simulation workflows expose when a cheap reweighting result is outside its support before users treat a smooth plot as evidence?
- Scenario: A computational materials workbench that shows a reweighted PMF alongside overlap diagnostics, target-only state warnings, recommended resampling windows, and a rerun-or-trust decision.
- Why it is interesting: Scientific plots can create false confidence when they look smooth and precise. Support-aware interfaces would help computational scientists distinguish a useful approximation from a hidden failure mode where the target model prefers states the source trajectory never visited.
- Serious version: Design and evaluate support-aware simulation interfaces for MLIP workflows. Instead of only returning an approximate PMF, the system would make missing-support risk actionable: identify windows with poor overlap, propose targeted target-potential sampling, separate finite-sample uncertainty from systematic support risk, and require explicit justification before a user skips new enhanced sampling.
- Tractable first step: Create a mock workbench using existing PMF and reweighting-entropy outputs. Compare three display modes: PMF only, PMF plus entropy, and PMF plus concrete rerun recommendations. Evaluate whether users correctly identify when reweighting should not be trusted.
- Citations:
  - `episodes/2026-05-23/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.15630.json`

### 5. Mechanism Labels Without Mechanism Theater

- Seed papers: `arxiv-2605.20242`, `arxiv-2605.15630`
- Priority: secondary
- Project shape: focused_project
- Estimated effort: medium
- Research question: How should scientific recommendation systems communicate mechanistic stories when the story is useful for search but not yet proven as causal explanation?
- Scenario: A materials-discovery notebook where model-generated mechanisms for additives or transport barriers are displayed next to candidate rankings, experimental plans, and later characterization results.
- Why it is interesting: Mechanistic language is powerful in science because it guides action, but it can also overstate what a model has shown. Better explanation discipline would improve scientific authoring tools, lab decision support, and review standards for ML-assisted discovery.
- Serious version: Develop design patterns and evaluation criteria for mechanistic narration in scientific ML tools. The project would distinguish search hypotheses, causal claims, literature rationales, and post hoc explanations, then test whether different labels and evidence panels change user trust, experiment choice, and willingness to challenge the model.
- Tractable first step: Take a small set of additive and simulation recommendations and rewrite their explanations under four evidence labels: literature analogy, model-derived descriptor, experimentally supported mechanism, and unresolved hypothesis. Test whether scientists make different follow-up choices.
- Citations:
  - `episodes/2026-05-23/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.20242.json`
  - `data/reviews/arxiv-2605.15630.json`

## Local Provenance

- `episodes/2026-05-23/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.20242.json`
- `data/reviews/arxiv-2605.17334.json`
- `data/reviews/arxiv-2605.15630.json`
