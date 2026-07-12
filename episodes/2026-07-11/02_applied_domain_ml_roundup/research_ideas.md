# Research Ideas

## Episode

- Episode ID: episode-2026-07-11-02-applied-domain-ml-roundup
- Title: Applied-domain ML roundup for 2026-07-11
- Episode type: applied_domain_ml_roundup

## Ideas

### 1. Policy Compilers for Bounded Agents

- Seed papers: `arxiv-2607.08010`, `arxiv-2607.08147`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can natural-language operating procedures and task policies be compiled into typed deterministic microtools plus task-conditioned capability gates, so an open-ended agent can reason flexibly without directly exercising untested or unauthorized actions?
- Scenario: A fulfillment incident-response agent queries live telemetry through a browser console and may recommend or initiate staffing changes, flow reallocation, or equipment shutdown. Stable SOP nodes become versioned tools, while each incident generates a least-privilege set of visible data and permitted interface actions.
- Why it is interesting: This turns agent safety from a property inferred from model behavior into a property attached to executable, reviewable artifacts. It could provide a common engineering boundary for reliability and least privilege while making policy changes, hidden dependencies, and human maintenance costs visible.
- Serious version: Build a policy compiler that extracts tool contracts, data lineage, preconditions, privileges, fallback behavior, and test obligations from SOPs and task descriptions. Couple it to runtime observation and action mediation, promotion and rollback controls, and explicit residual-risk certificates. Evaluate prospective revisions across industrial operations, administrative web workflows, and another regulated domain, measuring consequential errors, recovery under schema drift, operator intervention, latency, and the cost of maintaining the executable policy layer.
- Tractable first step: Implement the combined architecture for a dozen representative nodes in an open incident-response testbed with a browser-based control surface. Exercise real policy revisions, injected untrusted content, backend schema changes, and unavailable services; compare whether compilation alone, capability gating alone, or their combination prevents unsafe actions while preserving incident completion.
- Citations:
  - `episodes/2026-07-11/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2607.08010.json`
  - `data/reviews/arxiv-2607.08147.json`

### 2. Contact Programs, Not Contact Bits

- Seed papers: `arxiv-2607.08742`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can counterfactual augmentation that breaks correlations between pose and contact support a compositional contact-program interface specifying body part, target, timing, and force envelope across previously unseen motion-object combinations?
- Scenario: A warehouse humanoid receives a reference motion plus a contact program such as “right palm contacts the cabinet from seconds 1.2–2.0 below 25 newtons” or “preserve the reaching pose without touching the fragile tote.” The same controller must stock shelves, close doors, brace safely, and handle deformable packages.
- Why it is interesting: Pose imitation underdetermines physical interaction: nearly identical motion can require firm contact, gentle contact, or deliberate avoidance. A compositional contact language could become an intermediate representation between high-level task planning and low-level control, enabling reuse without sacrificing physical safety.
- Serious version: Develop a universal contact-conditioned policy trained across motions, objects, placements, and contact schedules, using counterfactual trajectory generation to decorrelate visual geometry, pose, contact identity, and force. Add tactile or force feedback for closed-loop correction and evaluate compositional generalization, useful task completion, damage, falls, payload retention, and force calibration on multiple robot platforms.
- Tractable first step: Create a multi-task simulation suite spanning reaching, carrying, bracing, wiping, and kicking, with held-out combinations of motion family, object geometry, placement, and force range. Train one shared policy with structured contact schedules and validate the most informative held-out conditions on hardware with instrumented objects.
- Citations:
  - `episodes/2026-07-11/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2607.08742.json`

### 3. The Liability Transfer Function of Patient-Facing AI

- Seed papers: `arxiv-2607.08706`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: How do different guardrail risk postures causally reshape patient requests, clinician decision thresholds, and resource allocation, and when do developer or institutional liability objectives become implicit clinical policy?
- Scenario: Several outpatient clinics deploy the same pre-visit symptom-elicitation interface with randomly varied advice policies: medication-conservative, testing-conservative, symmetric uncertainty communication, or preparation without recommendations. Clinicians remain responsible for decisions but see the resulting patient summaries and requests.
- Why it is interesting: Patient-facing systems can redirect clinical resources before a clinician encounters the case. Identifying this transfer function would reveal how private risk preferences become distributed decision policy and whether apparently cautious defaults reduce one class of harm by exporting cost or risk elsewhere.
- Serious version: Run a multi-site factorial field experiment that separates symptom organization from directional advice and varies the source and framing of caution. Estimate mediation through patient expectations and clinician behavior, heterogeneity across diagnoses and patient groups, resource displacement, guideline concordance, and downstream health outcomes. Compare institutions facing different liability rules to test whether organizational incentives interact with model defaults.
- Tractable first step: Run a preregistered online experiment with practicing clinicians using a balanced set of deidentified standardized cases. Randomize the patient-facing assistant policy while holding the elicited facts and summary format fixed, then measure treatment and testing thresholds, perceived patient expectations, confidence, and guideline concordance.
- Citations:
  - `episodes/2026-07-11/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2607.08706.json`

