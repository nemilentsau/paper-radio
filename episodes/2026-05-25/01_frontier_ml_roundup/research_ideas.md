# Research Ideas

## Episode

- Episode ID: episode-2026-05-25-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-05-25
- Episode type: frontier_ml_roundup

## Ideas

### 1. Verifier-Ledger Interfaces for Agentic Work

- Seed papers: `arxiv-2605.23574`, `arxiv-2605.23243`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can verified-workflow agents be designed around an explicit progress ledger that separates model reasoning from unit acceptance, duplicate suppression, proof evidence, and finalization, and does that improve reliability across nontrivial count-goal tasks beyond ordinary prompt scaffolding?
- Scenario: A small workflow runtime for agentic backlog work: repository artifact collection, evidence-backed bug triage, and authorized web-security probes all expose the same external ledger API with accepted units, rejected units, duplicate keys, proof attachments, remaining targets, and finalization guards.
- Why it is interesting: Many practical agent failures are not failures of language ability but failures of operational state: what has been accepted, what remains, what evidence proves it, and when the system may stop. Treating that state as a first-class interface could turn agent reliability from a prompt-engineering problem into a workflow-systems problem with reusable invariants.
- Serious version: Build a ledger-first agent runtime where every proposed work unit must be submitted with a typed idempotency key, evidence bundle, verifier result, provenance trail, and finalization precondition. The research contribution would not be another benchmark repair, but an interface contract for reliable agentic workflows: which state belongs outside the model, which verifier signals should be shown back to the model, when proof gates should block progress, and how these choices affect completion, false positives, duplicate work, and operator trust across domains. The full version would compare several ledger APIs across software maintenance, data cleanup, security triage, and research-assistant tasks, including partial or delayed verification where real systems do not provide instant binary acceptance.
- Tractable first step: Implement a lightweight ledger wrapper for two local tasks that already have checkers: one count-based repository collection task and one evidence-backed vulnerability or bug-triage task. Compare a normal agent prompt, a visible checklist, and the ledger API on completion rate, duplicate rate, false finalization, and evidence quality under the same budget.
- Citations:
  - `episodes/2026-05-25/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.23574.json`
  - `data/reviews/arxiv-2605.23243.json`

### 2. Deployment-Shadow Objectives for Automated ML Engineering

- Seed papers: `arxiv-2605.23215`, `arxiv-2605.23857`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can optimization proposals from ML agents be evaluated by a deployment-shadow objective that prices end-to-end workload effects, maintenance cost, hardware transfer, and regression risk rather than isolated benchmark speed or average downstream score?
- Scenario: A shadow acceptance pipeline for model-serving and model-training teams: candidate Triton/CUDA kernels or pretraining-distillation recipes are replayed against real workload traces, hardware profiles, cost budgets, and downstream regression suites before they can become production defaults.
- Why it is interesting: Automated optimization systems increasingly propose changes that look good in narrow harnesses but can fail when interfaces, workloads, hardware, or downstream tasks change. A deployment-shadow objective would make the acceptance criterion resemble the actual engineering decision and could reduce proxy wins that do not survive production constraints.
- Serious version: Define a deployment-shadow objective for ML-systems optimization that combines local performance, end-to-end throughput or training efficiency, correctness tolerance, workload coverage, hardware portability, operational cost, and task-specific regressions. For kernel agents, this means moving from isolated operator speedups to service-level acceptance under captured tensors and distributed execution. For distillation, it means moving from oracle alpha and average benchmark deltas to a compute-accounted decision rule under held-out downstream risk. The broader contribution would be a general evaluation pattern for automated ML engineering: candidate optimizers should be judged by the decision they would change in a real stack, not by the easiest proxy they can improve.
- Tractable first step: Create a small shadow-evaluation harness for one family of serving kernels or distillation runs. Report how candidate rankings change when the score includes local metric, end-to-end replay, cost, and regression penalties rather than the paper-style primary metric alone.
- Citations:
  - `episodes/2026-05-25/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.23215.json`
  - `data/reviews/arxiv-2605.23857.json`

### 3. Position, Recency, or Distractor? A Long-Context Failure Probe

