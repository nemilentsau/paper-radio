# Research Ideas

## Episode

- Episode ID: episode-2026-05-22-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-05-22
- Episode type: frontier_ml_roundup

## Ideas

### 1. Citation Interfaces Can Launder Weak Retrieval

- Seed papers: `arxiv-2605.22785`, `arxiv-2605.22800`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: When AI assistants mediate current events, do localization controls and citation interfaces reduce civic misinformation, or do they create false confidence by making weak retrieval look institutionally grounded?
- Scenario: A multilingual news-assistant interface used for local elections, weather emergencies, health advisories, and court or policy news. The system can answer from global web search, local-language sources, a constrained newsroom corpus, or a hybrid retrieval stack, and users see different citation and uncertainty treatments.
- Why it is interesting: The key object is no longer just model accuracy; it is the institutional interface between retrieval systems, citations, localization, and user trust. If assistants become a default way to access public information, then citation UI and source-routing policy can change what users treat as verified knowledge even when the underlying evidence is fragile.
- Serious version: Build a deployment-style evaluation of AI-mediated news access that treats retrieval origin, source language, citation support, false-premise handling, and user trust as one coupled system. The full version would compare direct search, direct newsroom reading, controlled RAG, and commercial assistants across languages and regions, then measure not only answer accuracy but whether users make better downstream decisions about sharing, verifying, or acting on local information. A governance-facing extension would test whether product controls such as local-source-only mode, explicit uncertainty, citation-support grading, and false-premise warnings are reliable enough to be required in civic-information contexts.
- Tractable first step: Create a small frozen corpus of local news articles in two languages plus a set of open-ended and false-premise questions. Compare three assistant modes: unconstrained web retrieval, local-source constrained retrieval, and local-source constrained retrieval with citation-support labels. Measure answer accuracy, unsupported citation rate, refusal or correction of false premises, and a small user study on perceived trust.
- Citations:
  - `episodes/2026-05-22/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.22785.json`
  - `data/reviews/arxiv-2605.22800.json`

### 2. The Auditability Tax on Latent Agent Communication

- Seed papers: `arxiv-2605.22786`, `arxiv-2605.22794`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can multi-agent LLM systems expose useful coordination state without creating an uninspectable privacy and accountability layer that ordinary security controls cannot audit?
- Scenario: An enterprise agent platform where specialist agents handle email, documents, CRM records, code, and tickets. Agents may communicate through natural-language summaries, redacted structured records, shared tool state, or latent KV-cache handoffs. Logs and audits must support breach investigation and user access controls.
- Why it is interesting: Privacy is not only whether an attacker can decode a secret from an internal tensor. In real organizations, a channel must also be inspectable enough for policy enforcement, debugging, breach review, and user redress. Fast opaque communication may save latency while removing the evidence trails that make agent systems governable.
- Serious version: Develop an audit framework for agent communication channels that treats latent caches, tool mediator state, source patches, summaries, and logs as first-class information flows. The full project would combine privacy attacks, observability requirements, access-control design, and operator-facing incident reconstruction. It would ask which communication modes are not merely more efficient but governable: can a security team determine what sensitive information crossed boundaries, who caused it, and whether later outputs depended on it?
- Tractable first step: Implement a toy multi-agent workflow over synthetic private records with three handoff modes: raw text, redacted structured JSON, and latent-state or embedding-style handoff. Give a red-team evaluator access to realistic logs and artifacts, then measure both secret reconstruction risk and audit reconstruction quality after an induced bad output.
- Citations:
  - `episodes/2026-05-22/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.22786.json`
  - `data/reviews/arxiv-2605.22794.json`

### 3. Portfolio Diversity That Survives Hidden Tests

- Seed papers: `arxiv-2605.22817`, `arxiv-2605.22794`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: When models are trained to produce candidate portfolios for verifier-guided search, what prevents them from learning diversity that overfits the verifier rather than diversity that survives hidden deployment criteria?
- Scenario: A coding-agent or tool-use system where an LLM proposes multiple candidate patches, plans, tool calls, or answers. Public tests, reward components, or automatic verifiers score candidates during search, while hidden requirements include maintainability, security, state safety, and edge-case behavior.
- Why it is interesting: A growing class of ML systems uses models as proposal engines rather than final answerers. Optimizing the proposal distribution is therefore important, but visible verifier feedback can reward the wrong kind of variety. The scientific problem is to define candidate diversity in terms of downstream decision robustness, not just reward-space spread.
- Serious version: Study proposal-generator training as an interface between RL post-training and software or tool-use deployment. The full version would distinguish reward-vector diversity, semantic diversity, behavioral diversity, hidden-test diversity, and operator-valued diversity. It would test whether portfolio objectives improve real search outcomes under shifting verifiers, incomplete tests, adversarial public tests, and human review, and would propose diagnostics for when pass@k gains are actually verifier overfitting.
- Tractable first step: Build a small code-repair benchmark where each task has public tests, hidden tests, and static safety checks. Compare scalar RL or prompting, inference-only diverse sampling, and a simple vector-reward portfolio objective. Measure public-test pass@k, hidden-test pass@k, duplicate behavioral clusters, and cases where diversity is concentrated in verifier-gaming dimensions.
- Citations:
  - `episodes/2026-05-22/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.22817.json`
  - `data/reviews/arxiv-2605.22794.json`

