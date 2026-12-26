# JF06 Conversion Playbook: GPU Kernels, Compilers & Training Infra Engineer

> **Target Track:** `JF06 · GPU Kernels, Compilers & Training Infra`  
> **Core Mandate:** Squeeze maximum hardware utilization (MFU/HBU) out of GPU clusters—writing fused Triton/CUDA/CUTLASS kernels, optimizing `torch.compile`/MLIR/TensorRT-LLM compiler passes, overlapping NCCL collective communication with compute, and eliminating stragglers across multi-node training and high-throughput inference fleets.

---

## 1. Exact Market Demand & Verified USD Base Band

Grounded in our December 26, 2026 live three-corpus sweep (`fortune-1000-ai-jobs`, `all-market-ai-jobs`, `ai-market-intelligence-atlas`):

- **Market Share:** Scarce, high-barrier systems specialty powering GPU clouds, AI chipmakers, inference-engine startups, and frontier training clusters.
- **Observed USD Base:** **`$170k–$300k+` senior/staff USD base range** (with top staff/principal packages at NVIDIA, Nebius, and frontier infra teams exceeding `$300k` base plus high-upside equity).
- **Why Enterprises Pay a Premium:** On a 1,024-GPU H100/B200 cluster costing `$2M–$4M/month`, lifting Model FLOPs Utilization (MFU) from `38%` to `50%` or cutting decode memory-bandwidth overhead by `25%` saves millions of dollars per quarter—meaning a single kernel/compiler engineer can pay for their entire team's compensation ten times over.
- **Verified Live Employers & Bands Observed:**
  - **Nebius** — *Sr. Systems SWE, GPU Compute & Distributed Training Infra* (`$170,000–$300,000` base)
  - **NVIDIA** — *Senior/Staff CUDA Kernel, CUTLASS & TensorRT-LLM Compiler Engineer* (`$185,000–$310,000+` base)
  - **Fireworks AI / Together AI / Baseten** — *Inference Kernel & Serving Performance Engineer* (`$190,000–$290,000` base)
  - **Modular / Crusoe / CoreWeave** — *ML Compiler (MLIR/LLVM) & GPU Cluster Systems Engineer*
  - **Frontier Labs & Hyperscalers** — *Training Infra, NCCL Collective & PyTorch Inductor Teams*
- **Core Stack Required:** CUDA C++, Triton, CUTLASS/CuTe, PTX/SASS inspection, Nsight Compute (`ncu`) & Nsight Systems (`nsys`), PyTorch `torch.compile` / TorchInductor / MLIR, NCCL (`AllReduce`, `ReduceScatter`, `AllGather`, `AllToAll`), NVLink/NVSwitch & RoCE/InfiniBand RDMA, FlashAttention/FlashDecoding, FP8/INT4 quantized GEMM kernels, and Slurm/Kubernetes GPU health checks.

---

## 2. Tailored 1-Page Resume Structure & Bullet Blueprints

### Recommended 1-Page Layout
1. **Header (3 lines):** Name, Role Title (`Staff / Senior GPU Kernel, Compiler & Training Infra Engineer`), GitHub, Live Roofline & Profiling Studio URL (`https://mehtama1234.github.io/ai-engineering-portfolio/roofline.html`), Email.
2. **Summary (2 lines max):** Lead with hardware-efficiency numbers—roofline bottleneck analysis (compute vs. HBM bandwidth), fused Triton/CUDA kernel optimization, distributed communication-compute overlap, and cluster reliability.
3. **Systems, Kernel & Compiler Stack (3 compact lines):**
   - *Kernels & Hardware:* CUDA C++, Triton, CUTLASS/CuTe, Tensor Cores (BF16/FP8/INT8), Warp specialization, Shared Memory bank-conflict elimination, `ncu`/`nsys` profiling.
   - *Compilers & Runtime:* PyTorch `torch.compile`/Inductor, Triton IR, MLIR/LLVM, CUDA Graphs, TensorRT-LLM, vLLM/SGLang custom ops.
   - *Distributed & Cluster Infra:* NCCL collectives, 3D parallelism (TP/PP/DP/CP/EP), NVLink/InfiniBand overlap, RDMA diagnostics, automated Xid/GPU-health eviction.
4. **Selected Performance & Infrastructure Systems (60% of page):** Lead with `inferlens-bench` (roofline & KV-cache memory planner + async SSE profiler), `dataforge-align` (reproducible GPU training manifests & data-loader bottlenecks), and `ai-platform-mesh` (low-overhead serving control plane).
5. **Education & Verification Artifacts (10% of page):** Degree + link to 31-receipt Command Center, Roofline Studio, and 7/7 Green CI repos.

### Quantified Bullet Blueprints (Mapped to Flagship Repos)

- **`inferlens-bench` (Primary Proof — Roofline Modeling, KV-Cache Bandwidth & Serving Profiling):**
  - *Blueprint:* "Built `inferlens-bench` (`20` automated tests), an analytical GPU roofline and KV-cache capacity planner paired with an async SSE TTFT/ITL profiler that separates compute-bound prefill from HBM-bandwidth-bound decode and validates FP8/INT8/AWQ memory envelopes across vLLM/SGLang serving tiers."
  - *Why it converts:* Immediately demonstrates roofline literacy—the #1 filter used by NVIDIA, Nebius, and inference-engine teams to separate real systems engineers from high-level framework users.
