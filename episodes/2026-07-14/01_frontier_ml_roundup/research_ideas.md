# Research Ideas

## Episode

- Episode ID: episode-2026-07-14-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-07-14
- Episode type: frontier_ml_roundup

## Ideas

### 1. A Learned Placement Policy for Machine Memory

- Seed papers: `arxiv-2607.11020`, `arxiv-2607.10526`, `arxiv-2607.11997`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can a long-lived AI system learn where to place each new piece of information—ephemeral context, provenance-preserving external memory, a task adapter, or model weights—using predicted reuse, uncertainty, contamination risk, and interference cost, and outperform any fixed storage policy?
- Scenario: A persistent enterprise assistant encounters user preferences, unverified claims, approved procedures, and reusable domain skills over thousands of interactions. For each item it must choose whether to discard it, stage it, commit it to an auditable store, encode it in an adapter, or consolidate it into weights, with later migration or rollback allowed.
- Why it is interesting: Persistent AI systems currently treat memory placement as an implementation detail, even though different storage surfaces create radically different failure modes. A successful placement policy would connect continual learning, agent governance, privacy, and systems cost, and could make durable learning both more useful and more reversible.
- Serious version: Build a multi-tier memory architecture with typed claims, provenance, confidence, scope, expiration, reversible commits, adapter isolation, and controlled consolidation into weights. Train a placement policy from counterfactual replays that expose the downstream utility and interference caused by each storage decision. Evaluate long sequences containing true facts, corrections, adversarial assertions, preferences, and skills across model families, measuring task utility, cross-domain contamination, catastrophic interference, retrieval and inference cost, auditability, and recovery after deletion or correction.
- Tractable first step: Construct a few-hundred-item continual-use stream from public QA, preference, and procedural tasks, and expose three real storage surfaces: session context, a provenance-tagged retrieval store, and LoRA adapters. Replay the same stream under fixed placement policies and an offline contextual-bandit policy trained on observed future utility and interference. This tests the core placement decision without requiring end-to-end weight consolidation.
- Citations:
  - `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.11020.json`
  - `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.10526.json`
  - `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.11997.json`

### 2. Evidence or Depth? A Joint Stopping Policy for Decision Agents

- Seed papers: `arxiv-2607.10203`, `arxiv-2607.10275`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can a decision agent jointly choose between acquiring external evidence, spending more internal computation, and acting now by estimating the expected reduction in decision regret per unit of cost?
- Scenario: A hematology decision-support agent faces partially revealed cases. At each step it may order a test with a monetary and time cost, invoke a deeper reasoning route, consult a specialist model, or commit to a diagnosis and treatment recommendation under a deadline.
- Why it is interesting: Most agent systems optimize retrieval and reasoning separately, although both are ways of buying uncertainty reduction. A joint policy could reveal when additional reasoning is worthless without new evidence, when a cheap test dominates a larger model, and when immediate action is justified—questions central to safe, cost-sensitive autonomy.
- Serious version: Develop a regret-aware meta-controller over external information acquisition and internal adaptive computation. The controller would maintain calibrated beliefs over decision-relevant hypotheses, estimate the value of each test or compute route, and optimize clinically weighted regret rather than answer accuracy. Validate against clinician test-order policies and across additional sequential domains such as incident response and equipment maintenance, including delayed evidence, unavailable tests, distribution shift, and asymmetric harms.
- Tractable first step: On a retrospective set of staged hematology cases with independently adjudicated treatment-changing facts and realistic test costs, compare request-all, fixed-checklist, model-chosen, and a learned value-of-information policy. Give every policy access to both a standard and a high-compute reasoning route, then measure decision regret, missed critical evidence, cost, and time rather than request count alone.
- Citations:
  - `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.10203.json`
  - `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.10275.json`

### 3. Scores Need a Search Budget

