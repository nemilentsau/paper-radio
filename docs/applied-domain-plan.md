# Applied Domain LLM Plan

## Goal

Add an applied-domain lane for papers where LLMs or foundation models are used inside practical domain workflows.

This is not a general "more papers" expansion. The goal is to find papers where the interesting question is:

**Does the model help with a real domain task, under validation that would matter to domain experts?**

The first version should stay arXiv-only and reuse the existing Paper Radio pipeline after candidate selection.

## Why This Comes Next

The memory-aware daily run now works. Before adding Hugging Face trends, lab blogs, PubMed, OpenAlex, or other source systems, we should test whether Paper Radio can evaluate applied LLM use cases with better domain-specific judgment.

This gives us broader coverage without increasing deep-review cost or building a multi-source discovery platform too early.

## First Episode Type

Use a new episode type:

```text
applied_domain_ml_roundup
```

Default discovery now uses a ten-preset portfolio and narrows only when a run
explicitly asks for one subset.
Each preset queries arXiv as `(non-AI domain categories) AND (AI/ML
categories)`, then leaves the actual applied-ML judgment to the shared
candidate-shortlist and review-backed selection jobs.

## Core Selection Question

For each candidate, ask:

```text
Is the LLM or foundation model part of a real domain workflow, or is this just a generic benchmark with domain vocabulary?
```

Good applied-domain candidates usually involve at least one of:

- retrieval or search over domain evidence
- extraction from domain documents or records
- multimodal perception in a domain setting
- decision support
- planning or protocol generation
- simulation, analysis, or workflow control
- hypothesis generation or literature synthesis
- human expert collaboration

Weak candidates often look like:

- "we prompted GPT on a benchmark"
- no domain expert baseline
- no realistic deployment point
- no leakage analysis
- no safety/error analysis
- domain labels but generic ML validation

## Initial Domain Buckets

The original applied-domain sketch used these four broad buckets. The current
implementation expands this into the ten configured presets listed later in this
document.

### Bio, Medicine, Clinical

Candidate categories:

- `q-bio.*`
- `cs.CL`
- `cs.AI`
- `cs.CV`
- `stat.ML`

Shortlisting is handled from title, abstract, categories, and
source metadata. Do not hard-filter this bucket with fixed abstract keywords.

### Chemistry And Materials

Candidate categories:

- `physics.chem-ph`
- `cond-mat.mtrl-sci`
- `cs.LG`
- `stat.ML`

Shortlisting is handled from title, abstract, categories, and
source metadata. Do not hard-filter this bucket with fixed abstract keywords.

### Finance And Economic Modeling

Candidate categories:

- `q-fin.*`
- `econ.*`
- `cs.AI`
- `stat.ML`

Shortlisting is handled from title, abstract, categories, and
source metadata. Do not hard-filter this bucket with fixed abstract keywords.

### Scientific Literature And Discovery

Candidate categories:

- `cs.CL`
- `cs.AI`
- `cs.IR`
- `stat.ML`
- `q-bio.QM`

Shortlisting is handled from title, abstract, categories, and
source metadata. Do not hard-filter this bucket with fixed abstract keywords.

## V1 Discovery Strategy

Keep discovery simple.

1. Pull a larger arXiv candidate batch from selected domain categories.
2. Require both a non-AI domain category and an AI/ML category for the preset.
3. Keep a bounded recent category pool per preset, then dedupe across presets.
4. Let Codex or Claude shortlist decide whether the paper is actually applied ML.
5. Shortlist cheaply from title, abstract, category, source signals, and memory overlap.
6. Fetch and review the shortlisted papers.
7. Select final episode papers from the completed reviews.
8. Run the existing production pipeline unchanged:
   - fetch sources
   - review records
   - memory-card selection
   - dossier
   - NotebookLM bundle
   - memory note
   - promote-memory

Do not fetch and parse every raw candidate PDF; fetch the shortlisted papers.

## Candidate Scoring Signals

Triage should score applied candidates on:

- domain workflow concreteness
- domain validation quality
- relevance to current Paper Radio memory cards
- practical stakes
- quality of baselines
- evidence of real users, experts, or deployment setting
- likely critique value
- podcast value

Negative signals:

- only prompt engineering
- only synthetic tasks
- no expert baseline
- no uncertainty/error analysis
- no domain-specific validation
- possible data leakage
- benchmark-only framing
- broad deployment claims from narrow evidence

## Review Prompt Additions

Applied-domain review records should still use the existing review schema, but the prompt should ask the reviewer to address:

- What is the domain workflow?
- Who is the implied user?
- What decision, action, or scientific step does the model affect?
- Is the model doing retrieval, extraction, planning, perception, generation, or decision support?
- What is the domain baseline?
- Is there an expert or prior-system comparison?
- Is validation prospective, retrospective, simulated, benchmark-only, or human-adjudicated?
- Could the model be using privileged evidence, leakage, or benchmark artifacts?
- What would a domain expert find missing?
- What failure would matter in the real workflow?

## Episode Shape

The first applied-domain episode should not try to be a complete field survey.

Good first episode structure:

1. One anchor paper with a concrete workflow.
2. Two to four comparison papers around similar workflows.
3. One flawed-but-interesting paper that exposes a recurring applied-domain problem.
4. One meta segment about validation standards.

Possible episode thesis:

```text
LLMs look most useful in applied domains when they improve evidence access, workflow control, or expert productivity, but the evidence often collapses if validation is only retrospective, benchmark-style, or tool-privileged.
```

## Memory Promotion Opportunities

Applied-domain runs should create durable memory only when the lesson is reusable.

Likely durable card themes:

- `clinical-evidence-access`
- `domain-validation`
- `privileged-evidence`
- `retrospective-leakage`
- `expert-baselines`
- `llm-as-workflow-interface`
- `scientific-agent-evaluation`

Do not promote one-off domain facts unless they change how future papers should be evaluated.

## V1 Implementation Tasks

Status: first slice implemented and wired into `daily-run`.

1. Add a documented applied-domain preset. Done: ten presets are available.
2. Add or reuse CLI flags for domain categories and preset selection. Done via `candidate-preset --preset applied`.
3. Add applied-domain shortlist prompt guidance. Done.
4. Add applied-domain review prompt guidance. Done.
5. Add tests that category-pulled jobs do not include stale deterministic filter fields. Done.

Next implementation step:

6. Run more explicit applied-domain episodes through `daily-run --preset applied`.
7. Inspect whether selected papers are actually domain-useful, not just category matches.
8. Adjust categories, presets, shortlist guidance, and review prompts before adding new sources.

## Deferred

Do not build these yet:

- PubMed / Europe PMC connector
- OpenAlex or Semantic Scholar connector
- ChemRxiv connector
- HF trend merger
- lab blog ingestion
- portfolio selector across source types
- embeddings or full RAG for candidate discovery

These become useful after the arXiv applied-domain lane shows what kinds of papers we actually want.

## Success Criteria

The first applied-domain run is successful if:

- it finds papers that are not just core ML benchmarks
- the dossier identifies concrete workflows
- review records separate ML novelty from domain usefulness
- weak papers fail for domain-specific reasons, not vague quality reasons
- the episode can explain why validation matters in the domain
- memory either updates a reusable card or explicitly no-ops

The run does not need perfect coverage. It only needs to prove that Paper Radio can evaluate applied LLM use cases without losing its claim-versus-evidence discipline.
