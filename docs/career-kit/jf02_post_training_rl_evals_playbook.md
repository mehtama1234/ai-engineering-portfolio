# JF02 Conversion Playbook: Post-Training, RL & Evals Engineer

> **Target Track:** `JF02 · Post-Training, RLHF/DPO & Evaluation Systems`  
> **Core Mandate:** Turn raw interaction logs and domain verifiers into measurable model capability gains—curating leak-free preference/SFT datasets, running DPO/GRPO/RLVR post-training sweeps, diagnosing reward hacking, and gating checkpoint promotion with contamination-audited eval suites.

---

## 1. Exact Market Demand & Verified USD Base Band

Grounded in our December 26, 2026 live three-corpus sweep (`fortune-1000-ai-jobs`, `all-market-ai-jobs`, `ai-market-intelligence-atlas`):

- **Market Share:** Concentrated, high-leverage specialist track across frontier labs, enterprise AI clouds, and simulation-driven industrial/medical leaders (Varian RL/Simulation, Salesforce Agent Optimization & RL).
- **Observed USD Base:** **`$201,751` Fortune 1000 median USD base midpoint** (`$185k–$295k` typical senior/staff base range at enterprise labs and frontier startups, excluding equity/bonus).
- **Why Enterprises Pay a Premium:** Prompt engineering hits a ceiling fast on specialized tool use, structured outputs, clinical/financial reasoning, and low-latency distilled models. Organizations need engineers who can close the **data → RL/DPO training → contamination-free eval → serving promotion** loop without overfitting or introducing silent regressions.
- **Verified Live Employers & Bands Observed:**
  - **Varian / Siemens Healthineers** — *Senior/Staff RL & Simulation AI Engineer* (`$185,000–$245,000` base)
  - **Salesforce** — *SMTS / Principal, Agent Optimization & RL* (`$195,000–$285,000` base)
  - **Scale AI / Snorkel / Mercor** — *Post-Training & RLHF Evaluation Engineer* (`$190,000–$275,000` base)
  - **Cohere / Mistral / Databricks** — *Applied Post-Training & Alignment Engineer*
  - **Adobe** · **Capital One** · **ServiceNow** (Domain-Adapted Model & Eval Teams)
- **Core Stack Required:** PyTorch, Hugging Face TRL, PEFT/LoRA/QLoRA, DPO/IPO/KTO/GRPO/RLVR, MinHash/LSH deduplication, n-gram benchmark contamination quarantine, synthetic trajectory generation, verifier-based rewards, vLLM/SGLang rollout engines, Weights & Biases/MLflow, and statistical significance testing (`bootstrap CI`, `McNemar`).

---

## 2. Tailored 1-Page Resume Structure & Bullet Blueprints

### Recommended 1-Page Layout
1. **Header (3 lines):** Name, Role Title (`Senior Post-Training, RL & Evals Engineer`), GitHub, Live Post-Training & Eval Lab URL (`https://mehtama1234.github.io/ai-engineering-portfolio/posttrain.html`), Email.
2. **Summary (2 lines max):** Lead with data hygiene (MinHash/LSH dedup, n-gram leakage quarantine), verifiable preference/RL tuning (DPO beta sweeps, reward-hacking mitigation), and serving-ready checkpoint promotion.
3. **Post-Training & Evaluation Stack (3 compact lines):**
   - *Alignment & RL:* PyTorch, TRL, PEFT/LoRA, DPO/ORPO/GRPO/RLVR, KL-divergence regularization, verifiable reward harnesses, synthetic rejection sampling.
   - *Data Hygiene & Contamination:* Exact + MinHash/LSH deduplication, 8/13-gram benchmark leakage quarantine, preference-pair quality filtering, judge-bias calibration.
   - *Serving & Evaluation:* vLLM/SGLang rollout profiling, `pass@k`/`pass^k` trajectory benchmarks, paired bootstrap significance tests, CI checkpoint release gates.
4. **Selected Alignment & Eval Systems (60% of page):** Lead with `dataforge-align` and `inferlens-bench`, backed by `ai-platform-mesh` (`replay_runs` shadow evaluation) and `vericite-rag` (groundedness verifier).
5. **Education & Verification Artifacts (10% of page):** Degree + link to 31-receipt Command Center, Post-Training Lab, and 7/7 Green CI repos.

### Quantified Bullet Blueprints (Mapped to Flagship Repos)

