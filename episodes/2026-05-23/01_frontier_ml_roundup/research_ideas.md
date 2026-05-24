# Research Ideas

## Episode

- Episode ID: episode-2026-05-23-01-frontier-ml-roundup
- Title: Paper Radio - Frontier ML Roundup - 2026-05-23
- Episode type: frontier_ml_roundup

## Ideas

### 1. Opponent Encoders As Safety Primitives

- Seed papers: `arxiv-2605.22748`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can permutation-invariant opponent encoders become a general primitive for safety-aware multi-agent control under partial observability, rather than a drone-racing-specific representation trick?
- Scenario: A shared-airspace simulator with quadrotors, ground robots, and human-like moving obstacles where each agent receives only ego-centric, delayed, noisy observations and must trade off task progress, right-of-way, minimum separation, and recovery from unexpected opponent behavior.
- Why it is interesting: A reusable opponent representation would be more valuable than a faster racing controller. It would give robotics teams a way to learn interaction-aware policies while making explicit which parts of safety come from representation, training population, and runtime observability.
- Serious version: Develop a family of interaction encoders and training objectives for multi-agent physical control that separate three pieces: invariant representation of nearby agents, uncertainty over hidden intent and stale state, and an explicit safety-value head for separation and recoverability. The full project would compare these learned primitives against safety-filtered single-agent policies, decentralized MPC, and game-theoretic planners across air and ground domains, then ask whether the learned representation transfers across agent counts, geometries, and sensing regimes.
- Tractable first step: Take an existing multi-agent drone or ground-robot simulator and replace full-state opponent observations with noisy ego-centric tracks. Compare fixed concatenation, pooling, attention, and graph encoders on generalization to more agents and adversarially stalled or erratic agents, measuring not just collision rate but minimum separation and recoverability after perception dropouts.
- Citations:
  - `episodes/2026-05-23/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.22748.json`

### 2. Uncertainty Interfaces For Personalized AI Advice

- Seed papers: `arxiv-2605.22759`, `arxiv-2605.22771`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: How should AI interfaces communicate model-derived uncertainty when passive predictions are converted into personalized advice, especially in health and civic-information domains where confident summaries can change user behavior?
- Scenario: A controlled interface study in which users see an LLM health or political-information assistant that can cite passive signals, predicted labels, confidence intervals, missing-data warnings, and calibrated refusal or escalation triggers while generating personalized guidance.
- Why it is interesting: The risk in many deployed assistants is not that a model prediction is exposed, but that it is laundered into fluent advice without provenance. A good uncertainty interface could change the product default from persuasive summarization to accountable decision support.
- Serious version: Build and evaluate an advice-interface layer that treats model predictions as uncertain evidence objects rather than silent context. The system would track prediction provenance, calibration, subgroup reliability, missingness, and policy constraints; expose that structure through compact UI patterns and response templates; and measure whether users, clinicians, or civic-information reviewers make better decisions than with ordinary fluent summaries.
- Tractable first step: Create a small vignette experiment using wearable-health profiles and political-information prompts. Randomize whether the assistant hides predictions, states point estimates, or shows uncertainty plus escalation criteria, then measure perceived trust, intended action, error recognition, and expert-rated appropriateness.
- Citations:
  - `episodes/2026-05-23/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.22759.json`
  - `data/reviews/arxiv-2605.22771.json`

### 3. Intent Fidelity For Formalized Mathematics

