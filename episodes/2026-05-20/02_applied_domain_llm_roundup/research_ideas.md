# Research Ideas

## Episode

- Episode ID: episode-2026-05-20-02-applied-domain-llm-roundup
- Title: Applied-domain LLM roundup
- Episode type: applied_domain_llm_roundup

## Small Follow-Up Ideas

### 1. Proxy-To-Product Breakpoint Cards

- Seed papers: `arxiv-2605.19677`, `arxiv-2605.19747`, `arxiv-2605.20158`, `arxiv-2605.20176`
- Priority: primary
- Estimated effort: small
- Angle: Applied ML papers often validate the easiest measurable proxy, while the first real-world failure occurs one or two steps downstream. The non-obvious move is to catalog the first product or decision breakpoint, not the headline metric.
- Concrete follow-up: Create one-page breakpoint cards for cryomicroneedles, NMC811 diffusion, CXR attribution, and clinical evidence-seeking. For each, fill in: validated proxy, claimed workflow step, first downstream failure, who would notice it, and the cheapest early warning signal.
- Why it is interesting: It turns a vague complaint about surrogate metrics into a reusable diagnostic artifact for applied ML. The same card format can compare wet-lab optimization, clinical agents, medical explainability, and simulation workflows without pretending they share the same domain science.
- Not just fixing the paper: This does not add a missing endpoint or baseline to any one paper. It studies the structure of proxy failure across domains and asks where evidence stops being decision-relevant.
- Citations:
  - `episodes/2026-05-20/02_applied_domain_llm_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.19677.json`
  - `data/reviews/arxiv-2605.19747.json`
  - `data/reviews/arxiv-2605.20158.json`
  - `data/reviews/arxiv-2605.20176.json`

### 2. Information Surface Ledger

- Seed papers: `arxiv-2605.20098`, `arxiv-2605.20176`
- Priority: primary
- Estimated effort: small
- Angle: Clinical agents and fact-checking argument systems expose a deeper confound: a system can look more capable because it has a larger information surface, not because it reasons better over the same evidence.
- Concrete follow-up: Build an information-surface ledger for 20 tasks drawn from public clinical QA, EHR-agent, or fact-checking examples. Mark whether the answer is available from curated context, raw records, specialized tools, web search, label-vocabulary lookup, or generated arguments without evidence.
- Why it is interesting: It gives researchers a compact way to distinguish evidence acquisition, tool privilege, label discovery, and reasoning. This matters for any agent benchmark where task success can come from changing what the model is allowed to see.
- Not just fixing the paper: It is not a no-browser or retrieval-only ablation of ClinSeekAgent, and it is not adding retrieval to the argumentation verifier. It is a portable audit vocabulary for evidence access itself.
- Citations:
  - `data/reviews/arxiv-2605.20098.json`
  - `data/reviews/arxiv-2605.20176.json`
  - `episodes/2026-05-20/02_applied_domain_llm_roundup/notebooklm_bundle/research_dossier.md`

### 3. Faithful But Ungrounded

- Seed papers: `arxiv-2605.20098`, `arxiv-2605.20158`, `arxiv-2605.20025`
- Priority: primary
- Estimated effort: tiny
- Angle: Procedural faithfulness and external grounding are different properties. An argumentation verifier can be faithful to its generated argument graph while factually ungrounded; a CXR attribution map can overlap a causal box without proving clinical usefulness.
- Concrete follow-up: Make a 2x2 grid with axes of procedural faithfulness and external grounding. Populate it with 25 examples: claim-verification explanations, CXR heatmaps, generated research reports, chain-of-thought rationales, and source-citing RAG answers. For each, write one sentence on what the artifact licenses a user to trust.
- Why it is interesting: It clarifies a common interpretability trap: an explanation can honestly reflect a system's process while still failing to connect to the world. That distinction is useful across medical imaging, claim verification, and research automation.
- Not just fixing the paper: This is not an explanation-quality benchmark or a new attribution method. It is a conceptual bridge that separates two meanings of trust that are often collapsed in evaluations.
- Citations:
  - `data/reviews/arxiv-2605.20098.json`
  - `data/reviews/arxiv-2605.20158.json`
  - `episodes/2026-05-20/02_applied_domain_llm_roundup/notebooklm_bundle/research_dossier.md`