- **`dataforge-align` (Secondary Proof — Training Pipeline Throughput & Reproducible GPU Manifests):**
  - *Blueprint:* "Engineered `dataforge-align` (`21` tests) with deterministic data-sharding, exact + MinHash/LSH deduplication, and reproducible TRL/PEFT GPU training manifests so distributed training jobs avoid host-side dataloader stalls and benchmark leakage."
- **`ai-platform-mesh` (Secondary Proof — Low-Latency Serving Plane & Automated Failover):**
  - *Blueprint:* "Designed `ai-platform-mesh` (`93+` tests, `PASS_RELEASE 24/24`), a production inference control plane maintaining `p95 ~41 ms` gateway overhead and `0` dropped requests during mid-load HTTP `503` upstream node failures via EWMA latency routing and circuit-breaker eviction."
- **Quantified Kernel/Compiler Project Bullet (Template to Pair With Portfolio):**
  - *Blueprint:* "Fused RMSNorm + Residual Add + FP8 dynamic quantization in Triton, cutting HBM traffic by `2.6x` and reducing end-to-end 70B decode ITL by `14%` on H100 SXM5 as verified via `ncu` DRAM-throughput counters and numerical parity tests (`max_abs_err < 1e-3`)."

---

## 3. Three System-Design & War-Room Interview Drills

### Drill 1: Roofline Analysis & Fused Triton/CUDA Kernel Design for GQA Decode Attention (45 min)
- **Prompt:** "You are optimizing single-batch and small-batch decode (`batch=8`, `seq_len=32,768`) for a 70B GQA model (`64` query heads, `8` KV heads, `head_dim=128`, FP16) on an NVIDIA H100 SXM5 (`989 TFLOPS` FP16 Tensor Core, `3.35 TB/s` HBM3 bandwidth). Calculate the arithmetic intensity, prove whether decode is compute- or memory-bound, and design a fused kernel strategy to approach the hardware ceiling."
- **Concrete Grading Rubric:**
  - *Exact Roofline & Arithmetic Intensity Math (30%):* Computes H100 ridge point (`989e12 / 3.35e12 ≈ 295 FLOPs/byte`). Shows that for decode attention, each KV element (`2 bytes`) is read once per KV head and shared across `8` GQA query heads (`8 * 2 FLOPs = 16 FLOPs` per `2 bytes` = `8 FLOPs/byte`), proving decode is deeply **HBM-bandwidth-bound** (`8 << 295`).
  - *Kernel Fusion & Parallelism Strategy (30%):* Proposes **FlashDecoding / Split-K across sequence length** so long `32k` KV caches saturate all 132 H100 SMs instead of starving the GPU with only `batch * kv_heads = 64` thread blocks; fuses online softmax (`log-sum-exp` rescaling) across splits with a lightweight final reduction kernel.
  - *Memory Hierarchy & Quantization (25%):* Uses asynchronous TMA / `cp.async` loads into SRAM/shared memory, avoids bank conflicts, aligns vectorized `128-bit` loads (`float4`), and quantifies the `2x` bandwidth win from **FP8 KV-cache** (halving bytes read per token).
  - *Verification & Profiling Plan (15%):* Validates numerical parity against FP32 reference (`atol/rtol` across edge sequence lengths and masks) and measures achieved `% of Peak HBM Bandwidth` via `ncu` (`dram__throughput.avg.pct_of_peak_sustained_elapsed`), targeting `> 75–85%` of `3.35 TB/s`.
- **Strong-Hire Signals:**
  - Immediately spots the **SM under-occupancy trap** when `batch * num_kv_heads < num_SMs` (64 blocks on 132 SMs = >50% of the GPU idle) and solves it with Split-K / FlashDecoding.
  - Connects the kernel design directly to **CUDA Graphs** to eliminate Python/CPU kernel-launch overhead (`~5–15 µs` per op) during small-batch decode.

### Drill 2: War-Room — Multi-Node 256-GPU Training MFU Dropped from 49% to 27% After Scaling from 64 GPUs (45 min)
- **Prompt:** "Your 3D-parallel (TP=8, PP=4, DP=8) training run hits `49%` MFU on 64xH100s. When scaled to 256xH100s (DP=32), MFU collapses to `27%` and step time doubles with erratic spikes every 12–15 steps. Diagnose the bottleneck using `nsys` and cluster telemetry, and restore MFU > 45%."
- **Concrete Grading Rubric:**
  - *Timeline & Trace Triage (`nsys`) (30%):* Opens an `nsys` trace to separate **compute bubbles**, **exposed NCCL collective stalls** (`AllReduce`/`ReduceScatter`/`AllGather`), **host/dataloader gaps**, and **straggler rank skew** (one slow node holding 255 ranks at the barrier).
  - *Communication-Compute Overlap & Topology (30%):* Checks whether TP=8 stays strictly intra-node over NVLink (`900 GB/s`) while DP/PP cross InfiniBand/RoCE (`400 Gbps/NIC`), verifies `NCCL_IB_HCA` / Rail-optimized topology and GPUDirect RDMA, and overlaps DP `ReduceScatter` / `AllGather` with backward/forward micro-batches (FSDP2/Megatron bucketed overlap).
  - *Straggler & Silent Hardware Degradation (25%):* Investigates the erratic 12–15 step spikes—thermal throttling, PCIe/IB link flaps (`ibstat` / PFC pauses / ECN congestion), ECC memory remapping, or synchronous checkpoint/dataloader stalls on a single degraded node.
  - *Permanent Cluster Guardrails (15%):* Implements pre-flight `nccl-tests` (`all_reduce_perf`) ring/node bisection sweeps, automated DCGM health checks + node cordoning on Xid/IB errors, and asynchronous checkpointing to local NVMe before object-store flush.
