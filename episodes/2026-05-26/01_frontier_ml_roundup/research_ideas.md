# Research Ideas

## Episode

- Episode ID: episode-2026-05-26-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-05-26
- Episode type: frontier_ml_roundup

## Ideas

### 1. Decision-Weighted Replay

- Seed papers: `arxiv-2605.26097`, `arxiv-2605.26093`, `arxiv-2605.26100`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can continual finetuning preserve the old behaviors that matter most by weighting replay according to downstream decision sensitivity rather than raw token-distribution similarity?
- Scenario: A code-review labeler or domain assistant is finetuned on a new repository or specialty domain while old behavior is judged by label flips, safety refusals, action choices, or robust decision outcomes rather than average language-model loss.
- Why it is interesting: It turns retention from a generic distribution-matching problem into a utility-preservation problem. This matters because real deployments can tolerate many harmless wording changes but cannot tolerate rare drifts that flip a safety gate, review label, diagnosis proxy, tool action, or control decision.
- Serious version: Build decision-weighted self-replay: generate or retrieve old-distribution examples, estimate whether output drift would change a downstream structured decision, and spend KL or distillation budget preferentially on high-impact regions. The full version would learn an active replay generator that searches for prompts whose changed outputs alter review routing, safety gates, control policies, or other operational decisions.
- Tractable first step: Finetune a small instruction model on a new code or technical domain, compare uniform self-generated KL replay against decision-weighted replay under the same teacher-logit budget, and measure retained behavior by structured label flips and downstream routing errors rather than only old-domain perplexity.
- Citations:
  - `episodes/2026-05-26/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.26097.json`
  - `data/reviews/arxiv-2605.26093.json`
  - `data/reviews/arxiv-2605.26100.json`

### 2. Forked-World Preflight for Mobile Agents

- Seed papers: `arxiv-2605.26114`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can personal GUI agents use forked state replicas as a runtime safety mechanism before committing irreversible actions in live apps?
- Scenario: A phone assistant receives a task such as sending a message, buying an item, deleting content, changing settings, or booking travel. Before acting on the real phone, it rehearses candidate plans in a stateful app twin, produces a predicted mutation diff, and only then executes or asks for confirmation.
- Why it is interesting: It repurposes simulator state from an evaluation convenience into a safety control surface. If agents increasingly operate personal devices, the key question is not only whether they can complete tasks, but whether they can preview and constrain the mutations they are about to make.
- Serious version: Develop a forked-world preflight layer for mobile agents: extract or approximate live app state, run agent plans in one or more controllable replicas, diff intended and unintended side effects, attach uncertainty to low-fidelity parts of the twin, and expose the result to a human or policy gate. The large version would study which state abstractions are enough for safety without requiring impossible full app fidelity.
- Tractable first step: Create a small suite of simulated but realistic mobile workflows with irreversible operations and background state, run the same GUI agent with and without fork-preview gating, and measure completed tasks, prevented side effects, false alarms, and user confirmations.
- Citations:
  - `episodes/2026-05-26/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.26114.json`

### 3. Adaptive Sleep Budgets for Streaming Memory

- Seed papers: `arxiv-2605.26099`, `arxiv-2605.26106`, `arxiv-2605.26093`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can long-context models learn when to spend offline recurrent computation on a context chunk, rather than applying a fixed number of consolidation or loop steps everywhere?
- Scenario: A bounded-cache assistant reads long streams such as incident logs, legal discovery, research notes, or multi-file code context. As chunks leave active attention, a controller chooses how much recurrent consolidation to apply based on expected future query or decision value.
- Why it is interesting: Fixed recurrent depth wastes compute on irrelevant chunks and underinvests in rare but crucial context. A learned sleep budget treats memory consolidation as a resource-allocation problem, linking architecture, inference systems, and downstream decision value.
- Serious version: Train a budgeted memory controller that allocates sleep depth or loop count per chunk under wall-clock and latency constraints. The full system would combine recurrent fast-weight updates, adaptive loop policies, and a decision-value objective so that scarce hidden compute is spent on context likely to affect later answers, citations, actions, or safety-critical constraints.
- Tractable first step: Build a streaming QA workload with known dependency structure and compare fixed-depth sleep against a simple value or uncertainty based sleep scheduler under matched compute. Track not just accuracy, but which facts are preserved, which are lost, and how much burst latency the scheduler creates.
- Citations:
  - `episodes/2026-05-26/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.26099.json`
  - `data/reviews/arxiv-2605.26106.json`
  - `data/reviews/arxiv-2605.26093.json`

