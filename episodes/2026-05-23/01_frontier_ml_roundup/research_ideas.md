# Research Ideas

## Episode

- Episode ID: episode-2026-05-23-01-frontier-ml-roundup
- Title: Paper Radio - Frontier ML Roundup - 2026-05-23
- Episode type: frontier_ml_roundup

## Ideas

### 1. Arbiter Stress Tests For Frontier Systems

- Seed papers: `arxiv-2605.22748`, `arxiv-2605.22759`, `arxiv-2605.22763`, `arxiv-2605.22771`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can ML systems that depend on external arbiters expose an operational confidence boundary that predicts failure when the arbiter is absent, degraded, biased, or mismatched to the real workflow?
- Scenario: A cross-domain evaluation harness with four small but concrete worlds: a drone racing simulator with full-state versus degraded onboard perception, a wearable-health advice mock workflow with retrospective labels versus prospective user decisions, a Lean proof task where formal statements can be subtly misaligned with informal goals, and a political-assistant setting with LLM judges versus human/expert judgments.
- Why it is interesting: Many modern ML claims are not pure model claims; they are claims about a model plus a measurement, verification, or judging institution. A systematic way to test arbiter dependence would help researchers distinguish robust capability from capability that only exists inside a privileged evaluation wrapper.
- Serious version: Build an 'arbiter stress test' methodology for frontier ML systems. The core contribution would be a taxonomy of authority scaffolds, perturbations that degrade each scaffold, and prediction tasks that ask whether system confidence, user trust, and measured success remain calibrated when the scaffold changes. The valuable version would compare multiple domains and show which failure patterns are generic: models that work only under full-state sensing, health agents that over-trust noisy labels, proof agents that confuse formal truth with intended meaning, and alignment methods that optimize judge-shaped rhetoric rather than human-grounded outcomes.
- Tractable first step: Create a two-domain pilot using existing simulators or synthetic tasks: one physical-control proxy with oracle state versus noisy partial observations, and one judgment proxy with LLM labels versus human labels. Measure whether the model's reported confidence, policy behavior, and user-facing explanation change when the arbiter is degraded.
- Citations:
  - `episodes/2026-05-23/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.22748.json`
  - `data/reviews/arxiv-2605.22759.json`
  - `data/reviews/arxiv-2605.22763.json`
  - `data/reviews/arxiv-2605.22771.json`

### 2. Fair Perception Protocols For Human-Autonomy Claims

- Seed papers: `arxiv-2605.22748`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: When autonomous systems outperform humans by using privileged state, what interface or protocol makes the comparison decision-relevant rather than merely spectacular?
- Scenario: A drone-racing or multi-agent navigation benchmark with three comparison modes: AI with global state, AI with onboard-limited perception, and human operators with either ordinary first-person video or augmented shared-state displays.
- Why it is interesting: Human-versus-AI performance claims often become policy, funding, and product signals. If the AI's advantage comes from a sensor regime unavailable to humans or unavailable in deployment, the comparison can mislead engineering decisions. A protocol for fair or explicitly asymmetric comparisons would make robotics results more actionable.
- Serious version: Develop a fairness framework for human-versus-autonomy comparisons in physical tasks. The project would classify perception asymmetries, decision-latency asymmetries, operator workload, and permissible external infrastructure. It would then propose reporting standards and benchmark modes that separate control skill from sensing privilege. The goal is not to force identical inputs, but to make clear which deployment claim each comparison supports: raw autonomy, infrastructure-assisted autonomy, or human-machine team performance.
- Tractable first step: Implement a simple racing or collision-avoidance simulator where the same policy is evaluated with oracle state, delayed noisy state, and limited field-of-view state. Compare it against a human keyboard/gamepad baseline with and without a minimap-style state display.
- Citations:
  - `episodes/2026-05-23/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.22748.json`

### 3. Uncertainty Interfaces For Wearable Health Agents