### 4. Causal Credit Ledgers for AI-Assisted Discovery

- Seed papers: `arxiv-2607.08003`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can randomized intervention ledgers identify the marginal contribution and complementarity of human priors, retrieval, structured scientific representations, model reasoning, and adaptive experiment selection in mixed-initiative discovery?
- Scenario: In a catalyst optimization campaign, every proposed experiment carries provenance for the literature evidence, reaction-graph paths, model transformations, human edits, selection decision, and stopping rule. Experimental slots are allocated under equal budgets among blinded proposal pipelines.
- Why it is interesting: Scientific agents are embedded in workflows where humans choose representations, prompts, candidates, experiments, and stopping points. A causal credit ledger would make discovery claims auditable and could reveal whether AI contributes independent search capability, useful complementarity, or only repackages expert priors.
- Serious version: Create a causal-provenance protocol and software system for mixed-initiative science. Instrument proposal generation and selection, randomize eligible interventions at multiple workflow stages, preserve model and database snapshots, and estimate both marginal contributions and human-model complementarities. Validate it through coordinated campaigns in catalysis, battery materials, and protein engineering, including negative results and replication by independent laboratories.
- Tractable first step: Conduct one prospectively registered catalyst campaign with a fixed experimental budget and blinded selection from four pipelines: expert-only, retrieval-assisted, unconstrained model, and graph-constrained model. Log edits and rejected proposals, randomize experimental slots among safety-qualified candidates, and estimate which components add novel, reproducible information rather than merely persuasive narratives.
- Citations:
  - `episodes/2026-07-11/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2607.08003.json`

### 5. Aggregation-Lattice Diagnostics for Construct Measurement

- Seed papers: `arxiv-2607.08731`
- Priority: secondary
- Project shape: quick_probe
- Estimated effort: tiny
- Research question: Can disagreement across a lattice of theory-compatible aggregation rules distinguish unreliable atomic judgments from genuine holistic construct mismatch without treating generated reasoning traces as evidence of a model's latent reasoning process?
- Scenario: A social-science coding instrument defines a construct through seven clause-level judgments, but its operational label uses a brittle Boolean conjunction. The same fixed clause outputs are evaluated under monotone rules permitted by the theory, leave-one-clause perturbations, and empirically estimated clause reliabilities.
- Why it is interesting: Decomposition is often presented as a window into reasoning, but it is also a measurement pipeline whose aggregation rule can manufacture disagreement. A principled diagnostic would help researchers determine whether a construct, a component classifier, or the rule joining components is unstable.
- Serious version: Develop an aggregation-lattice diagnostic framework with identifiability results separating component error, rule brittleness, construct ambiguity, and holistic inconsistency. Extend it to adaptive clause querying and uncertainty propagation, then validate it across multilingual content analysis, policy coding, and decomposed safety classifiers using fresh expert annotations.
- Tractable first step: Using existing holistic and clause-level outputs from the authority-coding corpus, compute model-specific disagreement surfaces over all theory-compatible monotone aggregation rules. Derive clause influence, oracle bounds, and rule-sensitivity indices, then test whether these quantities predict cross-model and cross-language instability better than a single holistic-to-decomposed gap.
- Citations:
  - `episodes/2026-07-11/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2607.08731.json`

## Local Provenance

- `episodes/2026-07-11/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2607.08706.json`
- `data/reviews/arxiv-2607.08010.json`
- `data/reviews/arxiv-2607.08147.json`
- `data/reviews/arxiv-2607.08731.json`
- `data/reviews/arxiv-2607.08742.json`
- `data/reviews/arxiv-2607.08274.json`
- `data/reviews/arxiv-2607.08003.json`
