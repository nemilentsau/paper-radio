## Episode Metadata

- **Episode ID:** episode-2026-07-11-02-applied-domain-ml-roundup
- **Title:** Applied-domain ML roundup for 2026-07-11
- **Episode type:** applied_domain_ml_roundup
- **Papers:** arxiv-2607.08706, arxiv-2607.08010, arxiv-2607.08147, arxiv-2607.08731, arxiv-2607.08742, arxiv-2607.08274, arxiv-2607.08003
- **Editorial frame:** The domain arbiter is the missing baseline.

## Why These Papers Are Grouped

All seven studies place ML inside a consequential domain workflow rather than evaluating an isolated generic model. They cover patient preparation before specialist visits, fulfillment-center alarm triage, prompt-injection defense for web agents, Portuguese social-science coding, humanoid contact control, crime-linkage analysis, and catalyst experimentation.

The common question is not merely whether the ML component changes a score. It is whether the study includes the person, measurement, comparator, or physical outcome qualified to determine that the resulting domain decision is correct. Most papers reach a realistic intermediate boundary, but stop before this domain arbiter.

## Concise Thesis

**The domain arbiter is the missing baseline.**

The batch contains real progress: randomized clinical workflow evidence, deployed deterministic tools, action-level web-agent mediation, preregistered construct diagnostics, physical robot trials, studies with specialist analysts, and forward wet-lab experiments. Yet each result narrows when judged at the consequential boundary:

1. A changed decision is not necessarily a better decision.
2. Agreement with an encoded rule is not the same as resolving the real incident.
3. Attention, interaction, contact, or product selectivity does not independently establish calibrated judgment, safety, or scientific discovery.
4. The appropriate baseline is often the responsible existing workflow—human, deterministic, or hybrid—not merely an easier model variant.

## Per-Paper Claim Versus Evidence

### arxiv-2607.08706 — Patient-side medical chatbot

- **Claim:** Offering a pre-visit chatbot changed outpatient decisions, with fewer prescriptions and more diagnostic tests; the paper attributes the direction partly to liability-driven guardrails.
- **Evidence:** A preregistered month-long field experiment randomized 179 physicians and 12,498 appointments within the exposed arm. Among 17,676 completed visits, 17.1% of offered patients used the chatbot. Intent-to-treat estimates reduced any prescription by 4.6 percentage points from an 87% baseline and increased any diagnostic test by 2.7 points from a 23% baseline. Results were stable with physician-clustered errors, controls, physician fixed effects, and a first-visit-only restriction. A second randomization tested physician spillover.
- **Boundary:** The experiment credibly identifies the effect of offering this particular bundled chatbot. It does not isolate guardrails from symptom structuring, education, expectation-setting, or general chatbot access.
- **Missing arbiter:** Independent clinical review of prescriptions forgone and tests added, with diagnosis-specific guideline concordance and patient outcomes. Utilization change alone cannot establish improved care or welfare.

### arxiv-2607.08010 — Generated tools for fulfillment alarm triage

- **Claim:** Compiling repeated SOP nodes into environment-grounded, tested tools can make alarm triage faster and more consistent than regenerating query code for every incident.
- **Evidence:** The system generates one tool for each of 44 SOP decision nodes from SOP text, three live traces, and SME-labeled cases. Evaluation includes temporal per-node splits of 8,011 training and 8,022 held-out cases, a stringent all-cases-correct node criterion, 1,500 historical alarm replays, component ablations, shadow review, and more than 5,000 live invocations. For GLM-4.7, traces plus repair raised SOP-only pass@1 from 75.7% to 94.5%.
- **Boundary:** This is credible evidence for repeatable execution of an encoded SOP and for the engineering value of moving stable code off the inference path. The trusted system also includes the fixed SOP, SME labeler, repair tests, versioning, fallback, shadow review, and promotion controls.
- **Missing arbiter:** Live correctness, operator overrides, incident-resolution time, downtime, false-shutdown costs, and missed-fault consequences. Agreement with an SME-programmed offline labeler is not the same as correct diagnosis of a physical incident.

### arxiv-2607.08147 — Prismata web-agent defense

