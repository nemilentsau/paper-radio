# Research Ideas

## Episode

- Episode ID: episode-2026-07-13-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-07-13
- Episode type: frontier_ml_roundup

## Ideas

### 1. Trapdoor Fingerprints for Model Lineage

- Seed papers: `arxiv-2607.09532`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can trapdoor collisions hidden in a model's full weight distribution become a robust, non-forgeable proof of model lineage rather than a malicious backdoor?
- Scenario: A model vendor delivers an on-prem checkpoint while retaining a secret collision key. Months later, an auditor uses unpredictable challenge inputs to determine whether a suspected derivative descended from that checkpoint, even after quantization, pruning, fine-tuning, or weight-format conversion.
- Why it is interesting: Model provenance is becoming a supply-chain and governance problem: organizations need to investigate stolen checkpoints, unauthorized derivatives, and disputed training lineage. A fingerprint that remains hidden even from a full-weight recipient would occupy a different security regime from ordinary watermarks, but it also raises fundamental questions about covert functionality, false attribution, and who is permitted to hold verification keys.
- Serious version: Define security games for a trapdoor model fingerprint covering secrecy from white-box recipients, low false-accusation probability, resistance to key extraction and fingerprint removal, robustness under legitimate model transformations, and revocation when a key leaks. Construct fingerprints for realistic feature extractors or foundation-model components, characterize the stealth-robustness-utility frontier at finite model sizes, and compare them with behavioral watermarks and parameter-based provenance systems. The resulting primitive should support third-party audits without giving the auditor unrestricted control over the model or exposing a reusable trigger.
- Tractable first step: Specify the lineage, forgery, and removal games, then prototype a collision-key fingerprint in a moderate-size vision encoder. Test whether a key holder can authenticate quantized and lightly fine-tuned descendants while strong white-box detectors and key-search attacks remain near chance across independently trained controls.
- Citations:
  - `episodes/2026-07-13/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `episodes/2026-07-13/01_frontier_ml_roundup/audit/reviews/arxiv-2607.09532.json`

### 2. The Recovery Atlas for Tool-Using Agents

- Seed papers: `arxiv-2607.09510`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can checkpointed, randomized branching turn an agent trajectory into a causal map of recoverability and support better choices among continuing, assisting, rolling back, switching models, and restarting?
- Scenario: A coding-agent platform snapshots the repository, terminal, and dialogue after every tool step. At selected states it launches controlled branches with interventions such as a requirement reminder, an independent verifier, a rollback, a model handoff, or no assistance, then records recovery probability, compute cost, and final correctness.
- Why it is interesting: Terminal success hides whether a run failed because recovery was impossible, improbable, too costly, or simply never attempted effectively. Causal recoverability estimates would support operational stop-and-assist policies, make agent monitoring scientifically testable, and reveal which interventions actually change outcomes rather than merely correlate with difficult trajectories.
- Serious version: Build a multi-model recovery atlas from branched executions on realistic software tasks. Estimate intervention-specific recovery curves as functions of observable state, error type, elapsed cost, and task structure; distinguish states that are merely unlikely to recover from states where available interventions no longer help. Use the estimates to train and prospectively evaluate a decision policy that chooses whether and how to intervene, including human-assistance and compute-budget trade-offs. Release the branching format as an experimental instrument for process-level agent research.
- Tractable first step: Choose roughly 200 states around independently annotated decisive errors in 50 containerized coding tasks. From each snapshot, run repeated control continuations plus three standardized interventions and estimate recovery and cost curves with task-clustered uncertainty. Evaluate whether those curves predict intervention value on held-out tasks better than simple elapsed-step and command-failure heuristics.
- Citations:
  - `episodes/2026-07-13/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `episodes/2026-07-13/01_frontier_ml_roundup/audit/reviews/arxiv-2607.09510.json`

### 3. Patchwork Policies: Modular Latent Updates for Robot Fleets

