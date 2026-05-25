# Research Ideas

## Episode

- Episode ID: episode-2026-05-24-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-05-24
- Episode type: frontier_ml_roundup

## Ideas

### 1. Transactional Sandboxes for Irreversible Agent Effects

- Seed papers: `arxiv-2605.22781`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can tool-using agents safely run speculative search when some effects are rollbackable, such as files and process memory, while other effects are external commitments, such as network calls, package registries, issue trackers, cloud resources, or databases?
- Scenario: A coding-agent platform that branches over possible fixes inside a repository while also installing dependencies, opening browsers, calling APIs, updating issue trackers, and touching local or remote services through a mediated tool layer.
- Why it is interesting: Agent search is not limited only by checkpoint latency. The deeper issue is restoring a coherent world after speculative action. A clean reversibility boundary would change how agent platforms, CI sandboxes, and cloud development environments are designed.
- Serious version: Design an effect system for agent sandboxes. Tools would annotate effects as reversible, idempotent, commutative, compensatable, or committing; the runtime would log local mutations and external calls; branch states would carry unresolved obligations; and the planner could fork freely only before commitment boundaries. The evaluation would measure solved tasks per dollar, invalid rollback rate, duplicate external actions, and human intervention burden on realistic coding-agent workflows.
- Tractable first step: Build a local benchmark with fake external services around common coding-agent tools: shell, git, HTTP, package install, browser, and database writes. Compare naive filesystem rollback, coupled file/process rollback, and effect-aware branching on tasks that require both local edits and service interactions.
- Citations:
  - `episodes/2026-05-24/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.22781.json`

### 2. Freshness With Provenance, Not Just Chronology

- Seed papers: `arxiv-2605.22769`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can a model's time-sensitive factual answers be made calibrated by training and evaluating against fact-exposure histories, rather than relying on chronological data order alone?
- Scenario: A pretraining or continual-pretraining pipeline for facts that change over time, such as office holders, sports-team memberships, company roles, software maintainers, awards, and policy positions, where each candidate answer has timestamped exposure counts across web snapshots.
- Why it is interesting: Temporal factuality is a central failure mode for language models. If model builders can estimate what the model should know as of a date and when it should be uncertain, refresh strategy becomes a measurable infrastructure decision rather than a vague data-recency claim.
- Serious version: Create exposure-tracked dynamic-fact corpora and train same-corpus chronological, shuffled, recent-weighted, replay, and timestamp-conditioned models. Add evaluation for stale-answer detection, year-specific reliability, uncertainty under conflicting snapshots, and forgetting of older but still valid facts. The goal is to decide when parametric memory is sufficient and when retrieval or explicit abstention is required.
- Tractable first step: Construct a small synthetic plus Wikidata-derived corpus with controlled fact changes and matched document counts. Train small language models under shuffled, chronological, and recent-weighted schedules, then plot freshness and reliability diagrams by fact age and exposure frequency.
- Citations:
  - `episodes/2026-05-24/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.22769.json`

### 3. Coordinate-Invariant Samplers for Discrete Diffusion

- Seed papers: `arxiv-2605.22765`
- Priority: secondary
- Project shape: quick_probe
- Estimated effort: small
- Research question: Can sampling controls for discrete diffusion be defined so their behavior is invariant to whether the model emits denoiser, score, or leave-one-out posterior coordinates?
- Scenario: A text or structured-object diffusion model where temperature, top-p filtering, confidence thresholds, predictor-corrector steps, and remasking decisions are applied during generation.
- Why it is interesting: Generation knobs often look like harmless implementation details, but they can change meaning across equivalent parameterizations. A coordinate-invariant view would make sampler comparisons less arbitrary and could prevent method claims from being artifacts of where a heuristic was applied.
- Serious version: Formalize sampler operations as transformations on the reverse distribution rather than raw network outputs. Derive equivalence conditions and impossibility cases for common controls, implement conversion-aware decoding for denoiser, score, and leave-one-out parameterizations, and test whether coordinate-invariant controls improve reproducibility of diffusion language-model comparisons.
- Tractable first step: Train a small categorical diffusion model with denoiser, score, and leave-one-out parameterizations where exact conversions are available. Apply nominally identical top-p, temperature, and remasking policies in each coordinate, quantify output divergence, and test one canonical policy that removes the divergence.
- Citations:
  - `episodes/2026-05-24/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.22765.json`

