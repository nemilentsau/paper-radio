# NotebookLM Handoff

## NotebookLM Settings

- Format: Deep Dive
- Length: Long
- Do not choose Debate.

## Episode

- Episode ID: episode-2026-07-11-02-applied-domain-ml-roundup
- Title: Applied-domain ML roundup for 2026-07-11
- Episode type: applied_domain_ml_roundup

## Episode Angle

- Lead angle: The domain arbiter is the missing baseline
- Reuse decision: extend
- Brief summary: These seven papers put ML inside consequential clinical, industrial, security, social-science, robotics, policing, and chemistry workflows. Most show that a model or interface can change an intermediate result, but they omit the comparison or adjudicator that could establish whether the resulting domain decision was better. The episode asks who is qualified to say the system worked—and whether that arbiter appears in the evidence rather than only in the deployment story.
- Selection rationale: The earlier applied-roundup frame—“the workflow is the unit of proof”—still fits, but this batch sharpens it into a more actionable question. Across nearly every paper, the decisive omission is an arbiter or comparator at the consequential boundary: clinical adjudication, operator outcomes, competing security defenses, native expert coding, hardware safety measures, analyst decision accuracy, or an expert-only experimental campaign. A generic proxy critique would be accurate but less specific; a hidden-work frame captures three systems but not the whole batch. The domain-arbiter frame accommodates the unusually strong medical field experiment without denying its causal result: access changed real decisions, while appropriateness remains unjudged.

## Papers

- `arxiv-2607.08706`
- `arxiv-2607.08010`
- `arxiv-2607.08147`
- `arxiv-2607.08731`
- `arxiv-2607.08742`
- `arxiv-2607.08274`
- `arxiv-2607.08003`

## Recommended NotebookLM Upload Set

Upload exactly these files for the normal production run:

- `episodes/2026-07-11/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/papers/pdfs/arxiv-2607.08706.pdf`
- `data/papers/pdfs/arxiv-2607.08010.pdf`

Keep `research_dossier.md` as the controlling source even when anchor papers are added.

## LLM Upload Decision

The source-dossier job chose these original paper sources:

- `data/papers/pdfs/arxiv-2607.08706.pdf` (arxiv-2607.08706, paper_pdf): This is the batch’s strongest causal anchor: a preregistered, within-physician field experiment linking chatbot access to administrative prescribing and testing decisions. The original paper would let NotebookLM preserve the design, estimands, adoption rate, spillover tests, and distinction between utilization changes and unmeasured clinical appropriateness.
- `data/papers/pdfs/arxiv-2607.08010.pdf` (arxiv-2607.08010, paper_pdf): This paper provides the clearest systems counterpoint: generated deterministic tools, strict per-node testing, repair, fallback, versioning, shadow review, and live use. Direct access helps explain exactly where repeatability improved while exposing the missing comparison with hand-written SOP automation and the lack of live operational-effectiveness outcomes.

## Optional Focus Papers

- The source-dossier job may recommend at most two original paper sources.
- Add only the recommended files from the upload set above.
- Prefer the PDF when NotebookLM imports it cleanly; use the paper markdown if the PDF import is slow, noisy, or fails.

Candidate original paper sources:

- `arxiv-2607.08706`: `data/papers/pdfs/arxiv-2607.08706.pdf` or `data/papers/arxiv-2607.08706.md`
- `arxiv-2607.08010`: `data/papers/pdfs/arxiv-2607.08010.pdf` or `data/papers/arxiv-2607.08010.md`
- `arxiv-2607.08147`: `data/papers/pdfs/arxiv-2607.08147.pdf` or `data/papers/arxiv-2607.08147.md`
- `arxiv-2607.08731`: `data/papers/pdfs/arxiv-2607.08731.pdf` or `data/papers/arxiv-2607.08731.md`
- `arxiv-2607.08742`: `data/papers/pdfs/arxiv-2607.08742.pdf` or `data/papers/arxiv-2607.08742.md`
- `arxiv-2607.08274`: `data/papers/pdfs/arxiv-2607.08274.pdf` or `data/papers/arxiv-2607.08274.md`
- `arxiv-2607.08003`: `data/papers/pdfs/arxiv-2607.08003.pdf` or `data/papers/arxiv-2607.08003.md`

## Local Provenance

Do not upload these provenance files by default. Use them to audit or debug the generated dossier.
Raw review JSONs contain detailed critique fields and citation pointers, but they are machine-oriented local
provenance. Important review details should be synthesized into `research_dossier.md`, not uploaded as raw JSON.

- `episodes/2026-07-11/02_applied_domain_ml_roundup/script.json`
- `data/reviews/arxiv-2607.08706.json`
- `data/reviews/arxiv-2607.08010.json`
- `data/reviews/arxiv-2607.08147.json`
- `data/reviews/arxiv-2607.08731.json`
- `data/reviews/arxiv-2607.08742.json`
- `data/reviews/arxiv-2607.08274.json`
- `data/reviews/arxiv-2607.08003.json`

## Custom Prompt

```text
Use the uploaded research dossier as the controlling factual source material for a NotebookLM Deep Dive.
Keep the tone analytical and concrete.
Use this lead angle as the organizing frame: The domain arbiter is the missing baseline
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
