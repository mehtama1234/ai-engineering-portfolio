"""Build zero-CDN, Ink-and-Paper 12-slide visual keynote deck for Keynote 3: Production Inference, Hosting & Multi-Cloud FinOps."""
from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_HTML = REPO_ROOT / "docs" / "keynotes" / "03_inference_hosting_multicloud_finops_deck.html"


def build_html() -> str:
    return """<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Keynote 3: Production Inference, Hosting &amp; Multi-Cloud FinOps — Signal Desk Visual Deck</title>
<style>
  :root {
    --paper: #f3ede2;
    --card: #fbf7f0;
    --sand: #ece4d5;
    --ink: #2b2622;
    --muted: #5a5047;
    --espresso: #3a2e26;
    --rule: #d5cbb9;
    --rust: #9a4a22;
    --rust-soft: rgba(154, 74, 34, 0.10);
    --serif: Georgia, "Times New Roman", serif;
    --sans: "Segoe UI", system-ui, -apple-system, sans-serif;
    --mono: ui-monospace, "Cascadia Code", Consolas, monospace;
  }
  [data-theme="dark"] {
    --paper: #1c1815;
    --card: #26211d;
    --sand: #322b25;
    --ink: #f3ede2;
    --muted: #bfb4a4;
    --espresso: #e6dccb;
    --rule: #463d35;
    --rust: #d97848;
    --rust-soft: rgba(217, 120, 72, 0.14);
  }
  * { box-sizing: border-box; }
  html, body {
    margin: 0; padding: 0;
    background: var(--paper); color: var(--ink);
    font-family: var(--serif); font-size: 16px; line-height: 1.5;
    -webkit-font-smoothing: antialiased;
  }
  a { color: var(--rust); text-decoration: none; border-bottom: 1px solid currentColor; }
  a:hover { opacity: 0.8; }

  .topbar {
    position: sticky; top: 0; z-index: 40;
    height: 48px; padding: 0 20px;
    background: var(--card); border-bottom: 1px solid var(--rule);
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
    font-family: var(--sans); font-size: 14px;
  }
  .topbar-left { display: flex; align-items: center; gap: 14px; white-space: nowrap; overflow: hidden; }
  .brand { font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; font-size: 13px; color: var(--ink); border: 0; }
  .step-pill {
    font-family: var(--mono); font-size: 13px; color: var(--muted);
    padding: 3px 10px; border: 1px solid var(--rule); border-radius: 999px; background: var(--paper);
  }
  .topbar-right { display: flex; align-items: center; gap: 8px; white-space: nowrap; }
  .btn {
    min-height: 36px; padding: 0 12px;
    font-family: var(--sans); font-size: 13px; font-weight: 600;
    background: var(--paper); color: var(--ink);
    border: 1px solid var(--rule); border-radius: 4px; cursor: pointer;
    display: inline-flex; align-items: center; gap: 6px;
  }
  .btn:hover { background: var(--sand); }
  .btn-accent { background: var(--rust); color: #fbf7f0; border-color: var(--rust); }
  .btn-accent:hover { opacity: 0.92; background: var(--rust); }

  .progress-track { height: 3px; background: var(--sand); width: 100%; }
  .progress-fill { height: 100%; background: var(--rust); width: 8.33%; transition: width 220ms ease; }

  .stage { max-width: 1220px; margin: 22px auto 90px; padding: 0 20px; }
  .slide {
    display: none;
    background: var(--card);
    border: 1px solid var(--rule);
    border-top: 3px double var(--ink);
    border-bottom: 3px double var(--ink);
    padding: 36px 44px 34px;
    min-height: 640px;
    box-shadow: 0 8px 28px rgba(43, 38, 34, 0.06);
  }
  .slide.active { display: flex; flex-direction: column; justify-content: space-between; gap: 22px; }

  .kicker {
    font-family: var(--sans); font-size: 13px; font-weight: 700;
    text-transform: uppercase; letter-spacing: 0.1em; color: var(--muted);
    display: flex; align-items: center; justify-content: space-between;
    border-bottom: 1px solid var(--rule); padding-bottom: 10px;
  }
  .kicker .tag { color: var(--rust); }

  h1, h2 {
    font-family: var(--serif); font-weight: 700; margin: 10px 0 8px;
    line-height: 1.15; letter-spacing: -0.015em; color: var(--ink);
  }
  h1 { font-size: clamp(30px, 3.6vw, 44px); }
  h2 { font-size: clamp(24px, 2.8vw, 34px); }
  h1 em, h2 em { font-style: italic; font-weight: 400; color: var(--rust); }
  .lead { font-size: 18px; color: var(--muted); margin: 0 0 8px; max-width: 82ch; }

  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 22px; align-items: stretch; }
  .grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px; align-items: stretch; }
  .grid-4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }

  .panel {
    background: var(--paper); border: 1px solid var(--rule);
    padding: 18px 20px; border-radius: 4px;
  }
  .panel-accent { border-left: 4px solid var(--rust); }
  .panel-dashed { border: 1.5px dashed var(--muted); background: var(--paper); }
  .panel-double { border: 3px double var(--rust); background: var(--rust-soft); }
  .panel h3 {
    font-family: var(--sans); font-size: 14px; font-weight: 700;
    text-transform: uppercase; letter-spacing: 0.05em; margin: 0 0 8px; color: var(--espresso);
    display: flex; align-items: center; gap: 8px;
  }
  .panel p, .panel li { font-size: 15px; margin: 0 0 6px; color: var(--ink); }
  .panel ul { margin: 6px 0 0; padding-left: 18px; }

  .kpi-num { font-family: var(--mono); font-size: 28px; font-weight: 700; color: var(--ink); line-height: 1.1; }
  .kpi-num.accent { color: var(--rust); }
  .kpi-lbl { font-family: var(--sans); font-size: 13px; color: var(--muted); margin-top: 4px; }

  .svg-frame {
    background: var(--paper); border: 1px solid var(--rule); border-radius: 4px;
    padding: 14px; width: 100%; overflow-x: auto;
  }
  .svg-frame svg { width: 100%; height: auto; display: block; }

  table { width: 100%; border-collapse: collapse; font-size: 14px; }
  th, td {
    text-align: left; padding: 9px 11px; border-bottom: 1px solid var(--rule);
    vertical-align: top;
  }
  th {
    font-family: var(--sans); font-size: 12px; text-transform: uppercase;
    letter-spacing: 0.06em; color: var(--muted); background: var(--sand);
  }
  .mono { font-family: var(--mono); font-size: 13px; }
  .badge {
    display: inline-block; font-family: var(--sans); font-size: 12px; font-weight: 700;
    padding: 2px 8px; border-radius: 3px; border: 1px solid var(--ink);
  }
  .badge-dashed { border-style: dashed; color: var(--muted); border-color: var(--muted); }

  .slide-foot {
    display: flex; justify-content: space-between; align-items: center;
    border-top: 1px solid var(--rule); padding-top: 10px;
    font-family: var(--sans); font-size: 13px; color: var(--muted);
  }

  .dock {
    position: fixed; bottom: 0; left: 0; right: 0; z-index: 40;
    background: var(--card); border-top: 1px solid var(--rule);
    padding: 8px 20px;
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
    font-family: var(--sans);
  }
  .dots { display: flex; gap: 6px; flex-wrap: wrap; justify-content: center; }
  .dot {
    min-width: 34px; min-height: 34px; border-radius: 4px;
    border: 1px solid var(--rule); background: var(--paper); color: var(--muted);
    font-family: var(--mono); font-size: 13px; cursor: pointer;
  }
  .dot.active { background: var(--rust); color: #fbf7f0; border-color: var(--rust); font-weight: 700; }
  .nav-btn { min-height: 44px; min-width: 96px; justify-content: center; }

  @media (max-width: 860px) {
    .slide { padding: 22px 18px; min-height: auto; }
    .grid-2, .grid-3, .grid-4 { grid-template-columns: 1fr; }
    .dots { display: none; }
  }
  @media print {
    .topbar, .progress-track, .dock { display: none !important; }
    body, .stage { background: #fff !important; margin: 0 !important; padding: 0 !important; max-width: none !important; }
    .slide {
      display: flex !important; flex-direction: column; justify-content: space-between;
      page-break-after: always; break-after: page;
      box-shadow: none !important; border: 1px solid #bbb !important;
      min-height: 92vh; margin: 0 0 12px 0;
    }
  }
</style>
</head>
<body>

<header class="topbar">
  <div class="topbar-left">
    <a class="brand" href="../index.html">← Portfolio Hub</a>
    <span class="step-pill" id="slideCounter">Slide 1 of 12</span>
  </div>
  <div class="topbar-right">
    <a class="btn" href="03_inference_hosting_multicloud_finops.md">Read Full Monograph (.md)</a>
    <button class="btn" id="themeBtn" type="button">Dark Paper</button>
    <button class="btn btn-accent" type="button" onclick="window.print()">Print / PDF</button>
  </div>
</header>
<div class="progress-track"><div class="progress-fill" id="progressFill"></div></div>

<main class="stage" id="deck">

<!-- SLIDE 1: TITLE & THESIS -->
<section class="slide active" data-title="Title & Plain-English Thesis">
  <div>
    <div class="kicker"><span>Keynote 03 of 06 · 2026 Empirical AI Series</span><span class="tag">Plain-English Thesis</span></div>
    <h1>Production Inference, Hosting &amp; <em>Multi-Cloud FinOps</em></h1>
    <p class="lead">Training a model is a one-time project. Serving it to thousands of users every second is a permanent utility bill and live uptime hazard—which is why AI Platform &amp; Inference is the #1 highest-paid track in the Fortune 1000.</p>
  </div>

  <div class="grid-4">
    <div class="panel panel-accent">
      <div class="kpi-num accent">$228.7k</div>
      <div class="kpi-lbl">#1 highest-paid Fortune 1000 job family median base (JF05)</div>
    </div>
    <div class="panel">
      <div class="kpi-num">162 / 133 / 117</div>
      <div class="kpi-lbl">3-cloud parity in F1000 JDs: AWS Bedrock · Azure OpenAI · GCP Vertex</div>
    </div>
    <div class="panel">
      <div class="kpi-num">61 users</div>
      <div class="kpi-lbl">Max concurrent 8k-token Llama-3.1-70B FP8 sessions on 2× H100</div>
    </div>
    <div class="panel">
      <div class="kpi-num">10 / 10</div>
      <div class="kpi-lbl">Live chaos HTTP 503 failover requests served (0 dropped)</div>
    </div>
  </div>

  <div class="panel">
    <h3>What This Keynote Covers (Zero Jargon, Zero Clichés)</h3>
    <div class="grid-3">
      <div><strong>1. The Hardware Physics:</strong> Why reading a prompt (compute-bound) and typing the answer (memory-bound) fight each other.</div>
      <div><strong>2. The 3 Live Sub-Trends:</strong> Self-hosted vLLM/SGLang, multi-cloud circuit-breaker failover, and per-tenant FinOps guardrails.</div>
      <div><strong>3. Audited Proof &amp; Honest Limits:</strong> Live F1000/startup salaries, our <code>inferlens-bench</code> roofline/SSE receipts, and clear scope limits.</div>
    </div>
  </div>

  <div class="slide-foot"><span>Source: Live 3-Way Census + inferlens-bench &amp; ai-platform-mesh receipts</span><span>Use ← / → keys to navigate</span></div>
</section>

<!-- SLIDE 2: THE 2-SECOND AHA — TWO OPPOSITE PHYSICS BOTTLENECKS -->
<section class="slide" data-title="Two Opposite Physics Bottlenecks">
  <div>
    <div class="kicker"><span>The 2-Second Aha · GPU Roofline Reality</span><span class="tag">Prefill vs. Decode</span></div>
    <h2>Reading Your Prompt Is Compute-Bound; <em>Typing the Answer Is Memory-Bound</em></h2>
    <p class="lead">Every LLM response runs through two opposite hardware bottlenecks. Optimizing only one leaves your GPU fleet either stalling on first token or starving on memory bandwidth.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 940 245" role="img" aria-label="GPU Roofline comparison of Prefill vs Decode on 2x NVIDIA H100 SXM5">
      <line x1="64" y1="205" x2="900" y2="205" stroke="currentColor" stroke-width="1.5" />
      <line x1="64" y1="24" x2="64" y2="205" stroke="currentColor" stroke-width="1.5" />
      <!-- Roofline slope + flat ceiling -->
      <polyline fill="none" stroke="currentColor" stroke-width="2.5" points="64,205 460,52 890,52" />
      <!-- Ridge vertical line -->
      <line x1="460" y1="52" x2="460" y2="205" stroke="currentColor" stroke-opacity="0.45" stroke-dasharray="5 4" />
      <text x="396" y="40" font-family="ui-monospace, monospace" font-size="12" font-weight="700" fill="currentColor">H100 RIDGE: 590.8 FLOPs/B</text>

      <!-- Decode point (left of ridge) -->
      <circle cx="190" cy="156" r="8" fill="#9a4a22" />
      <rect x="86" y="88" width="250" height="58" rx="4" fill="rgba(154,74,34,0.10)" stroke="#9a4a22" stroke-width="1.8" />
      <text x="98" y="109" font-family="ui-monospace, monospace" font-size="12" font-weight="700" fill="#9a4a22">DECODE (TYPING): AI = 24.54</text>
      <text x="98" y="130" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">24× below ridge · Memory-bound (13.74 ms ITL)</text>

      <!-- Prefill point (right of ridge) -->
      <circle cx="750" cy="52" r="8" fill="currentColor" />
      <rect x="572" y="76" width="310" height="58" rx="4" fill="none" stroke="currentColor" stroke-width="1.6" />
      <text x="584" y="97" font-family="ui-monospace, monospace" font-size="12" font-weight="700" fill="currentColor">PREFILL (READING): AI = 25,125.4</text>
      <text x="584" y="118" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Compute-bound · TTFT floor 584.49 ms</text>

      <text x="118" y="228" font-family="Segoe UI, sans-serif" font-size="13" fill="#9a4a22">← Memory-Bandwidth Bound (HBM streams weights + KV)</text>
      <text x="560" y="228" font-family="Segoe UI, sans-serif" font-size="13" fill="currentColor">Compute Bound (Tensor Cores maxed) →</text>
    </svg>
  </div>

  <div class="slide-foot"><span>Calculated by inferlens-bench kv-plan · Llama-3.1-70B-Instruct FP8 on 2× H100 SXM5 80GB</span><span>Slide 2 of 12</span></div>
</section>

<!-- SLIDE 3: THE 3 LIVE SUB-TRENDS -->
<section class="slide" data-title="The 3 Real Inference Sub-Trends">
  <div>
    <div class="kicker"><span>Market Structure · Where Platform Budgets Go</span><span class="tag">3 Concrete Sub-Trends</span></div>
    <h2>Three Distinct Systems Behind <em>Reliable, Affordable Serving</em></h2>
    <p class="lead">Production inference teams balance three levers simultaneously: GPU efficiency, multi-provider uptime, and hard per-tenant spend ceilings.</p>
  </div>

  <div class="grid-3">
    <div class="panel panel-accent">
      <h3>3A · Self-Hosted Open-Weight Serving</h3>
      <p><strong>Job:</strong> Run Llama, Qwen, or DeepSeek on your own GPUs with zero external data egress and 50–80% lower token cost at steady load.</p>
      <ul>
        <li>PagedAttention (`vLLM`) eliminates KV waste</li>
        <li>Prefix caching (`SGLang` RadixAttention) slashes TTFT</li>
        <li>FP8 / AWQ INT4 quantization doubles user capacity</li>
      </ul>
    </div>
    <div class="panel">
      <h3>3B · Multi-Cloud Routing &amp; Failover</h3>
      <p><strong>Job:</strong> Treat model APIs like power grids so regional HTTP 429/503 brownouts never drop live user requests.</p>
      <ul>
        <li>EWMA latency router shifts away from slow upstreams</li>
        <li>3-state circuit breaker (`closed` / `open` / `half_open`)</li>
        <li>Priority queues keep interactive users ahead of batch jobs</li>
      </ul>
    </div>
    <div class="panel">
      <h3>3C · Per-Tenant AI FinOps</h3>
      <p><strong>Job:</strong> Stop token bills from eating product margins via model-tier routing and hard spend caps.</p>
      <ul>
        <li>Route simple tasks to `fast` models, hard tasks to `quality`</li>
        <li>Enforce `X-InferLens-Max-Cost` per 1M blended tokens</li>
        <li>Real-time Prometheus attribution by tenant key</li>
      </ul>
    </div>
  </div>

  <div class="slide-foot"><span>Source: Live JF05 roles at Capital One, Pall, State Street, TIAA, Honeywell, Brain Co., Nebius, Reddit</span><span>Slide 3 of 12</span></div>
</section>

<!-- SLIDE 4: SUB-TREND 3A CUTAWAY — 144 GiB VRAM & KV CACHE BUDGET -->
<section class="slide" data-title="Sub-Trend 3A: GPU VRAM & KV-Cache Capacity Math">
  <div>
    <div class="kicker"><span>Sub-Trend 3A · Hardware Memory Cutaway</span><span class="tag">KV-Cache Budget</span></div>
    <h2>Where 144 GiB of H100 Memory Actually Goes <em>at 8,192 Tokens</em></h2>
    <p class="lead">Model weights are only half the story. Every active user reserves a growing slice of GPU memory for conversation context (KV cache)—setting a hard ceiling on concurrency.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 940 190" role="img" aria-label="144 GiB VRAM allocation between FP8 weights and KV cache on 2x H100">
      <text x="16" y="24" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="currentColor">2× NVIDIA H100 SXM5 80GB · USABLE VRAM = 144.00 GiB (Llama-3.1-70B FP8 Weights + FP8 KV)</text>

      <!-- Full bar: 900px = 144 GiB -->
      <rect x="16" y="46" width="411" height="72" rx="3" fill="currentColor" opacity="0.82" />
      <text x="32" y="78" font-family="ui-monospace, monospace" font-size="14" font-weight="700" fill="#fbf7f0">MODEL WEIGHTS: 65.75 GiB</text>
      <text x="32" y="100" font-family="Segoe UI, sans-serif" font-size="12" fill="#fbf7f0">45.7% of VRAM · FP8 GQA (vs ~131 GiB in FP16!)</text>

      <rect x="431" y="46" width="479" height="72" rx="3" fill="rgba(154,74,34,0.14)" stroke="#9a4a22" stroke-width="2.5" />
      <text x="447" y="78" font-family="ui-monospace, monospace" font-size="14" font-weight="700" fill="#9a4a22">KV CACHE BUDGET: 76.75 GiB (53.3%)</text>
      <text x="447" y="100" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">163,840 B/tok -> 1,280 MiB/seq (512 blocks, 0.00% waste)</text>

      <text x="16" y="150" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="currentColor">Result at Batch(16): 20.00 GiB KV used (Fits=True) · Hard Concurrency Ceiling: <tspan fill="#9a4a22">61 concurrent 8k-token users</tspan></text>
      <text x="16" y="174" font-family="Segoe UI, sans-serif" font-size="13" fill="currentColor">Without FP8 quantization, FP16 weights alone (~131 GiB) leave almost zero room for concurrent users on 2× H100.</text>
    </svg>
  </div>

  <div class="slide-foot"><span>Output from: inferlens-bench kv-plan --model llama-3.1-70b --gpu h100-sxm-2x --seq-len 8192 --weight-dtype fp8 --kv-dtype fp8</span><span>Slide 4 of 12</span></div>
</section>

<!-- SLIDE 5: SUB-TREND 3B CUTAWAY — EWMA ROUTER & CIRCUIT BREAKER -->
<section class="slide" data-title="Sub-Trend 3B: EWMA Router & Zero-Drop Failover">
  <div>
    <div class="kicker"><span>Sub-Trend 3B · Resilience Cutaway</span><span class="tag">Zero-Drop Failover</span></div>
    <h2>Automatic HTTP 503 Failover with <em>3-State Circuit Breakers</em></h2>
    <p class="lead">When a primary inference backend throws HTTP 429 or 503, <code>inferlens-bench</code> trips its circuit breaker and routes traffic cleanly to a healthy secondary upstream with zero dropped requests.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 940 215" role="img" aria-label="EWMA latency router with 3-state circuit breaker failing over on HTTP 503">
      <rect x="16" y="72" width="175" height="82" rx="4" fill="none" stroke="currentColor" stroke-width="1.6" />
      <text x="28" y="98" font-family="ui-monospace, monospace" font-size="12" font-weight="700" fill="currentColor">INCOMING REQUESTS</text>
      <text x="28" y="120" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Tier · Priority · Max-Cost</text>
      <text x="28" y="138" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">10/10 chaos burst</text>

      <line x1="191" y1="113" x2="242" y2="113" stroke="currentColor" stroke-width="2" />

      <rect x="242" y="42" width="236" height="142" rx="4" fill="rgba(154,74,34,0.10)" stroke="#9a4a22" stroke-width="2.5" />
      <text x="256" y="68" font-family="ui-monospace, monospace" font-size="12" font-weight="700" fill="#9a4a22">EWMA ROUTER + BREAKER</text>
      <text x="256" y="94" font-family="Segoe UI, sans-serif" font-size="13" fill="currentColor">1. Priority admission queue</text>
      <text x="256" y="114" font-family="Segoe UI, sans-serif" font-size="13" fill="currentColor">2. Token-bucket rate limit</text>
      <text x="256" y="134" font-family="Segoe UI, sans-serif" font-size="13" fill="currentColor">3. Lowest EWMA latency pick</text>
      <text x="256" y="158" font-family="ui-monospace, monospace" font-size="11" fill="#9a4a22">closed -> open -> half_open</text>

      <!-- Top branch: Primary 503 -->
      <line x1="478" y1="84" x2="556" y2="56" stroke="currentColor" stroke-width="1.6" stroke-dasharray="5 4" />
      <rect x="556" y="18" width="364" height="72" rx="4" fill="none" stroke="currentColor" stroke-width="1.6" stroke-dasharray="5 4" />
      <text x="570" y="44" font-family="ui-monospace, monospace" font-size="12" font-weight="700" fill="currentColor">PRIMARY UPSTREAM · TRIPPED (OPEN)</text>
      <text x="570" y="68" font-family="Segoe UI, sans-serif" font-size="13" fill="currentColor">Injected HTTP 503 outage -> breaker isolates backend</text>

      <!-- Bottom branch: Secondary 200 -->
      <line x1="478" y1="140" x2="556" y2="156" stroke="#9a4a22" stroke-width="2.5" />
      <rect x="556" y="118" width="364" height="78" rx="4" fill="none" stroke="#9a4a22" stroke-width="2.5" />
      <text x="570" y="144" font-family="ui-monospace, monospace" font-size="12" font-weight="700" fill="#9a4a22">SECONDARY: sglang-balanced-secondary</text>
      <text x="570" y="168" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="currentColor">Served 10 / 10 requests · 0 dropped requests</text>
    </svg>
  </div>

  <div class="slide-foot"><span>Verified in live 6-service chaos load test (ai-platform-mesh/reports/mesh_e2e_receipt.json)</span><span>Slide 5 of 12</span></div>
</section>

<!-- SLIDE 6: SUB-TREND 3C — 3-CLOUD PARITY & PER-TENANT FINOPS -->
<section class="slide" data-title="Sub-Trend 3C: 3-Cloud Parity & Per-Tenant FinOps">
  <div>
    <div class="kicker"><span>Sub-Trend 3C · Enterprise Cloud &amp; Cost Control</span><span class="tag">Multi-Cloud FinOps</span></div>
    <h2>No Single Cloud Won the Fortune 1000—<em>Routing &amp; Caps Are Mandatory</em></h2>
    <p class="lead">Across 420 Fortune 1000 full JDs, AWS Bedrock, Azure OpenAI, and GCP Vertex sit in a tight three-way split, forcing internal platforms to abstract providers and cap spend.</p>
  </div>

  <div class="grid-2">
    <div class="svg-frame">
      <svg viewBox="0 0 460 235" role="img" aria-label="Cloud and serving stack mentions across 420 Fortune 1000 full JDs">
        <text x="10" y="18" font-family="Segoe UI, sans-serif" font-size="12" font-weight="700" fill="currentColor">F1000 CLOUD &amp; SERVING MENTIONS (n = 420 FULL JDs)</text>

        <text x="10" y="54" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">AWS / Bedrock</text>
        <rect x="175" y="42" width="232" height="16" rx="2" fill="#9a4a22" />
        <text x="415" y="54" font-family="ui-monospace, monospace" font-size="12" font-weight="700" fill="currentColor">162</text>

        <text x="10" y="88" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Azure / Azure OpenAI</text>
        <rect x="175" y="76" width="190" height="16" rx="2" fill="currentColor" opacity="0.80" />
        <text x="373" y="88" font-family="ui-monospace, monospace" font-size="12" fill="currentColor">133</text>

        <text x="10" y="122" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">GCP / Vertex AI</text>
        <rect x="175" y="110" width="168" height="16" rx="2" fill="currentColor" opacity="0.72" />
        <text x="351" y="122" font-family="ui-monospace, monospace" font-size="12" fill="currentColor">117</text>

        <text x="10" y="156" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Kubernetes / Docker</text>
        <rect x="175" y="144" width="90" height="16" rx="2" fill="currentColor" opacity="0.58" />
        <text x="273" y="156" font-family="ui-monospace, monospace" font-size="12" fill="currentColor">63</text>

        <text x="10" y="190" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">CUDA / Triton Kernels</text>
        <rect x="175" y="178" width="32" height="16" rx="2" fill="currentColor" opacity="0.48" />
        <text x="215" y="190" font-family="ui-monospace, monospace" font-size="12" fill="currentColor">22</text>

        <text x="10" y="224" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">vLLM / SGLang / TRT</text>
        <rect x="175" y="212" width="24" height="16" rx="2" fill="currentColor" opacity="0.42" />
        <text x="207" y="224" font-family="ui-monospace, monospace" font-size="12" fill="currentColor">16</text>
      </svg>
    </div>

    <div class="panel">
      <h3>Cost-Aware Routing Headers</h3>
      <ul>
        <li><code>X-InferLens-Tier: fast | balanced | quality</code> — sends simple classification to cheap quantized models and reserves flagship models for hard reasoning.</li>
        <li><code>X-InferLens-Max-Cost: 0.50</code> — hard blended $/1M token ceiling per request.</li>
        <li><code>X-InferLens-Priority: high | normal | low</code> — protects user-facing latency during batch spikes.</li>
        <li><strong>Per-Tenant FinOps Guardrails:</strong> Blocks runaway spend before the monthly cloud invoice arrives.</li>
      </ul>
    </div>
  </div>

  <div class="slide-foot"><span>Open-Market Co-Occurrence #1 Lift: GCP/Vertex + Azure OpenAI (3.40× lift) — confirming multi-cloud reality</span><span>Slide 6 of 12</span></div>
</section>

<!-- SLIDE 7: QUEUEING UNDER CONCURRENCY -->
<section class="slide" data-title="Why Single-User Benchmarks Hide Queueing Collapse">
  <div>
    <div class="kicker"><span>Streaming Profiler · Measured Queueing Curve</span><span class="tag">Concurrency Reality</span></div>
    <h2>Why Single-User Latency Lies: <em>10× TTFT Jump at 16 Concurrent Users</em></h2>
    <p class="lead">Measured with <code>inferlens-bench profile --mode local --concurrency 1,4,8,16</code> against our loopback SSE reference server (16/16 OK at every level).</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 920 220" role="img" aria-label="TTFT p50 queueing growth from 51.4ms at C=1 to 545.1ms at C=16">
      <line x1="80" y1="180" x2="860" y2="180" stroke="currentColor" stroke-width="1.5" />
      <line x1="80" y1="24" x2="80" y2="180" stroke="currentColor" stroke-width="1.5" />
      <text x="16" y="34" font-family="ui-monospace, monospace" font-size="12" fill="currentColor">600 ms</text>
      <text x="16" y="106" font-family="ui-monospace, monospace" font-size="12" fill="currentColor">300 ms</text>
      <text x="34" y="184" font-family="ui-monospace, monospace" font-size="12" fill="currentColor">0 ms</text>

      <!-- Bars for TTFT p50 -->
      <rect x="140" y="166" width="90" height="14" rx="2" fill="currentColor" opacity="0.65" />
      <text x="148" y="158" font-family="ui-monospace, monospace" font-size="12" fill="currentColor">51.4 ms</text>
      <text x="160" y="202" font-family="Segoe UI, sans-serif" font-size="13" fill="currentColor">C = 1</text>

      <rect x="330" y="136" width="90" height="44" rx="2" fill="currentColor" opacity="0.72" />
      <text x="334" y="128" font-family="ui-monospace, monospace" font-size="12" fill="currentColor">168.9 ms</text>
      <text x="350" y="202" font-family="Segoe UI, sans-serif" font-size="13" fill="currentColor">C = 4</text>

      <rect x="520" y="102" width="90" height="78" rx="2" fill="currentColor" opacity="0.82" />
      <text x="524" y="94" font-family="ui-monospace, monospace" font-size="12" fill="currentColor">298.5 ms</text>
      <text x="540" y="202" font-family="Segoe UI, sans-serif" font-size="13" fill="currentColor">C = 8</text>

      <rect x="710" y="38" width="90" height="142" rx="2" fill="#9a4a22" />
      <text x="712" y="30" font-family="ui-monospace, monospace" font-size="13" font-weight="700" fill="#9a4a22">545.1 ms</text>
      <text x="726" y="202" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="#9a4a22">C = 16</text>
    </svg>
  </div>

  <div class="panel">
    <h3>Engineering Lesson</h3>
    <p>Never sign off an inference deployment from a single-user curl test. Always sweep concurrency (`1 → 4 → 8 → 16+`) and inspect <strong>TTFT p95</strong> and <strong>ITL p99</strong>—where queueing explosions show up first.</p>
  </div>

  <div class="slide-foot"><span>ITL p50 rose from 0.68 ms (C=1) to 30.00 ms (C=16) · Blended reference cost $0.456/1M tokens</span><span>Slide 7 of 12</span></div>
</section>

<!-- SLIDE 8: STARTUPS, CLOUDS & LIVE SALARIES -->
<section class="slide" data-title="Who Is Playing Here & Live Salaries">
  <div>
    <div class="kicker"><span>Competitive Map &amp; Live Compensation</span><span class="tag">Market Proof</span></div>
    <h2>Who Runs the Inference Stack <em>and What They Pay</em></h2>
    <p class="lead">Because serving latency and GPU cost hit gross margins directly, both Fortune 1000 banks and GPU clouds pay top-of-market cash base for inference engineers.</p>
  </div>

  <div class="grid-2">
    <div class="panel">
      <h3>Competitive Landscape</h3>
      <ul>
        <li><strong>Serving Engines:</strong> vLLM, SGLang, NVIDIA TensorRT-LLM, llama.cpp.</li>
        <li><strong>Inference &amp; GPU Clouds:</strong> Fireworks, Together, Groq, Cerebras, Modal, Baseten, Nebius.</li>
        <li><strong>Gateways &amp; FinOps:</strong> Portkey, LiteLLM, Kong AI Gateway, Cloudflare AI Gateway, AWS Bedrock.</li>
        <li><strong>Fortune 1000 Hosting Teams:</strong> Capital One, Pall, State Street, TIAA-CREF, Honeywell, Intel, McKesson.</li>
      </ul>
    </div>

    <div class="svg-frame">
      <svg viewBox="0 0 460 250" role="img" aria-label="Live disclosed USD base salary ranges for JF05 inference and AI platform roles">
        <text x="10" y="18" font-family="Segoe UI, sans-serif" font-size="12" font-weight="700" fill="currentColor">LIVE DISCLOSED USD BASE BANDS (JF05 · 2026 SWEEP)</text>
        <text x="10" y="54" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Brain Co. (AI Platform)</text>
        <rect x="282" y="42" width="110" height="16" rx="2" fill="#9a4a22" />
        <text x="180" y="54" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">$190k–$325k</text>

        <text x="10" y="90" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Nebius (GPU Compute)</text>
        <rect x="268" y="78" width="104" height="16" rx="2" fill="#9a4a22" />
        <text x="378" y="90" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">$170k–$300k</text>

        <text x="10" y="126" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Capital One (FM Host)</text>
        <rect x="314" y="114" width="28" height="16" rx="2" fill="currentColor" opacity="0.80" />
        <text x="212" y="126" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">$230k–$262k</text>

        <text x="10" y="162" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Reddit (ML Platform)</text>
        <rect x="278" y="150" width="62" height="16" rx="2" fill="currentColor" opacity="0.72" />
        <text x="346" y="162" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">$186k–$260k</text>

        <text x="10" y="198" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Pall (AI Platform Arch)</text>
        <rect x="266" y="186" width="50" height="16" rx="2" fill="currentColor" opacity="0.60" />
        <text x="322" y="198" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">$170k–$230k</text>

        <text x="10" y="234" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">State Street (VP GenAI)</text>
        <rect x="226" y="222" width="78" height="16" rx="2" fill="currentColor" opacity="0.50" />
        <text x="310" y="234" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">$120k–$218k</text>
      </svg>
    </div>
  </div>

  <div class="slide-foot"><span>Source: Live Workday CXS, Jobicy &amp; Arbeitnow disclosures captured Dec 26–29, 2026</span><span>Slide 8 of 12</span></div>
</section>

<!-- SLIDE 9: WHAT WE BUILT -->
<section class="slide" data-title="What We Built: inferlens-bench">
  <div>
    <div class="kicker"><span>Our Engineering Proof · inferlens-bench</span><span class="tag">Router + Profiler + Planner</span></div>
    <h2>One Package for Routing, Streaming Profiling <em>&amp; Hardware Planning</em></h2>
    <p class="lead"><code>inferlens-bench</code> works standalone (CLI + FastAPI gateway + Signal Desk Pareto dashboard) and powers Hop 2 of <code>ai-platform-mesh</code>.</p>
  </div>

  <table>
    <thead>
      <tr><th>Module / Config</th><th>What It Does</th><th>Production Value</th></tr>
    </thead>
    <tbody>
      <tr><td class="mono">router.py</td><td>EWMA latency router, 3-state circuit breaker, token-bucket rate limiter, priority queue, cost tiers</td><td>Zero-drop HTTP 429/503 failover &amp; strict cost routing</td></tr>
      <tr><td class="mono">profiler.py</td><td>Async SSE profiler measuring exact TTFT, ITL (p50/p95/p99), E2E, tok/s, and $/1M across concurrency</td><td>Catches queueing blowups before production traffic hits</td></tr>
      <tr><td class="mono">kv_model.py</td><td>Analytical KV-cache planner (MHA/GQA/MQA/MLA, FP16/FP8/INT4) &amp; GPU roofline calculator</td><td>Sizes GPU fleets &amp; concurrency limits before renting H100s</td></tr>
      <tr><td class="mono">gateway.py</td><td>OpenAI-compatible FastAPI proxy + zero-CDN Signal Desk Serving &amp; Pareto dashboard at <code>GET /</code></td><td>Drop-in replacement for any OpenAI SDK client</td></tr>
      <tr><td class="mono">configs/*.json</td><td>Reproducible launch specs: vLLM 2×H100 FP8, SGLang A100 MLA, vLLM L4 AWQ INT4, CPU llama.cpp</td><td>Repeatable serving configs without guesswork</td></tr>
    </tbody>
  </table>

  <div class="slide-foot"><span>Repo: github.com/mehtama1234/inferlens-bench · CLI: serve | profile | kv-plan</span><span>Slide 9 of 12</span></div>
</section>

<!-- SLIDE 10: VERIFIED RECEIPTS -->
<section class="slide" data-title="Our Verified Serving & Failover Receipts">
  <div>
    <div class="kicker"><span>Measured Proof · Zero Fabricated Numbers</span><span class="tag">Audited Receipts</span></div>
    <h2>Measured Queueing, Roofline Math <em>&amp; Live Chaos Failover</em></h2>
    <p class="lead">Every number below is directly reproducible via <code>inferlens-bench kv-plan</code>, <code>inferlens-bench profile --mode local</code>, and <code>platform-mesh e2e</code>.</p>
  </div>

  <table>
    <thead>
      <tr><th>Concurrency</th><th>OK / Total</th><th>TTFT p50</th><th>TTFT p95</th><th>ITL p50</th><th>ITL p99</th><th>E2E p50</th><th>Throughput</th></tr>
    </thead>
    <tbody>
      <tr><td class="mono">1</td><td>16 / 16</td><td class="mono">51.40 ms</td><td class="mono">103.73 ms</td><td class="mono">0.68 ms</td><td class="mono">1.76 ms</td><td class="mono">91.09 ms</td><td class="mono">324.81 tok/s</td></tr>
      <tr><td class="mono">4</td><td>16 / 16</td><td class="mono">168.87 ms</td><td class="mono">996.25 ms</td><td class="mono">2.73 ms</td><td class="mono">18.77 ms</td><td class="mono">333.95 ms</td><td class="mono">215.38 tok/s</td></tr>
      <tr><td class="mono">8</td><td>16 / 16</td><td class="mono">298.51 ms</td><td class="mono">388.22 ms</td><td class="mono">6.62 ms</td><td class="mono">125.09 ms</td><td class="mono">675.22 ms</td><td class="mono">318.50 tok/s</td></tr>
      <tr><td class="mono">16</td><td>16 / 16</td><td class="mono"><strong>545.11 ms</strong></td><td class="mono">641.18 ms</td><td class="mono"><strong>30.00 ms</strong></td><td class="mono">90.78 ms</td><td class="mono">1522.73 ms</td><td class="mono">249.66 tok/s</td></tr>
    </tbody>
  </table>

  <div class="grid-2">
    <div class="panel panel-accent"><h3>Live Chaos Failover</h3><p>Primary HTTP 503 outage in 6-service mesh: <strong>10 / 10 served</strong> by <code>sglang-balanced-secondary</code>, <strong>0 dropped requests</strong>.</p></div>
    <div class="panel"><h3>Roofline &amp; Capacity</h3><p><code>Llama-3.1-70B FP8</code> on <code>2× H100</code>: <strong>61 max concurrent</strong> 8k-token sessions, <code>13.74 ms</code> ITL floor, <code>1,164.3 tok/s</code> ceiling.</p></div>
  </div>

  <div class="slide-foot"><span>Source: inferlens-bench README &amp; ai-platform-mesh/reports/mesh_e2e_receipt.json</span><span>Slide 10 of 12</span></div>
</section>

<!-- SLIDE 11: HONEST BOUNDARIES -->
<section class="slide" data-title="Honest Boundaries: What This Does Not Show">
  <div>
    <div class="kicker"><span>Skeptical Infra Audit · Intellectual Honesty</span><span class="tag">Scope Boundaries</span></div>
    <h2>What These Measurements <em>Do Not Claim</em></h2>
    <p class="lead">Clear provenance separates real systems engineering from inflated GPU marketing slides.</p>
  </div>

  <div class="grid-3">
    <div class="panel panel-dashed">
      <h3><span class="badge badge-dashed">Boundary 1</span> Loopback vs. Live H100s</h3>
      <p>The committed concurrency sweep ran on <code>local_sse_reference_server</code> over loopback TCP to validate client streaming math without a rented GPU cluster. Production GPUs use <code>--mode live-api</code>.</p>
    </div>
    <div class="panel panel-dashed">
      <h3><span class="badge badge-dashed">Boundary 2</span> Pre-First-Byte Failover</h3>
      <p>Automatic failover cleanly recovers JSON errors and SSE failures <em>before the first streamed byte</em>. Once partial tokens reach the caller, mid-stream drops cannot be silently replayed without duplicating text.</p>
    </div>
    <div class="panel panel-dashed">
      <h3><span class="badge badge-dashed">Boundary 3</span> Roofline Is a Ceiling</h3>
      <p>Analytical roofline numbers (<code>1,164.3 tok/s</code>) are theoretical hardware upper bounds. Live clusters run lower due to scheduler overhead, NVLink sync, and uneven prompt lengths.</p>
    </div>
  </div>

  <div class="panel panel-double">
    <h3>Why Honest Capacity Math Wins VP Sign-Off</h3>
    <p>Knowing the exact concurrency wall (`61` users before queueing) and proving pre-first-byte failover under simulated 503s lets engineering leaders budget GPUs accurately before launch day.</p>
  </div>

  <div class="slide-foot"><span>Design Principle: Label local reference runs explicitly vs. live GPU cluster runs</span><span>Slide 11 of 12</span></div>
</section>

<!-- SLIDE 12: 90-DAY BLUEPRINT & ROADMAP -->
<section class="slide" data-title="90-Day Inference & FinOps Blueprint">
  <div>
    <div class="kicker"><span>Action Plan · Next Steps</span><span class="tag">90-Day Rollout</span></div>
    <h2>How to Build a Resilient, Cost-Controlled Serving Plane <em>in 90 Days</em></h2>
    <p class="lead">Instrument every request first, split traffic by cost tier with circuit breakers, and size self-hosted GPU fleets with roofline math.</p>
  </div>

  <div class="grid-3">
    <div class="panel panel-accent">
      <h3>Days 1–30 · Measure &amp; Route</h3>
      <ul>
        <li>Place one OpenAI-compatible gateway in front</li>
        <li>Track TTFT p95, ITL p95, &amp; $/1M per tenant</li>
        <li>Add a secondary failover upstream</li>
        <li>Enable 3-state circuit breakers on 429/503</li>
      </ul>
    </div>
    <div class="panel">
      <h3>Days 31–60 · Tier &amp; Cap</h3>
      <ul>
        <li>Split calls into fast / balanced / quality</li>
        <li>Enforce hard per-tenant monthly budgets</li>
        <li>Benchmark FP8/INT4 open weights on vLLM</li>
        <li>Turn on prefix caching for shared prompts</li>
      </ul>
    </div>
    <div class="panel">
      <h3>Days 61–90 · Size &amp; Drill</h3>
      <ul>
        <li>Run KV-cache capacity plans before scaling</li>
        <li>Sweep concurrency (1 → 16 → 64) in staging</li>
        <li>Run automated HTTP 503 chaos drills</li>
        <li>Publish monthly FinOps cost-per-task reports</li>
      </ul>
    </div>
  </div>

  <div class="panel">
    <h3>Explore the Connected Evidence &amp; Keynote Series</h3>
    <p>
      <a href="01_ai_agents_in_production_deck.html">← Keynote 1: Agents</a> ·
      <a href="02_ai_security_safety_compliance_deck.html">← Keynote 2: Security</a> ·
      <a href="03_inference_hosting_multicloud_finops.md">Full Monograph (Keynote 3)</a> ·
      <a href="../career-kit/index.html">17-Track Career Kit (JF05)</a> ·
      <a href="https://github.com/mehtama1234/inferlens-bench">inferlens-bench Repo</a>
    </p>
    <p style="margin-top:8px; color:var(--muted); font-size:14px;"><strong>Up Next in This Series:</strong> Keynote 4 (Grounded RAG &amp; Clinical AI) · Keynote 5 (Post-Training, Evals &amp; Reliability) · Keynote 6 (Physical AI &amp; Forward-Deployed Engineering).</p>
  </div>

  <div class="slide-foot"><span>Keynote 3 of 6 · Production Inference, Hosting &amp; Multi-Cloud FinOps</span><span>Slide 12 of 12</span></div>
</section>

</main>

<nav class="dock" aria-label="Slide navigation">
  <button class="btn nav-btn" id="prevBtn" type="button">← Previous</button>
  <div class="dots" id="dots"></div>
  <button class="btn btn-accent nav-btn" id="nextBtn" type="button">Next →</button>
</nav>

<script>
(function () {
  const slides = Array.from(document.querySelectorAll(".slide"));
  const counter = document.getElementById("slideCounter");
  const fill = document.getElementById("progressFill");
  const dotsWrap = document.getElementById("dots");
  const prevBtn = document.getElementById("prevBtn");
  const nextBtn = document.getElementById("nextBtn");
  const themeBtn = document.getElementById("themeBtn");
  let idx = 0;

  slides.forEach((s, i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "dot" + (i === 0 ? " active" : "");
    b.textContent = String(i + 1);
    b.title = s.dataset.title || ("Slide " + (i + 1));
    b.addEventListener("click", () => go(i));
    dotsWrap.appendChild(b);
  });

  function go(n) {
    idx = Math.max(0, Math.min(slides.length - 1, n));
    slides.forEach((s, i) => s.classList.toggle("active", i === idx));
    Array.from(dotsWrap.children).forEach((d, i) => d.classList.toggle("active", i === idx));
    counter.textContent = "Slide " + (idx + 1) + " of " + slides.length;
    fill.style.width = (((idx + 1) / slides.length) * 100).toFixed(2) + "%";
    prevBtn.disabled = idx === 0;
    nextBtn.disabled = idx === slides.length - 1;
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  prevBtn.addEventListener("click", () => go(idx - 1));
  nextBtn.addEventListener("click", () => go(idx + 1));
  document.addEventListener("keydown", (e) => {
    if (e.key === "ArrowRight" || e.key === " ") { e.preventDefault(); go(idx + 1); }
    else if (e.key === "ArrowLeft") { e.preventDefault(); go(idx - 1); }
    else if (e.key === "Home") { go(0); }
    else if (e.key === "End") { go(slides.length - 1); }
    else if (e.key >= "1" && e.key <= "9") { go(parseInt(e.key, 10) - 1); }
  });

  const savedTheme = localStorage.getItem("signal_desk_theme") || "light";
  document.documentElement.setAttribute("data-theme", savedTheme);
  themeBtn.textContent = savedTheme === "dark" ? "Warm Paper" : "Dark Paper";
  themeBtn.addEventListener("click", () => {
    const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("signal_desk_theme", next);
    themeBtn.textContent = next === "dark" ? "Warm Paper" : "Dark Paper";
  });

  go(0);
})();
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
