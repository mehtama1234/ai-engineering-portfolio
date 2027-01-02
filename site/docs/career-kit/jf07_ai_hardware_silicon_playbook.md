# JF07 Conversion Playbook: AI Hardware & Custom Silicon Architect

> **Target Track:** `JF07 · AI Hardware & Custom Silicon`  
> **Core Mandate:** Co-design next-generation AI accelerators (GPUs, TPUs, ASICs, chiplets)—translating transformer, MoE, and state-space workloads into microarchitectural specs across systolic arrays, on-chip SRAM scratchpads, HBM3e/HBM4 memory controllers, UCIe/SerDes scale-up fabrics, and hardware-aware low-precision numerics (FP8/MXFP6/MXFP4/INT4).

---

## 1. Exact Market Demand & Verified USD Base Band

Grounded in our December 26, 2026 live three-corpus sweep (`fortune-1000-ai-jobs`, `all-market-ai-jobs`, `ai-market-intelligence-atlas`):

- **Market Share:** High-barrier, deep-moat engineering track spanning silicon leaders, hyperscaler custom-ASIC programs, and well-funded AI accelerator startups.
- **Observed USD Base:** **`$190k–$300k+` senior/staff/principal USD base band** (with total compensation at top silicon and hyperscaler ASIC orgs frequently reaching `$350k–$600k+` with RSU packages).
- **Why Enterprises Pay a Premium:** A single tape-out on a 3nm/2nm node with CoWoS/HBM3e packaging costs `$50M–$150M+` and takes 18–24 months. Hardware-software co-design architects who catch memory-bandwidth bottlenecks, collective-communication imbalances, or numerical precision cliff edges *in simulation before RTL freeze* protect hundreds of millions in capex and determine whether an accelerator wins or dies in production data centers.
- **Verified Live Employers & Bands Observed:**
  - **NVIDIA** — *Senior/Principal GPU Architecture & Performance Modeling Engineer* (`$200,000–$320,000+` base)
  - **AMD (Instinct) / Broadcom (Custom AI XPU)** — *AI Silicon Architect & Memory Subsystem Engineer* (`$190,000–$295,000` base)
  - **Google (TPU) / AWS (Trainium & Inferentia) / Meta (MTIA)** — *ML Hardware-Software Co-Design Architect* (`$195,000–$310,000` base)
  - **Groq / Cerebras / Tenstorrent / MatX / Etched** — *Accelerator Microarchitecture, RTL & Compiler Co-Design* (`$190,000–$300,000+` base)
- **Core Stack Required:** SystemVerilog / Verilog / Chisel RTL, C++ cycle-accurate & roofline performance simulators, systolic array & SIMD/vector microarchitecture, SRAM banking & DMA/double-buffering, HBM3e/HBM4 & LPDDR5X controllers, UCIe chiplet die-to-die & PCIe Gen6/CXL/SerDes scale-up fabrics, OCP Microscaling (MXFP8/MXFP6/MXFP4) numerics, power/area (PPA) modeling, and MLIR/compiler lowering co-design.

---

## 2. Tailored 1-Page Resume Structure & Bullet Blueprints

### Recommended 1-Page Layout
1. **Header (3 lines):** Name, Role Title (`Staff / Senior AI Hardware & Silicon Co-Design Architect`), GitHub, Live Roofline & Accelerator Capacity Studio URL (`https://mehtama1234.github.io/ai-engineering-portfolio/roofline.html`), Email.
2. **Summary (2 lines max):** Lead with workload-to-silicon modeling (transformer prefill/decode rooflines, KV-cache HBM pressure, scale-up fabric sizing), RTL/microarchitecture or cycle-accurate modeling, and low-precision numerics co-design (FP8/MXFP4/INT4).
3. **Silicon & Co-Design Stack (3 compact lines):**
   - *Architecture & Modeling:* Roofline & cycle-accurate C++/Python simulators, systolic arrays, vector/SFU units, SRAM scratchpad double-buffering, PPA (perf/watt/mm²) tradeoff analysis.
   - *Memory & Interconnects:* HBM3e/HBM4 bandwidth & capacity sizing, KV-cache footprint modeling, UCIe chiplet fabrics, NVLink/Ethernet/SerDes scale-up topologies, collective latency modeling.
   - *Numerics & Software Stack:* FP8 (E4M3/E5M2), OCP MXFP6/MXFP4, INT4/AWQ quantization accuracy parity, SystemVerilog/RTL verification, MLIR/Triton lowering constraints.
