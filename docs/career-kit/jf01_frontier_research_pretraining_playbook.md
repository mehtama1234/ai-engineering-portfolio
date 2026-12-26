# JF01 Conversion Playbook: Frontier Research & Pre-Training Engineer

> **Target Track:** `JF01 · Frontier Research & Pre-Training`  
> **Core Mandate:** Advance model capability at the foundation layer—scaling data mixtures, designing architecture and optimizer ablations, running multi-node pre-training/continued pre-training sweeps, diagnosing loss spikes and gradient pathologies, and proving real generalization with contamination-free evaluations.

---

## 1. Exact Market Demand & Verified USD Base Band

Grounded in our December 26, 2026 live three-corpus sweep (`fortune-1000-ai-jobs`, `all-market-ai-jobs`, `ai-market-intelligence-atlas`):

- **Market Share:** Highly selective, high-leverage specialist track concentrated in frontier AI labs, enterprise foundation-model research orgs, and domain-specific pre-training teams (scientific, medical, forecasting, and reasoning models).
- **Observed USD Base:** **`$160k–$313.7k` observed base range** across enterprise research labs and frontier startups (excluding substantial research equity/RSU packages).
- **Why Enterprises Pay a Premium:** A single flawed data mixture, silent tokenizer bug, or unstable learning-rate schedule can burn `$500k–$5M+` in wasted GPU-hours. Labs pay a premium for engineers and research scientists who combine mathematical rigor (scaling laws, optimization dynamics) with disciplined empirical execution (leakage-free evals, reproducible ablations, distributed training stability).
- **Verified Live Employers & Bands Observed:**
  - **Salesforce AI Research** — *Research Scientist / Senior Research Engineer, Foundation Models* (`$117,200–$313,700` base)
  - **Varian / Siemens Healthineers** — *Foundation AI Research Scientist (Medical Imaging & Clinical Models)* (`$132,500–$182,200` base)
  - **FutureSearch** — *Research Engineer, Forecasting & Reasoning Models* (`$160,000–$250,000` base)
  - **Mistral.ai** — *Research Scientist / Pre-Training & Architecture Engineer*
  - **Frontier Labs (Anthropic, OpenAI, Google DeepMind, xAI, Cohere)** — *Pre-Training, Scaling & Evaluation Research*
- **Core Stack Required:** PyTorch, Megatron-LM / FSDP2 / DeepSpeed ZeRO-3, FlashAttention-2/3, Transformer Engine (FP8/BF16 mixed precision), Chinchilla/muP scaling laws, AdamW/Muon/Shampoo optimizers, MinHash/LSH web-scale deduplication, BPE/SentencePiece tokenization, n-gram benchmark decontamination, Weights & Biases, and statistical evaluation harnesses.

---

## 2. Tailored 1-Page Resume Structure & Bullet Blueprints

### Recommended 1-Page Layout
1. **Header (3 lines):** Name, Role Title (`Research Engineer — Pre-Training, Scaling & Evaluation`), GitHub, Live Research & Alignment Lab URL (`https://mehtama1234.github.io/ai-engineering-portfolio/posttrain.html`), Email.
2. **Summary (2 lines max):** Lead with reproducible scaling experiments, web-scale data curation and decontamination (MinHash/LSH + n-gram quarantine), distributed training stability, and rigorous holdout evaluation.
3. **Research & Pre-Training Stack (3 compact lines):**
   - *Training & Scaling:* PyTorch, FSDP2/Megatron-LM, BF16/FP8 mixed precision, muP hyperparameter transfer, Chinchilla compute-optimal isoFLOP sweeps, checkpoint resumption.
   - *Data Mixtures & Hygiene:* Exact + MinHash/LSH near-deduplication, 8/13-gram benchmark contamination quarantine, quality/diversity filtering, domain upsampling schedules.
   - *Evaluation & Systems:* Contamination-audited eval harnesses, paired bootstrap significance testing, KV-cache & roofline throughput profiling (`inferlens-bench`).
4. **Selected Research & Verification Systems (60% of page):** Lead with `dataforge-align` and `inferlens-bench`, backed by `vericite-rag` (groundedness/abstention calibration) and `ai-platform-mesh` (reproducible shadow evaluation and release gating).
5. **Publications, Education & Verification Artifacts (10% of page):** Degree/papers + link to 31-receipt cryptographic Command Center and 7/7 Green CI repos.

### Quantified Bullet Blueprints (Mapped to Flagship Repos)