- Seed papers: `arxiv-2607.08877`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can human corrections inverted into a generative robot policy's latent space be stored as modular, context-routed patches that compose, conflict-check, and roll back like software updates?
- Scenario: A warehouse robot fleet encounters recurring exceptions such as slippery packaging, obstructed shelves, and gripper misalignment. Teleoperator corrections create separate latent-space patches; an uncertainty-aware router activates a patch only in matching contexts, while operators can inspect, disable, or revert each patch independently.
- Why it is interesting: Deployed robots need continual adaptation, but conventional updates entangle fixes, complicate rollback, and can silently alter unrelated behavior. Modular latent patches could turn human correction into an auditable operational artifact, enabling localized updates and conflict management without repeatedly rewriting a large base policy.
- Serious version: Develop a patch-bank architecture for generative robot policies with correction inversion, patch-specific latent controllers, an uncertainty-aware router, prior-likelihood constraints, and explicit conflict detection when patches overlap. Add behavioral contracts for protected skills and a deployment protocol for signing, versioning, auditing, and rolling back patches across a fleet. Evaluate sequential patch accumulation, cross-robot transfer, out-of-support corrections, router failures, human labor, and safety against merged latent controllers, residual policies, adapters, and full-weight updates.
- Tractable first step: On one physical robot, collect corrections for three operational exceptions and train one latent patch per exception. Compare a routed patch bank with a single merged controller and a lightweight weight adapter on target success, router mistakes, interference with protected tasks, update time, and exact rollback after each patch is added.
- Citations:
  - `episodes/2026-07-13/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `episodes/2026-07-13/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08877.json`

### 4. Entity-Permutation Tests for Grounded RAG

- Seed papers: `arxiv-2607.09349`
- Priority: secondary
- Project shape: quick_probe
- Estimated effort: small
- Research question: Can entity-permutation metamorphic tests detect evidence-attribution failures in black-box RAG systems without requiring a gold answer for every domain question?
- Scenario: Before releasing a clinical RAG update, a hospital creates counterfactual twins of retrieved drug-evidence bundles: entity names are consistently replaced with opaque aliases, swapped only in the query, swapped only in documents, or permuted throughout the bundle. The system is checked for predictable changes in claims, citations, and abstention behavior.
- Why it is interesting: Many consequential grounding failures violate structural relationships even when the underlying domain answer is expensive to establish. Metamorphic testing could provide a cheap, repeatable release gate for attribution integrity, expose reliance on model priors rather than retrieved evidence, and generalize to domains where confusing the right fact with the wrong entity is more dangerous than ordinary hallucination.
- Serious version: Create an ontology-aware metamorphic testing framework that expresses invariance and equivariance contracts for entities, roles, quantities, dates, and citations. Calibrate which transformations preserve the relevant relation, measure false positives with expert adjudication, and develop coverage criteria for retrieval and generation pipelines. Extend the framework from clinical evidence to legal parties, financial instruments, and software dependencies, where authoritative gold answers are costly but relational consistency is still testable.
- Tractable first step: Construct counterfactual variants of 100 transparent drug-disease retrieval bundles using consistent renaming, query-only swaps, document-only swaps, and full relational permutations. Run several RAG pipelines, extract claim-to-entity and citation bindings, and compare metamorphic violation flags with blinded clinician judgments of attribution on the original and transformed cases.
- Citations:
  - `episodes/2026-07-13/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `episodes/2026-07-13/01_frontier_ml_roundup/audit/reviews/arxiv-2607.09349.json`

## Local Provenance

- `episodes/2026-07-13/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `episodes/2026-07-13/01_frontier_ml_roundup/audit/reviews/arxiv-2607.09532.json`
- `episodes/2026-07-13/01_frontier_ml_roundup/audit/reviews/arxiv-2607.09510.json`
- `episodes/2026-07-13/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08877.json`
- `episodes/2026-07-13/01_frontier_ml_roundup/audit/reviews/arxiv-2607.09492.json`
- `episodes/2026-07-13/01_frontier_ml_roundup/audit/reviews/arxiv-2607.09349.json`
- `episodes/2026-07-13/01_frontier_ml_roundup/audit/reviews/arxiv-2607.09024.json`
- `episodes/2026-07-13/01_frontier_ml_roundup/audit/reviews/arxiv-2607.09053.json`
