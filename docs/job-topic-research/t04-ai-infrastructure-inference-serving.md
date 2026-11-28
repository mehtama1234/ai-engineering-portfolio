# T04 — AI infrastructure, inference, and serving

**Status:** complete for the 2026-11-23 snapshot
**Claim prefix:** `T04-C`

## What people in this area actually do

Inference and serving engineers make trained models available under real workload constraints. They manage model loading, memory, kernels, batching and scheduling, parallelism, quantization, caching, autoscaling, streaming, observability, capacity planning, failure handling, and cost. They measure user-visible latency and useful throughput while preserving an agreed quality boundary.

## The simplest sensible performance model

First characterize the workload: input/output lengths, concurrency, arrival distribution, streaming needs, model quality, and service-level objectives. Then establish a correct single-request baseline and a production-like load baseline. Optimize the bottleneck actually observed: memory capacity/bandwidth, compute, communication, queueing, scheduling, or model quality.

### Scheduling and memory

Iteration-level or continuous batching admits and completes requests as tokens become available, improving utilization over waiting for an entire batch. PagedAttention manages key/value cache memory in blocks, reducing fragmentation and improving the number of concurrent sequences that fit. These gains depend on sequence lengths, concurrency, hardware, implementation, and the latency target.

### Quantization and compression

Lower-precision weights or activations can reduce memory traffic and increase effective capacity, but the quality loss, kernel support, calibration data, and workload shape matter. A smaller model or quantized model that fails the task-specific quality threshold is not a valid win.

### Caching and speculative decoding

Prefix/KV caching helps repeated prefixes; response caching helps only when requests can safely share results. Speculative decoding uses a draft model to propose tokens that a target model verifies. Its benefit depends heavily on draft-model latency, acceptance behavior, batch size, and implementation overhead, so token speedups are not automatically request-latency or cost wins.

## What current evidence shows

The PagedAttention paper reports 2–4× throughput improvements at comparable latency against the systems it evaluated. This is a strong reported result for that workload and implementation, not a universal serving multiplier. The vLLM documentation now lists continuous batching, PagedAttention, quantization, prefix caching, speculative decoding, and distributed parallelism as supported capabilities.

Orca's iteration-level scheduling explains why request-level batching is a poor fit for autoregressive generation: requests finish at different times and the system benefits from scheduling at token-generation iterations. The insight is durable, but fair comparisons must match model, hardware, batch/concurrency, sequence lengths, software versions, and latency objective.

## Reliable practices and limits

- Report time to first token, inter-token latency, end-to-end latency, queue time, useful output tokens/sec, error rate, utilization, energy/cost, and task quality.
- Separate prefill and decode behavior; long prompts and long generations stress different resources.
- Publish hardware, software, model, precision, parallelism, concurrency, input/output distributions, and warm-up methodology.
- Compare at a quality boundary and a service objective, not at maximum tokens/sec alone.
- Test tail latency and overload behavior, not just median throughput.
- Treat quantization, speculative decoding, caching, and scheduler changes as coupled system changes unless isolated by controlled comparisons.
- Monitor memory fragmentation, queueing, admission, evictions, timeouts, and quality drift in production.

Common failures include comparing one benchmark row with a different workload, optimizing average latency while p99 becomes unacceptable, counting generated tokens that users never receive, hiding queue time, and treating a vendor or framework headline as an independently reproduced result.

## Practitioner skill map and comparison frame

Serving work requires workload characterization, systems measurement, performance debugging, capacity planning, and quality awareness. The practitioner should be able to explain whether a regression comes from prefill, decode, memory pressure, queueing, communication, scheduler policy, kernel coverage, or the model itself—and then connect that diagnosis to a service-level decision.

Compare optimizations at a fixed quality threshold and a stated service objective. Report request latency and tail latency alongside useful throughput, queue time, error/timeout rate, utilization, energy or cost, and model-quality measures. A token-throughput result is not comparable to a user-latency result; a warm-cache result is not comparable to a cold-start result; and a model-quality change can invalidate an otherwise impressive systems gain.

**Worked example:** a streaming assistant may benefit from prefix caching for repeated system prompts but still feel slow if queue time and time-to-first-token dominate. The operator should measure the complete request path and test cache invalidation, tenant isolation, and overload behavior before treating the optimization as a user-facing win.

**Diagnostic failure case:** a throughput optimization improves the median while p99 time-to-first-token worsens during bursts. Break the path into admission, queue, prefill, decode, and network stages; then decide whether the right fix is scheduling, capacity, cache policy, or a different quality/latency target.

## Evidence comparison snapshot

| Approach | Task/data or condition | Metric/outcome | What the evidence supports | What it does not support |
|---|---|---|---|---|
| Continuous/iteration batching | Autoregressive requests with different lengths and completion times | Useful throughput, queueing, tail latency | Better scheduling than waiting for full request batches in suitable workloads | A fixed multiplier across models or traffic |
| Paged KV-cache management | Concurrent sequences with memory fragmentation pressure | Capacity/throughput at comparable latency | More efficient cache allocation for the evaluated system | Universal gains independent of context and concurrency |
| Quantization | Fixed model task with calibration and quality threshold | Memory, latency, cost, quality delta | A win only when quality remains above the boundary | Peak speed as a substitute for task quality |
| Speculative decoding | Draft model proposes tokens; target verifies them | Acceptance, end-to-end latency, throughput, overhead | Conditional speedups when draft cost and acceptance align | A guaranteed latency improvement for every workload |

## What the current repository demonstrates

The repository's inference-serving notes, benchmark code, and runtime checkpoints identify batching, quantization, GPU memory, latency/cost tradeoffs, throughput, deployment, and monitoring as the relevant job capabilities. They provide a starting evidence map, not a new experiment under this assignment. No new benchmark was run here.

## Reading path and open questions

- Read `tutorials/notes/inference-and-serving.md` and the existing inference benchmark artifacts.
- Read [PagedAttention](https://arxiv.org/abs/2309.06180) and [Orca](https://www.usenix.org/conference/osdi22/presentation/yu).
- Consult the [vLLM documentation](https://docs.vllm.ai/en/v0.10.0/) for current serving features and measurement surfaces.
- Read [Decoding Speculative Decoding](https://arxiv.org/abs/2402.01528) for why draft-model latency changes the result.

Open questions: which metrics best predict user-perceived quality under streaming; how to compare heterogeneous accelerators at equal quality and service objectives; and how serving optimizations interact with long-context, multimodal, and agent workloads.

## Claims requiring ledger support

- `T04-C01`: Serving performance is workload- and objective-dependent; token throughput alone is insufficient. **Label:** systems practice plus benchmark-method evidence.
- `T04-C02`: PagedAttention and iteration-level scheduling address memory fragmentation and autoregressive scheduling constraints. **Label:** primary systems papers.
- `T04-C03`: Quantization and speculative decoding must be evaluated jointly with quality, workload, and implementation overhead. **Label:** primary/official evidence plus inference.