- **`dataforge-align` (Primary Proof — Data Hygiene, Leakage Quarantine & DPO Sweeps):**
  - *Blueprint:* "Built `dataforge-align` (`21` automated tests), an end-to-end post-training curation and alignment pipeline implementing exact + MinHash/LSH near-deduplication, 8/13-gram benchmark contamination quarantine, and reproducible DPO beta sweeps lifting holdout win-rate from `81.25%` to `100.0%` alongside TRL/PEFT GPU training manifests."
  - *Why it converts:* Directly addresses the #1 failure mode in enterprise post-training—inflated eval scores caused by train/test leakage and duplicate preference pairs.
- **`inferlens-bench` (Primary Proof — Rollout Throughput & Quantized Checkpoint Parity):**
  - *Blueprint:* "Engineered `inferlens-bench` (`20` tests), an async SSE TTFT/ITL profiler and KV-cache roofline planner used to benchmark post-trained LoRA/FP8/INT8 checkpoints before promotion, catching decode latency regressions and KV-cache bloat under high-concurrency RL rollout workloads."
- **`ai-platform-mesh` (Secondary Proof — Online Shadow Replay & Release Gating):**
  - *Blueprint:* "Wired candidate model checkpoints into `ai-platform-mesh` (`93+` tests, `PASS_RELEASE 24/24`) using `replay_runs` historical traffic diffing and `policy_versions` 1-click rollback so post-trained models prove zero safety or latency regressions before serving live traffic."
- **`vericite-rag` (Secondary Proof — Verifiable Groundedness Reward Signal):**
  - *Blueprint:* "Used `vericite-rag` span-level citation verification (`Recall@5=0.9722`, `MRR=1.0000`, `22` tests) as a deterministic outcome verifier to score groundedness without relying solely on noisy LLM-as-a-judge rewards."

---

## 3. Three System-Design & War-Room Interview Drills

### Drill 1: Designing an End-to-End Post-Training Pipeline for a Distilled 8B Enterprise Tool-Calling Model (45 min)
- **Prompt:** "Your company spends $4M/year calling frontier APIs for structured CRM/SQL agent trajectories. Design a post-training pipeline to distill and RL-optimize an open-weight 8B model that matches 98% of frontier tool-calling accuracy at 1/6th the inference cost, with zero benchmark contamination."
- **Concrete Grading Rubric:**
  - *Data Curation & Hygiene (30%):* Filters production/synthetic traces by **verifiable execution outcomes** (SQL executes + matches expected schema/row assertions, JSON validates against strict tool schema), runs exact + MinHash/LSH dedup, and enforces 8/13-gram quarantine against all holdout eval tasks (`dataforge-align` pattern).
  - *Training Recipe (25%):* Sequences SFT warm-start (teaching format + multi-step tool grammar) followed by DPO or GRPO/RLVR using execution-verified rewards (chosen = passing trajectory with minimal steps; rejected = schema error, loop, or wrong tool); explicitly tunes KL/beta penalty to prevent policy collapse.
  - *Evaluation & Statistical Rigor (25%):* Separates in-distribution holdout, out-of-distribution unseen tool schemas, and safety/refusal regressions; reports `pass@1`, `pass^3`, and paired bootstrap confidence intervals rather than single-run averages.
  - *Serving & Quantization Parity (20%):* Benchmarks the resulting checkpoint under FP8/AWQ in vLLM (`inferlens-bench`) and explicitly re-tests JSON schema validity post-quantization before canary rollout.
- **Strong-Hire Signals:**
  - Emphasizes **data quality and verifiable rewards over exotic loss functions**—fixing 10% noisy/contradictory labels yields larger gains than switching optimizers.
  - Warns about **capability regression ("alignment tax")** and includes general instruction-following + refusal retention checks in the promotion gate.

