# Agent JIT Compilation for Latency-Optimizing Web Agent Planning and Scheduling

## Metadata
- Paper ID: arxiv-2605.21470
- Source: arxiv
- Source ID: 2605.21470
- Authors: Caleb Winston, Ron Yifeng Wang, Azalia Mirhoseini, Christos Kozyrakis
- Published: 2026-05-20T17:54:27Z
- Updated: 2026-05-20T17:54:27Z
- Categories: cs.LG, cs.AI
- Source signals: arxiv_recent
- Triage decision: advance_to_review
- Triage rationale: This looks like a concrete agent-systems paper rather than a benchmark-only LLM application: it proposes a specific execution architecture, tool protocol, and scheduling method, and reports speed/accuracy gains on real web-app workflows. The scope is still narrow, so it merits review rather than automatic advancement to a top-tier slot.
- Research score estimate: 7.8
- Podcast score estimate: 8.5
- Local PDF path: data/papers/pdfs/arxiv-2605.21470.pdf
- Full text path: data/papers/fulltext/arxiv-2605.21470.txt
- Abstract URL: https://arxiv.org/abs/2605.21470
- PDF URL: https://arxiv.org/pdf/2605.21470

## Abstract
Computer-use agents (CUA) automate tasks specified with natural language such as "order the cheapest item from Taco Bell" by generating sequences of calls to tools such as click, type, and scroll on a browser. Current implementations follow a sequential fetch-screenshot-execute loop where each iteration requires an LLM call, resulting in high latency and frequent errors from incorrect tool use. We present agent just-in-time (JIT) compilation, an alternative that compiles task descriptions directly into executable code that is free to include LLM calls, tool calls, and parallelization. Our approach comprises three components: (1) JIT-Planner, which generates multiple code plans, validates each against tool specifications, and selects the minimum-cost candidate; (2) JIT-Scheduler, which explores parallelization strategies via Monte Carlo cost estimation from learned latency distributions; and (3) an invariant-enforcing tool protocol specifying precondition and postcondition state requirements that reduce the rate of generating plans with incorrect tool use. Across 5 web applications, JIT-Planner achieves $10.4\times$ speedup and $+28\%$ accuracy over Browser-Use, while JIT-Scheduler achieves $2.4\times$ speedup and $+9\%$ accuracy over OpenAI CUA.
