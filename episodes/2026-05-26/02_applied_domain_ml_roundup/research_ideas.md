# Research Ideas

## Episode

- Episode ID: episode-2026-05-26-02-applied-domain-ml-roundup
- Title: Applied-domain ML roundup for 2026-05-26
- Episode type: applied_domain_ml_roundup

## Ideas

### 1. Disagreement-Preserving LLM Judges

- Seed papers: `arxiv-2605.25652`, `arxiv-2605.26074`, `arxiv-2605.25836`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can models be trained to preserve legitimate domain disagreement as a first-class output, rather than collapsing to the most common or most fluent interpretation?
- Scenario: A structured evaluator for Thai bar-style legal essays, CTI ATT&CK mappings, and prediction-market comments that returns not one label but a small disagreement object: competing interpretations, evidence spans or behavioral records for each, estimated constituency, and an adjudication trigger.
- Why it is interesting: Many real evaluation domains are not noisy versions of a single truth. They contain doctrinal, evidentiary, or strategic ambiguity that institutions must preserve before resolving. A model that can represent the dispute structure would be more useful for grading, intelligence analysis, market research, and peer review than one that merely maximizes inter-rater agreement.
- Serious version: Build a disagreement-preserving evaluation framework for applied LLM judgments. The system would separate object-level extraction from interpretation: legal answer facts versus rubric interpretation, CTI behavior spans versus ATT&CK technique choice, market comment text versus stake and later action. It would learn when to output a single answer, when to represent multiple plausible readings, and when to require human adjudication. Success would be measured not by agreement with a majority label alone, but by whether minority expert readings, ambiguous evidence, and later revealed behavior are preserved in the model's uncertainty object.
- Tractable first step: Use the Thai bar-exam contested cells as the initial case. Prompt or fine-tune models to produce two rubric interpretations plus evidence for each, then compare whether expert graders judge the disagreement object as more useful than a single score or majority-vote LLM panel.
- Citations:
  - `episodes/2026-05-26/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.25652.json`
  - `data/reviews/arxiv-2605.26074.json`
  - `data/reviews/arxiv-2605.25836.json`

### 2. Anti-Synchronization Interfaces for AI Assistance

- Seed papers: `arxiv-2605.25878`, `arxiv-2605.25856`, `arxiv-2605.25868`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: How should AI assistance be timed and disclosed so that humans benefit from model output without becoming synchronized around the model's wrong answer?
- Scenario: A decision-support interface laboratory spanning pathology-style image diagnosis, LSAT-style reasoning, and VR target classification. The interface varies AI timing, confidence, explanation length, forced independent judgment, reveal order, and disagreement prompts while measuring accuracy, calibration, time, and wrong-AI adoption.
- Why it is interesting: The dangerous failure mode in high-stakes assistance is often correlated human error, not isolated model error. If interface timing and explanation form can amplify or dampen that correlation, then human-AI safety needs design primitives for preserving independent human evidence before model influence arrives.
- Serious version: Develop a general theory and interface toolkit for anti-synchronization in human-AI decision support. The core hypothesis is that harmful overreliance is not just excessive trust; it is a temporal and interface-mediated coupling process where users lock onto the same model error before independent evidence is formed. The serious version would combine behavioral experiments, process tracing, and domain-specific pilots to identify when to delay AI, hide AI until independent commitment, show calibrated uncertainty, require contrastive evidence, or trigger second review. The output would be deployable design rules for clinical, legal, educational, and defense-like decision systems.
- Tractable first step: Run a small online reasoning study with the same model answer shown at different times: before user commitment, after a forced preliminary answer, after a confidence rating, or only on request. Include deliberately wrong model answers and measure wrong-answer adoption, calibration, and decision time.
- Citations:
  - `episodes/2026-05-26/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.25878.json`
  - `data/reviews/arxiv-2605.25856.json`
  - `data/reviews/arxiv-2605.25868.json`

### 3. Risk-Aware Approximation Controllers