### 4. Irreversibility-Aware Human Checkpoints

- Seed papers: `arxiv-2605.19677`, `arxiv-2605.20025`, `arxiv-2605.20176`
- Priority: primary
- Estimated effort: small
- Angle: The important human-in-the-loop question is not simply how often humans intervene, but whether the intervention occurs before an irreversible or expensive domain commitment.
- Concrete follow-up: Pick three workflows: formulation selection, autonomous research execution, and clinical evidence-seeking. For each, draw a decision timeline and tag steps by reversibility, uncertainty, cost of error, and whether a human can inspect the evidence quickly. Derive a minimal pause policy from those tags.
- Why it is interesting: It reframes human oversight as a scheduling problem over workflow commitments. That is more precise than generic calls for expert review and can inform agent design, lab automation, and clinical decision support.
- Not just fixing the paper: It does not rerun AutoResearchClaw with different checkpoints or add expert validation to ClinSeekAgent. It abstracts a decision-theoretic oversight pattern from several applied workflows.
- Citations:
  - `data/reviews/arxiv-2605.19677.json`
  - `data/reviews/arxiv-2605.20025.json`
  - `data/reviews/arxiv-2605.20176.json`

### 5. Behavioral Model Type Risk

- Seed papers: `arxiv-2605.19674`
- Priority: primary
- Estimated effort: tiny
- Angle: Strategic classification assumes a model of how people respond to rules. The small but sharp question is how institutional policy changes when the assumed behavioral model is wrong in type, not just in parameter value.
- Concrete follow-up: Create a toy threshold classifier with three non-prospect behavioral archetypes: avoidant applicants who opt out, rumor-followers who change the wrong feature, and broker-assisted applicants who coordinate on one manipulable feature. Trace whether each archetype creates over-defense, under-defense, or welfare-harm incentives.
- Why it is interesting: It makes the social assumption inside strategic classification visible. A policy can be mathematically coherent under one user model and harmful under another, even before fairness law or institutional constraints enter.
- Not just fixing the paper: This is not a bounded-rational baseline for Pro-SF. It is a toy policy-risk probe about model-class misspecification and the incentives created by guessing human behavior.
- Citations:
  - `data/reviews/arxiv-2605.19674.json`
  - `episodes/2026-05-20/02_applied_domain_llm_roundup/notebooklm_bundle/research_dossier.md`

## Backlog Ideas

### 1. Prospective Human Workflow Trials

- Seed papers: `arxiv-2605.19677`, `arxiv-2605.20158`, `arxiv-2605.20176`
- Why deprioritized: A live wet-lab, clinician, or expert-user study would be valuable, but it needs recruitment, protocol approval, domain supervision, and real task infrastructure. That is well beyond a one-to-three day follow-up.
- Citations:
  - `data/reviews/arxiv-2605.19677.json`
  - `data/reviews/arxiv-2605.20158.json`
  - `data/reviews/arxiv-2605.20176.json`

### 2. Disordered-Cathode Barrier Atlas

- Seed papers: `arxiv-2605.19747`
- Why deprioritized: A broad NEB or kinetic-Monte-Carlo validation over many NMC811 local environments would directly test the diffusion story, but it requires substantial DFT compute and specialist materials modeling time.
- Citations:
  - `data/reviews/arxiv-2605.19747.json`

### 3. Multi-Objective Cryomicroneedle Campaign

- Seed papers: `arxiv-2605.19677`
- Why deprioritized: Optimizing viability together with patch formation, insertion, dissolution, toxicity, sterility, and manufacturability is the right translational direction, but it becomes a full experimental program rather than a lightweight research probe.
- Citations:
  - `data/reviews/arxiv-2605.19677.json`

## Local Provenance

- `episodes/2026-05-20/02_applied_domain_llm_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.19674.json`
- `data/reviews/arxiv-2605.19677.json`
- `data/reviews/arxiv-2605.19747.json`
- `data/reviews/arxiv-2605.19895.json`
- `data/reviews/arxiv-2605.20025.json`
- `data/reviews/arxiv-2605.20098.json`
- `data/reviews/arxiv-2605.20158.json`
- `data/reviews/arxiv-2605.20176.json`
