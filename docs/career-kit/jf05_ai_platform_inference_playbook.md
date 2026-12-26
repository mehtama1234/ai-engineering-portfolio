# JF05 Conversion Playbook: AI Platform, Inference & Serving Engineer

> **Target Track:** `JF05 · Inference, Serving & AI Platform`  
> **Core Mandate:** Own the internal or external model hosting plane—routing, continuous batching, KV-cache capacity planning, quantization tradeoffs, multi-cloud failover, and per-tenant token/GPU FinOps—so inference stays fast, reliable, and margin-safe.

---

## 1. Exact Market Demand & Verified USD Base Band

Grounded in our December 26, 2026 live three-corpus sweep (`fortune-1000-ai-jobs`, `all-market-ai-jobs`, `ai-market-intelligence-atlas`):

- **Market Share:** `9.3%` of Fortune 1000 AI roles; `5.9%` of All-Market open roles.
- **Compensation Rank:** **#1 highest-paid technical AI job family in the Fortune 1000** at **`$246,150` median USD base midpoint** (`$200k–$300k` typical senior/staff base range, excluding equity/bonus).
- **Why Enterprises Pay a Premium:** Unplanned LLM downtime breaks downstream customer workflows, while unthrottled token usage or under-utilized H100/B200 reservations hit gross margin immediately.
- **Verified Live Employers & Bands Observed:**
  - **Capital One** — *AI Engineer 5: FM Hosting, LLM Inference* (`$229,900–$262,400` base)
  - **Nebius** — *Sr. Systems SWE, GPU Compute* (`$170,000–$300,000` base)
  - **Reddit** — *ML Platform Engineer* (`$185,800–$260,100` base)
  - **Honeywell** — *Sr. AI Platform Engineer*
  - **Ocwen** — *Director, AI Platform*
  - **Nordstrom** — *Sr. AI Architect*
- **Core Stack Required:** vLLM, SGLang, TensorRT-LLM, Kubernetes, Ray, Docker, Prometheus/OpenTelemetry, async SSE HTTP proxies, AWS/Azure/GCP GPU orchestration, EWMA routing, and FinOps rate-limiting.

---

## 2. Tailored 1-Page Resume Structure & Bullet Blueprints

### Recommended 1-Page Layout
1. **Header (3 lines):** Name, Role Title (`Staff / Senior AI Platform & Inference Engineer`), GitHub, Live Command Center URL (`https://mehtama1234.github.io/ai-engineering-portfolio/roofline.html`), Email.
2. **Summary (2 lines max):** State your operating domain (low-latency LLM serving, GPU capacity modeling, failover routing, per-tenant FinOps) and one concrete reliability/latency metric.
3. **Core Infrastructure Stack (3 compact lines):**
   - *Serving & Routing:* vLLM, SGLang, TensorRT-LLM, async SSE proxies (`httpx`/FastAPI), EWMA circuit breakers, continuous batching.
   - *Capacity & Alignment:* KV-cache memory modeling, GPU roofline analysis, INT8/FP8/AWQ quantization tradeoffs, LoRA/DPO serving hygiene.
   - *Platform & Observability:* Kubernetes, Docker, OpenTelemetry/Prometheus, SQLite/Postgres ledgers, CI release gates, per-tenant FinOps caps.
4. **Selected Production Systems / Experience (60% of page):** Lead with `inferlens-bench` and `ai-platform-mesh`, backed by `dataforge-align` and `trustplane-firewall` where they touch serving safety and model promotion.
5. **Education & Verification Artifacts (10% of page):** Degree + link to 31-receipt cryptographic Command Center and 7/7 Green CI repos.

### Quantified Bullet Blueprints (Mapped to Flagship Repos)

- **`inferlens-bench` (Primary Proof — Serving & Roofline):**
  - *Blueprint:* "Built `inferlens-bench`, an async SSE TTFT/ITL profiler and multi-upstream EWMA circuit-breaker router with KV-cache and GPU roofline capacity planners for vLLM/SGLang deployments; verified across 20 automated test suites covering latency-weighted routing and quantization memory envelopes."
  - *Why it converts:* Directly answers Capital One FM Hosting and Reddit ML Platform requirements around TTFT/ITL separation, KV-cache math, and automated failover.
