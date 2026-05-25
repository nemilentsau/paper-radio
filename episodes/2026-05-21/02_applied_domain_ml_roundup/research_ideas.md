# Research Ideas

## Episode

- Episode ID: episode-2026-05-21-02-applied-domain-ml-roundup
- Title: Applied-domain ML roundup
- Episode type: applied_domain_ml_roundup

## Ideas

### 1. Provenance Firebreaks for Agentic Labs

- Seed papers: `arxiv-2605.18407`, `arxiv-2605.18033`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: How can agentic scientific instruments prevent confident but wrong material labels, coordinates, device claims, or candidate nominations from becoming durable scientific provenance?
- Scenario: An autonomous materials lab where LLM agents, microscopes, robot handlers, XRD instruments, and probe stations all write into a shared lab record that later humans use to choose follow-up experiments, publish candidate materials, or fabricate devices.
- Why it is interesting: As scientific automation becomes more agentic, the lab notebook becomes part of the control system. The important failure is not only a failed robot action; it is an authoritative-looking record that contaminates later decisions. This is a research problem in scientific infrastructure, human trust, auditability, and epistemic safety for automated discovery systems.
- Serious version: Develop and evaluate a provenance architecture for agentic laboratories: evidence-linked sample records, uncertainty-bearing observations, explicit separation of raw measurements from agent interpretations, contradiction detection across instruments, versioned candidate claims, and human sign-off gates for irreversible downstream uses. The full version would test this in real or semi-real lab workflows, asking which record designs reduce silent propagation of wrong labels without destroying the efficiency gains of autonomy.
- Tractable first step: Build a lab-record simulator for a 2D-material or combinatorial-materials workflow, inject realistic label, coordinate, phase, and device-status errors, and compare several provenance schemas on whether downstream users can detect, quarantine, and correct the error before acting on it.
- Citations:
  - `episodes/2026-05-21/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.18407.json`
  - `data/reviews/arxiv-2605.18033.json`

### 2. Active Learning That Knows When Proxies Break

- Seed papers: `arxiv-2605.18033`, `arxiv-2605.19278`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can closed-loop ML systems learn when a cheap proxy is no longer decision-relevant, and reserve measurement budget for expensive endpoint validation before making high-consequence recommendations?
- Scenario: A materials-discovery loop that can cheaply measure structural or resistance proxies but must eventually decide whether to spend scarce budget on device-relevant switching, endurance, crystallization, or fabrication tests; analogous portfolio systems must decide when forecast metrics are inadequate for capital allocation.
- Why it is interesting: Many applied ML systems save time by optimizing intermediate signals. That is useful until the proxy becomes a substitute for the actual domain decision. A principled account of when to trust, test, or abandon a proxy would matter across autonomous labs, risk systems, clinical triage, and industrial monitoring.
- Serious version: Create a decision-endpoint active-learning framework where proxy measurements, endpoint measurements, and nomination decisions are modeled jointly. The system would optimize not just information gain or proxy improvement, but expected decision value under uncertainty about proxy-endpoint alignment. The full project would include theory, simulation, and at least one domain case study in materials, finance, medicine, or industrial inspection.
- Tractable first step: Construct synthetic proxy-endpoint landscapes with controllable mismatch, using materials-style composition spaces and finance-style model-selection objectives, then compare policies that optimize proxies directly against policies that buy endpoint measurements before nomination.
- Citations:
  - `episodes/2026-05-21/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.18033.json`
  - `data/reviews/arxiv-2605.19278.json`

### 3. Metric Discordance Dashboards