- Seed papers: `arxiv-2605.23170`
- Priority: primary
- Project shape: quick_probe
- Estimated effort: small
- Research question: Do long-context failures arise more from absolute position, recency, distractor similarity, or instruction salience, and can a simple causal probe distinguish these mechanisms without building a new benchmark suite?
- Scenario: A controlled prompt laboratory where the same reasoning item is placed at several depths inside contexts made of unrelated prose, same-domain solved examples, near-miss distractors, tables, and indexed document sections, with salience markers independently varied.
- Why it is interesting: Aggregate long-context scores do not tell users why a model fails. A mechanism-facing probe can distinguish failures that need architecture work from failures that can be mitigated by document layout, retrieval placement, or prompt-interface design.
- Serious version: Develop a compact causal diagnostic for long-context reasoning failures that estimates separate effects for target depth, distance from the answer position, distractor semantic overlap, answer-form overlap, and explicit salience cues. The valuable output would be a mechanism-facing report card rather than another aggregate score: one model might be recency-limited, another might be vulnerable to same-domain worked examples, and another might recover when the target is indexed or repeated. This could inform model-card disclosure, prompt design, retrieval placement, and long-context architecture evaluation.
- Tractable first step: Run a factorial mini-study with 40 to 60 newly written reasoning questions, four target positions, two filler types, and two salience formats on a few accessible models. Fit a simple model that estimates which factor explains the largest error increase for each model.
- Citations:
  - `episodes/2026-05-25/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.23170.json`

### 4. Strategic Measurement for Model Leaderboards

- Seed papers: `arxiv-2605.23628`, `arxiv-2605.23362`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can evaluation systems be designed to jointly optimize manipulation robustness, statistical uncertainty, and judge validity rather than treating leaderboard aggregation and judge-budget allocation as separate problems?
- Scenario: A public model leaderboard that combines multi-task benchmark scores, repeated LLM-judge evaluations, hidden or semi-private tasks, per-task uncertainty, judge cost, and strategic submitters who can tune on selected tasks or exploit predictable judges.
- Why it is interesting: Leaderboards are institutions, not just spreadsheets. Their aggregation rules, task visibility, judge allocation, and uncertainty reporting shape incentives for model developers and determine which systems look credible to users.
- Serious version: Formulate leaderboard evaluation as a strategic measurement problem: tasks are manipulable signals, judges are biased and noisy sensors, and the aggregator must allocate budget while preserving ranking validity. The full project would compare aggregation rules, hidden-task sampling policies, judge allocation algorithms, and bias-calibrated annotator models under simulated and historical leaderboard dynamics. A strong result would characterize tradeoffs: a rule can be robust to task-count manipulation but fragile to model-set churn, or statistically efficient but invalid when judge bias is correlated with model style.
- Tractable first step: Build a simulation from an existing score matrix plus synthetic judge outputs. Compare arithmetic mean, mean win rate, uncertainty-weighted aggregation, and variance-adaptive judging under attacks that improve selected tasks, add near-duplicate models, or exploit a biased cheap judge.
- Citations:
  - `episodes/2026-05-25/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.23628.json`
  - `data/reviews/arxiv-2605.23362.json`

### 5. Register-Controlled Multilingual Bias Audits

- Seed papers: `arxiv-2605.23825`, `arxiv-2605.23362`
- Priority: secondary
- Project shape: focused_project
- Estimated effort: small
- Research question: Can multilingual political or normative model audits separate language effects, register effects, and post-training effects using paired prompts and calibration anchors rather than relying on raw forced-choice preference shifts?
- Scenario: A multilingual audit kit for policy-sensitive model behavior: each scenario is rendered in literal translation, professional localized translation, register-controlled translation, and anonymized country form, with calibration questions whose expected answer distribution is estimated from human or expert panels.
- Why it is interesting: Multilingual bias audits can easily mistake translation style or answer-format compliance for political preference. A register-controlled design would make sensitive model behavior claims more interpretable and reduce false causal stories about where the behavior originated.
- Serious version: Create an audit design that treats language, register, named entities, compliance, and judge calibration as separate measurement variables. Instead of asking whether a model is simply pro-country or anti-country, the audit would estimate how much of a preference shift comes from the language of the prompt, the discourse style of the translation, the identities named in the scenario, the chat template, and evaluator scoring bias. The serious version would include staged model checkpoints where available, human calibration panels, and bias-aware judge aggregation for free-response explanations.
- Tractable first step: Take a small set of geopolitical or policy scenarios and produce literal, professional, and style-matched translations. Test a few open models on forced-choice and short-answer formats, then estimate whether preference shifts track language identity or translation register more strongly.
- Citations:
  - `episodes/2026-05-25/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.23825.json`
  - `data/reviews/arxiv-2605.23362.json`

## Local Provenance

- `episodes/2026-05-25/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.23574.json`
- `data/reviews/arxiv-2605.23215.json`
- `data/reviews/arxiv-2605.23170.json`
- `data/reviews/arxiv-2605.23628.json`
- `data/reviews/arxiv-2605.23825.json`
- `data/reviews/arxiv-2605.23243.json`
- `data/reviews/arxiv-2605.23857.json`
- `data/reviews/arxiv-2605.23362.json`