- Seed papers: `arxiv-2605.25949`, `arxiv-2605.25682`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can learned systems choose among approximate inference or simulation modes using a forecast of downstream rollout risk, rather than optimizing one-step error or immediate latency?
- Scenario: A runtime controller for two approximation-heavy settings: neural PDE surrogates that choose between one-step learned rollout, corrected rollout, or classical solver fallback; and edge Transformer inference that chooses local, compressed distributed, or full distributed execution under bandwidth and thermal drift.
- Why it is interesting: Approximate ML systems often fail because the local objective is not the operational objective. A controller that explicitly prices future instability, stale profiles, and approximation-induced task loss could unify problems that currently look separate: surrogate simulation drift and edge inference mode selection.
- Serious version: Build a risk-aware approximation controller that treats approximation as a sequential decision problem. For scientific simulation, the controller would monitor stability indicators, conserved quantities, uncertainty, and horizon length. For edge inference, it would monitor bandwidth, queueing, thermal state, compression loss, and deadline risk. The shared method would learn when a cheap approximation is good enough, when to switch modes, and when to pay for a more reliable path. Evaluation would use task-level outcomes: physical-observable error over rollout and deadline-qualified accuracy-energy tradeoffs, not just one-step VRMSE or single-forward latency.
- Tractable first step: Prototype the controller in a toy PDE rollout environment. Train a simple policy that can choose at each step between a cheap neural surrogate and an expensive corrective solver call, with reward based on long-horizon physical error and compute cost.
- Citations:
  - `episodes/2026-05-26/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.25949.json`
  - `data/reviews/arxiv-2605.25682.json`

### 4. Evidence Contracts for Security ML Labels

- Seed papers: `arxiv-2605.25836`, `arxiv-2605.25937`
- Priority: secondary
- Project shape: quick_probe
- Estimated effort: small
- Research question: Can evidence-linked security labels detect when a benchmark artifact is valid for static classification but invalid for operational defense?
- Scenario: A malware and CTI audit tool that attaches each security label to a support record: for ATT&CK mappings, a behavior span and definition match; for adversarial PE samples, PE validity, mutation provenance, detector responses, and sandbox-confirmed behavior preservation.
- Why it is interesting: Security ML labels often look crisp while hiding weak evidence. Evidence contracts would make the difference between a benchmark-valid artifact and an operationally actionable artifact machine-checkable, which matters for detector training, CTI automation, and governance of dual-use datasets.
- Serious version: Create an evidence-contract layer for security ML datasets and model outputs. Instead of storing labels as bare technique IDs or benign/malicious verdicts, each record would carry typed evidence fields and failure flags. Downstream models and evaluators could then condition on evidence quality, abstain when evidence is missing, and report separate scores for label correctness, evidence support, behavior preservation, and operational actionability. The long-term version would cover CTI extraction, adversarial malware datasets, YARA/signature workflows, sandbox traces, and analyst adjudication.
- Tractable first step: Define a compact JSON evidence contract for two cases: ATT&CK technique extraction and adversarial PE malware mutation. Hand-label a small mixed sample with support spans or sandbox-style behavior fields, then show how model rankings change when unsupported labels are penalized.
- Citations:
  - `episodes/2026-05-26/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.25836.json`
  - `data/reviews/arxiv-2605.25937.json`

### 5. Labels as Institutional Commitments

- Seed papers: `arxiv-2605.26074`, `arxiv-2605.25652`
- Priority: secondary
- Project shape: quick_probe
- Estimated effort: small
- Research question: When do public text labels stop measuring stated meaning and start measuring institutional position, incentive, or role?
- Scenario: A comparative annotation study across prediction-market comments and exam-style legal answers. Annotators label text alone, text plus role or stake metadata, and text plus later behavior or examiner interpretation; the study measures when the target variable changes meaning across information regimes.
- Why it is interesting: Modern language benchmarks increasingly use behavioral traces and institutional records as ground truth. That can improve realism, but it can also silently change what the label means. A clear taxonomy would help dataset builders avoid confusing sentiment with stake, agreement with validity, or text interpretation with institutional decision.
- Serious version: Develop a measurement taxonomy for behavior-grounded labels in language datasets. The project would distinguish semantic labels, role-conditioned labels, revealed-preference labels, adjudicated institutional labels, and action-predictive labels. It would then test how models and humans shift when metadata is added: a market comment's meaning under text-only sentiment versus trader position, or a legal answer's grade under text-only correctness versus examiner-specific rubric interpretation. The goal is a reusable framework for deciding when language evaluation should be grounded in text, institution, behavior, or some explicit mixture.
- Tractable first step: Take a small sample of market comments and contested legal answers. Ask annotators to label them under text-only and metadata-rich conditions, then quantify label flips and collect short rationales explaining whether the flip came from meaning, role, incentive, or adjudication rule.
- Citations:
  - `episodes/2026-05-26/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.26074.json`
  - `data/reviews/arxiv-2605.25652.json`

## Local Provenance

- `episodes/2026-05-26/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.25878.json`
- `data/reviews/arxiv-2605.25652.json`
- `data/reviews/arxiv-2605.26074.json`
- `data/reviews/arxiv-2605.25836.json`
- `data/reviews/arxiv-2605.25949.json`
- `data/reviews/arxiv-2605.25937.json`
- `data/reviews/arxiv-2605.25868.json`
- `data/reviews/arxiv-2605.25856.json`
- `data/reviews/arxiv-2605.25682.json`