- **Claim:** Task-conditioned DOM-path labeling plus deterministic capability enforcement can sharply reduce cross-site prompt-injection success for text-only web agents while retaining most benign utility.
- **Evidence:** On five self-hosted WebArena sites with a GPT-5.4-mini BrowserGym agent, three runs across three popup attacks reduced mean attack success from 85.5% to 0.7%, raised attacked-task success from 4.5% to 23.0%, and reduced benign task success from 29.9% to 26.6%. The system mediates observations and element-targeted actions. Additional evidence includes WASP tasks, adaptive stress tests, corpus-scale DOM analysis, repeated runs, cost and latency reporting, and a small expert-labeling study.
- **Boundary:** The closed element-ID action space makes enforcement concrete, but security remains conditional on accurate task policy, conventional DOM structure, text-only input, and attacks whose goals fall outside required privileges.
- **Missing arbiter:** Head-to-head evaluation against current web-agent defenses, independent DOM annotation, and consequential outcomes such as actual disclosure, account mutation, posting, or purchase. Interaction with injected content is a proxy for harm, while one over-permissive label can dominate mean performance.

### arxiv-2607.08731 — AMALIA and construct-valid text coding

- **Claim:** AMALIA-9B can moderately match authority labels while failing to recover those labels through a theory-decomposed clause instrument, suggesting agreement without the intended evidential route.
- **Evidence:** The preregistered study used 748 Reddit texts transcreated into European Portuguese, with 448 held out for confirmation. AMALIA’s holistic-to-decomposed F1 recovery gap was 0.358 with Portuguese instructions and 0.436 with English instructions; both bootstrap intervals exceeded the prespecified open-gap threshold. GPT-OSS-120B reached an exploratory gap of 0.028 on the same corpus, although 142 runaway calls were scored negative.
- **Boundary:** The study establishes that this transferred seven-clause instrument does not reproduce AMALIA’s holistic result. It does not uniquely identify shortcut reasoning because decomposition also introduces seven calls, clause-recall failures, a fixed conjunction, and error propagation.
- **Missing arbiter:** Fresh native-European-Portuguese expert annotation with agreement measurement, plus comparison with trained human coding and a conventional supervised Portuguese classifier. Inherited labels after transcreation do not fully validate the construct in its new linguistic setting.

### arxiv-2607.08742 — Contact-conditioned humanoid control

- **Claim:** Explicit body-part contact commands and decorrelating augmentation let a Unitree G1 make or suppress object contact while preserving approximately the same imitated motion.
- **Evidence:** Ten single-clip motions were evaluated in Isaac Lab against keypoint-only BeyondMimic, with matched near/far geometry crossed with contact-on/off labels. In a box interaction, contact-off reduced displacement from 0.49 meters to 0.20 meters while retaining the pickup-shaped pose. Five motions were demonstrated on one real G1 with manually placed objects and five to ten trials per command.
- **Boundary:** The crossed conditions directly show that labels can influence contact for some trained trajectories. They do not establish a general interaction policy: each motion has its own policy, and evaluation appears to reuse the reference family used for training.
- **Missing arbiter:** Held-out motions and objects, a contact-aware or force-adaptive controller, hardware baselines, and safety measurements such as target force, damage, falls, or payload retention. Contact count and impulse are not sufficient measures of useful or safe manipulation.

### arxiv-2607.08274 — LATIS crime-linkage interface

- **Claim:** Specialist crime-linkage analysts selectively use an ML-ranked interface and cross-check candidates against traditional behavioral evidence, suggesting promising workflow fit.
- **Evidence:** Six UK NCA Serious Crime Analysis Section analysts completed 16 sessions using three real sexual-offence series at a secure operational site. Researchers collected observation, gaze, mouse, survey, and free-text evidence. Analysts moved from ranks and case IDs into external records and a familiar behavioral matrix rather than simply accepting model scores.
- **Boundary:** This is formative evidence about interface use by intended practitioners. Attention to a feature display does not establish comprehension, calibrated reliance, or improved linkage decisions.
- **Missing arbiter:** A controlled comparison against expert-only practice or the existing operational interface on recall, false positives, time, workload, and downstream consequences. Every selected case contained a true link in the top 20, case order was fixed, and one radar visualization showed incorrect data and was discarded.

### arxiv-2607.08003 — CoThinker catalyst workflow

- **Claim:** A GPT-5.4 agent constrained by a literature-derived reaction graph proposed Cu-Fe composition and electrolyte levers that prospectively tripled acetate selectivity.
- **Evidence:** Experts supplied or curated a 32-intermediate reaction network; the system ranked branch points over 20 calls and three refinement rounds. The team tested Cu:Fe ratios, pH, and three electrolytes with at least three electrolysis repeats, microscopy, product analysis, and one UMA ketene-adsorption comparison.
- **Boundary:** The work closes a loop from explicit chemical hypotheses to forward wet-lab measurements. It does not isolate the LLM or network-invariance mechanism from expert graph construction, known literature chemistry, adaptive human selection, or conventional experimental judgment.
- **Missing arbiter:** An expert-only campaign, unconstrained-model and retrieval baselines, an equal-budget search protocol, preregistered hypotheses, full electrochemical statistics, and direct evidence for the proposed coupling route. One catalyst family and cell setting cannot establish a general discovery blueprint.

