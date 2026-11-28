# Chapter 04 — Tokens Under Load: AI Infrastructure, Inference & Serving

- **Profile:** AI Platform & Inference Engineer (`T04`)
- **Core Question:** Why does a model that feels fast for one user stall or blow the GPU budget at fifty concurrent requests?
- **Linked Verification Packages:** `kv-cache-planner`, `batch-slo-sim`, `quant-tradeoff-lab`, `routing-fallback-sim`, `serving-cost-model`

---

## 01 · The Problem — Single-user speed hides multi-user memory and bandwidth walls

When one developer tests a 70-billion-parameter language model on a dedicated GPU node, words stream across the screen smoothly and latency looks solved. Put fifty real users on that same endpoint with long documents and the service grinds to a halt. Requests sit in a queue for ten seconds before the first word appears, streaming stutters mid-sentence, or the server crashes with an out-of-memory error.

The root cause is that serving a language model has two completely different workloads hiding inside one API call: **prefill** (reading the entire input prompt in parallel, which is compute-heavy) and **decode** (generating one output token at a time, which is memory-bandwidth-heavy). During decode, the GPU must read all model weights plus every active user's **KV cache** (the Key-Value cache—saved attention vectors from earlier tokens so the model does not re-read the whole prompt on every word) from high-bandwidth memory just to produce a single new token per request. As concurrency and context length grow, KV cache memory fills the GPU long before compute cores saturate, turning a fast demo into a congested bottleneck.

## 02 · Why the Obvious Shortcut Fails — Buying more GPUs or using static batching burns budget without fixing tail latency

The obvious reaction to slow inference is either to spin up more GPU replicas behind a load balancer or to group incoming requests into fixed static batches. Both shortcuts fail under real traffic. Simply adding GPU nodes multiplies fixed hourly cloud spend while leaving each GPU under-utilized during decode, because each replica still hits the same memory-capacity ceiling when long-context prompts arrive.

Static batching (waiting until, say, 16 requests arrive and running them together until the longest answer finishes) wastes compute on finished slots while forcing short, urgent requests to wait behind a single 2,000-token essay. Worse, reserving a contiguous maximum-length memory block for every request in the batch throws away most of the GPU's memory on unused padding. Even naive quantization—blindly shrinking every weight and cache entry to 4-bit integers—can silently degrade structured JSON output, code generation, or long-context recall if you do not measure the accuracy drop on your own workload.

## 03 · The Mechanism — Treat serving as a memory, scheduling, and routing system under explicit SLOs

Reliable inference engineering replaces guesswork with four coupled mechanisms measured against concrete **Service Level Objectives (SLOs)**—explicit targets such as 95% of requests starting within 1.5 seconds:

1. **Budget memory explicitly before deploying:** Use tools like `kv-cache-planner` to compute exact KV bytes per token under **Grouped-Query Attention (GQA)** (where multiple query heads share fewer key-value heads) and pair it with **PagedAttention** (splitting the KV cache into fixed-size memory blocks like virtual memory pages so requests only consume the memory they actually need).
2. **Schedule work dynamically:** **Continuous batching** inserts new requests at each token step and evicts finished ones immediately, while **chunked prefill** slices huge prompts into smaller pieces so one 32k-token prompt does not freeze streaming for everyone else—dynamics you can stress-test in `batch-slo-sim`.
3. **Match precision to the task:** Using `quant-tradeoff-lab`, moving weights and KV cache from 16-bit floats (BF16) to 8-bit floats (FP8) often doubles memory headroom and boosts decode throughput with negligible quality loss, whereas 4-bit quantization requires stricter task-level checks.
4. **Protect latency and unit economics at the gateway:** `routing-fallback-sim` models how to send simple queries to smaller, faster models and spill gracefully during spikes, while `serving-cost-model` converts GPU hourly rates, batch utilization, and token throughput into true dollars per million tokens.

## 04 · Where Proof Stops — Simulators predict capacity bounds, not production traffic shapes or silent quality drift

Capacity calculators and discrete-event simulators give you defensible ceilings, not guarantees. Real production traffic is bursty, bimodal, and adversarial: a single client retry loop or a sudden wave of 30,000-token pasted logs can blow past average-case batch assumptions in seconds. Similarly, quantization benchmarks on public multiple-choice datasets do not prove that an FP8 or INT4 checkpoint will preserve rare domain jargon, subtle refusal boundaries, or strict tool-calling schemas in your application.

