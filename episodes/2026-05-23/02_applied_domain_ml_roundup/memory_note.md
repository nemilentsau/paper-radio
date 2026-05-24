# Memory Note

## Episode

- Episode ID: episode-2026-05-23-02-applied-domain-ml-roundup
- Title: Paper Radio - Applied-domain ML Roundup - 2026-05-23
- Episode type: applied_domain_ml_roundup

## Papers

- `arxiv-2605.20242`
- `arxiv-2605.17334`
- `arxiv-2605.15630`

## Concise Thesis

The strongest framing is applied ML as a cheap triage signal before a costly materials decision.

All three papers choose serious applied bottlenecks and do more than run generic benchmarks. LEAP closes the loop to actual perovskite devices and reports population-level PCE statistics. CausalHealth defines a commissioning-window monitoring workflow and tries to ground one signal against EIS. The reweighting paper directly confronts phase-space overlap and checks one target PMF with an explicit target simulation.

The caution is that a useful triage signal is not yet a trusted decision rule. LEAP has only three prospective additive tests and a weak expert baseline. CausalHealth has seven degradation cells, no healthy negative-control population, and possible leakage from choosing fusion weights on the evaluation cells. The reweighting paper validates a deliberately biased energy-only estimator on one material, one source potential, one CV, and one fully simulated target.

The listener should ask what expensive action each method is meant to change, what false confidence would cost, and which domain baseline would make the claim credible.

## Verdict For The Listener

This is a strong applied-domain ML roundup because all three papers make the cost of scientific evidence visible.

The best opener is LEAP because the experimental loop is concrete: the system picks molecules, one fails, two improve device statistics, and the unresolved question is whether the ML loop or the expert-screened campaign deserves credit. CausalHealth is the highest-stakes caution because a degradation alarm affects safety and operations, yet the validation lacks false-positive calibration. The reweighting paper is the deepest methods segment because it turns a known statistical failure mode into a useful diagnostic and approximation, while openly leaving target-only support failures on the table.

The episode should not flatten these papers into "ML solves materials discovery." A more accurate verdict is that these are useful triage instruments with promising domain contact and incomplete decision validation.

The recurring listener question: if the model is wrong, what expensive action does it cause, and did the paper test that failure mode against the right domain baseline?

## Review Signals

- `arxiv-2605.20242`: research 7.0, podcast 8.1. Claim: LEAP claims that a domain-tuned LLM can turn perovskite-additive literature into interpretable mechanistic descriptors that, when coupled with GP expected-improvement active learning and expert review, helps prioritize precursor additives for higher-efficiency perovskite solar cells. Verdict: Worth covering, but frame it as a promising proof of concept rather than a demonstrated general discovery engine. The domain workflow is perovskite precursor-additive triage for experimental materials scientists; the implied user is deciding which purchasable molecules deserve limited fabrication and characterization slots. The affected scientific step is candidate prioritization before device fabrication. LEAP's later-round device results are genuinely interesting, especially the 2-CNA mean PCE and defect/stability data, but the domain baseline and prior-system comparison are not strong enough to prove that the LLM/active-learning loop beats expert screening, rule-based chemistry, or hard-descriptor Bayesian optimization in real use. The key risk is a plausible mechanistic story that overfits one lab workflow and sends future experiments toward additives that do not transfer.
- `arxiv-2605.17334`: research 6.5, podcast 8.2. Claim: CausalHealth claims that PCMCI and transfer-entropy features from routine Li-ion battery telemetry can detect degradation far before 80% capacity failure, with an RWMHI fusion alarm and an EIS-grounded TE(R->V) health signal. Verdict: Good Paper Radio candidate, but frame it as a promising battery-health monitoring prototype, not solved causal degradation diagnosis. The applied-domain workflow is onboard or lab battery monitoring after a commissioning period; the implied user is a BMS engineer, battery scientist, or fleet operator deciding whether to flag a cell for closer diagnostics, derating, retirement, or experiment follow-up. The affected scientific step is early anomaly triage before conventional capacity failure, not definitive mechanism identification. The right domain baseline is a battery engineer or BMS using capacity, Coulombic efficiency, internal resistance, EIS/ICA/DVA, statistical process control, and SOH/RUL models on the same cells. The validation setting is too small and retrospective to support deployment claims, and the leakage risk is material because detector selection and fusion weights are learned from the evaluation cells. The real-use failure mode is a confident early alarm caused by SOC/protocol/temperature/sensor artifacts rather than degradation, or the opposite: a pack-level degradation mode missed because it does not resemble these seven lab-cell trajectories.
- `arxiv-2605.15630`: research 7.2, podcast 7.8. Claim: A single cheap MLIP umbrella-sampling trajectory can be reweighted to approximate PMFs and activation or reaction free energies for multiple target universal MLIPs, with an energy-only mean-gap estimator rescuing cases where exact FEP collapses. Verdict: Worth covering, but the framing should be 'a useful diagnostic and acceleration trick for MLIP consensus' rather than 'DFT-accurate thermodynamics without new simulations.' For the applied domain, the workflow is computational materials screening: a modeler wants to decide whether a new MLIP changes Li+ transport PMFs enough to justify expensive target umbrella sampling. The affected decision is whether to trust a reweighted barrier/reaction free energy, rerun enhanced sampling, or treat models as a consensus cluster. The appropriate domain baseline is full target-MLIP umbrella sampling, plus DFT/AIMD or experimental transport evidence when claiming physical accuracy. The validation setting is promising but narrow: one material, one CV, one temperature, one source model, and one fully simulated target. Leakage risk is mostly methodological support leakage and analysis-choice leakage, not ordinary supervised-learning leakage. The failure that matters in real use is false confidence: the method cheaply confirms a smooth consensus PMF while the target potential would actually stabilize an unsampled coordination motif, pore configuration, or alternate transition path that changes the barrier.

## Promotion Hints

- Promote only reusable topic, benchmark, method, lab/source, domain, or recurring-red-flag observations.
- Do not promote paper-specific trivia.
- Treat this note as archive evidence for memory curation, not as evidence about future papers.

## Local Provenance

- `episodes/2026-05-23/02_applied_domain_ml_roundup/script.json`
- `episodes/2026-05-23/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.20242.json`
- `data/reviews/arxiv-2605.17334.json`
- `data/reviews/arxiv-2605.15630.json`
