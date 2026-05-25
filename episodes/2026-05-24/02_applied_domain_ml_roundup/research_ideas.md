# Research Ideas

## Episode

- Episode ID: episode-2026-05-24-02-applied-domain-ml-roundup
- Title: Applied-domain ML roundup for 2026-05-24
- Episode type: applied_domain_ml_roundup

## Ideas

### 1. Active Pilot Panels for New-Drug Ranking

- Seed papers: `arxiv-2605.20885`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can cold-start drug-response ranking be improved more by actively choosing a small pilot measurement panel than by improving the drug encoder?
- Scenario: A translational lab has a new compound, a fixed budget for 10 to 50 pilot cell-line or ex vivo measurements, and must rank the remaining samples for follow-up screening.
- Why it is interesting: The paper suggests that a few observations of the new drug can beat elaborate drug representations, but the choice of those observations becomes the real experimental-design problem. This turns cold-start pharmacogenomics from representation learning into active measurement under budget.
- Serious version: Build a value-of-information framework for pilot-response selection: choose pilot samples to maximize downstream within-drug top-k ranking, not random coverage or global prediction error. Compare lineage-balanced, uncertainty-based, mutation-enriched, diversity-based, and analog-aware acquisition policies across GDSC2, CTRPv2, PRISM, and BeatAML-style panels, with explicit accounting for assay noise and pilot cost.
- Tractable first step: Replay the K-shot response-matching setting offline on GDSC2: for each held-out drug, compare random K pilots against lineage-balanced and response-diversity pilot selection, then report per-drug top-k recovery and per-drug rank correlation over many K-subsets.
- Citations:
  - `episodes/2026-05-24/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.20885.json`

### 2. Decision-Valued Descriptor Agents

- Seed papers: `arxiv-2605.14671`
- Priority: primary
- Project shape: focused_project
- Estimated effort: medium
- Research question: Can an agentic descriptor-design loop optimize for materials-screening decisions directly rather than for average property-prediction error?
- Scenario: A materials team wants a ranked shortlist of formulas for synthesis or structural simulation, where false positives, extrapolation to new chemical families, and descriptor complexity have different costs.
- Why it is interesting: Agentic feature generation is most valuable when it changes a scientific choice, not just a regression score. This asks whether automated descriptor search can internalize the cost structure of screening and abstention, which is closer to how formula-only models are actually used.
- Serious version: Turn agentic descriptor discovery into decision-valued feature engineering. The agent would propose formula-derived descriptors, but candidates would be accepted by shortlist utility, OOD abstention behavior, descriptor cost, and robustness across chemical-family splits rather than only random-split MAE. The output would be a descriptor plus a documented decision policy: when to rank, when to defer to structure-aware modeling, and when the formula-only signal is too weak.
- Tractable first step: Take one public materials dataset and replace the validation objective with a synthesis-budget proxy: top-k enrichment under chemical-family holdout plus a penalty for descriptor count. Run a small number of descriptor-search trajectories and compare the selected descriptors against those chosen by MAE alone.
- Citations:
  - `episodes/2026-05-24/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.14671.json`

### 3. Benchmark Variance Ledgers

- Seed papers: `arxiv-2605.20885`, `arxiv-2605.14671`
- Priority: primary
- Project shape: quick_probe
- Estimated effort: small
- Research question: Can benchmark scores be decomposed into within-task signal, task-mean signal, and familiar-unit priors before a field mistakes proxy success for deployable prediction?
- Scenario: A diagnostic package is applied to multitask benchmarks: drug-by-cell response matrices, materials property datasets split by chemical family, and other settings where global scores may hide the decision-relevant unit of comparison.
- Why it is interesting: Many applied ML failures come from a mismatch between the leaderboard metric and the operational comparison. A variance ledger would make that mismatch visible early, before architectural work piles up around a misleading score.
- Serious version: Develop a general score-decomposition toolkit for applied ML benchmarks. For each benchmark, the toolkit would fit null oracles such as task means, unit means, group means, random encoders, and nearest-neighbor family priors, then quantify how much of the headline metric survives within the decision unit. The result would be a reusable measurement layer for deciding whether new architectures are learning the intended relation or exploiting benchmark geometry.
- Tractable first step: Implement the decomposition for one public drug-response matrix and one materials dataset: compare global metrics, per-task metrics, task-mean oracles, unit-mean priors, and family-holdout performance in a single report card.
- Citations:
  - `episodes/2026-05-24/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.20885.json`
  - `data/reviews/arxiv-2605.14671.json`

### 4. Latent Demand Under Usage Caps

- Seed papers: `arxiv-2605.16699`
- Priority: primary
- Project shape: ambitious_direction
- Estimated effort: large
- Research question: Can capped SaaS providers estimate latent demand, reserve risk, and churn when the product itself censors the heaviest users?
- Scenario: An LLM subscription or cloud platform observes usage up to caps, degradation events, overage purchases, support contacts, and churn, but does not directly observe the usage that would have occurred without the cap.
- Why it is interesting: Capped products create their own missing data problem. If the heaviest demand is censored exactly where pricing and capacity risk matter most, providers can systematically underprice, over-tighten, or misread churn caused by the cap rather than by product value.
- Serious version: Build a causal and survival-modeling framework for capped SaaS telemetry. The model would jointly estimate latent demand, cap-hit churn, overage conversion, correlated demand shocks, and marginal-cost exposure under alternative cap policies. The serious version needs provider telemetry or a partner sandbox where cap policies, soft degradation, and user-visible warnings vary over time.
- Tractable first step: Create a semi-synthetic simulator from uncapped or lightly capped usage traces, impose hard caps and soft-degradation rules, then compare naive observed-usage estimates against censored-demand estimators for aggregate loss, cap-hit probability, and churn risk.
- Citations:
  - `episodes/2026-05-24/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.16699.json`

### 5. Usage Caps as Behavioral Interfaces

- Seed papers: `arxiv-2605.16699`
- Priority: secondary
- Project shape: focused_project
- Estimated effort: small
- Research question: How do user-facing cap interfaces change demand, trust, churn, and provider risk compared with invisible throttling or abrupt hard stops?
- Scenario: A capped AI-tool subscription experiments with different cap displays: remaining-budget meters, reset-time indicators, soft-degradation warnings, overage offers, queueing, and hard-stop messages.
- Why it is interesting: The same cap can produce different economics depending on how users experience it. Interface design may reduce reserve risk or churn without changing the nominal plan, which makes cap communication a product-control mechanism rather than a cosmetic layer.
- Serious version: Run field or lab experiments that treat caps as behavioral interfaces, not only actuarial constraints. Measure how different cap disclosures alter usage timing, task batching, willingness to pay, perceived fairness, support burden, churn, and provider-side peak demand. The output would inform product policy as much as risk modeling.
- Tractable first step: Prototype several cap-warning and degradation interfaces around a simulated coding-agent or LLM-product workload, then run a small user study measuring task completion, perceived fairness, and demand shifting near the reset boundary.
- Citations:
  - `episodes/2026-05-24/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
  - `data/reviews/arxiv-2605.16699.json`

## Local Provenance

- `episodes/2026-05-24/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.14671.json`
- `data/reviews/arxiv-2605.20885.json`
- `data/reviews/arxiv-2605.16699.json`
