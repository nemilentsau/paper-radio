## Episode Metadata

- Episode ID: episode-2026-05-22-02-applied-domain-ml-roundup
- Title: Applied-domain ML roundup for 2026-05-22
- Episode type: applied_domain_ml_roundup
- Job ID: episode-2026-05-22-02-applied-domain-ml-roundup-dossier
- NotebookLM dossier output path: episodes/2026-05-22/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md
- Papers: arxiv-2605.19014, arxiv-2605.19050, arxiv-2605.21820
- Lead angle: Applied ML before the expensive handoff

## Why These Papers Are Grouped

These papers are not grouped because they share a domain. They are grouped because each proposes ML as an instrument inside a consequential applied workflow.

SAGA targets lifetime earnings and tax-benefit microsimulation for policy analysts. GPFF targets fast 3D molecular coordinate generation for computational chemistry workflows. DKPL targets expert-guided active microscopy for ferroelectric structure-property discovery.

The shared pattern is promising but risky: each paper turns a messy domain bottleneck into a controllable model output, then validates mostly before the final operational handoff. For SAGA, the handoff is production policy microsimulation and reform counterfactuals. For GPFF, it is physical relaxation, docking, synthesis plausibility, and expert chemistry review. For DKPL, it is live microscope time with blinded, reproducible expert feedback.

## Concise Thesis

The strongest framing is not a leaderboard and not a generic complaint about benchmarks. The episode should ask whether applied ML papers validate the expensive handoff they are trying to influence.

All three papers choose serious domain problems and have podcast-worthy mechanisms. SAGA uses a transformer and conformal calibration to challenge old earnings processes. GPFF gives a clean bridge between diffusion and force-field-style denoising. DKPL replaces scalar objectives with expert pairwise preferences for autonomous microscopy. But the decisive evidence is still thin: partially observed lifetime truth, QM9-only validity without physical stability, and mostly qualitative offline microscopy maps.

The listener should admire the problem selection and still demand the end-to-end proof.

## Per-Paper Claim Versus Evidence

**arxiv-2605.19014 - SAGA**

Claim: a decoder-only transformer with quantile heads and conformal calibration can use rich Swedish register histories to forecast lifetime earnings and tax microsimulation outcomes much better than the canonical GKOS parametric earnings process.

Evidence: the paper reports a large Swedish LISA register setup, roughly 2.14 million individuals and 61.3 million person-years, with GKOS, AR(1), LightGBM, LSTM, and feed-forward baselines. It evaluates CRPS, pinball loss, prediction interval coverage, subgroup coverage, lifetime Gini/top-share summaries, and stylized tax metrics. It also includes unusually broad ablations and robustness checks for an applied arXiv paper.

Main concern: the evidence accounting around time is weak. The stated test cohorts are observed only through ages 37-39 by 2022 after a first-ten-year conditioning window, yet the paper reports h=20 accuracy and h=20 Diebold-Mariano tests. Lifetime and tax claims are anchored to partially observed truth. The calibration split is reused for early stopping, hyperparameter selection, and conformal calibration. Future covariate generation and future calendar-year embeddings are under-specified. The actual Swedish FASIT or ministry production workflow is not benchmarked.

Review scores: research 5.9, podcast 8.1, overclaim 8.2, replication interest 8.4.

**arxiv-2605.19050 - GPFF**

Claim: learning quadratic pseudo-forces around equilibrium molecular geometries gives a time-step-agnostic diffusion-like model that samples valid QM9 structures faster than diffusion baselines and supports shape/scaffold-constrained molecular editing.

Evidence: the method is conceptually clean. GPFF trains a PaiNN-style model on Gaussian-perturbed coordinates with cheap pseudo-force labels, then uses force magnitude as an implicit noise-scale signal. The paper reports QM9 generation with RDKit validity, JS divergence against molecule/property distributions, and neural function evaluation cost. The low-NFE results are strong for the benchmark, and the paper openly identifies and mitigates a compact/spherical shape bias using a learned shape prior and covariance projection.

