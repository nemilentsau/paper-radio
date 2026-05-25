# Research Ideas

## Episode

- Episode ID: episode-2026-05-25-02-applied-domain-ml-roundup
- Title: Applied-domain ML roundup for 2026-05-25
- Episode type: applied_domain_ml_roundup

## Ideas

### 1. Specification Coverage for Verifier-Guided Agents

- Seed papers: `arxiv-2605.23109`, `arxiv-2605.23643`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can verifier-backed ML agents be made robust not only to proof-search failure, but to specification undercoverage, vacuity, and workflow drift before the formal spec reaches the proof kernel?
- Scenario: A verification team uses an LLM agent to synthesize a small replicated key-value store or security-protocol proof from a formal spec. Alongside the prover, a second tool mutates specs, generates operational traces, searches for vacuous methods, and asks whether the spec distinguishes behaviors the domain expert actually cares about.
- Why it is interesting: Proof kernels can make the final artifact hard to fake, but they do not decide whether the formal statement is the right one. As LLM agents make proof production cheaper, specification quality becomes a sharper bottleneck. A practical spec-coverage method would matter for verified systems, protocol analysis, and any workflow where automation can satisfy a narrow formal target while missing the real requirement.
- Serious version: Build a specification-stress-testing layer for verifier-guided agents. The system would combine spec mutation, trace generation, counterexample search, proof-vacuity checks, and expert-facing coverage reports. For distributed systems, it would ask whether different crash, retry, reconfiguration, and consistency behaviors are observationally distinguished by the spec. For Tamarin-style protocol proofs, it would ask whether helper lemmas and proof tactics hide missing threat assumptions. The contribution would be a method for measuring and improving specification adequacy around verified synthesis, not another proof-search leaderboard.
- Tractable first step: Take two or three small Rocq key-value-store specs and generate behavior-preserving and behavior-changing mutants. Measure which mutants still admit proofs, which are caught by simple trace tests, and whether a short coverage report helps a human spot missing operational assumptions.
- Citations:
  - `episodes/2026-05-25/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.23109.json`
  - `data/reviews/arxiv-2605.23643.json`

### 2. Risk-Budgeted Renewable Inference

- Seed papers: `arxiv-2605.23348`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can renewable-powered inference serving be controlled by an explicit risk budget that trades carbon, latency, fallback cost, and dropped requests under forecast uncertainty?
- Scenario: A regional LLM inference service has three wind-adjacent GPU sites, one conventional backup data center, noisy 15-minute wind forecasts, finite battery capacity, and a user-facing tail-latency SLO. The controller must decide when to route, slow, shed, downshift, or spill traffic.
- Why it is interesting: Green inference is not only an optimization problem; it is an operations problem under correlated physical uncertainty. A risk-budgeted formulation would let infrastructure teams reason about when renewable co-location is genuinely useful, when it merely shifts risk to users, and what fallback policies are needed before deployment claims become credible.
- Serious version: Develop a serving-control objective and simulator where the central output is not average latency under an oracle wind trace, but a policy frontier: renewable utilization, carbon intensity, P99/P99.9 latency, dropped-request rate, grid fallback cost, and forecast-miss resilience. Compare heuristic telemetry controllers, stochastic MPC, queueing-based SLO controllers, and conservative production runbooks. The larger version would plug into a real serving stack and replay public wind, carbon, electricity-price, and workload traces.
- Tractable first step: Build a discrete-event simulator with wind forecast error, finite battery, a backup data center, bursty arrivals, and a simple vLLM-inspired service model. Compare a telemetry heuristic against a conservative spillover policy and report the Pareto frontier between renewable use and SLO violations.
- Citations:
  - `episodes/2026-05-25/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.23348.json`

### 3. Semantic Leakage Audits for Split Inference

