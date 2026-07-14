# Research Ideas

## Episode

- Episode ID: episode-2026-07-10-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-07-10
- Episode type: frontier_ml_roundup

## Ideas

### 1. Tail-Risk Contracts for Learned Dynamics

- Seed papers: `arxiv-2607.08757`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can learned vector fields and numerical solvers share a verifiable tail-risk contract that guarantees moment stability without requiring a known bounded data support?
- Scenario: A diffusion or flow model samples images, molecules, or physical states whose distribution is effectively unbounded. A learned Lyapunov critic identifies regions where the model's drift and the solver's update rule jointly threaten moment stability, and the sampler responds through adaptive stepping, drift taming, or a minimally invasive correction.
- Why it is interesting: Learned continuous dynamics are deployed through discrete numerical algorithms, yet the model and solver are usually trained and certified separately. A shared stability contract could provide a reusable safety primitive for diffusion models, neural ODEs, learned simulators, and other systems where rare numerical excursions dominate consequential risk.
- Serious version: Develop a solver-aware training and certification framework in which the model supplies a computable stability certificate over both typical and adversarially discovered tail states. Prove Wasserstein or moment bounds for explicit adaptive samplers under realistic approximation error, then test whether the contract prevents rare catastrophic trajectories in conventionally trained image and molecular models while preserving sample quality and speed.
- Tractable first step: Add a learned Lyapunov critic and adaptive drift-taming rule to a small conventionally trained diffusion model, search for dangerous states without directly initializing evaluation chains inside them, and compare natural endpoint quantiles and empirical moments with an unchanged sampler across several random seeds.
- Citations:
  - `episodes/2026-07-10/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08757.json`

### 2. Capability Leases for Modular Models

- Seed papers: `arxiv-2607.08077`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can removable capability modules be turned into enforceable, revocable capability leases rather than merely producing domain-specific changes in language-model loss?
- Scenario: One foundation model serves analysts with different permissions for biological, cybersecurity, and general assistance. Sensitive modules are encrypted and loaded only inside an attested serving process; routing decisions are authorization-bound, logged, and revocable, while the core model remains useful without those modules.
- Why it is interesting: Organizations increasingly want one model to support users with different privileges, but current model access controls operate mostly around an indivisible checkpoint. Capability-bearing modules could make least privilege, revocation, and auditability architectural properties—if capability leakage and serving integrity can be controlled together.
- Serious version: Co-design modular pretraining, isolated module storage, authenticated routing, serving-time attestation, and adaptation controls as an end-to-end least-privilege architecture. Evaluate both utility and capability leakage under prompt attacks, malicious adapters, routing manipulation, extraction attempts, checkpoint access, and post-training, using task-level harmful-capability measures rather than corpus loss alone.
- Tractable first step: Train a modest open model with two routed capability modules, place module activation behind a signed authorization interface, and measure whether unauthorized task success can be recovered through prompting, small adapters, routing tampering, or information retained in the core model.
- Citations:
  - `episodes/2026-07-10/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08077.json`

### 3. Ask Now or Warn Now?

- Seed papers: `arxiv-2607.08625`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can a high-stakes conversational agent optimize each question against the user's probability of abandoning the interaction, rather than treating information gain and completion as independent objectives?
- Scenario: A mobile symptom checker must decide after each patient message whether to ask another diagnostic question, give an immediate safety-net warning, recommend escalation, or stop. The user's dropout hazard varies with urgency, literacy, anxiety, question burden, and prior conversational experience.
- Why it is interesting: In many medical, benefits, legal-aid, and crisis-support interfaces, the dominant failure is not a wrong final answer but the absence of any answer because the user leaves. Treating engagement as part of the safety objective could fundamentally change optimal questioning and escalation policies.
- Serious version: Formulate abandonment-aware triage as a risk-sensitive sequential decision problem with asymmetric under-triage costs, uncertain patient state, persona-dependent dropout, and an explicit option to escalate early. Learn and prospectively evaluate policies on real consented conversations with clinician adjudication, comparing safety, completion, question burden, and subgroup outcomes against fixed-length and information-gain-only interviews.
- Tractable first step: Build an offline replay environment from clinician-labeled vignettes and an empirically calibrated range of dropout hazards, then compare fixed five-question interviews with policies that trade expected diagnostic value against the cost of losing the user before any recommendation is delivered.
- Citations:
  - `episodes/2026-07-10/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08625.json`

### 4. Audit Back-Action Curves

- Seed papers: `arxiv-2607.08066`, `arxiv-2607.08173`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can an audit quantify when its own intervention reveals a pre-existing model property versus manufacturing the evidence it is meant to detect?
- Scenario: A pre-deployment auditor may expose scratchpads, add prefills, perturb weights, amplify task vectors, or solicit repeated justifications. Each intervention produces more observable evidence but may also create persuasion, disclosure, or incoherence that the unmodified system did not possess.
- Why it is interesting: Auditing powerful systems is an intervention, not passive observation. Without a theory of measurement back-action, stronger elicitation can simultaneously increase detection and false evidence, making both positive findings and reassuring null results hard to interpret.
- Serious version: Develop a causal measurement framework for audit back-action using intervention dose-response, behavioral preservation, target specificity, orthogonal negative controls, and replication across observation channels. Establish identifiability conditions and calibrated decision rules, then evaluate them on planted model organisms, naturally emerging failures, and blinded audits where the target behavior is unknown.
- Tractable first step: On a small open model, compare semantically aligned and norm- or length-matched orthogonal interventions across both text-channel and weight-space audits. Plot disclosure or policy-violation gains against degradation of unrelated behavior to test whether a target-specific signal can be distinguished from generic disruption or added opportunities to emit the target.
- Citations:
  - `episodes/2026-07-10/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08066.json`
  - `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08173.json`

### 5. Query-Trace Tomography

- Seed papers: `arxiv-2607.08233`
- Priority: secondary
- Project shape: quick_probe
- Estimated effort: tiny
- Research question: Do the experiments a model proposes reveal its implicit hypothesis class well enough to predict concept-learning failures before its final answers fail?
- Scenario: A visual concept learner proposes new scenes to distinguish candidate rules, including cases where the true rule lies outside the benchmark designer's grammar. An inverse model infers what distinctions the learner appears to believe are possible from its sequence of proposed experiments.
- Why it is interesting: An agent's chosen experiment is a behavioral trace of what distinctions it considers plausible. Recovering that latent hypothesis space could make active learners easier to diagnose and supervise even when their natural-language explanations are unreliable.
- Serious version: Create query-trace tomography methods that reconstruct an agent's effective hypothesis space from interventions rather than verbal explanations. Use the reconstruction to detect misspecification, separate perceptual from conceptual uncertainty, and drive a meta-controller that proposes experiments informative under both the agent's apparent beliefs and a broader external hypothesis family.
- Tractable first step: Collect query sequences from several VLMs on a compact visual-rule suite, fit simple surrogate posteriors from those queries, and test whether surrogate mismatch predicts rule-recovery errors on held-out and deliberately out-of-grammar concepts better than answer confidence does.
- Citations:
  - `episodes/2026-07-10/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08233.json`

## Local Provenance

- `episodes/2026-07-10/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08757.json`
- `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08077.json`
- `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/arxiv-2607.07946.json`
- `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08625.json`
- `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08233.json`
- `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08066.json`
- `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08173.json`
