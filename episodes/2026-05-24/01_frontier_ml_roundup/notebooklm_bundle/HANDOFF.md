# NotebookLM Handoff

## NotebookLM Settings

- Format: Deep Dive
- Length: Long
- Do not choose Debate.

## Episode

- Episode ID: episode-2026-05-24-01-frontier-ml-roundup
- Title: Frontier ML roundup for 2026-05-24
- Episode type: frontier_ml_roundup

## Episode Angle

- Lead angle: Mechanisms before workflow trust
- Reuse decision: hybrid
- Brief summary: This batch is strongest when it exposes a real control surface inside frontier ML: rollbackable agent state, chronological data order, leave-one-out diffusion parameterization, adaptive distillation attacks, routed log experts, private tree pruning, and proxy-based interaction extraction. The papers are weaker when those primitives are treated as trusted workflows before the consequential setting is validated: full coding-agent economics, live SRE operations, clinical or safety interventions, real factory schedules, provider-grade leakage audits, or human-useful explanations.
- Selection rationale: A pure applied-domain handoff frame would miss the methods papers, and a pure architecture frame would miss why the applied claims are fragile. The most honest unifier is that many papers contribute useful primitives or interfaces, but the strongest critique is whether those primitives earn trust in the workflow that would actually use them. This extends the prior hidden-interface and proxy-validation angles without repeating the external-arbiter frame from the previous frontier episode.

## Papers

- `arxiv-2605.22781`
- `arxiv-2605.22779`
- `arxiv-2605.22776`
- `arxiv-2605.22775`
- `arxiv-2605.22774`
- `arxiv-2605.22773`
- `arxiv-2605.22769`
- `arxiv-2605.22765`
- `arxiv-2605.22756`
- `arxiv-2605.22749`
- `arxiv-2605.22746`
- `arxiv-2605.22743`
- `arxiv-2605.22740`
- `arxiv-2605.22738`
- `arxiv-2605.22737`

## Recommended NotebookLM Upload Set

Upload exactly these files for the normal production run:

- `episodes/2026-05-24/01_frontier_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/papers/pdfs/arxiv-2605.22781.pdf`
- `data/papers/pdfs/arxiv-2605.22737.pdf`

Keep `research_dossier.md` as the controlling source even when anchor papers are added.

## LLM Upload Decision

The source-dossier job chose these original paper sources:

- `data/papers/pdfs/arxiv-2605.22781.pdf` (arxiv-2605.22781, paper_pdf): DeltaBox is the best concrete opener for the episode angle: it has inspectable systems mechanisms, strong latency claims, and important caveats about agent transparency, network side effects, and end-to-end search economics. The original paper would help NotebookLM anchor tables and mechanism details.
- `data/papers/pdfs/arxiv-2605.22737.pdf` (arxiv-2605.22737, paper_pdf): The antidistillation paper is a high-value security segment because its core critique is evaluation design: passive distillation can overstate protection. The original paper would help NotebookLM preserve the attacker/defender setup, PoE versus ADS comparison, and adaptive-evaluation nuance.

## Optional Focus Papers

- The source-dossier job may recommend at most two original paper sources.
- Add only the recommended files from the upload set above.
- Prefer the PDF when NotebookLM imports it cleanly; use the paper markdown if the PDF import is slow, noisy, or fails.

Candidate original paper sources:

- `arxiv-2605.22781`: `data/papers/pdfs/arxiv-2605.22781.pdf` or `data/papers/arxiv-2605.22781.md`
- `arxiv-2605.22779`: `data/papers/pdfs/arxiv-2605.22779.pdf` or `data/papers/arxiv-2605.22779.md`
- `arxiv-2605.22776`: `data/papers/pdfs/arxiv-2605.22776.pdf` or `data/papers/arxiv-2605.22776.md`
- `arxiv-2605.22775`: `data/papers/pdfs/arxiv-2605.22775.pdf` or `data/papers/arxiv-2605.22775.md`
- `arxiv-2605.22774`: `data/papers/pdfs/arxiv-2605.22774.pdf` or `data/papers/arxiv-2605.22774.md`
- `arxiv-2605.22773`: `data/papers/pdfs/arxiv-2605.22773.pdf` or `data/papers/arxiv-2605.22773.md`
- `arxiv-2605.22769`: `data/papers/pdfs/arxiv-2605.22769.pdf` or `data/papers/arxiv-2605.22769.md`
- `arxiv-2605.22765`: `data/papers/pdfs/arxiv-2605.22765.pdf` or `data/papers/arxiv-2605.22765.md`
- `arxiv-2605.22756`: `data/papers/pdfs/arxiv-2605.22756.pdf` or `data/papers/arxiv-2605.22756.md`
- `arxiv-2605.22749`: `data/papers/pdfs/arxiv-2605.22749.pdf` or `data/papers/arxiv-2605.22749.md`
- `arxiv-2605.22746`: `data/papers/pdfs/arxiv-2605.22746.pdf` or `data/papers/arxiv-2605.22746.md`
- `arxiv-2605.22743`: `data/papers/pdfs/arxiv-2605.22743.pdf` or `data/papers/arxiv-2605.22743.md`
- `arxiv-2605.22740`: `data/papers/pdfs/arxiv-2605.22740.pdf` or `data/papers/arxiv-2605.22740.md`
- `arxiv-2605.22738`: `data/papers/pdfs/arxiv-2605.22738.pdf` or `data/papers/arxiv-2605.22738.md`
- `arxiv-2605.22737`: `data/papers/pdfs/arxiv-2605.22737.pdf` or `data/papers/arxiv-2605.22737.md`

## Local Provenance

Do not upload these provenance files by default. Use them to audit or debug the generated dossier.
Raw review JSONs contain detailed critique fields and citation pointers, but they are machine-oriented local
provenance. Important review details should be synthesized into `research_dossier.md`, not uploaded as raw JSON.

- `episodes/2026-05-24/01_frontier_ml_roundup/script.json`
- `data/reviews/arxiv-2605.22781.json`
- `data/reviews/arxiv-2605.22779.json`
- `data/reviews/arxiv-2605.22776.json`
- `data/reviews/arxiv-2605.22775.json`
- `data/reviews/arxiv-2605.22774.json`
- `data/reviews/arxiv-2605.22773.json`
- `data/reviews/arxiv-2605.22769.json`
- `data/reviews/arxiv-2605.22765.json`
- `data/reviews/arxiv-2605.22756.json`
- `data/reviews/arxiv-2605.22749.json`
- `data/reviews/arxiv-2605.22746.json`
- `data/reviews/arxiv-2605.22743.json`
- `data/reviews/arxiv-2605.22740.json`
- `data/reviews/arxiv-2605.22738.json`
- `data/reviews/arxiv-2605.22737.json`

## Custom Prompt

```text
Use the uploaded research dossier as the controlling factual source material for a NotebookLM Deep Dive.
Keep the tone analytical and concrete.
Use this lead angle as the organizing frame: Mechanisms before workflow trust
Respect this editorial continuity decision: hybrid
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
