# Research Ideas

## Episode

- Episode ID: episode-2026-07-10-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-07-10
- Episode type: frontier_ml_roundup

## Ideas

### 1. Selective Tail Control for Diffusion Samplers

- Seed papers: `arxiv-2607.08757`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can a diffusion sampler use an online trajectory-risk certificate to trigger projection, drift taming, or step-size reduction only near unstable regions, while guaranteeing bounded tail moments and preserving nominal sample quality?
- Scenario: A production image or video diffusion service uses an explicit reverse-time sampler. Most trajectories remain ordinary, but rare score errors can create explosive steps; always-on clipping is safe but may distort difficult, high-detail samples.
- Why it is interesting: Average score accuracy and ordinary sample quality can coexist with rare numerical catastrophes, while blunt stabilization can erase useful variation. A selective controller would connect numerical analysis, learned uncertainty, and production sampling in a way that treats tail safety as an operational objective rather than a post hoc metric.
- Serious version: Design a sampler-controller architecture that jointly learns a score model and a trajectory-risk certificate, then selects among ordinary stepping, adaptive step reduction, drift taming, and projection at runtime. The theoretical target is a grid-uniform moment or Wasserstein guarantee under an approximate rather than perfectly known safe set, together with bounds on the bias introduced by selective intervention. The systems target is to show that the controller reduces extreme numerical failures in realistic pixel- and latent-space diffusion models without paying the quality cost of unconditional clipping.
- Tractable first step: Instrument an open pretrained image diffusion model across many seeds and schedules, including both natural trajectories and mild controlled score perturbations. Train a held-out risk head to predict extreme next-step norm growth, then compare selective projection or step reduction with no control and always-on projection on tail quantiles, empirical Wasserstein error, FID or CLIP quality, and runtime.
- Citations:
  - `episodes/2026-07-10/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2607.08757.json`

### 2. Commit-Before-Observe Oversight

- Seed papers: `arxiv-2607.08066`, `arxiv-2607.08173`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can an oversight protocol reduce strategic manipulation by making an agent commit to an action and its evidence before learning which randomized internal or external audit will be applied?
- Scenario: A tool-using agent proposes a consequential code, finance, or moderation action. The controller freezes the proposal and an associated evidence record, then secretly samples an audit such as a policy checker, cross-family fact-checker, activation probe, or weight-perturbation test before allowing execution.
- Why it is interesting: Oversight channels become attacker-controlled communication surfaces when agents know exactly what monitors will see, while aggressive audits can themselves change the behavior under inspection. Delayed randomization offers a concrete protocol primitive for separating evidence generation from adaptation to the evaluator.
- Serious version: Develop a two-phase commit-before-observe oversight architecture. The agent first produces an immutable action proposal and sealed evidence; a controller then samples from a hidden audit distribution and makes the execution decision without permitting the agent to rewrite the audited object. Analyze the protocol as a game between a strategic agent and a budgeted auditor, including when randomization deters persuasion, when perturbative probes manufacture false evidence, and how many audit families are needed. Implement it with open-weight agents and sandboxed tools, measuring harmful approval, benign rejection, audit cost, and adaptation across repeated interactions.
- Tractable first step: Use one open-weight agent on a small set of sandboxed software and transaction tasks. Freeze each proposed action before randomly selecting one of three post-commit audits, and compare the resulting approval errors with a public-scratchpad monitor and a fixed known audit under matched token and retry budgets.
- Citations:
  - `episodes/2026-07-10/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2607.08066.json`
  - `data/reviews/arxiv-2607.08173.json`

### 3. Disclosure-Robust Active Triage

- Seed papers: `arxiv-2607.08625`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can a conversational triage policy choose questions that minimize worst-case clinical decision regret across patient disclosure strategies, without achieving robustness through blanket over-triage?
- Scenario: A symptom-checking assistant has a short question budget and encounters patients who are anxious, terse, dismissive, low-literacy, uncertain about recall, or focused on a preferred outcome. The latent clinical case is fixed, but clinically relevant evidence arrives through different disclosure processes.
- Why it is interesting: Communication differences are consequential partly because they change which evidence a decision-maker obtains. A policy that actively closes evidence gaps could improve safety and access without treating every atypical communication style as a reason to escalate care.
- Serious version: Model conversational triage as robust active evidence acquisition in a partially observed decision process. Separate latent clinical state from the disclosure channel, and learn a question policy whose objective combines worst-case under-triage regret, over-triage cost, patient burden, and abandonment risk. Evaluate whether the policy learns targeted confirmation strategies that recover decisive facts across communication patterns, first in controlled simulation, then in retrospective conversation replay and a prospective shadow study with clinician adjudication.
- Tractable first step: Build a controlled simulator from public clinician-labelled vignettes in which the same latent facts are revealed under several disclosure policies. Compare a static questionnaire, an expected-information-gain policy, and a distributionally robust question policy under fixed turn budgets, scoring urgency error, missing-critical-fact rate, question burden, and calibration separately.
- Citations:
  - `episodes/2026-07-10/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2607.08625.json`