### Drill 2: War-Room — DPO Checkpoint Won 92% on Judge Eval, Yet Production Task Success Dropped 11% (45 min)
- **Prompt:** "Your latest DPO checkpoint jumped from 76% to 92% win-rate on your automated GPT-4o judge benchmark and passed smoke tests. Within 48 hours of canary rollout, real user task completion dropped 11% and average response length doubled. Diagnose what happened and fix the pipeline."
- **Concrete Grading Rubric:**
  - *Reward-Hacking Diagnosis (30%):* Immediately suspects **verbosity bias / sycophancy / formatting exploitation** in the LLM judge—the policy learned to write longer, bulleted, confident-sounding answers that fool the pairwise judge while skipping or botching actual tool execution.
  - *Contamination & Distribution Audit (25%):* Checks for n-gram overlap between training pairs and the judge eval set, and compares production prompt length/topic distribution against training data.
  - *Judge & Reward Redesign (25%):* Replaces pure LLM-as-a-judge with **length-controlled pairwise evaluation**, position-swap debiasing (A/B + B/A), and **deterministic outcome verifiers** (unit tests, schema validators, citation span checks) wherever ground truth exists.
  - *Hyperparameter & Rollback Fix (20%):* Rolls back via `policy_versions`, checks KL divergence from the SFT reference (`beta` too low allows runaway length/style drift), and adds a length-ratio + execution-success guardrail to CI.
- **Strong-Hire Signals:**
  - Immediately inspects **average token length, KL divergence, and judge position-swap agreement rate** as the first three diagnostics.
  - Explains **Goodhart's Law in RLHF/DPO**: once a proxy reward model becomes the optimization target, any systematic judge bias (length, markdown polish, tone) gets amplified exponentially.

### Drill 3: Scaling RLVR / GRPO Rollouts Without Starving the GPU Cluster (45 min)
- **Prompt:** "You are running online GRPO on a 32B reasoning model across 64xH100 GPUs with 8 rollouts per prompt and a 16k max generation length. Rollout generation is consuming 78% of wall-clock step time, and 4% of long 'thinking' trajectories stall the entire synchronous batch. Optimize the training/rollout architecture."
- **Concrete Grading Rubric:**
  - *Bottleneck Profiling (25%):* Recognizes the **straggler problem** in synchronous on-policy RL—one 16k-token generation holds 63 other GPUs idle waiting for the gradient step.
  - *Rollout Acceleration (30%):* Separates inference rollout workers (vLLM/SGLang with prefix caching across the 8 group rollouts sharing the same prompt, FP8 KV-cache, and continuous batching) from training workers, with fast weight sync (NCCL broadcast / ZeRO-to-vLLM).
  - *Algorithmic & Systems Mitigations (25%):* Proposes dynamic length caps / curriculum max-tokens, asynchronous or bounded-staleness off-policy buffers (with importance-sampling clipping), and early termination on invalid/looping generations.
  - *Stability Verification (20%):* Monitors KL drift, entropy collapse (all 8 rollouts becoming identical -> zero advantage variance), and FP8-rollout vs. BF16-trainer numeric mismatch.
- **Strong-Hire Signals:**
  - Calls out **prefix-cache sharing across the `G` group rollouts** of the same prompt (paying prefill once instead of `G` times) and **entropy collapse monitoring** as first-class RL telemetry.

---

## 4. Red Flags & Common Failure Modes

| Failure Mode | How Interviewers Catch It | How to Counter It |
|---|---|---|
| **Train/eval contamination blindness** | Candidate celebrates a +15% benchmark jump without checking n-gram or near-duplicate overlap. | Run exact + MinHash/LSH dedup and 8/13-gram leakage quarantine automatically before every training run (`dataforge-align`). |
| **Unchecked LLM-as-a-judge bias** | Candidate uses a single uncalibrated LLM judge with no position-swapping, length control, or human calibration. | Pair deterministic verifiers (tests, schemas, citation spans) with position-swapped, length-controlled judges calibrated against human labels. |
| **Tuning `beta` / KL blindly** | Candidate cannot explain what happens when DPO `beta` is too small (reward hacking, verbosity, gibberish) vs. too large (no learning). | Show concrete DPO beta sweep curves (`dataforge-align`: `81.25% -> 100.0%` holdout win-rate) alongside KL-divergence and length diagnostics. |
| **Ignoring inference/quantization parity** | Candidate ships a BF16 checkpoint that breaks tool-calling accuracy once quantized to FP8/INT4 in production. | Gate every checkpoint through `inferlens-bench` under the exact production quantization and serving engine config. |
| **Fine-tuning when RAG or prompting would win** | Candidate immediately pitches RLHF for a fast-changing knowledge base problem. | State clearly: use RAG (`vericite-rag`) for dynamic facts; use SFT/DPO/RL (`dataforge-align`) for behavior, reasoning style, tool reliability, and latency/cost distillation. |
