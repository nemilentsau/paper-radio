# Research Ideas

## Episode

- Episode ID: episode-2026-05-20-02-applied-domain-llm-roundup
- Title: Applied-domain LLM roundup
- Episode type: applied_domain_llm_roundup

## Ideas

### 1. Proxy Transfer Audits For Applied AI

- Seed papers: `arxiv-2605.19677`, `arxiv-2605.20176`, `arxiv-2605.20158`, `arxiv-2605.20098`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: When an AI system optimizes a measurable proxy inside an applied workflow, how often does proxy improvement transfer to the downstream decision or artifact that users actually need?
- Scenario: A cross-domain audit suite spanning a wet-lab formulation workflow, a clinical evidence-seeking workflow, a medical image-attribution workflow, and a claim-verification workflow. Each system has a proxy metric, such as viability, benchmark F1, box overlap, or argument consistency, and a downstream use criterion, such as usable patch formation, clinician-accepted evidence, error detection, or source-grounded adjudication.
- Why it is interesting: Applied AI systems increasingly enter institutions through measurable intermediate wins. The hard question is not whether the proxy is useful, but when it becomes trusted beyond its evidential range. A reusable proxy-transfer audit would help distinguish genuine workflow progress from metric substitution.
- Serious version: Build a methodology for proxy-transfer validation in applied AI. The full project would define proxy ladders, identify where a surrogate becomes a product gate, collect paired proxy and downstream outcome data across several domains, and estimate when proxy gains become misleading. The output would be part evaluation science and part governance infrastructure: a way for labs, hospitals, and product teams to say which claims are validated by the local metric and which claims still require real workflow evidence.
- Tractable first step: Choose two domains with accessible artifacts, such as clinical evidence seeking and claim verification. For each, create a small paired dataset where the model's proxy success is known and a human or source-grounded downstream judgment is separately recorded. Measure proxy-to-outcome correlation, false-confidence cases, and whether a simple proxy-transfer report would have changed deployment decisions.
- Citations:
  - `episodes/2026-05-20/02_applied_domain_llm_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.19677.json`
  - `data/reviews/arxiv-2605.20176.json`
  - `data/reviews/arxiv-2605.20158.json`
  - `data/reviews/arxiv-2605.20098.json`

### 2. Evidence Surface Accounting For Agents

- Seed papers: `arxiv-2605.20176`, `arxiv-2605.20098`, `arxiv-2605.20025`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can agent evaluations separate better reasoning from better access to evidence, tools, label vocabularies, or institutional context?
- Scenario: A clinical or compliance agent benchmark where every system receives an explicit evidence budget: same records, same time window, same tool families, same external search policy, and same label vocabulary exposure. Competing conditions vary only the planning policy, retrieval policy, or answer generator.
- Why it is interesting: Agent results are often ambiguous because a system can win by seeing more, searching better, using a hidden specialist tool, or reasoning better. Institutions need to know which mechanism is responsible before trusting an agent in clinical, legal, scientific, or financial workflows.
- Serious version: Develop an evidence-surface accounting framework for tool-using agents. The framework would treat evidence access like an experimental variable, not background infrastructure. It would define evidence budgets, tool budgets, label-space exposure, post-cutoff leakage, specialist-tool substitution, and cost-normalized access. In the serious version, agent benchmarks would report performance as a frontier over evidence access and reasoning, rather than a single score.
- Tractable first step: Rebuild a small clinical QA or document-verification task with four matched conditions: curated context only, retrieval-only with the same raw corpus, agentic retrieval with the same corpus, and agentic retrieval with extra tools. Report where gains first appear and whether they survive when label vocabularies and specialized tools are controlled.
- Citations:
  - `episodes/2026-05-20/02_applied_domain_llm_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.20176.json`
  - `data/reviews/arxiv-2605.20098.json`
  - `data/reviews/arxiv-2605.20025.json`

### 3. Procedural Faithfulness Versus Decision Usefulness