4. **Selected Co-Design & Workload Modeling Systems (60% of page):** Lead with `inferlens-bench` (analytical roofline, KV-cache memory envelope, and quantization capacity planner), backed by `dataforge-align` (quantization/alignment calibration hygiene) and `ai-platform-mesh` (multi-accelerator serving economics & FinOps TCO).
5. **Patents, Publications & Verification Artifacts (10% of page):** Degree/patents + link to 31-receipt Command Center, Roofline Studio, and 7/7 Green CI repos.

### Quantified Bullet Blueprints (Mapped to Flagship Repos)

- **`inferlens-bench` (Primary Proof — Workload Roofline, HBM Bandwidth & Quantization Envelopes):**
  - *Blueprint:* "Built `inferlens-bench` (`20` automated tests), an analytical accelerator roofline and KV-cache memory-envelope planner paired with an async SSE TTFT/ITL profiler that maps transformer prefill/decode arithmetic intensity against compute FLOPs, HBM bandwidth, and FP8/INT8/AWQ capacity limits."
  - *Why it converts:* Silicon architecture loops open with workload modeling—proving you can derive exact `FLOPs/byte`, KV-cache pressure, and TTFT/ITL ceilings directly from model dimensions shows immediate co-design fluency.
- **`dataforge-align` (Secondary Proof — Hardware-Aware Quantization & Calibration Verification):**
  - *Blueprint:* "Engineered `dataforge-align` (`21` tests) with exact + MinHash/LSH deduplication and 8/13-gram leakage quarantine to build clean calibration and holdout sets for verifying low-precision (FP8/INT4) accuracy parity before locking hardware numeric formats."
- **`ai-platform-mesh` (Secondary Proof — Cluster-Level TCO & Multi-Tier Accelerator Routing):**
  - *Blueprint:* "Architected `ai-platform-mesh` (`93+` tests, `PASS_RELEASE 24/24`) with per-tenant FinOps token metering, latency-weighted failover, and shadow replay (`replay_runs`) to evaluate total-cost-of-ownership (`$/1M tokens` and `tokens/sec/watt`) across heterogeneous serving tiers."
- **Hardware/RTL Co-Design Project Bullet (Template to Pair With Portfolio):**
  - *Blueprint:* "Modeled a 128×128 weight-stationary systolic array with FP8/MXFP4 MACs and 64 MB banked SRAM scratchpad in a cycle-accurate C++ simulator, showing that doubling DMA double-buffer prefetch depth cut MoE decode stall cycles by `31%` at `< 4%` die-area overhead."

---

## 3. Three System-Design & War-Room Interview Drills

