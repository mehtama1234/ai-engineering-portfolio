# T05 — Frontier-model training and post-training

**Status:** complete for the 2026-11-23 snapshot
**Claim prefix:** `T05-C`

## What people in this area actually do

These roles turn data, compute, and evaluation into a model with useful capabilities and controllable behavior. Work spans data curation and deduplication, pretraining or continued training, supervised fine-tuning (SFT), preference-data collection, reward modeling, direct preference optimization (DPO), reinforcement learning from feedback, synthetic-data generation, distillation, parameter-efficient tuning, safety evaluation, and release analysis.

The central job is causal diagnosis: determine whether a change improved the intended behavior, merely changed style or benchmark familiarity, traded one capability for another, or exploited a flaw in the evaluation.

## What the main approaches solve

- **Better pretraining or mid-training data:** changes knowledge, representations, coverage, and domain fit. It is expensive and can reproduce leakage, bias, or memorization.
- **SFT:** teaches demonstrations, formats, instruction following, and task procedures. It is often the simplest way to establish behavior, but quality and diversity of demonstrations determine the ceiling.
- **Preference learning:** optimizes relative judgments such as helpfulness, style, or safety. DPO turns a preference objective into a classification-like loss without an online RL loop; RLHF adds a learned reward and policy optimization loop with more moving parts.
- **RL or outcome optimization:** can target long-horizon or verifiable outcomes where demonstrations are insufficient, but reward misspecification and hacking are serious risks.
- **Synthetic data and distillation:** increase coverage or transfer behavior at lower labeling cost, but can amplify teacher errors and narrow diversity.
- **Parameter-efficient tuning:** lowers memory and compute cost, useful for adapters and specialization, but does not remove the need for held-out evaluation or deployment-fit testing.

## What current evidence actually supports

The DPO paper reports a simpler preference-optimization formulation and competitive results in its evaluated settings. Comparative work emphasizes that RLHF and DPO behave differently under reward-model misspecification and representation limits. A practical conclusion is not “DPO always wins”; it is that the data, reward assumptions, compute budget, and evaluation target determine the tradeoff.

SFT can outperform preference optimization when the demonstrations are more informative for the task. Preference optimization can improve a chosen preference dimension while degrading factuality, diversity, calibration, or unrelated capabilities. Frontier claims therefore need task-specific held-outs, contamination checks, ablations, multiple seeds where feasible, and a clear accounting of data and compute.

## Reliable practice

1. Define the behavior change and the unacceptable regressions before tuning.
2. Deduplicate and provenance-label data; separate train, development, and locked holdout material.
3. Track data mixture, filtering, model initialization, optimizer settings, seeds, compute, and evaluator versions.
4. Evaluate capability, safety, robustness, calibration, and cost—not only the target preference score.
5. Inspect examples and failure clusters; aggregate scores can hide mode collapse or slice regressions.
6. Test for benchmark contamination and prompt/template leakage.
7. Compare against a strong SFT or base-model baseline under matched budgets.
8. Record negative results and unresolved tradeoffs rather than selecting the most favorable metric.

## Failure modes

Reward hacking, preference-label artifacts, evaluator overfitting, data leakage, synthetic-data self-reinforcement, catastrophic forgetting, and deployment mismatch are recurring risks. A model can score higher because it learned the benchmark format, became more verbose, or exploited a judge's style preference. More training compute does not identify which of these occurred.

## Practitioner skill map and comparison frame

An experienced training practitioner is expected to connect four layers that are often reported separately:

1. **Data:** what examples, preference pairs, demonstrations, or trajectories were included; how duplicates and contamination were handled; and which slices are absent.
2. **Optimization:** what objective, initialization, batch/compute budget, regularization, and stopping rule were used.
3. **Behavior:** which capabilities, safety behaviors, calibration properties, and failure modes changed.
4. **Decision:** whether the change is worth its compute, latency, maintenance, and regression cost.

The fair comparison is therefore not “DPO versus RLHF” in the abstract. It is a matched comparison with the same base model, task data, preference budget, evaluator, holdout policy, and compute accounting. If the methods use different data or different numbers of optimization tokens, the result should be described as a package comparison rather than an algorithm comparison. If a method is evaluated only on the preference dimension it optimized, the conclusion is incomplete.

**Worked example:** for a support model, SFT may establish the required response schema and escalation language; preference optimization may improve helpfulness judgments; an outcome-based loop may be appropriate only if “resolved without unsafe escalation” is observable. The release decision must also check factuality, refusal behavior, policy compliance, and performance on new customer slices.

**Diagnostic failure case:** a post-trained model becomes more agreeable and verbose, raising a judge score while increasing unsupported claims. The correct response is not to average the metrics into a single win. Inspect the changed examples, add factuality and abstention checks, compare against the SFT baseline, and determine whether the preference labels rewarded style rather than truth.

## Evidence comparison snapshot

| Approach | Task/data or condition | Metric/outcome | What the evidence supports | What it does not support |
|---|---|---|---|---|
| SFT | Curated demonstrations for a defined task, format, or procedure | Task score, format validity, held-out behavior | A direct way to establish demonstrated behavior | General capability or resistance to distribution shift |
| DPO/preference optimization | Preference pairs under a specified base model and data budget | Preference score plus capability/safety regressions | A simpler preference objective in the reported settings | Universal superiority over RLHF or SFT |
| RLHF/outcome optimization | Reward or outcome signal for longer-horizon behavior | Reward, task outcome, safety, calibration | Potential leverage when demonstrations are insufficient | Correctness when the reward is misspecified or hackable |
| Synthetic data/distillation | Teacher-generated or transferred examples | Coverage, cost, held-out quality, diversity | Lower labeling cost or specialization under validation | Error-free or independent knowledge transfer |

## What the repository demonstrates

`tutorials/notes/post-training-and-preference-optimization.md` and the post-training research checkpoints map SFT, preference optimization, synthetic data, leakage controls, and held-out evaluation to job responsibilities. They are a strong starting evidence layer, not an independent reproduction of a frontier training result. No new training or experiment was run for this chapter.

## Reading path and open questions

- Read the repository post-training note.
- Read [DPO](https://arxiv.org/abs/2305.18290) and the [RLHF/DPO comparison](https://arxiv.org/abs/2403.01857).
- Compare SFT and preference optimization under matched data and compute budgets.
- Ask how much evaluator agreement, held-out diversity, and contamination evidence is enough to justify a release claim.

## Claims requiring ledger support

- `T05-C01`: SFT, preference optimization, and RL solve different data/objective problems; none is a universal replacement. **Label:** primary papers plus synthesis.
- `T05-C02`: Matched held-outs, leakage checks, and budget accounting are required to interpret training gains. **Label:** practice synthesis and repository evidence.
- `T05-C03`: Preference optimization can improve one preference dimension while degrading other capabilities. **Label:** comparative research and evaluation inference.
