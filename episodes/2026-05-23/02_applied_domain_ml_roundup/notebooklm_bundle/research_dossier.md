## Episode Metadata

- Episode ID: episode-2026-05-23-02-applied-domain-ml-roundup
- Title: Paper Radio - Applied-domain ML Roundup - 2026-05-23
- Episode type: applied_domain_ml_roundup
- Job ID: episode-2026-05-23-02-applied-domain-ml-roundup-dossier
- NotebookLM dossier output path: episodes/2026-05-23/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md
- Papers: arxiv-2605.20242, arxiv-2605.17334, arxiv-2605.15630
- Lead angle: Triage signals before expensive materials decisions

## Why These Papers Are Grouped

These papers are grouped because all three treat ML as a triage layer inside expensive materials and energy workflows.

LEAP uses LLM-derived mechanism descriptors and Bayesian optimization to choose perovskite precursor additives worth fabricating. CausalHealth uses directed-dependency and transfer-entropy features to decide when a Li-ion cell should be flagged before conventional capacity failure. The MLIP reweighting paper uses a cheap source umbrella-sampling trajectory to decide whether target interatomic potentials change a Li+ transport PMF enough to justify new enhanced-sampling simulations.

The shared question is not whether the proxy signal is clever. It is whether the signal is reliable enough to change a domain decision: buy and test an additive, alarm on a battery cell, or skip an expensive target simulation.

## Concise Thesis

The strongest framing is applied ML as a cheap triage signal before a costly materials decision.

All three papers choose serious applied bottlenecks and do more than run generic benchmarks. LEAP closes the loop to actual perovskite devices and reports population-level PCE statistics. CausalHealth defines a commissioning-window monitoring workflow and tries to ground one signal against EIS. The reweighting paper directly confronts phase-space overlap and checks one target PMF with an explicit target simulation.

The caution is that a useful triage signal is not yet a trusted decision rule. LEAP has only three prospective additive tests and a weak expert baseline. CausalHealth has seven degradation cells, no healthy negative-control population, and possible leakage from choosing fusion weights on the evaluation cells. The reweighting paper validates a deliberately biased energy-only estimator on one material, one source potential, one CV, and one fully simulated target.

The listener should ask what expensive action each method is meant to change, what false confidence would cost, and which domain baseline would make the claim credible.

## Per-Paper Claim Versus Evidence

**arxiv-2605.20242 - LEAP: A closed-loop framework for perovskite precursor additive discovery**

Claim: a domain-tuned LLM can extract interpretable perovskite-additive mechanism descriptors from literature, combine them with hard molecular features in a GP expected-improvement loop, and help prioritize additives for higher-efficiency perovskite solar cells.

Evidence: the paper trains Perovskite-RL from Qwen3-32B using 1,264 additive papers, evaluates mechanism consistency on a 32-question held-out benchmark from 16 papers, creates five soft descriptor dimensions, and combines them with hard features in a GP surrogate trained on 36 hot-start additives. Experts filter top-50 shortlists for commercial availability, safety, precursor compatibility, and fabrication feasibility. The validation uses one inverted PSC stack, Cs0.05MA0.1FA0.85PbI3, and 0.3 mg/mL additive loading. Three LEAP-prioritized additives are tested: Boc-DCPy, 6-CDQ, and 2-CNA. The first performs worse than control. The later two improve mean PCE over 24 devices: control 19.25%, Boc-DCPy 16.76%, 6-CDQ 20.13%, and 2-CNA 20.87%, with 2-CNA champion PCE 21.32%. Supporting characterization includes FTIR, XRD, UV-Vis, SEM, dark J-V, light-intensity-dependent VOC, SCLC trap density, EQE, and short-term stability measurements.

Main concern: attribution is weak. The successful choices are bundled with expert review, changing candidate pools, prompt updates, and a round-3 functional-group prioritization step. The paper does not prospectively test strong expert-only, rule-based chemistry, random, chemoinformatics, hard-feature BO, or Qwen3 descriptor baselines under the same fabrication budget. The evidence supports a promising proof of concept, not a general additive-discovery engine.

Review scores: research 7.0, podcast 8.1, overclaim 5.6, replication interest 8.0.

**arxiv-2605.17334 - Causal Anomaly Detection for Lithium-Ion Battery Degradation**

Claim: PCMCI and KSG transfer-entropy features from routine Li-ion battery telemetry can detect degradation far before 80% capacity failure, and an RWMHI fusion alarm can improve lead time while an EIS comparison grounds TE(R->V) physically.

Evidence: the paper uses a commissioning-only workflow over per-cycle voltage, current, temperature, and constructed resistance R=V/abs(I). It evaluates alarm timing retrospectively on seven public degradation cells from MIT-Stanford MATR, NASA PCoE, and CALCE CS2, spanning LFP and LCO chemistries. It reports that the Magnitude-shift class reaches 100% detection on the tested degradation cells, and that RWMHI improves lead time on long-lived cells. It also compares TE(R->V) with charge-transfer resistance from one CALB NMC prismatic cell measured at 11 aging checkpoints and three temperatures.