### Drill 1: Architectural Spec for a Next-Gen Inference ASIC Serving 100B+ MoE & Long-Context Models (45 min)
- **Prompt:** "You are the lead architect defining a 3nm inference-first AI accelerator (TDP `600W`, reticle-limit chiplet package) targeting 2027 MoE models (e.g., 200B total / 20B active params) at 32k–128k context. Balance die area, HBM3e stacks, on-chip SRAM, compute TFLOPS (FP8/MXFP4), and scale-up interconnect bandwidth."
- **Concrete Grading Rubric:**
  - *Workload-Driven Compute vs. Bandwidth Balance (30%):* Separates prefill (high arithmetic intensity, favors dense FP8/MXFP4 systolic TFLOPS) from MoE decode (tiny active-batch arithmetic intensity + huge total-weight/KV-cache footprint, strictly **HBM-bandwidth and HBM-capacity bound**). Sizes HBM3e stacks (e.g., 6–8 stacks = `192–288 GB`, `6–8 TB/s`) before overspending die area on unusable peak FLOPs.
  - *Memory Hierarchy & Dataflow (25%):* Sizes on-chip SRAM scratchpads to hold active tiles, KV-cache working sets, and softmax/RMSNorm intermediates with explicit DMA double-buffering so HBM loads overlap systolic compute; avoids coherent cache-tag overhead where deterministic compiler-managed DMA wins.
  - *Scale-Up Fabric & MoE All-to-All Sizing (25%):* Calculates MoE Expert Parallelism (`EP`) `All-to-All` token dispatch bandwidth and Tensor Parallelism (`TP`) `AllReduce` latency; sizes UCIe die-to-die links (intra-package) and high-radix SerDes/optical scale-up ports (inter-package, e.g., `>= 900 GB/s` bidirectional) so communication doesn't stall decode.
  - *Numerics & PPA Realism (20%):* Selects OCP **MXFP4 / FP8** block-scaled formats (shared 8-bit exponent per 32 elements) to halve HBM weight traffic with minimal accuracy loss, budgets power across HBM PHY (~20–25%), SerDes (~15–20%), SRAM, and MAC arrays within the `600W` TDP envelope.
- **Strong-Hire Signals:**
  - Explicitly notes that **Special Function Units (SFU: exp, rsqrt, gelu/silu) and FP32 accumulators** become a hidden bottleneck when FP8/MXFP4 MAC throughput quadruples while SFU throughput stays flat.
  - Frames the final architecture in **tokens/sec/watt** and **tokens/sec/dollar (TCO)** rather than headline peak TFLOPS.

### Drill 2: War-Room — Pre-Silicon Cycle-Accurate Sim Shows Only 22% MAC Utilization on 70B Prefill & MoE Decode (45 min)
- **Prompt:** "RTL freeze is 10 weeks away. Your cycle-accurate simulator reports `78%` MAC utilization on synthetic dense GEMMs (`4096×4096`), but only `22%` utilization on real 70B transformer prefill with FlashAttention and `11%` on MoE decode. Diagnose the microarchitectural bottlenecks and propose fixes that fit before freeze."
- **Concrete Grading Rubric:**
  - *Stall Breakdown Methodology (30%):* Breaks down every non-busy MAC cycle into exact buckets: HBM latency/bandwidth stalls, SRAM bank conflicts, SFU/vector pipeline stalls (softmax `exp`/`sum`), un-overlapped barrier syncs, and tail-tile padding waste on non-multiple-of-128 dimensions.
  - *FlashAttention & SFU Bottleneck Fix (25%):* Identifies that FlashAttention alternates short GEMMs (`QK^T`, `PV`) with vector-heavy online softmax; if the vector/SFU pipe cannot overlap with the systolic array, MACs sit idle waiting for softmax rescaling. Proposes decoupled async queues between matrix and vector engines plus doubled `exp2` SFU lanes.
  - *MoE Irregularity & Gathering Fix (25%):* Recognizes that MoE routing produces uneven, small per-expert token counts (`M = 4..32`), causing massive padding waste on large `128×128` arrays and uncoalesced HBM reads. Proposes sub-tile/split-array execution (`32×32` slices), hardware gather/scatter DMA descriptors, and grouped-GEMM command queues.
  - *Co-Design Scope Discipline (20%):* Separates **pre-freeze RTL must-haves** (hardware gather DMA, async matrix-vector sync FIFOs, SRAM banking) from **post-tapeout compiler/runtime fixes** (grouped-GEMM padding, expert-capacity balancing) so schedule risk stays controlled.
