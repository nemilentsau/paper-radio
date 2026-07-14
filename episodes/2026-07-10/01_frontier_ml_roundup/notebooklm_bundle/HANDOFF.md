# NotebookLM Handoff

## NotebookLM Settings

- Format: Deep Dive
- Length: Long
- Do not choose Debate.

## Episode

- Episode ID: episode-2026-07-10-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-07-10
- Episode type: frontier_ml_roundup

## Episode Angle

- Lead angle: A clean stress test can expose a real failure mechanism without proving that the same failure governs deployment.
- Reuse decision: rotate
- Brief summary: These seven papers build unusually revealing stress tests: unstable diffusion tails, removable knowledge modules, authored coding tasks, synthetic patient personae, active visual experiments, persuasive scratchpads, and amplified reasoning vectors. Their strongest results identify mechanisms or measurement gaps under controlled conditions. Their weakest moments come when those diagnostics are promoted into claims about ordinary model prevalence, security boundaries, clinical fairness, scientific discovery, production engineering, or reliable auditing.
- Selection rationale: No compact prior angle history or recent dossier context is available, so this is a fresh framing rather than forced continuity. The batch is too heterogeneous for a narrow topical theme such as benchmarks, agents, or access control. What genuinely connects it is the boundary between a controlled diagnostic and the real workflow it is used to represent. This angle preserves the sharp theoretical contribution of arxiv-2607.08757 while preventing engineered diffusion stress, domain loss, benchmark spread, synthetic triage shifts, grammar-bounded induction, prompted persuasion, and planted-secret disclosure from being mistaken for deployment prevalence or validity.

## Papers

- `arxiv-2607.08757`
- `arxiv-2607.08077`
- `arxiv-2607.07946`
- `arxiv-2607.08625`
- `arxiv-2607.08233`
- `arxiv-2607.08066`
- `arxiv-2607.08173`

## Recommended NotebookLM Upload Set

Upload exactly these files for the normal production run:

- `episodes/2026-07-10/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/papers/pdfs/arxiv-2607.08757.pdf`
- `data/papers/pdfs/arxiv-2607.08625.pdf`

Keep `research_dossier.md` as the controlling source even when anchor papers are added.

## LLM Upload Decision

The source-dossier job chose these original paper sources:

- `data/papers/pdfs/arxiv-2607.08757.pdf` (arxiv-2607.08757, paper_pdf): This is the batch’s clearest mechanism paper. Direct access would help NotebookLM preserve the distinctions among continuous path-law closeness, explicit-grid moment failure, the fixed-field and fixed-architecture constructions, and the assumptions behind convex projection rather than flattening them into a generic claim that diffusion models explode.
- `data/papers/pdfs/arxiv-2607.08625.pdf` (arxiv-2607.08625, paper_pdf): The paper directly anchors the episode’s benchmark-to-deployment critique: a paired persona experiment sits beside 77% real-session abandonment, bundled persona changes, simulator-mediated evidence, and an apparent provenance inconsistency. The original text is valuable for keeping the protocol, estimates, limitations, and provenance language precise.

## Optional Focus Papers

- The source-dossier job may recommend at most two original paper sources.
- Add only the recommended files from the upload set above.
- Prefer the PDF when NotebookLM imports it cleanly; use the paper markdown if the PDF import is slow, noisy, or fails.

Candidate original paper sources:

- `arxiv-2607.08757`: `data/papers/pdfs/arxiv-2607.08757.pdf` or `data/papers/arxiv-2607.08757.md`
- `arxiv-2607.08077`: `data/papers/pdfs/arxiv-2607.08077.pdf` or `data/papers/arxiv-2607.08077.md`
- `arxiv-2607.07946`: `data/papers/pdfs/arxiv-2607.07946.pdf` or `data/papers/arxiv-2607.07946.md`
- `arxiv-2607.08625`: `data/papers/pdfs/arxiv-2607.08625.pdf` or `data/papers/arxiv-2607.08625.md`
- `arxiv-2607.08233`: `data/papers/pdfs/arxiv-2607.08233.pdf` or `data/papers/arxiv-2607.08233.md`
- `arxiv-2607.08066`: `data/papers/pdfs/arxiv-2607.08066.pdf` or `data/papers/arxiv-2607.08066.md`
- `arxiv-2607.08173`: `data/papers/pdfs/arxiv-2607.08173.pdf` or `data/papers/arxiv-2607.08173.md`

## Local Provenance

Do not upload these provenance files by default. Use them to audit or debug the generated dossier.
Raw review JSONs contain detailed critique fields and citation pointers, but they are machine-oriented local
provenance. Important review details should be synthesized into `research_dossier.md`, not uploaded as raw JSON.

- `episodes/2026-07-10/01_frontier_ml_roundup/script.json`
- `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08757.json`
- `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08077.json`
- `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/arxiv-2607.07946.json`
- `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08625.json`
- `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08233.json`
- `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08066.json`
- `episodes/2026-07-10/01_frontier_ml_roundup/audit/reviews/arxiv-2607.08173.json`

## Custom Prompt

```text
Use the uploaded research dossier as the controlling factual source material for a NotebookLM Deep Dive.
Keep the tone analytical and concrete.
Use this lead angle as the organizing frame: A clean stress test can expose a real failure mechanism without proving that the same failure governs deployment.
Respect this editorial continuity decision: rotate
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