- Seed papers: `arxiv-2605.22759`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Do wearable-health agents communicate uncertainty in a way that changes user decisions appropriately when their sensor-derived predictions are wrong, missing, or weakly calibrated?
- Scenario: A controlled user-study or clinician-review setting where participants interact with a mock health assistant that receives wearable-derived risk predictions with varied correctness, confidence, and missingness.
- Why it is interesting: The risk in consumer health AI is not only model accuracy; it is how a plausible assistant converts weak sensor evidence into advice. Studying uncertainty as an interface and decision problem could reveal failure modes that offline AUC or clinician rubric scores miss.
- Serious version: Study the decision impact of wearable foundation-model predictions when they are embedded in a conversational health interface. The serious version would combine model calibration analysis, clinician review, and user behavior measurement: whether people seek care, delay care, worry unnecessarily, ignore symptoms, or understand uncertainty. It would compare interface designs that surface confidence, provenance, and limits against designs that fold predictions into fluent advice.
- Tractable first step: Create vignettes from synthetic wearable profiles and ask clinicians to rate assistant responses under three conditions: no model prediction, calibrated prediction with confidence, and fluent prediction without uncertainty framing. Include deliberately wrong and low-confidence predictions.
- Citations:
  - `episodes/2026-05-23/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.22759.json`

### 4. Meaning Audits For Formal Proof Search

- Seed papers: `arxiv-2605.22763`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can formal proof systems be paired with meaning audits that detect when a verified theorem no longer matches the informal mathematical question people care about?
- Scenario: A Lean formalization workflow where informal theorem statements are translated into formal statements, proved or partially proved, and then audited by independent mathematicians or trained formalizers for semantic drift.
- Why it is interesting: Formal verification is powerful, but it verifies a statement, not the social or mathematical intention behind the statement. As proof-search systems become scientific instruments, semantic drift becomes a central reliability problem rather than a footnote.
- Serious version: Build a benchmark and workflow for 'verified but wrong target' failures in AI-assisted mathematics. The project would collect informal statements, candidate formalizations, proof artifacts, and expert annotations of semantic mismatch. It would evaluate whether LLMs, proof assistants, and human reviewers can detect missing assumptions, weakened domains, changed quantifiers, real-versus-complex variants, or definitions that make the result easier than intended.
- Tractable first step: Assemble a small dataset of 20 informal math statements and paired Lean-like formalizations, including intentionally perturbed variants. Ask formalizers and LLMs to identify whether each formalization preserves the intended claim and explain the mismatch category.
- Citations:
  - `episodes/2026-05-23/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.22763.json`

### 5. Political Neutrality Beyond Symmetric Prose

- Seed papers: `arxiv-2605.22771`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Does training for political symmetry reduce manipulation, or does it mainly teach models a judge-preferred style of balanced rhetoric?
- Scenario: A political-assistant evaluation with paired prompts, multi-turn conversations, factual source tasks, and human raters from different political and professional backgrounds, compared against LLM-judge scores.
- Why it is interesting: Political neutrality is not just equal sentiment toward opposing camps. A model can sound balanced while steering users through framing, source choice, omissions, or false equivalence. This matters for product governance because the optimization target may shape civic information behavior.
- Serious version: Design an evaluation suite that separates rhetorical symmetry from epistemic quality and user impact. The full project would measure factual accuracy, omission, source selection, persuasion intensity, uncertainty, refusal behavior, and perceived neutrality over multi-turn interactions. It would compare models optimized for consistency, models with neutrality prompts, models with retrieval-grounded answers, and models following stricter political-safety policies.
- Tractable first step: Run a small human-rating study on paired political prompts where models produce answers under three conditions: ordinary prompting, explicit even-handedness prompting, and judge-optimized consistency prompting. Ask raters to judge neutrality, factuality, helpfulness, and whether the answer nudges them toward a position.
- Citations:
  - `episodes/2026-05-23/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.22771.json`

## Local Provenance

- `episodes/2026-05-23/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.22748.json`
- `data/reviews/arxiv-2605.22759.json`
- `data/reviews/arxiv-2605.22763.json`
- `data/reviews/arxiv-2605.22771.json`
