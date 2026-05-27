## Episode Metadata

Episode ID: episode-2026-05-26-02-applied-domain-ml-roundup

Title: Applied-domain ML roundup for 2026-05-26

Episode type: applied_domain_ml_roundup

Lead angle: The workflow is the unit of proof.

Papers covered:

- arxiv-2605.25878: PulmoFoundation, a lung pathology foundation model.
- arxiv-2605.25652: LLM judges for Thai bar-exam essay grading.
- arxiv-2605.26074: StakeBench, a prediction-market comment benchmark grounded in positions and later actions.
- arxiv-2605.25836: TTPRINT, an LLM pipeline for MITRE ATT&CK extraction from CTI reports.
- arxiv-2605.25949: WaveLiT, compact wavelet/multiscale neural PDE surrogates.
- arxiv-2605.25937: A large adversarial PE malware dataset and poisoning study.
- arxiv-2605.25868: VR drone human-AI teaming with adaptive EEG/cBCI fusion.
- arxiv-2605.25856: Human use of answer-only, summary-trace, and full-trace AI help on LSAT reasoning.
- arxiv-2605.25682: Prism-style compressed distributed Transformer inference on Jetson Orin Nano devices.

## Why These Papers Are Grouped

These are applied-domain ML papers where the main question is not just whether a model improves a metric. The question is whether the paper tests the same object that a real workflow would rely on.

PulmoFoundation is about pathology decisions, not just slide classification. The Thai bar-exam paper is about professional grading disagreement, not just LLM judge consistency. StakeBench is about revealed market commitments, not generic sentiment. TTPRINT is about analyst-usable ATT&CK evidence, not only document-level labels. WaveLiT is about scientific surrogate reliability, not isolated one-step error. The malware dataset is about defensive robustness, not just evasion of an old static classifier. The drone/cBCI paper is about operational human-AI decisions, not offline simulated teams. The LSAT trace study is about user calibration, not whether traces feel persuasive. The Jetson paper is about real edge deployment constraints, not only theoretical distributed speedup.

The common issue is the applied handoff: what decision, threshold, label, evidence span, rollout, or hardware path will be trusted after the model speaks?

## Concise Thesis

The strongest theme is that the workflow is the unit of proof.

The best papers in this batch make the workflow visible. PulmoFoundation tests a lung-pathology model across retrospective cohorts, a blinded prospective cohort, and a randomized reader study. The Thai legal-grading paper shows that high LLM agreement can still miss a legitimate strict examiner interpretation. StakeBench replaces sentiment labels with public position and action records. TTPRINT decomposes CTI extraction into behavior, span, candidate technique, and verification.

The skeptical throughline is that many applied claims still stop one step short of the real handoff. A one-step PDE surrogate can fail during rollout. A PE file can evade EMBER without proving preserved malicious behavior. An offline EEG fusion system can look useful before live team interaction, fatigue, communication, and asymmetric mission costs are tested. A visible reasoning trace can raise trust without improving calibration. A two-Jetson prototype can expose a real bottleneck while still falling short of a practical edge-foundation-model deployment claim.

This is not an anti-benchmark episode. It is an episode about choosing the right benchmark unit: patient decision, grading dispute, market commitment, analyst evidence span, physical rollout, executable malware behavior, live team decision, calibrated human choice, or full system latency.

## Per-Paper Claim Versus Evidence

### arxiv-2605.25878: PulmoFoundation

Claim: Lung-specific continual pretraining on Virchow2 yields a clinically validated foundation model for biopsy, frozen-section, resection, biomarker, molecular, and prognostic lung pathology decisions.

Evidence: The paper has unusually broad validation for computational pathology: 66,146 whole-slide images overall, 39,503 WSIs and 88 million patches for lung-specific continual pretraining, 26,643 WSIs for downstream evaluation, 32 tasks, 32 internal cohorts, 21 external cohorts, and 8 external institutions. It also includes a blinded prospective observational study of 1,357 consecutive patients and a randomized crossover reader study with eight pathologists and 616 selected cases.

What makes it strong: It treats pathology as a workflow. The paper reports prospective model predictions before final diagnosis, clinically framed triage operating points, frozen-section runtime, pathologist accuracy and time, confidence, agreement, carryover, and automation-bias analysis.

