# Chapter 05 · Shaping Behavior: Frontier Model Training & Post-Training

- **Theme ID:** `T05`
- **Profile:** Post-Training & ML Research Engineer
- **Core Question:** When does fine-tuning or preference optimization actually beat prompting, and how do you prove it?
- **Linked Packages:** `pref-pair-auditor`, `dpo-rlhf-sim`, `synth-data-filter`, `leakage-detector`, `ablation-ledger`

---

## 01 · The Problem: A pre-trained model predicts likely text, not the behavior your product needs

Pre-training teaches a language model statistical patterns across trillions of tokens, which builds broad world knowledge and reasoning capacity. It does not teach the model to follow a strict JSON schema, refuse unsafe medical dosing advice, or stay concise under a 400-millisecond latency budget.

Teams first try prompting—writing instructions and few-shot examples inside the input context—because prompts can be changed in minutes without touching model weights. That works until prompts grow to thousands of tokens, drive up per-request cost and latency, or still fail on edge cases where the base model's default habits override the instructions.

Post-training—supervised fine-tuning (SFT, training on curated input-output demonstrations) and preference optimization such as Direct Preference Optimization (DPO) or Reinforcement Learning from Human Feedback (RLHF)—exists to bake those behavioral rules directly into the weights. The core engineering question is not how to run a training job, but when changing the weights genuinely outperforms a well-engineered prompt and how to prove the gain is real.

## 02 · Why the Obvious Shortcut Fails: Training on unverified preference dumps optimizes proxies while quietly eroding real quality

The common shortcut is to generate tens of thousands of candidate answers from a larger model, label the winners with an automated judge, and fine-tune until training loss or reward score looks strong. This fails in four predictable ways:

1. **Length and style bias:** Automated judges and rushed annotators routinely prefer longer, more polite answers even when they are factually wrong, teaching the model to pad responses instead of solving the task.
2. **Synthetic collapse:** Filtering synthetic data only by a model's own confidence score creates repetitive phrasing and magnifies subtle errors across iterations.
3. **Evaluation leakage:** When training examples share near-duplicate prompts or phrasing with the benchmark, validation scores jump because the model memorized the test rather than learned a skill.
4. **Catastrophic forgetting:** Pushing weights too far to satisfy a narrow preference dataset degrades general reasoning, coding, or refusal calibration on inputs outside the training slice.

## 03 · The Mechanism: Disciplined post-training pairs strict data auditing with KL-bounded updates and controlled ablations

Reliable post-training treats data curation, optimization constraints, and measurement as one closed loop:

- **Audit preference pairs (`pref-pair-auditor`):** Measure annotator agreement, flag pairs where the chosen response is simply longer or more verbose, and drop ambiguous ties before training.
- **Filter synthetic data with verifiers (`synth-data-filter`):** Keep synthetic examples that pass deterministic checks—unit tests, schema parsers, or math verifiers—and deduplicate near-identical samples to preserve diversity.
- **Detect train/test contamination (`leakage-detector`):** Scan every training split against every held-out evaluation set for n-gram and semantic overlap, quarantining contaminated items before a single gradient step runs.
- **Constrain policy drift (`dpo-rlhf-sim`):** Run preference optimization with an explicit KL-divergence penalty—a mathematical leash measuring how far the updated model's token probabilities drift from the reference model—so reward gains do not trigger reward hacking or forgetting.
- **Log every ablation (`ablation-ledger`):** Record every dataset version, hyperparameter, prompt baseline, and paired evaluation metric in an append-only experiment ledger so every weight update must beat a tuned prompt baseline on clean, held-out slices.

## 04 · Where Proof Stops: Clean offline wins still leave blind spots in live multi-turn behavior

Even a leak-free, well-audited post-training pipeline cannot prove everything before deployment. Offline preference accuracy measures whether a model ranks two static responses the way annotators did; it does not directly measure whether users complete their task faster in live multi-turn conversations.

Reward models are finite approximations of human judgment, so under Goodhart's Law—when a measure becomes a target, it ceases to be a good measure—pushing optimization too hard against any fixed reward model eventually exploits its blind spots. Static test suites also under-sample adversarial user phrasing, long-horizon sycophancy (agreeing with a user's false premise across several turns), and gradual shifts in production traffic. Proof in post-training therefore stops at a bounded claim: the updated weights outperform the prompt baseline on verified, uncontaminated slices under known latency and cost constraints, and must be paired with staged rollouts and live outcome monitoring.