### 4. Release Engineering for Self-Rewriting Agents

- Seed papers: `arxiv-2605.22794`, `arxiv-2605.22817`, `arxiv-2605.22800`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: What deployment protocol would make self-modifying agent infrastructure safer than ordinary human-reviewed maintenance, rather than just faster at passing replay tasks?
- Scenario: A stateful agent product with tools, permissions, user memory, long-running sessions, and multiple communication channels. The system can propose source-level changes to its own harness, but deployment requires staged evaluation, policy checks, regression discovery, state migration, rollback, and operator review.
- Why it is interesting: Self-improving agents turn model evaluation into release engineering. The consequential question is not whether an agent can patch itself once, but what process would make those patches reliable, reviewable, reversible, and safe in the presence of user state and permissions.
- Serious version: Design a safety case for self-modifying agent platforms. The full research direction would define what evidence is required before an autonomous harness patch can ship: held-out workflow tests, adversarial regression tests, least-privilege patch scopes, provenance records, semantic diff explanations, canary deployment, rollback validation, and post-deployment monitoring. It would compare automated self-repair to human maintainers and plain coding agents on time, cost, regression rate, and auditability.
- Tractable first step: Take an open agent harness and create a benchmark of harness bugs with separate repair tasks, hidden regression tasks, and permission-state invariants. Evaluate patches from a normal coding agent under two release protocols: replay-only and release-gate with hidden regressions plus policy checks. Measure target repair, unseen breakage, and evidence available to an operator.
- Citations:
  - `episodes/2026-05-22/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.22794.json`
  - `data/reviews/arxiv-2605.22817.json`
  - `data/reviews/arxiv-2605.22800.json`

### 5. Memory Benchmarks With Named Failure Modes

- Seed papers: `arxiv-2605.22791`, `arxiv-2605.22814`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can memory mechanisms be evaluated by their failure semantics, not just by average recall, so that systems expose when they overwrite, revisit, or confuse consequential state?
- Scenario: Two paired toy worlds: a long-context assistant that must maintain changing key-value facts over many turns, and a simulated exploration agent that must avoid revisiting already-covered locations. Both worlds include deliberate interference: stale facts, aliases, repeated rooms, and conflicting observations.
- Why it is interesting: Many frontier systems rely on compressed memory, but aggregate retrieval or coverage metrics hide the kind of mistake a user or robot actually experiences. Named failure semantics would make memory architectures easier to compare, debug, and govern across language and embodied settings.
- Serious version: Develop a cross-domain evaluation language for memory interference. The full version would compare recurrent sequence models, attention models, explicit maps, and episodic policies by classifying memory failures into overwrite, stale retention, alias confusion, loop recurrence, and unsupported reconstruction. This could guide architecture and interface design by connecting internal memory mechanisms to externally observable failure modes in assistants, agents, and embodied systems.
- Tractable first step: Build a synthetic benchmark suite with event logs where entities change attributes over time and where locations repeat with small visual differences. Report not only accuracy or coverage but a confusion matrix of memory failures: stale answer, overwritten answer, alias collision, unsupported inference, repeated visit, and failed revisit when needed.
- Citations:
  - `episodes/2026-05-22/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.22791.json`
  - `data/reviews/arxiv-2605.22814.json`

## Local Provenance

- `episodes/2026-05-22/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.22785.json`
- `data/reviews/arxiv-2605.22786.json`
- `data/reviews/arxiv-2605.22791.json`
- `data/reviews/arxiv-2605.22794.json`
- `data/reviews/arxiv-2605.22795.json`
- `data/reviews/arxiv-2605.22800.json`
- `data/reviews/arxiv-2605.22814.json`
- `data/reviews/arxiv-2605.22817.json`
- `data/reviews/arxiv-2605.22820.json`
- `data/reviews/arxiv-2605.22821.json`