Finally, hardware kernels evolve faster than analytical cost models: driver updates, **speculative decoding** (using a tiny draft model to propose multiple tokens that the large model verifies in one pass), and **prefix caching** (reusing shared system-prompt KV blocks across users) can shift the break-even point between self-hosting and managed APIs by 2x or more. An inference engineer's proof stops at the simulation boundary; beyond it, you need live shadow traffic, p95/p99 **TTFT** (Time to First Token) and **TPOT** (Time Per Output Token) telemetry, and automated canary evaluations.

---

## Shortcut vs. Mechanism

| Approach | Summary |
| --- | --- |
| **Obvious Shortcut:** Static batching + throwing more GPUs at slow p95 latency | Teams keep default 16-bit weights, pre-allocate full context buffers per slot, wait for static batches to drain, and scale out GPU replicas whenever latency alerts fire. Utilization stays low, long prompts block short ones, and cost per million tokens climbs linearly with traffic spikes. |
| **Engineering Mechanism:** KV-budgeted continuous batching, calibrated precision, and tiered routing | Engineers size the KV cache pool from model geometry, pack active requests with PagedAttention and chunked prefill, validate FP8 precision against task accuracy thresholds, and route routine traffic to smaller models while tracking live TTFT, TPOT, and dollar-per-million-token SLOs. |

---

## Worked Numerical Example: 70B GQA-8 KV Cache Capacity at 32k Context on a 4x H100 (80 GiB) Node

**Setup:** Consider a 70B-parameter Transformer using Grouped-Query Attention with 8 KV heads (GQA-8), 80 layers, and a head dimension of 128, deployed across 4 H100 80 GiB GPUs (320 GiB total high-bandwidth memory). Reserve 20 GiB across the node for activations, CUDA graphs, and runtime buffers. Users send prompts and generate replies totaling 32,768 tokens (32k context) per active request.

**Calculation:**

1. **KV cache per token in BF16** (2 bytes per value, 2 tensors for K and V):
   `2 × 80 layers × 8 KV heads × 128 dims × 2 bytes = 327,680 bytes = 320 KiB per token`.
2. **KV cache for one 32,768-token request:**
   `320 KiB/token × 32,768 tokens = 10,485,760 KiB = 10.0 GiB` per active request.
3. **Baseline BF16 deployment:**
   70B weights consume ~140 GiB, plus 20 GiB runtime overhead, leaving `320 - 140 - 20 = 160 GiB` for the KV cache pool.
   Maximum concurrent 32k requests = `160 GiB / 10.0 GiB = 16` concurrent users. If 50 users arrive simultaneously, 34 must wait in the queue or trigger KV preemption.
4. **FP8 weights + FP8 KV cache** (1 byte per value):
   Weights drop to ~70 GiB, leaving `320 - 70 - 20 = 230 GiB` for KV cache, and each 32k request shrinks to `5.0 GiB`.
   Maximum concurrent 32k requests = `floor(230 / 5.0) = 46` concurrent users—nearly 3x higher concurrency on the exact same 4 GPUs.

**Takeaway:** Long-context concurrency is governed by KV cache arithmetic, not just parameter count. Cutting weights and KV precision from BF16 to FP8 nearly triples 32k-context capacity on the same hardware before you spend a dollar on additional GPUs.

---

## Counterevidence & Boundary Conditions

1. In short-prompt, low-concurrency workloads (for example, 500-token prompts with fewer than 8 concurrent users), KV cache memory is tiny (< 1.5 GiB total) and decode latency is dominated by reading model weights from GPU memory—so PagedAttention or KV quantization yields almost no speedup compared to smaller models or speculative decoding.
2. Heavy quantization (such as 4-bit weights combined with 4-bit KV cache) can pass general perplexity checks yet still cause measurable regressions in needle-in-a-haystack long-context retrieval, strict JSON schema adherence, and multi-step arithmetic.
3. Self-hosting a 4x H100 node with optimized continuous batching only beats pay-per-token API pricing when average GPU utilization stays high enough across the full day; spiky daytime-only traffic with 12% average utilization often costs more per million tokens self-hosted than calling a metered API.

---

## Open Questions

1. When workloads mix 500-token chat turns with 64k-token document reviews, where is the exact break-even point for disaggregating prefill and decode onto separate GPU pools?
2. How should automated canary pipelines detect subtle long-context degradation when upgrading a serving stack from BF16 KV cache to FP8 KV cache?
3. At what daily traffic curve and prefix-cache hit rate does self-hosted inference reliably beat managed API endpoints once engineering on-call and idle night-time GPU capacity are included?