Main caution: The clinical-validation language is still stronger than the deployment evidence. The prospective study is single-center and observational. The reader study is controlled and cleaner than daily practice. Many hard cases are excluded. Triage thresholds appear to be selected by sweeping scores on the prospective cohort they are reported on. The RCT automation-bias result is serious: when the displayed model label was wrong, pathologists matched the wrong label in 84 of 96 observations.

Workflow verdict: This is the clinical anchor paper, but the episode should treat it as impressive staged validation, not proof that the model can safely remove second review, skip stains, or guide surgery without further deployment evidence.

### arxiv-2605.25652: Thai bar-exam LLM judges

Claim: On Thai bar-exam free-form essays, LLM judges can look more stable than expert humans because they converge on a majority human rubric interpretation while failing to represent a legitimate minority expert reading.

Evidence: The design gives human cross-graders and LLM judges the same question, regulation, gold answer, and candidate answer. Phase 1 hides LLM-generated answers inside normal booklet-style grading. Phase 2 cross-grades five selected answers across three questions, giving 15 cells scored by all humans and LLMs. The key empirical pattern is localized: Q1 and Q3 are stable, while Q2 and especially omitted Section 1023/1 citations drive disagreement.

What makes it strong: It does not merely say LLM judges agree more than humans. It shows where agreement breaks and why. The machines mostly align with the B/C majority interpretation on contested cells, while examiner A applies a stricter reading.

Main caution: The most interesting conclusion rests on a tiny empirical object: 15 cross-graded cells, three human examiners, and three contested cells. The strict reading is represented by one examiner. High-stakes grading often uses calibration, anchor scripts, moderation, or adjudication, which are not tested as operational alternatives.

Workflow verdict: This is the cleanest evaluation-validity paper in the batch. Its warning is that consistency is not the same as validity when the domain itself contains legitimate expert disagreement.

### arxiv-2605.26074: StakeBench

Claim: Prediction-market comments should be evaluated against what speakers actually had at stake. Current LLMs weakly recover committed side, mostly fail to predict later trading action, and do not beat a stake-weighted baseline for aggregate odds direction.

Evidence: The dataset contains 560,876 comments from 2,261 resolved markets across Polymarket and Manifold, with position records, later action records, and odds windows. Tasks move from commitment detection to side inference, later action prediction, and aggregate odds-direction prediction. The evaluation covers 15 models and 18 topic-platform splits.

What makes it strong: The target is better than sentiment. Market comments are strategic, and public positions are a concrete behavioral proxy. The paper also distinguishes observable commitments from private beliefs and says G4 is not a causal price-impact estimate.

Main caution: G3 action labels are fragile. Polymarket's comment and activity APIs use different identifiers, so only 14.1 percent of positioned comments can be matched to later position-change records, compared with 86.0 percent on Manifold. Public market data through March 2026 also creates contamination risk, and fixed zero-shot prompts are not a benchmark ceiling.

Workflow verdict: Strong benchmark-construction paper. The real warning is that a model may read market rhetoric while failing to identify skin in the game, durable action, or actual exposure changes.

### arxiv-2605.25836: TTPRINT

Claim: Decomposing CTI reports into atomic behaviors, lexically grounding each behavior to a source span, and verifying candidate MITRE ATT&CK techniques against official definitions improves document-level TTP extraction.

Evidence: The pipeline uses behavior extraction, deterministic evidence localization, candidate proposal, and evidence-plus-definition verification. The authors build TTPRINT-Bench with qualified annotators, guideline review, pilot annotation, double annotation, adjudication, drift checks, and honeypots. They report 87.39 macro-F1 on TTPRINT-Bench versus 58.02 for CoT GPT-4o.

What makes it strong: The pipeline maps well to an analyst workflow: find behaviors, ground them in text, map to ATT&CK, and verify against definitions. It also produces localized evidence spans, which are more useful than unsupported labels.

Main caution: The comparison set is thin. The strongest empirical comparisons are TTPDrill and simple GPT-4o prompting baselines, not supervised systems, analyst teams, vendor mappings, commercial CTI platforms, or retrieval-first methods. The metric is document-level parent-technique set F1, which can hide weak evidence spans, missing sub-techniques, wrong tactic context, and analyst-relevant errors.

