# Research Ideas

## Episode

- Episode ID: episode-2026-07-09-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-07-09
- Episode type: frontier_ml_roundup

## Ideas

### 1. Sharded Intent Reassembly

- Seed papers: `arxiv-2607.07368`
- Priority: primary
- Project shape: quick_probe
- Estimated effort: small
- Research question: Can a code-review monitor recover a distributed malicious objective by reassembling changes into likely intent graphs, without needing perfect branch-level or whole-repository context?
- Scenario: A multi-agent software team where coding agents submit locally plausible commits across services, tickets, and time windows; a defender sees diffs plus lightweight provenance such as touched files, ownership, tests, tool logs, dependency edges, and commit timing.
- Why it is interesting: Agentic software work makes the unit of review ambiguous: the risky object may be neither a single commit nor the entire repository. A method for reconstructing possible joint intent would matter for software security, audit tooling, and organizational controls even outside frontier-lab sabotage settings.
- Serious version: Build an intent-reassembly monitor that treats commits as observations in a latent change graph. It would propose candidate clusters, summarize the cross-commit capability being created, and score whether the cluster moves a protected invariant closer to violation. The valuable version is not just a stronger diff classifier; it is an evidence-aggregation protocol for agentic development where local changes are benign-looking but jointly dangerous.
- Tractable first step: Take a small open-source service or synthetic monorepo, inject benign feature branches and distributed security-invariant violations, then compare isolated diff review with simple graph clustering over file ownership, dependency paths, and temporal proximity. Measure whether the monitor can surface the joint invariant risk at tolerable false-positive rates.
- Citations:
  - `episodes/2026-07-09/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2607.07368.json`

### 2. Compiled Action Contracts For Tool-Using Agents

- Seed papers: `arxiv-2607.07405`, `arxiv-2607.07026`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can state-dependent business policies be compiled into action contracts that constrain generation before a tool call and enforce the same contract transactionally at execution time?
- Scenario: A customer-service or operations agent controls write tools for bookings, refunds, claims, or account records. The tool schema has ordinary syntax constraints, but the allowed action also depends on database state, prior reads, policy exceptions, and current transaction context.
- Why it is interesting: Structured decoding solves syntax, while deterministic gates solve some state violations. Real tools need both at once. A unified contract interface could shift agent safety from prompt compliance toward enforceable API design, making policies inspectable and testable by ordinary platform teams.
- Serious version: Create a contract layer that compiles policy predicates into two synchronized artifacts: a decoding-time constraint over valid tool-call structure and a transaction-time validator over current state. The research contribution would be a design for keeping LLM tool calls inside a live state machine, with clear semantics for refusal, repair, partial information, and race conditions.
- Tractable first step: Implement one modest domain, such as airline booking mutations, with the same policies represented three ways: prompt-only instructions, post-hoc deterministic gates, and compiled stateful action contracts. Compare silent policy violations, false blocks, repair success, and latency under scripted user scenarios.
- Citations:
  - `episodes/2026-07-09/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2607.07405.json`
  - `data/reviews/arxiv-2607.07026.json`

### 3. Counterfactual Verdict Transfer Certificates

- Seed papers: `arxiv-2607.07184`, `arxiv-2607.07196`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can simulators used for model or policy release decisions produce calibrated certificates about where their verdicts transfer, rather than only producing simulated outcomes?
- Scenario: Two simulator classes: deployment simulators that replay production prefixes with candidate LLMs, and learned world-model simulators that roll out robot or driving policies. In both cases, decision-makers want to know whether a simulated pass or failure should count as evidence for the real environment.
- Why it is interesting: As learned simulators become decision instruments, their failure mode is institutional: a plausible simulated verdict can become authorization. Calibrated transfer certificates would help distinguish simulation as exploration from simulation as admissible evidence.
- Serious version: Develop a simulator-certification framework based on counterfactual verdict transfer. A simulator would be tested on paired scenarios that differ along controlled axes such as state reconstruction, tool affordances, action magnitude, distribution age, and environment envelope. The output would be a certificate specifying which verdict classes are calibrated, which are refused, and which are known to be extrapolations.
- Tractable first step: Create a small benchmark where a simulator predicts failure rates under old versus modified tool affordances or policy actions. Hold out the real outcomes for a subset of counterfactuals, then measure whether simulator confidence, refusal, and error attribution predict actual transfer better than raw simulated pass rates.
- Citations:
  - `episodes/2026-07-09/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2607.07184.json`
  - `data/reviews/arxiv-2607.07196.json`