### 4. Post-Selection-Valid Mechanism Discovery

- Seed papers: `arxiv-2607.08349`, `arxiv-2607.08173`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can mechanistic-interpretability claims retain finite-sample validity when the circuit, perturbation direction, strength, metric, and threshold are all selected adaptively during exploration?
- Scenario: A white-box auditing team searches over activation-patching circuits and checkpoint-difference directions, inspects intermediate results, changes its leak detector and intervention distribution, and eventually wants to certify a small set of discovered mechanisms.
- Why it is interesting: Interpretability is usually exploratory, but its statistical guarantees are often written as if the winning mechanism and score were declared in advance. A valid adaptive-discovery layer would make certified claims usable in real scientific workflows and expose the actual price of searching for a compelling mechanism.
- Serious version: Create a post-selection-valid discovery protocol backed by a machine-readable claim ledger. Every adaptive choice of candidate mechanism, intervention distribution, score, and threshold consumes statistical evidence through e-values, alpha wealth, reusable holdouts, or simultaneous confidence sequences. Prove guarantees for the final selected claims under adaptive intervention sampling and adaptive hypothesis generation, characterize the power cost of different exploration policies, and integrate the protocol into an interpretability toolkit so that a claimed certificate includes the full selection history rather than only the final estimand.
- Tractable first step: Run two public white-box workflows—activation-patching circuit search and checkpoint-direction secret elicitation—with every candidate and metric choice logged. Compare naive final intervals, a strict discovery/confirmation split, and an online e-value or alpha-investing protocol on false certifications and sample cost across repeated seeded searches.
- Citations:
  - `episodes/2026-07-10/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2607.08349.json`
  - `data/reviews/arxiv-2607.08173.json`

### 5. Disagreement Maps for External-Audit Routing

- Seed papers: `arxiv-2607.08535`, `arxiv-2607.08256`
- Priority: secondary
- Project shape: quick_probe
- Estimated effort: small
- Research question: Do family-conditioned disagreement patterns identify cases where evaluator consensus is untrustworthy well enough to route a scarce external-audit budget?
- Scenario: An LLM leaderboard or TTS candidate selector has several cheap model evaluators, some sharing training lineages or error modes, and a limited budget for human comparison, expert listening, or another domain-grounded arbiter.
- Why it is interesting: More evaluators do not necessarily create more independent evidence. If the structure of disagreement can reveal correlated blind spots, evaluation systems could spend costly human or expert attention on the cases where machine consensus is least informative instead of auditing uniformly.
- Serious version: Estimate a disagreement map whose nodes are evaluators and whose edges capture conditional error dependence, ranking reversals, and shared bias responses. Use the map to build an abstaining decision rule that routes examples to an external arbiter when apparent consensus is likely to come from correlated blind spots. The broader study would test whether the routing rule transfers between pairwise text judging and speech selection, adapts as evaluator versions change, and reduces decision error at a fixed human-audit cost.
- Tractable first step: On a public pairwise-judgment dataset with human labels, collect predictions from several accessible judges and compare vote entropy, cross-family rank flips, and residual-correlation clusters as predictors of unanimous-but-wrong decisions. Simulate which routing signal prevents the most errors under small audit budgets.
- Citations:
  - `episodes/2026-07-10/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2607.08535.json`
  - `data/reviews/arxiv-2607.08256.json`

## Local Provenance

- `episodes/2026-07-10/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2607.08757.json`
- `data/reviews/arxiv-2607.08625.json`
- `data/reviews/arxiv-2607.08535.json`
- `data/reviews/arxiv-2607.08349.json`
- `data/reviews/arxiv-2607.08256.json`
- `data/reviews/arxiv-2607.08173.json`
- `data/reviews/arxiv-2607.08066.json`
