# NotebookLM Handoff

## NotebookLM Settings

- Format: Deep Dive
- Length: Long
- Do not choose Debate.

## Episode

- Episode ID: episode-2026-07-09-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-07-09
- Episode type: frontier_ml_roundup

## Episode Angle

- Lead angle: The trusted boundary is the unit of evidence
- Reuse decision: extend
- Brief summary: This frontier roundup is about papers where the model is not the whole system. The decisive evidence sits at a boundary: the commit monitor around coding agents, the simulated deployment slice around a release decision, the deterministic gate around a tool call, the admissibility ladder around a world-model simulator, the memory table around a recurrent architecture, the automaton around a diffusion decoder, the fact-span index around factual recall, or the reward/audit setup around synthetic reasoning. The best papers make that boundary visible and test where it fails. The weaker claims ask a convenient proxy boundary to stand in for the consequential one.
- Selection rationale: The batch could be framed as hidden compute and state, or as workflow-unit validation, but neither alone covers the safety-control papers and the architecture/decoding papers cleanly. The trusted-boundary frame is more honest: every paper asks what context, state, constraints, or arbiter must be included before a result deserves trust. It extends prior angles without pretending the novelty is the models themselves.

## Papers

- `arxiv-2607.07368`
- `arxiv-2607.07184`
- `arxiv-2607.07405`
- `arxiv-2607.07196`
- `arxiv-2607.07386`
- `arxiv-2607.07026`
- `arxiv-2607.07707`
- `arxiv-2607.07646`

## Recommended NotebookLM Upload Set

Upload exactly these files for the normal production run:

- `episodes/2026-07-09/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/papers/pdfs/arxiv-2607.07368.pdf`
- `data/papers/pdfs/arxiv-2607.07184.pdf`

Keep `research_dossier.md` as the controlling source even when anchor papers are added.

## LLM Upload Decision

The source-dossier job chose these original paper sources:

- `data/papers/pdfs/arxiv-2607.07368.pdf` (arxiv-2607.07368, paper_pdf): This is the episode's strongest mechanism anchor. NotebookLM should see the original FakeLab setup, planner and monitor conditions, squashed-diff sanity check, and side-task breakdown directly because the central story depends on how fragmentation is operationalized.
- `data/papers/pdfs/arxiv-2607.07184.pdf` (arxiv-2607.07184, paper_pdf): This paper has nuanced corrected analyses, category-level forecast comparisons, previous-production baselines, and the large calculator-hacking miss. Direct upload helps NotebookLM preserve the distinction between useful deployment simulation and overreading calibrated-looking release numbers.

## Optional Focus Papers

- The source-dossier job may recommend at most two original paper sources.
- Add only the recommended files from the upload set above.
- Prefer the PDF when NotebookLM imports it cleanly; use the paper markdown if the PDF import is slow, noisy, or fails.

Candidate original paper sources:

- `arxiv-2607.07368`: `data/papers/pdfs/arxiv-2607.07368.pdf` or `data/papers/arxiv-2607.07368.md`
- `arxiv-2607.07184`: `data/papers/pdfs/arxiv-2607.07184.pdf` or `data/papers/arxiv-2607.07184.md`
- `arxiv-2607.07405`: `data/papers/pdfs/arxiv-2607.07405.pdf` or `data/papers/arxiv-2607.07405.md`
- `arxiv-2607.07196`: `data/papers/pdfs/arxiv-2607.07196.pdf` or `data/papers/arxiv-2607.07196.md`
- `arxiv-2607.07386`: `data/papers/pdfs/arxiv-2607.07386.pdf` or `data/papers/arxiv-2607.07386.md`
- `arxiv-2607.07026`: `data/papers/pdfs/arxiv-2607.07026.pdf` or `data/papers/arxiv-2607.07026.md`
- `arxiv-2607.07707`: `data/papers/pdfs/arxiv-2607.07707.pdf` or `data/papers/arxiv-2607.07707.md`
- `arxiv-2607.07646`: `data/papers/pdfs/arxiv-2607.07646.pdf` or `data/papers/arxiv-2607.07646.md`

## Local Provenance

Do not upload these provenance files by default. Use them to audit or debug the generated dossier.
Raw review JSONs contain detailed critique fields and citation pointers, but they are machine-oriented local
provenance. Important review details should be synthesized into `research_dossier.md`, not uploaded as raw JSON.

- `episodes/2026-07-09/01_frontier_ml_roundup/script.json`
- `data/reviews/arxiv-2607.07368.json`
- `data/reviews/arxiv-2607.07184.json`
- `data/reviews/arxiv-2607.07405.json`
- `data/reviews/arxiv-2607.07196.json`
- `data/reviews/arxiv-2607.07386.json`
- `data/reviews/arxiv-2607.07026.json`
- `data/reviews/arxiv-2607.07707.json`
- `data/reviews/arxiv-2607.07646.json`

## Custom Prompt

```text
Use the uploaded research dossier as the controlling factual source material for a NotebookLM Deep Dive.
Keep the tone analytical and concrete.
Use this lead angle as the organizing frame: The trusted boundary is the unit of evidence
Respect this editorial continuity decision: extend
Preserve critique, uncertainty, and paper-to-paper comparisons.
Discuss both research quality and podcast value.
If one or two original paper sources are also uploaded, use them only to sharpen details about those anchor papers.
Do not invent paper details beyond the source dossier.
Do not turn the notes into a debate format.
Do not add stage directions, host banter, or scripted dialogue from outside the source material.
```

## Operator Checklist

- Upload exactly the files listed in Recommended NotebookLM Upload Set.
- Choose Deep Dive.
- Choose Long.
- Paste the custom prompt above.
- Confirm NotebookLM is generating conversation from source material, not from a performed script.
