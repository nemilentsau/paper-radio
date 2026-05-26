# Memory Note

## Episode

- Episode ID: episode-2026-05-26-02-applied-domain-ml-roundup
- Title: Applied-domain ML roundup for 2026-05-26
- Episode type: applied_domain_ml_roundup

## Papers

- `arxiv-2605.25878`
- `arxiv-2605.25652`
- `arxiv-2605.26074`
- `arxiv-2605.25836`
- `arxiv-2605.25949`
- `arxiv-2605.25937`
- `arxiv-2605.25868`
- `arxiv-2605.25856`
- `arxiv-2605.25682`

## Concise Thesis

The strongest theme is that the workflow is the unit of proof.

The best papers in this batch make the workflow visible. PulmoFoundation tests a lung-pathology model across retrospective cohorts, a blinded prospective cohort, and a randomized reader study. The Thai legal-grading paper shows that high LLM agreement can still miss a legitimate strict examiner interpretation. StakeBench replaces sentiment labels with public position and action records. TTPRINT decomposes CTI extraction into behavior, span, candidate technique, and verification.

The skeptical throughline is that many applied claims still stop one step short of the real handoff. A one-step PDE surrogate can fail during rollout. A PE file can evade EMBER without proving preserved malicious behavior. An offline EEG fusion system can look useful before live team interaction, fatigue, communication, and asymmetric mission costs are tested. A visible reasoning trace can raise trust without improving calibration. A two-Jetson prototype can expose a real bottleneck while still falling short of a practical edge-foundation-model deployment claim.

This is not an anti-benchmark episode. It is an episode about choosing the right benchmark unit: patient decision, grading dispute, market commitment, analyst evidence span, physical rollout, executable malware behavior, live team decision, calibrated human choice, or full system latency.

## Verdict For The Listener

This is a strong applied-domain roundup if the episode keeps asking one question: what exactly is being trusted at the handoff?

PulmoFoundation should open the episode because it is the best positive case: large data, external cohorts, prospective validation, and a reader study. The caution is not that the paper is weak. The caution is that even a strong clinical-AI paper can still be short of live workflow proof, especially when thresholds are selected on the reported prospective cohort and pathologists tend to follow wrong AI labels.

The Thai bar-exam paper should follow because it generalizes the evaluation lesson. High agreement is not enough when the domain contains legitimate expert disagreement. The episode can use this as the cleanest statement of the thesis: a judge must represent the workflow's dispute structure, not just produce stable scores.

StakeBench and TTPRINT are the benchmark-construction middle section. Both are interesting because they choose better units: position and action records for market comments, evidence spans for ATT&CK extraction. Both still need stronger baselines and transfer checks before they become operational systems.

WaveLiT, adversarial malware, the drone/cBCI paper, LSAT traces, and Jetson Prism make the skeptical applied-claims section. Each paper has a real contribution, but each also shows how easy it is to validate the wrong unit: one-step error instead of rollout, EMBER evasion instead of functional malware behavior, offline simulated teams instead of live operations, trust ratings instead of calibration, and full-tensor distributed baselines instead of the best practical edge deployment.

The listener should leave with a rule of thumb: in applied ML, the benchmark is only credible when its unit of measurement matches the unit of action.

## Review Signals