Workflow verdict: Promising evidence-grounded prompting, but not yet proof of analyst-grade ATT&CK mapping in live intelligence operations.

### arxiv-2605.25949: WaveLiT

Claim: Small neural PDE solvers with wavelet and multiscale spatial priors can rival much larger PDE foundation models where the prior matches the dynamics, and their failures show the limits of that prior.

Evidence: The authors test 1.2M and 9.5M WaveLiT specialists on eight TheWell benchmarks, run PDEArena Navier-Stokes ablations, and compare with large baselines such as MPP-A ViT-L, Poseidon-L, DPOT-H, and Walrus. They also train a 10M multitask WaveLiT-FM across all eight datasets.

What makes it strong: The paper is honest about long-horizon degradation. It supplies ablations for tokenization, multiscale processing, mixer components, loss terms, sampling, and rollout fine-tuning. It also makes a useful compute-accessibility point: small single-GPU specialists are much easier to reproduce than billion-parameter PDE models.

Main caution: The causal attribution is not fully isolated. Many comparisons use external foundation-model baselines with different training data, compute budgets, objectives, and implementation choices. The largest component gains seem to come from multiscale/local spatial processing more than wavelets alone. The validation is benchmark VRMSE, not classical-solver speed at fixed physical tolerance, conserved quantities, uncertainty, or expert scientific acceptance.

Workflow verdict: Good parameter-efficiency paper, but not proof that small models generally beat PDE foundation models or are reliable scientific simulators. The real-use risk is excellent one-step error followed by unstable rollout.

### arxiv-2605.25937: adversarial PE malware dataset

Claim: The paper releases a large, metadata-rich adversarial PE malware dataset from RawMal-TF and shows that static malware classifiers can be evaded and quietly poisoned by mislabeled adversarial samples.

Evidence: The artifact includes tens of thousands of adversarial PE files from five generator families and six configurations, with EMBER, EMBER2024, and VirusTotal-oriented metadata. The authors use Docker isolation, PE filtering, classifier scripts, and live VirusTotal state management. They also test adversarial training and poisoning on EMBER-feature LightGBM classifiers.

What makes it strong: The artifact and metadata are useful. The paper is candid about generator failures: duplicates, unmodified samples, oversized outputs, unreliable runtime, and obsolete-target limitations. It also asks an important question: correctly labeled adversarial samples can harden a detector, while mislabeled samples can damage it.

Main caution: The headline evasion rates are mainly against EMBER 2018, and several generators directly optimize for EMBER. The paper does not validate malicious functionality after mutation. VirusTotal results are hard to map to customer-configured AV or EDR. The poisoning setup uses synthetic tau-mislabelling rather than a demonstrated real data-ingestion failure.

Workflow verdict: Valuable research dataset, weak operational security proof. The key applied risk is a defender training on mislabeled adversarial malware and preserving clean-test F1 while adversarial detection collapses.

### arxiv-2605.25868: VR drone human-AI teaming with cBCI

Claim: AI feedback timing and reliability create distinct human-AI failure modes in a VR drone task, and an adaptive Riemannian cBCI fusion method can recover team accuracy by detecting pre-decisional neural evidence before behavioral trust is corrupted.

Evidence: Seventeen analyzed participants perform a VR drone-style target/non-target task with AI cues, confidence ratings, EEG, and deadline pressure. The paper compares human response time, confidence, BCI labels, and mixed fusion across offline simulated teams of size 2, 4, 6, and 8.

What makes it strong: The conceptual question is good. Fast wrong AI and delayed wrong AI may fail differently. The paper reports concrete failure-mode numbers: fast deception pushes individuals toward 50.2 percent accuracy and caps behavioral N=8 teams near 74.15 percent, while slow deception leaves more recoverable signal.

Main caution: The causal design is confounded. The fast and slow AI conditions differ in both latency and reliability. The sample is small. The 11.7 million simulated decisions are combinatorial resamplings of the same participants and trials. The adaptive Oracle's phase and reaction-time-window selection is a leakage risk if not nested. Zero-weighting uses correctness labels. There is no live multi-operator cBCI system.

