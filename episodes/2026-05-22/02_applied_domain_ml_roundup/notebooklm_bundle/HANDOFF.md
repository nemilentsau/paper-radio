# NotebookLM Handoff

## NotebookLM Settings

- Format: Deep Dive
- Length: Long
- Do not choose Debate.

## Episode

- Episode ID: episode-2026-05-22-02-applied-domain-ml-roundup
- Title: Applied-domain ML roundup for 2026-05-22
- Episode type: applied_domain_ml_roundup

## Episode Angle

- Lead angle: Applied ML before the expensive handoff
- Reuse decision: extend
- Brief summary: This episode groups three systems that make real domain bottlenecks more modelable: lifetime earnings for tax policy, 3D molecular geometry, and expert-guided ferroelectric microscopy. The shared tension is that each paper improves an intermediate control surface, but the decisive validation would occur after an expensive handoff to production microsimulation, physical chemistry checks, or live microscope time.
- Selection rationale: A generic missing-baselines angle would be true but too broad. This batch has a sharper common shape: every paper is valuable because it enters a real domain workflow before the user spends scarce policy attention, chemistry validation effort, or microscope time. The critique is not that proxies are useless; it is that the claimed operational handoff remains under-tested.

## Papers

- `arxiv-2605.19014`
- `arxiv-2605.19050`
- `arxiv-2605.21820`

## Recommended NotebookLM Upload Set

Upload exactly these files for the normal production run:

- `episodes/2026-05-22/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/papers/pdfs/arxiv-2605.19014.pdf`
- `data/papers/pdfs/arxiv-2605.21820.pdf`

Keep `research_dossier.md` as the controlling source even when anchor papers are added.

## LLM Upload Decision

The source-dossier job chose these original paper sources:

- `data/papers/pdfs/arxiv-2605.19014.pdf` (arxiv-2605.19014, paper_pdf): This is the strongest policy-workflow anchor. NotebookLM would benefit from seeing the source tables and methods around cohort splits, h=20/lifetime claims, feature availability, conformal calibration, and the stylized tax-microsimulation evidence.
- `data/papers/pdfs/arxiv-2605.21820.pdf` (arxiv-2605.21820, paper_pdf): This is the strongest human-in-the-loop laboratory anchor. The paper source helps ground the scalar-objective critique, equal-preference mechanism, qualitative figure claims, and the distinction between offline replay and live autonomous microscopy.

## Optional Focus Papers

- The source-dossier job may recommend at most two original paper sources.
- Add only the recommended files from the upload set above.
- Prefer the PDF when NotebookLM imports it cleanly; use the paper markdown if the PDF import is slow, noisy, or fails.

Candidate original paper sources:

- `arxiv-2605.19014`: `data/papers/pdfs/arxiv-2605.19014.pdf` or `data/papers/arxiv-2605.19014.md`
- `arxiv-2605.19050`: `data/papers/pdfs/arxiv-2605.19050.pdf` or `data/papers/arxiv-2605.19050.md`
- `arxiv-2605.21820`: `data/papers/pdfs/arxiv-2605.21820.pdf` or `data/papers/arxiv-2605.21820.md`

## Local Provenance

Do not upload these provenance files by default. Use them to audit or debug the generated dossier.
Raw review JSONs contain detailed critique fields and citation pointers, but they are machine-oriented local
provenance. Important review details should be synthesized into `research_dossier.md`, not uploaded as raw JSON.

- `episodes/2026-05-22/02_applied_domain_ml_roundup/script.json`
- `data/reviews/arxiv-2605.19014.json`
- `data/reviews/arxiv-2605.19050.json`
- `data/reviews/arxiv-2605.21820.json`

## Custom Prompt

```text
Use the uploaded research dossier as the controlling factual source material for a NotebookLM Deep Dive.
Keep the tone analytical and concrete.
Use this lead angle as the organizing frame: Applied ML before the expensive handoff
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