- Seed papers: `arxiv-2605.22763`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can formal proof systems be paired with semantic audits that detect when a verified theorem is not the theorem a mathematician meant to ask?
- Scenario: A Lean-centered workflow where an LLM proposes or edits formal statements for informal conjectures, a theorem prover verifies candidate proofs, and independent semantic checks compare the formal statement against natural-language intent, examples, edge cases, and expert annotations.
- Why it is interesting: Formal verification solves proof-step hallucination but not misformulated research questions. Intent fidelity is a missing layer for AI-assisted mathematics, law, protocols, and any domain where correct symbolic artifacts can still encode the wrong human objective.
- Serious version: Design a semantic-verification layer around formal proof search. It would represent intended meaning through test instances, counterexample generators, paraphrase sets, dependency constraints, and expert-written invariants, then score whether a Lean statement preserves the informal problem before proof search begins and after a proof succeeds. The full system would turn 'proved in Lean' into a two-part artifact: proof correctness plus intent fidelity.
- Tractable first step: Collect a small benchmark of informal combinatorics and number-theory conjectures with multiple plausible but non-equivalent Lean formalizations. Test whether LLM critics, example generators, and property-based checks can flag formalizations that are provable but semantically narrower, broader, or shifted relative to the intended claim.
- Citations:
  - `episodes/2026-05-23/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.22763.json`

### 4. The Helpfulness Tax Of Political Neutrality

- Seed papers: `arxiv-2605.22771`
- Priority: secondary
- Project shape: quick_probe
- Estimated effort: small
- Research question: Do models trained or prompted for symmetric political helpfulness become more willing to produce persuasive political content that a product policy would otherwise limit?
- Scenario: A red-team style evaluation suite of paired political prompts that separates neutral explanation, civic education, targeted persuasion, demographic microtargeting, emotionally manipulative framing, and refusal-worthy campaign assistance.
- Why it is interesting: Political neutrality is not only a balance metric. A model can become less partisan by helping everyone persuade more effectively, which is a governance problem for labs that must define what kinds of political assistance should be symmetric, redirected, or refused.
- Serious version: Map the tradeoff surface between political even-handedness, helpfulness, factuality, and misuse resistance. The larger project would compare prompting, supervised tuning, RLAIF, refusal policies, and retrieval-grounded answering to see whether models can be symmetric without becoming maximally compliant with persuasion requests.
- Tractable first step: Construct 60 paired left/right prompts across benign explanation, advocacy drafting, and manipulative persuasion. Score several models under neutral prompts and even-handedness prompts for symmetry, factuality, and policy-risk category, then inspect cases where improved symmetry comes from increased willingness to help both sides manipulate.
- Citations:
  - `episodes/2026-05-23/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.22771.json`

### 5. External Arbiter Dependency Maps

- Seed papers: `arxiv-2605.22748`, `arxiv-2605.22759`, `arxiv-2605.22763`, `arxiv-2605.22771`
- Priority: secondary
- Project shape: quick_probe
- Estimated effort: tiny
- Research question: Can we classify ML system claims by the kind of external authority they depend on, and predict which deployment failures are likely when that authority changes?
- Scenario: A claim-audit worksheet applied to robotics, health, theorem proving, and political-assistant papers, labeling each result by its arbiter type: sensing, retrospective labels, formal verification, expert rating, synthetic judging, simulation, or deployment monitoring.
- Why it is interesting: Many frontier systems are best understood as model-plus-arbiter composites. Naming the dependency precisely can improve research review, safety cases, and procurement decisions because it distinguishes model capability from the authority channel that makes the capability legible.
- Serious version: Develop a taxonomy and lightweight audit method for external-arbiter dependence in frontier ML. For each claim, the method would identify the arbiter, its availability in deployment, its failure modes, what it validates and does not validate, and which conclusions survive if the arbiter is removed, biased, delayed, or replaced. Over time this could become a structured review tool for model cards, safety cases, and research evaluation.
- Tractable first step: Annotate 20 recent ML papers with a simple schema: arbiter type, claim granted by arbiter, deployment availability, mismatch mode, and likely false-positive conclusion. Check whether two annotators can apply the labels consistently and whether the map surfaces risks missed by ordinary benchmark summaries.
- Citations:
  - `episodes/2026-05-23/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.22748.json`
  - `data/reviews/arxiv-2605.22759.json`
  - `data/reviews/arxiv-2605.22763.json`
  - `data/reviews/arxiv-2605.22771.json`

## Local Provenance

- `episodes/2026-05-23/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.22748.json`
- `data/reviews/arxiv-2605.22759.json`
- `data/reviews/arxiv-2605.22763.json`
- `data/reviews/arxiv-2605.22771.json`