- **`dataforge-align` (Primary Proof — Data Hygiene, Contamination Quarantine & Controlled Sweeps):**
  - *Blueprint:* "Engineered `dataforge-align` (`21` automated tests), a reproducible corpus-hygiene and alignment harness implementing exact + MinHash/LSH near-deduplication, 8/13-gram benchmark contamination quarantine, and controlled DPO beta sweeps that lifted holdout win-rate from `81.25%` to `100.0%` alongside reproducible TRL/PEFT GPU training manifests."
  - *Why it converts:* Frontier research teams screen heavily for data-hygiene rigor—proving you quarantine benchmark leakage and run clean ablations separates real researchers from noisy benchmark chasers.
- **`inferlens-bench` (Primary Proof — Compute/Memory Roofline & Architecture Tradeoffs):**
  - *Blueprint:* "Built `inferlens-bench` (`20` automated tests), an analytical GPU roofline and KV-cache memory planner plus async SSE TTFT/ITL profiler used to quantify architecture tradeoffs (GQA head ratios, context-length scaling, FP8/INT8 quantization envelopes) before committing compute to full training runs."
- **`vericite-rag` (Secondary Proof — Calibrated Abstention & Groundedness Benchmarks):**
  - *Blueprint:* "Designed `vericite-rag` (`22` tests, `Recall@5=0.9722`, `MRR=1.0000`) with deterministic span-level citation verification and calibrated abstention thresholds to measure hallucination reduction independently of brittle LLM-as-a-judge scores."
- **`ai-platform-mesh` (Secondary Proof — Controlled Shadow Replay & Checkpoint Gating):**
  - *Blueprint:* "Integrated candidate checkpoints into `ai-platform-mesh` (`93+` tests, `PASS_RELEASE 24/24`) using `replay_runs` deterministic trace diffing so model architecture or data-mixture updates prove zero latency or safety regression prior to promotion."

---

## 3. Three System-Design & War-Room Interview Drills

### Drill 1: Designing a Compute-Optimal Pre-Training & Data-Mixture Plan for a 12B Domain-Reasoning Model (45 min)
- **Prompt:** "You have a fixed budget of 256xH100 GPUs for 30 days to pre-train (or continually pre-train) a 12B dense transformer for scientific, code, and quantitative reasoning. Design the compute allocation, data curation pipeline, muP/isoFLOP ablation strategy, and contamination-free evaluation suite."
- **Concrete Grading Rubric:**
  - *Compute & Scaling Law Math (25%):* Calculates usable FLOPs (`256 GPUs * 989 TFLOPS BF16 * ~0.45 MFU * 30d * 86400s ≈ 2.95e23 FLOPs`), applies `C ≈ 6 * N * D` to estimate token budget (`~4.1T` tokens, noting inference-aware over-training beyond Chinchilla `20*N` for cheaper downstream serving), and reserves `10–15%` of compute for small-scale ablations.
  - *Data Curation & Decontamination (30%):* Builds a staged pipeline—URL/boilerplate cleaning, exact + MinHash/LSH fuzzy deduplication (`dataforge-align` pattern), classifier-based educational/reasoning quality filtering, 8/13-gram decontamination against all eval benchmarks, and two-stage annealing (high-quality math/code/synthetic reasoning upsampled in the final 10% cooldown).
  - *Ablation & Hyperparameter Transfer (25%):* Uses `muP` (Maximal Update Parameterization) or proxy-model (`300M -> 1.5B -> 3B`) isoFLOP curves to validate tokenizer fertility, GQA/RoPE config, and data mixture weights before launching the 12B run.
  - *Evaluation & Mid-Training Telemetry (20%):* Tracks bits-per-byte (BPB) on held-out domain validation sets (tokenizer-invariant), plus smooth continuous metrics (log-likelihood of ground-truth answers) alongside discrete downstream benchmarks so signal emerges early during training.
- **Strong-Hire Signals:**
  - Explicitly distinguishes **training-optimal (Chinchilla)** vs. **inference-optimal (over-trained small models)** scaling laws.
  - Evaluates validation loss in **bits-per-byte (BPB)** when comparing different tokenizers rather than raw cross-entropy per token.
  - Plans a **mid-training cooldown / annealing phase** (WSD—Warmup-Stable-Decay schedule) so the team can branch multiple annealing mixtures from the same stable checkpoint without re-running the full pre-training.