### 4. When Missingness Becomes the Label

- Seed papers: `arxiv-2605.22775`, `arxiv-2605.22774`
- Priority: secondary
- Project shape: focused_project
- Estimated effort: medium
- Research question: How can cognitive-load models distinguish missing sensor data caused by workload from missingness caused by device, environment, body, or demographic artifacts?
- Scenario: Eye-tracking and wearable-ECG workload monitoring for driving simulators, training systems, or adaptive interfaces, where lighting, glasses, head pose, electrode contact, movement, and task difficulty can vary independently.
- Why it is interesting: Missingness-aware models can improve benchmark scores while becoming sensor-quality classifiers. In human-state sensing, that can turn lighting, device fit, physiology, or demographics into apparent safety signals, with direct reliability and fairness consequences.
- Serious version: Build a causal measurement protocol for human-state sensing. Collect or simulate independent interventions on workload and sensor quality; train models with invariance or counterfactual-missingness constraints; and evaluate whether alerts respond to mental workload rather than tracker loss, electrode quality, body movement, user physiology, or environment.
- Tractable first step: Take an existing gaze or ECG workload dataset and create counterfactual artifact augmentations that are correlated, anticorrelated, or independent of load. Test whether values-mask-delta and adapter-based models preserve workload predictions when the artifact mechanism changes.
- Citations:
  - `episodes/2026-05-24/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.22775.json`
  - `data/reviews/arxiv-2605.22774.json`

### 5. The Explanation Leakage Budget

- Seed papers: `arxiv-2605.22737`, `arxiv-2605.22738`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: How much reusable model capability leaks through user-facing explanations, reasoning traces, attribution maps, and interaction scores, and can explanation interfaces be optimized for audit utility under a formal leakage budget?
- Scenario: A model provider or regulated ML system exposes reasoning summaries, SHAP-style interactions, local attributions, confidence scores, or image-text explanation artifacts to users, while an adversary or competitor adaptively collects those artifacts to train a student or surrogate.
- Why it is interesting: Transparency artifacts are not neutral metadata. They can teach a student model decision boundaries, features, and reasoning patterns. A leakage budget would make explanation design a measurable security and governance problem instead of a binary choice between opacity and full disclosure.
- Serious version: Define leakage metrics for explanation interfaces: student capability gain, surrogate fidelity, boundary reconstruction, sensitive-feature inference, and extraction efficiency per unit of human audit value. Compare full traces, concise summaries, answer-only interfaces, confidence scores, local attributions, higher-order interactions, and explanation redactions under adaptive querying and reweighting. The end product would be Pareto frontiers for transparency versus extraction risk.
- Tractable first step: On a tabular benchmark and a small reasoning benchmark, expose labels alone, labels plus confidence, labels plus local interaction explanations, and labels plus rationales or traces. Let a fixed-budget adaptive student select examples and train, then plot audit-task usefulness against extraction gain.
- Citations:
  - `episodes/2026-05-24/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.22737.json`
  - `data/reviews/arxiv-2605.22738.json`

## Local Provenance

- `episodes/2026-05-24/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.22781.json`
- `data/reviews/arxiv-2605.22769.json`
- `data/reviews/arxiv-2605.22765.json`
- `data/reviews/arxiv-2605.22775.json`
- `data/reviews/arxiv-2605.22774.json`
- `data/reviews/arxiv-2605.22737.json`
- `data/reviews/arxiv-2605.22738.json`
- `data/reviews/arxiv-2605.22779.json`
- `data/reviews/arxiv-2605.22776.json`
- `data/reviews/arxiv-2605.22773.json`
- `data/reviews/arxiv-2605.22756.json`
- `data/reviews/arxiv-2605.22749.json`
- `data/reviews/arxiv-2605.22746.json`
- `data/reviews/arxiv-2605.22743.json`
- `data/reviews/arxiv-2605.22740.json`
