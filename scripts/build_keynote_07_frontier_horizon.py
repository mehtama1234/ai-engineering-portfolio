"""Build zero-CDN, Ink-and-Paper 12-slide visual keynote deck for Keynote 7: The 2026-2028 Frontier Horizon."""
from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_HTML = REPO_ROOT / "docs" / "keynotes" / "07_frontier_horizon_2026_2028_deck.html"


def build_html() -> str:
    return """<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Keynote 7: The 2026–2028 Frontier Horizon — Signal Desk Visual Deck</title>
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
    <a class="brand" href="index.html">← All Keynotes</a>
    <span class="step-pill" id="slideCounter">Slide 1 of 12</span>
  </div>
  <div class="topbar-right">
    <a class="btn" href="07_frontier_horizon_2026_2028.md">Read Full Monograph (.md)</a>
    <button class="btn" id="themeBtn" type="button">Dark Paper</button>
    <button class="btn btn-accent" type="button" onclick="window.print()">Print / PDF</button>
  </div>
</header>
<div class="progress-track"><div class="progress-fill" id="progressFill"></div></div>

<main class="stage" id="deck">

<!-- SLIDE 1: TITLE -->
<section class="slide active" data-title="Title & Horizon Thesis">
  <div>
    <div class="kicker"><span>Keynote 07 of 07 · Frontier Horizon (2026–2028)</span><span class="tag">What Comes Next</span></div>
    <h1>The 2026–2028 <em>Frontier Horizon</em></h1>
    <p class="lead">After chatbots, RAG, and enterprise agents, four hard physics, biology, and systems walls will decide the next decade of enduring AI companies: Silicon &amp; Optics, Real-Time Voice, Closed-Loop Drug Discovery, and World Models &amp; Neural MRI Scans.</p>
  </div>

  <div class="grid-4">
    <div class="panel panel-accent">
      <div class="kpi-num accent">~100×</div>
      <div class="kpi-lbl">Energy to move a number from HBM vs. multiplying it on chip</div>
    </div>
    <div class="panel">
      <div class="kpi-num">200–350 ms</div>
      <div class="kpi-lbl">Natural human turn-taking window that voice AI must hit</div>
    </div>
    <div class="panel">
      <div class="kpi-num">20 Years</div>
      <div class="kpi-lbl">Statutory monopoly of a composition-of-matter molecule patent</div>
    </div>
    <div class="panel">
      <div class="kpi-num">14×</div>
      <div class="kpi-lbl">Effective model-size gain from verified test-time search (Snell et al.)</div>
    </div>
  </div>

  <div class="panel">
    <h3>Four Frontier Waves Covered in Plain English</h3>
    <div class="grid-4">
      <div><strong>1. Silicon &amp; Optics:</strong> Memory walls, 100+ kW racks, and optical links.</div>
      <div><strong>2. Duplex Voice:</strong> Sub-300 ms streaming pipelines &amp; clean barge-in.</div>
      <div><strong>3. Scientific &amp; Bio AI:</strong> Active learning &amp; automated wet labs.</div>
      <div><strong>4. World &amp; Interp:</strong> 3D physics &amp; Sparse Autoencoder audits.</div>
    </div>
  </div>

  <div class="slide-foot"><span>Source: Researched Frontier Dossiers (Domains 08, 10, 17, 18) + Anchor Papers</span><span>Use ← / → keys to navigate</span></div>
</section>

<!-- SLIDE 2: WAVE 1 SILICON PROBLEM -->
<section class="slide" data-title="Wave 1: Silicon & Memory Physics">
  <div>
    <div class="kicker"><span>02 · Frontier Wave 1 (AI Hardware &amp; Custom Silicon)</span><span class="tag">Physics Bottleneck</span></div>
    <h2>10,000 Chefs Waiting on a <em>One-Lane Country Road</em></h2>
    <p class="lead">Moving a weight from off-chip HBM memory to a math core costs ~100× more energy and far more time than multiplying it. Copper links hit hard heat walls at 1–2 meters, and single AI racks now pull 100+ kilowatts.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 230" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Memory bandwidth bottleneck vs compute cores">
      <rect x="24" y="34" width="240" height="150" rx="6" fill="var(--card)" stroke="var(--ink)" stroke-width="1.6"/>
      <text x="44" y="64" font-family="Segoe UI, sans-serif" font-size="15" font-weight="700" fill="var(--ink)">Off-Chip HBM Stacks</text>
      <text x="44" y="88" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--muted)">Model weights &amp; KV cache</text>
      <text x="44" y="112" font-family="Consolas, monospace" font-size="12" fill="var(--rust)">~100× energy per byte moved</text>
      <text x="44" y="138" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Scarce SK Hynix / Micron supply</text>
      <text x="44" y="160" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">TSMC CoWoS packaging choke</text>

      <!-- Narrow pipe -->
      <rect x="264" y="96" width="220" height="26" fill="var(--rust)" fill-opacity="0.2" stroke="var(--rust)" stroke-width="2"/>
      <text x="374" y="114" text-anchor="middle" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">MEMORY BUS BOTTLENECK</text>

      <rect x="484" y="34" width="250" height="150" rx="6" fill="var(--sand)" stroke="var(--ink)" stroke-width="1.6"/>
      <text x="504" y="64" font-family="Segoe UI, sans-serif" font-size="15" font-weight="700" fill="var(--ink)">10,000+ Matrix Cores</text>
      <text x="504" y="88" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--ink)">Idle up to 95% during decode</text>
      <text x="504" y="112" font-family="Consolas, monospace" font-size="12" fill="var(--espresso)">Peak FLOPs ≠ Real Tok/s/MW</text>
      <text x="504" y="138" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">18–24 mo tape-out ($50M–$150M+)</text>
      <text x="504" y="160" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">90% of chip startups die on compilers</text>

      <!-- Optical link -->
      <line x1="734" y1="109" x2="796" y2="109" stroke="var(--rust)" stroke-width="3" stroke-dasharray="6 4"/>
      <polygon points="796,109 788,104 788,114" fill="var(--rust)"/>

      <rect x="800" y="34" width="216" height="150" rx="6" fill="var(--card)" stroke="var(--rust)" stroke-width="2"/>
      <text x="818" y="64" font-family="Segoe UI, sans-serif" font-size="15" font-weight="700" fill="var(--rust)">Next: Optical Links</text>
      <text x="818" y="88" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--ink)">Co-Packaged Optics (CPO)</text>
      <text x="818" y="112" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Copper wall at 1–2 meters</text>
      <text x="818" y="136" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Laser links on chip package</text>
      <text x="818" y="160" font-family="Consolas, monospace" font-size="11" fill="var(--espresso)">Ayar Labs · Lightmatter · TPU v4</text>

      <text x="24" y="212" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Anchor papers: Roofline Model (CACM 2009) · TPU v4 Optically Reconfigurable Supercomputer (ISCA 2023)</text>
    </svg>
  </div>

  <div class="slide-foot"><span>Customers buy tokens per second per megawatt per dollar across 1,024+ chips — never peak single-chip TOPS</span><span>Slide 2 of 12</span></div>
</section>

<!-- SLIDE 3: WAVE 1 HARDWARE LANDSCAPE -->
<section class="slide" data-title="Wave 1: Silicon Winners & Moats">
  <div>
    <div class="kicker"><span>03 · Silicon Architecture Tradeoffs</span><span class="tag">Who Wins &amp; Why</span></div>
    <h2>Five Distinct Bets Against the <em>Memory Wall</em></h2>
    <p class="lead">Generic systolic arrays are 40-year-old public math. Real hardware moats live in compiler stacks, wafer-scale power delivery, and co-packaged silicon photonics.</p>
  </div>

  <table>
    <thead>
      <tr>
        <th>Company</th>
        <th>Architectural Bet</th>
        <th>Strength &amp; Tradeoff</th>
        <th>Business Model</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>NVIDIA</strong></td>
        <td>Full-stack GPU + NVLink + CUDA/TensorRT</td>
        <td>Unmatched 18-year software moat; 70%+ rack margins</td>
        <td>Vertically integrated datacenter racks</td>
      </tr>
      <tr>
        <td><strong>Groq</strong></td>
        <td>Massive on-chip SRAM, zero off-chip HBM</td>
        <td>300–1,000+ tok/s decode; high capex per GB (~230 MB/chip)</td>
        <td>GroqCloud fast API + sovereign rack deals</td>
      </tr>
      <tr>
        <td><strong>Cerebras</strong></td>
        <td>Intact dinner-plate Wafer-Scale Engine (WSE-3)</td>
        <td>Petabytes/sec on-wafer bandwidth; complex vertical power delivery</td>
        <td>$2M–$3M+ appliances + hosted fast inference</td>
      </tr>
      <tr>
        <td><strong>Tenstorrent</strong></td>
        <td>RISC-V chiplets + open Ethernet mesh</td>
        <td>Skips proprietary InfiniBand/NVLink; open compiler ecosystem</td>
        <td>Accelerator cards + silicon IP licensing</td>
      </tr>
      <tr>
        <td><strong>Ayar Labs &amp; Lightmatter</strong></td>
        <td>Photonic laser interconnects on package</td>
        <td>Wins regardless of GPU vs. ASIC winner; sub-micron yield moat</td>
        <td>Picks-and-shovels optical interconnect chiplets</td>
      </tr>
    </tbody>
  </table>

  <div class="slide-foot"><span>Software compiler velocity decides whether fast silicon ever reaches customer workloads</span><span>Slide 3 of 12</span></div>
</section>

<!-- SLIDE 4: WAVE 2 VOICE LATENCY WATERFALL -->
<section class="slide" data-title="Wave 2: Real-Time Voice Waterfall">
  <div>
    <div class="kicker"><span>04 · Frontier Wave 2 (Real-Time Voice &amp; Multimodal)</span><span class="tag">Latency Physics</span></div>
    <h2>Why Voice AI Breaks the Moment Latency Crosses <em>500 Milliseconds</em></h2>
    <p class="lead">Humans take conversational turns in 200–350 ms. A naive stitched pipeline (Whisper → LLM → TTS → MP3) hits 1,050–2,400 ms, talks over interruptions, and makes callers yell "REPRESENTATIVE!" within 15 seconds.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 230" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Voice turn latency waterfall comparison">
      <text x="20" y="26" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--espresso)">CHAINED TURN-TAKING WATERFALL: NAIVE PIPELINE (1,050 ms) VS. STREAMING DUPLEX (&lt;300 ms)</text>

      <!-- Naive bar -->
      <text x="20" y="64" font-family="Segoe UI, sans-serif" font-size="12" font-weight="700" fill="var(--muted)">Naive Stitched Stack (1,050 ms — 3× Human Pacing)</text>
      <rect x="20" y="74" width="210" height="32" fill="var(--sand)" stroke="var(--ink)"/>
      <text x="125" y="95" text-anchor="middle" font-family="Consolas, monospace" font-size="11" fill="var(--ink)">VAD 300ms</text>
      <rect x="230" y="74" width="120" height="32" fill="var(--card)" stroke="var(--ink)"/>
      <text x="290" y="95" text-anchor="middle" font-family="Consolas, monospace" font-size="11" fill="var(--ink)">ASR 150ms</text>
      <rect x="350" y="74" width="270" height="32" fill="var(--sand)" stroke="var(--ink)"/>
      <text x="485" y="95" text-anchor="middle" font-family="Consolas, monospace" font-size="11" fill="var(--ink)">LLM TTFT 350ms</text>
      <rect x="620" y="74" width="130" height="32" fill="var(--card)" stroke="var(--ink)"/>
      <text x="685" y="95" text-anchor="middle" font-family="Consolas, monospace" font-size="11" fill="var(--ink)">TTS 150ms</text>
      <rect x="750" y="74" width="100" height="32" fill="var(--rust)" fill-opacity="0.25" stroke="var(--rust)"/>
      <text x="800" y="95" text-anchor="middle" font-family="Consolas, monospace" font-size="11" fill="var(--rust)">Net 100ms</text>

      <!-- Target line -->
      <line x1="280" y1="54" x2="280" y2="195" stroke="var(--rust)" stroke-width="2" stroke-dasharray="5 4"/>
      <text x="288" y="192" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">350 ms Human Turn Ceiling</text>

      <!-- Streaming Duplex bar -->
      <text x="20" y="138" font-family="Segoe UI, sans-serif" font-size="12" font-weight="700" fill="var(--rust)">Full-Duplex Streaming / Native Speech-to-Speech (~220–280 ms)</text>
      <rect x="20" y="148" width="230" height="32" rx="3" fill="var(--rust)"/>
      <text x="135" y="169" text-anchor="middle" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="#fbf7f0">WebRTC Edge + Semantic Endpoint + SSM TTS</text>

      <text x="20" y="218" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Critical systems engineering: instant barge-in buffer flush, truncating assistant history to heard words, PCI-DSS DTMF masking</text>
    </svg>
  </div>

  <div class="slide-foot"><span>Anchor papers: Whisper (ICML 2023) · Moshi Full-Duplex (Kyutai 2024) · VALL-E / Neural Audio Codecs</span><span>Slide 4 of 12</span></div>
</section>

<!-- SLIDE 5: WAVE 2 VOICE ECOSYSTEM -->
<section class="slide" data-title="Wave 2: Voice Winners & Moats">
  <div>
    <div class="kicker"><span>05 · Real-Time Voice Stack</span><span class="tag">Commercial Winners</span></div>
    <h2>Voice AI Is a <em>Real-Time Telecom &amp; Audio-Codec Problem</em></h2>
    <p class="lead">Stitching Whisper + GPT + Twilio over HTTP webhooks has zero moat. Enduring leaders own sub-100ms acoustic architectures, global WebRTC edge routing, or deep contact-center compliance.</p>
  </div>

  <div class="grid-3">
    <div class="panel panel-accent">
      <h3>ElevenLabs</h3>
      <p>Won expressive prosody and realism first, then expanded into low-latency <code>Flash</code> streaming, multilingual dubbing, and conversational agents — powered by a viral self-serve creator funnel into enterprise volume deals.</p>
    </div>
    <div class="panel panel-accent">
      <h3>Deepgram &amp; Cartesia</h3>
      <p><strong>Deepgram</strong> owns noisy 8 kHz telephony ASR (<code>Nova</code>). <strong>Cartesia</strong> built State-Space Model (SSM) TTS (<code>Sonic</code>) for sub-100ms time-to-first-audio-byte, beating autoregressive transformers on latency.</p>
    </div>
    <div class="panel panel-accent">
      <h3>LiveKit</h3>
      <p>Open-source WebRTC edge mesh powering ChatGPT's voice mode and thousands of voice startups — solving NAT traversal, jitter buffers, and global edge routing so AI teams do not become telecom engineers.</p>
    </div>
  </div>

  <div class="panel">
    <h3>Security Warning: Voice Cloning &amp; Biometric Fraud</h3>
    <p>3-second zero-shot voice cloning creates immediate executive-spoofing and call-center fraud risk. Enterprise voice platforms must pair low latency with <strong>cryptographic voice-consent grants, watermarking, and DTMF masking</strong> so credit card tones never touch model logs.</p>
  </div>

  <div class="slide-foot"><span>Real moats: native speech-to-speech duplex models, sub-100ms SSM TTS, and global WebRTC PoPs</span><span>Slide 5 of 12</span></div>
</section>

<!-- SLIDE 6: WAVE 3 BIOTECH & SCIENTIFIC AI -->
<section class="slide" data-title="Wave 3: Drug Discovery Reality">
  <div>
    <div class="kicker"><span>06 · Frontier Wave 3 (Biotech &amp; Scientific AI)</span><span class="tag">Biological Reality</span></div>
    <h2>Predicting a 3D Fold Is 5% of Making a Medicine — <em>Surviving Physiology Is 95%</em></h2>
    <p class="lead">A molecule can score in the 99th percentile for binding affinity on screen and still be worth $0 the moment it fails synthesis yield, liver clearance, or heart safety (hERG) in a real wet lab.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 225" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Drug discovery multi-objective cliff and wet-lab loop">
      <rect x="20" y="30" width="210" height="140" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="36" y="56" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">1. In-Silico Design</text>
      <text x="36" y="80" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">AlphaFold 3 · Boltz-2</text>
      <text x="36" y="100" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">RFdiffusion · ESM3</text>
      <text x="36" y="128" font-family="Consolas, monospace" font-size="11" fill="var(--espresso)">Fast: seconds per candidate</text>
      <text x="36" y="150" font-family="Consolas, monospace" font-size="11" fill="var(--muted)">99th-% docking score</text>

      <line x1="230" y1="100" x2="266" y2="100" stroke="var(--ink)" stroke-width="2"/>
      <polygon points="266,100 258,95 258,105" fill="var(--ink)"/>

      <rect x="268" y="30" width="250" height="140" rx="5" fill="var(--paper)" stroke="var(--rust)" stroke-width="2"/>
      <text x="284" y="56" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--rust)">2. The 10-Constraint Cliff</text>
      <text x="284" y="80" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">✗ 11 synthesis steps (3% yield)</text>
      <text x="284" y="100" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">✗ Liver clearance in 6 minutes</text>
      <text x="284" y="120" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">✗ Blocks heart hERG channel</text>
      <text x="284" y="150" font-family="Consolas, monospace" font-size="11" font-weight="700" fill="var(--rust)">Miss 1 of 10 → Value = $0</text>

      <line x1="518" y1="100" x2="554" y2="100" stroke="var(--ink)" stroke-width="2"/>
      <polygon points="554,100 546,95 546,105" fill="var(--ink)"/>

      <rect x="556" y="30" width="220" height="140" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="572" y="56" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">3. Active Wet-Lab Loop</text>
      <text x="572" y="80" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Robotic batch-controlled</text>
      <text x="572" y="100" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">assays (days–weeks cycle)</text>
      <text x="572" y="126" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Pick exact 50 experiments</text>
      <text x="572" y="148" font-family="Consolas, monospace" font-size="11" fill="var(--espresso)">Recursion · Isomorphic</text>

      <line x1="776" y1="100" x2="812" y2="100" stroke="var(--ink)" stroke-width="2"/>
      <polygon points="812,100 804,95 804,105" fill="var(--ink)"/>

      <rect x="814" y="30" width="206" height="140" rx="5" fill="var(--sand)" stroke="var(--rust)" stroke-width="2"/>
      <text x="830" y="56" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--rust)">4. Real Economic Moat</text>
      <text x="830" y="82" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">Composition-of-Matter</text>
      <text x="830" y="100" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">Molecule Patent</text>
      <text x="830" y="128" font-family="Consolas, monospace" font-size="11" font-weight="700" fill="var(--rust)">20-year FDA monopoly</text>
      <text x="830" y="150" font-family="Segoe UI, sans-serif" font-size="11" fill="var(--muted)">Not $50k/yr SaaS tools</text>

      <text x="20" y="206" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">One failed Phase II human clinical trial burns 5 years and $100M+. Clean proprietary wet-lab data beats open weights.</text>
    </svg>
  </div>

  <div class="slide-foot"><span>Winners: Isomorphic Labs (Lilly/Novartis deals) · Recursion (BioHive) · Generate:Biomedicines / ESM3 / Chai</span><span>Slide 6 of 12</span></div>
</section>

<!-- SLIDE 7: WAVE 4 TEST-TIME COMPUTE & WORLD MODELS -->
<section class="slide" data-title="Wave 4: Test-Time Compute & World Models">
  <div>
    <div class="kicker"><span>07 · Frontier Wave 4 (Beyond Static Text Pre-Training)</span><span class="tag">Next Research Pillars</span></div>
    <h2>When Web Text Runs Out: <em>Verified Search &amp; Persistent 3D Physics</em></h2>
    <p class="lead">Frontier pre-training runs now cost $100M–$1B+ while clean human text saturates. Two new scaling axes are taking over: spending compute at inference time with verifiers, and modeling true 3D physical permanence.</p>
  </div>

  <div class="grid-2">
    <div class="panel panel-accent">
      <h3>Scaling Test-Time Compute (Snell et al., 2024)</h3>
      <ul>
        <li><strong>The Discovery:</strong> Giving a smaller model extra inference-time search with a <strong>verifier</strong> can outperform a <strong>14× larger model</strong> on hard reasoning problems.</li>
        <li><strong>The Catch:</strong> It works <em>only</em> when intermediate steps can be verified (code tests, math proofs, formal rules). Without a verifier, thinking longer just produces a more elaborate hallucination.</li>
      </ul>
    </div>

    <div class="panel panel-accent">
      <h3>3D World Models vs. 2D Video Pixels</h3>
      <ul>
        <li><strong>The Video Illusion:</strong> A 2D video generator renders a falling glass that morphs into a spoon mid-air. Pretty pixels are not physics.</li>
        <li><strong>True World Models (Genie, V-JEPA, World Labs):</strong> Must remember what sits behind a closed door 60 seconds later and respond to camera/agent actions at 20–60 FPS for robotics, gaming, and architecture.</li>
      </ul>
    </div>
  </div>

  <div class="slide-foot"><span>Anchor papers: Chinchilla (NeurIPS 2022) · Genie (ICML 2024) · V-JEPA · Test-Time Compute (2024)</span><span>Slide 7 of 12</span></div>
</section>

<!-- SLIDE 8: WAVE 4 MECHANISTIC INTERPRETABILITY -->
<section class="slide" data-title="Wave 4: Neural MRI Scans">
  <div>
    <div class="kicker"><span>08 · Opening the Black Box</span><span class="tag">Mechanistic Interpretability</span></div>
    <h2>Why Asking a Model <em>"Why Did You Say That?"</em> Is Not an Audit</h2>
    <p class="lead">A model's text explanation is just another generated story, not a trace of the weights that fired. Sparse Autoencoders (SAEs) turn opaque polysemantic neurons into inspectable, steerable features.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 215" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Sparse Autoencoder untangling polysemantic neurons">
      <rect x="24" y="28" width="270" height="145" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.5"/>
      <text x="42" y="54" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">Raw Polysemantic Neuron</text>
      <text x="42" y="80" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">One neuron fires for dozens</text>
      <text x="42" y="98" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">of unrelated concepts at once:</text>
      <text x="42" y="124" font-family="Consolas, monospace" font-size="11" fill="var(--rust)">"Golden Gate" + "SQL" + "French"</text>
      <text x="42" y="152" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Superposition blocks direct audits</text>

      <line x1="294" y1="100" x2="348" y2="100" stroke="var(--rust)" stroke-width="2.5"/>
      <polygon points="348,100 340,95 340,105" fill="var(--rust)"/>

      <rect x="352" y="28" width="280" height="145" rx="5" fill="var(--sand)" stroke="var(--rust)" stroke-width="2"/>
      <text x="370" y="54" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--rust)">Sparse Autoencoder (SAE)</text>
      <text x="370" y="80" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">Projects dense activations into</text>
      <text x="370" y="98" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">millions of sparse, clean features</text>
      <text x="370" y="126" font-family="Consolas, monospace" font-size="11" fill="var(--espresso)">Scaling Monosemanticity (2024)</text>
      <text x="370" y="152" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Anthropic · OpenAI · Goodfire</text>

      <line x1="632" y1="100" x2="686" y2="100" stroke="var(--rust)" stroke-width="2.5"/>
      <polygon points="686,100 678,95 678,105" fill="var(--rust)"/>

      <rect x="690" y="28" width="326" height="145" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.5"/>
      <text x="708" y="54" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">Enterprise Audit &amp; Steering</text>
      <text x="708" y="80" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Inspect exact concept activations</text>
      <text x="708" y="100" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Catch hidden bias / safety drift</text>
      <text x="708" y="120" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Steer behavior without retraining</text>
      <text x="708" y="152" font-family="Consolas, monospace" font-size="11" fill="var(--rust)">"MRI scans for neural networks"</text>

      <text x="24" y="200" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Commercial pioneer: Goodfire (Ember platform) bringing mechanistic feature inspection to regulated enterprise audits</text>
    </svg>
  </div>

  <div class="slide-foot"><span>Mechanistic interpretability turns safety auditing from post-hoc guessing into causal circuit inspection</span><span>Slide 8 of 12</span></div>
</section>

<!-- SLIDE 9: CROSS-FRONTIER MOATS -->
<section class="slide" data-title="Commodities vs. Real Moats">
  <div>
    <div class="kicker"><span>09 · Strategic Synthesis</span><span class="tag">Where Value Sticks</span></div>
    <h2>Across All Four Frontier Waves, <em>Model Weights Commoditize — Loops &amp; Physics Do Not</em></h2>
    <p class="lead">Open releases rapidly match pure software architectures. Durable 2026–2028 businesses anchor on physical constraints, proprietary feedback loops, or statutory IP.</p>
  </div>

  <table>
    <thead>
      <tr>
        <th>Frontier Wave</th>
        <th>Fast-Commoditizing Layer</th>
        <th>Durable 2026–2028 Moat</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>Silicon &amp; Optics</strong></td>
        <td>Generic systolic arrays &amp; peak single-chip TOPS slides</td>
        <td>Compiler IR velocity, wafer-scale power/redundancy, co-packaged optical yield</td>
      </tr>
      <tr>
        <td><strong>Real-Time Voice</strong></td>
        <td>Stitched HTTP Whisper + LLM + Twilio webhooks</td>
        <td>Native full-duplex speech models, sub-100ms SSM TTS, global WebRTC PoPs &amp; PCI compliance</td>
      </tr>
      <tr>
        <td><strong>Biotech &amp; Bio AI</strong></td>
        <td>Standalone SMILES diffusion dashboards &amp; open co-folding weights</td>
        <td>20-year composition-of-matter molecule patents + uniform robotic wet-lab data</td>
      </tr>
      <tr>
        <td><strong>World &amp; Interp</strong></td>
        <td>2D pixel-only video clips &amp; post-hoc text self-explanations</td>
        <td>100k-GPU fault-tolerant training goodput, persistent 3D geometry, causal SAE feature maps</td>
      </tr>
    </tbody>
  </table>

  <div class="slide-foot"><span>Ask one question about any frontier startup: what cannot be replicated by an open-weight release 6 months later?</span><span>Slide 9 of 12</span></div>
</section>

<!-- SLIDE 10: WHERE OUR ANALYTICAL STACK FITS -->
<section class="slide" data-title="Our Analytical & Systems Toolkit">
  <div>
    <div class="kicker"><span>10 · Grounded Engineering Practice</span><span class="tag">Where Our Stack Fits</span></div>
    <h2>First-Principles Modeling &amp; <em>Verification Labs We Built Today</em></h2>
    <p class="lead">Even before owning a chip fab or wet lab, systems engineers can model memory bandwidth, distributed cluster goodput, and latency budgets from first principles.</p>
  </div>

  <div class="grid-3">
    <div class="panel panel-accent">
      <h3>Roofline &amp; Latency Sizing</h3>
      <p><code>inferlens-bench</code> (20 tests) + <code>roofline.html</code> compute exact KV-cache footprints, arithmetic intensity ridge points, and streaming TTFT/ITL tail latency curves.</p>
    </div>
    <div class="panel panel-accent">
      <h3>Cluster Goodput Lab</h3>
      <p><code>cluster-lab.html</code> models 3D distributed parallelism (<code>DP × TP × PP × CP</code>), collective communication overhead, and checkpointing goodput under hardware node failures.</p>
    </div>
    <div class="panel panel-accent">
      <h3>3-Way Live Market Census</h3>
      <p>Tracks <code>22,375</code> live AI roles across Startup ATS, Fortune 1000, and All-Market feeds — measuring where frontier skills convert into real hiring budgets right now.</p>
    </div>
  </div>

  <div class="slide-foot"><span>Transparent first-principles modeling prepares teams to size hardware, latency, and budgets accurately</span><span>Slide 10 of 12</span></div>
</section>

<!-- SLIDE 11: HONEST SCOPE BOUNDARIES -->
<section class="slide" data-title="What This Does Not Show">
  <div>
    <div class="kicker"><span>11 · Honest Engineering Boundaries</span><span class="tag">What This Does Not Show</span></div>
    <h2>Drawing a Hard Line Between <em>Analytical Models and Physical Frontier Labs</em></h2>
    <p class="lead">Frontier domains invite hype. Credible engineering states clearly what analytical models prove — and what only physical silicon, live carrier networks, wet labs, and 10,000-GPU clusters can prove.</p>
  </div>

  <div class="grid-2">
    <div class="panel panel-dashed">
      <h3><span class="badge badge-dashed">Boundary 1</span> No Physical Silicon Tape-Out or Live Carrier WER</h3>
      <p>Roofline curves, cluster parallelism models, and local transport budgets are <strong>sizing and architecture tools</strong>. They do not measure real fab yield, IR drop, thermal throttling, or live 8 kHz PSTN cellular Word Error Rate under carrier packet loss.</p>
    </div>
    <div class="panel panel-dashed">
      <h3><span class="badge badge-dashed">Boundary 2</span> No Wet-Lab Assays or 100B+ Pre-Training Weights</h3>
      <p>In-silico co-folding and evaluation harnesses are <strong>pre-clinical research and audit tools</strong>. They do not replace wet-lab synthesis, in-vivo toxicity, human clinical trials, or training 100B+ foundation weights and production SAEs on closed frontier models.</p>
    </div>
  </div>

  <div class="panel panel-double">
    <h3>The Core Discipline Across All 7 Keynotes</h3>
    <p>Every slide in this series separates <strong>verified empirical receipts</strong> from <strong>frontier research trajectories</strong> so executives and engineers can make capital decisions without illusions.</p>
  </div>

  <div class="slide-foot"><span>Honest epistemic boundaries protect technical credibility at the frontier</span><span>Slide 11 of 12</span></div>
</section>

<!-- SLIDE 12: CLOSING & NAVIGATION -->
<section class="slide" data-title="Horizon Takeaway & Series Hub">
  <div>
    <div class="kicker"><span>12 · Horizon Takeaway</span><span class="tag">Complete 7-Part Library</span></div>
    <h2>Build Today on Verified Systems — <em>Prepare Tomorrow for Physics &amp; Biology</em></h2>
    <p class="lead">The winners of 2026–2028 will pair today's production discipline (Keynotes 1–6) with deep fluency in memory/optical physics, sub-300ms duplex interaction, closed-loop wet labs, and verifiable inference-time search.</p>
  </div>

  <div class="panel panel-accent">
    <h3>Continue to the Flagship Master Keynote or Series Hub</h3>
    <p>
      <a href="00_state_of_production_ai_2026_keynote.html"><strong>Open 16-Slide Flagship Master Keynote →</strong></a> &nbsp;·&nbsp;
      <a href="index.html">Unified Keynote Series Hub (100 Slides)</a> &nbsp;·&nbsp;
      <a href="07_frontier_horizon_2026_2028.md">Read Keynote 7 Monograph (.md)</a> &nbsp;·&nbsp;
      <a href="../index.html">Portfolio Signal Desk Hub</a>
    </p>
  </div>

  <div class="slide-foot"><span>End of Keynote 7 · Complete 7-Part Deep-Dive Series + 16-Slide Master Keynote</span><span>Press Home to restart</span></div>
</section>

</main>

<nav class="dock" aria-label="Slide navigation">
  <button class="btn nav-btn" id="prevBtn" type="button">← Prev</button>
  <div class="dots" id="dotsWrap"></div>
  <button class="btn btn-accent nav-btn" id="nextBtn" type="button">Next →</button>
</nav>

<script>
(function() {
  const slides = Array.from(document.querySelectorAll(".slide"));
  const counter = document.getElementById("slideCounter");
  const fill = document.getElementById("progressFill");
  const prevBtn = document.getElementById("prevBtn");
  const nextBtn = document.getElementById("nextBtn");
  const dotsWrap = document.getElementById("dotsWrap");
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
