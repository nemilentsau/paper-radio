# NotebookLM Handoff

## NotebookLM Settings

- Format: Deep Dive
- Length: Long
- Do not choose Debate.

## Episode

- Episode ID: episode-2026-07-10-02-applied-domain-ml-roundup
- Title: Applied-domain ML roundup for 2026-07-10
- Episode type: applied_domain_ml_roundup

## Episode Angle

- Lead angle: In applied ML, crossing into a real workflow is evidence of influence—not yet evidence of better decisions.
- Reuse decision: extend
- Brief summary: These papers move applied ML into hospitals, warehouses, atmospheric reconstruction, browser control, autonomous-driving evaluation, materials screening, and criminal investigation. Several provide unusually credible evidence that an ML system changes rankings, actions, latency, attention, or utilization. None fully establishes the next claim in the chain: that the affected decision becomes more appropriate, safer, or more beneficial. The episode follows that evidence ladder and identifies the missing outcome at each domain boundary.
- Selection rationale: The prior episode emphasized that controlled stress tests can expose mechanisms without proving deployment prevalence. This batch extends that frame because it contains stronger contact with real workflows: a preregistered hospital RCT, thousands of warehouse invocations, and an in-situ study with specialist crime analysts. Those studies still stop short at different boundaries—utilization rather than clinical welfare, label agreement rather than operational safety, and interface engagement rather than investigative accuracy. An evidence-ladder frame is therefore more specific and honest than another generic warning about external validity, and it also accommodates the simulation and surrogate-label papers without pretending that all seven share one technical mechanism.

## Papers

- `arxiv-2607.08706`
- `arxiv-2607.08010`
- `arxiv-2607.07879`
- `arxiv-2607.08147`
- `arxiv-2607.07844`
- `arxiv-2607.08518`
- `arxiv-2607.08274`

## Recommended NotebookLM Upload Set

Upload exactly these files for the normal production run:

- `episodes/2026-07-10/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/papers/pdfs/arxiv-2607.08706.pdf`
- `data/papers/pdfs/arxiv-2607.08010.pdf`

Keep `research_dossier.md` as the controlling source even when anchor papers are added.

## LLM Upload Decision

The source-dossier job chose these original paper sources:

- `data/papers/pdfs/arxiv-2607.08706.pdf` (arxiv-2607.08706, paper_pdf): This is the strongest causal anchor in the batch. The original paper would let NotebookLM preserve the exact randomization structure, ITT/LATE distinction, effect sizes, survey limitations, and robustness checks while discussing why changed prescribing and testing do not establish clinical benefit or the proposed guardrail mechanism.
- `data/papers/pdfs/arxiv-2607.08010.pdf` (arxiv-2607.08010, paper_pdf): This is the clearest production-systems counterpoint to the hospital RCT. The paper directly supports discussion of strict node-level testing, trace-and-repair ablations, same-model tool substitution, fallback and drift handling, and the gap between historical-label agreement or invocation counts and prospective operational outcomes.

## Optional Focus Papers

- The source-dossier job may recommend at most two original paper sources.
- Add only the recommended files from the upload set above.
- Prefer the PDF when NotebookLM imports it cleanly; use the paper markdown if the PDF import is slow, noisy, or fails.

Candidate original paper sources:

- `arxiv-2607.08706`: `data/papers/pdfs/arxiv-2607.08706.pdf` or `data/papers/arxiv-2607.08706.md`
- `arxiv-2607.08010`: `data/papers/pdfs/arxiv-2607.08010.pdf` or `data/papers/arxiv-2607.08010.md`
- `arxiv-2607.07879`: `data/papers/pdfs/arxiv-2607.07879.pdf` or `data/papers/arxiv-2607.07879.md`
- `arxiv-2607.08147`: `data/papers/pdfs/arxiv-2607.08147.pdf` or `data/papers/arxiv-2607.08147.md`
- `arxiv-2607.07844`: `data/papers/pdfs/arxiv-2607.07844.pdf` or `data/papers/arxiv-2607.07844.md`
- `arxiv-2607.08518`: `data/papers/pdfs/arxiv-2607.08518.pdf` or `data/papers/arxiv-2607.08518.md`
- `arxiv-2607.08274`: `data/papers/pdfs/arxiv-2607.08274.pdf` or `data/papers/arxiv-2607.08274.md`

## Local Provenance

Do not upload these provenance files by default. Use them to audit or debug the generated dossier.
Raw review JSONs contain detailed critique fields and citation pointers, but they are machine-oriented local
provenance. Important review details should be synthesized into `research_dossier.md`, not uploaded as raw JSON.

- `episodes/2026-07-10/02_applied_domain_ml_roundup/script.json`
- `episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.08706.json`
- `episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.08010.json`
- `episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.07879.json`
- `episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.08147.json`
- `episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.07844.json`
- `episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.08518.json`
- `episodes/2026-07-10/02_applied_domain_ml_roundup/audit/reviews/arxiv-2607.08274.json`

## Custom Prompt

```text
Use the uploaded research dossier as the controlling factual source material for a NotebookLM Deep Dive.
Keep the tone analytical and concrete.
Use this lead angle as the organizing frame: In applied ML, crossing into a real workflow is evidence of influence—not yet evidence of better decisions.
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