- **Strong-Hire Signals:**
  - Knows to check **straggler rank variance** first—one degraded InfiniBand HCA or throttled GPU in a synchronous 256-GPU ring drags the entire fleet down to its speed.
  - Distinguishes **pipeline-parallel (PP) bubble fraction** `(p - 1) / (m + p - 1)` from **DP communication exposure** and suggests interleaved 1F1B / ZeroBubble scheduling when PP bubbles dominate.

### Drill 3: Compiler Pass & Kernel Fusion Review — Fixing a `torch.compile` Graph-Break & Regressing Custom Op (45 min)
- **Prompt:** "Your team enabled `torch.compile(mode='reduce-overhead')` on a multimodal serving model, expecting a 2x speedup. Instead, cold-start compilation takes 18 minutes, runtime is 12% slower than eager mode, and GPU memory jumped by 9 GB. Walk through how you debug and fix it."
- **Concrete Grading Rubric:**
  - *Graph-Break & Recompilation Diagnosis (35%):* Runs `TORCH_LOGS="graph_breaks,recompiles,guards"` to uncover data-dependent control flow (`.item()`, dynamic Python branches) and un-marked dynamic shapes (`seq_len`, `batch_size`) causing constant recompilation and shattering the graph into tiny fragments.
  - *CUDA Graph & Memory Overhead Analysis (25%):* Explains why `reduce-overhead` (which wraps regions in CUDA Graphs) blows up memory by `+9 GB` when dynamic shapes create dozens of separate CUDA Graph memory pools, and switches to **bucketing + `mark_dynamic`** or explicit CUDA Graph capture on fixed padded shapes.
  - *Custom Op & Fusion Inspection (25%):* Inspects generated Triton kernels (`TORCH_COMPILE_DEBUG=1`) to spot accidental epilogue de-fusion, layout thrashing (contiguous copies), or un-registered custom ops blocking Inductor fusion; registers clean `torch.library.custom_op` with meta/fake-tensor kernels.
  - *Production Rollout Hygiene (15%):* Implements ahead-of-time (AOTInductor) or warm-cache compilation artifacts in container builds so cold starts drop from 18 minutes to seconds, gated by `inferlens-bench` p95 latency and VRAM checks in CI.
- **Strong-Hire Signals:**
  - Immediately links `+9 GB VRAM` + `reduce-overhead` to **CUDA Graph pool proliferation across unbucketed dynamic input shapes**.

---

## 4. Red Flags & Common Failure Modes

| Failure Mode | How Interviewers Catch It | How to Counter It |
|---|---|---|
| **Optimizing FLOPs on a memory-bound kernel** | Candidate tries to speed up decode GEMV or LayerNorm by reducing math ops while leaving HBM reads unchanged. | Always compute arithmetic intensity first (`FLOPs / Byte`) against the GPU ridge point (`inferlens-bench`); fuse elementwise ops to eliminate intermediate HBM round-trips. |
| **Benchmarking GPU kernels without synchronization or warmup** | Candidate times `torch.matmul` using wall-clock `time.time()` without `torch.cuda.synchronize()` or L2 cache flush. | Use `torch.cuda.Event(enable_timing=True)`, warmup passes, L2 cache clearing between runs, and verify with `ncu` kernel duration. |
| **Ignoring numerical drift in FP8/BF16 fusion** | Candidate fuses softmax or RMSNorm in FP16 without FP32 accumulation, causing silent NaNs or accuracy drops. | Accumulate reductions (`sum`, `max`, `mean`, `var`) in FP32 inside registers and enforce `max_abs_err` / cosine-similarity tests against FP32 reference. |
| **Treating multi-node slowdowns as pure model-code bugs** | Candidate rewrites PyTorch layers while ignoring a single flapping InfiniBand port or thermally throttled GPU. | Run `nccl-tests` pairwise/all-reduce bisection and DCGM hardware telemetry before touching model code. |
| **Shipping unprofiled `torch.compile` into dynamic-shape serving** | Candidate enables default `torch.compile` and triggers latency spikes on every unseen prompt length. | Use explicit shape bucketing, `mark_dynamic`, `TORCH_LOGS=recompiles` audits, and pre-warmed AOT/CUDA-Graph caches. |