Main concern: the applied drug-design story is much broader than the validation. QM9 is small and formula/composition is given as input rather than generated. Validity is mainly RDKit parseability/connectivity/radical-free status, not physical stability. There is no direct DFT, MMFF/UFF relaxation, docking, synthesis, protein-pocket, larger-molecule, or blinded scaffold benchmark. The closest molecular baselines such as MoreRed, R-DM, classical conformer pipelines, scaffold/linker tools, and strong 3D diffusion systems are not run head-to-head. Code and data are not currently available.

Review scores: research 7.1, podcast 8.0, overclaim 7.0, replication interest 7.8.

**arxiv-2605.21820 - DKPL**

Claim: autonomous microscopy can be guided by expert pairwise preferences over rich experimental outputs, rather than predefined scalar objectives, while still learning useful nanoscale utility maps for ferroelectric discovery.

Evidence: the problem-method fit is strong. Pairwise preferences, equal ties, confidence weighting, deep-kernel features, and GP uncertainty are all plausible tools for human-in-the-loop active microscopy. The paper tests a BEPS/PbTiO3 setting with loop area as a proxy ground truth, an Auto-3DPFM PZT domain-wall-angle task, and an ErMnO3 head-to-head/tail-to-tail wall-character task. The equal-preference mechanism appears important in the BEPS ablation.

Main concern: validation is mostly visual and qualitative. The paper does not report enough AUC, F1, top-k enrichment, rank correlation, sampling-efficiency curves, confidence intervals, or seed variability. It does not directly benchmark against scalar BO/DKL, random or space-filling sampling, manual microscopist selection, Auto-3DPFM operational baselines, computer-vision segmentation, or multi-expert consensus. Expert feedback is under-specified, and the workflow reads more like offline replay or analysis of existing maps than a deployed closed-loop microscope. There is also a credibility-relevant inconsistency: the abstract mentions bismuth ferrite for the wall-angle task, while the reviewed full text describes rhombohedral polycrystalline PZT.

Review scores: research 6.4, podcast 8.4, overclaim 7.2, replication interest 7.8.

## Strongest Contributions

- SAGA makes a real public-finance bottleneck concrete: forecasting lifetime earnings distributions for tax-benefit microsimulation, not just predicting a benchmark label. Its evaluation breadth is a major positive signal even where the conclusions overreach.
- GPFF offers the cleanest technical mechanism in the batch. The pseudo-force framing explains why one model can act like a diffusion score model and also support direct denoising or constrained editing.
- DKPL has the strongest applied-method fit. Expert pairwise preferences are a sensible response to microscopy objectives that are hard to predefine as one scalar.
- Across the batch, the papers are valuable because they try to move ML into workflows where the user has a costly next action: change a policy model, send a molecule downstream, or spend microscope time.

## Serious Weaknesses And Red Flags

- SAGA's long-horizon and lifetime claims depend on temporal accounting that is not convincing from the review record. h=20 truth appears unavailable for the stated main test cohorts unless the paper is using some non-obvious target construction.
- SAGA's downstream tax evidence uses a stylized fixed-2022 tax calculator and partially observed lifetime truth, not a real reform counterfactual or production microsimulation pipeline.
- GPFF's headline validity is not the same as chemical usefulness. A molecule can satisfy RDKit checks and still be strained, unstable, synthetically implausible, or irrelevant to a binding objective.
- GPFF's composition conditioning gives the model a major part of the generation problem for free, so comparisons to de novo generation claims need care.
- DKPL's central results are too qualitative for its broad autonomous-lab conclusion. Visual overlays can be useful, but they are not enough to establish sampling advantage, expert reproducibility, or closed-loop scientific yield.
- DKPL shifts the bottleneck from scalar objective design to expert availability, consistency, blinding, and fatigue. That is a valid tradeoff, but not a solved autonomy problem.

## Missing Baselines And Ablations