- **`ai-platform-mesh` (Primary Proof — Production Control Plane & FinOps):**
  - *Blueprint:* "Engineered `ai-platform-mesh`, a 6-service HTTP inference and governance mesh (plus single-container `PLATFORM_MESH_MODE=embedded` deployment) achieving `0` dropped requests during mid-load HTTP `503` upstream failover, `p95 ~41 ms` gateway overhead, and `PASS_RELEASE 24/24` CI gate checks across `93+` automated tests."
  - *Blueprint:* "Implemented per-tenant FinOps token metering, hard spend-cap guardrails, CSV/JSON ledger exports, and versioned `policy_versions` 1-click rollback with `replay_runs` trace diffing so routing or budget changes are verified against historical traffic before promotion."
- **`dataforge-align` (Secondary Proof — Model Promotion & Quantization Hygiene):**
  - *Blueprint:* "Built `dataforge-align` (exact + MinHash/LSH deduplication, 8/13-gram leakage quarantine, and CPU DPO beta sweeps lifting holdout win-rate from `81.25%` to `100.0%` with TRL/PEFT GPU configs, `21` tests) to gate fine-tuned checkpoints prior to serving rollout."
- **`trustplane-firewall` (Secondary Proof — Gateway Defense at Low Latency):**
  - *Blueprint:* "Deployed an OpenAI-compatible reverse proxy (`trustplane-firewall`, `24` tests) enforcing obfuscation-aware prompt-injection screening and Luhn PII redaction inline at the inference edge (`ASR 100% -> 2.38%`, `FPR 0.00%`)."

---

## 3. Three System-Design & War-Room Interview Drills

### Drill 1: Designing a Multi-Region, Multi-Model Inference Gateway for 2,000 RPS (45 min)
- **Prompt:** "Design an internal LLM hosting gateway serving 40 enterprise teams across 3 model tiers (70B open-weight on vLLM, hosted Claude/OpenAI, and a distilled 8B classifier). Peak load is 2,000 RPS with 8k-token average prompts. Hard SLOs: TTFT p95 < 800 ms, ITL p95 < 35 ms, zero silent 5xx drops, and per-BU monthly spend caps."
- **Concrete Grading Rubric:**
  - *Architecture & Separation of Concerns (25%):* Separates prefill-heavy vs. decode-heavy traffic (or explains disaggregated prefill/decode), uses streaming SSE end-to-end, avoids buffering full completions in the gateway.
  - *KV-Cache & Capacity Math (25%):* Explicitly calculates KV-cache bytes per token (`2 * layers * kv_heads * head_dim * bytes_per_param`), accounts for GQA and prefix caching (RadixAttention / Automatic Prefix Caching), and sizes replica count from memory bandwidth vs. compute roofline.
  - *Resilience & Failover (25%):* Designs EWMA latency-aware routing + circuit breakers with half-open probes, bounded retries only on idempotent pre-first-token failures (never silently retrying mid-stream without client awareness), and fallback model degradation ladders.
  - *FinOps & Multi-Tenancy (25%):* Enforces dual-window token-bucket rate limits (RPM + TPM), pre-flight prompt token estimation, hard/soft per-tenant budget caps, and structured chargeback ledgers.
- **Strong-Hire Signals:**
  - Distinguishes **TTFT** (compute-bound prefill) from **ITL/TPOT** (memory-bandwidth-bound decode) without prompting.
  - Mentions prefix-cache-aware sticky routing (consistent hashing on system-prompt prefix) so KV-cache hit rates don't collapse across replicas.
  - Calls out tail-latency amplification from long-context "whale" requests and proposes length-tiered queues or chunked prefill.