- **Strong-Hire Signals:**
  - Immediately questions **matrix-to-vector ratio** and **command-processor launch latency**—two classic reasons chips ace dense GEMM benchmarks but crawl on real transformer graphs.

### Drill 3: Hardware-Aware Quantization & Numerics Co-Design — MXFP4 vs. FP8 Activation Outliers (45 min)
- **Prompt:** "Hardware wants to replace half the FP8 MAC area with MXFP4 (4-bit block-scaled floating point) to double effective decode throughput and cut weight HBM traffic 2x. The ML team warns that activation outliers in LayerNorm/SwiGLU layers destroy reasoning and tool-calling accuracy in 4-bit. Design the hardware-software co-design solution."
- **Concrete Grading Rubric:**
  - *Root Cause of Quantization Collapse (25%):* Explains **channel-wise activation outliers** (massive magnitude spikes in specific hidden channels) that blow up per-tensor or coarse-block dynamic range, crushing normal values to zero in 4-bit mantissas.
  - *Hardware Numeric Primitives (30%):* Evaluates fine-grained block scaling (OCP **MXFP4** with shared E8M0 scale per 32 elements, or NVIDIA NVFP4 with 16-element blocks + FP8 scales), hardware-fused **online Hadamard / rotation transforms** or per-channel scaling in the DMA/vector epilogue, and mixed-precision fallback (`W4A8`: MXFP4 weights × FP8 activations with FP32 accumulation).
  - *Software & Calibration Verification (25%):* Designs a contamination-free calibration & accuracy-parity harness (`dataforge-align` + `vericite-rag` structured-output/tool-calling checks) testing worst-case reasoning and JSON-schema validity, not just WikiText perplexity.
  - *Area/Power Tradeoff Justification (20%):* Quantifies the area/power cost of fine-grained scale-factor decompression + `W4A8` vs. `W4A4` datapaths, proving net `tokens/sec/watt` gain across both prefill and decode.
- **Strong-Hire Signals:**
  - Explicitly distinguishes **W4A8** (4-bit weights dequantized on-the-fly in registers/SRAM to FP8—solves memory-bound decode with minimal accuracy risk) from **W4A4** (4-bit weights and activations—needed for compute-bound prefill, far harder numerically).

---

## 4. Red Flags & Common Failure Modes

| Failure Mode | How Interviewers Catch It | How to Counter It |
|---|---|---|
| **Designing for peak TFLOPS instead of real workload rooflines** | Candidate packs 2x more MACs onto a chip without scaling HBM bandwidth, SRAM, or scale-up SerDes. | Anchor every architectural decision to `FLOPs/byte`, KV-cache capacity, and real prefill/decode roofline ceilings (`inferlens-bench`). |
| **Ignoring the compiler and software lowering burden** | Candidate invents a custom exotic memory layout or irregular sparsity mode that compilers cannot schedule reliably. | Co-design clean ISA/DMA primitives with the MLIR/Triton compiler team from day one; validate on end-to-end transformer graphs, not isolated microbenchmarks. |
| **Under-sizing SFU/vector units relative to low-precision MACs** | Candidate quadruples FP4/FP8 matrix throughput while leaving softmax/RMSNorm/RoPE vector pipelines unchanged. | Budget explicit matrix-to-vector ratios and asynchronous overlap queues so FlashAttention and activation functions never starve the systolic array. |
| **Validating 4-bit numerics only on perplexity** | Candidate claims MXFP4/INT4 "loses only 0.05 PPL" while tool-calling JSON accuracy or long-chain math drops 12%. | Gate every hardware numeric format on deterministic downstream reasoning, citation, and structured-output suites (`dataforge-align`, `vericite-rag`). |
| **Omitting packaging, power, and TCO constraints** | Candidate proposes 12 HBM stacks and 200 MB SRAM without checking reticle limits, CoWoS interposer area, or TDP. | Express every architectural proposal with explicit power (`W`), area (`mm²`), and cluster-level `tokens/sec/watt` & `$/1M tokens` budgets. |
