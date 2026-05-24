# Research Ideas

## Episode

- Episode ID: episode-2026-05-20-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-05-20
- Episode type: frontier_ml_roundup

## Small Follow-Up Ideas

### 1. The Evidence-Surface Ledger

- Seed papers: `arxiv-2605.20176`, `arxiv-2605.20167`, `arxiv-2605.20174`
- Priority: primary
- Estimated effort: small
- Angle: Many model evaluations silently reward wider access to evidence rather than better reasoning. Treat each task setting as an information budget with dimensions like time horizon, source type, tool specialization, label vocabulary access, and post-cutoff risk.
- Concrete follow-up: Make a one-page evidence-surface ledger and fill it for 15 task conditions across ClinSeekAgent, HaorFloodAlert, and AUDITS. Flag which reported gains could plausibly come from extra evidence, cleaner evidence, or specialized evidence tools.
- Why it is interesting: It gives researchers a compact way to separate capability from access. That distinction matters in clinical, disaster, and forensic settings where information privileges can masquerade as intelligence.
- Not just fixing the paper: This does not rerun any benchmark or add a missing baseline. It creates a reusable audit vocabulary for comparing how task setups allocate information.
- Citations:
  - `episodes/2026-05-20/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.20176.json`
  - `data/reviews/arxiv-2605.20167.json`
  - `data/reviews/arxiv-2605.20174.json`

### 2. Commit Rules Are The Real Agent Architecture

- Seed papers: `arxiv-2605.20173`, `arxiv-2605.20172`, `arxiv-2605.20176`
- Priority: primary
- Estimated effort: tiny
- Angle: The stochastic-deterministic boundary and symbolic planning constraints point to the same design question: when should a system turn uncertain proposals into durable world changes? The interesting object is the commit rule, not the model.
- Concrete follow-up: Pick three workflows: clinical evidence retrieval, grid reconfiguration, and contract renewal. For each, write the proposer, verifier, commit artifact, reject signal, and rollback path in a five-row table.
- Why it is interesting: It converts vague agent safety language into operational design objects that can be inspected before deployment: who can commit, what must be verified, and what becomes irreversible.
- Not just fixing the paper: It is not an empirical validation of the agent-architecture paper. It bridges agent runtime design with symbolic constraint systems to produce a small governance artifact.
- Citations:
  - `data/reviews/arxiv-2605.20173.json`
  - `data/reviews/arxiv-2605.20172.json`
  - `data/reviews/arxiv-2605.20176.json`

### 3. Token Accountability Map

- Seed papers: `arxiv-2605.20170`, `arxiv-2605.20182`, `arxiv-2605.20177`, `arxiv-2605.20164`
- Priority: primary
- Estimated effort: tiny
- Angle: KoRe graph tokens and EEG microstate tokens both compress structured worlds into discrete symbols, but their trust claims differ: graph tokens compress explicit facts, while EEG tokens compress latent physiological patterns. A taxonomy of token accountability could clarify when discrete representations are inspectable versus merely convenient.
- Concrete follow-up: Create a 2x3 matrix with axes explicit-to-latent source structure and recoverable-to-nonrecoverable semantics. Place KoRe, EEG microstates, visual perception labels, tokenizer vocabularies, and rubric criteria in the matrix with one failure mode each.
- Why it is interesting: Discrete tokens are increasingly used as bridges between messy data and model reasoning. This map asks whether those tokens carry auditable meaning or only improve downstream scores.
- Not just fixing the paper: It does not test KoRe or EEG with stronger baselines. It reframes both as cases in a broader representational accountability problem.
- Citations:
  - `data/reviews/arxiv-2605.20170.json`
  - `data/reviews/arxiv-2605.20182.json`
  - `data/reviews/arxiv-2605.20177.json`

### 4. Where The Judge Enters The System