- Seed papers: `arxiv-2605.23158`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: What privacy guarantee is meaningful for split inference if attackers need only recover sensitive facts, entities, or actionable paraphrases rather than exact prompt tokens?
- Scenario: A client sends intermediate activations from medical, legal, workplace, or personal prompts to a cloud LLM server. The server may be white-box or adaptive and is evaluated on whether it can recover diagnoses, medications, names, locations, intentions, or semantically equivalent paraphrases.
- Why it is interesting: Exact reconstruction is only one privacy failure. In many real settings, leaking a condition, employer, location, or legal concern is enough to cause harm. A semantic audit would make privacy evaluation closer to the threat users actually face and could change how split-inference systems are designed.
- Serious version: Create a semantic leakage evaluation framework for split inference. It would define secret classes, paraphrase-level reconstruction metrics, sensitive-entity recall, multi-turn/session aggregation, and adaptive defense-aware attacks. Defenses would be judged on task-grounded utility as well as whether clinically or legally consequential facts remain hidden. The long-term version would connect these metrics to deployable client-side perturbation, quantization, encryption, or hybrid private-inference designs.
- Tractable first step: Construct a small prompt set with annotated secrets and paraphrase labels, run an activation inversion attack plus an LLM-based semantic reconstructor, and compare exact-token ROUGE with sensitive-entity recall before and after a simple perturbation defense.
- Citations:
  - `episodes/2026-05-25/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.23158.json`

### 4. From AUROC to Intervention Feasibility

- Seed papers: `arxiv-2605.23663`, `arxiv-2605.23148`
- Priority: secondary
- Project shape: quick_probe
- Estimated effort: small
- Research question: Can consequence-aware triage thresholds reveal when a high-AUROC applied model is unsuitable for intervention, even before collecting a field deployment dataset?
- Scenario: Two proxy classifiers are treated as decision aids: a smartwatch alcohol-risk signal for drivers and an LLM mental-health screening signal for transcript review. Each model has plausible ranking performance but uncertain false-positive and false-negative costs.
- Why it is interesting: Many applied systems look promising as rankers but fail as interventions. A compact consequence-aware analysis can expose that gap early, before teams overinterpret AUROC or accuracy as deployment readiness. This is useful for domains where false reassurance, nuisance alarms, or missed clinical escalation carry asymmetric harms.
- Serious version: Build a reusable decision-analysis template for applied ML papers that translates reported sensitivity, specificity, prevalence, calibration assumptions, intervention cost, and missed-case harm into operating-point feasibility. The method would show when a model can support low-stakes ranking, when it can support human review, and when it cannot support automated intervention. A larger study could apply the template across safety, clinical, and behavioral-sensing systems.
- Tractable first step: Use plausible prevalence and cost ranges for alcohol-impaired driving alerts and mental-health transcript triage. Plot PPV, false alarms per hour or per 100 screened people, and missed-case rates across thresholds to identify which operating regions are defensible.
- Citations:
  - `episodes/2026-05-25/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.23663.json`
  - `data/reviews/arxiv-2605.23148.json`

### 5. Explanations That Improve Disagreement

- Seed papers: `arxiv-2605.23867`
- Priority: primary
- Project shape: focused_project
- Estimated effort: small
- Research question: Can AI explanations be designed to preserve user agency by increasing disagreement quality rather than raw reliance?
- Scenario: People make repeated classification or triage decisions with an AI recommendation. Instead of showing a persuasive rationale, the interface shows compact disagreement prompts: what evidence would make the AI wrong, which protected or unstable cues may be influencing the case, and what uncertainty would justify override.
- Why it is interesting: Most explanation interfaces are implicitly pro-compliance: they make the AI recommendation feel understandable. In consequential settings, the valuable behavior may be high-quality disagreement. Studying explanations as tools for selective resistance could lead to safer decision support and better interface objectives.
- Serious version: Design and test explanation interfaces whose objective is calibrated override behavior, not perceived helpfulness or persuasion. Compare prediction-only, narrative rationale, calibrated uncertainty, counterevidence prompts, protected-feature warnings, and disagreement checklists across tasks where the AI is sometimes confidently wrong. The main outcomes would be accuracy, appropriate reliance, override precision, response burden, and whether users can identify cases where the AI's reasoning rests on invalid or socially inappropriate cues.
- Tractable first step: Run a small online experiment using a tabular classification task with seeded wrong AI predictions. Compare a bare prediction, a fluent rationale, and a short counterevidence checklist, then measure whether participants override more selectively when the AI is wrong without ignoring it when it is right.
- Citations:
  - `episodes/2026-05-25/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.23867.json`

## Local Provenance

- `episodes/2026-05-25/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.23109.json`
- `data/reviews/arxiv-2605.23643.json`
- `data/reviews/arxiv-2605.23348.json`
- `data/reviews/arxiv-2605.23663.json`
- `data/reviews/arxiv-2605.23867.json`
- `data/reviews/arxiv-2605.23158.json`
- `data/reviews/arxiv-2605.23148.json`
- `data/reviews/arxiv-2605.23778.json`