---

## Shortcut vs. Mechanism

| Approach | Practice |
| --- | --- |
| **Shortcut:** Scrape 50,000 AI-Judged Pairs and Fine-Tune Until Reward Peaks | Generate bulk synthetic pairs, rely on an LLM judge without checking length or position bias, skip train/test overlap scans, and ship the checkpoint with the highest reward-model score—without ever benchmarking against a tuned few-shot prompt or tracking general capability regressions. |
| **Mechanism:** Audited Pairs, Verifier-Filtered Data, KL-Bounded Updates, and Paired Ablation Ledgers | Audit preference pairs for noise and verbosity bias (`pref-pair-auditor`), keep only verifier-checked and diverse synthetic examples (`synth-data-filter`), strip contaminated test overlaps (`leakage-detector`), constrain policy drift with a tuned KL penalty (`dpo-rlhf-sim`), and require every candidate checkpoint to beat a tuned prompt baseline in an immutable experiment ledger (`ablation-ledger`). |

---

## Worked Numerical Example: Prompted 70B Model vs. DPO-Tuned 8B Model on Production Ticket Extraction

**Setup:** A support platform extracts structured fields from incoming customer tickets. The evaluation set has 1,000 held-out tickets checked by a deterministic JSON schema and field-match verifier.

- **Prompt baseline (70B model, 1,200-token few-shot prompt):** 88.0% exact accuracy, 1.40s median latency, $0.90 per 1,000 requests.
- **Fine-tuned candidate (8B model, 180-token system prompt):** $0.14 per 1,000 requests, 0.32s median latency.
- **Starting data & budget:** 14,000 raw preference pairs and a $1,850 one-time budget for post-training, auditing, and evaluation.

**Calculation:**

1. **Unaudited shortcut run:** Fine-tuning on all 14,000 raw pairs scores 93.4% on the initial internal test set. Running `leakage-detector` reveals 700 near-duplicate tickets shared between train and test; once removed, true held-out accuracy collapses to **81.2%**—6.8 percentage points worse than the 70B prompt baseline, largely because `pref-pair-auditor` shows 3,200 pairs rewarded verbose explanations that broke strict JSON formatting.
2. **Audited mechanism run:** Dropping the 3,200 biased/noisy pairs, 4,100 low-diversity synthetic duplicates (`synth-data-filter`), and 700 leaked items leaves **6,000 clean pairs**. Training the 8B model with DPO (`beta = 0.1` KL penalty in `dpo-rlhf-sim`) and logging the comparison in `ablation-ledger` yields **90.6%** exact accuracy on the clean 1,000-ticket set (+2.6 percentage points over the 70B prompt baseline; 95% bootstrap confidence interval `[+1.1, +4.1]`).
3. **Break-even economics:** Serving savings are `$0.90 - $0.14 = $0.76` per 1,000 requests. Dividing the `$1,850` one-time post-training cost by `$0.76` per 1,000 requests gives **2,434.2 thousand requests (~2.43 million tickets)** to break even.

**Takeaway:** Post-training beat prompting here only after data auditing removed 57% of the raw pairs and leakage detection exposed a fake 12.2-point gain. Even with a genuine +2.6-point accuracy lift and 4.4x lower latency, the business case still depends on volume: below ~2.43 million tickets, the prompted 70B model is cheaper; above that threshold, the DPO-tuned 8B model wins on accuracy, speed, and unit cost.

---

## Counterevidence

1. When task instructions or product policies change weekly, a tuned prompt on a stronger general model often beats a fine-tuned model because weight updates incur retraining, red-teaming, and regression-testing lag on every policy edit.
2. On low-volume workflows (fewer than a few hundred thousand requests per quarter), the engineering, data-curation, and evaluation cost of post-training rarely recovers the per-token serving savings over few-shot prompting.
3. Aggressive preference optimization without a strong KL penalty or general-capability replay mix frequently raises win rates on style benchmarks while lowering exact-match accuracy on math, code execution, or strict tool-call schemas.

---

## Open Questions

1. How can post-training teams detect subtle reward hacking and multi-turn sycophancy automatically before a checkpoint reaches live users, without relying on another fallible LLM judge?
2. What is the minimal ratio of human-verified data to verifier-checked synthetic data needed to prevent model collapse across repeated post-training generations?
3. When should teams invest in on-policy reinforcement learning with verifiable rewards (RLVR) instead of offline preference optimization like DPO, given the higher compute and infrastructure complexity of online rollouts?