- Seed papers: `arxiv-2607.11022`, `arxiv-2607.11969`, `arxiv-2607.11997`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: How should an evaluation score be adjusted when the reported system was selected from many generators, checkpoints, thresholds, verifier interactions, or random restarts using feedback from the same evaluation surface?
- Scenario: A lab compares a coding agent, a time-series anomaly detector, and a merged adapter. Each headline result is the best outcome found after a different amount and type of search, so the nominal scores hide unequal opportunities to exploit evaluator quirks.
- Why it is interesting: Evaluation is increasingly part of the optimization loop, making a score inseparable from how aggressively it was searched. A selection-budget accounting standard would make results comparable across labs, expose evaluator exploitability before deployment, and provide a practical alternative to pretending that a test set remained untouched.
- Serious version: Define an effective selection budget for adaptive evaluation and derive search-adjusted utility estimates or certificates that remain interpretable after repeated evaluator-guided optimization. Combine adaptive-data-analysis bounds, nested holdouts, and explicit exploit generators; report a score-versus-search curve rather than a single maximum. Test whether the resulting protocol predicts performance on untouched tasks and independent operational endpoints better than conventional leaderboards across code verification, anomaly detection, and model merging.
- Tractable first step: Choose one public coding benchmark and one public anomaly-detection benchmark, vary only the number of candidate programs or score generators, restarts, and thresholds available to the selector, and measure how the apparent gain grows while untouched-holdout utility stays fixed. Fit and preregister a simple search-budget correction, then test it on new tasks.
- Citations:
  - `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.11022.json`
  - `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.11969.json`
  - `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.11997.json`

### 4. Learning Risk Without Learning Who Could Be Observed

- Seed papers: `arxiv-2607.10466`
- Priority: secondary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can delayed-outcome predictors be trained to separate event risk from label observability when acquisition time, follow-up opportunity, and genuine calendar drift are all encoded in the input?
- Scenario: A multi-site registry predicts five-year cancer, loan-default, or equipment-failure risk from records collected under rolling administrative cutoffs. Newer records have less chance to reveal outcomes, while the real event process and data-collection technology also change over calendar time.
- Why it is interesting: Administrative time is not merely a nuisance feature: it governs whether labels can exist. Separating risk from observability could improve medical, financial, and reliability models wherever outcomes arrive late, while clarifying when temporal invariance is impossible because the underlying process truly changes.
- Serious version: Develop an observability-separable learning objective with explicit latent variables for event occurrence, documentation, and administrative follow-up. Use multiple ascertainment snapshots or sites with different cutoffs as environments, enforce invariance of biological or operational risk while preserving genuine temporal drift, and produce an audit certificate showing which prediction is attributable to observability. Establish identification conditions and failure cases, then evaluate external-time and external-site calibration and decision utility.
- Tractable first step: Use several open delayed-outcome datasets with historical snapshots or simulated ascertainment layers. Compare ordinary survival training with a simple two-head model that predicts event risk and observation propensity separately, using cutoff shifts as environments. Test recovery of known risk under controlled leakage and calibration on a later fully ascertained cohort.
- Citations:
  - `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.10466.json`

### 5. The Pragmatic Signal Lost in Polite Rewriting

- Seed papers: `arxiv-2607.11749`
- Priority: secondary
- Project shape: quick_probe
- Estimated effort: tiny
- Research question: Do AI tone rewrites preserve propositional content while distorting recipients' inferences about urgency, confidence, commitment, authority, and relationship intent?
- Scenario: A workplace email assistant rewrites requests, apologies, escalations, and status updates into playful or professional styles. Recipients must decide how quickly to respond, whether the sender is certain, and whether the message constitutes a promise, warning, or tentative suggestion.
- Why it is interesting: Language carries operational meaning beyond factual semantics. If writing assistants systematically smooth away uncertainty, urgency, or accountability, they can degrade coordination even when engagement metrics and literal meaning appear unchanged. Pragmatic preservation could become a concrete safety objective for communication tools.
- Serious version: Run a message-level factorial field study that separately randomizes subject line, preview text, and body style while preserving factual content. Measure blinded human judgments of pragmatic meaning, downstream work quality, escalation, response appropriateness, trust, and relationship effects, not just opens and replies. Use the results to train or constrain a rewrite model to preserve a vector of pragmatic signals and to abstain when style changes would alter consequential intent.
- Tractable first step: Create a preregistered paired-perception study using de-identified workplace drafts and several content-preserving rewrites. Ask recipients to infer urgency, certainty, accountability, power relation, and requested action before revealing the original. Estimate systematic distortion by rewrite style and message type, with human-edited and neutral-model rewrites as controls.
- Citations:
  - `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.11749.json`

## Local Provenance

- `episodes/2026-07-14/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.11020.json`
- `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.10466.json`
- `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.10203.json`
- `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.11022.json`
- `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.11969.json`
- `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.11368.json`
- `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.11997.json`
- `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.10275.json`
- `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.10526.json`
- `episodes/2026-07-14/01_frontier_ml_roundup/audit/reviews/arxiv-2607.11749.json`
