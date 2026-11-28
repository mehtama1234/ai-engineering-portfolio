# T08 — AI hardware and accelerator systems

**Status:** complete for the 2026-11-23 snapshot
**Claim prefix:** `T08-C`

## What people in this area actually do

Hardware and accelerator roles co-design arithmetic, memory hierarchy, interconnect, compiler/runtime, kernels, board systems, thermal/power behavior, and workload benchmarks. They ask whether a design improves a real model at an acceptable quality, latency, throughput, energy, and cost boundary—not whether a peak TOPS number is large.

## The central performance question

Many AI workloads are constrained by moving weights, activations, and key/value state rather than by arithmetic throughput. Changing precision can reduce storage and bandwidth, but only if kernels, memory, accumulation, accuracy, and software support line up. Data movement, synchronization, host/device transfers, and utilization can dominate a modeled compute advantage.

## Evidence layers

1. **Modeled:** analytical or simulator estimates. Useful for design exploration, but sensitive to assumptions and often optimistic about utilization and software maturity.
2. **Board or prototype:** measured silicon/FPGA/board behavior under a specific stack. Stronger, but may omit product thermals, packaging, compiler maturity, or fleet operations.
3. **Product/system:** purchasable or deployable system with reproducible workload, quality target, scenario, and power/cost conditions. Strongest for procurement decisions, but still workload-specific.

Do not rank these layers together without labeling them.

## Strong approaches and fair comparisons

Specialized dataflows, sparsity, lower precision, near-memory or mixed-signal designs, larger on-chip memory, and compiler/kernel co-design can each win under the right workload. The comparison must hold the model, dataset, quality target, batch/concurrency, input/output shape, software version, system boundary, and measurement method constant enough to interpret the result.

MLPerf's purpose is to make inference comparisons architecture-neutral, representative, and reproducible, with defined scenarios, datasets, quality targets, and rules. Its results are stronger evidence than an isolated vendor claim, but they still describe the benchmark suite rather than every customer workload.

**Failure case:** quoting peak TOPS or a simulator's energy estimate while ignoring memory traffic, quality loss, compiler gaps, or end-to-end system power.  
**Practical response:** report end-to-end performance and energy at the required quality and service boundary.

## Reliable practice

- Specify model, precision, accuracy/quality target, workload, batch, concurrency, and system boundary.
- Separate prefill/decode, training/inference, and kernel/memory/communication effects.
- Measure tail latency, useful throughput, energy, cooling, and utilization—not only peak rate.
- Record compiler, runtime, driver, firmware, and library versions.
- Distinguish estimated, prototype, available, and product evidence.
- Preserve raw benchmark results and submission rules; do not compare incomparable scenarios.

## Practitioner skill map and comparison frame

Hardware practitioners move between architecture, compiler/runtime, and application behavior. They need enough model knowledge to identify the real bottleneck, enough systems knowledge to measure it end to end, and enough measurement discipline to distinguish an estimate from a product result. A useful review asks: what bytes move, where do they move, how often do they synchronize, what quality is lost, and which software layer must change for the design to work?

Compare arithmetic formats, sparsity, memory hierarchy, and accelerator designs only after fixing the workload and quality boundary. Record whether the number is a kernel rate, device rate, board rate, or complete service result; whether power includes host, memory, cooling, and idle overhead; and whether the software stack is production-ready. A lower-precision design can win on memory traffic but lose on calibration or unsupported operators. A large on-chip memory can help one sequence-length distribution and hurt cost or flexibility elsewhere.

**Worked example:** two accelerators may both run the same language model at the same output quality, but one reports maximum tokens per second with a short prompt while the other reports p99 end-to-end latency at long context. Those numbers cannot be ranked. Re-run the comparison under a common prompt/output distribution, concurrency, quality threshold, and system boundary.

**Diagnostic failure case:** a modeled mixed-signal result predicts excellent energy efficiency, but the deployed system spends most of its time moving data and waiting for unsupported kernels. The correct conclusion is that the design is promising at the modeled layer; product value remains unproven until the compiler, memory, thermal, and application path are measured.

## Evidence comparison snapshot

| Approach | Task/data or condition | Metric/outcome | What the evidence supports | What it does not support |
|---|---|---|---|---|
| Lower precision | Fixed model, calibration set, and quality threshold | Accuracy/quality delta, memory, latency, energy | A conditional efficiency win when quality holds | Peak arithmetic rate as a complete system result |
| Sparsity/dataflow co-design | Model structure and supported kernels are fixed | Useful throughput, utilization, memory traffic | Gains where the stack exploits the structure | Benefit for dense or unsupported workloads |
| Near-memory/mixed-signal | Modeled, prototype, or board boundary is stated | Estimated/measured energy and throughput | Design-space promise at the stated layer | Product/fleet behavior without system measurement |
| Benchmark suite | Common scenario, dataset, quality target, and rules | Comparable latency/throughput/power metrics | Fairer cross-system evidence under the benchmark | Universal customer workload ranking |

## What the repository demonstrates

The existing hardware and accelerator research covers arithmetic, memory/data movement, edge systems, compiler/kernel concerns, and provider diversity. It supplies source material and job evidence. It does not authorize or claim a new hardware experiment under this research-only assignment.

## Reading path and open questions

- Inspect the existing hardware checkpoints and evidence files referenced by the index.
- Read [MLPerf Inference methodology](https://mlcommons.org/working-groups/benchmarks/inference/) and [scenario/metric guidance](https://mlcommons.org/benchmarks/inference-edge/).
- Compare product results with the [official rules](https://github.com/mlcommons/inference_policies/blob/master/inference_rules.adoc).

Open questions: how should mixed-signal and near-memory claims be normalized against digital systems; what system boundary best reflects customer energy/cost; and how can compiler maturity and model quality be represented in a hardware comparison?

## Claims requiring ledger support

- `T08-C01`: Accelerator comparisons are meaningful only at a common workload, quality, and system boundary. **Label:** benchmark methodology and practice synthesis.
- `T08-C02`: Memory and data movement can dominate arithmetic improvements. **Label:** systems research synthesis.
- `T08-C03`: Modeled, board/prototype, and product evidence must remain separate. **Label:** evidence-method requirement.