- Seed papers: `arxiv-2605.19278`, `arxiv-2605.18407`, `arxiv-2605.18033`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Do model-evaluation interfaces cause users to over-select proxy winners when forecast accuracy, ranking quality, endpoint utility, and failure risk disagree?
- Scenario: A deployment-review dashboard for a quant risk model, autonomous lab controller, or scientific agent where several candidate systems have conflicting scores: one wins point forecast loss, another wins ranking, another wins portfolio utility, and another has better auditability or fault recovery.
- Why it is interesting: Applied ML deployment often fails at the moment of interpretation, not at the moment of training. If the interface quietly promotes one metric as the default truth, users may mistake a proxy improvement for a better operational system. This is a concrete human-computer interaction and model-governance problem.
- Serious version: Design and test interfaces for metric-discordant model selection. The full project would combine dashboard design, behavioral experiments with technically trained users, and decision audits. It would measure whether users understand tradeoffs, notice regime-specific failures, demand endpoint validation, and avoid collapsing deployment decisions into a single leaderboard number.
- Tractable first step: Create a small interactive mock dashboard using anonymized model cards derived from the episode scenarios, randomize which metric is visually privileged, and test whether users choose different systems or report different confidence under each interface.
- Citations:
  - `episodes/2026-05-21/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.19278.json`
  - `data/reviews/arxiv-2605.18407.json`
  - `data/reviews/arxiv-2605.18033.json`

### 4. The Lab Scheduler as a Scientific Actor

- Seed papers: `arxiv-2605.18033`, `arxiv-2605.18407`
- Priority: secondary
- Project shape: focused_project
- Estimated effort: medium
- Research question: How do instrument latency, scheduling rules, and human approval bottlenecks shape what autonomous labs discover or fail to discover?
- Scenario: A mixed-instrument lab with slow XRD, fast resistance probing, robotic sample handling, occasional failed measurements, and limited human review time. The scheduler decides whether instruments operate synchronously, asynchronously, independently, or under one shared active-learning policy.
- Why it is interesting: Autonomous discovery systems allocate scarce measurement attention. Scheduling choices can create biased datasets, delayed corrections, and premature candidate claims. Treating the scheduler as part of the scientific method opens a richer evaluation target than sample efficiency alone.
- Serious version: Build an operations-aware benchmark for autonomous science where wall-clock time, queueing, instrument failures, maintenance, calibration, and human interventions are part of the evaluation. The aim would be to understand autonomous labs as measurement institutions, not just as Bayesian optimization loops.
- Tractable first step: Simulate a two-instrument campaign using the latency contrast from the materials setting, add realistic failure and calibration events, and compare how scheduling policies change endpoint nomination quality, instrument idle time, and false confidence.
- Citations:
  - `episodes/2026-05-21/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.18033.json`
  - `data/reviews/arxiv-2605.18407.json`

### 5. Graph Risk Models as Crowded Infrastructure

- Seed papers: `arxiv-2605.19278`
- Priority: secondary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: When graph-based risk models become product defaults, do they create shared fragility through stale topology, oversmoothing during stress, and correlated portfolio reallocations?
- Scenario: An asset manager or risk-platform vendor ships a weekly graph volatility model as the default input to portfolio construction. Multiple desks use the same graph-derived volatility forecasts for minimum-variance allocation, volatility targeting, and exposure limits during changing market regimes.
- Why it is interesting: A risk model is infrastructure once many decisions depend on it. Graph topology may look like a better representation of market structure while also becoming stale or nearly complete exactly when stress behavior matters. The deployment question is about institutional fragility, not just forecast MSE.
- Serious version: Study graph risk models as operational dependencies rather than isolated predictors. The full version would stress-test graph construction, macro-data lags, graph density shocks, turnover costs, liquidity, factor exposure, and common adoption across many simulated funds. It would ask whether graph models improve risk control or synchronize errors in ways that matter systemically.
- Tractable first step: Build a controlled backtest or agent-based simulation where several funds rebalance from the same graph-volatility signal, then shock graph topology and market regime to measure turnover, concentration, drawdowns, and divergence from simpler rolling-risk baselines.
- Citations:
  - `episodes/2026-05-21/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.19278.json`

## Local Provenance

- `episodes/2026-05-21/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.18407.json`
- `data/reviews/arxiv-2605.18033.json`
- `data/reviews/arxiv-2605.19278.json`
