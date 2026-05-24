# Research Ideas

## Episode

- Episode ID: episode-2026-05-19-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-05-19
- Episode type: frontier_ml_roundup

## Ideas

### 1. Falsification-Seeking Agents

- Seed papers: `arxiv-2605.18746`, `arxiv-2605.18740`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can an AI system be trained or prompted to seek disconfirming evidence before answering, rather than merely collecting more observations or confirming its first hypothesis?
- Scenario: A simulated inspection task where an agent must answer visual-spatial questions by choosing camera moves, zooms, or object interactions, with explicit scoring for information value, belief revision, and premature stopping.
- Why it is interesting: Many deployed AI failures come from confident early commitment, not lack of raw model knowledge. A system that actively asks what evidence would prove it wrong could improve robotics, visual inspection, research assistants, clinical triage, and any workflow where the cost of missing disconfirming evidence is high.
- Serious version: Build an evaluation and training loop for evidence-seeking agents that separates four abilities: noticing uncertainty, selecting actions that can falsify the current belief, integrating new evidence into state, and deciding when enough evidence has been acquired. The full version would span embodied simulator tasks, high-resolution visual QA, and web or document research tasks where the agent must choose which source or view to inspect next.
- Tractable first step: Create a small suite of visual QA tasks where the answer is ambiguous from the first view but decidable from one of several crops or viewpoints. Compare direct answering, random exploration, uncertainty prompting, and an explicit falsification policy that must name the observation that would change its answer.
- Citations:
  - `episodes/2026-05-19/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.18746.json`
  - `data/reviews/arxiv-2605.18740.json`

### 2. When Uncertainty Has No Teeth

- Seed papers: `arxiv-2605.18738`, `arxiv-2605.18746`, `arxiv-2605.18732`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Do LLMs express uncertainty, ethical plurality, and evidential insufficiency in ways that actually change decisions, or do those signals become decorative rationale around stable choices?
- Scenario: A decision audit for ambiguous clinical, legal, scholarly, and spatial tasks where models must first state uncertainty and missing evidence, then make or defer a recommendation after optional evidence acquisition.
- Why it is interesting: Current evaluations often treat verbal calibration as progress, but users and institutions experience the action. This project asks whether uncertainty and pluralism are causally connected to behavior, which matters for safety cases, user trust, and deployment policy.
- Serious version: Develop a cross-domain behavioral audit for whether stated uncertainty has operational force. The audit would measure whether models defer, ask for information, revise beliefs, sample from plausible human disagreement, or hedge only in language while leaving actions unchanged. It could become a governance test for high-stakes assistants that are expected to support pluralistic or evidence-sensitive decisions.
- Tractable first step: Construct 30 cases across medical ethics, citation recall, and visual-spatial ambiguity. For each case, compare a model's initial uncertainty statement with its final action under forced-choice, deferral-allowed, and evidence-request settings.
- Citations:
  - `episodes/2026-05-19/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.18738.json`
  - `data/reviews/arxiv-2605.18746.json`
  - `data/reviews/arxiv-2605.18732.json`

### 3. Runtime Truth Beats Algorithmic Speedups

- Seed papers: `arxiv-2605.18753`, `arxiv-2605.18750`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Do adaptive compute allocation mechanisms that look strong in isolated kernels or controlled runtimes still improve real end-to-end ML systems once scheduling, batching, memory management, and failure modes are included?
- Scenario: A serving and training systems study that integrates adaptive sparse attention into a realistic inference stack and readiness-aware pipeline execution into a multi-node training stack, then measures whole-system throughput, latency, utilization, and correctness under realistic workloads.
- Why it is interesting: Frontier ML increasingly depends on systems that decide where compute goes at runtime. If isolated speedups disappear or reverse under realistic schedulers, deployment decisions, cost forecasts, and hardware planning can be badly misled.
- Serious version: Build a general framework for evaluating adaptive runtime algorithms as production dependencies rather than paper modules. For inference, test sparse attention under paged KV caches, mixed request lengths, batching, speculative decoding, and scheduler overhead. For training, test readiness-aware pipeline execution under communication jitter, backpressure, tensor parallelism, and recovery scenarios. The larger contribution is a methodology for deciding when an algorithmic speedup survives contact with runtime reality.
- Tractable first step: Take one adaptive mechanism, such as variable-budget sparse attention, and implement a minimal serving benchmark that includes batching, KV cache paging, projections, and request scheduling. Compare kernel-only speedup against end-to-end latency and throughput across short, medium, and long-context request mixes.
- Citations:
  - `episodes/2026-05-19/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.18753.json`
  - `data/reviews/arxiv-2605.18750.json`