Workflow verdict: Strong idea, weak deployment proof. Cover as a provocative neuroergonomics prototype, not a breakthrough in operational human-AI teams.

### arxiv-2605.25856: AI reasoning traces in LSAT assistance

Claim: In AI-assisted LSAT reasoning, showing LLM reasoning traces increases trust and hedonic appeal but does not improve performance or calibration; verbose full traces can make users perform worse while feeling confident.

Evidence: A preregistered between-subjects HCI experiment uses 559 US-based English-fluent Prolific participants solving ten randomized LSAT-style logical reasoning problems with mandatory AI interaction. Conditions are GPT-5 answer-only, gpt-oss-20b full reasoning traces with answer hidden behind a reveal button, and GPT-5 summary traces with summary and final answer together. Outcomes include score, perceived score, overestimation, confidence, workload, trust, usability, user experience, motivation, and qualitative trace-use coding.

What makes it strong: The result is timely and concrete. Summary traces preserve answer-only performance while increasing trust and user experience. Full traces correlate with worse objective performance and larger overestimation. The authors include model-wrong items and report model-alone performance.

Main caution: The most provocative causal claim is confounded. Full traces change model identity, trace length, and reveal mechanics at once. There is no human-only baseline, no expert or LSAT-trained baseline, no optional expandable-trace interface, and no longitudinal learning or deskilling measure.

Workflow verdict: The reliable takeaway is narrower than the headline: visible reasoning is a persuasive interface artifact, not a proven calibration aid.

### arxiv-2605.25682: Prism on Jetson Orin Nano

Claim: On two Jetson Orin Nano boards, full-tensor distributed Transformer inference is defeated by GLOO CPU-GPU staging, but compressed Segment Means plus offline profiling can choose local or distributed execution and beat static full-tensor exchange on latency and energy.

Evidence: The paper tests two Jetson Orin Nano boards over WiFi 6E, with PyTorch distributed/GLOO, tc netem bandwidth throttling from 200 to 900 Mbps, jtop energy readings, profiler breakdowns, ViT on CIFAR-10, batch sizes 1 to 32, and 20-run averages. It reports compute, communication, and CPU-GPU staging components.

What makes it strong: The hardware bottleneck is real and useful. On this platform, the communication cost is not only wireless bandwidth; host-staged CPU-GPU transfer matters. The adaptive single-device fallback is also the right practical instinct.

Main caution: The gains are mainly against Voltage full-tensor exchange, which is a poor choice on this hardware. At batch sizes 1 to 4, some Prism numbers are effectively single-device fallback, not distributed-inference wins. The validation is narrow: two boards, one router, one ViT/CIFAR-10 workload, one main compression rate, and limited accuracy checks.

Workflow verdict: Good systems lesson: data movement beats FLOP-count intuition. But it is not yet a broad foundation-model-at-the-edge deployment result.

## Strongest Contributions

PulmoFoundation has the strongest evidence stack. It is rare to see a computational pathology foundation-model paper combine broad retrospective cohorts, external institutions, a blinded prospective cohort, clinically framed triage thresholds, runtime analysis, and a reader RCT with automation-bias analysis.

The Thai bar-exam paper has the cleanest evaluation insight. LLM agreement can mean convergence on one professional interpretation, not reliable representation of the domain's uncertainty.

StakeBench has a strong benchmark idea. Public position, stake, later action, and odds-window records are better aligned to prediction-market discourse than ordinary sentiment labels.

TTPRINT has a practical decomposition. Behavior extraction, evidence localization, proposal, and verification are closer to how a CTI analyst might audit model output than a single-shot document classifier.

WaveLiT is valuable because it reports both gains and failures. It does not hide rollout degradation, and it gives the field a compact accessible architecture to test against giant PDE models.

The adversarial PE malware paper is useful as an artifact. Its metadata and failure documentation may be more valuable than its headline evasion rates.

The drone/cBCI paper gives a memorable hypothesis: automation bias may depend on timing, not only reliability or trust in the abstract.

The LSAT trace paper gives a concrete HCI warning: traces can improve the felt quality of interaction without improving decision quality.

