# NotebookLM Handoff

## NotebookLM Settings

- Format: Deep Dive
- Length: Long
- Do not choose Debate.

## Episode

- Episode ID: episode-2026-05-21-02-applied-domain-ml-roundup
- Title: Applied-domain ML roundup
- Episode type: applied_domain_ml_roundup

## Episode Angle

- Lead angle: Proxy-to-workflow gaps in applied autonomous systems
- Reuse decision: extend
- Brief summary: This applied ML episode treats Qumus, MAD, and graph-volatility forecasting as workflow instruments, while asking whether their proxies reach trusted device provenance, PCM qualification, or portfolio risk decisions.
- Selection rationale: The applied papers make the proxy-to-workflow gap unusually concrete across lab automation, materials discovery, and finance. Reusing the broader applied theme is appropriate because this batch sharpens it into domain decisions.

## Papers

- `arxiv-2605.18407`
- `arxiv-2605.18033`
- `arxiv-2605.19278`

## Recommended NotebookLM Upload Set

Upload exactly these files for the normal production run:

- `episodes/2026-05-21/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/papers/pdfs/arxiv-2605.18407.pdf`
- `data/papers/pdfs/arxiv-2605.18033.pdf`

Keep `research_dossier.md` as the controlling source even when anchor papers are added.

## LLM Upload Decision

The source-dossier job chose these original paper sources:

- `data/papers/pdfs/arxiv-2605.18407.pdf` (arxiv-2605.18407, paper_pdf): Qumus is the strongest audio anchor because the mechanism is physical and specific: LLM agents, robotic 2D-material handling, microscopy, flake detection, dry transfer, and a transistor assembly claim. NotebookLM would benefit from the original paper's figures, hardware workflow, and exact wording around autonomy and discovery claims.
- `data/papers/pdfs/arxiv-2605.18033.pdf` (arxiv-2605.18033, paper_pdf): MAD deserves upload budget because the critique depends on technical details: NMF phase-abundance representation, rank-one coregionalized GP, multi-instrument scheduling, replay evaluation, and the mismatch between amorphous-resistance optimization and device-relevant PCM validation.

## Optional Focus Papers

- The source-dossier job may recommend at most two original paper sources.
- Add only the recommended files from the upload set above.
- Prefer the PDF when NotebookLM imports it cleanly; use the paper markdown if the PDF import is slow, noisy, or fails.

Candidate original paper sources:

- `arxiv-2605.18407`: `data/papers/pdfs/arxiv-2605.18407.pdf` or `data/papers/arxiv-2605.18407.md`
- `arxiv-2605.18033`: `data/papers/pdfs/arxiv-2605.18033.pdf` or `data/papers/arxiv-2605.18033.md`
- `arxiv-2605.19278`: `data/papers/pdfs/arxiv-2605.19278.pdf` or `data/papers/arxiv-2605.19278.md`

## Local Provenance

Do not upload these provenance files by default. Use them to audit or debug the generated dossier.
Raw review JSONs contain detailed critique fields and citation pointers, but they are machine-oriented local
provenance. Important review details should be synthesized into `research_dossier.md`, not uploaded as raw JSON.

- `episodes/2026-05-21/02_applied_domain_ml_roundup/script.json`
- `data/reviews/arxiv-2605.18407.json`
- `data/reviews/arxiv-2605.18033.json`
- `data/reviews/arxiv-2605.19278.json`

## Custom Prompt

```text
Use the uploaded research dossier as the controlling factual source material for a NotebookLM Deep Dive.
Keep the tone analytical and concrete.
Use this lead angle as the organizing frame: Proxy-to-workflow gaps in applied autonomous systems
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