### Drill 2: P1 War-Room — TTFT Spiked 4x After a Model & Context-Window Upgrade (45 min)
- **Prompt:** "At 10:15 UTC, you rolled out a 32k-context upgrade on your 70B vLLM cluster. GPU compute utilization dropped from 62% to 28%, yet TTFT p95 jumped from 550 ms to 2.4 s and requests are timing out with 503s. Walk me through your live triage, root-cause isolation, and permanent fix."
- **Concrete Grading Rubric:**
  - *Triage Discipline (25%):* Checks immediate blast radius, error distribution (503 vs. 504 vs. OOM), and rollback readiness before deep diving.
  - *Metrics Inspection (35%):* Immediately asks for vLLM `gpu_cache_usage_perc`, `num_requests_waiting`, `num_preemptions_total`, average prompt length distribution, and prefix-cache hit rate.
  - *Root-Cause Diagnosis (25%):* Identifies KV-cache thrashing / preemption storms (long prompts exhausting KV blocks, forcing recomputation or swap-to-CPU, which starves the scheduler and causes low SM utilization despite huge queue wait).
  - *Mitigation & Prevention (15%):* Proposes immediate rollback or `max_num_batched_tokens` / chunked-prefill tuning, admission control by estimated KV blocks, and adding a pre-deploy `inferlens-bench` synthetic long-tail load gate in CI.
- **Strong-Hire Signals:**
  - Recognizes immediately that **low GPU compute utilization + high queue latency** is the textbook signature of memory/KV-cache exhaustion or preemption, not compute saturation.
  - Proposes replaying a 10-minute production traffic slice against the candidate config (`replay_runs` pattern) before re-attempting the rollout.

### Drill 3: GPU Fleet FinOps & Quantization Tradeoff Review (45 min)
- **Prompt:** "Your VP of Engineering says inference spend grew 3.2x in Q3 and threatens gross margin. You currently run FP16 70B models on 8xH100 nodes at 34% average utilization, plus overflow to commercial APIs. Cut cost per 1M tokens by 50% in 60 days without degrading task accuracy > 1%."
- **Concrete Grading Rubric:**
  - *Measurement First (20%):* Demands per-tenant cost attribution, prompt-vs-completion token ratios, and an automated accuracy benchmark before touching weights.
  - *Technical Levers Ranked by ROI (40%):* (1) Prefix caching on repeated system/RAG prompts, (2) FP8/AWQ/INT8 quantization validated against a golden eval set, (3) Confidence- or complexity-based routing (8B/distilled model for easy 65% of traffic, 70B for hard 35%), (4) Autoscaling/right-sizing night/weekend idle GPUs.
  - *Verification Gate (25%):* Ties every quantization or router change to a deterministic eval suite (e.g., `vericite-rag` groundedness + `dataforge-align` win-rate) so silent quality regressions are blocked automatically.
  - *Financial Framing (15%):* Expresses savings in `$/1M input tokens`, `$/1M output tokens`, and GPU-hour utilization, accounting for reserved-instance commitments.
- **Strong-Hire Signals:**
  - Warns that naive INT4 quantization can silently break structured JSON/tool-calling reliability even when perplexity looks fine, and insists on testing tool-call schema validity explicitly.

---

## 4. Red Flags & Common Failure Modes

| Failure Mode | How Interviewers Catch It | How to Counter It |
|---|---|---|
| **Conflating TTFT and TPOT/ITL** | Candidate talks only about "average latency" or "requests per second." | Always report `TTFT p50/p95`, `ITL p50/p95`, and `tokens/sec/GPU` separately, tied to prefill vs. decode bottlenecks. |
| **Ignoring KV-cache math** | Candidate sizes GPUs strictly by model weight size (`70B * 2 bytes = 140 GB`) and forgets KV-cache + activations. | Show explicit KV-cache footprint per concurrent sequence and leave 20–30% headroom for batch bursts. |
| **Retrying mid-stream blindly** | Candidate suggests automatic retries on any upstream error during SSE streaming. | Specify that automatic failover happens only before the first token is emitted; mid-stream failures emit structured error events and update EWMA health scores. |
| **No rollback or replay proof** | Candidate says "we monitor metrics after deploy" with no pre-deploy gate. | Show `ai-platform-mesh`'s `policy_versions` + `replay_runs` pattern and `inferlens-bench` synthetic load checks in CI. |
| **Treating FinOps as Finance's job** | Candidate waves away token costs as "procurement will negotiate a discount." | Demonstrate per-tenant spend caps, metering ledgers, and routing cost curves directly in your architecture. |
