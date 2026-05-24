# Research Ideas

## Episode

- Episode ID: episode-2026-05-21-02-applied-domain-ml-roundup
- Title: Applied-domain ML roundup
- Episode type: applied_domain_ml_roundup

## Small Follow-Up Ideas

### 1. Decision-Grade Provenance

- Seed papers: `arxiv-2605.18407`, `arxiv-2605.18033`
- Priority: primary
- Estimated effort: small
- Angle: Autonomous systems do not merely make predictions; they leave records that later users may treat as facts. A material label, phase-abundance vector, flake coordinate, device assembly record, or portfolio risk estimate can become more consequential because it is durable, searchable, and reused.
- Concrete follow-up: Make a compact 'decision-grade provenance' checklist using Qumus and MAD. Pick 12 record types, such as material identity, chip location, flake mask, transfer step, NMF component, resistance point, and candidate composition. For each, mark who or what created it, what could make it false, whether it is reversible, and what evidence would justify downstream trust.
- Why it is interesting: It turns provenance from a generic logging virtue into a concrete research object: which records are safe as notes, which are safe as evidence, and which become dangerous when reused as ground truth. That matters for autonomous labs, scientific databases, and any agent system that produces durable operational state.
- Not just fixing the paper: This is not a request to rerun Qumus with fault injection or MAD with better baselines. It studies the status of records created by autonomous workflows and asks when a logged artifact becomes trustworthy enough to drive later decisions.
- Citations:
  - `episodes/2026-05-21/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.18407.json`
  - `data/reviews/arxiv-2605.18033.json`

### 2. Proxy-to-Action Contracts

- Seed papers: `arxiv-2605.18407`, `arxiv-2605.18033`, `arxiv-2605.19278`
- Priority: primary
- Estimated effort: tiny
- Angle: Across these papers, the key object is not the proxy metric itself but the translation contract between proxy and action. A flake-area goal, high amorphous resistance, or low predicted volatility only matters after someone decides what action it authorizes.
- Concrete follow-up: Create a one-page matrix with rows for Qumus, MAD, and the graph-volatility paper. Columns: proxy, intended action, irreversible cost, hidden assumption, smallest falsifying observation, and safer intermediate action. Then add three examples from another domain to test whether the matrix generalizes.
- Why it is interesting: It gives applied ML researchers a practical vocabulary for inspecting where evaluation metrics enter real workflows. The same proxy can be harmless as a search heuristic and risky as an authorization rule.
- Not just fixing the paper: It does not add missing baselines or demand endpoint validation from the original authors. It abstracts the handoff between model output and domain action, which can be studied even before full-scale validation exists.
- Citations:
  - `episodes/2026-05-21/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.18407.json`
  - `data/reviews/arxiv-2605.18033.json`
  - `data/reviews/arxiv-2605.19278.json`

### 3. When Graphs Become Fog

- Seed papers: `arxiv-2605.19278`
- Priority: primary
- Estimated effort: small
- Angle: The finance paper's graph-density observation suggests a broader representation failure: relationship models may become least discriminative exactly when relationships become most important. In stress regimes, message passing can collapse into everyone-talking-to-everyone smoothing.
- Concrete follow-up: Build a toy simulation with 100 assets, sector blocks, and three regimes: normal sparse correlations, crisis near-complete correlations, and post-crisis stale correlations. Run a simple graph smoothing or one-layer message-passing update and measure when node embeddings lose cross-sectional rank information.
- Why it is interesting: It isolates a failure mode that applies beyond stock volatility: graph models can lose useful local distinctions when the graph becomes too dense or too synchronized. That matters for finance, epidemiology, supply chains, and any setting where stress creates global coupling.
- Not just fixing the paper: This is not a replication with better portfolio baselines or longer market history. It is a toy probe of a structural pathology in graph representations under regime stress.
- Citations:
  - `episodes/2026-05-21/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.19278.json`

### 4. Material Identity as a State Machine