- Seed papers: `arxiv-2605.20098`, `arxiv-2605.20158`, `arxiv-2605.20025`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Do inspectable AI explanations increase appropriate human correction, or do they create false confidence when the underlying evidence is incomplete or ungrounded?
- Scenario: A human decision study in which clinicians, analysts, or researchers review AI outputs with different explanation types: argument traces without citations, source-grounded argument traces, visual heatmaps, concept-level visual attributions, and process logs. Some explanations are procedurally faithful but factually wrong or incomplete.
- Why it is interesting: Explainability is often treated as a safety feature by default. But in real workflows, explanations are user-interface interventions that can redistribute trust, attention, and responsibility. Knowing when explanations help users challenge a system is more important than knowing whether the explanation is aesthetically or procedurally coherent.
- Serious version: Run a multi-domain program on explanation-induced trust. The serious version would compare explanation interfaces across medicine, claim verification, and research automation, measuring error detection, calibration, time cost, appeal behavior, and downstream decisions. The core contribution would be distinguishing procedural faithfulness from decision usefulness: an explanation can accurately expose a model's internal path while still making users more likely to accept a wrong answer.
- Tractable first step: Create a controlled claim-verification study with three interface arms: answer only, argument trace without sources, and argument trace with cited evidence. Seed the task with claims where the argument trace is internally consistent but unsupported. Measure whether users catch unsupported claims or become more confident in wrong verdicts.
- Citations:
  - `episodes/2026-05-20/02_applied_domain_llm_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.20098.json`
  - `data/reviews/arxiv-2605.20158.json`
  - `data/reviews/arxiv-2605.20025.json`

### 4. Defensive Models As Institutional Policy

- Seed papers: `arxiv-2605.19674`, `arxiv-2605.20176`, `arxiv-2605.19895`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: What happens when a model's defensive assumptions about users become operational policy, and how do users adapt when they discover those assumptions?
- Scenario: A simulated benefits, lending, admissions, or clinical triage portal where an institution deploys a defensive classifier. Users have partial knowledge, unequal resources, and different goals. The system can assume rational gaming, prospect-theory-like behavior, no gaming, or learned behavior from historical cases. The outcome is not just accuracy but denial rates, costly behavior changes, real improvement, and appeals.
- Why it is interesting: Models that anticipate gaming are not passive predictors. They become rules that shape user behavior. The research question matters for any institution that turns assumptions about human adaptation into automated thresholds, fraud screens, or eligibility decisions.
- Serious version: Build an institutional strategic-behavior testbed that connects classifier design to user welfare and policy outcomes. The serious version would include human-subject experiments or realistic administrative data, appeals channels, asymmetric information, protected attributes, beneficial recourse, and institutional costs. The aim is to evaluate whether defensive modeling reduces manipulation or creates new harms by anticipating the wrong kind of user.
- Tractable first step: Construct a small interactive online experiment where participants try to improve an eligibility score under different explanations and costs. Compare a rational-response classifier, a behaviorally defensive classifier, and a non-defensive classifier on accuracy, user cost, false denial, and genuine improvement.
- Citations:
  - `episodes/2026-05-20/02_applied_domain_llm_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.19674.json`
  - `data/reviews/arxiv-2605.20176.json`
  - `data/reviews/arxiv-2605.19895.json`

### 5. Verified But Uninformative Science

- Seed papers: `arxiv-2605.19677`, `arxiv-2605.19747`, `arxiv-2605.20025`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can scientific AI systems represent when their experiments are technically valid but scientifically uninformative?
- Scenario: A lab-assistant or simulation-assistant system that proposes experiments, runs them, checks numeric integrity, and writes a result memo. Some tasks are designed so the measured quantity is valid but does not answer the motivating scientific question: viable cells without usable microneedles, diffusion trends without relevant barrier coverage, or verified ML experiments with meaningless measurements.
- Why it is interesting: Research automation often focuses on execution validity: no crashes, no fabricated numbers, reproducible outputs. Science also requires relevance. A system that verifies weak experiments can still accelerate bad research unless it can reason about whether the measurement answers the question.
- Serious version: Create a theory and evaluation suite for scientific informativeness in AI-assisted research. The full project would combine experiment design, causal question decomposition, uncertainty over domain relevance, and expert review. Systems would be evaluated on whether they can say: this experiment ran correctly, the numbers are real, but the result does not support the claim we care about.
- Tractable first step: Build a small benchmark of experiment memos where all measurements are internally valid but vary in relevance to the scientific question. Ask models and human reviewers to classify what claim, if any, the result supports. Score both correctness and the ability to recommend the next experiment that would close the relevance gap.
- Citations:
  - `episodes/2026-05-20/02_applied_domain_llm_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.19677.json`
  - `data/reviews/arxiv-2605.19747.json`
  - `data/reviews/arxiv-2605.20025.json`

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