The Jetson paper gives a grounded systems warning: hidden data movement can erase distributed-inference speedups.

## Serious Weaknesses And Red Flags

The biggest cross-paper red flag is proxy substitution.

In pathology, the proxy risk is treating a single-center prospective observational study plus a controlled reader RCT as live clinical validation. The hard deployment cases include equivocal biopsies, unclear frozen sections, poor slides, prior treatment, missing slides, and cases requiring additional IHC confirmation.

In legal grading, the proxy risk is treating agreement as validity. A stable LLM panel can erase a minority expert interpretation that the exam system may need to preserve or adjudicate.

In prediction markets, the proxy risk is treating observable positions as private beliefs, or treating aggregate odds-window prediction as evidence of comment impact. The paper is careful, but users may overread it.

In CTI extraction, the proxy risk is treating document-level parent-technique F1 as analyst-ready ATT&CK mapping. Real workflows need evidence quality, sub-techniques, tactic context, procedure examples, and detection utility.

In PDE surrogate modeling, the proxy risk is treating one-step or short-window VRMSE as scientific simulation trust. The use case often needs long rollouts, conserved quantities, uncertainty, stability, and physical observables.

In adversarial malware, the proxy risk is treating PE validity and static EMBER evasion as live behavior-preserving malware defense evidence. Functionality preservation is not validated.

In drone/cBCI teaming, the proxy risk is treating offline simulated teams as operational teams. There is no live team communication, adaptation, mission cost, or real closed-loop BCI.

In AI reasoning traces, the proxy risk is treating user trust and interface appeal as calibration. The paper actually shows that trust can rise without better performance.

In edge inference, the proxy risk is treating a two-Jetson ViT/CIFAR-10 prototype as evidence for foundation-model deployment at the edge. The systems bottleneck is real, but the deployment claim is broader than the evidence.

## Missing Baselines And Ablations

PulmoFoundation needs fixed-threshold validation on a separate prospective site, no-overlap pretraining/evaluation ablations, clinical-feature baselines for survival and lymph-node prediction, task-specific lung pathology models, pathologist workflow baselines, calibration baselines, and RCT interface ablations.

The Thai bar-exam study needs calibrated and adjudicated human-grading baselines, more examiners, structured rubric and checklist baselines, alternative gold answers, Thai-only versus translation comparisons, and repeated model-time replication.

StakeBench needs lexical/sentiment baselines, market-feature baselines, user-history baselines, trainable supervised reference models, human market-regular comparisons, and leakage checks around public market outcomes.

TTPRINT needs comparisons against supervised systems, retrieval-first systems, vendor ATT&CK mappings, commercial or open CTI extraction tools, analyst workflows, sub-technique extraction, evidence-span correctness, contamination-resistant time splits, and cost/latency reporting.

WaveLiT needs compute-matched neural baselines, classical solver speed/error baselines, physics-aware metrics, direct tokenizer ablations across all datasets, scaling curves inside WaveLiT, resolution and boundary-condition shifts, uncertainty estimates, and long-horizon stability audits.

The adversarial malware dataset needs functionality validation in sandbox or emulator, modern static and dynamic malware baselines, commercial AV/EDR workflow comparisons, YARA/signature checks, chronological splits, false-positive analysis on goodware, generator-family ablations, and rerun poisoning after removing faulty samples.

The drone/cBCI paper needs a fully crossed latency-by-reliability design, matched error rates across AI conditions, nested adaptive model selection, live closed-loop cBCI, no-EEG timing baselines, leave-one-participant-out validation, cost-sensitive false-target/missed-target metrics, and operational crew baselines.

The LSAT trace paper needs a human-only baseline, same-model trace-format comparisons, optional expandable trace UI, expert or LSAT-trained participant baselines, trace faithfulness manipulations, and longitudinal calibration or deskilling tests.

The Jetson paper needs optimized single-device baselines with TensorRT or quantization, wired Ethernet, larger and more varied edge hardware, 3+ devices, more architectures and sequence lengths, real WiFi interference, thermal and power-mode ablations, and application-level pipeline latency.

## Comparison Axes

Workflow closeness:

- Highest: PulmoFoundation, because it includes prospective clinical data and a reader study, though still not live deployment.
- Strong: Thai bar-exam grading, because the disagreement is tied to the actual rubric and examiner behavior.
- Strong for benchmark construction: StakeBench and TTPRINT, because they define labels and evidence closer to domain actions than generic text labels.
- Medium: Jetson Prism, because it uses real hardware but a narrow workload.
- Lower: WaveLiT, adversarial malware, drone/cBCI, and LSAT traces, because their most important operational claims need broader or cleaner workflow validation.

Most podcast-worthy mechanisms:

- PulmoFoundation: impressive validation can coexist with dangerous automation bias.
- Thai grading: machines agree by choosing one human interpretation.
- StakeBench: language about a market is not the same as a committed position.
- TTPRINT: evidence spans matter because unsupported ATT&CK labels are not analyst artifacts.
- WaveLiT: one-step simulation success can fail when rolled forward.
- Malware dataset: fooling EMBER is not the same as proving real-world malware evasion.
- Drone/cBCI: fast wrong AI may corrupt behavior before people can resist it.
- LSAT traces: explanations can make users feel better without making them more right.
- Jetson inference: the slow part may be the hidden data path, not the model math.

Deployment-risk axis:

- Clinical and legal papers have high consequence because labels affect diagnosis, testing, surgery, or professional qualification.
- Security papers have high operational consequence because false ATT&CK mappings or mislabeled adversarial malware can misdirect defenses.
- Human-AI interface papers have high behavioral consequence because persuasive or fast AI can increase overreliance.
- Scientific and edge-systems papers have high infrastructure consequence because unstable surrogates or stale runtime policies can quietly miss the real objective.

## Verdict For The Listener

This is a strong applied-domain roundup if the episode keeps asking one question: what exactly is being trusted at the handoff?

PulmoFoundation should open the episode because it is the best positive case: large data, external cohorts, prospective validation, and a reader study. The caution is not that the paper is weak. The caution is that even a strong clinical-AI paper can still be short of live workflow proof, especially when thresholds are selected on the reported prospective cohort and pathologists tend to follow wrong AI labels.

The Thai bar-exam paper should follow because it generalizes the evaluation lesson. High agreement is not enough when the domain contains legitimate expert disagreement. The episode can use this as the cleanest statement of the thesis: a judge must represent the workflow's dispute structure, not just produce stable scores.

StakeBench and TTPRINT are the benchmark-construction middle section. Both are interesting because they choose better units: position and action records for market comments, evidence spans for ATT&CK extraction. Both still need stronger baselines and transfer checks before they become operational systems.

WaveLiT, adversarial malware, the drone/cBCI paper, LSAT traces, and Jetson Prism make the skeptical applied-claims section. Each paper has a real contribution, but each also shows how easy it is to validate the wrong unit: one-step error instead of rollout, EMBER evasion instead of functional malware behavior, offline simulated teams instead of live operations, trust ratings instead of calibration, and full-tensor distributed baselines instead of the best practical edge deployment.

The listener should leave with a rule of thumb: in applied ML, the benchmark is only credible when its unit of measurement matches the unit of action.

## Source Notes And Local Input Paths

This dossier synthesizes local review records supplied for the episode. It does not use raw paper PDFs directly except as recommended optional uploads for NotebookLM.

Review inputs:

- data/reviews/arxiv-2605.25878.json
- data/reviews/arxiv-2605.25652.json
- data/reviews/arxiv-2605.26074.json
- data/reviews/arxiv-2605.25836.json
- data/reviews/arxiv-2605.25949.json
- data/reviews/arxiv-2605.25937.json
- data/reviews/arxiv-2605.25868.json
- data/reviews/arxiv-2605.25856.json
- data/reviews/arxiv-2605.25682.json

Recommended optional original-paper uploads for NotebookLM:

- data/papers/pdfs/arxiv-2605.25878.pdf, because PulmoFoundation is the clinical anchor and its cohort tables, prospective protocol, thresholds, and reader-study details deserve direct source access.
- data/papers/pdfs/arxiv-2605.25652.pdf, because the Thai bar-exam paper is the clearest evaluation-validity mechanism and NotebookLM would benefit from the original contested-cell and rubric details.
