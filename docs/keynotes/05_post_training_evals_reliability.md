# Keynote 5 Deep Dive: Post-Training, Evals & Teaching Models to Stay Reliable

**Series:** 2026 Empirical AI Engineering Keynotes (Part 5 of 6)  
**Visual Slide Deck:** [`05_post_training_evals_reliability_deck.html`](05_post_training_evals_reliability_deck.html)  
**Grounded In:** Live 3-Way Job Market Census (`21,328` Startup ATS postings, `577` Fortune 1000 live AI postings across `91` enterprises, `470` All-Market open postings across `324` employers) and verified receipts from [`dataforge-align`](https://github.com/mehtama1234/dataforge-align) and [`ai-platform-mesh`](https://github.com/mehtama1234/ai-platform-mesh)

---

## 1. The Plain-English Summary (Zero Jargon)

Pre-training teaches a language model how to read and write the internet. **Post-training and evaluation teach it how to actually do your company's job—and prove it did not quietly get worse after last Tuesday's update.**

In 2026, two realities are driving hiring across frontier labs and Fortune 1000 incumbents alike:
1. **Most AI regressions are silent:** When a team tweaks a system prompt, swaps a base model, or fine-tunes on new customer feedback, normal unit tests still pass—even if accuracy on edge cases just dropped 15%.
2. **Garbage preference data actively breaks fine-tuning:** Throwing larger GPUs or stronger RL/DPO optimization at noisy, duplicated, or label-flipped training pairs makes the model *worse*, not better.

Our live hiring census captures this shift directly: **NVIDIA** is hiring a `Senior Research Scientist, User Simulation and Advanced Synthetic Data Generation`; **Varian Medical Systems** is hiring `AI/ML Scientist – Reinforcement Learning, Simulation & Optimization` (**\$154,450–\$212,366**) and `Neurointerventional` ML Scientists (**\$185,340–\$254,848**; Fortune 1000 `JF02` median **\$201,751**); **Salesforce** is hiring `Lead AI Engineer - Agent Optimization & RL` (**\$172,500–\$260,100**); **Equinix** is hiring `AI Engineer, Trust & Evaluation`; and **Mistral.ai** is hiring `Research Engineer, Forge`.

---

## 2. The 2-Second Aha: Why Stronger Training Amplifies Dirty Data

Most teams assume that if a fine-tune underperforms, they need more compute or a stronger RL/DPO penalty ($\beta$). Our controlled ablation in `dataforge-align` proves the opposite:

Starting from `49` raw preference pairs containing realistic defects (`6` exact/near duplicates, `4` holdout contamination leaks, `5` flipped labels where the bad answer was marked "chosen", `2` collisions, and `2` truncated responses), turning up the DPO penalty $\beta$ from `0.05` to `0.50` on the **uncleaned** data caused holdout win-rate to **drop from `100.0%` down to `81.25%`**. Why? Stronger optimization memorized the 5 flipped labels!

After running automated hygiene (`30` clean records retained — `61.22%`), the exact same $\beta = 0.50$ run achieved **`100.0%` holdout win-rate (`+18.75 percentage points`)** and slashed holdout DPO loss nearly **6× (`0.3925 → 0.0660`)**.

---

## 3. Deep Dive Into the 3 Concrete Sub-Trends

### Sub-Trend 5A: Data Hygiene, Deduplication & Contamination Auditing

**What it is in plain words:** Scrubbing duplicates, near-duplicates, flipped labels, length bias, and accidental test-set leaks *before* a single training step runs.

**Why it is hard:**
- **Near-Duplicates Slip Past Exact Hashing:** Two training rows that differ by one comma or timestamp bypass `SHA-256` exact dedup and cause the model to overfit on repeated patterns.
- **Train/Eval Contamination Lies to Your Leadership:** If test questions leak into training data (even as 13-gram substrings), your eval dashboard reports `99%` while real users see `70%`.
- **Length & Sycophancy Bias:** Human raters and LLM judges routinely prefer *longer, flatteringly polite* answers over short, accurate ones—teaching the model to ramble instead of solve the task (`length-preference r = 0.5425` in our raw dataset!).

**Current best approaches:**
- **Two-Stage Deduplication:** Exact `SHA-256` normalized text hashing followed by **banded MinHash + Locality-Sensitive Hashing (LSH)** to catch near-duplicates (`J = 0.782–0.815`).
- **Automated Leakage Quarantine:** Check every training row against locked holdout evals via exact SHA-256, 8-gram/13-gram overlap, and fuzzy Jaccard similarity—quarantining leaks (`9.30%` caught in our raw set) before training starts.
- **Preference-Pair Quality Diagnostics:** Flag length-bias correlation, chosen/rejected similarity collisions, empty/truncated completions, and suspected label flips automatically.

---

### Sub-Trend 5B: Targeted Post-Training (LoRA, DPO, GRPO & Synthetic Data)

**What it is in plain words:** Teaching a fast, affordable 7B–8B open-weight model (or specialized agent) to match or beat a giant frontier API on one narrow, high-value task—using verified preference pairs and simulated user environments.

**Current best approaches:**
- **DPO (Direct Preference Optimization):** Aligns models directly on `(prompt, chosen, rejected)` pairs without the instability of training a separate PPO reward model.
- **GRPO (Group Relative Policy Optimization) & Verifiable Rewards:** For domains with checkable answers (code tests, SQL queries, math, structured JSON schemas), score multiple rollouts automatically against deterministic verifiers—eliminating noisy human labeling.
- **QLoRA / LoRA Parameter-Efficient Tuning:** Train small low-rank adapter matrices (`configs/qwen25_7b_qlora_dpo.yaml`, `configs/llama31_8b_lora_grpo.yaml`) in 4-bit/8-bit precision so updates cost hundreds of dollars instead of millions.
- **Closed-Loop Human Override Flywheels:** Every time a domain expert (clinician, underwriter, SOC analyst) overrides an AI draft in production, capture that `(draft, corrected_output)` pair cleanly into the next alignment batch.

---

### Sub-Trend 5C: Automated Eval Suites & CI Release Gates

**What it is in plain words:** Treating prompts, retrieval configs, and model weights like real software—blocking any merge or deploy in CI when accuracy, safety, abstention, or latency slips below locked thresholds.

**Why it is hard:** "Vibe-checking" five manual prompts in a playground misses subtle regressions across 20 other workflows. Conversely, brittle exact-string tests fail when a model paraphrases a correct answer.

**Current best approaches:**
- **Tiered Deterministic + Semantic Probes:** Combine hard code assertions (HTTP `403` on attacks, `0` raw PII leaks, `Recall@5 >= 0.85`, `p95 <= 500 ms`) with calibrated semantic rubrics on a locked holdout set.
- **Hash-Chained Ablation Ledgers:** Log every experiment's dataset SHA-256, hyperparameters, leakage rate, win-rate delta, and KL divergence in an append-only hash chain so teams can reproduce or roll back any model version.

---

## 4. Who Is Playing in This Space (Startups, Labs & Business Models)

| Segment | Notable Players | What They Sell & How They Make Money | Core Moat |
|---|---|---|---|
| **Data & RLHF / Synthetic Data Platforms** | Scale AI, Mercor, Surge AI, Turing, Snorkel AI, RWS | Managed expert annotation, RL environment creation, and domain preference datasets | High-trust vetted domain experts (MDs, PhDs, senior engineers) + QA pipelines |
| **Eval & Observability Platforms** | Braintrust, LangSmith, Arize, Patronus AI, Galileo, Weights & Biases | SaaS seats + traced/evaluated event volume for CI eval gates & prompt diffs | Drops cleanly into CI/CD and links production traces directly back to eval datasets |
| **Post-Training Infra & Open Tooling** | Tinker / Thinking Machines, Modal, Together, Hugging Face TRL/PEFT, Unsloth, Verl | Usage-based GPU training runs or enterprise platform licenses | Fast LoRA/GRPO kernels + reliable distributed RL orchestration |
| **Fortune 1000 & Lab Builders** | NVIDIA, Varian/Siemens Healthineers, Salesforce, Equinix, Mistral.ai, OpenAI, Anthropic | Internal synthetic-user simulation, RL optimization, and trust/eval engineering (`$155k–$260k+`) | Proprietary production override data that no external vendor owns |

---

## 5. What We Built & Our Verified Engineering Results

We built [`dataforge-align`](https://github.com/mehtama1234/dataforge-align) as a standalone post-training hygiene, leakage-audit, DPO trainer, and hash-chained ablation ledger—and wired it as **Hop 5 (Closed-Loop Learning Flywheel)** inside [`ai-platform-mesh`](https://github.com/mehtama1234/ai-platform-mesh) alongside our 24-probe CI Release Gate.

### Measured `dataforge-align` Hygiene & CPU DPO $\beta$ Sweep (`cpu_preference_smoke`, 21/21 pytest passing)

| Stage / $\beta$ Setting | Uncleaned Corpus (`49` rows) | Cleaned Corpus (`30` rows) | Measured Impact |
|---|---:|---:|---|
| **Hygiene & Leakage Audit** | `6` dupes (`12.24%`), `4` holdout leaks (`9.30%`), `5` label flips, `4` collisions/truncs | `30` clean records (`61.22%` retained) | `0` known leaks, `0` dupes |
| **DPO $\beta = 0.05$** | Win-Rate `100.0%` · Loss `0.4146` | Win-Rate `100.0%` · Loss `0.2817` | `-0.1329` holdout loss |
| **DPO $\beta = 0.10$** | Win-Rate `87.5%` · Loss `0.3482` | Win-Rate `100.0%` · Loss `0.1721` | **`+12.5 pp` win-rate** |
| **DPO $\beta = 0.25$** | Win-Rate `87.5%` · Loss `0.3550` | Win-Rate `100.0%` · Loss `0.0965` | **`+12.5 pp` win-rate** |
| **DPO $\beta = 0.50$ (Best Loss)** | Win-Rate **`81.25%`** · Loss **`0.3925`** | Win-Rate **`100.0%`** · Loss **`0.0660`** | **`+18.75 pp` win-rate · 6× lower loss** (`KL=0.4701`) |

- **Closed-Loop Mesh Flywheel (`Hop 4 → Hop 5`):** Clinician override `case-b08aa88eebde` automatically triggered a DataForge DPO smoke run (`7/7` clean records, `best_beta=0.25`, `KL=0.1133`, hash-chained ledger `exp_0001`).
- **24-Probe Automated CI Release Gate (`ai-platform-mesh`):** **`24 / 24` PASS_RELEASE** across security, PHI, citations, and abstention at **`41.17 ms` p95**.

---

## 6. Honest Boundaries: What This Does Not Show

1. **CPU preference smoke vs. 7B/8B GPU fine-tuning:** The measured `+18.75 pp` gain comes from `cpu_preference_smoke` (a real 2-layer NumPy Bradley-Terry MLP trained via Adam on exact DPO loss over deterministic features). It is **not** a 7B/8B LLM GPU benchmark; `gpu_trl_lora` (`configs/qwen25_7b_qlora_dpo.yaml`, `configs/llama31_8b_lora_grpo.yaml`) is implemented and ready for CUDA nodes, with no GPU run recorded yet.
2. **Small curated dataset (`49` raw / `16` holdout pairs):** The dataset deliberately injects realistic defects to prove the audit and DPO pipeline deterministically in CI; real production post-training requires thousands of domain-verified pairs.
3. **LLM-as-a-judge needs periodic human calibration:** Automated eval gates catch regressions fast, but judges themselves drift and share biases (verbosity, self-preference) unless audited quarterly against human expert labels.

---

## 7. What To Do Next (90-Day Evals & Post-Training Blueprint)

1. **Days 1–30 (Lock Your Holdout & CI Gate):** Curate 30–50 real production failures into a locked holdout eval suite; block merges in CI if safety, citations, abstention, or latency regress.
2. **Days 31–60 (Automate Hygiene & Capture Overrides):** Wire expert human overrides into a structured preference store; run exact + MinHash/LSH dedup, 13-gram leakage quarantine, and label-flip audits before every fine-tune.
3. **Days 61–90 (Targeted LoRA/DPO & Hash-Chained Ablations):** Fine-tune a fast 7B–8B model on your cleanest narrow workflow using DPO/GRPO, log every run's dataset SHA-256 and KL divergence in an append-only ledger, and promote only when holdout win-rate beats your baseline.