### Drill 2: War-Room — Loss Spike & Gradient Norm Explosion at Step 42,000 of a 70B Pre-Training Run (45 min)
- **Prompt:** "At step 42,000 (60% through a `$1.8M` 70B BF16/FP8 pre-training run across 512 GPUs), training loss spikes from `1.78` to `3.95`, grad norm jumps 80x, and recovery stalls at `2.15` even after the spike subsides. You have 2 hours before the cluster reservation burns another `$10k`. Diagnose and recover."
- **Concrete Grading Rubric:**
  - *Immediate Containment & Reproducibility (20%):* Halts training cleanly, preserves the last healthy checkpoint (e.g., step 41,500) plus the exact data-loader shard/micro-batch indices around step 42,000 for deterministic replay.
  - *Diagnostic Isolation (35%):* Inspects per-layer activation norms, attention logit max (`QK^T` entropy collapse / outlier channels), FP8 scaling-factor underflow/overflow history, Adam second-moment (`v_t`) corruption, and the exact offending data batch (corrupted/repetitive/long-unicode sequence or NaN).
  - *Surgical Recovery Protocol (25%):* Rewinds to the last clean checkpoint before `v_t` was poisoned, skips or quarantines the bad data shard, applies QK-Norm or z-loss / tighter gradient clipping or temporary LR reduction if systemic, and validates 500 steps on a smaller shadow replay before resuming full-scale training.
  - *Post-Mortem Prevention (20%):* Adds automated anomaly watchdogs (rolling loss/grad-norm z-score triggers, per-layer max-abs activation logging, deterministic shard-skipping) and pre-flight data-batch sanity filters.
- **Strong-Hire Signals:**
  - Knows that **Adam's exponential moving average (`v_t`) stays poisoned** even after a single bad batch passes, which is why simply letting training continue leaves a permanent loss gap—rewinding to a pre-spike checkpoint is mandatory.
  - Mentions **QK-Norm** and **router z-loss** (for MoE) as standard architectural stabilizers against attention-logit blowup at scale.

### Drill 3: Designing an Uncontaminated Evaluation & Ablation Harness for Long-Context Reasoning (45 min)
- **Prompt:** "Your team claims a new sparse-attention + continued-pre-training recipe improved 128k-context reasoning by +14% on public benchmarks. Leadership wants to ship it as the next flagship base model. Design the audit and evaluation harness to prove whether the gain is real or an artifact."
- **Concrete Grading Rubric:**
  - *Contamination & Leakage Audit (30%):* Runs exact + n-gram (8/13-gram) and embedding near-duplicate checks between the continued-pre-training corpus and the 128k benchmarks (`dataforge-align`), plus creates fresh, post-cutoff dynamic test instances (perturbed numbers/entities/code repos) that cannot exist in pre-training data.
  - *Needle-in-a-Haystack vs. Multi-Hop Stress Tests (25%):* Rejects single-needle retrieval as sufficient; tests multi-hop reasoning, contradiction detection, and calibrated abstention (`vericite-rag` pattern) across depth percentiles (0%–100% of 128k) and distractor densities.
  - *Statistical Rigor & Baselines (25%):* Runs matched-compute dense-attention baselines, reports paired bootstrap confidence intervals, checks short-context regression (ensuring 4k–8k coding/math didn't degrade to pay for 128k), and audits tokenizer/truncation bugs.
  - *Serving & Roofline Viability (20%):* Benchmarks real TTFT and KV-cache footprint at 32k/64k/128k (`inferlens-bench`) to ensure the sparse-attention kernel actually wins on wall-clock latency, not just theoretical FLOPs.
- **Strong-Hire Signals:**
  - Points out that **theoretical FLOP reduction in sparse attention often fails to beat FlashAttention-3 wall-clock speed** on H100s due to irregular memory access patterns unless paired with block-sparse kernels.

---

## 4. Red Flags & Common Failure Modes

| Failure Mode | How Interviewers Catch It | How to Counter It |
|---|---|---|
| **Chasing noisy benchmark deltas without significance checks** | Candidate reports `+0.8%` on MMLU/GSM8K as a "win" with no confidence intervals or contamination audit. | Report paired bootstrap CIs, tokenizer-invariant bits-per-byte (BPB), and 8/13-gram contamination quarantine (`dataforge-align`). |
| **Ignoring MFU and wall-clock reality** | Candidate designs an exotic attention layer with 30% fewer FLOPs that runs 2x slower on GPUs due to memory-bound ops. | Always pair algorithmic complexity with arithmetic intensity and real GPU roofline profiling (`inferlens-bench`). |
| **Comparing tokenizers using per-token perplexity** | Candidate claims a larger vocabulary "lowered loss" when it only compressed more bytes per token. | Normalize all cross-tokenizer comparisons by **bits-per-byte (BPB)** on an identical raw-text holdout corpus. |
| **Continuing past a loss spike without rewinding optimizer state** | Candidate says "just clip gradients harder and keep training" after a 50x spike. | Explain Adam `v_t` poisoning clearly: rewind to a pre-spike checkpoint, quarantine the offending shard, and log per-layer activation norms. |
| **Confusing pre-training with post-training fixes** | Candidate tries to fix a missing core capability (e.g., a new language or domain corpus) purely with 5k DPO pairs. | Clearly separate **knowledge/capability acquisition** (pre-training / continued pre-training + annealing) from **behavior/alignment elicitation** (SFT/DPO/RLVR). |