- `arxiv-2605.25878`: research 8.1, podcast 8.7. Claim: PulmoFoundation claims that lung-specific continual pretraining on Virchow2 yields a clinically validated foundation model that supports biopsy, frozen-section, resection, biomarker, and prognostic lung pathology decisions, with prospective and reader-RCT evidence. Verdict: High-priority Paper Radio candidate. Treat it as one of the more serious clinical-AI validation papers in computational pathology, but not as proof that a foundation model is ready to autonomously remove second review, skip stains, or guide surgery. The best episode angle is the gap between impressive evidence and the last mile: the paper is unusually strong on validation breadth, yet the live clinical claim still depends on excluded hard cases, single-center prospective data, same-cohort threshold selection, possible pretraining/evaluation leakage, and pathologist overreliance when AI is wrong.
- `arxiv-2605.25652`: research 7.4, podcast 8.9. Claim: The paper argues that, on Thai bar-exam free-form essays, LLM judges can look more stable than expert humans because they converge on the majority human interpretation of a rubric-silent boundary while failing to cover a legitimate minority examiner reading. Verdict: Strong Paper Radio candidate, especially for an episode about evaluation validity rather than model capability. Treat it as a provocative, well-instrumented small study, not as settled evidence about all legal grading. The applied-domain workflow is Thai bar essay assessment: a candidate writes a free-form legal answer, an examiner maps final-answer correctness and reasoning quality onto an 8-tier regulation, and a score can affect professional qualification or benchmark labels. The implied user is a legal-NLP benchmark builder, bar-exam assessment designer, or LLM-evaluator engineer deciding whether to use LLM judges as graders or reference-label proxies. The affected decision is whether high LLM-panel stability is evidence of trustworthy grading. The paper's answer is no: stability can mean that an LLM panel has selected the B/C majority interpretation and erased A's stricter but arguably legitimate interpretation. The real-use failure mode is an automated grader that gives consistent, confident credit for answers that a strict examiner would nearly fail because a decisive citation is missing.
- `arxiv-2605.26074`: research 7.3, podcast 8.6. Claim: StakeBench argues that prediction-market comments should be evaluated against what speakers actually had at stake, and shows that current LLMs only weakly recover committed side, largely fail to predict later trading action, and add no aggregate odds-direction signal beyond a stake-weighted baseline. Verdict: Strong Paper Radio candidate. Cover it as a benchmark and data-construction paper, not as evidence that any model can trade or that comments move markets. The episode hook is excellent: LLMs can often read market chatter, but they struggle to tell whether someone has real skin in the game, what side that skin is on, and whether the trader will actually move money afterward. The skeptical angle should focus on whether the reconstructed labels really capture the intended domain workflow, how much public-market outcome leakage remains, and whether simple market/user-history baselines would explain much of the signal.
- `arxiv-2605.25836`: research 7.4, podcast 8.0. Claim: TTPRINT claims that decomposing CTI reports into atomic behaviors, lexically grounding each behavior to a source span, and verifying candidate MITRE ATT&CK techniques against official definitions yields much better document-level TTP extraction than rule-based or single-pass LLM baselines. Verdict: Good Paper Radio candidate, especially for an episode about whether LLM pipelines can become practical CTI analyst tools. Treat the result as promising but benchmark-bound. The paper is strongest as evidence that decomposed, evidence-grounded prompting beats naive one-shot ATT&CK extraction; it is weaker as evidence that the system is ready for SOC deployment or automated defensive action. The key skeptical angle is that document-level parent-technique F1 on author-built public-report benchmarks is not the same as trusted, transferable, analyst-grade ATT&CK mapping in live intelligence operations.
- `arxiv-2605.25949`: research 6.8, podcast 7.7. Claim: WaveLiT claims that small neural PDE solvers with strong wavelet and multiscale spatial priors can rival much larger PDE foundation models where the prior matches the dynamics, while their failures reveal the limits of that prior. Verdict: Good Paper Radio candidate. Cover it as a serious parameter-efficiency paper with a real limitation, not as proof that small models generally beat PDE foundation models. The applied domain workflow is scientific simulation surrogacy: a researcher wants to replace repeated numerical solves with a fast learned model for forecasting fields, screening parameter settings, or generating candidate trajectories. The implied user is a computational scientist or ML-for-science researcher; the affected scientific step is surrogate prediction before a design, triage, or analysis decision. The domain baseline should include classical solvers at fixed tolerance, established neural operators trained under matched budgets, and expert inspection of physical observables. The validation setting is benchmark-heavy and useful, but not enough to establish real scientific reliability. The failure mode that matters in use is a surrogate that looks excellent one step ahead, then drifts, diverges, or corrupts high-frequency dynamics during rollout while the user treats it as a trustworthy simulator.
- `arxiv-2605.25937`: research 6.1, podcast 8. Claim: The paper claims to release a large, metadata-rich adversarial PE malware dataset from RawMal-TF and uses it to show that static malware classifiers can be both evaded and quietly poisoned by mislabeled adversarial samples. Verdict: Good Paper Radio candidate, with a skeptical framing. The applied domain workflow is malware detection and adversarial-training research: the implied user is a malware ML researcher, AV/EDR model engineer, or security dataset curator deciding whether adversarially modified PE binaries should be used for detector evaluation or retraining. The affected decision is whether a static detector's benign/malicious verdict can be trusted after binary mutation, and whether newly collected adversarial samples should be labelled as malware or benign in future training data. The domain baseline should be current commercial AV/EDR, dynamic sandboxing, signature systems, EMBER2024-like modern static models, and analyst validation. The paper mostly validates against EMBER, EMBER2024 scores, and VirusTotal aggregates, so it is better evidence for a research benchmark than for deployed security reliability. The real-use failure mode is a defender training on mislabeled adversarial malware and seeing clean-test F1 remain high while adversarial malware detection quietly collapses.
- `arxiv-2605.25868`: research 5.6, podcast 8. Claim: The paper claims that AI feedback timing and reliability create distinct human-AI failure modes in a VR drone task, and that an adaptive Riemannian cBCI fusion method can recover team accuracy by detecting pre-decisional neural evidence before behavioral trust is corrupted. Verdict: Good Paper Radio material, but as a skeptical segment rather than a breakthrough. The hook is strong: fast AI may create blind compliance, while slow AI may create conflict that teams can recover from. The critique is also strong: the paper's causal language outruns a small, offline, confounded, adaptively tuned study. Cover it as a provocative neuroergonomics prototype that needs a crossed latency/reliability design, nested validation, public reproducibility, and live operational testing before anyone should believe the cBCI rescue claim in real human-AI teams.
- `arxiv-2605.25856`: research 6.5, podcast 8. Claim: In AI-assisted LSAT reasoning, showing LLM reasoning traces increases trust and hedonic appeal but does not improve performance or calibration, and verbose full traces can make users perform worse while feeling just as confident. Verdict: Useful and timely HCI evidence, but the strongest 'full traces harm performance' conclusion should be treated as conditional rather than definitive because full-trace changes model, verbosity, and reveal mechanics at once. The reliable takeaway is narrower and still important: visible reasoning is a persuasive interface artifact, not a calibration aid, and current trace designs can make users feel better without making their decisions better.
- `arxiv-2605.25682`: research 6.5, podcast 7.2. Claim: On two Jetson Orin Nano boards, full-tensor distributed Transformer inference is defeated by GLOO CPU-GPU staging, but Prism's compressed Segment Means plus offline profiling can choose local or distributed execution and beat static full-tensor exchange on latency and energy. Verdict: Good Paper Radio candidate as a skeptical systems segment, not as a broad foundation-model deployment breakthrough. The paper is most credible as a two-Jetson case study showing that data movement dominates and that compressed communication plus profiling can make an adaptive policy sensible. The episode should emphasize the distinction between beating a bad distributed baseline and beating the best practical edge deployment. The applied workflow is edge inference under local power, memory, bandwidth, and latency constraints; the implied user is an embedded ML engineer deciding whether to shard a Transformer across nearby devices. The validation setting is real hardware but narrow. The real-use failure mode is choosing distributed execution based on stale profiles, losing latency or accuracy under WiFi/thermal/workload drift, and missing the application deadline that the edge system was built for.

## Promotion Hints

- Promote only reusable topic, benchmark, method, lab/source, domain, or recurring-red-flag observations.
- Do not promote paper-specific trivia.
- Treat this note as archive evidence for memory curation, not as evidence about future papers.

## Local Provenance

- `episodes/2026-05-26/02_applied_domain_ml_roundup/script.json`
- `episodes/2026-05-26/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`
- `data/reviews/arxiv-2605.25878.json`
- `data/reviews/arxiv-2605.25652.json`
- `data/reviews/arxiv-2605.26074.json`
- `data/reviews/arxiv-2605.25836.json`
- `data/reviews/arxiv-2605.25949.json`
- `data/reviews/arxiv-2605.25937.json`
- `data/reviews/arxiv-2605.25868.json`
- `data/reviews/arxiv-2605.25856.json`
- `data/reviews/arxiv-2605.25682.json`