### 4. Structured Labels That Change Reviewer Attention

- Seed papers: `arxiv-2605.26100`
- Priority: secondary
- Project shape: quick_probe
- Estimated effort: small
- Research question: When do structured LLM labels actually improve human code review decisions, and when do they create over-trust shortcuts that hide risky hunks?
- Scenario: A pull-request review interface shows per-hunk labels, parent links, confidence, and static-analysis overlays. Reviewers use it to decide which files and hunks to inspect first, which changes are mechanical, and where deeper reasoning is needed.
- Why it is interesting: Machine-readable labels are useful only if they improve the human or automated decision they feed. This shifts evaluation from label precision in isolation to the real interaction between model outputs, reviewer attention, and the cost of trusting a wrong label.
- Serious version: Run a reviewer-behavior study that evaluates structured labels by their effect on inspection paths, missed defects, review time, trust calibration, and escalation decisions. The full version would compare label-only, free-text summary, static-analysis, hybrid, and uncertainty-aware interfaces across languages and real repositories.
- Tractable first step: Replay a small set of historical pull requests with seeded risky hunks to developers under four interfaces: no assistant, free-text summary, schema labels, and schema labels with uncertainty. Measure which hunks reviewers open, which seeded issues they catch, and whether wrong labels reduce scrutiny.
- Citations:
  - `episodes/2026-05-26/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.26100.json`

### 5. Quantization Deployment Ledger

- Seed papers: `arxiv-2605.26092`
- Priority: secondary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can low-bit quantization methods be evaluated with an auditable deployment contract that connects arithmetic savings to end-to-end latency, energy, memory traffic, metadata, kernels, and task degradation?
- Scenario: An edge inference team is choosing among Power-of-Two, dual-basis, int4, and rotation/equalization quantizers for a LLaMA-style decoder or ViT on a mobile NPU, FPGA prototype, or cycle-level simulator.
- Why it is interesting: Quantization claims often mix algorithmic accuracy, arithmetic-unit efficiency, and deployment language as if they were one measurement. A ledger would make it harder for a method to win on a narrow datapath while losing once metadata, memory, kernels, and generation quality are included.
- Serious version: Define a quantization deployment ledger: a standard record of calibration data, bit widths, scale metadata, dequantization paths, kernel availability, memory movement, decode-time bottlenecks, cycle or post-layout assumptions, and downstream generation or task failures. The full version would pair this schema with a benchmark harness that reports accuracy and systems cost under one comparable serving stack.
- Tractable first step: Implement a layer-level and decode-kernel accounting model for one transformer block, comparing a dual-basis Power-of-Two representation against a conventional int4 GEMM path. Estimate how much time and energy is actually spent in shifts, adds, scale application, metadata loads, KV movement, and memory traffic.
- Citations:
  - `episodes/2026-05-26/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.26092.json`

## Local Provenance

- `episodes/2026-05-26/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.26114.json`
- `data/reviews/arxiv-2605.26097.json`
- `data/reviews/arxiv-2605.26106.json`
- `data/reviews/arxiv-2605.26099.json`
- `data/reviews/arxiv-2605.26093.json`
- `data/reviews/arxiv-2605.26100.json`
- `data/reviews/arxiv-2605.26092.json`