## Strongest Contributions

- **Strongest causal workflow evidence:** arxiv-2607.08706 connects randomized chatbot access to administrative clinical decisions and separately probes physician spillover. The result that access changed prescribing and testing is much stronger than the proposed guardrail mechanism or any welfare claim.
- **Strongest systems dissection:** arxiv-2607.08010 describes tool signatures, testing, repair, fallback, versioning, shadow operation, monitoring, costs, model transfer, and a repair-induced regression. Its strict all-held-out-cases-correct criterion is more informative than average tool accuracy.
- **Strongest enforcement idea:** arxiv-2607.08147 mediates both observations and outgoing actions. Its task-conditioned capability boundary is more concrete than prompt-only warnings, even though its security coverage remains conditional.
- **Strongest diagnostic discipline:** arxiv-2607.08731 preregisters a held-out criterion, reports its failed hypothesis without concealment, and limits operational recommendations to triage or pre-coding with human review.
- **Most direct control test:** arxiv-2607.08742 crosses similar geometry with opposing contact commands, directly testing whether the command changes behavior rather than merely tracking pose.
- **Closest practitioner HCI observation:** arxiv-2607.08274 studies intended specialist users, sensitive real cases, and their movement between ML ranking and traditional evidence inside a secure workplace.
- **Strongest physical closure:** arxiv-2607.08003 turns proposed chemical levers into forward synthesis and electrolysis instead of stopping at model-generated plausibility.

## Serious Weaknesses And Red Flags

- **Clinical direction is not clinical quality.** The medical chatbot’s fewer prescriptions and additional tests could reflect reduced overuse, increased waste, or a mixture. The model, prompts, adaptation, and guardrails are insufficiently disclosed, and “liability-driven” is not experimentally identified.
- **Encoded-label agreement can become circular validation.** The fulfillment system is judged against an SME-derived labeler; the Portuguese study inherits labels through transcreation; Prismata’s large structural analysis relies on model-generated labels. Each needs more independent adjudication.
- **Consequential tail risks are hidden by averages.** A single permissive browser label can enable an irreversible action; a wrong alarm diagnosis can trigger shutdown or miss a cascading fault; an unsafe contact can damage equipment or destabilize a robot; a persuasive rank can escalate an unrelated crime.
- **Evaluation settings are selectively favorable.** LATIS guarantees a true link inside the top 20. Humanoid policies reuse per-motion reference families. CoThinker is a single human-guided campaign. Prismata relies mainly on synthetic popup injections across five self-hosted sites.
- **Human or infrastructure work is part of the result.** SOP creation, SME labels, safety review, DOM labeling, cache and mediation latency, transcreation, contact extraction, object placement, analyst cross-checking, reaction-graph construction, and experimental selection must remain inside cost and reliability accounting.
- **Interface evidence is easy to overread.** Eye fixation does not prove comprehension; a linear contact probe does not prove contact inference improves control; a decomposed output gap does not reveal latent reasoning; chatbot-log correlations do not isolate a causal mechanism.
- **Several papers lack sufficient reproducibility detail.** The medical chatbot does not disclose enough of the deployed model and guardrails. CoThinker omits exact prompts, graph encoding, ranking procedure, model settings, intervention logs, and important absolute electrochemical results.

## Missing Baselines And Ablations

### Cross-paper baselines

- Compare against the **responsible conventional workflow**: clinician-reviewed decision aids, hand-written SOP automation, expert crime-linkage practice, expert catalyst planning, native human coding, and expert-engineered robot controllers.
- Compare against **simpler non-LLM mechanisms**: active pre-visit symptom preparation, deterministic workflow engines, origin or DOM heuristics, supervised Portuguese classifiers, ranked-list-only interfaces, and domain ranking rules.
- Evaluate **outcomes that the domain acts on**: appropriateness and patient health, incident resolution and costly actions, actual browser harm, unbiased social-science estimates, safe task completion, linkage errors, and reproducible catalyst improvement.

### High-value ablations