Main concern: the validation is too small and too retrospective for deployment claims. There is no clear healthy or minimally aging negative-control population, no held-out cell or chemistry split for selecting detector components and fusion weights, and no direct BMS, statistical process-control, ICA/DVA, EIS-trend, SOH/RUL, or battery-engineer baseline under the same commissioning-only rule. Several dramatic lead times are constrained by the rolling-normalizer floor rather than pure early-warning skill. SOC, protocol, temperature, sensor drift, and constructed-resistance artifacts remain serious confounders.

Review scores: research 6.5, podcast 8.2, overclaim 7.1, replication interest 8.6.

**arxiv-2605.15630 - Reweighting free energy profiles between universal machine learning interatomic potentials for fast consensus building**

Claim: one cheap source-MLIP umbrella-sampling trajectory can be reweighted to approximate PMFs and activation or reaction free energies for multiple target MLIPs, with an energy-only mean-gap estimator stabilizing cases where exact FEP collapses.

Evidence: the applied system is Li+ diffusion through a water-solvated chabazite zeolite with 601 atoms at 450 K. The workflow uses MACE-MP0 as a source model, 54 umbrella windows, about 2.1 million source frames, 540,000 downsampled frames, and target-energy evaluation across several universal MLIPs. The paper shows direct exponential reweighting failing and Gaussian reweighting remaining noisy for MACE-MATPES, then uses an energy-only correction. It validates that approximation against one full MACE-MATPES target umbrella-sampling PMF, reports approximate 4 kJ/mol agreement for derived thermodynamics, and uses reweighting entropy as a phase-space-overlap diagnostic.

Main concern: the central estimator intentionally drops variance and entropic free-energy terms, so its clean curves do not imply correctness. Its uncertainty bands capture finite-sample precision, not systematic bias from the neglected entropy. Only one target receives a full target-potential umbrella-sampling validation. The rest of the MLIP suite is mostly consensus and clustering, not accuracy against DFT/AIMD or experiment. If a target potential stabilizes a basin, solvent coordination state, zeolite rearrangement, or alternate transition path absent from the source trajectory, reweighting cannot recover it.

Review scores: research 7.2, podcast 7.8, overclaim 5.8, replication interest 8.4.

## Strongest Contributions

- LEAP is the most concrete closed-loop lab story. It moves from literature-derived descriptors to candidate ranking to fabricated solar-cell devices, and it reports one failed candidate rather than only successes.
- CausalHealth has the sharpest operational motivation. Early degradation alarms matter for battery safety, warranty, fleet health, and experimental screening, and the paper is unusually clear that its causal language means statistical directed dependency, not intervention-proven physical causation.
- The reweighting paper has the cleanest statistical diagnosis. It shows why exact exponential reweighting breaks in a realistic 601-atom system, quantifies overlap with reweighting entropy, and tests the proposed shortcut against one explicit target PMF.
- Across the batch, the papers are valuable because they face the cost structure of materials work: fabrication slots, diagnostic follow-up, and enhanced-sampling simulations are scarce.
- The strongest common positive is domain coupling. None of the three papers is just a leaderboard; each wraps ML around a recognizable scientific decision.

## Serious Weaknesses And Red Flags

- LEAP's prospective evidence is tiny for a discovery framework: three LEAP-prioritized additives, one per round, in one lab workflow, one device architecture, one composition, and one additive dose.
- LEAP cannot cleanly separate the LLM descriptors, GP expected improvement, expert gate, changing candidate pools, prompt feedback, and functional-group prioritization step.
- CausalHealth's "100% detection" is based on seven known degradation cells and says little about precision, false alarms, healthy cells, pack-level variation, or field deployment.
- CausalHealth's most impressive lead times are partly entangled with the rolling z-score warmup floor, and the RWMHI weights are selected on the same small evaluation set used for the reliability claim.
- CausalHealth's causal interpretation is vulnerable to SOC, protocol, temperature, and constructed R=V/abs(I) dependencies.
- The reweighting paper's energy-only estimator is a lower-bound-style approximation, not a complete free-energy estimator.
- The reweighting paper validates only one full target umbrella-sampling PMF; broad claims about cross-model consensus and high-fidelity thermodynamics are broader than the evidence.
- All three papers risk false confidence: plausible additives that do not transfer, battery alarms caused by protocol artifacts, or smooth reweighted PMFs that miss target-only states.

## Missing Baselines And Ablations

