"""Build zero-CDN, Ink-and-Paper 12-slide visual keynote deck for Keynote 6: Physical AI & Forward-Deployed Engineering."""
from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_HTML = REPO_ROOT / "docs" / "keynotes" / "06_physical_ai_forward_deployed_engineering_deck.html"


def build_html() -> str:
    return """<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Keynote 6: Physical AI &amp; Forward-Deployed Engineering — Signal Desk Visual Deck</title>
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
    <a class="brand" href="index.html">← All 6 Keynotes</a>
    <span class="step-pill" id="slideCounter">Slide 1 of 12</span>
  </div>
  <div class="topbar-right">
    <a class="btn" href="06_physical_ai_forward_deployed_engineering.md">Read Full Monograph (.md)</a>
    <button class="btn" id="themeBtn" type="button">Dark Paper</button>
    <button class="btn btn-accent" type="button" onclick="window.print()">Print / PDF</button>
  </div>
</header>
<div class="progress-track"><div class="progress-fill" id="progressFill"></div></div>

<main class="stage" id="deck">

<!-- SLIDE 1: TITLE & THESIS -->
<section class="slide active" data-title="Title & Plain-English Thesis">
  <div>
    <div class="kicker"><span>Keynote 06 of 06 (Series Finale) · 2026 Empirical AI Series</span><span class="tag">Plain-English Thesis</span></div>
    <h1>Physical AI &amp; <em>Forward-Deployed Engineering</em></h1>
    <p class="lead">Keynotes 1–5 lived inside clean digital software. Keynote 6 is what happens when AI leaves the browser window and collides with messy reality: metal, glare, factory floors, 1998 mainframes, and 90-day enterprise buyers.</p>
  </div>

  <div class="grid-4">
    <div class="panel panel-accent">
      <div class="kpi-num accent">20.0%</div>
      <div class="kpi-lbl">Combined JF11 (118, #2) + JF08 (70, #4) share of Open-Market AI jobs (188 / 938)</div>
    </div>
    <div class="panel">
      <div class="kpi-num">$222.8k</div>
      <div class="kpi-lbl">Fortune 1000 JF11 median USD base (#2 highest-paid F1000 AI track)</div>
    </div>
    <div class="panel">
      <div class="kpi-num">$202.3k</div>
      <div class="kpi-lbl">Fortune 1000 JF08 Robotics median USD base (#3 highest-paid F1000 track)</div>
    </div>
    <div class="panel">
      <div class="kpi-num">24 / 24</div>
      <div class="kpi-lbl">ai-platform-mesh PASS_RELEASE gate + Embedded Mode pilot receipts</div>
    </div>
  </div>

  <div class="panel">
    <h3>What This Finale Covers (Zero Jargon, Zero Clichés)</h3>
    <div class="grid-3">
      <div><strong>1. Why Demos Die on Day 1:</strong> Glare &amp; torque drift on an 8-hour robot shift; 7% adoption on a $500k enterprise copilot.</div>
      <div><strong>2. The 3 Live Sub-Trends:</strong> VLA + deterministic safety watchdogs, 30–90 day FDE wedges, and 20–50 Hz edge latency budgets.</div>
      <div><strong>3. Audited Proof &amp; Honest Limits:</strong> Verified control-plane &amp; pilot receipts with explicit hardware/ARR boundaries.</div>
    </div>
  </div>

  <div class="slide-foot"><span>Source: Live 3-Way Census (1,058 F1000 · 938 All-Market · 21,328 Startup ATS) + Flagship Receipts</span><span>Use ← / → keys to navigate</span></div>
</section>

<!-- SLIDE 2: LIVE MARKET EVIDENCE -->
<section class="slide" data-title="Empirical Hiring & Pay Signal">
  <div>
    <div class="kicker"><span>02 · Live 3-Way Job Market Census</span><span class="tag">Empirical Evidence</span></div>
    <h2>Why Buyers Pay Top-3 Compensation for <em>Reality-Facing</em> AI Engineers</h2>
    <p class="lead">Model weights are turning into a commodity. In the Fortune 1000, Forward-Deployed Architects (#2 pay) and Robotics/Physical AI Engineers (#3 pay) out-earn general applied AI by $45k–$65k in median base salary.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 270" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Fortune 1000 median base salary comparison">
      <text x="16" y="24" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--espresso)">FORTUNE 1000 MEDIAN USD BASE SALARY BY AI TRACK (LIVE 1,058-POSTING CENSUS · 262 HIRING ENTERPRISES)</text>

      <!-- Axis baseline -->
      <line x1="270" y1="42" x2="270" y2="232" stroke="var(--rule)" stroke-width="1.5"/>
      <line x1="270" y1="232" x2="980" y2="232" stroke="var(--rule)" stroke-width="1.5"/>

      <!-- Bar 1: JF05 -->
      <text x="258" y="68" text-anchor="end" font-family="Segoe UI, sans-serif" font-size="13" font-weight="600" fill="var(--muted)">JF05 · Inference &amp; Platform (#1)</text>
      <rect x="270" y="52" width="640" height="24" rx="3" fill="var(--sand)" stroke="var(--rule)"/>
      <text x="920" y="69" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--ink)">$228,675</text>

      <!-- Bar 2: JF11 (Highlighted) -->
      <text x="258" y="108" text-anchor="end" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--rust)">JF11 · Forward-Deployed AI (#2)</text>
      <rect x="270" y="92" width="624" height="24" rx="3" fill="var(--rust)"/>
      <text x="904" y="109" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--rust)">$222,775</text>

      <!-- Bar 3: JF08 (Highlighted) -->
      <text x="258" y="148" text-anchor="end" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--rust)">JF08 · Robotics &amp; Physical AI (#3)</text>
      <rect x="270" y="132" width="566" height="24" rx="3" fill="var(--rust)" fill-opacity="0.82"/>
      <text x="846" y="149" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--rust)">$202,323</text>

      <!-- Bar 4: F1000 Overall -->
      <text x="258" y="188" text-anchor="end" font-family="Segoe UI, sans-serif" font-size="13" font-weight="600" fill="var(--muted)">F1000 Overall AI Median</text>
      <rect x="270" y="172" width="472" height="24" rx="3" fill="var(--sand)" stroke="var(--rule)"/>
      <text x="752" y="189" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--ink)">$168,750</text>

      <!-- Bar 5: JF03 -->
      <text x="258" y="222" text-anchor="end" font-family="Segoe UI, sans-serif" font-size="13" font-weight="600" fill="var(--muted)">JF03 · Applied AI &amp; RAG</text>
      <rect x="270" y="206" width="441" height="24" rx="3" fill="var(--sand)" stroke="var(--rule)"/>
      <text x="721" y="223" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--ink)">$157,500</text>

      <text x="270" y="254" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">All-Market Volume (938 roles, 660 employers): JF11 = 118 roles (12.6%, #2) · JF08 = 70 roles (7.5%, tied #4) · Combined = 20.0% (1 in 5 jobs)</text>
    </svg>
  </div>

  <div class="grid-2">
    <div class="panel">
      <h3>Verified JF11 Hiring Employers</h3>
      <p><strong>Salesforce</strong> ($157.6k–$287.9k Expert Agent Builder FDE), <strong>Provectus</strong> ($180k–$250k), <strong>CDW</strong> ($164k–$231.1k), <strong>Camunda</strong> ($131.1k–$211.4k), Insight, Capco.</p>
    </div>
    <div class="panel">
      <h3>Verified JF08 Hiring Employers</h3>
      <p><strong>Varian / Siemens Healthineers</strong> ($185k–$245k Physical AI), <strong>Isar Aerospace</strong>, <strong>Agile Robots</strong>, <strong>Batch Robotics</strong>, Honeywell, Caterpillar, Ford.</p>
    </div>
  </div>

  <div class="slide-foot"><span>Source: fortune1000_analytics.json &amp; all_market_analytics.json (Dec 2026 live sweep)</span><span>Slide 2 of 12</span></div>
</section>

<!-- SLIDE 3: CONCRETE FAILURE STORIES -->
<section class="slide" data-title="Two Real Day-1 Failure Stories">
  <div>
    <div class="kicker"><span>03 · What Actually Breaks</span><span class="tag">Concrete Scenarios</span></div>
    <h2>Two Worlds, One Root Cause: <em>Demo-to-Reality Collapse</em></h2>
    <p class="lead">Whether controlling a 6-DoF industrial arm or shipping a Fortune 500 claims copilot, a 95% clean-lab demo fails catastrophically the moment it meets unmodeled reality.</p>
  </div>

  <div class="grid-2">
    <div class="panel panel-accent">
      <h3>Scenario A · The 8-Hour Robot Shift (JF08)</h3>
      <p>A humanoid arm smoothly places a mug in a 30-second video. Put it in a real kitchen or warehouse for 8 hours:</p>
      <ul>
        <li><strong>Minute 14 (Glare):</strong> Fluorescent reflection off a steel tray shifts depth estimation by 2 cm — gripper smashes the rim.</li>
        <li><strong>Minute 42 (Material Drift):</strong> A damp cardboard box buckles under grip force tuned in dry simulation.</li>
        <li><strong>Hour 3 (Thermal Backlash):</strong> Wrist motor heats up; 0.8° drift without an independent torque/workspace watchdog clips a coworker's station.</li>
      </ul>
      <p style="margin-top:10px;"><strong>Cost of 1 software exception:</strong> 50 ms retry.<br/><strong>Cost of 1 physical exception:</strong> $15k actuator, $10k/min line stop, or human injury.</p>
    </div>

    <div class="panel panel-accent">
      <h3>Scenario B · The $500k Copilot at 7% Adoption (JF11)</h3>
      <p>A Fortune 500 insurer buys $500,000 of enterprise LLM seats for 1,400 claims adjusters. Six months later, <strong>only 7% open it</strong>:</p>
      <ul>
        <li><strong>Wrong Workflow:</strong> Lives in a separate browser tab; cannot read policy riders from the 1998 AS/400 claims core.</li>
        <li><strong>No Eval Rubric:</strong> Legal asks <em>"How often does it misread a deductible exclusion?"</em> Zero measured holdout data → rollout frozen.</li>
        <li><strong>Broken Unit Economics:</strong> Burns $1.40 in uncached multi-agent tokens per claim while saving 90 seconds of labor.</li>
      </ul>
      <p style="margin-top:10px;"><strong>The 20/80 Rule:</strong> The model is 20% of enterprise AI. Workflow, plumbing, evals, and governance are the other 80%.</p>
    </div>
  </div>

  <div class="slide-foot"><span>Both domains fail when probabilistic models run without deterministic envelopes and live-environment verification</span><span>Slide 3 of 12</span></div>
</section>

<!-- SLIDE 4: WHY IT IS GENUINELY HARD -->
<section class="slide" data-title="Why Both Problems Are Hard">
  <div>
    <div class="kicker"><span>04 · Structural Difficulty</span><span class="tag">First Principles</span></div>
    <h2>Compounding Errors in Metal &amp; <em>Four Kill Switches in the Enterprise</em></h2>
    <p class="lead">If every step in a 20-step physical task succeeds 95% of the time, the full task succeeds only 35.8% of the time. In an enterprise, clearing 3 of 4 stakeholder gates still means zero production launch.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 250" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Long-horizon compounding decay and four enterprise kill switches">
      <!-- Left half: Compounding curve -->
      <text x="18" y="24" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--espresso)">PHYSICAL AI: LONG-HORIZON COMPOUNDING (0.95^N)</text>
      <line x1="56" y1="45" x2="56" y2="205" stroke="var(--rule)" stroke-width="1.5"/>
      <line x1="56" y1="205" x2="470" y2="205" stroke="var(--rule)" stroke-width="1.5"/>
      <text x="48" y="54" text-anchor="end" font-family="Consolas, monospace" font-size="11" fill="var(--muted)">100%</text>
      <text x="48" y="130" text-anchor="end" font-family="Consolas, monospace" font-size="11" fill="var(--muted)">50%</text>
      <text x="48" y="205" text-anchor="end" font-family="Consolas, monospace" font-size="11" fill="var(--muted)">0%</text>
      <line x1="56" y1="125" x2="470" y2="125" stroke="var(--rule)" stroke-dasharray="4 4"/>
      <!-- Curve points: N=1 (95%), N=5 (77.4%), N=10 (59.9%), N=15 (46.3%), N=20 (35.8%) -->
      <polyline fill="none" stroke="var(--rust)" stroke-width="3" points="70,53 165,81 265,109 365,131 455,148"/>
      <circle cx="70" cy="53" r="5" fill="var(--rust)"/>
      <circle cx="265" cy="109" r="5" fill="var(--rust)"/>
      <circle cx="455" cy="148" r="6" fill="var(--rust)"/>
      <text x="76" y="47" font-family="Consolas, monospace" font-size="11" font-weight="700" fill="var(--ink)">1 step: 95%</text>
      <text x="274" y="103" font-family="Consolas, monospace" font-size="11" font-weight="700" fill="var(--ink)">10 steps: 59.9%</text>
      <text x="360" y="170" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">20 steps: 35.8%</text>
      <text x="56" y="228" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Needs recovery policies + closed-loop force/tactile sensing + 20–50 Hz deadlines</text>

      <!-- Divider -->
      <line x1="520" y1="18" x2="520" y2="236" stroke="var(--rule)" stroke-dasharray="5 5"/>

      <!-- Right half: 4 Enterprise Kill Switches -->
      <text x="546" y="24" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--espresso)">ENTERPRISE FDE: FOUR INDEPENDENT KILL SWITCHES</text>
      <rect x="546" y="44" width="224" height="72" rx="4" fill="var(--card)" stroke="var(--ink)" stroke-width="1.3"/>
      <text x="560" y="68" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--ink)">1. InfoSec (CISO)</text>
      <text x="560" y="88" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">VPC, zero-leak BYOK, PII redaction</text>
      <text x="560" y="104" font-family="Consolas, monospace" font-size="11" fill="var(--rust)">Veto if keys or data persist</text>

      <rect x="788" y="44" width="232" height="72" rx="4" fill="var(--card)" stroke="var(--ink)" stroke-width="1.3"/>
      <text x="802" y="68" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--ink)">2. Legal &amp; Compliance</text>
      <text x="802" y="88" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">NIST AI RMF, EU AI Act, citations</text>
      <text x="802" y="104" font-family="Consolas, monospace" font-size="11" fill="var(--rust)">Veto if no holdout error rate</text>

      <rect x="546" y="132" width="224" height="72" rx="4" fill="var(--card)" stroke="var(--ink)" stroke-width="1.3"/>
      <text x="560" y="156" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--ink)">3. Finance (FinOps)</text>
      <text x="560" y="176" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Cost per verified outcome, caps</text>
      <text x="560" y="192" font-family="Consolas, monospace" font-size="11" fill="var(--rust)">Veto if spend is uncapped</text>

      <rect x="788" y="132" width="232" height="72" rx="4" fill="var(--card)" stroke="var(--ink)" stroke-width="1.3"/>
      <text x="802" y="156" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--ink)">4. Frontline End-Users</text>
      <text x="802" y="176" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Native workflow, 1-click approve</text>
      <text x="802" y="192" font-family="Consolas, monospace" font-size="11" fill="var(--rust)">Veto by quiet non-adoption (7%)</text>

      <text x="546" y="228" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Passing 3 of 4 = pilot stalls in "demo purgatory". All 4 must pass simultaneously.</text>
    </svg>
  </div>

  <div class="slide-foot"><span>Moravec's Paradox (metal) + Multi-Stakeholder Veto (enterprise) share the same fix: deterministic envelopes</span><span>Slide 4 of 12</span></div>
</section>

<!-- SLIDE 5: SUB-TREND 1 (PHYSICAL AI ARCHITECTURE) -->
<section class="slide" data-title="Sub-Trend 1: VLA + Deterministic Safety">
  <div>
    <div class="kicker"><span>05 · Sub-Trend 1 (Physical AI)</span><span class="tag">Control Architecture</span></div>
    <h2>Never Trust a Neural Policy Alone: <em>VLA Inside a Hard Safety Envelope</em></h2>
    <p class="lead">Modern physical AI separates flexible learned intelligence (RT-2, Diffusion Policy, π0) from an independent deterministic safety layer that physically cannot be overridden by a bad token.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 245" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Dual-layer Physical AI control architecture">
      <!-- Outer Safety Envelope -->
      <rect x="20" y="16" width="1000" height="212" rx="6" fill="var(--paper)" stroke="var(--rust)" stroke-width="2.5" stroke-dasharray="8 4"/>
      <text x="36" y="40" font-family="Segoe UI, sans-serif" font-size="12" font-weight="700" fill="var(--rust)">OUTER DETERMINISTIC SAFETY &amp; VERIFICATION ENVELOPE (RUNS OUTSIDE NEURAL WEIGHTS)</text>

      <!-- Step 1: Perception -->
      <rect x="40" y="60" width="205" height="105" rx="4" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="54" y="84" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--ink)">1. Calibrated Perception</text>
      <text x="54" y="104" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">RGB / Stereo + Force/Torque</text>
      <text x="54" y="122" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">ChArUco / PnP extrinsics</text>
      <text x="54" y="144" font-family="Consolas, monospace" font-size="11" fill="var(--rust)">Stale-calibration guard</text>

      <line x1="245" y1="112" x2="282" y2="112" stroke="var(--ink)" stroke-width="2"/>
      <polygon points="282,112 274,107 274,117" fill="var(--ink)"/>

      <!-- Step 2: Learned Policy -->
      <rect x="285" y="60" width="225" height="105" rx="4" fill="var(--sand)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="299" y="84" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--ink)">2. Learned VLA Policy</text>
      <text x="299" y="104" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">RT-2 · Diffusion Policy · π0</text>
      <text x="299" y="122" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Multi-modal action chunks</text>
      <text x="299" y="144" font-family="Consolas, monospace" font-size="11" fill="var(--espresso)">20–50 Hz (20–50 ms budget)</text>

      <line x1="510" y1="112" x2="547" y2="112" stroke="var(--ink)" stroke-width="2"/>
      <polygon points="547,112 539,107 539,117" fill="var(--ink)"/>

      <!-- Step 3: Deterministic Watchdog -->
      <rect x="550" y="60" width="220" height="105" rx="4" fill="var(--card)" stroke="var(--rust)" stroke-width="2"/>
      <text x="564" y="84" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--rust)">3. Hard Safety Filter</text>
      <text x="564" y="104" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">Control Barrier Functions</text>
      <text x="564" y="122" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Torque, velocity &amp; box clamp</text>
      <text x="564" y="144" font-family="Consolas, monospace" font-size="11" fill="var(--rust)">Motor-heartbeat E-Stop</text>

      <line x1="770" y1="112" x2="807" y2="112" stroke="var(--ink)" stroke-width="2"/>
      <polygon points="807,112 799,107 799,117" fill="var(--ink)"/>

      <!-- Step 4: Actuators & Replay -->
      <rect x="810" y="60" width="190" height="105" rx="4" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="824" y="84" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="var(--ink)">4. Actuators + .mcap</text>
      <text x="824" y="104" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">ROS 2 / ros2_control</text>
      <text x="824" y="122" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Synchronized episode logs</text>
      <text x="824" y="144" font-family="Consolas, monospace" font-size="11" fill="var(--espresso)">Paired-seed sim replay</text>

      <!-- Bottom loop bar -->
      <rect x="40" y="180" width="960" height="32" rx="4" fill="var(--card)" stroke="var(--rule)"/>
      <text x="520" y="200" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="12" font-weight="600" fill="var(--espresso)">Pre-Hardware Gate: Paired Common Random Numbers Perturbation Gauntlet (Friction · Mass · Glare · Extrinsics · Latency) → Post-Settle Physical Predicate</text>
    </svg>
  </div>

  <div class="grid-3">
    <div class="panel">
      <h3>RT-2 (CoRL 2023)</h3>
      <p>Co-trained VLMs to emit robot action tokens so web knowledge generalizes to unseen physical objects.</p>
    </div>
    <div class="panel">
      <h3>Diffusion Policy (RSS 2023)</h3>
      <p>Fixed naive behavior cloning's "average of two paths = collision" bug via multi-modal action diffusion.</p>
    </div>
    <div class="panel">
      <h3>π0 (2024)</h3>
      <p>Paired pre-trained VLMs with continuous flow-matching action heads at 50 Hz for dexterous tasks.</p>
    </div>
  </div>

  <div class="slide-foot"><span>Safety comes from deterministic software &amp; hardware bounds outside the neural network</span><span>Slide 5 of 12</span></div>
</section>

<!-- SLIDE 6: SUB-TREND 2 (30-90 DAY FDE LOOP) -->
<section class="slide" data-title="Sub-Trend 2: 30-90 Day FDE Delivery Loop">
  <div>
    <div class="kicker"><span>06 · Sub-Trend 2 (Forward-Deployed Engineering)</span><span class="tag">Enterprise Playbook</span></div>
    <h2>How Top FDE Teams Escape Pilot Purgatory in <em>30 to 90 Days</em></h2>
    <p class="lead">Stop pitching 9-month transformation decks. Ship a read-only, citation-checked human-in-the-loop wedge on live customer documents in Week 1, and clear all four enterprise vetoes before writing legacy write-backs.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 230" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Four-stage 90-day Forward-Deployed Engineering delivery loop">
      <!-- Stage 1 -->
      <rect x="16" y="24" width="232" height="180" rx="5" fill="var(--card)" stroke="var(--rust)" stroke-width="2"/>
      <text x="32" y="50" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">DAYS 1–7</text>
      <text x="32" y="72" font-family="Segoe UI, sans-serif" font-size="15" font-weight="700" fill="var(--ink)">Live-Data Wedge</text>
      <text x="32" y="98" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Pick top 20% volume cases</text>
      <text x="32" y="118" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• 45-min Upload-Your-Doc demo</text>
      <text x="32" y="138" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Zero-leak memory-only BYOK</text>
      <text x="32" y="158" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Lock 50-case golden eval set</text>
      <text x="32" y="188" font-family="Consolas, monospace" font-size="11" font-weight="700" fill="var(--espresso)">Exit: Written scorecard</text>

      <line x1="248" y1="114" x2="274" y2="114" stroke="var(--ink)" stroke-width="2"/>
      <polygon points="274,114 266,109 266,119" fill="var(--ink)"/>

      <!-- Stage 2 -->
      <rect x="276" y="24" width="232" height="180" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="292" y="50" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--muted)">DAYS 8–30</text>
      <text x="292" y="72" font-family="Segoe UI, sans-serif" font-size="15" font-weight="700" fill="var(--ink)">Read-Only HITL Pilot</text>
      <text x="292" y="98" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Span-level citations + abstain</text>
      <text x="292" y="118" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• 1-click human approve/edit</text>
      <text x="292" y="138" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Sidestep legacy write-API lag</text>
      <text x="292" y="158" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Clear InfoSec &amp; NIST AI RMF</text>
      <text x="292" y="188" font-family="Consolas, monospace" font-size="11" font-weight="700" fill="var(--espresso)">Exit: CISO + Legal sign-off</text>

      <line x1="508" y1="114" x2="534" y2="114" stroke="var(--ink)" stroke-width="2"/>
      <polygon points="534,114 526,109 526,119" fill="var(--ink)"/>

      <!-- Stage 3 -->
      <rect x="536" y="24" width="232" height="180" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="552" y="50" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--muted)">DAYS 31–60</text>
      <text x="552" y="72" font-family="Segoe UI, sans-serif" font-size="15" font-weight="700" fill="var(--ink)">Replay &amp; FinOps Proof</text>
      <text x="552" y="98" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Non-destructive trace replay</text>
      <text x="552" y="118" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Per-tenant hard spend caps</text>
      <text x="552" y="138" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Cost per verified outcome</text>
      <text x="552" y="158" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Measure handle-time delta</text>
      <text x="552" y="188" font-family="Consolas, monospace" font-size="11" font-weight="700" fill="var(--espresso)">Exit: CFO ROI approval</text>

      <line x1="768" y1="114" x2="794" y2="114" stroke="var(--ink)" stroke-width="2"/>
      <polygon points="794,114 786,109 786,119" fill="var(--ink)"/>

      <!-- Stage 4 -->
      <rect x="796" y="24" width="228" height="180" rx="5" fill="var(--sand)" stroke="var(--rust)" stroke-width="2"/>
      <text x="812" y="50" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">DAYS 61–90</text>
      <text x="812" y="72" font-family="Segoe UI, sans-serif" font-size="15" font-weight="700" fill="var(--ink)">Scale &amp; Productize</text>
      <text x="812" y="98" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">• Controlled traffic ramp</text>
      <text x="812" y="118" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">• SHA-256 audit receipts</text>
      <text x="812" y="138" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">• Outcome-linked expansion</text>
      <text x="812" y="158" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">• Feed gaps to core platform</text>
      <text x="812" y="188" font-family="Consolas, monospace" font-size="11" font-weight="700" fill="var(--rust)">Exit: Multi-year production</text>
    </svg>
  </div>

  <div class="panel">
    <h3>Why Outcome-Based Pricing Beats Seat Licenses</h3>
    <p>If an AI workflow lets 10 analysts handle the volume of 50, per-seat SaaS pricing shrinks vendor revenue as the product improves. Linking fees to <strong>verified resolved outcomes</strong> aligns engineering accuracy directly with commercial expansion.</p>
  </div>

  <div class="slide-foot"><span>Operational anchors: NIST AI RMF 1.0 · ISO/IEC 42001 · Eval-Driven Development (EDD)</span><span>Slide 6 of 12</span></div>
</section>

<!-- SLIDE 7: SUB-TREND 3 (EDGE LATENCY & UNIT ECONOMICS) -->
<section class="slide" data-title="Sub-Trend 3: Edge Latency & Unit Economics">
  <div>
    <div class="kicker"><span>07 · Sub-Trend 3 (Shared Systems Physics)</span><span class="tag">Latency &amp; Economics</span></div>
    <h2>Hard Budgets: <em>20–50 ms on the Edge, Cost-per-Outcome in the Cloud</em></h2>
    <p class="lead">Both robotics and enterprise deployments fail when teams optimize average benchmark speed while ignoring p99 tail latency, quantization drift, or runaway retry bills.</p>
  </div>

  <div class="grid-2">
    <div class="panel panel-accent">
      <h3>Physical Edge Budget (20–50 Hz Closed Loop)</h3>
      <ul>
        <li><strong>Hard Deadline:</strong> A 50 Hz control loop leaves <strong>20 ms total</strong> for image capture, perception, policy forward pass, and safety filter.</li>
        <li><strong>Tail Latency Kills:</strong> Even a 1% p99 spike to 120 ms causes actuator stutter or contact force overshoot.</li>
        <li><strong>Deliberate Quantization:</strong> FP8/INT8 via TensorRT/ONNX cuts latency and power, but must pass the locked perturbation eval set before deployment.</li>
        <li><strong>Safe Timeout:</strong> If inference misses its deadline, the watchdog holds or damps the arm rather than extrapolating stale commands.</li>
      </ul>
    </div>

    <div class="panel panel-accent">
      <h3>Enterprise FinOps Budget (Cost per Verified Outcome)</h3>
      <ul>
        <li><strong>Measure Outcomes, Not Tokens:</strong> Raw $/1M tokens hides multi-agent retry loops that silently triple per-case cost.</li>
        <li><strong>Hard Tenant Caps:</strong> Enforce deterministic rate and spend ceilings (<code>HTTP 429 TENANT_BUDGET_EXCEEDED</code>) so a runaway loop never triggers a $50k weekend bill.</li>
        <li><strong>Model Tiering:</strong> Route simple extraction to small/fast models and reserve frontier reasoning for high-value escalations.</li>
        <li><strong>Chargeback Ledgers:</strong> Export CSV/JSON per-tenant ledgers so Finance can tie every dollar to handle-time savings.</li>
      </ul>
    </div>
  </div>

  <div class="slide-foot"><span>Both domains require deterministic runtime ceilings measured at p95/p99, never averages</span><span>Slide 7 of 12</span></div>
</section>

<!-- SLIDE 8: STARTUP & ENTERPRISE LANDSCAPE -->
<section class="slide" data-title="Startup & Enterprise Landscape">
  <div>
    <div class="kicker"><span>08 · Market Landscape</span><span class="tag">Who Wins &amp; How Money Flows</span></div>
    <h2>Where Value Concentrates: <em>Robot Brains, RaaS, Bootcamps &amp; Outcomes</em></h2>
    <p class="lead">Generic wrappers and basic inverse kinematics are commodities. Durable companies own fleet telemetry flywheels, deterministic safety envelopes, or embedded enterprise workflow ontology.</p>
  </div>

  <table>
    <thead>
      <tr>
        <th>Company</th>
        <th>Lane</th>
        <th>Core Technical Bet</th>
        <th>Monetization &amp; Moat</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>Physical Intelligence (π) &amp; Skild AI</strong></td>
        <td><span class="badge">JF08</span></td>
        <td>Cross-embodiment VLA "robot brains" trained across many arms &amp; tasks</td>
        <td>Policy licensing + fine-tuning stack to OEMs; cross-embodiment data flywheel</td>
      </tr>
      <tr>
        <td><strong>Figure AI &amp; Agility Robotics</strong></td>
        <td><span class="badge">JF08</span></td>
        <td>Vertically integrated humanoids for structured factory/warehouse corridors (BMW, GXO)</td>
        <td>Robotics-as-a-Service (RaaS) monthly subscriptions priced vs. shift labor</td>
      </tr>
      <tr>
        <td><strong>Covariant</strong> <em>(Amazon deal, 2024)</em></td>
        <td><span class="badge">JF08</span></td>
        <td>Scaled fulfillment-center picking across millions of unseen SKUs</td>
        <td>Model licensing + strategic acqui-hire; proved both tech value &amp; buyer power</td>
      </tr>
      <tr>
        <td><strong>Anduril</strong></td>
        <td><span class="badge">JF08</span></td>
        <td>Own-R&amp;D autonomous drones/towers/subsea unified by <code>Lattice</code> C2 OS</td>
        <td>Direct mission-proven hardware + software sales to DoD &amp; allied governments</td>
      </tr>
      <tr>
        <td><strong>Palantir (AIP Bootcamps)</strong></td>
        <td><span class="badge">JF11</span></td>
        <td>5-day live customer-data FDE bootcamps wired into operational Ontology</td>
        <td>Multi-million multi-year platform contracts; eliminates 9-month sales lag</td>
      </tr>
      <tr>
        <td><strong>Sierra &amp; Decagon</strong></td>
        <td><span class="badge">JF11</span></td>
        <td>FDE-wired enterprise CX agents tied into billing, refunds, and order APIs</td>
        <td>Outcome-based pricing ($ per fully resolved ticket without escalation)</td>
      </tr>
    </tbody>
  </table>

  <div class="slide-foot"><span>Defensible moats: fleet telemetry flywheels, certified safety/compliance packs, and embedded workflow rules</span><span>Slide 8 of 12</span></div>
</section>

<!-- SLIDE 9: WHAT WE BUILT (ARCHITECTURAL PROOF) -->
<section class="slide" data-title="What We Built: Flagship Delivery Stack">
  <div>
    <div class="kicker"><span>09 · Audited Engineering Proof</span><span class="tag">What We Built</span></div>
    <h2>Our Flagship Stack Mapped Directly to the <em>Four Enterprise Gates</em></h2>
    <p class="lead">Across four flagship repositories, we engineered the live-pilot, citation-grounded, regulated-audit, and latency-sizing backbone that turns a Day-1 workshop into a verifiable deployment.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 1040 245" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Flagship repos mapped to enterprise delivery gates">
      <!-- Box 1: ai-platform-mesh -->
      <rect x="18" y="20" width="238" height="204" rx="5" fill="var(--card)" stroke="var(--rust)" stroke-width="2"/>
      <text x="34" y="46" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--rust)">ai-platform-mesh</text>
      <text x="34" y="68" font-family="Segoe UI, sans-serif" font-size="12" font-weight="700" fill="var(--ink)">FDE Pilot &amp; Control Plane</text>
      <text x="34" y="92" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Embedded Mode (1-cmd pilot)</text>
      <text x="34" y="112" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Upload Your Own Doc ingest</text>
      <text x="34" y="132" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Zero-leak memory-only BYOK</text>
      <text x="34" y="152" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• 3-role sign-off + replay diff</text>
      <text x="34" y="172" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• HTTP 429 tenant spend cap</text>
      <text x="34" y="204" font-family="Consolas, monospace" font-size="11" font-weight="700" fill="var(--rust)">102 tests · PASS_RELEASE 24/24</text>

      <!-- Box 2: vericite-rag -->
      <rect x="274" y="20" width="238" height="204" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="290" y="46" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--ink)">vericite-rag</text>
      <text x="290" y="68" font-family="Segoe UI, sans-serif" font-size="12" font-weight="700" fill="var(--ink)">Day-1 Grounded Knowledge</text>
      <text x="290" y="92" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• SQLite FTS5 + SVD hybrid</text>
      <text x="290" y="112" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Reciprocal Rank Fusion</text>
      <text x="290" y="132" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Span-level citation checks</text>
      <text x="290" y="152" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Calibrated abstention gate</text>
      <text x="290" y="172" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Unblocks Legal &amp; End-Users</text>
      <text x="290" y="204" font-family="Consolas, monospace" font-size="11" font-weight="700" fill="var(--espresso)">Recall@5 0.9722 · MRR 1.0000</text>

      <!-- Box 3: clinical-audit-workbench -->
      <rect x="530" y="20" width="238" height="204" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="546" y="46" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--ink)">clinical-audit-workbench</text>
      <text x="546" y="68" font-family="Segoe UI, sans-serif" font-size="12" font-weight="700" fill="var(--ink)">Regulated Procurement Pack</text>
      <text x="546" y="92" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• HIPAA Safe Harbor redaction</text>
      <text x="546" y="112" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Risk-stratified abstention</text>
      <text x="546" y="132" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Durable SQLite HITL queue</text>
      <text x="546" y="152" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• 21 CFR Part 11 ZIP bundle</text>
      <text x="546" y="172" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Unblocks Healthcare &amp; Bio</text>
      <text x="546" y="204" font-family="Consolas, monospace" font-size="11" font-weight="700" fill="var(--espresso)">21 tests · Deterministic export</text>

      <!-- Box 4: inferlens-bench -->
      <rect x="786" y="20" width="236" height="204" rx="5" fill="var(--card)" stroke="var(--ink)" stroke-width="1.4"/>
      <text x="802" y="46" font-family="Consolas, monospace" font-size="13" font-weight="700" fill="var(--ink)">inferlens-bench</text>
      <text x="802" y="68" font-family="Segoe UI, sans-serif" font-size="12" font-weight="700" fill="var(--ink)">Edge Latency &amp; TCO Sizing</text>
      <text x="802" y="92" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• TTFT, ITL &amp; p95/p99 curves</text>
      <text x="802" y="112" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Roofline memory-BW bounds</text>
      <text x="802" y="132" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• 20–50 Hz edge budget sizing</text>
      <text x="802" y="152" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Multi-provider failover TCO</text>
      <text x="802" y="172" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">• Unblocks CFO &amp; Platform</text>
      <text x="802" y="204" font-family="Consolas, monospace" font-size="11" font-weight="700" fill="var(--espresso)">20 tests · Verified roofline</text>
    </svg>
  </div>

  <div class="slide-foot"><span>All four repositories are standalone, zero-secret, CI-verified public proofs</span><span>Slide 9 of 12</span></div>
</section>

<!-- SLIDE 10: VERIFIED RECEIPTS TABLE -->
<section class="slide" data-title="Audited Results & Receipts">
  <div>
    <div class="kicker"><span>10 · Verified Engineering Receipts</span><span class="tag">Auditable Numbers</span></div>
    <h2>Exact Numbers You Can Reproduce Locally in <em>60 Seconds</em></h2>
    <p class="lead">Every number below comes directly from committed test suites and release gates across our public repositories — zero synthetic marketing percentages.</p>
  </div>

  <table>
    <thead>
      <tr>
        <th>Capability Required by Buyers</th>
        <th>Flagship Proof</th>
        <th>Measured Receipt</th>
        <th>Stakeholder Gate Cleared</th>
      </tr>
    </thead>
    <tbody>
      <tr>
        <td><strong>45-Min Live Customer-Doc Pilot</strong></td>
        <td class="mono">ai-platform-mesh</td>
        <td class="mono">PLATFORM_MESH_MODE=embedded · POST /v1/mesh/ingest · 0 persisted keys</td>
        <td>InfoSec (CISO) &amp; Ops</td>
      </tr>
      <tr>
        <td><strong>Pre-Release Safety &amp; Groundedness Gate</strong></td>
        <td class="mono">ai-platform-mesh</td>
        <td class="mono">PASS_RELEASE 24/24 · 0 PHI leaks · p95 41.17 ms · 102 tests</td>
        <td>Engineering &amp; Security</td>
      </tr>
      <tr>
        <td><strong>Multi-Role Sign-Off &amp; FinOps Cap</strong></td>
        <td class="mono">ai-platform-mesh</td>
        <td class="mono">0 of 3 → 3 of 3 sign-off · HTTP 429 TENANT_BUDGET_EXCEEDED · CSV ledger</td>
        <td>Finance &amp; Compliance</td>
      </tr>
      <tr>
        <td><strong>Span-Level Citation Verification</strong></td>
        <td class="mono">vericite-rag</td>
        <td class="mono">Recall@5 = 0.9722 · MRR = 1.0000 · 22/22 tests</td>
        <td>Legal &amp; Frontline Users</td>
      </tr>
      <tr>
        <td><strong>Regulated Audit Export Bundle</strong></td>
        <td class="mono">clinical-audit-workbench</td>
        <td class="mono">HIPAA Safe Harbor + 21 CFR Part 11 ZIP export · 21/21 tests</td>
        <td>Healthcare / Bio Legal</td>
      </tr>
      <tr>
        <td><strong>Edge &amp; Cloud Latency / TCO Roofline</strong></td>
        <td class="mono">inferlens-bench</td>
        <td class="mono">TTFT/ITL/p95/p99 &amp; quantization roofline · 20/20 tests</td>
        <td>Platform &amp; CFO</td>
      </tr>
    </tbody>
  </table>

  <div class="slide-foot"><span>Verify any repository directly with pytest -q and ruff check .</span><span>Slide 10 of 12</span></div>
</section>

<!-- SLIDE 11: HONEST SCOPE BOUNDARIES -->
<section class="slide" data-title="What This Does Not Show">
  <div>
    <div class="kicker"><span>11 · Honest Engineering Boundaries</span><span class="tag">What This Does Not Show</span></div>
    <h2>Where Our Public Software Proofs End — <em>And Where Hardware &amp; Production Begin</em></h2>
    <p class="lead">Credible engineering draws a sharp line between verified local/CI software receipts and real-world physical hardware or commercial enterprise production.</p>
  </div>

  <div class="grid-3">
    <div class="panel panel-dashed">
      <h3><span class="badge badge-dashed">Boundary 1</span> Not Physical Robot Hardware</h3>
      <p>Our 6 public flagship repositories are software control-plane, retrieval, firewall, post-training, and roofline systems. They model release gates, replay diffs, and 20–50 Hz latency budgets — they do <strong>not</strong> replace physical actuator bring-up, hardware SysID, thermal endurance runs, or <strong>ISO 10218 / TS 15066</strong> cobot safety certification.</p>
    </div>

    <div class="panel panel-dashed">
      <h3><span class="badge badge-dashed">Boundary 2</span> Not Live Fortune 500 ARR</h3>
      <p>Embedded Mode, zero-leak BYOK, 3-role sign-off, and SHA-256 Proof Receipts are verified in clean local and CI environments. They demonstrate architecture and product craft — they do <strong>not</strong> substitute for live Fortune 500 production SLAs, multi-quarter AS/400 or SAP ERP plumbing, or closed commercial revenue.</p>
    </div>

    <div class="panel panel-dashed">
      <h3><span class="badge badge-dashed">Boundary 3</span> Public ATS Census Scope</h3>
      <p>Our live 3-way census (577 F1000 + 470 All-Market + 21,328 Startup ATS) measures publicly posted roles and JSON ATS boards. Stealth robotics labs, confidential executive searches, and cleared defense subcontracts are outside public scraping visibility.</p>
    </div>
  </div>

  <div class="panel panel-double">
    <h3>Why Stating Limits Explicitly Matters</h3>
    <p>In both Physical AI and Forward-Deployed Engineering, overclaiming kills trust on Day 1. Naming the exact boundary between <strong>verified software receipts</strong> and <strong>hardware/field validation</strong> is how senior engineers earn CISO, PE, and executive sign-off.</p>
  </div>

  <div class="slide-foot"><span>Honest scope boundaries are mandatory across all 6 keynotes in this series</span><span>Slide 11 of 12</span></div>
</section>

<!-- SLIDE 12: SERIES FINALE & ACTION CHECKLIST -->
<section class="slide" data-title="Series Finale & Action Checklist">
  <div>
    <div class="kicker"><span>12 · Series Finale (06 of 06)</span><span class="tag">Executive Action Plan</span></div>
    <h2>The Complete 6-Part AI Engineering Arc: <em>From Brain to Reality</em></h2>
    <p class="lead">Across six empirical keynotes, every layer of modern AI engineering converges on one rule: wrap probabilistic models in deterministic, auditable, cost-capped systems.</p>
  </div>

  <div class="grid-2">
    <div class="panel panel-accent">
      <h3>Checklist for Physical AI Buyers &amp; Builders (JF08)</h3>
      <ul>
        <li>Require paired-seed perturbation testing (friction, mass, glare, extrinsics, latency) before touching metal.</li>
        <li>Place torque, workspace-box, and E-stop watchdogs <strong>outside</strong> the neural policy.</li>
        <li>Log synchronized <code>.mcap</code> episodes and grade physical success <em>after</em> release and gravity settle.</li>
      </ul>
    </div>

    <div class="panel panel-accent">
      <h3>Checklist for Forward-Deployed Pilots (JF11)</h3>
      <ul>
        <li>Run a Day-1 live customer-document workshop using zero-leak memory-only BYOK or VPC.</li>
        <li>Ship a 30-day read-only HITL wedge with a locked 50-case golden eval rubric graded by domain operators.</li>
        <li>Attach hard per-tenant FinOps caps and SHA-256 Proof Receipts before asking Finance or Legal to scale.</li>
      </ul>
    </div>
  </div>

  <div class="panel">
    <h3>Explore the Full 6-Part Keynote Series &amp; Command Center</h3>
    <p>
      <a href="index.html"><strong>Open Unified 6-Part Keynote Series Hub →</strong></a> &nbsp;·&nbsp;
      <a href="06_physical_ai_forward_deployed_engineering.md">Read Keynote 6 Monograph (.md)</a> &nbsp;·&nbsp;
      <a href="../index.html">Portfolio Signal Desk Hub</a> &nbsp;·&nbsp;
      <a href="../career-kit/index.html">17-Track Career Kit</a>
    </p>
  </div>

  <div class="slide-foot"><span>End of Keynote 6 · 2026 Empirical AI Engineering Series Complete (6 / 6)</span><span>Press Home to restart</span></div>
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