| Paper | Missing domain baselines | Missing ablations or audits |
|---|---|---|
| arxiv-2605.19014 | Actual FASIT or ministry production pipeline; official economist workflow; richer econometric panels; modern sequence forecasters; strong tabular models; complete future-state microsimulation; policy-loss baselines. | Clean conformal split; horizon-censoring audit; future-covariate audit; future-year embedding holdout; attrition/mortality/emigration sensitivity; deployment-realism feature lagging; policy-reform counterfactuals; subgroup calibration by horizon. |
| arxiv-2605.19050 | MoreRed, R-DM, EDM/EGNN/GeoDiff-style generators, RDKit ETKDG plus MMFF/UFF, constrained conformer generation, MLFF relaxation, scaffold/linker and pocket-conditioned tools, chemist-in-the-loop editing. | Formula/composition selection; novelty and memorization; physical relaxation and DFT/force-field stability; pseudo-PES design; shape-prior versus projection; blinded scaffold tasks; noise-estimator calibration; multiple seeds; validity-definition sensitivity. |
| arxiv-2605.21820 | Scalar BO/DKL on the same tasks; random, space-filling, uncertainty, and greedy sampling; prior scalar active-microscopy systems; manual microscopist baseline; Auto-3DPFM vector-angle and wall-charge baselines; CV segmentation; multi-expert consensus. | Quantitative performance for every visual claim; repeated active-learning loops; acquisition-policy sensitivity; tie threshold and confidence-weight sensitivity; feature-extractor ablation; noisy or inconsistent expert simulation; leave-region/sample/material transfer; blinding; closed-loop overhead. |

## Comparison Axes

| Axis | SAGA | GPFF | DKPL |
|---|---|---|---|
| Implied user | Government microsimulation team or policy economist | Computational chemist or molecular-design tool builder | Microscopist or self-driving-lab scientist |
| Model output | Forecast distribution over annual and lifetime earnings | 3D coordinates for a given molecular composition or scaffold | Ordinal utility map from expert pairwise preferences |
| Proxy/control surface | Annual CRPS, pinball loss, coverage, stylized lifetime/tax metrics | RDKit validity, QM9 marginal agreement, NFE, shape/scaffold constraints | Visual agreement with loop area, wall angle, and expert wall-character judgments |
| Expensive handoff | Production tax-benefit modeling and reform-incidence estimates | Force-field/DFT relaxation, docking, synthesis, and expert review | Live microscope allocation and scientific follow-up |
| Main leakage or realism issue | Partial lifetime truth, future covariates, reused calibration split, future year embeddings | Given composition, QM9-only validation, learned property metrics, test-profile-tuned noise distribution | Offline data, non-blinded expert judgments, evaluation labels derived from same processed maps |

## Verdict For The Listener

Cover the batch as high-interest applied ML, not as deployment-ready applied science.

The best practical lesson is that a model can be very useful before it proves the whole workflow. SAGA may be a valuable replacement candidate for old earnings processes, GPFF may be a useful fast geometry proposal engine, and DKPL may be a better interface for exploratory microscopy objectives than forcing everything into a scalar. But each paper still needs stronger handoff validation.

The ranking by podcast value is close. DKPL has the clearest philosophical hook because it challenges scalar-objective self-driving labs. SAGA has the sharpest red flag because its long-horizon accounting undercuts the policy claim. GPFF has the cleanest mechanism and the most legible method story.

The listener question for all three: what exact domain action does this model ask a human or institution to take, and has that action been validated under realistic constraints?

## Source Notes And Local Input Paths

Primary review inputs synthesized into this dossier:

- data/reviews/arxiv-2605.19014.json
- data/reviews/arxiv-2605.19050.json
- data/reviews/arxiv-2605.21820.json

Local paper sources available in the repository:

- data/papers/pdfs/arxiv-2605.19014.pdf
- data/papers/pdfs/arxiv-2605.19050.pdf
- data/papers/pdfs/arxiv-2605.21820.pdf
- data/papers/arxiv-2605.19014.md
- data/papers/arxiv-2605.19050.md
- data/papers/arxiv-2605.21820.md

Recommended NotebookLM upload budget: upload the SAGA PDF and DKPL PDF in addition to this dossier. SAGA anchors the policy and temporal-accounting critique. DKPL anchors the scalar-objective and expert-feedback laboratory critique. GPFF is still covered in the dossier, but if a third source becomes available later, its PDF is the next-best upload for the pseudo-force mechanism and low-NFE sampling details.