| Paper | Missing domain baselines | Missing ablations or audits |
|---|---|---|
| arxiv-2605.20242 | Strong expert-only ranking from the same library; randomized and diversity selection; literature-rule functional-group scoring; RDKit or chemoinformatics BO; hard-feature GP/EI; common additive controls; external-lab or alternate-stack validation. | Prospective component ablation under the same fabrication budget; frozen candidate pool and filters; bypassed top-EI candidate tests; dose and processing sweeps; batch, substrate, operator, and blinding controls; temporal leakage audit; prompt-feedback ablation; cross-composition transfer. |
| arxiv-2605.17334 | Conventional BMS thresholds using capacity, Coulombic efficiency, resistance, relaxation, and temperature; SPC baselines; ICA/DVA; EIS trend baselines; Severson-style early-life features; modern SOH/RUL and anomaly models; battery-engineer review. | Leave-one-cell, leave-one-dataset, and leave-one-chemistry selection of components and weights; healthy and protocol-shift negative controls; SOC residualization; surrogate/null tests for TE and PCMCI; R-proxy removal; alarm-rule sensitivity; multi-seed neural detectors; broader EIS validation. |
| arxiv-2605.15630 | Full target umbrella sampling for several MLIPs; DFT/AIMD or experimental diffusion/barrier checks; BAR/MBAR, bridged free-energy, thermodynamic-integration, or nonequilibrium-switching alternatives; shorter target-simulation compute baseline; alternative source models; bidirectional reweighting. | Calibrate reweighting entropy against true PMF error; vary source frames per window; compare direct, Gaussian, and energy-only estimators across every validated target; vary 3-state split, CV binning, smoothing, and MBAR settings; reverse source-target direction; stress-test target-only basins and alternate pathways; estimate systematic entropy-term uncertainty. |

## Comparison Axes

| Axis | arxiv-2605.20242 | arxiv-2605.17334 | arxiv-2605.15630 |
|---|---|---|---|
| Implied user | Perovskite experimentalist choosing purchasable additives | BMS engineer, battery scientist, or fleet-health analyst | Computational chemist, materials modeler, or MLIP developer |
| Cheap ML signal | LLM mechanistic descriptors plus GP expected improvement | PCMCI edges, KSG transfer entropy, detector bundles, RWMHI | Source-trajectory target-energy gaps and energy-only PMF correction |
| Expensive decision | Which additive to formulate, fabricate, and characterize | Whether to flag a cell for inspection, derating, retirement, warranty action, or EIS follow-up | Whether to trust a reweighted PMF or rerun target enhanced sampling |
| Best evidence | Actual devices, n=24 PCE statistics, characterization, and reported failure of Boc-DCPy | Seven retrospective degradation cells plus one EIS comparison to charge-transfer resistance | Full MACE-MATPES target umbrella PMF for one low-overlap target |
| Main baseline gap | No strong budget-matched expert, chemistry-rule, random, or hard-descriptor BO prospective comparison | No healthy negative controls or direct BMS/SPC/ICA/DVA/SOH baseline under the same commissioning rule | Too few full target PMFs and no DFT/AIMD or experimental thermodynamic truth |
| Main deployment failure | A plausible LLM mechanism sends scarce device tests toward non-transferable additives | SOC, protocol, temperature, or sensor artifacts trigger false alarms or hide real degradation | Target-only states are missing from the source support, so the PMF looks stable while missing the real barrier |

## Verdict For The Listener

This is a strong applied-domain ML roundup because all three papers make the cost of scientific evidence visible.

The best opener is LEAP because the experimental loop is concrete: the system picks molecules, one fails, two improve device statistics, and the unresolved question is whether the ML loop or the expert-screened campaign deserves credit. CausalHealth is the highest-stakes caution because a degradation alarm affects safety and operations, yet the validation lacks false-positive calibration. The reweighting paper is the deepest methods segment because it turns a known statistical failure mode into a useful diagnostic and approximation, while openly leaving target-only support failures on the table.

The episode should not flatten these papers into "ML solves materials discovery." A more accurate verdict is that these are useful triage instruments with promising domain contact and incomplete decision validation.

The recurring listener question: if the model is wrong, what expensive action does it cause, and did the paper test that failure mode against the right domain baseline?

## Source Notes And Local Input Paths

Primary review inputs synthesized into this dossier:

- data/reviews/arxiv-2605.20242.json
- data/reviews/arxiv-2605.17334.json
- data/reviews/arxiv-2605.15630.json

Local paper sources available in the repository:

- data/papers/pdfs/arxiv-2605.20242.pdf
- data/papers/pdfs/arxiv-2605.17334.pdf
- data/papers/pdfs/arxiv-2605.15630.pdf
- data/papers/arxiv-2605.20242.md
- data/papers/arxiv-2605.17334.md
- data/papers/arxiv-2605.15630.md

Recommended NotebookLM upload budget: upload arxiv-2605.20242 and arxiv-2605.17334 in addition to this dossier. LEAP anchors the concrete device-fabrication loop and materials characterization critique. CausalHealth anchors the alarm-timing, causal-feature, and EIS-grounding critique. If a third original source becomes available later, arxiv-2605.15630 is the next-best upload for the PMF reweighting equations and estimator-failure figures.
