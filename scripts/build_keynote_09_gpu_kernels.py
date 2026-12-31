"""Build zero-CDN, Ink-and-Paper 12-slide visual keynote deck for Keynote 9: GPU Kernels, Compilers & Mega-Clusters."""
from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_HTML = REPO_ROOT / "docs" / "keynotes" / "09_gpu_kernels_compilers_megaclusters_deck.html"


def build_html() -> str:
    return """<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Keynote 9: GPU Kernels, Compilers &amp; Mega-Cluster Training Infrastructure</title>
<style>
  :root {
    --paper: #f3ede2; --card: #fbf7f0; --sand: #ece4d5; --ink: #2b2622;
    --muted: #5a5047; --espresso: #3a2e26; --rule: #d5cbb9; --rust: #9a4a22;
    --rust-soft: rgba(154, 74, 34, 0.10);
    --serif: Georgia, "Times New Roman", serif;
    --sans: "Segoe UI", system-ui, -apple-system, sans-serif;
    --mono: ui-monospace, "Cascadia Code", Consolas, monospace;
  }
  [data-theme="dark"] {
    --paper: #1c1815; --card: #26211d; --sand: #322b25; --ink: #f3ede2;
    --muted: #bfb4a4; --espresso: #e6dccb; --rule: #463d35; --rust: #d97848;
    --rust-soft: rgba(217, 120, 72, 0.14);
  }
  * { box-sizing: border-box; }
  html, body { margin: 0; padding: 0; background: var(--paper); color: var(--ink); font-family: var(--serif); font-size: 16px; line-height: 1.5; }
  a { color: var(--rust); text-decoration: none; border-bottom: 1px solid currentColor; }
  .topbar { position: sticky; top: 0; z-index: 40; height: 48px; padding: 0 20px; background: var(--card); border-bottom: 1px solid var(--rule); display: flex; align-items: center; justify-content: space-between; gap: 12px; font-family: var(--sans); font-size: 14px; }
  .topbar-left, .topbar-right { display: flex; align-items: center; gap: 10px; }
  .brand { font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; font-size: 13px; color: var(--ink); border: 0; }
  .step-pill { font-family: var(--mono); font-size: 13px; color: var(--muted); padding: 3px 10px; border: 1px solid var(--rule); border-radius: 999px; background: var(--paper); }
  .btn { min-height: 36px; padding: 0 12px; font-family: var(--sans); font-size: 13px; font-weight: 600; background: var(--paper); color: var(--ink); border: 1px solid var(--rule); border-radius: 4px; cursor: pointer; display: inline-flex; align-items: center; }
  .btn:hover { background: var(--sand); }
  .btn-accent { background: var(--rust); color: #fbf7f0; border-color: var(--rust); }
  .progress-track { height: 3px; background: var(--sand); width: 100%; }
  .progress-fill { height: 100%; background: var(--rust); width: 8.33%; transition: width 220ms ease; }
  .stage { max-width: 1220px; margin: 22px auto 90px; padding: 0 20px; }
  .slide { display: none; background: var(--card); border: 1px solid var(--rule); border-top: 3px double var(--ink); border-bottom: 3px double var(--ink); padding: 36px 44px 34px; min-height: 640px; box-shadow: 0 8px 28px rgba(43, 38, 34, 0.06); }
  .slide.active { display: flex; flex-direction: column; justify-content: space-between; gap: 22px; }
  .kicker { font-family: var(--sans); font-size: 13px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.1em; color: var(--muted); display: flex; justify-content: space-between; border-bottom: 1px solid var(--rule); padding-bottom: 10px; }
  .kicker .tag { color: var(--rust); }
  h1, h2 { font-family: var(--serif); font-weight: 700; margin: 10px 0 8px; line-height: 1.15; color: var(--ink); }
  h1 { font-size: clamp(30px, 3.6vw, 44px); }
  h2 { font-size: clamp(24px, 2.8vw, 34px); }
  h1 em, h2 em { font-style: italic; font-weight: 400; color: var(--rust); }
  .lead { font-size: 18px; color: var(--muted); margin: 0 0 8px; max-width: 82ch; }
  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
  .grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }
  .grid-4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }
  .panel { background: var(--paper); border: 1px solid var(--rule); padding: 18px 20px; border-radius: 4px; }
  .panel-accent { border-left: 4px solid var(--rust); }
  .panel-dashed { border: 1.5px dashed var(--muted); }
  .panel-double { border: 3px double var(--rust); background: var(--rust-soft); }
  .panel h3 { font-family: var(--sans); font-size: 14px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; margin: 0 0 8px; color: var(--espresso); }
  .panel p, .panel li { font-size: 15px; margin: 0 0 6px; color: var(--ink); }
  .panel ul { margin: 6px 0 0; padding-left: 18px; }
  .kpi-num { font-family: var(--mono); font-size: 28px; font-weight: 700; color: var(--ink); line-height: 1.1; }
  .kpi-num.accent { color: var(--rust); }
  .kpi-lbl { font-family: var(--sans); font-size: 13px; color: var(--muted); margin-top: 4px; }
  .svg-frame { background: var(--paper); border: 1px solid var(--rule); border-radius: 4px; padding: 14px; width: 100%; overflow-x: auto; }
  .svg-frame svg { width: 100%; height: auto; display: block; }
  table { width: 100%; border-collapse: collapse; font-size: 14px; }
  th, td { text-align: left; padding: 9px 11px; border-bottom: 1px solid var(--rule); vertical-align: top; }
  th { font-family: var(--sans); font-size: 12px; text-transform: uppercase; color: var(--muted); background: var(--sand); }
  .mono { font-family: var(--mono); font-size: 13px; }
  .slide-foot { display: flex; justify-content: space-between; border-top: 1px solid var(--rule); padding-top: 10px; font-family: var(--sans); font-size: 13px; color: var(--muted); }
  .dock { position: fixed; bottom: 0; left: 0; right: 0; z-index: 40; background: var(--card); border-top: 1px solid var(--rule); padding: 8px 20px; display: flex; align-items: center; justify-content: space-between; font-family: var(--sans); }
  .dots { display: flex; gap: 6px; }
  .dot { min-width: 34px; min-height: 34px; border-radius: 4px; border: 1px solid var(--rule); background: var(--paper); color: var(--muted); font-family: var(--mono); font-size: 13px; cursor: pointer; }
  .dot.active { background: var(--rust); color: #fbf7f0; border-color: var(--rust); font-weight: 700; }
  .nav-btn { min-height: 44px; min-width: 96px; justify-content: center; }
  @media (max-width: 860px) { .slide { padding: 22px 18px; min-height: auto; } .grid-2, .grid-3, .grid-4 { grid-template-columns: 1fr; } .dots { display: none; } }
  @media print { .topbar, .progress-track, .dock { display: none !important; } body, .stage { background: #fff !important; margin: 0 !important; padding: 0 !important; max-width: none !important; } .slide { display: flex !important; flex-direction: column; justify-content: space-between; page-break-after: always; min-height: 92vh; box-shadow: none !important; border: 1px solid #bbb !important; } }
</style>
</head>
<body>
<header class="topbar">
  <div class="topbar-left"><a class="brand" href="index.html">← All Keynotes</a><span class="step-pill" id="slideCounter">Slide 1 of 12</span></div>
  <div class="topbar-right">
    <a class="btn" href="09_gpu_kernels_compilers_megaclusters.md">Read Monograph (.md)</a>
    <button class="btn" id="themeBtn" type="button">Dark Paper</button>
    <button class="btn btn-accent" type="button" onclick="window.print()">Print / PDF</button>
  </div>
</header>
<div class="progress-track"><div class="progress-fill" id="progressFill"></div></div>

<main class="stage" id="deck">
<section class="slide active" data-title="Title & Thesis">
  <div>
    <div class="kicker"><span>Keynote 09 of 10 · Systems &amp; Hardware Efficiency</span><span class="tag">Plain-English Thesis</span></div>
    <h1>GPU Kernels, Compilers &amp; <em>Mega-Cluster Training Infrastructure</em></h1>
    <p class="lead">On a 1,024-GPU cluster costing $2M–$4M per month, lifting hardware utilization from 38% to 50% saves millions every quarter. That is why kernel fusion, 5D parallelism, and fault tolerance sit at the heart of modern AI economics.</p>
  </div>
  <div class="grid-4">
    <div class="panel panel-accent"><div class="kpi-num accent">$170k–$310k+</div><div class="kpi-lbl">Observed US base band (NVIDIA, Nebius, Fireworks, Together)</div></div>
    <div class="panel"><div class="kpi-num">989 TFLOPS</div><div class="kpi-lbl">H100 SXM5 FP16 peak vs. 3.35 TB/s HBM3 memory wall</div></div>
    <div class="panel"><div class="kpi-num">5D</div><div class="kpi-lbl">Parallelism axes (DP × TP × PP × CP × MoE Expert)</div></div>
    <div class="panel"><div class="kpi-num">20 / 20</div><div class="kpi-lbl">inferlens-bench roofline &amp; KV-cache tests passing</div></div>
  </div>
  <div class="panel"><h3>Four Sub-Trends Covered</h3><div class="grid-4"><div><strong>1. Kernel Fusion:</strong> Triton/CuTe &amp; FlashAttention in SRAM.</div><div><strong>2. ML Compilers:</strong> TorchInductor, MLIR &amp; CUDA Graphs.</div><div><strong>3. 5D Parallelism:</strong> Overlapping NCCL/AllToAll with math.</div><div><strong>4. Cluster Survival:</strong> Catching Xid faults &amp; Silent Corruption.</div></div></div>
  <div class="slide-foot"><span>Source: JF06 Kernel/Compiler Playbook + Roofline &amp; Cluster Lab Models</span><span>Use ← / → keys</span></div>
</section>

<section class="slide" data-title="Why Un-Fused Code Wastes GPUs">
  <div>
    <div class="kicker"><span>02 · Sub-Trend 1 (Kernel Fusion &amp; SRAM Tiling)</span><span class="tag">Memory Hierarchy</span></div>
    <h2>Why Three Separate PyTorch Ops Move Data <em>Three Times Too Often</em></h2>
    <p class="lead">Every time an un-fused operation finishes, it writes intermediate results back to slow off-chip HBM memory, then reads them right back in for the next step. Fused Triton/CuTe kernels keep hot tiles inside fast on-chip SRAM.</p>
  </div>
  <div class="svg-frame">
    <svg viewBox="0 0 1040 220" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Un-fused HBM round-trips vs Fused SRAM kernel">
      <rect x="20" y="20" width="996" height="82" rx="5" fill="var(--card)" stroke="var(--muted)" stroke-dasharray="6 4"/>
      <text x="38" y="46" font-family="Segoe UI, sans-serif" font-size="12.5" font-weight="700" fill="var(--muted)">UN-FUSED PYTORCH (6 SLOW HBM TRIPS)</text>
      <text x="38" y="78" font-family="Consolas, monospace" font-size="13" fill="var(--ink)">HBM → Residual Add → HBM → RMSNorm → HBM → FP8 Quantize → HBM</text>

      <rect x="20" y="118" width="996" height="84" rx="5" fill="var(--sand)" stroke="var(--rust)" stroke-width="2"/>
      <text x="38" y="144" font-family="Segoe UI, sans-serif" font-size="12.5" font-weight="700" fill="var(--rust)">FUSED TRITON / CUTLASS KERNEL (2 HBM TRIPS — 2–3× LESS TRAFFIC)</text>
      <text x="38" y="176" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--espresso)">HBM Load Once → [ On-Chip SRAM: Add + RMSNorm + FP8 Quantize ] → HBM Write Once</text>
    </svg>
  </div>
  <div class="slide-foot"><span>FlashAttention (NeurIPS 2022) &amp; FlashAttention-3 applied this exact SRAM-tiling law to attention</span><span>Slide 2 of 12</span></div>
</section>

<section class="slide" data-title="The Roofline Mental Model">
  <div>
    <div class="kicker"><span>03 · First-Principles Profiling</span><span class="tag">Roofline Analysis</span></div>
    <h2>Prefill Is Math-Bound; Decode Is <em>Memory-Wire-Bound</em></h2>
    <p class="lead">On an H100 SXM5 (989 TFLOPS FP16, 3.35 TB/s HBM3), the ridge point is ~295 FLOPs per byte. Small-batch token generation sits far to the left — meaning memory bandwidth, not peak FLOPs, sets your speed.</p>
  </div>
  <div class="svg-frame">
    <svg viewBox="0 0 1040 215" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="GPU Roofline curve separating decode and prefill">
      <line x1="80" y1="30" x2="80" y2="180" stroke="var(--rule)" stroke-width="1.5"/>
      <line x1="80" y1="180" x2="980" y2="180" stroke="var(--rule)" stroke-width="1.5"/>
      <!-- Roofline slope + ceiling -->
      <polyline fill="none" stroke="var(--rust)" stroke-width="3.5" points="80,175 430,52 960,52"/>
      <circle cx="430" cy="52" r="6" fill="var(--rust)"/>
      <text x="444" y="46" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">Ridge Point (~295 FLOPs/Byte on H100)</text>

      <!-- Decode point -->
      <circle cx="190" cy="136" r="6" fill="var(--ink)"/>
      <text x="206" y="142" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--ink)">Small-Batch Decode (HBM Bandwidth Bound)</text>

      <!-- Prefill point -->
      <circle cx="720" cy="68" r="6" fill="var(--espresso)"/>
      <text x="580" y="96" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--espresso)">Large-Batch Prefill / Training (Tensor Core Compute Bound)</text>

      <text x="80" y="202" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Arithmetic Intensity (FLOPs / Byte Moved) ────────────────────────────────────────────────────────►</text>
    </svg>
  </div>
  <div class="slide-foot"><span>Rule: Quantize weights (FP8/INT4) to speed up Decode; fuse &amp; tile GEMMs to speed up Prefill</span><span>Slide 3 of 12</span></div>
</section>

<section class="slide" data-title="Sub-Trend 2: ML Compilers & CUDA Graphs">
  <div>
    <div class="kicker"><span>04 · Sub-Trend 2 (Compilers &amp; Runtime)</span><span class="tag">Graph Lowering</span></div>
    <h2>Killing CPU Launch Overhead With <em>TorchInductor, MLIR &amp; CUDA Graphs</em></h2>
    <p class="lead">Fast GPUs often sit idle waiting for Python to dispatch tiny kernels one by one. Modern compiler stacks capture whole execution graphs and replay them directly on the GPU.</p>
  </div>
  <div class="grid-3">
    <div class="panel panel-accent"><h3>torch.compile / Inductor</h3><p>Automatically traces PyTorch graphs, fuses elementwise chains into generated Triton kernels, and removes Python interpreter dispatch gaps.</p></div>
    <div class="panel panel-accent"><h3>CUDA Graphs</h3><p>Records a static sequence of GPU kernels once and launches the entire sequence in a single CPU call — critical for low-latency decode steps.</p></div>
    <div class="panel panel-accent"><h3>FP8 / FP4 Quantized GEMMs</h3><p>Halves memory traffic and doubles Tensor Core throughput on Hopper/Blackwell while requiring strict numerical parity tests (<code>max_abs_err</code>).</p></div>
  </div>
  <div class="slide-foot"><span>Profile with Nsight Systems (nsys) for CPU gaps and Nsight Compute (ncu) for memory/warp stalls</span><span>Slide 4 of 12</span></div>
</section>

<section class="slide" data-title="Sub-Trend 3: 5D Distributed Parallelism">
  <div>
    <div class="kicker"><span>05 · Sub-Trend 3 (Distributed Scaling)</span><span class="tag">5D Parallelism</span></div>
    <h2>Splitting a Frontier Model Across <em>32,000 Chips Without Stalling the Network</em></h2>
    <p class="lead">No single GPU holds a frontier model. Training at scale requires combining five parallelism axes and overlapping network collectives behind matrix math.</p>
  </div>
  <div class="svg-frame">
    <svg viewBox="0 0 1040 215" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Five axes of distributed AI parallelism">
      <rect x="16" y="24" width="192" height="162" rx="5" fill="var(--card)" stroke="var(--ink)"/>
      <text x="30" y="52" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--rust)">1. DP / FSDP</text>
      <text x="30" y="76" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--ink)">Data Parallel</text>
      <text x="30" y="102" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Shards batches &amp;</text>
      <text x="30" y="120" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">optimizer states across</text>
      <text x="30" y="138" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">InfiniBand / RoCE.</text>

      <rect x="220" y="24" width="192" height="162" rx="5" fill="var(--card)" stroke="var(--ink)"/>
      <text x="234" y="52" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--rust)">2. TP</text>
      <text x="234" y="76" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--ink)">Tensor Parallel</text>
      <text x="234" y="102" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Splits single matrix</text>
      <text x="234" y="120" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">inside 8-GPU NVLink</text>
      <text x="234" y="138" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">fast domain.</text>

      <rect x="424" y="24" width="192" height="162" rx="5" fill="var(--card)" stroke="var(--ink)"/>
      <text x="438" y="52" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--rust)">3. PP</text>
      <text x="438" y="76" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--ink)">Pipeline Parallel</text>
      <text x="438" y="102" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Splits layers across</text>
      <text x="438" y="120" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">nodes; DualPipe cuts</text>
      <text x="438" y="138" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">pipeline bubbles.</text>

      <rect x="628" y="24" width="192" height="162" rx="5" fill="var(--card)" stroke="var(--ink)"/>
      <text x="642" y="52" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--rust)">4. CP</text>
      <text x="642" y="76" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--ink)">Context Parallel</text>
      <text x="642" y="102" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Splits 128k–1M token</text>
      <text x="642" y="120" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">sequences via Ring</text>
      <text x="642" y="138" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Attention passes.</text>

      <rect x="832" y="24" width="192" height="162" rx="5" fill="var(--sand)" stroke="var(--rust)" stroke-width="1.8"/>
      <text x="846" y="52" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--rust)">5. EP (MoE)</text>
      <text x="846" y="76" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--ink)">Expert Parallel</text>
      <text x="846" y="102" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">Routes tokens to sparse</text>
      <text x="846" y="120" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">experts via AllToAll</text>
      <text x="846" y="138" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">overlapped w/ GEMM.</text>
    </svg>
  </div>
  <div class="slide-foot"><span>Anchor work: Megatron-LM (NVIDIA) · DeepSeek-V3 DualPipe overlapping AllToAll with compute</span><span>Slide 5 of 12</span></div>
</section>

<section class="slide" data-title="Sub-Trend 4: Mega-Cluster Survival">
  <div>
    <div class="kicker"><span>06 · Sub-Trend 4 (Fault Tolerance &amp; Goodput)</span><span class="tag">Hardware Reality</span></div>
    <h2>When a GPU Dies Every 3 Hours, <em>Goodput Beats Peak Speed</em></h2>
    <p class="lead">At 32,000-GPU scale, hardware failures are not rare edge cases — they are normal weather. Winning clusters detect bad nodes automatically and checkpoint asynchronously without freezing training.</p>
  </div>
  <div class="grid-3">
    <div class="panel panel-accent"><h3>1. Automated Xid Eviction</h3><p>Continuous health daemons quarantine overheating GPUs, flapping optical transceivers, and slow stragglers before they stall synchronous collectives.</p></div>
    <div class="panel panel-accent"><h3>2. Silent Data Corruption (SDC)</h3><p>A faulty chip can emit slightly wrong floating-point bits without crashing — requiring periodic deterministic checksum probes across nodes.</p></div>
    <div class="panel panel-accent"><h3>3. Async Checkpointing</h3><p>Snapshotting terabytes of weights to host RAM first, then draining to storage in the background so training resumes in seconds after a node swap.</p></div>
  </div>
  <div class="slide-foot"><span>Effective Training Goodput = MFU × Cluster Uptime × (1 − Checkpoint/Restart Overhead)</span><span>Slide 6 of 12</span></div>
</section>

<section class="slide" data-title="Employer Landscape">
  <div>
    <div class="kicker"><span>07 · Where Talent Concentrates</span><span class="tag">Hiring Landscape</span></div>
    <h2>Who Hires Kernel, Compiler &amp; Cluster Engineers at <em>$170k–$310k+ Base</em></h2>
    <p class="lead">Four employer tiers compete aggressively for engineers who can read assembly/PTX, profile NCCL traces, and debug multi-node stalls.</p>
  </div>
  <table>
    <thead><tr><th>Employer Tier</th><th>Example Companies</th><th>Primary Bottleneck They Pay to Solve</th></tr></thead>
    <tbody>
      <tr><td><strong>Silicon &amp; Frameworks</strong></td><td>NVIDIA, AMD, Modular, PyTorch</td><td>CUTLASS/CuTe, TensorRT-LLM, MLIR/LLVM, next-gen FP4 kernels</td></tr>
      <tr><td><strong>GPU Neoclouds</strong></td><td>Nebius, CoreWeave, Crusoe</td><td>Multi-tenant InfiniBand fabric reliability, Slurm/K8s GPU health &amp; goodput</td></tr>
      <tr><td><strong>Inference Engines</strong></td><td>Fireworks AI, Together, Baseten, vLLM/SGLang</td><td>Speculative decoding, KV-cache quantization, sub-50 ms ITL at scale</td></tr>
      <tr><td><strong>Frontier Labs</strong></td><td>OpenAI, Anthropic, DeepMind, xAI</td><td>100,000-GPU training resilience, 5D parallelism, zero-bubble pipelines</td></tr>
    </tbody>
  </table>
  <div class="slide-foot"><span>Verified live bands: Nebius ($170k–$300k), NVIDIA ($185k–$310k+), Fireworks/Together ($190k–$290k)</span><span>Slide 7 of 12</span></div>
</section>

<section class="slide" data-title="Debugging Checklist">
  <div>
    <div class="kicker"><span>08 · Systems Playbook</span><span class="tag">Four-Step Triage</span></div>
    <h2>How Senior Kernel Engineers Diagnose a <em>Slow GPU Workload</em></h2>
    <p class="lead">Never guess or rewrite a kernel blindly. Follow a strict four-step measurement ladder from host CPU down to hardware counters.</p>
  </div>
  <div class="svg-frame">
    <svg viewBox="0 0 1040 190" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Four-step GPU performance triage ladder">
      <rect x="20" y="28" width="228" height="134" rx="4" fill="var(--card)" stroke="var(--ink)"/>
      <text x="36" y="56" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">STEP 1 · HOST</text>
      <text x="36" y="80" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">Check CPU &amp; Loader</text>
      <text x="36" y="106" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Fix dataloader stalls &amp;</text>
      <text x="36" y="124" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Python dispatch gaps first.</text>

      <rect x="276" y="28" width="228" height="134" rx="4" fill="var(--card)" stroke="var(--ink)"/>
      <text x="292" y="56" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">STEP 2 · NETWORK</text>
      <text x="292" y="80" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">Inspect Collectives</text>
      <text x="292" y="106" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Check NCCL overlap &amp;</text>
      <text x="292" y="124" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">straggler rank bubbles.</text>

      <rect x="532" y="28" width="228" height="134" rx="4" fill="var(--card)" stroke="var(--ink)"/>
      <text x="548" y="56" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">STEP 3 · ROOFLINE</text>
      <text x="548" y="80" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">Memory vs. Math</text>
      <text x="548" y="106" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Run ncu DRAM vs. Tensor</text>
      <text x="548" y="124" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Core utilization counters.</text>

      <rect x="788" y="28" width="232" height="134" rx="4" fill="var(--sand)" stroke="var(--rust)" stroke-width="1.8"/>
      <text x="804" y="56" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">STEP 4 · FUSE &amp; VERIFY</text>
      <text x="804" y="80" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">Fuse + Parity Check</text>
      <text x="804" y="106" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">Fuse in Triton/CuTe &amp;</text>
      <text x="804" y="124" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">verify numerical parity.</text>
    </svg>
  </div>
  <div class="slide-foot"><span>Always measure before optimizing — 60% of "slow GPU" bugs are host-side or network stalls</span><span>Slide 8 of 12</span></div>
</section>

<section class="slide" data-title="What We Built">
  <div>
    <div class="kicker"><span>09 · Audited Analytical Proof</span><span class="tag">Our Systems Toolkit</span></div>
    <h2>Transparent Roofline, KV-Cache &amp; <em>Cluster Goodput Modeling</em></h2>
    <p class="lead">Our public systems tools let engineers calculate exact memory ceilings, parallelism overhead, and tail-latency SLOs before renting a single GPU node.</p>
  </div>
  <div class="grid-3">
    <div class="panel panel-accent"><h3>inferlens-bench (20 Tests)</h3><p>Analytical GPU roofline &amp; KV-cache capacity planner paired with an async SSE TTFT/ITL profiler separating prefill from decode bottlenecks.</p></div>
    <div class="panel panel-accent"><h3>Roofline &amp; Cluster Labs</h3><p>Interactive <code>roofline.html</code> and <code>cluster-lab.html</code> modeling <code>DP × TP × PP × CP</code> communication overhead and checkpoint recovery goodput.</p></div>
    <div class="panel panel-accent"><h3>dataforge-align (21 Tests)</h3><p>Deterministic data-sharding and reproducible TRL/PEFT GPU training manifests eliminating host-side dataloader stalls and benchmark leakage.</p></div>
  </div>
  <div class="slide-foot"><span>Every analytical model is open, deterministic, and unit-tested in CI</span><span>Slide 9 of 12</span></div>
</section>

<section class="slide" data-title="Career Prep">
  <div>
    <div class="kicker"><span>10 · Interview &amp; Architecture Readiness</span><span class="tag">High-Signal Skills</span></div>
    <h2>What Separates a True Kernel Engineer From a <em>Framework User</em></h2>
    <p class="lead">Hiring panels at NVIDIA, Nebius, and inference startups test three concrete fundamentals immediately.</p>
  </div>
  <div class="grid-3">
    <div class="panel"><h3>1. Back-of-Envelope Math</h3><p>Computing KV-cache bytes, HBM bandwidth ceiling, and arithmetic intensity for a 70B GQA decode step in 3 minutes on a whiteboard.</p></div>
    <div class="panel"><h3>2. Real Profiling Fluency</h3><p>Reading <code>nsys</code> timelines and <code>ncu</code> stall reasons (memory throttle, long scoreboard, warp occupancy) instead of guessing.</p></div>
    <div class="panel"><h3>3. Numerical Stability</h3><p>Writing online-softmax / FP8 scaling factors that stay numerically accurate across long contexts without silent NaN explosions.</p></div>
  </div>
  <div class="slide-foot"><span>Full 45-min timed drills available in the JF06 Career Playbook</span><span>Slide 10 of 12</span></div>
</section>

<section class="slide" data-title="What This Does Not Show">
  <div>
    <div class="kicker"><span>11 · Honest Engineering Boundaries</span><span class="tag">What This Does Not Show</span></div>
    <h2>Analytical Sizing Models vs. <em>Bare-Metal H100 / B200 Hardware Traces</em></h2>
    <p class="lead">Clear boundaries keep systems engineering credible.</p>
  </div>
  <div class="grid-2">
    <div class="panel panel-dashed"><h3>Analytical Models, Not Bare-Metal Traces</h3><p><code>inferlens-bench</code> and our cluster labs compute exact analytical ceilings and local async streaming profiles — they do <strong>not</strong> include raw <code>ncu</code> DRAM-throughput counters from physical H100/B200 SXM5 nodes.</p></div>
    <div class="panel panel-dashed"><h3>No 10,000-GPU Fabric Bring-Up</h3><p>Modeling 5D parallelism and checkpointing goodput proves systems literacy — it does <strong>not</strong> substitute for debugging live InfiniBand RDMA congestion or hardware Xid faults on a multi-thousand-GPU production cluster.</p></div>
  </div>
  <div class="slide-foot"><span>Honest scope boundaries are enforced across all 10 keynotes</span><span>Slide 11 of 12</span></div>
</section>

<section class="slide" data-title="Takeaway & Next">
  <div>
    <div class="kicker"><span>12 · Key Takeaway</span><span class="tag">Continue Series</span></div>
    <h2>Physics Governs Scale: <em>Fuse Memory, Overlap Network, Automate Recovery</em></h2>
    <p class="lead">Every percent of hardware utilization saved compounds across millions of GPU-hours.</p>
  </div>
  <div class="panel panel-double"><h3>Continue to Keynote 10 (Executive, UX, Legal &amp; Sovereign AI)</h3><p><a href="10_executive_strategy_product_legal_sovereign_ai_deck.html"><strong>Next: Keynote 10 — Executive Strategy, Product UX, Legal &amp; Sovereign AI →</strong></a> &nbsp;·&nbsp; <a href="taxonomy.html">Interactive Trend Taxonomy</a> &nbsp;·&nbsp; <a href="index.html">All 10 Keynotes Hub</a></p></div>
  <div class="slide-foot"><span>End of Keynote 9 · Press Home to restart</span><span>Print / PDF ready</span></div>
</section>
</main>

<nav class="dock"><button class="btn nav-btn" id="prevBtn" type="button">← Prev</button><div class="dots" id="dotsWrap"></div><button class="btn btn-accent nav-btn" id="nextBtn" type="button">Next →</button></nav>
<script>
(function(){const s=Array.from(document.querySelectorAll(".slide")),c=document.getElementById("slideCounter"),f=document.getElementById("progressFill"),p=document.getElementById("prevBtn"),n=document.getElementById("nextBtn"),dw=document.getElementById("dotsWrap"),tb=document.getElementById("themeBtn");let i=0;s.forEach((x,k)=>{const b=document.createElement("button");b.type="button";b.className="dot"+(k===0?" active":"");b.textContent=String(k+1);b.title=x.dataset.title||("Slide "+(k+1));b.addEventListener("click",()=>go(k));dw.appendChild(b);});function go(k){i=Math.max(0,Math.min(s.length-1,k));s.forEach((x,j)=>x.classList.toggle("active",j===i));Array.from(dw.children).forEach((d,j)=>d.classList.toggle("active",j===i));c.textContent="Slide "+(i+1)+" of "+s.length;f.style.width=(((i+1)/s.length)*100).toFixed(2)+"%";p.disabled=i===0;n.disabled=i===s.length-1;window.scrollTo({top:0,behavior:"smooth"});}p.addEventListener("click",()=>go(i-1));n.addEventListener("click",()=>go(i+1));document.addEventListener("keydown",e=>{if(e.key==="ArrowRight"||e.key===" "){e.preventDefault();go(i+1);}else if(e.key==="ArrowLeft"){go(i-1);}else if(e.key==="Home"){go(0);}else if(e.key==="End"){go(s.length-1);}else if(e.key>="1"&&e.key<="9"){go(parseInt(e.key,10)-1);}});const sv=localStorage.getItem("signal_desk_theme")||"light";document.documentElement.setAttribute("data-theme",sv);tb.textContent=sv==="dark"?"Warm Paper":"Dark Paper";tb.addEventListener("click",()=>{const nx=document.documentElement.getAttribute("data-theme")==="dark"?"light":"dark";document.documentElement.setAttribute("data-theme",nx);localStorage.setItem("signal_desk_theme",nx);tb.textContent=nx==="dark"?"Warm Paper":"Dark Paper";});go(0);})();
</script>
</body>
</html>
"""


def main() -> int:
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    html = build_html()
    OUT_HTML.write_text(html, encoding="utf-8", newline="\n")
    print(f"[OK] Wrote {OUT_HTML} ({len(html.encode('utf-8')):,} bytes, 12 slides)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