- **Medical chatbot:** neutral chatbot, differently guarded chatbot, active preparation control, and separate symptom-structuring, education, medication-caution, and test-recommendation components.
- **Fulfillment tools:** fixed-model end-to-end comparison toggling only generated tools; hand-written deterministic implementation of the same 44-node SOP; prospective schema-drift and backend-failure tests.
- **Prismata:** action gate alone, Biba parsing alone, origin pruning alone, cache variants, policy-model sensitivity, and targeted attacks in the acknowledged residual-risk configuration.
- **AMALIA:** human clause-label oracle, conjunction sensitivity, base/SFT/DPO checkpoints, AMALIA-calibrated few-shot prompts, and native versus transcreated Portuguese.
- **Humanoid control:** separate label-flip, object-removal, and geometry augmentations; contact-label versus distance reward; force sensing versus proprioception only; held-out motion, object, and placement splits.
- **LATIS:** ranked list without probabilities or explanations, behavioral matrix ablation, counterbalanced order, realistic no-link series, and cases where the true link falls outside the displayed top-k.
- **CoThinker:** remove or corrupt the reaction graph; separate graph construction, model expansion, self-critique, and human selection; repeat across seeds, prompts, models, and independent chemistry tasks.

## Comparison Axes

| Paper | Workflow boundary reached | Main comparator | Consequential arbiter missing | Highest-risk failure |
|---|---|---|---|---|
| arxiv-2607.08706 | Real prescribing and testing decisions | Usual care without chatbot | Clinical appropriateness and patient outcomes | Harmful under-prescribing or wasteful testing |
| arxiv-2607.08010 | Historical replay, shadowing, and live tool calls | CodeAct sub-agent | Real incident resolution and costly-action audit | Missed fault or unnecessary shutdown |
| arxiv-2607.08147 | Observation and action mediation | Undefended agent; limited attack suites | Direct defense comparison and irreversible outcomes | One allowed element enables consequential action |
| arxiv-2607.08731 | Held-out Portuguese text coding | Larger generative models | Native expert construct adjudication | Systematic measurement bias from shortcut labels |
| arxiv-2607.08742 | Simulation plus small real-robot trials | Keypoint-only BeyondMimic in simulation | Safe task completion and hardware baseline | Unsafe force, collision, drop, or loss of balance |
| arxiv-2607.08274 | Specialist analysts using real cases | No controlled expert-only condition | Recall, false positives, and downstream decisions | Missed series or persuasive false lead |
| arxiv-2607.08003 | Forward wet-lab catalyst tests | Cu-rich members of the same series | Equal-budget expert or search campaign | False mechanism or misattributed experimental gain |

## Verdict For The Listener

The batch should not be summarized as seven failed validations. Several papers make meaningful advances precisely because they move beyond generic benchmarks: one randomizes access in a hospital, one exposes a deployed industrial architecture, one builds deterministic action mediation, one preregisters a diagnostic failure, one crosses pose and contact commands, one observes specialist analysts, and one performs real chemistry.

The correct conclusion is narrower. These studies often establish that an intervention changes an intermediate workflow result. They less often establish that the change is correct by the standards of the domain. The listener should ask four questions:

1. What real decision changed?
2. Who or what is qualified to adjudicate whether it improved?
3. Was that arbiter measured under a fair practical baseline?
4. Which human, deterministic, and infrastructural components must also be trusted?

The strongest paper for causal identification is the medical field experiment, but even it cannot sign clinical welfare. The strongest engineering paper is the fulfillment tool system, but it demonstrates faithful SOP execution rather than superior incident handling. The remaining papers are promising prototypes or diagnostics whose deployment claims should remain bounded by their selected tasks, missing baselines, and unmeasured consequential outcomes.

## Source Notes And Local Input Paths

This dossier synthesizes the following compact review records. They are provenance inputs, not recommended NotebookLM uploads:

- `data/reviews/arxiv-2607.08706.json`
- `data/reviews/arxiv-2607.08010.json`
- `data/reviews/arxiv-2607.08147.json`
- `data/reviews/arxiv-2607.08731.json`
- `data/reviews/arxiv-2607.08742.json`
- `data/reviews/arxiv-2607.08274.json`
- `data/reviews/arxiv-2607.08003.json`

Recommended original-paper uploads are limited to the two anchors with the greatest value for mechanism and design detail:

- `data/papers/pdfs/arxiv-2607.08706.pdf`
- `data/papers/pdfs/arxiv-2607.08010.pdf`

The local runner should write this dossier to:

- `episodes/2026-07-11/02_applied_domain_ml_roundup/notebooklm_bundle/research_dossier.md`