- Seed papers: `arxiv-2605.20164`, `arxiv-2605.20177`, `arxiv-2605.20176`, `arxiv-2605.20174`
- Priority: primary
- Estimated effort: small
- Angle: Several papers outsource key judgments to models: rubric scoring, perception-error diagnosis, clinical teacher trajectories, and benchmark labels. The question is not whether model judges are bad, but which decisions become institutional defaults when judges are embedded upstream of training or evaluation.
- Concrete follow-up: Build a judge-dependence map for four papers. For each model-mediated judgment, mark whether it affects data creation, reward assignment, evaluation, error analysis, or deployment interpretation.
- Why it is interesting: Model-mediated judgment is becoming infrastructure. Mapping where it enters reveals whether a paper is using a judge as a measurement tool, a data generator, a reward function, or a hidden policy authority.
- Not just fixing the paper: This is not a judge-noise ablation or a human-evaluation replacement. It is a structural audit of where judgment affects the research pipeline.
- Citations:
  - `data/reviews/arxiv-2605.20164.json`
  - `data/reviews/arxiv-2605.20177.json`
  - `data/reviews/arxiv-2605.20176.json`
  - `data/reviews/arxiv-2605.20174.json`

### 5. Proxy Worlds, Not Just Datasets

- Seed papers: `arxiv-2605.20174`, `arxiv-2605.20167`, `arxiv-2605.20182`
- Priority: primary
- Estimated effort: small
- Angle: AUDITS, HaorFloodAlert, and EEG tokenization all show that a dataset can become a proxy world with its own physics: masks, SAR labels, subject splits, synthetic history, and channel choices define what counts as reality. A useful follow-up is to name those proxy-world assumptions explicitly.
- Concrete follow-up: Write a compact proxy-world card for each dataset: what is treated as ground truth, what is synthetic, what is temporally or spatially constrained, what real-world mechanism is absent, and what artifact a model might learn.
- Why it is interesting: It sharpens dataset criticism without stopping at generic 'synthetic data' warnings. The card format helps compare very different domains by the assumptions their datasets bake in.
- Not just fixing the paper: It does not expand AUDITS, relabel SAR floods, or redo EEG splits. It produces a portable dataset-reading exercise.
- Citations:
  - `data/reviews/arxiv-2605.20174.json`
  - `data/reviews/arxiv-2605.20167.json`
  - `data/reviews/arxiv-2605.20182.json`

## Backlog Ideas

### 1. Evidence-Surface Simulator

- Seed papers: `arxiv-2605.20176`, `arxiv-2605.20174`, `arxiv-2605.20167`
- Why deprioritized: Interesting but likely larger than a one-to-three day probe: building even a toy simulator where agents can trade off evidence cost, latency, privilege, and accuracy would require designing tasks, policies, and scoring rules.
- Citations:
  - `data/reviews/arxiv-2605.20176.json`
  - `data/reviews/arxiv-2605.20174.json`
  - `data/reviews/arxiv-2605.20167.json`

### 2. Runtime Control Pattern Atlas

- Seed papers: `arxiv-2605.20173`, `arxiv-2605.20172`, `arxiv-2605.20179`
- Why deprioritized: A full atlas across LLM agents, symbolic planners, and inference schedulers could become a useful taxonomy, but doing it well would require surveying many systems beyond this episode.
- Citations:
  - `data/reviews/arxiv-2605.20173.json`
  - `data/reviews/arxiv-2605.20172.json`
  - `data/reviews/arxiv-2605.20179.json`

### 3. Discrete Tokens Across Modalities

- Seed papers: `arxiv-2605.20170`, `arxiv-2605.20182`, `arxiv-2605.20177`
- Why deprioritized: A cross-domain theory of learned discrete tokens for graphs, EEG, and vision would be valuable, but it risks becoming a broad survey rather than a compact follow-up unless narrowed aggressively.
- Citations:
  - `data/reviews/arxiv-2605.20170.json`
  - `data/reviews/arxiv-2605.20182.json`
  - `data/reviews/arxiv-2605.20177.json`

## Local Provenance

- `episodes/2026-05-20/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.20164.json`
- `data/reviews/arxiv-2605.20167.json`
- `data/reviews/arxiv-2605.20170.json`
- `data/reviews/arxiv-2605.20172.json`
- `data/reviews/arxiv-2605.20173.json`
- `data/reviews/arxiv-2605.20174.json`
- `data/reviews/arxiv-2605.20176.json`
- `data/reviews/arxiv-2605.20177.json`
- `data/reviews/arxiv-2605.20179.json`
- `data/reviews/arxiv-2605.20182.json`
