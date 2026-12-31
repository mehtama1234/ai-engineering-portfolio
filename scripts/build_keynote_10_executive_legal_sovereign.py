"""Build zero-CDN, Ink-and-Paper 12-slide visual keynote deck for Keynote 10: Executive Strategy, Product UX, Legal & Sovereign AI."""
from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_HTML = REPO_ROOT / "docs" / "keynotes" / "10_executive_strategy_product_legal_sovereign_ai_deck.html"


def build_html() -> str:
    return """<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Keynote 10: Executive AI Strategy, Product UX, Legal/IP &amp; Sovereign AI</title>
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
    <a class="btn" href="10_executive_strategy_product_legal_sovereign_ai.md">Read Monograph (.md)</a>
    <button class="btn" id="themeBtn" type="button">Dark Paper</button>
    <button class="btn btn-accent" type="button" onclick="window.print()">Print / PDF</button>
  </div>
</header>
<div class="progress-track"><div class="progress-fill" id="progressFill"></div></div>

<main class="stage" id="deck">
<section class="slide active" data-title="Title & Executive Thesis">
  <div>
    <div class="kicker"><span>Keynote 10 of 10 · Executive, Product, Legal &amp; Sovereign AI</span><span class="tag">The Other Half of AI</span></div>
    <h1>Executive AI Strategy, Product UX, <em>Legal/IP &amp; Sovereign AI</em></h1>
    <p class="lead">Code and GPUs are only half the equation. Inside real Fortune 1000 enterprises and governments, five leadership disciplines control 100% of capital allocation, product adoption, legal clearance, and mission approval.</p>
  </div>
  <div class="grid-4">
    <div class="panel panel-accent"><div class="kpi-num accent">$280k–$500k+</div><div class="kpi-lbl">CAIO / SVP AI Strategy USD base band (NE01)</div></div>
    <div class="panel"><div class="kpi-num">$224.8k</div><div class="kpi-lbl">All-Market median base for AI Product &amp; Governance Ops (JF12)</div></div>
    <div class="panel"><div class="kpi-num">1,000</div><div class="kpi-lbl">Fortune 1000 enterprises audited in our live AI census</div></div>
    <div class="panel"><div class="kpi-num">5 Tracks</div><div class="kpi-lbl">Executive &amp; public-sector playbooks (NE01–NE05) + JF12</div></div>
  </div>
  <div class="panel"><h3>Five Non-Coding Pillars Covered</h3><div class="grid-4"><div><strong>1. CAIO &amp; P&amp;L:</strong> Killing pilot sprawl &amp; paved-road platforms.</div><div><strong>2. AI-Native UX:</strong> Inline diffs, citations &amp; 1-click sign-off.</div><div><strong>3. Legal &amp; IP:</strong> Copyright, DPAs &amp; EU AI Act tiers.</div><div><strong>4. FinOps &amp; Defense:</strong> Capacity deals &amp; air-gapped VPCs.</div></div></div>
  <div class="slide-foot"><span>Source: NE01–NE05 &amp; JF12 Career Playbooks + Fortune 1000 Census</span><span>Use ← / → keys</span></div>
</section>

<section class="slide" data-title="The $18M Pilot Sprawl Crisis">
  <div>
    <div class="kicker"><span>02 · Boardroom Reality</span><span class="tag">Why Boards Hire CAIOs</span></div>
    <h2>Replacing "Innovation Theater" With <em>P&amp;L-Accountable Operations</em></h2>
    <p class="lead">Across 2024–2026, typical Fortune 1000 companies spent $5M–$40M on disconnected departmental pilots with zero audited EBITDA impact, unattributed API bills, and Audit Committee warnings.</p>
  </div>
  <div class="svg-frame">
    <svg viewBox="0 0 1040 215" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Consolidating 34 fragmented pilots into 3-5 flagship workflows">
      <rect x="20" y="24" width="380" height="164" rx="5" fill="var(--card)" stroke="var(--muted)" stroke-dasharray="6 4"/>
      <text x="38" y="52" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--muted)">BEFORE: FRAGMENTED SPRAWL</text>
      <text x="38" y="80" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">34 Disconnected Pilots · 9 SaaS Tools</text>
      <text x="38" y="108" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">• $400k/mo unattributed API bills</text>
      <text x="38" y="130" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">• Unlogged PII leakage warnings</text>
      <text x="38" y="152" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--muted)">• Zero audited EBITDA lift</text>

      <line x1="414" y1="106" x2="530" y2="106" stroke="var(--rust)" stroke-width="3"/>
      <polygon points="534,106 522,99 522,113" fill="var(--rust)"/>
      <text x="472" y="92" text-anchor="middle" font-family="Segoe UI, sans-serif" font-size="12" font-weight="700" fill="var(--rust)">90-DAY TRIAGE</text>

      <rect x="548" y="24" width="472" height="164" rx="5" fill="var(--sand)" stroke="var(--rust)" stroke-width="2"/>
      <text x="566" y="52" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">AFTER: PAVED-ROAD AI PORTFOLIO</text>
      <text x="566" y="80" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">3–5 Flagship Workflows With Named P&amp;L Owners</text>
      <text x="566" y="108" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">• Kill bottom 70% of pilots in 30 days</text>
      <text x="566" y="130" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">• Single gateway: SSO + PII scrub + per-BU FinOps caps</text>
      <text x="566" y="152" font-family="Segoe UI, sans-serif" font-size="12.5" fill="var(--ink)">• Multi-provider routing cuts spend 35–50%</text>
    </svg>
  </div>
  <div class="slide-foot"><span>Stage-gate Kill / Pivot / Scale criteria turn AI from a science fair into capital allocation</span><span>Slide 2 of 12</span></div>
</section>

<section class="slide" data-title="AI-Native Product UX Beyond Chat">
  <div>
    <div class="kicker"><span>03 · Sub-Trend 2 (AI Product &amp; Interaction Design)</span><span class="tag">Beyond the Chat Box</span></div>
    <h2>The Blank Chat Box Is the <em>Worst Possible UI for Enterprise Work</em></h2>
    <p class="lead">Frontline nurses, underwriters, and lawyers do not want to invent prompts from scratch. High-adoption AI products embed directly into native screens with inspectable evidence and 1-click actions.</p>
  </div>
  <div class="grid-3">
    <div class="panel panel-accent"><h3>1. Inline Diffs &amp; Previews</h3><p>Show exact proposed edits side-by-side so users verify in 5 seconds instead of reading a 600-word wall of generated text.</p></div>
    <div class="panel panel-accent"><h3>2. Visible Confidence &amp; Sources</h3><p>Attach clickable source spans and explicit "Low Confidence — Human Review Required" cues so users know when to trust vs. double-check.</p></div>
    <div class="panel panel-accent"><h3>3. Reversible Sign-Off Queues</h3><p>Give operators 1-click Approve / Edit / Reject controls backed by an audit trail — turning a 95% model into a 100% trusted workflow.</p></div>
  </div>
  <div class="slide-foot"><span>AI Product &amp; Governance Ops (JF12) commands a $224,750 All-Market median base salary</span><span>Slide 3 of 12</span></div>
</section>

<section class="slide" data-title="AI Legal, IP & Regulatory Compliance">
  <div>
    <div class="kicker"><span>04 · Sub-Trend 3 (AI Legal, IP &amp; Privacy Counsel)</span><span class="tag">Risk &amp; Regulation</span></div>
    <h2>Four Legal Gates Every Enterprise AI Deal Must <em>Clear Before Signature</em></h2>
    <p class="lead">General Counsels do not want to block innovation — they need concrete contractual and technical proof across four regulated dimensions.</p>
  </div>
  <div class="svg-frame">
    <svg viewBox="0 0 1040 195" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Four legal gates for enterprise AI procurement">
      <rect x="18" y="24" width="238" height="146" rx="4" fill="var(--card)" stroke="var(--ink)"/>
      <text x="34" y="52" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">GATE 1 · PRIVACY</text>
      <text x="34" y="76" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">Zero-Retention DPAs</text>
      <text x="34" y="104" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Contractual guarantee that</text>
      <text x="34" y="122" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">customer prompts never train</text>
      <text x="34" y="140" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">vendor base models.</text>

      <rect x="274" y="24" width="238" height="146" rx="4" fill="var(--card)" stroke="var(--ink)"/>
      <text x="290" y="52" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">GATE 2 · IP &amp; COPYRIGHT</text>
      <text x="290" y="76" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">Indemnification</text>
      <text x="290" y="104" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Clear ownership of outputs,</text>
      <text x="290" y="122" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">training-data provenance, &amp;</text>
      <text x="290" y="140" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">third-party IP defense.</text>

      <rect x="530" y="24" width="238" height="146" rx="4" fill="var(--card)" stroke="var(--ink)"/>
      <text x="546" y="52" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">GATE 3 · STANDARDS</text>
      <text x="546" y="76" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">EU AI Act &amp; NIST RMF</text>
      <text x="546" y="104" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Risk-tier classification,</text>
      <text x="546" y="122" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">ISO/IEC 42001 controls, &amp;</text>
      <text x="546" y="140" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">human oversight logs.</text>

      <rect x="786" y="24" width="236" height="146" rx="4" fill="var(--sand)" stroke="var(--rust)" stroke-width="1.8"/>
      <text x="802" y="52" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">GATE 4 · EVIDENCE</text>
      <text x="802" y="76" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">Signed Audit Vault</text>
      <text x="802" y="104" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">Tamper-evident hash logs &amp;</text>
      <text x="802" y="122" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">exportable 21 CFR Part 11</text>
      <text x="802" y="140" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">compliance bundles.</text>
    </svg>
  </div>
  <div class="slide-foot"><span>Pre-built governance packs cut enterprise legal procurement cycles from 9 months down to 3 weeks</span><span>Slide 4 of 12</span></div>
</section>

<section class="slide" data-title="Procurement, Capacity & FinOps">
  <div>
    <div class="kicker"><span>05 · Sub-Trend 4 (AI Procurement &amp; Capacity FinOps)</span><span class="tag">Commercial Discipline</span></div>
    <h2>Buying Compute &amp; Models Without <em>Lock-In or Surprise Bills</em></h2>
    <p class="lead">AI procurement is no longer buying fixed SaaS seats. It requires modeling token elasticity, GPU reservation commitments, and multi-provider portability.</p>
  </div>
  <div class="grid-2">
    <div class="panel panel-accent"><h3>Preventing Single-Vendor Lock-In</h3><ul><li>Route all workloads behind an open internal gateway so switching frontier or open-weight models takes config changes, not rewrites.</li><li>Maintain an automated holdout eval suite to benchmark new cheaper models in 1 hour before renewing annual contracts.</li></ul></div>
    <div class="panel panel-accent"><h3>Enforcing FinOps Chargebacks</h3><ul><li>Attach hard per-business-unit monthly spend caps (<code>HTTP 429</code>) and export CSV chargeback ledgers directly to Finance.</li><li>Negotiate outcome-linked pricing where vendors share accuracy and containment risk.</li></ul></div>
  </div>
  <div class="slide-foot"><span>Capacity &amp; FinOps discipline turns volatile AI experimentation into predictable operating margin</span><span>Slide 5 of 12</span></div>
</section>

<section class="slide" data-title="Workforce Transformation">
  <div>
    <div class="kicker"><span>06 · Sub-Trend 5 (Workforce Enablement &amp; Redesign)</span><span class="tag">People &amp; Adoption</span></div>
    <h2>Why Training Employees on "Prompting" Fails — <em>Redesign the Job Loop</em></h2>
    <p class="lead">Handing out generic prompt cheat sheets produces 7% adoption. Real workforce enablement rewrites SOPs, rewards human verification, and measures cycle-time savings per team.</p>
  </div>
  <div class="grid-3">
    <div class="panel"><h3>1. Co-Design With Champions</h3><p>Build the 50-case golden grading rubric with your top 5 frontline operators — they become internal evangelists who pull peers in.</p></div>
    <div class="panel"><h3>2. Measure Quality + Speed</h3><p>Track both handle-time reduction and error-rate reduction so staff see AI as removing drudgery rather than lowering standards.</p></div>
    <div class="panel"><h3>3. Close the Feedback Loop</h3><p>Every human override inside the sign-off queue automatically becomes a new eval test case for the platform team.</p></div>
  </div>
  <div class="slide-foot"><span>Adoption is an organizational design problem, not a model intelligence problem</span><span>Slide 6 of 12</span></div>
</section>

<section class="slide" data-title="Sovereign, Public-Sector & Defense AI">
  <div>
    <div class="kicker"><span>07 · Sub-Trend 6 (Public Sector, Defense &amp; National Labs)</span><span class="tag">Air-Gapped &amp; Sovereign</span></div>
    <h2>When Zero Bytes Can Leave the Building: <em>Sovereign &amp; Air-Gapped AI</em></h2>
    <p class="lead">Federal agencies (OMB M-24-10 / M-25-21), defense ministries, and sovereign banks cannot send sensitive data to public multi-tenant APIs — driving massive demand for self-hosted, accredited AI stacks.</p>
  </div>
  <div class="svg-frame">
    <svg viewBox="0 0 1040 195" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Air-gapped sovereign AI deployment architecture">
      <rect x="20" y="18" width="1000" height="158" rx="6" fill="var(--paper)" stroke="var(--rust)" stroke-width="2.2" stroke-dasharray="8 4"/>
      <text x="38" y="42" font-family="Consolas, monospace" font-size="12" font-weight="700" fill="var(--rust)">AIR-GAPPED / SOVEREIGN VPC BOUNDARY (ZERO EXTERNAL INTERNET EGRESS)</text>
      <rect x="40" y="60" width="290" height="94" rx="4" fill="var(--card)" stroke="var(--ink)"/>
      <text x="56" y="86" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">Self-Hosted Open Weights</text>
      <text x="56" y="110" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">vLLM / TensorRT-LLM inside</text>
      <text x="56" y="128" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">GovCloud / IL5 / Sovereign GPU</text>

      <rect x="358" y="60" width="310" height="94" rx="4" fill="var(--card)" stroke="var(--ink)"/>
      <text x="374" y="86" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--ink)">Zero-CDN Local UI &amp; Audit</text>
      <text x="374" y="110" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">Zero external fonts/scripts;</text>
      <text x="374" y="128" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--muted)">SHA-256 receipts &amp; RBAC logs</text>

      <rect x="696" y="60" width="304" height="94" rx="4" fill="var(--sand)" stroke="var(--rust)" stroke-width="1.6"/>
      <text x="712" y="86" font-family="Segoe UI, sans-serif" font-size="14" font-weight="700" fill="var(--rust)">Mission Human-in-the-Loop</text>
      <text x="712" y="110" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">Explicit human command authority</text>
      <text x="712" y="128" font-family="Segoe UI, sans-serif" font-size="12" fill="var(--ink)">+ pre-mission red-team gates</text>
    </svg>
  </div>
  <div class="slide-foot"><span>Zero-CDN, self-contained HTML and local SQLite/VPC architectures are native fits for air-gapped environments</span><span>Slide 7 of 12</span></div>
</section>

<section class="slide" data-title="The 5 Non-Engineering Career Tracks">
  <div>
    <div class="kicker"><span>08 · Complete Talent Map</span><span class="tag">Executive &amp; Public Tracks</span></div>
    <h2>Mapping All Six Leadership &amp; Governance Tracks in Our <em>17-Profile Atlas</em></h2>
    <p class="lead">Our Career Command Center pairs every technical track with its exact executive, legal, procurement, enablement, and defense counterpart.</p>
  </div>
  <table>
    <thead><tr><th>Track</th><th>Core Mandate</th><th>Primary Proof Artifact Needed</th></tr></thead>
    <tbody>
      <tr><td><strong>NE01 · Chief AI Officer</strong></td><td>P&amp;L capital allocation, portfolio kill criteria, Board risk</td><td>Paved-road gateway + 1,000-company market benchmark</td></tr>
      <tr><td><strong>JF12 · AI Product &amp; UX</strong></td><td>High-adoption workflows, inline diffs, eval rubrics</td><td>Playbook Studio UX + abstention &amp; sign-off design</td></tr>
      <tr><td><strong>NE02 · AI Legal &amp; IP Counsel</strong></td><td>DPAs, copyright, EU AI Act, NIST RMF &amp; audit trails</td><td>Signed SHA-256 receipts + 21 CFR Part 11 ZIP bundle</td></tr>
      <tr><td><strong>NE03 · Procurement &amp; FinOps</strong></td><td>Capacity sizing, multi-provider portability, spend caps</td><td>Roofline TCO model + HTTP 429 tenant chargebacks</td></tr>
      <tr><td><strong>NE04 · Workforce &amp; Enablement</strong></td><td>SOP redesign, golden grading sets, adoption loops</td><td>Live-doc workshop + operator review queue metrics</td></tr>
      <tr><td><strong>NE05 · Public Sector &amp; Defense</strong></td><td>Air-gapped VPCs, OMB mandates, mission safety</td><td>Zero-CDN local architecture + deterministic CI gates</td></tr>
    </tbody>
  </table>
  <div class="slide-foot"><span>Every track above has a dedicated playbook &amp; 3 timed interview drills in docs/career-kit/index.html</span><span>Slide 8 of 12</span></div>
</section>

<section class="slide" data-title="What We Built for Executives">
  <div>
    <div class="kicker"><span>09 · Audited Platform &amp; Intelligence Proof</span><span class="tag">Built for Leaders</span></div>
    <h2>Governance Infrastructure &amp; <em>Empirical Market Intelligence</em> You Can Inspect</h2>
    <p class="lead">Instead of slide-deck theory, we built the actual paved-road control plane, compliance bundles, and 22,375-job intelligence atlases.</p>
  </div>
  <div class="grid-3">
    <div class="panel panel-accent"><h3>Paved-Road Control Plane</h3><p><code>ai-platform-mesh</code> (102 tests, 24/24 release gate) puts End-Users, Security, Engineering, and Finance in one zero-CDN studio with 3-role sign-off and CSV chargebacks.</p></div>
    <div class="panel panel-accent"><h3>3-Way Live Market Suite</h3><p>Live GitHub Pages atlases auditing <code>1,000/1,000</code> Fortune 1000 firms, <code>21,328</code> startup roles, and <code>470</code> open-market postings with SHA-256 manifests.</p></div>
    <div class="panel panel-accent"><h3>Regulated Audit Exports</h3><p><code>clinical-audit-workbench</code> (21 tests) and <code>trustplane-firewall</code> (64 tests) demonstrate HIPAA redaction, attack blocking, and 21 CFR Part 11 exports.</p></div>
  </div>
  <div class="slide-foot"><span>All hubs are zero-CDN, local-first, and verified in automated CI</span><span>Slide 9 of 12</span></div>
</section>

<section class="slide" data-title="Boardroom Checklist">
  <div>
    <div class="kicker"><span>10 · Governance Playbook</span><span class="tag">Board Audit Questions</span></div>
    <h2>Five Questions Every Board Audit Committee Should Ask <em>Next Quarter</em></h2>
    <p class="lead">Any CEO or Audit Chair can cut through AI hype in 15 minutes with five direct questions.</p>
  </div>
  <div class="panel panel-accent">
    <ol style="margin:0; padding-left:20px; font-size:15.5px; line-height:1.7;">
      <li><strong>Portfolio Focus:</strong> Which 3–5 AI workflows have a named business-unit P&amp;L owner — and which bottom 70% of pilots are we shutting down this month?</li>
      <li><strong>Single Gateway:</strong> What percentage of our AI traffic flows through one governed gateway with automatic PII redaction and per-BU spend caps?</li>
      <li><strong>Measured Holdout Quality:</strong> What is our exact measured error and abstention rate on a locked, operator-graded golden test set?</li>
      <li><strong>Vendor Portability:</strong> How many days would it take to switch model providers if pricing doubles or a vendor changes terms?</li>
      <li><strong>Audit Readiness:</strong> Can we export a tamper-evident audit receipt for any AI-assisted decision made last Tuesday?</li>
    </ol>
  </div>
  <div class="slide-foot"><span>Five concrete questions replace 50 pages of abstract AI strategy slides</span><span>Slide 10 of 12</span></div>
</section>

<section class="slide" data-title="What This Does Not Show">
  <div>
    <div class="kicker"><span>11 · Honest Scope Boundaries</span><span class="tag">What This Does Not Show</span></div>
    <h2>Governance Software &amp; Benchmarks vs. <em>Legal Counsel &amp; Audited Financials</em></h2>
    <p class="lead">Clear boundaries protect executive and legal credibility.</p>
  </div>
  <div class="grid-2">
    <div class="panel panel-dashed"><h3>Not Formal Legal Advice or FedRAMP Accreditation</h3><p>Compliance export bundles, zero-CDN layouts, and NIST/EU AI Act control maps demonstrate technical readiness — they do <strong>not</strong> substitute for outside IP/privacy counsel or official FedRAMP / IL5 government accreditation.</p></div>
    <div class="panel panel-dashed"><h3>Not Audited Fortune 500 EBITDA Statements</h3><p>Our live 3-way hiring census and FinOps chargeback ledgers prove analytical and governance architecture — they do <strong>not</strong> represent audited corporate P&amp;L statements from a live Fortune 500 turnaround.</p></div>
  </div>
  <div class="slide-foot"><span>Honest scope boundaries are enforced across all 10 keynotes</span><span>Slide 11 of 12</span></div>
</section>

<section class="slide" data-title="Complete 136-Slide Library">
  <div>
    <div class="kicker"><span>12 · Library Complete (10 of 10 Deep Dives)</span><span class="tag">136 Slides Live</span></div>
    <h2>100% Coverage Across <em>Engineering, Frontier Physics &amp; Executive Governance</em></h2>
    <p class="lead">Explore the full interactive Trend → Sub-Trend → Sub-Sub-Trend Taxonomy Explorer or return to the 16-Slide Flagship Master Keynote.</p>
  </div>
  <div class="panel panel-double"><h3>Explore the Complete 136-Slide Library</h3><p><a href="taxonomy.html"><strong>Open Interactive Trend → Sub-Trend → Sub-Sub-Trend Explorer →</strong></a> &nbsp;·&nbsp; <a href="00_state_of_production_ai_2026_keynote.html">16-Slide Master Keynote</a> &nbsp;·&nbsp; <a href="index.html">Unified 136-Slide Hub</a> &nbsp;·&nbsp; <a href="../career-kit/index.html">17-Track Career Kit</a></p></div>
  <div class="slide-foot"><span>End of Keynote 10 · Full 10-Part Deep-Dive Series Complete</span><span>Print / PDF ready</span></div>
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