### 4. The Memory Placement Ledger

- Seed papers: `arxiv-2607.07386`, `arxiv-2607.07707`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: What is the right way to allocate knowledge across parameters, recurrent state, external indexes, and prompt context when accuracy, latency, editability, attribution, and privacy are all part of the objective?
- Scenario: A long-context research or code assistant that must recall facts, update them, cite them, forget some of them, and operate under serving-cost constraints. Candidate memory placements include a learned initial state, sparse recurrent memory, retrieval over fact spans, dense RAG, and ordinary transformer context.
- Why it is interesting: Memory is often reported as if it were free when it is outside the parameter count or outside the prompt. A common accounting framework would clarify when a system should memorize, retrieve, attend, or store state, and would make editability and auditability first-class design constraints.
- Serious version: Build a memory-placement ledger and benchmark suite that treats every memory store as a budgeted system component. The ledger would account for training tokens, learned state size, index size, lookup cost, HBM traffic, context growth, edit latency, deletion reliability, and attribution quality. The goal is to turn memory architecture into an optimization problem rather than a benchmark-by-benchmark contest.
- Tractable first step: Run a same-corpus factual QA and update/delete task with small models under four memory placements: no external memory, dense RAG, fact-span retrieval, and a learned or recurrent memory table. Report not just accuracy, but update cost, deletion success, lookup latency, and whether the produced answer can be traced to an inspectable source.
- Citations:
  - `episodes/2026-07-09/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2607.07386.json`
  - `data/reviews/arxiv-2607.07707.json`

### 5. Compression Pressure And Strategy Emergence

- Seed papers: `arxiv-2607.07646`
- Priority: secondary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Does reinforcement learning discover reusable strategies mainly when a task imposes compression pressure, and can we distinguish valid compression from reward-compatible shortcuts?
- Scenario: Toy but inspectable symbolic domains such as rewrite grammars, algebra simplification, small program transformations, and planning traces where primitive actions, macro actions, invalid shortcuts, and final success can be mechanically audited.
- Why it is interesting: Many claims about RL and reasoning blur together search, compression, memorization, and reward hacking. An inspectable compression-pressure study would give sharper evidence about when post-training creates transferable abstractions and when it merely finds shorter strings that satisfy a weak checker.
- Serious version: Map how strategy emergence changes as the available generation budget, primitive-trace length, reward specification, and process-validity filters vary. The larger result would be a mechanistic account of when RL creates useful abstractions versus when it exploits serialization artifacts or weak outcome rewards.
- Tractable first step: Construct two audited symbolic tasks with known primitive and macro traces. Train or sample small models under supervised fine-tuning, process-filtered imitation, and RL while sweeping the output-token budget. Track not only success, but the fraction of valid macro use, invalid shortcuts, and reusable strategy motifs.
- Citations:
  - `episodes/2026-07-09/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2607.07646.json`

## Local Provenance

- `episodes/2026-07-09/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2607.07368.json`
- `data/reviews/arxiv-2607.07184.json`
- `data/reviews/arxiv-2607.07405.json`
- `data/reviews/arxiv-2607.07196.json`
- `data/reviews/arxiv-2607.07386.json`
- `data/reviews/arxiv-2607.07026.json`
- `data/reviews/arxiv-2607.07707.json`
- `data/reviews/arxiv-2607.07646.json`