- Seed papers: `arxiv-2605.18407`, `arxiv-2605.18033`
- Priority: primary
- Estimated effort: tiny
- Angle: Qumus and MAD both show that 'what is this sample?' is not a static classification problem. Identity changes through handling, annealing, exfoliation, transfer, measurement, and interpretation; the research object is a state trajectory, not a label.
- Concrete follow-up: Sketch two material-identity state machines: one for a Qumus-style flake-to-device workflow and one for a MAD-style composition-to-phase-property workflow. Mark which transitions create a new entity, which only add evidence, and which require a human or instrument to certify identity.
- Why it is interesting: It makes a subtle lab-automation issue explicit: many scientific errors are identity-management errors disguised as perception, control, or modeling errors. A clear state model could improve lab databases, autonomous experiment controllers, and audit workflows.
- Not just fixing the paper: It is not about improving flake detectors, NMF components, or GP acquisition. It reframes the shared lab problem as identity tracking across physical transformations.
- Citations:
  - `episodes/2026-05-21/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.18407.json`
  - `data/reviews/arxiv-2605.18033.json`

### 5. Latency Mismatch in Applied ML

- Seed papers: `arxiv-2605.18407`, `arxiv-2605.18033`, `arxiv-2605.19278`
- Priority: secondary
- Estimated effort: tiny
- Angle: MAD's slow XRD versus fast resistance and Qumus's slow physical manipulation versus fast agent planning expose a common control problem: the model can update faster than the evidence that would make an action trustworthy. Finance has a parallel version when weekly forecasts update faster than regime truth becomes knowable.
- Concrete follow-up: Write a small taxonomy of latency mismatches with three categories: fast proxy and slow truth, fast controller and slow physical recovery, and fast rebalance and slow regime confirmation. For each paper, identify one action that should be delayed, one that can be automated immediately, and one that should trigger evidence collection.
- Why it is interesting: It highlights a systems issue that standard ML metrics often miss: timing determines whether information is useful, stale, premature, or dangerous. This is relevant to autonomous labs, trading systems, robotics, and medical triage.
- Not just fixing the paper: It does not ask any paper to add a missing experiment. It extracts a timing pattern across domains and turns it into a lightweight design diagnostic for applied ML workflows.
- Citations:
  - `episodes/2026-05-21/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.18407.json`
  - `data/reviews/arxiv-2605.18033.json`
  - `data/reviews/arxiv-2605.19278.json`

## Backlog Ideas

### 1. Autonomous Lab Incident Corpus

- Seed papers: `arxiv-2605.18407`, `arxiv-2605.18033`
- Why deprioritized: A corpus of near-misses, mislabeled samples, failed transfers, bad probe contacts, and instrument-idling episodes would be extremely valuable for evaluating autonomous labs. It is deprioritized because it needs access to real lab logs or interviews, and a lightweight version would mostly invent a taxonomy without enough evidence.
- Citations:
  - `episodes/2026-05-21/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.18407.json`
  - `data/reviews/arxiv-2605.18033.json`

### 2. Cross-Domain Decision Validation Atlas

- Seed papers: `arxiv-2605.18407`, `arxiv-2605.18033`, `arxiv-2605.19278`
- Why deprioritized: A serious atlas comparing validation endpoints across robotics, materials, finance, medicine, and climate would be useful, but it needs many more cases and domain-specific validation norms. With only this episode's three papers, it would risk becoming a slogan about proxy metrics.
- Citations:
  - `episodes/2026-05-21/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.18407.json`
  - `data/reviews/arxiv-2605.18033.json`
  - `data/reviews/arxiv-2605.19278.json`

### 3. Tradable Universe Memory Audit

- Seed papers: `arxiv-2605.19278`
- Why deprioritized: Studying how survivorship, index membership changes, delistings, borrow constraints, and stale constituents alter ML portfolio claims is valuable, but doing it properly requires historical constituent data and careful backtest infrastructure. That exceeds a one-to-three day follow-up unless the dataset already exists locally.
- Citations:
  - `episodes/2026-05-21/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.19278.json`

## Local Provenance

- `episodes/2026-05-21/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.18407.json`
- `data/reviews/arxiv-2605.18033.json`
- `data/reviews/arxiv-2605.19278.json`