### 4. The False Confidence of Physical Controls

- Seed papers: `arxiv-2605.18735`, `arxiv-2605.18743`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: When AI tools expose physically meaningful controls, do users become overconfident in the physical accuracy of outputs that are only visually plausible?
- Scenario: A design-tool study where users edit relighting, object pose, or deformable-object state through controls labeled as physical, then make decisions that depend on whether the output is accurate or merely plausible.
- Why it is interesting: As generative tools borrow the language of physics, simulation, and digital twins, interface semantics can change user behavior. The research question is not just whether outputs look good, but whether control affordances create unjustified trust.
- Serious version: Study the epistemic risk of controllable generative interfaces in architecture, robotics, product visualization, media production, and scientific visualization. The full project would compare UI language, uncertainty overlays, provenance displays, and validation hooks to see which designs prevent users from mistaking a smooth control interface for a verified physical simulation.
- Tractable first step: Run a small user study with image relighting examples: one interface describes controls as artistic, another as physically authored, and another shows uncertainty or validation status. Measure user confidence, willingness to rely on the image for downstream decisions, and ability to detect physically implausible shadows or materials.
- Citations:
  - `episodes/2026-05-19/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.18735.json`
  - `data/reviews/arxiv-2605.18743.json`

### 5. Reliability Surfaces, Not Benchmarks

- Seed papers: `arxiv-2605.18732`, `arxiv-2605.18738`
- Priority: primary
- Project shape: quick_probe
- Estimated effort: small
- Research question: Can model behavior be mapped as a reliability surface over domain prevalence, value disagreement, and task ambiguity, rather than summarized by a single accuracy number?
- Scenario: A compact evaluation grid where topics vary by corpus prevalence, decision cases vary by human disagreement, and tasks vary by evidence ambiguity, with model outputs measured for correctness, deferral, confidence, and diversity.
- Why it is interesting: Averages hide the cases where AI systems are most socially consequential. Modeling reliability as a surface can make deployment rules more precise: retrieval for long-tail facts, deliberation for value conflict, and evidence acquisition for ambiguity.
- Serious version: Create a reliability atlas for AI assistants that predicts where systems become brittle: long-tail factual domains, high-disagreement normative domains, and underdetermined evidence settings. Such a map could inform product policy, retrieval defaults, human review thresholds, and warnings that are conditional on the region of the task space rather than generic disclaimers.
- Tractable first step: Combine a small citation-recall task with a small ethics-choice task and fit simple response-quality curves against topic prevalence and physician disagreement. Test whether confidence, refusal, and answer diversity track the same surface or fail independently.
- Citations:
  - `episodes/2026-05-19/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.18732.json`
  - `data/reviews/arxiv-2605.18738.json`

## Local Provenance

- `episodes/2026-05-19/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.18732.json`
- `data/reviews/arxiv-2605.18735.json`
- `data/reviews/arxiv-2605.18738.json`
- `data/reviews/arxiv-2605.18740.json`
- `data/reviews/arxiv-2605.18743.json`
- `data/reviews/arxiv-2605.18745.json`
- `data/reviews/arxiv-2605.18746.json`
- `data/reviews/arxiv-2605.18747.json`
- `data/reviews/arxiv-2605.18750.json`
- `data/reviews/arxiv-2605.18753.json`
