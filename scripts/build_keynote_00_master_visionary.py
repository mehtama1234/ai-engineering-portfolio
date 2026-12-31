"""Build zero-CDN, Ink-and-Paper 16-slide Flagship Master Keynote: The 2026 State of Production AI."""
from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_HTML = REPO_ROOT / "docs" / "keynotes" / "00_state_of_production_ai_2026_keynote.html"


def build_html() -> str:
    return """<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>The 2026 State of Production AI — Flagship 16-Slide Master Keynote</title>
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
  a:hover { opacity: 0.82; }

  .topbar {
    position: sticky; top: 0; z-index: 50;
    min-height: 50px; padding: 6px 22px;
    background: var(--card); border-bottom: 1px solid var(--rule);
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
    font-family: var(--sans); font-size: 14px;
  }
  .topbar-left { display: flex; align-items: center; gap: 14px; }
  .brand { font-weight: 700; letter-spacing: 0.05em; text-transform: uppercase; font-size: 13px; color: var(--ink); border: 0; }
  .step-pill {
    font-family: var(--mono); font-size: 13px; color: var(--muted);
    padding: 3px 10px; border: 1px solid var(--rule); border-radius: 999px; background: var(--paper);
  }
  .topbar-right { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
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
  .progress-fill { height: 100%; background: var(--rust); width: 6.25%; transition: width 220ms ease; }

  .stage { max-width: 1240px; margin: 22px auto 104px; padding: 0 22px; }
  .slide {
    display: none;
    background: var(--card);
    border: 1px solid var(--rule);
    border-top: 4px double var(--ink);
    border-bottom: 4px double var(--ink);
    padding: 36px 46px 32px;
    min-height: 660px;
    box-shadow: 0 10px 30px rgba(43, 38, 34, 0.07);
  }
  .slide.active { display: flex; flex-direction: column; justify-content: space-between; gap: 20px; }

  .kicker {
    font-family: var(--sans); font-size: 12px; font-weight: 700;
    text-transform: uppercase; letter-spacing: 0.11em; color: var(--muted);
    display: flex; align-items: center; justify-content: space-between;
    border-bottom: 1px solid var(--rule); padding-bottom: 10px;
  }
  .kicker .tag { color: var(--rust); }

  h1, h2 {
    font-family: var(--serif); font-weight: 700; margin: 10px 0 8px;
    line-height: 1.13; letter-spacing: -0.018em; color: var(--ink);
  }
  h1 { font-size: clamp(32px, 3.8vw, 48px); }
  h2 { font-size: clamp(25px, 2.9vw, 36px); }
  h1 em, h2 em { font-style: italic; font-weight: 400; color: var(--rust); }
  .lead { font-size: 18px; color: var(--muted); margin: 0 0 6px; max-width: 82ch; }

  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; align-items: stretch; }
  .grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; align-items: stretch; }
  .grid-4 { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }

  .panel {
    background: var(--paper); border: 1px solid var(--rule);
    padding: 16px 18px; border-radius: 4px;
  }
  .panel-accent { border-left: 4px solid var(--rust); }
  .panel-dashed { border: 1.5px dashed var(--muted); background: var(--paper); }
  .panel-double { border: 3px double var(--rust); background: var(--rust-soft); }
  .panel h3 {
    font-family: var(--sans); font-size: 13px; font-weight: 700;
    text-transform: uppercase; letter-spacing: 0.06em; margin: 0 0 7px; color: var(--espresso);
    display: flex; align-items: center; gap: 8px;
  }
  .panel p, .panel li { font-size: 15px; margin: 0 0 5px; color: var(--ink); }
  .panel ul { margin: 4px 0 0; padding-left: 18px; }

  .kpi-num { font-family: var(--mono); font-size: 28px; font-weight: 700; color: var(--ink); line-height: 1.1; }
  .kpi-num.accent { color: var(--rust); }
  .kpi-lbl { font-family: var(--sans); font-size: 12.5px; color: var(--muted); margin-top: 4px; }

  .svg-frame {
    background: var(--paper); border: 1px solid var(--rule); border-radius: 4px;
    padding: 14px 16px; width: 100%; overflow-x: auto;
  }
  .svg-frame svg { width: 100%; height: auto; display: block; }

  .aha-strip {
    background: var(--rust-soft); border-left: 4px solid var(--rust);
    padding: 12px 16px; border-radius: 0 4px 4px 0;
    font-family: var(--sans); font-size: 14.5px; color: var(--ink);
  }
  .aha-strip strong { color: var(--rust); text-transform: uppercase; letter-spacing: 0.05em; font-size: 12px; margin-right: 8px; }

  .notes-box {
    display: none;
    background: var(--sand); border: 1px dashed var(--muted); border-radius: 4px;
    padding: 12px 16px; font-family: var(--sans); font-size: 13.5px; color: var(--espresso);
  }
  body.show-notes .notes-box { display: block; }
  .notes-box strong { color: var(--rust); text-transform: uppercase; font-size: 11.5px; letter-spacing: 0.07em; display: block; margin-bottom: 3px; }

  .slide-foot {
    display: flex; justify-content: space-between; align-items: center; gap: 12px;
    border-top: 1px solid var(--rule); padding-top: 10px;
    font-family: var(--sans); font-size: 12.5px; color: var(--muted);
  }

  .dock {
    position: fixed; bottom: 0; left: 0; right: 0; z-index: 50;
    background: var(--card); border-top: 1px solid var(--rule);
    padding: 8px 20px;
    display: flex; align-items: center; justify-content: space-between; gap: 10px;
    font-family: var(--sans);
  }
  .dots { display: flex; gap: 5px; flex-wrap: wrap; justify-content: center; }
  .dot {
    min-width: 30px; min-height: 30px; border-radius: 4px;
    border: 1px solid var(--rule); background: var(--paper); color: var(--muted);
    font-family: var(--mono); font-size: 12px; cursor: pointer;
  }
  .dot.active { background: var(--rust); color: #fbf7f0; border-color: var(--rust); font-weight: 700; }
  .nav-btn { min-height: 40px; min-width: 92px; justify-content: center; }

  @media (max-width: 880px) {
    .slide { padding: 22px 16px; min-height: auto; }
    .grid-2, .grid-3, .grid-4 { grid-template-columns: 1fr; }
    .dots { display: none; }
  }
  @media print {
    .topbar, .progress-track, .dock, .notes-box { display: none !important; }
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
    <a class="brand" href="index.html">← Keynote Series Hub</a>
    <span class="step-pill" id="slideCounter">Slide 1 of 16</span>
  </div>
  <div class="topbar-right">
    <a class="btn" href="00_state_of_production_ai_2026.md">Executive Brief (.md)</a>
    <button class="btn" id="notesBtn" type="button" title="Toggle Presenter Notes (N)">Notes (N)</button>
    <button class="btn" id="themeBtn" type="button">Dark Paper</button>
    <button class="btn btn-accent" type="button" onclick="window.print()">Print / PDF</button>
  </div>
</header>
<div class="progress-track"><div class="progress-fill" id="progressFill"></div></div>

<main class="stage" id="deck">

<!-- SLIDE 1: TITLE & MANIFESTO -->
<section class="slide active" data-title="From Chat Demos to Verified Systems">
  <div>
    <div class="kicker"><span>Flagship Master Keynote · 2026 Empirical Edition</span><span class="tag">Executive Stage Deck</span></div>
    <h1>The 2026 State of Production AI:<br/><em>From Chat Demos to Verified Systems</em></h1>
    <p class="lead">Anyone can build an impressive AI demo in an afternoon. The companies winning real revenue, trust, and talent in 2026 are the ones wrapping probabilistic models in deterministic, auditable, cost-capped engineering.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 165" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Transition from 2024 Chat Demos to 2026 Verified Systems">
      <rect x="20" y="22" width="380" height="120" rx="6" fill="var(--card)" stroke="var(--muted)" stroke-width="1.5" stroke-dasharray="6 4"/>
      <text x="42" y="52" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--muted)">2024–2025: THE DEMO ERA</text>
      <text x="42" y="78" font-family="Georgia, serif" font-size="18" font-weight="700" fill="var(--ink)">Unbounded Chat Prototypes</text>
      <text x="42" y="104" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--muted)">Prompt tweaks · Unchecked citations · Uncapped token bills</text>
      <text x="42" y="126" font-family="Consolas, monospace" font-size="12" fill="var(--muted)">Result: 7% adoption &amp; frozen legal reviews</text>

      <!-- Arrow -->
      <line x1="418" y1="82" x2="590" y2="82" stroke="var(--rust)" stroke-width="3"/>
      <polygon points="594,82 582,75 582,89" fill="var(--rust)"/>
      <text x="504" y="68" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="12" font-weight="700" fill="var(--rust)">THE 2026 SHIFT</text>
      <text x="504" y="102" text-anchor="middle" font-family="Consolas, monospace" font-size="11" fill="var(--espresso)">Verification + Control</text>

      <rect x="612" y="22" width="408" height="120" rx="6" fill="var(--sand)" stroke="var(--rust)" stroke-width="2.2"/>
      <text x="634" y="52" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--rust)">2026+: THE PRODUCTION ERA</text>
      <text x="634" y="78" font-family="Georgia, serif" font-size="18" font-weight="700" fill="var(--ink)">Verified, Auditable AI Systems</text>
      <text x="634" y="104" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--ink)">Bounded agents · Runtime shields · Citation &amp; cost gates</text>
      <text x="634" y="126" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">Result: Signed receipts &amp; measurable ROI</text>
    </svg>
  </div>

  <div class="grid-4">
    <div class="panel panel-accent">
      <div class="kpi-num accent">23,324</div>
      <div class="kpi-lbl">Live AI postings audited across Startups, Fortune 1000 &amp; Open Market</div>
    </div>
    <div class="panel">
      <div class="kpi-num">6 Pillars</div>
      <div class="kpi-lbl">Production disciplines where real enterprise payroll concentrates</div>
    </div>
    <div class="panel">
      <div class="kpi-num">4 Waves</div>
      <div class="kpi-lbl">2026–2028 frontier bottlenecks in physics, voice, bio &amp; world models</div>
    </div>
    <div class="panel">
      <div class="kpi-num">6 Systems</div>
      <div class="kpi-lbl">Standalone public proof repos with reproducible CI receipts</div>
    </div>
  </div>

  <div class="notes-box"><strong>Presenter Note</strong>Open by framing the room's shared pain: everyone has seen a brilliant 3-minute AI demo, yet almost nobody has shipped one that survived Security, Legal, Finance, and a messy Monday morning. This keynote shows how the winners cross that gap.</div>
  <div class="slide-foot"><span>Use ← / → or Space to navigate · Press N for presenter notes</span><span>Slide 1 of 16</span></div>
</section>

<!-- SLIDE 2: THE 22,375-JOB REALITY CHECK -->
<section class="slide" data-title="The 23,324-Job Reality Check">
  <div>
    <div class="kicker"><span>02 · Empirical Grounding</span><span class="tag">Follow the Payroll</span></div>
    <h2>Ignore the Hype Cycle — <em>Follow Where Companies Spend Real Payroll</em></h2>
    <p class="lead">Across 23,324 live AI roles audited across 100% of the Fortune 1000 (0 opaque sectors), Startups, and 660 Open-Market employers, top pay and fastest hiring concentrate in Security, Inference, Forward-Deployed Delivery (#2 open market), and Physical AI (tied #4).</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 250" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Top median base salaries in 2026 AI hiring">
      <text x="18" y="24" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--espresso)">HIGHEST-PAID PRODUCTION AI DISCIPLINES (OBSERVED 2026 MEDIAN USD BASE)</text>
      <line x1="300" y1="42" x2="300" y2="212" stroke="var(--rule)" stroke-width="1.5"/>
      <line x1="300" y1="212" x2="980" y2="212" stroke="var(--rule)" stroke-width="1.5"/>

      <text x="288" y="66" text-anchor="end" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--rust)">AI Security, Safety &amp; Risk (Open Market)</text>
      <rect x="300" y="50" width="600" height="24" rx="3" fill="var(--rust)"/>
      <text x="910" y="67" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--rust)">$240,000</text>

      <text x="288" y="102" text-anchor="end" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--ink)">Inference, Serving &amp; Platform (Fortune 1000)</text>
      <rect x="300" y="86" width="572" height="24" rx="3" fill="var(--rust)" fill-opacity="0.82"/>
      <text x="882" y="103" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--ink)">$228,675</text>

      <text x="288" y="138" text-anchor="end" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--ink)">Forward-Deployed AI Delivery (Fortune 1000)</text>
      <rect x="300" y="122" width="557" height="24" rx="3" fill="var(--rust)" fill-opacity="0.68"/>
      <text x="867" y="139" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--ink)">$222,775</text>

      <text x="288" y="174" text-anchor="end" font-family="Segoe UI, sans-serif" font-size="13" font-weight="600" fill="var(--ink)">Robotics &amp; Physical AI (Fortune 1000)</text>
      <rect x="300" y="158" width="506" height="24" rx="3" fill="var(--sand)" stroke="var(--ink)"/>
      <text x="816" y="175" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--ink)">$202,323</text>

      <text x="288" y="206" text-anchor="end" font-family="Segoe UI, sans-serif" font-size="13" font-weight="600" fill="var(--muted)">Post-Training, RL &amp; Evals (Fortune 1000)</text>
      <rect x="300" y="190" width="504" height="20" rx="3" fill="var(--sand)" stroke="var(--rule)"/>
      <text x="814" y="205" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--muted)">$201,751</text>

      <text x="300" y="236" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Three-Corpus Scope: 21,328 Startup ATS · 1,058 F1000 live roles (262 hiring firms, 0 opaque sectors) · 938 Open-Market roles (660 employers)</text>
    </svg>
  </div>

  <div class="aha-strip"><strong>Aha Insight</strong>The pay premium has flipped from "building a clever prototype" to "making an AI system safe, cheap, verifiable, and live inside real operations."</div>
  <div class="notes-box"><strong>Presenter Note</strong>Point out that Security ($240k), Inference ($228.7k), and Forward-Deployed Delivery ($222.8k) sit at the very top of the salary ladder. Companies already have access to frontier models; they lack the engineers who can make them survive production.</div>
  <div class="slide-foot"><span>Source: Live 3-Way Job Census (Dec 2026 verified JSON feeds)</span><span>Slide 2 of 16</span></div>
</section>

<!-- SLIDE 3: THE ICEBERG OF AI FAILURE -->
<section class="slide" data-title="The Iceberg of AI Failure">
  <div>
    <div class="kicker"><span>03 · Root Cause Diagnosis</span><span class="tag">The 20 / 80 Rule</span></div>
    <h2>Why Most Enterprise AI Pilots Die: <em>The Iceberg Below the Demo</em></h2>
    <p class="lead">The language model is the 20% visible above the waterline. The 80% that sinks real budgets sits underneath — where messy data, security rules, latency budgets, and human workflows collide.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 275" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Iceberg of AI Production Systems">
      <!-- Waterline -->
      <line x1="20" y1="98" x2="1020" y2="98" stroke="var(--rust)" stroke-width="2.2" stroke-dasharray="7 5"/>
      <text x="998" y="90" text-anchor="end" font-family="Consolas, monospace" font-size="11.5" font-weight="700" fill="var(--rust)">WATERLINE: WHERE MOST DEMOS STOP</text>

      <!-- Above water tip -->
      <polygon points="370,98 490,22 610,98" fill="var(--card)" stroke="var(--ink)" stroke-width="2"/>
      <text x="490" y="66" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">20% VISIBLE</text>
      <text x="490" y="86" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Model API + Prompt</text>

      <!-- Underwater massive body -->
      <polygon points="248,104 732,104 776,256 204,256" fill="var(--sand)" stroke="var(--ink)" stroke-width="2"/>
      <text x="490" y="136" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="14.5" font-weight="700" fill="var(--rust)">80% UNDERWATER: PRODUCTION ENGINEERING</text>
      <text x="490" y="164" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">Runtime Security &amp; PII Redaction · Grounded Citations &amp; Abstention</text>
      <text x="490" y="190" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">Tail-Latency &amp; Cost Caps · Data Hygiene &amp; Automated Eval Gates</text>
      <text x="490" y="216" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">Legacy ERP/CRM Plumbing · Human Sign-Off &amp; Signed Audit Trails</text>
      <text x="490" y="242" text-anchor="middle" font-family="Consolas, monospace" font-size="11.5" font-weight="700" fill="var(--espresso)">Physical Safety Watchdogs &amp; Replayable Incident Forensics</text>

      <!-- Side callouts -->
      <rect x="14" y="128" width="182" height="106" rx="5" fill="var(--card)" stroke="var(--rule)"/>
      <text x="26" y="152" font-family="Segoe UI, sans-serif" font-size="12" font-weight="700" fill="var(--rust)">TYPICAL FAILURE</text>
      <text x="26" y="174" font-family="Segoe UI, sans-serif" font-size="11.5" fill="var(--ink)">$500k copilot sits in</text>
      <text x="26" y="192" font-family="Segoe UI, sans-serif" font-size="11.5" fill="var(--ink)">separate tab → 7% usage,</text>
      <text x="26" y="210" font-family="Segoe UI, sans-serif" font-size="11.5" fill="var(--ink)">frozen by Legal &amp; InfoSec.</text>

      <rect x="788" y="128" width="236" height="106" rx="5" fill="var(--card)" stroke="var(--rule)"/>
      <text x="802" y="152" font-family="Segoe UI, sans-serif" font-size="12" font-weight="700" fill="var(--espresso)">THE FIX</text>
      <text x="802" y="174" font-family="Segoe UI, sans-serif" font-size="11.5" fill="var(--ink)">Treat the model as one component</text>
      <text x="802" y="192" font-family="Segoe UI, sans-serif" font-size="11.5" fill="var(--ink)">inside a deterministic, auditable</text>
      <text x="802" y="210" font-family="Segoe UI, sans-serif" font-size="11.5" fill="var(--ink)">6-layer engineering stack.</text>
    </svg>
  </div>

  <div class="notes-box"><strong>Presenter Note</strong>This is the single most memorable visual for executives. When a pilot stalls, teams usually swap the model (the 20% tip) instead of fixing the 80% underwater.</div>
  <div class="slide-foot"><span>The 20/80 rule explains why better base models alone do not fix stalled deployments</span><span>Slide 3 of 16</span></div>
</section>

<!-- SLIDE 4: THE 6-LAYER VERIFIED AI STACK -->
<section class="slide" data-title="The 6-Layer Verified AI Stack">
  <div>
    <div class="kicker"><span>04 · Unified Architecture</span><span class="tag">The Complete Map</span></div>
    <h2>One Blueprint: <em>The Six Layers of a Verified Production AI System</em></h2>
    <p class="lead">Every durable AI deployment in 2026 rests on the same six engineering layers. Skip any one layer, and the system breaks under real users, auditors, or budgets.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 280" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Six-Layer Verified Production AI Stack">
      <!-- 6 Stacked horizontal architectural bands -->
      <rect x="24" y="12" width="992" height="38" rx="4" fill="var(--sand)" stroke="var(--rust)" stroke-width="1.8"/>
      <text x="44" y="36" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--rust)">LAYER 6 · REAL-WORLD DELIVERY</text>
      <text x="330" y="36" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--ink)">Physical Safety Envelopes (Robots/OT) &amp; 90-Day Human-in-the-Loop Enterprise Rollouts</text>

      <rect x="24" y="56" width="992" height="38" rx="4" fill="var(--card)" stroke="var(--ink)" stroke-width="1.3"/>
      <text x="44" y="80" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--espresso)">LAYER 5 · BOUNDED AGENTS</text>
      <text x="330" y="80" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--ink)">Step Budgets, Tool Allowlists, Historical Trace Replay &amp; Automated Pre-Release Gates</text>

      <rect x="24" y="100" width="992" height="38" rx="4" fill="var(--card)" stroke="var(--ink)" stroke-width="1.3"/>
      <text x="44" y="124" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--espresso)">LAYER 4 · SECURITY &amp; AUDIT</text>
      <text x="330" y="124" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--ink)">Prompt-Injection Firewalls, Privacy Redaction, Zero-Leak Keys &amp; Signed Audit Receipts</text>

      <rect x="24" y="144" width="992" height="38" rx="4" fill="var(--card)" stroke="var(--ink)" stroke-width="1.3"/>
      <text x="44" y="168" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--espresso)">LAYER 3 · GROUNDED KNOWLEDGE</text>
      <text x="330" y="168" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--ink)">Hybrid Retrieval, Exact Citation Verification &amp; Calibrated Abstention ("I Don't Know")</text>

      <rect x="24" y="188" width="992" height="38" rx="4" fill="var(--card)" stroke="var(--ink)" stroke-width="1.3"/>
      <text x="44" y="212" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--espresso)">LAYER 2 · DATA &amp; EVAL DISCIPLINE</text>
      <text x="330" y="212" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--ink)">Deduplication, Leakage Audits, Preference Alignment &amp; Regression Test Suites</text>

      <rect x="24" y="232" width="992" height="38" rx="4" fill="var(--sand)" stroke="var(--ink)" stroke-width="1.6"/>
      <text x="44" y="256" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--ink)">LAYER 1 · INFERENCE &amp; FINOPS</text>
      <text x="330" y="256" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--ink)">Memory-Bandwidth Serving, Multi-Cloud Failover, Latency SLOs &amp; Hard Spend Caps</text>
    </svg>
  </div>

  <div class="notes-box"><strong>Presenter Note</strong>Walk briefly from bottom (Layer 1: Fast, affordable serving) up to top (Layer 6: Physical &amp; customer reality). The next six slides unpack the single biggest "aha" insight from each layer.</div>
  <div class="slide-foot"><span>Each layer corresponds to a dedicated 12-slide deep dive in our Keynote Series Hub</span><span>Slide 4 of 16</span></div>
</section>

<!-- SLIDE 5: AHA #1 AGENTS -->
<section class="slide" data-title="Aha #1: Bounded Agents">
  <div>
    <div class="kicker"><span>05 · Aha Insight 1 of 6 (Autonomous Agents)</span><span class="tag">Control Before Autonomy</span></div>
    <h2>An Agent Without Guardrails Is Just an <em>Expensive Retry Loop</em></h2>
    <p class="lead">Giving a model unrestricted access to company tools creates silent failure loops. Production agent platforms wrap every step in hard budgets, read/write permissions, and pre-release replay checks.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 225" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Unbounded agent loop vs bounded control plane">
      <!-- Top path: Fragile -->
      <rect x="24" y="22" width="992" height="78" rx="5" fill="var(--card)" stroke="var(--muted)" stroke-dasharray="6 4"/>
      <text x="42" y="48" font-family="Segoe UI, sans-serif" font-size="12.5" font-weight="700" fill="var(--muted)">FRAGILE PROTOTYPE: UNBOUNDED LOOP</text>
      <text x="42" y="76" font-family="Consolas, monospace" font-size="13" fill="var(--ink)">User Request → LLM Calls Tool → Tool Fails → Retries 18× → Burns $42 → Mutates Wrong Record</text>

      <!-- Bottom path: Bounded -->
      <rect x="24" y="120" width="992" height="88" rx="5" fill="var(--sand)" stroke="var(--rust)" stroke-width="2"/>
      <text x="42" y="146" font-family="Segoe UI, sans-serif" font-size="12.5" font-weight="700" fill="var(--rust)">PRODUCTION PATTERN: BOUNDED CONTROL PLANE</text>
      <rect x="42" y="158" width="185" height="36" rx="3" fill="var(--card)" stroke="var(--ink)"/>
      <text x="134" y="181" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="12" font-weight="700" fill="var(--ink)">1. Policy &amp; Step Cap</text>
      <line x1="227" y1="176" x2="255" y2="176" stroke="var(--rust)" stroke-width="2"/>
      <rect x="255" y="158" width="195" height="36" rx="3" fill="var(--card)" stroke="var(--ink)"/>
      <text x="352" y="181" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="12" font-weight="700" fill="var(--ink)">2. Allowlisted Tools</text>
      <line x1="450" y1="176" x2="478" y2="176" stroke="var(--rust)" stroke-width="2"/>
      <rect x="478" y="158" width="210" height="36" rx="3" fill="var(--card)" stroke="var(--ink)"/>
      <text x="583" y="181" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="12" font-weight="700" fill="var(--ink)">3. Historical Replay Diff</text>
      <line x1="688" y1="176" x2="716" y2="176" stroke="var(--rust)" stroke-width="2"/>
      <rect x="716" y="158" width="280" height="36" rx="3" fill="var(--rust)"/>
      <text x="856" y="181" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="12" font-weight="700" fill="#fbf7f0">4. 24-Probe Gate + Human Sign-Off</text>
    </svg>
  </div>

  <div class="aha-strip"><strong>Verified Receipt</strong>Our production control plane enforces 24 automated pre-release probes (24/24 passing, 0 privacy leaks, 41.17 ms p95 latency) and requires explicit 3-role human sign-off before live promotion.</div>
  <div class="notes-box"><strong>Presenter Note</strong>Emphasize that autonomy is earned in stages. Start with bounded steps and trace replay diffs so an edit to a prompt is tested like a production database migration.</div>
  <div class="slide-foot"><span>Deep Dive: Keynote 01 — AI Agents in Production · Proof: ai-platform-mesh</span><span>Slide 5 of 16</span></div>
</section>

<!-- SLIDE 6: AHA #2 SECURITY & COMPLIANCE -->
<section class="slide" data-title="Aha #2: Runtime Security & Proof">
  <div>
    <div class="kicker"><span>06 · Aha Insight 2 of 6 (Security, Safety &amp; Compliance)</span><span class="tag">Defense in Depth</span></div>
    <h2>Classic Firewalls Cannot Read <em>Plain-English Attacks</em></h2>
    <p class="lead">Traditional network security blocks bad ports and SQL syntax. In AI systems, the attack hides inside an ordinary PDF, email, or support ticket — tricking the model into leaking private data or calling the wrong tool.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 225" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Four-layer runtime AI security shield">
      <rect x="20" y="34" width="225" height="145" rx="5" fill="var(--card)" stroke="var(--rust)" stroke-width="2"/>
      <text x="36" y="62" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">RING 1 · INPUT</text>
      <text x="36" y="86" font-family="Segoe UI, sans-serif" font-size="15" font-weight="700" fill="var(--ink)">Injection Shield</text>
      <text x="36" y="112" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">Detects direct &amp; indirect</text>
      <text x="36" y="130" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">instructions hidden in docs</text>
      <text x="36" y="160" font-family="Consolas, monospace" font-size="11.5" fill="var(--espresso)">41 / 42 attacks blocked</text>

      <line x1="245" y1="106" x2="275" y2="106" stroke="var(--ink)" stroke-width="2"/>
      <rect x="278" y="34" width="225" height="145" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="294" y="62" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--muted)">RING 2 · PRIVACY</text>
      <text x="294" y="86" font-family="Segoe UI, sans-serif" font-size="15" font-weight="700" fill="var(--ink)">PII &amp; PHI Redactor</text>
      <text x="294" y="112" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">Strips SSNs, patient IDs,</text>
      <text x="294" y="130" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">and secrets before model call</text>
      <text x="294" y="160" font-family="Consolas, monospace" font-size="11.5" fill="var(--espresso)">Zero persisted API keys</text>

      <line x1="503" y1="106" x2="533" y2="106" stroke="var(--ink)" stroke-width="2"/>
      <rect x="536" y="34" width="225" height="145" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="552" y="62" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--muted)">RING 3 · TOOLS</text>
      <text x="552" y="86" font-family="Segoe UI, sans-serif" font-size="15" font-weight="700" fill="var(--ink)">Least-Privilege Gate</text>
      <text x="552" y="112" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">Separates read vs. write;</text>
      <text x="552" y="130" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">blocks unauthorized actions</text>
      <text x="552" y="160" font-family="Consolas, monospace" font-size="11.5" fill="var(--espresso)">Deterministic policy rules</text>

      <line x1="761" y1="106" x2="791" y2="106" stroke="var(--ink)" stroke-width="2"/>
      <rect x="794" y="34" width="226" height="145" rx="5" fill="var(--sand)" stroke="var(--rust)" stroke-width="2"/>
      <text x="810" y="62" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">RING 4 · PROOF</text>
      <text x="810" y="86" font-family="Segoe UI, sans-serif" font-size="15" font-weight="700" fill="var(--ink)">Signed Audit Receipt</text>
      <text x="810" y="112" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">Tamper-evident hash chain</text>
      <text x="810" y="130" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">for every blocked/allowed call</text>
      <text x="810" y="160" font-family="Consolas, monospace" font-size="11.5" font-weight="700" fill="var(--rust)">Cuts CISO review to weeks</text>

      <text x="20" y="210" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Honesty matters: no single filter catches 100% forever (our firewall suite explicitly logs 1 known bypass case to prove layered defense is mandatory).</text>
    </svg>
  </div>

  <div class="aha-strip"><strong>Aha Insight</strong>AI Security commands the #1 median base salary ($240,000) in our Open-Market census because CISOs hold the master kill switch on enterprise deployment.</div>
  <div class="notes-box"><strong>Presenter Note</strong>Highlight our honesty here: reporting 41/42 attacks blocked and naming the 1 subtle bypass builds far more CISO trust than claiming a fake "100% unbreakable" firewall.</div>
  <div class="slide-foot"><span>Deep Dive: Keynote 02 — AI Security &amp; Compliance · Proof: trustplane-firewall</span><span>Slide 6 of 16</span></div>
</section>

<!-- SLIDE 7: AHA #3 INFERENCE & FINOPS -->
<section class="slide" data-title="Aha #3: Inference & Cost Physics">
  <div>
    <div class="kicker"><span>07 · Aha Insight 3 of 6 (Inference, Hosting &amp; Cost Control)</span><span class="tag">Systems Physics</span></div>
    <h2>Your AI Bill Is Set by <em>Memory Wires and Tail Latency</em>, Not Chip Speed</h2>
    <p class="lead">Generating text is like having 10,000 chefs waiting on a one-lane delivery road. Smart serving engines batch requests continuously, reuse memory caches, and enforce hard tenant spend ceilings.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 220" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Three levers that cut AI serving cost and latency">
      <rect x="20" y="24" width="315" height="172" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="38" y="52" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">LEVER 1 · MEMORY BANDWIDTH</text>
      <text x="38" y="78" font-family="Segoe UI, sans-serif" font-size="16" font-weight="700" fill="var(--ink)">Continuous Batching</text>
      <text x="38" y="106" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--muted)">Load model weights once from</text>
      <text x="38" y="126" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--muted)">HBM memory to serve dozens</text>
      <text x="38" y="146" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--muted)">of users simultaneously.</text>
      <text x="38" y="178" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--espresso)">590.8 tok/s measured peak</text>

      <rect x="362" y="24" width="315" height="172" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="380" y="52" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">LEVER 2 · RELIABILITY</text>
      <text x="380" y="78" font-family="Segoe UI, sans-serif" font-size="16" font-weight="700" fill="var(--ink)">Multi-Cloud Failover</text>
      <text x="380" y="106" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--muted)">Route automatically across</text>
      <text x="380" y="126" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--muted)">providers when latency spikes</text>
      <text x="380" y="146" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--muted)">or a region rate-limits you.</text>
      <text x="380" y="178" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--espresso)">10 / 10 failover drills green</text>

      <rect x="704" y="24" width="316" height="172" rx="5" fill="var(--sand)" stroke="var(--rust)" stroke-width="2"/>
      <text x="722" y="52" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">LEVER 3 · COST GOVERNANCE</text>
      <text x="722" y="78" font-family="Segoe UI, sans-serif" font-size="16" font-weight="700" fill="var(--ink)">Hard Tenant Caps</text>
      <text x="722" y="106" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--ink)">Enforce deterministic per-team</text>
      <text x="722" y="126" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--ink)">dollar ceilings + CSV ledgers</text>
      <text x="722" y="146" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--ink)">so loops never cause $50k bills.</text>
      <text x="722" y="178" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">Cost per verified outcome</text>
    </svg>
  </div>

  <div class="aha-strip"><strong>Aha Insight</strong>Measure cost per verified outcome — not raw price per million tokens. A cheap model that retries five times costs more than a right-sized, cached pipeline.</div>
  <div class="notes-box"><strong>Presenter Note</strong>CFOs love this slide. It explains in plain English why GPUs sit idle during single-user text generation and how batching + hard tenant caps make AI spend predictable.</div>
  <div class="slide-foot"><span>Deep Dive: Keynote 03 — Inference &amp; Multi-Cloud FinOps · Proof: inferlens-bench</span><span>Slide 7 of 16</span></div>
</section>

<!-- SLIDE 8: AHA #4 GROUNDED KNOWLEDGE & CLINICAL -->
<section class="slide" data-title="Aha #4: Grounded Citations & Abstention">
  <div>
    <div class="kicker"><span>08 · Aha Insight 4 of 6 (Grounded Search &amp; Regulated AI)</span><span class="tag">Proof Over Fluency</span></div>
    <h2>Confidence Without a Citation Is a <em>Legal and Clinical Liability</em></h2>
    <p class="lead">In healthcare, law, and finance, a smooth answer that invents one clause is worse than no answer at all. Production knowledge systems verify every claim against exact source spans — and know when to abstain.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 215" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Grounded citation verification and abstention pipeline">
      <rect x="20" y="34" width="215" height="135" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="36" y="62" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">1. Hybrid Search</text>
      <text x="36" y="88" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">Combines exact keyword</text>
      <text x="36" y="106" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">matching + semantic meaning</text>
      <text x="36" y="142" font-family="Consolas, monospace" font-size="11.5" font-weight="700" fill="var(--espresso)">97.2% top-5 recall</text>

      <line x1="235" y1="101" x2="270" y2="101" stroke="var(--ink)" stroke-width="2"/>
      <polygon points="270,101 262,96 262,106" fill="var(--ink)"/>

      <rect x="272" y="34" width="225" height="135" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="288" y="62" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">2. Span Verification</text>
      <text x="288" y="88" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">Every generated sentence</text>
      <text x="288" y="106" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">must map to a real quote</text>
      <text x="288" y="142" font-family="Consolas, monospace" font-size="11.5" font-weight="700" fill="var(--espresso)">1.000 top-rank precision</text>

      <line x1="497" y1="101" x2="532" y2="101" stroke="var(--rust)" stroke-width="2"/>
      <polygon points="532,101 524,96 524,106" fill="var(--rust)"/>

      <rect x="534" y="34" width="225" height="135" rx="5" fill="var(--sand)" stroke="var(--rust)" stroke-width="2"/>
      <text x="550" y="62" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--rust)">3. Smart Abstention</text>
      <text x="550" y="88" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">Weak evidence? Stop and</text>
      <text x="550" y="106" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">escalate to a human reviewer</text>
      <text x="550" y="142" font-family="Consolas, monospace" font-size="11.5" font-weight="700" fill="var(--rust)">Zero silent guesses</text>

      <line x1="759" y1="101" x2="794" y2="101" stroke="var(--ink)" stroke-width="2"/>
      <polygon points="794,101 786,96 786,106" fill="var(--ink)"/>

      <rect x="796" y="34" width="224" height="135" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="812" y="62" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">4. Compliance Bundle</text>
      <text x="812" y="88" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">HIPAA privacy scrubbing +</text>
      <text x="812" y="106" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">FDA 21 CFR Part 11 export</text>
      <text x="812" y="142" font-family="Consolas, monospace" font-size="11.5" font-weight="700" fill="var(--espresso)">Audit-ready ZIP log</text>
    </svg>
  </div>

  <div class="aha-strip"><strong>Aha Insight</strong>Teaching an AI system when to say "I don't have enough evidence — handing this to a clinician or analyst" is the single fastest way to earn Legal approval.</div>
  <div class="notes-box"><strong>Presenter Note</strong>In regulated industries, abstention is a feature, not a failure. Show how hybrid search + span verification + clinical audit bundles eliminate the fear of silent hallucinations.</div>
  <div class="slide-foot"><span>Deep Dive: Keynote 04 — Grounded Search &amp; Regulated AI · Proof: vericite-rag + clinical-audit-workbench</span><span>Slide 8 of 16</span></div>
</section>

<!-- SLIDE 9: AHA #5 POST-TRAINING & DATA HYGIENE -->
<section class="slide" data-title="Aha #5: The Dirty-Data Trap">
  <div>
    <div class="kicker"><span>09 · Aha Insight 5 of 6 (Post-Training &amp; Automated Evals)</span><span class="tag">Empirical Experiment</span></div>
    <h2>Stronger Optimization on Dirty Data <em>Actively Makes Your Model Worse</em></h2>
    <p class="lead">Teams spend fortunes tuning algorithms while ignoring duplicates, leaked test rows, and flipped labels. In our controlled preference-alignment sweep, cleaning the data alone delivered an 18.75-point accuracy jump.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 230" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Cleaned vs Uncleaned preference alignment accuracy curve">
      <text x="20" y="24" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--espresso)">CONTROLLED ALIGNMENT SWEEP: HOLDOUT WIN-RATE AS OPTIMIZATION PRESSURE INCREASES</text>
      <line x1="74" y1="46" x2="74" y2="188" stroke="var(--rule)" stroke-width="1.5"/>
      <line x1="74" y1="188" x2="620" y2="188" stroke="var(--rule)" stroke-width="1.5"/>
      <text x="64" y="56" text-anchor="end" font-family="Consolas, monospace" font-size="11.5" fill="var(--muted)">100%</text>
      <text x="64" y="122" text-anchor="end" font-family="Consolas, monospace" font-size="11.5" fill="var(--muted)">90%</text>
      <text x="64" y="188" text-anchor="end" font-family="Consolas, monospace" font-size="11.5" fill="var(--muted)">80%</text>

      <!-- Clean line stays 100% -->
      <line x1="90" y1="54" x2="590" y2="54" stroke="var(--rust)" stroke-width="3.5"/>
      <circle cx="590" cy="54" r="6" fill="var(--rust)"/>
      <text x="360" y="44" font-family="Segoe UI, sans-serif" font-size="12.5" font-weight="700" fill="var(--rust)">Cleaned Dataset: Holds 100.0% (6× Lower Loss)</text>

      <!-- Dirty line drops to 81.25% -->
      <polyline fill="none" stroke="var(--muted)" stroke-width="3" stroke-dasharray="7 5" points="90,54 250,62 420,108 590,178"/>
      <circle cx="590" cy="178" r="6" fill="var(--muted)"/>
      <text x="295" y="178" font-family="Segoe UI, sans-serif" font-size="12.5" font-weight="700" fill="var(--muted)">Uncleaned Data: Drops to 81.25%</text>

      <!-- Right summary card -->
      <rect x="656" y="40" width="364" height="162" rx="5" fill="var(--card)" stroke="var(--rust)" stroke-width="1.8"/>
      <text x="676" y="68" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--rust)">WHAT THE HYGIENE AUDIT CAUGHT</text>
      <text x="676" y="94" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--ink)">• Exact &amp; near-duplicate prompts removed</text>
      <text x="676" y="116" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--ink)">• 9.3% holdout test leakage eliminated</text>
      <text x="676" y="138" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--ink)">• Flipped human labels &amp; truncations fixed</text>
      <text x="676" y="172" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--rust)">Result: +18.75 pp · Loss 0.3925 → 0.0660</text>

      <text x="74" y="212" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Low Optimization Pressure (β=0.10) ───────────────────────────► High Optimization Pressure (β=0.50)</text>
    </svg>
  </div>

  <div class="aha-strip"><strong>Aha Insight</strong>Before buying more GPUs or tweaking training math, audit your preference data and lock your automated regression evals in CI.</div>
  <div class="notes-box"><strong>Presenter Note</strong>This chart always gets nods from engineering leaders. Pushing harder on noisy labels actively hurts reliability — clean data + locked evals beat brute-force tuning.</div>
  <div class="slide-foot"><span>Deep Dive: Keynote 05 — Post-Training &amp; Evals · Proof: dataforge-align (CPU smoke receipt)</span><span>Slide 9 of 16</span></div>
</section>

<!-- SLIDE 10: AHA #6 PHYSICAL AI & FIELD DELIVERY -->
<section class="slide" data-title="Aha #6: Colliding With Reality">
  <div>
    <div class="kicker"><span>10 · Aha Insight 6 of 6 (Physical AI &amp; Forward-Deployed Delivery)</span><span class="tag">Reality Bites</span></div>
    <h2>In the Real World, <em>95% Per Step Is Only 36% Over 20 Steps</em></h2>
    <p class="lead">Whether a robot arm faces factory glare or an enterprise architect faces four internal vetoes, winning requires deterministic safety envelopes and live-environment verification from Day 1.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 220" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Physical compounding cliff and enterprise four-veto gate">
      <!-- Left: Physical AI -->
      <rect x="20" y="20" width="484" height="180" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.5"/>
      <text x="40" y="48" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">PHYSICAL WORLD (ROBOTICS &amp; INDUSTRIAL OT)</text>
      <text x="40" y="76" font-family="Georgia, serif" font-size="18" font-weight="700" fill="var(--ink)">The Compounding Cliff: 0.95²⁰ = 35.8%</text>
      <text x="40" y="106" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--muted)">• Software crash = 50 ms retry. Physical crash = $15k actuator.</text>
      <text x="40" y="128" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--muted)">• Must run inside a 20–50 ms closed-loop control budget.</text>
      <text x="40" y="150" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--ink)"><strong>Rule:</strong> Keep torque, workspace &amp; E-stop watchdogs outside neural weights.</text>
      <text x="40" y="182" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--espresso)">Fortune 1000 Median Pay: $202,323 (#3 overall)</text>

      <!-- Right: Enterprise FDE -->
      <rect x="536" y="20" width="484" height="180" rx="5" fill="var(--sand)" stroke="var(--rust)" stroke-width="2"/>
      <text x="556" y="48" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">ENTERPRISE WORLD (FORWARD-DEPLOYED DELIVERY)</text>
      <text x="556" y="76" font-family="Georgia, serif" font-size="18" font-weight="700" fill="var(--ink)">Four Kill Switches — All 4 Must Pass</text>
      <text x="556" y="106" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--ink)">1. InfoSec (Zero-leak VPC/keys) &nbsp; 2. Legal (Holdout evals &amp; citations)</text>
      <text x="556" y="128" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--ink)">3. Finance (Capped outcome cost) &nbsp; 4. End-Users (Native 1-click flow)</text>
      <text x="556" y="150" font-family="Segoe UI, sans-serif" font-size="13" fill="var(--ink)"><strong>Rule:</strong> Ship a read-only human-in-the-loop wedge in 30 days.</text>
      <text x="556" y="182" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">Fortune 1000 Median Pay: $222,775 (#2 overall)</text>
    </svg>
  </div>

  <div class="notes-box"><strong>Presenter Note</strong>Connect the two halves cleanly: exactly 1 in 5 open AI jobs (20.0% — 118 Forward-Deployed #2 overall + 70 Physical AI tied #4) sit in Physical AI and Forward-Deployed Delivery because both bridge the gap between a clean lab and messy reality.</div>
  <div class="slide-foot"><span>Deep Dive: Keynote 06 — Physical AI &amp; Forward-Deployed Engineering</span><span>Slide 10 of 16</span></div>
</section>

<!-- SLIDE 11: THE 2026 BATTLEFIELD MAP -->
<section class="slide" data-title="The 2026 Battlefield Map">
  <div>
    <div class="kicker"><span>11 · Market Strategy</span><span class="tag">Where Moats Actually Live</span></div>
    <h2>The 2026 Battlefield: <em>Wrappers Churn — Flywheels and Physics Endure</em></h2>
    <p class="lead">Open-weight models rapidly compress pure prompt wrappers. Durable value concentrates in three defensible zones: proprietary workflow &amp; telemetry flywheels, outcome-priced operations, and hard physics or molecule patents.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 245" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="2026 AI Strategic Moat Matrix">
      <!-- 4 Quadrants -->
      <rect x="20" y="16" width="490" height="102" rx="5" fill="var(--card)" stroke="var(--muted)" stroke-dasharray="6 4"/>
      <text x="38" y="42" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--muted)">COMMODITY ZONE (HIGH CHURN)</text>
      <text x="38" y="66" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">Thin Chatbot Wrappers &amp; Generic Search</text>
      <text x="38" y="90" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">Basic RAG demos, stitched webhooks, unverified prompt templates</text>

      <rect x="530" y="16" width="490" height="102" rx="5" fill="var(--card)" stroke="var(--rust)" stroke-width="1.8"/>
      <text x="548" y="42" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">MOAT 1 · EMBEDDED WORKFLOW &amp; OUTCOMES</text>
      <text x="548" y="66" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">Palantir · Sierra · Decagon · Harvey · Glean</text>
      <text x="548" y="90" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">Live ERP/CRM ontology, outcome-based pricing, audit compliance packs</text>

      <rect x="20" y="132" width="490" height="102" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.5"/>
      <text x="38" y="158" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--espresso)">MOAT 2 · RUNTIME INFRA, TELEMETRY &amp; TRUST</text>
      <text x="38" y="182" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">NVIDIA · LiveKit · Deepgram · Cartesia · Goodfire</text>
      <text x="38" y="206" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">Compilers, sub-100ms streaming, WebRTC PoPs, neural auditing</text>

      <rect x="530" y="132" width="490" height="102" rx="5" fill="var(--sand)" stroke="var(--rust)" stroke-width="2.2"/>
      <text x="548" y="158" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">MOAT 3 · HARD PHYSICS, FLEETS &amp; STATUTORY IP</text>
      <text x="548" y="182" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">Isomorphic · Recursion · Anduril · Physical Intelligence · Ayar</text>
      <text x="548" y="206" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">20-year molecule patents, wet-lab data, robot fleets, co-packaged optics</text>
    </svg>
  </div>

  <div class="notes-box"><strong>Presenter Note</strong>Give investors and product leaders a sharp filter: if an open-weight model release in 6 months erases your advantage, you are sitting in the top-left box.</div>
  <div class="slide-foot"><span>Strategic synthesis across our 20-domain market &amp; patent intelligence atlas</span><span>Slide 11 of 16</span></div>
</section>

<!-- SLIDE 12: THE 2026-2028 FRONTIER HORIZON -->
<section class="slide" data-title="The 2026-2028 Frontier Horizon">
  <div>
    <div class="kicker"><span>12 · Looking 24–36 Months Ahead</span><span class="tag">Next Wave</span></div>
    <h2>The 2026–2028 Frontier: <em>Four Walls Shaping the Next Decade</em></h2>
    <p class="lead">As static web text saturates, the next wave of breakthroughs moves into physical chip optics, sub-300 ms live voice, robotic wet labs, and inspectable 3D world &amp; reasoning models.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 225" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Four 2026-2028 Frontier Waves">
      <rect x="18" y="20" width="238" height="184" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <circle cx="48" cy="52" r="14" fill="var(--rust-soft)" stroke="var(--rust)" stroke-width="1.8"/>
      <text x="48" y="57" text-anchor="middle" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--rust)">1</text>
      <text x="72" y="57" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">Silicon &amp; Optics</text>
      <text x="34" y="88" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">• ~100× HBM energy wall</text>
      <text x="34" y="108" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">• 100+ kW liquid racks</text>
      <text x="34" y="128" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">• Co-packaged laser links</text>
      <text x="34" y="168" font-family="Consolas, monospace" font-size="11.5" font-weight="700" fill="var(--espresso)">Groq · Cerebras · Ayar</text>

      <rect x="274" y="20" width="238" height="184" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <circle cx="304" cy="52" r="14" fill="var(--rust-soft)" stroke="var(--rust)" stroke-width="1.8"/>
      <text x="304" y="57" text-anchor="middle" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--rust)">2</text>
      <text x="328" y="57" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">Duplex Voice</text>
      <text x="290" y="88" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">• &lt;350 ms human pacing</text>
      <text x="290" y="108" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">• Instant clean barge-in</text>
      <text x="290" y="128" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">• Consent &amp; DTMF safety</text>
      <text x="290" y="168" font-family="Consolas, monospace" font-size="11.5" font-weight="700" fill="var(--espresso)">ElevenLabs · Cartesia</text>

      <rect x="530" y="20" width="238" height="184" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <circle cx="560" cy="52" r="14" fill="var(--rust-soft)" stroke="var(--rust)" stroke-width="1.8"/>
      <text x="560" y="57" text-anchor="middle" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--rust)">3</text>
      <text x="584" y="57" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">Biotech Wet Labs</text>
      <text x="546" y="88" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">• Fold = 5%; physiology 95%</text>
      <text x="546" y="108" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">• Robotic active learning</text>
      <text x="546" y="128" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">• 20-yr molecule patents</text>
      <text x="546" y="168" font-family="Consolas, monospace" font-size="11.5" font-weight="700" fill="var(--espresso)">Isomorphic · Recursion</text>

      <rect x="786" y="20" width="236" height="184" rx="5" fill="var(--card)" stroke="var(--rust)" stroke-width="1.8"/>
      <circle cx="816" cy="52" r="14" fill="var(--rust)" stroke="var(--rust)" stroke-width="1.8"/>
      <text x="816" y="57" text-anchor="middle" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="#fbf7f0">4</text>
      <text x="840" y="57" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--rust)">World &amp; Neural MRI</text>
      <text x="802" y="88" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">• 14× verified search gains</text>
      <text x="802" y="108" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">• Persistent 3D physics</text>
      <text x="802" y="128" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">• Sparse Autoencoder audits</text>
      <text x="802" y="168" font-family="Consolas, monospace" font-size="11.5" font-weight="700" fill="var(--rust)">World Labs · Goodfire</text>
    </svg>
  </div>

  <div class="notes-box"><strong>Presenter Note</strong>Point listeners who want the full deep dive on these four waves to Keynote 07 (The 2026–2028 Frontier Horizon).</div>
  <div class="slide-foot"><span>Deep Dive: Keynote 07 — The 2026–2028 Frontier Horizon</span><span>Slide 12 of 16</span></div>
</section>

<!-- SLIDE 13: WHAT WE BUILT -->
<section class="slide" data-title="Six Audited Public Proof Systems">
  <div>
    <div class="kicker"><span>13 · Show, Don't Just Tell</span><span class="tag">Reproducible Engineering</span></div>
    <h2>Six Standalone Systems Built to <em>Prove Every Layer in Public</em></h2>
    <p class="lead">Rather than stopping at research slides, we engineered six standalone, CI-verified public repositories — one for every production layer in this keynote — that any engineer can test locally in 60 seconds.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 235" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Six standalone public flagship engineering systems">
      <!-- Row 1 -->
      <rect x="18" y="16" width="322" height="96" rx="5" fill="var(--sand)" stroke="var(--rust)" stroke-width="2"/>
      <text x="34" y="42" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--rust)">1. ai-platform-mesh</text>
      <text x="34" y="64" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">Agent Control Plane &amp; Embedded Pilot Studio</text>
      <text x="34" y="92" font-family="Consolas, monospace" font-size="11.5" font-weight="700" fill="var(--espresso)">24/24 release gate · p95 41.17 ms · 102 tests</text>

      <rect x="358" y="16" width="322" height="96" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="374" y="42" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--ink)">2. trustplane-firewall</text>
      <text x="374" y="64" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">Runtime Injection Shield &amp; PII/Policy Guard</text>
      <text x="374" y="92" font-family="Consolas, monospace" font-size="11.5" font-weight="700" fill="var(--espresso)">41/42 attacks blocked · 64/64 tests</text>

      <rect x="698" y="16" width="322" height="96" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="714" y="42" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--ink)">3. inferlens-bench</text>
      <text x="714" y="64" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">Serving Roofline, Latency &amp; Multi-Cloud TCO</text>
      <text x="714" y="92" font-family="Consolas, monospace" font-size="11.5" font-weight="700" fill="var(--espresso)">590.8 tok/s · 10/10 failover · 20/20 tests</text>

      <!-- Row 2 -->
      <rect x="18" y="124" width="322" height="96" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="34" y="150" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--ink)">4. vericite-rag</text>
      <text x="34" y="172" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">Hybrid Search, Span Citations &amp; Abstention</text>
      <text x="34" y="200" font-family="Consolas, monospace" font-size="11.5" font-weight="700" fill="var(--espresso)">Recall@5 0.9722 · MRR 1.0000 · 22/22 tests</text>

      <rect x="358" y="124" width="322" height="96" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="374" y="150" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--ink)">5. clinical-audit-workbench</text>
      <text x="374" y="172" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">HIPAA Safe Harbor &amp; 21 CFR Part 11 Audits</text>
      <text x="374" y="200" font-family="Consolas, monospace" font-size="11.5" font-weight="700" fill="var(--espresso)">Signed ZIP audit bundle · 21/21 tests</text>

      <rect x="698" y="124" width="322" height="96" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="714" y="150" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--ink)">6. dataforge-align</text>
      <text x="714" y="172" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">Data Hygiene, Leakage Audit &amp; DPO Sweeps</text>
      <text x="714" y="200" font-family="Consolas, monospace" font-size="11.5" font-weight="700" fill="var(--espresso)">+18.75 pp · 6× lower loss · 21/21 tests</text>
    </svg>
  </div>

  <div class="notes-box"><strong>Presenter Note</strong>Every single repository has zero committed secrets, deterministic tests, and green GitHub Actions CI — making the entire thesis auditable by any technical reviewer.</div>
  <div class="slide-foot"><span>Explore interactive architecture &amp; live proof links in the Portfolio Signal Desk Hub</span><span>Slide 13 of 16</span></div>
</section>

<!-- SLIDE 14: HONEST SCOPE BOUNDARIES -->
<section class="slide" data-title="What This Does Not Show">
  <div>
    <div class="kicker"><span>14 · Radical Engineering Honesty</span><span class="tag">What This Does Not Show</span></div>
    <h2>Where Our Verified Proof Ends — <em>And Where External Reality Begins</em></h2>
    <p class="lead">Trust in high-stakes engineering comes from drawing a crisp line between reproducible software receipts and physical or commercial milestones that require hardware, wet labs, or enterprise contracts.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 220" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Verified software receipts vs external hardware and commercial boundaries">
      <rect x="20" y="20" width="484" height="180" rx="5" fill="var(--card)" stroke="var(--rust)" stroke-width="2"/>
      <text x="40" y="48" font-family="Consolas, monospace" font-size="12.5" font-weight="700" fill="var(--rust)">VERIFIED TODAY (REPRODUCIBLE IN 60 SECONDS)</text>
      <text x="40" y="80" font-family="Segoe UI, sans-serif" font-size="13.5" fill="var(--ink)">✓ 23,324 live AI postings (1,000/1,000 F1000 live-verified, 0 opaque sectors)</text>
      <text x="40" y="106" font-family="Segoe UI, sans-serif" font-size="13.5" fill="var(--ink)">✓ 6 standalone repositories with 250+ automated unit &amp; gate tests</text>
      <text x="40" y="132" font-family="Segoe UI, sans-serif" font-size="13.5" fill="var(--ink)">✓ Deterministic replay diffs, zero-leak BYOK, signed audit receipts</text>
      <text x="40" y="158" font-family="Segoe UI, sans-serif" font-size="13.5" fill="var(--ink)">✓ Controlled CPU alignment sweeps &amp; analytical roofline sizing</text>
      <text x="40" y="186" font-family="Consolas, monospace" font-size="11.5" fill="var(--espresso)">Run pytest -q on any repo to verify independently</text>

      <rect x="536" y="20" width="484" height="180" rx="5" fill="var(--paper)" stroke="var(--muted)" stroke-width="1.8" stroke-dasharray="7 5"/>
      <text x="556" y="48" font-family="Consolas, monospace" font-size="12.5" font-weight="700" fill="var(--muted)">NOT CLAIMED (HONEST BOUNDARIES)</text>
      <text x="556" y="80" font-family="Segoe UI, sans-serif" font-size="13.5" fill="var(--ink)">✕ Physical robot hardware bring-up or ISO 10218 safety certification</text>
      <text x="556" y="106" font-family="Segoe UI, sans-serif" font-size="13.5" fill="var(--ink)">✕ Multi-GPU 70B+ training runs or physical silicon tape-out yield</text>
      <text x="556" y="132" font-family="Segoe UI, sans-serif" font-size="13.5" fill="var(--ink)">✕ Wet-lab chemical synthesis or human clinical trial efficacy</text>
      <text x="556" y="158" font-family="Segoe UI, sans-serif" font-size="13.5" fill="var(--ink)">✕ Live Fortune 500 production SLAs or closed commercial ARR</text>
      <text x="556" y="186" font-family="Consolas, monospace" font-size="11.5" fill="var(--muted)">Naming limits upfront is how senior teams earn CISO &amp; board trust</text>
    </svg>
  </div>

  <div class="notes-box"><strong>Presenter Note</strong>Pause on this slide. In a market flooded with inflated AI claims, stating exactly what your proof does and does not show immediately separates serious engineering from marketing theater.</div>
  <div class="slide-foot"><span>Radical honesty is a core design invariant across all 100 slides in this series</span><span>Slide 14 of 16</span></div>
</section>

<!-- SLIDE 15: THE 90-DAY EXECUTIVE PLAYBOOK -->
<section class="slide" data-title="The 90-Day Executive Playbook">
  <div>
    <div class="kicker"><span>15 · Actionable Execution</span><span class="tag">Start Monday Morning</span></div>
    <h2>How to Ship One Verified AI Workflow in <em>90 Days</em></h2>
    <p class="lead">Do not fund a 12-month "AI platform transformation." Pick one high-volume workflow, lock a 50-case grading sheet, clear Security and Legal with a read-only wedge, and scale only on measured unit economics.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 215" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="90-Day Executive AI Rollout Playbook">
      <line x1="60" y1="54" x2="980" y2="54" stroke="var(--rust)" stroke-width="3"/>

      <circle cx="135" cy="54" r="14" fill="var(--rust)"/>
      <text x="135" y="59" text-anchor="middle" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="#fbf7f0">1</text>
      <rect x="20" y="82" width="230" height="118" rx="4" fill="var(--card)" stroke="var(--ink)"/>
      <text x="34" y="106" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">DAYS 1–7 · SCOPE</text>
      <text x="34" y="130" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">Pick top 20% volume cases;</text>
      <text x="34" y="148" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">lock 50-case golden eval set</text>
      <text x="34" y="166" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">with senior domain operators.</text>

      <circle cx="390" cy="54" r="14" fill="var(--rust)"/>
      <text x="390" y="59" text-anchor="middle" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="#fbf7f0">2</text>
      <rect x="275" y="82" width="230" height="118" rx="4" fill="var(--card)" stroke="var(--ink)"/>
      <text x="289" y="106" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">DAYS 8–30 · WEDGE</text>
      <text x="289" y="130" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">Ship read-only citations +</text>
      <text x="289" y="148" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">abstention + 1-click approve;</text>
      <text x="289" y="166" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">clear InfoSec &amp; Legal early.</text>

      <circle cx="645" cy="54" r="14" fill="var(--rust)"/>
      <text x="645" y="59" text-anchor="middle" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="#fbf7f0">3</text>
      <rect x="530" y="82" width="230" height="118" rx="4" fill="var(--card)" stroke="var(--ink)"/>
      <text x="544" y="106" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">DAYS 31–60 · PROVE</text>
      <text x="544" y="130" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">Gate edits via replay diff;</text>
      <text x="544" y="148" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">enforce tenant spend caps;</text>
      <text x="544" y="166" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">prove cost per outcome.</text>

      <circle cx="900" cy="54" r="14" fill="var(--rust)"/>
      <text x="900" y="59" text-anchor="middle" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="#fbf7f0">4</text>
      <rect x="785" y="82" width="235" height="118" rx="4" fill="var(--sand)" stroke="var(--rust)" stroke-width="1.8"/>
      <text x="799" y="106" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">DAYS 61–90 · SCALE</text>
      <text x="799" y="130" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">Ramp volume with signed</text>
      <text x="799" y="148" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">audit receipts &amp; fold gaps</text>
      <text x="799" y="166" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">into shared platform core.</text>
    </svg>
  </div>

  <div class="notes-box"><strong>Presenter Note</strong>Leave the room with a concrete Monday-morning sequence. Every executive can ask their team on Day 1: "Where is our 50-case golden eval set and our hard spend cap?"</div>
  <div class="slide-foot"><span>Repeatable across finance, healthcare, industrial ops, and software engineering</span><span>Slide 15 of 16</span></div>
</section>

<!-- SLIDE 16: CLOSING MANIFESTO -->
<section class="slide" data-title="Closing Manifesto & Deep-Dive Library">
  <div>
    <div class="kicker"><span>16 · Closing Manifesto</span><span class="tag">Aviation, Not Magic</span></div>
    <h2>The Winners of 2026 Treat AI Like <em>Aviation, Not Magic</em></h2>
    <p class="lead">Commercial aviation did not win public trust by claiming planes never fail. It won by building checklists, black-box flight recorders, redundant envelopes, and verifiable safety gates. Production AI follows the exact same law.</p>
  </div>

  <div class="panel panel-double">
    <h3>Explore the Complete 100-Slide Keynote Library &amp; Command Center</h3>
    <div class="grid-2" style="margin-top:10px;">
      <div>
        <p><a href="index.html"><strong>Unified Keynote Series Hub (Master + 7 Deep Dives) →</strong></a></p>
        <p><a href="01_ai_agents_in_production_deck.html">01 · AI Agents in Production (12 Slides)</a></p>
        <p><a href="02_ai_security_safety_compliance_deck.html">02 · AI Security, Safety &amp; Compliance (12 Slides)</a></p>
        <p><a href="03_inference_hosting_multicloud_finops_deck.html">03 · Inference, Hosting &amp; Multi-Cloud FinOps (12 Slides)</a></p>
      </div>
      <div>
        <p><a href="04_grounded_rag_regulated_clinical_ai_deck.html">04 · Grounded Search &amp; Regulated Clinical AI (12 Slides)</a></p>
        <p><a href="05_post_training_evals_reliability_deck.html">05 · Post-Training, Evals &amp; Reliability (12 Slides)</a></p>
        <p><a href="06_physical_ai_forward_deployed_engineering_deck.html">06 · Physical AI &amp; Forward-Deployed Delivery (12 Slides)</a></p>
        <p><a href="07_frontier_horizon_2026_2028_deck.html">07 · The 2026–2028 Frontier Horizon (12 Slides)</a></p>
      </div>
    </div>
  </div>

  <div class="panel">
    <h3>Portfolio &amp; Career Command Center</h3>
    <p>
      <a href="../index.html">Signal Desk Portfolio Hub</a> &nbsp;·&nbsp;
      <a href="../tour.html">90-Second Recruiter Tour</a> &nbsp;·&nbsp;
      <a href="../architecture.html">6-System Architecture Walkthrough</a> &nbsp;·&nbsp;
      <a href="../career-kit/index.html">17-Track Career Command Center</a>
    </p>
  </div>

  <div class="notes-box"><strong>Presenter Note</strong>Close on the aviation metaphor — checklists, black-box recorders, and redundant safety envelopes. Invite the audience to open any of the 7 companion deep-dive decks or inspect the live repos directly.</div>
  <div class="slide-foot"><span>End of Flagship Master Keynote (16 of 16) · Press Home to restart</span><span>Print / PDF ready</span></div>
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
  const notesBtn = document.getElementById("notesBtn");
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

  function toggleNotes() {
    document.body.classList.toggle("show-notes");
    notesBtn.textContent = document.body.classList.contains("show-notes") ? "Hide Notes (N)" : "Notes (N)";
  }

  prevBtn.addEventListener("click", () => go(idx - 1));
  nextBtn.addEventListener("click", () => go(idx + 1));
  notesBtn.addEventListener("click", toggleNotes);

  document.addEventListener("keydown", (e) => {
    if (e.key === "ArrowRight" || e.key === " ") { e.preventDefault(); go(idx + 1); }
    else if (e.key === "ArrowLeft") { e.preventDefault(); go(idx - 1); }
    else if (e.key === "Home") { go(0); }
    else if (e.key === "End") { go(slides.length - 1); }
    else if (e.key === "n" || e.key === "N") { toggleNotes(); }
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
    print(f"[OK] Wrote {OUT_HTML} ({len(html.encode('utf-8')):,} bytes, 16 slides)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
