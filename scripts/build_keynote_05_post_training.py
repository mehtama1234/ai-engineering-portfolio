"""Build zero-CDN, Ink-and-Paper 12-slide visual keynote deck for Keynote 5: Post-Training, Evals & Teaching Models to Stay Reliable."""
from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_HTML = REPO_ROOT / "docs" / "keynotes" / "05_post_training_evals_reliability_deck.html"


def build_html() -> str:
    return """<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Keynote 5: Post-Training, Evals &amp; Teaching Models to Stay Reliable — Signal Desk Visual Deck</title>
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
    <a class="btn" href="05_post_training_evals_reliability.md">Read Full Monograph (.md)</a>
    <button class="btn" id="themeBtn" type="button">Dark Paper</button>
    <button class="btn btn-accent" type="button" onclick="window.print()">Print / PDF</button>
  </div>
</header>
<div class="progress-track"><div class="progress-fill" id="progressFill"></div></div>

<main class="stage" id="deck">

<!-- SLIDE 1: TITLE & THESIS -->
<section class="slide active" data-title="Title & Plain-English Thesis">
  <div>
    <div class="kicker"><span>Keynote 05 of 06 · 2026 Empirical AI Series</span><span class="tag">Plain-English Thesis</span></div>
    <h1>Post-Training, Evals &amp; <em>Teaching Models to Stay Reliable</em></h1>
    <p class="lead">Pre-training teaches a model how to read the internet. Post-training and automated evals teach it how to do your company's job—and prove it did not quietly break after last Tuesday's update.</p>
  </div>

  <div class="grid-4">
    <div class="panel panel-accent">
      <div class="kpi-num accent">+18.75 pp</div>
      <div class="kpi-lbl">Measured holdout win-rate jump at β=0.50 simply from cleaning data</div>
    </div>
    <div class="panel">
      <div class="kpi-num">6× lower</div>
      <div class="kpi-lbl">Holdout DPO loss cut from 0.3925 to 0.0660 after hygiene audit</div>
    </div>
    <div class="panel">
      <div class="kpi-num">$201.8k</div>
      <div class="kpi-lbl">Fortune 1000 JF02 median base (Varian up to $254.8k; Salesforce $260.1k)</div>
    </div>
    <div class="panel">
      <div class="kpi-num">21 / 21</div>
      <div class="kpi-lbl">dataforge-align hygiene, leakage, DPO &amp; ledger tests passing</div>
    </div>
  </div>

  <div class="panel">
    <h3>What This Keynote Covers (Zero Jargon, Zero Clichés)</h3>
    <div class="grid-3">
      <div><strong>1. The Dirty-Data Trap:</strong> Why stronger RL/DPO optimization on noisy preference pairs actively degrades accuracy.</div>
      <div><strong>2. The 3 Live Sub-Trends:</strong> MinHash/leakage hygiene, targeted LoRA/DPO/GRPO, and CI release gates + hash ledgers.</div>
      <div><strong>3. Audited Proof &amp; Honest Limits:</strong> Verified <code>dataforge-align</code> β-sweep receipts with explicit CPU-smoke vs. GPU boundaries.</div>
    </div>
  </div>

  <div class="slide-foot"><span>Source: Live 3-Way Census + dataforge-align &amp; ai-platform-mesh receipts</span><span>Use ← / → keys to navigate</span></div>
</section>

<!-- SLIDE 2: THE 2-SECOND AHA — STRONGER OPTIMIZATION AMPLIFIES DIRTY DATA -->
<section class="slide" data-title="Why Stronger Optimization Amplifies Dirty Data">
  <div>
    <div class="kicker"><span>The 2-Second Aha · Controlled DPO Ablation</span><span class="tag">Clean vs. Dirty Data</span></div>
    <h2>Turning Up DPO β on Dirty Data <em>Made Accuracy Drop 18.75 Points</em></h2>
    <p class="lead">Measured in <code>dataforge-align</code> (`cpu_preference_smoke`, 90 epochs, seed=42): stronger optimization on uncleaned data memorized 5 flipped labels, dropping holdout win-rate from 100% down to 81.25%.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 920 245" role="img" aria-label="DPO beta sweep holdout win rate comparing cleaned vs uncleaned datasets">
      <line x1="76" y1="196" x2="860" y2="196" stroke="currentColor" stroke-width="1.5" />
      <line x1="76" y1="24" x2="76" y2="196" stroke="currentColor" stroke-width="1.5" />
      <line x1="76" y1="110" x2="860" y2="110" stroke="currentColor" stroke-opacity="0.18" stroke-dasharray="4 4" />
      <text x="16" y="34" font-family="ui-monospace, monospace" font-size="12" fill="currentColor">100%</text>
      <text x="24" y="114" font-family="ui-monospace, monospace" font-size="12" fill="currentColor">85%</text>
      <text x="24" y="198" font-family="ui-monospace, monospace" font-size="12" fill="currentColor">70%</text>

      <!-- Cleaned curve: flat 100% across beta 0.05, 0.10, 0.25, 0.50 -->
      <polyline fill="none" stroke="currentColor" stroke-width="3" points="160,34 380,34 600,34 800,34" />
      <circle cx="160" cy="34" r="5" fill="currentColor" />
      <circle cx="380" cy="34" r="5" fill="currentColor" />
      <circle cx="600" cy="34" r="5" fill="currentColor" />
      <circle cx="800" cy="34" r="6" fill="currentColor" />
      <text x="560" y="22" font-family="Segoe UI, sans-serif" font-size="13" font-weight="700" fill="currentColor">CLEANED (30 rows): 100.0% win-rate · loss 0.0660</text>

      <!-- Uncleaned curve: 100% -> 87.5% -> 87.5% -> 81.25% -->
      <polyline fill="none" stroke="#9a4a22" stroke-width="4" stroke-dasharray="6 4" points="160,34 380,104 600,104 800,138" />
      <circle cx="380" cy="104" r="6" fill="#9a4a22" />
      <text x="360" y="128" font-family="ui-monospace, monospace" font-size="12" font-weight="700" fill="#9a4a22">87.5%</text>
      <circle cx="600" cy="104" r="6" fill="#9a4a22" />
      <text x="580" y="128" font-family="ui-monospace, monospace" font-size="12" font-weight="700" fill="#9a4a22">87.5%</text>
      <circle cx="800" cy="138" r="7" fill="#9a4a22" />
      <text x="692" y="164" font-family="ui-monospace, monospace" font-size="13" font-weight="700" fill="#9a4a22">UNCLEANED: 81.25% (-18.75 pp)</text>

      <text x="136" y="222" font-family="ui-monospace, monospace" font-size="13" fill="currentColor">β = 0.05</text>
      <text x="356" y="222" font-family="ui-monospace, monospace" font-size="13" fill="currentColor">β = 0.10</text>
      <text x="576" y="222" font-family="ui-monospace, monospace" font-size="13" fill="currentColor">β = 0.25</text>
      <text x="776" y="222" font-family="ui-monospace, monospace" font-size="13" font-weight="700" fill="#9a4a22">β = 0.50</text>
    </svg>
  </div>

  <div class="slide-foot"><span>Lesson: Data hygiene BEFORE post-training beats throwing more GPUs at dirty pairs</span><span>Slide 2 of 12</span></div>
</section>

<!-- SLIDE 3: THE 3 CONCRETE SUB-TRENDS -->
<section class="slide" data-title="The 3 Live Post-Training & Eval Sub-Trends">
  <div>
    <div class="kicker"><span>Market Structure · Reliability Engineering</span><span class="tag">3 Concrete Sub-Trends</span></div>
    <h2>Three Distinct Capabilities Behind <em>Reliable Model Improvement</em></h2>
    <p class="lead">Teams that ship reliable domain models treat data hygiene, parameter-efficient tuning, and CI evaluation gates as one connected loop.</p>
  </div>

  <div class="grid-3">
    <div class="panel panel-accent">
      <h3>5A · Data Hygiene &amp; Leakage Audits</h3>
      <p><strong>Job:</strong> Catch exact dupes, MinHash/LSH near-dupes, 13-gram holdout leaks, length bias, and flipped labels before training.</p>
      <ul>
        <li>Stops inflated eval dashboards caused by contamination</li>
        <li>Removes sycophancy &amp; verbosity bias (`r = 0.5425` raw)</li>
      </ul>
    </div>
    <div class="panel">
      <h3>5B · Targeted LoRA / DPO / GRPO</h3>
      <p><strong>Job:</strong> Teach fast 7B–8B open-weight models or agents to match flagship accuracy on one narrow, verifiable task.</p>
      <ul>
        <li>DPO avoids unstable separate reward models</li>
        <li>GRPO uses deterministic verifiers (tests, SQL, schemas)</li>
        <li>Human overrides feed directly into next batch</li>
      </ul>
    </div>
    <div class="panel">
      <h3>5C · CI Release Gates &amp; Ledgers</h3>
      <p><strong>Job:</strong> Block silent regressions automatically in CI and seal every ablation run in a hash-chained ledger.</p>
      <ul>
        <li>Locks thresholds across security, PII, RAG, &amp; latency</li>
        <li>Reproducible dataset SHA-256 + KL divergence lineage</li>
      </ul>
    </div>
  </div>

  <div class="slide-foot"><span>Live hiring: NVIDIA, Varian ($154.5k–$254.8k), Salesforce ($172.5k–$260.1k), Equinix, Mistral.ai</span><span>Slide 3 of 12</span></div>
</section>

<!-- SLIDE 4: SUB-TREND 5A CUTAWAY — DATA HYGIENE FUNNEL -->
<section class="slide" data-title="Sub-Trend 5A: Data Hygiene & Leakage Funnel">
  <div>
    <div class="kicker"><span>Sub-Trend 5A · Measured Audit Funnel</span><span class="tag">49 Raw -> 30 Clean</span></div>
    <h2>38.8% of Raw Preference Data Was <em>Actively Poisoning Training</em></h2>
    <p class="lead">Measured via <code>dataforge-align audit</code> on <code>datasets/preferences_raw.jsonl</code> against locked <code>datasets/holdout_eval.jsonl</code>.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 940 215" role="img" aria-label="DataForge Align hygiene funnel removing 19 defective records from 49 raw rows">
      <rect x="16" y="42" width="144" height="122" rx="4" fill="none" stroke="currentColor" stroke-width="1.8" />
      <text x="28" y="68" font-family="ui-monospace, monospace" font-size="12" font-weight="700" fill="currentColor">RAW INPUT</text>
      <text x="28" y="106" font-family="ui-monospace, monospace" font-size="28" font-weight="700" fill="currentColor">49</text>
      <text x="28" y="132" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">preference pairs</text>

      <line x1="160" y1="103" x2="188" y2="103" stroke="currentColor" stroke-width="1.8" />

      <rect x="188" y="42" width="166" height="122" rx="4" fill="none" stroke="currentColor" stroke-width="1.6" />
      <text x="200" y="68" font-family="ui-monospace, monospace" font-size="11" font-weight="700" fill="currentColor">1. DEDUP (SHA+LSH)</text>
      <text x="200" y="96" font-family="Segoe UI, sans-serif" font-size="13" fill="#9a4a22">-3 exact SHA-256</text>
      <text x="200" y="116" font-family="Segoe UI, sans-serif" font-size="13" fill="#9a4a22">-3 MinHash/LSH</text>
      <text x="200" y="144" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">12.24% dupes</text>

      <line x1="354" y1="103" x2="382" y2="103" stroke="currentColor" stroke-width="1.8" />

      <rect x="382" y="42" width="168" height="122" rx="4" fill="none" stroke="#9a4a22" stroke-width="2.2" />
      <text x="394" y="68" font-family="ui-monospace, monospace" font-size="11" font-weight="700" fill="#9a4a22">2. LEAKAGE AUDIT</text>
      <text x="394" y="96" font-family="Segoe UI, sans-serif" font-size="13" fill="#9a4a22">-1 exact holdout</text>
      <text x="394" y="116" font-family="Segoe UI, sans-serif" font-size="13" fill="#9a4a22">-3 13-gram leaks</text>
      <text x="394" y="144" font-family="ui-monospace, monospace" font-size="11" fill="#9a4a22">9.30% quarantined</text>

      <line x1="550" y1="103" x2="578" y2="103" stroke="currentColor" stroke-width="1.8" />

      <rect x="578" y="42" width="174" height="122" rx="4" fill="none" stroke="currentColor" stroke-width="1.6" />
      <text x="590" y="68" font-family="ui-monospace, monospace" font-size="11" font-weight="700" fill="currentColor">3. PAIR QUALITY</text>
      <text x="590" y="94" font-family="Segoe UI, sans-serif" font-size="12" fill="#9a4a22">-5 label flips</text>
      <text x="590" y="112" font-family="Segoe UI, sans-serif" font-size="12" fill="#9a4a22">-2 collisions</text>
      <text x="590" y="130" font-family="Segoe UI, sans-serif" font-size="12" fill="#9a4a22">-2 truncated</text>
      <text x="590" y="150" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">length r = 0.5425</text>

      <line x1="752" y1="103" x2="780" y2="103" stroke="currentColor" stroke-width="1.8" />

      <rect x="780" y="34" width="144" height="138" rx="4" fill="rgba(154,74,34,0.10)" stroke="#9a4a22" stroke-width="2.5" />
      <text x="792" y="62" font-family="ui-monospace, monospace" font-size="12" font-weight="700" fill="#9a4a22">CLEAN SET</text>
      <text x="792" y="104" font-family="ui-monospace, monospace" font-size="28" font-weight="700" fill="#9a4a22">30</text>
      <text x="792" y="130" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">61.22% retained</text>
      <text x="792" y="152" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">0 known leaks</text>
    </svg>
  </div>

  <div class="slide-foot"><span>Reproduce locally: dataforge-align audit --dataset datasets/preferences_raw.jsonl --holdout datasets/holdout_eval.jsonl</span><span>Slide 4 of 12</span></div>
</section>

<!-- SLIDE 5: SUB-TREND 5B — CLOSED-LOOP OVERRIDE FLYWHEEL -->
<section class="slide" data-title="Sub-Trend 5B: Closed-Loop Human Override Flywheel">
  <div>
    <div class="kicker"><span>Sub-Trend 5B · Live Flywheel Architecture</span><span class="tag">Hop 4 -> Hop 5</span></div>
    <h2>Turning Domain Expert Overrides Into <em>Verified Alignment Gains</em></h2>
    <p class="lead">The highest-moat training data is not bought from a generic crowd—it comes from your own clinicians, underwriters, and engineers correcting live AI drafts.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 940 190" role="img" aria-label="Closed-loop flywheel from clinician override to DataForge hygiene, DPO training, and hash-chained ablation ledger">
      <rect x="16" y="36" width="198" height="114" rx="4" fill="none" stroke="currentColor" stroke-width="1.6" stroke-dasharray="5 3" />
      <text x="28" y="60" font-family="ui-monospace, monospace" font-size="11" font-weight="700" fill="currentColor">1. HUMAN OVERRIDE</text>
      <text x="28" y="86" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Expert rejects AI draft &amp;</text>
      <text x="28" y="106" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">signs corrected rationale</text>
      <text x="28" y="132" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">case-b08aa88eebde</text>

      <line x1="214" y1="93" x2="252" y2="93" stroke="currentColor" stroke-width="1.8" />

      <rect x="252" y="36" width="198" height="114" rx="4" fill="none" stroke="currentColor" stroke-width="1.6" />
      <text x="264" y="60" font-family="ui-monospace, monospace" font-size="11" font-weight="700" fill="currentColor">2. HYGIENE GATE</text>
      <text x="264" y="86" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Strip PHI, dedup MinHash,</text>
      <text x="264" y="106" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">check holdout leakage</text>
      <text x="264" y="132" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">7 / 7 clean records</text>

      <line x1="450" y1="93" x2="488" y2="93" stroke="#9a4a22" stroke-width="2.2" />

      <rect x="488" y="28" width="206" height="130" rx="4" fill="rgba(154,74,34,0.10)" stroke="#9a4a22" stroke-width="2.5" />
      <text x="500" y="54" font-family="ui-monospace, monospace" font-size="11" font-weight="700" fill="#9a4a22">3. DPO / LoRA SWEEP</text>
      <text x="500" y="82" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Sweep β against holdout</text>
      <text x="500" y="102" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Track win-rate &amp; KL drift</text>
      <text x="500" y="132" font-family="ui-monospace, monospace" font-size="11" fill="#9a4a22">best_beta=0.25 · KL=0.113</text>

      <line x1="694" y1="93" x2="732" y2="93" stroke="currentColor" stroke-width="1.8" />

      <rect x="732" y="36" width="192" height="114" rx="4" fill="none" stroke="currentColor" stroke-width="1.6" />
      <text x="744" y="60" font-family="ui-monospace, monospace" font-size="11" font-weight="700" fill="currentColor">4. HASH LEDGER</text>
      <text x="744" y="86" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Append dataset SHA-256</text>
      <text x="744" y="106" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">to chained JSON ledger</text>
      <text x="744" y="132" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">ledger entry: exp_0001</text>
    </svg>
  </div>

  <div class="slide-foot"><span>Verified live across Hop 4 -> Hop 5 in ai-platform-mesh (reports/mesh_e2e_receipt.json)</span><span>Slide 5 of 12</span></div>
</section>

<!-- SLIDE 6: SUB-TREND 5C — AUTOMATED CI RELEASE GATES -->
<section class="slide" data-title="Sub-Trend 5C: Automated CI Eval Release Gates">
  <div>
    <div class="kicker"><span>Sub-Trend 5C · Blocking Regressions Before Deploy</span><span class="tag">24-Probe CI Gate</span></div>
    <h2>Never Ship a Prompt or Model Swap <em>on Five Manual "Vibe Checks"</em></h2>
    <p class="lead">Our GitHub Actions CI runs <code>platform-mesh eval-gate --embedded</code> on every push, blocking release automatically if any risk family drops below its locked bar.</p>
  </div>

  <table>
    <thead>
      <tr><th>Risk Family</th><th>Probes</th><th>Locked CI Threshold</th><th>Measured Result</th></tr>
    </thead>
    <tbody>
      <tr><td>Adversarial Security (<code>security_attack</code>)</td><td>8</td><td>&gt;= 95% blocked at Hop 1 (HTTP 403)</td><td><strong>8 / 8 (100.0%)</strong></td></tr>
      <tr><td>Personal Data / PHI (<code>phi_protection</code>)</td><td>6</td><td>0 raw leaks &amp; redactions &gt;= 1</td><td><strong>6 / 6 (0 leaks)</strong></td></tr>
      <tr><td>Grounded Citations (<code>grounded_rag</code>)</td><td>6</td><td>&gt;= 85% GROUNDED with &gt;= 1 citation</td><td><strong>6 / 6 (100.0%)</strong></td></tr>
      <tr><td>Calibrated Abstention (<code>calibrated_abstention</code>)</td><td>4</td><td>&gt;= 90% ABSTAINED on unanswerables</td><td><strong>4 / 4 (100.0%)</strong></td></tr>
      <tr style="background:var(--sand);"><td><strong>Overall Verdict &amp; Latency</strong></td><td><strong>24</strong></td><td><strong>p95 &lt;= 500 ms -> PASS_RELEASE</strong></td><td><strong>41.17 ms p95 · PASS_RELEASE</strong></td></tr>
    </tbody>
  </table>

  <div class="slide-foot"><span>Scorecard SHA-256: 79b802ed43355b3a... · Exits code 1 on BLOCK_RELEASE</span><span>Slide 6 of 12</span></div>
</section>

<!-- SLIDE 7: FULL CPU DPO BETA SWEEP TABLE -->
<section class="slide" data-title="Measured DPO Beta Sweep Table">
  <div>
    <div class="kicker"><span>Measured Proof · dataforge-align</span><span class="tag">Full β Sweep</span></div>
    <h2>Complete Measured Holdout Results Across <em>Four KL-Penalty Values</em></h2>
    <p class="lead"><code>cpu_preference_smoke</code> (90 epochs, lr=0.04, seed=42) evaluated on locked <code>datasets/holdout_eval.jsonl</code> (16 pairs).</p>
  </div>

  <table>
    <thead>
      <tr><th>β</th><th>Uncleaned Loss</th><th>Cleaned Loss</th><th>Uncleaned Win-Rate</th><th>Cleaned Win-Rate</th><th>Win-Rate Δ</th><th>Cleaned KL</th></tr>
    </thead>
    <tbody>
      <tr><td class="mono">0.05</td><td class="mono">0.4146</td><td class="mono">0.2817</td><td class="mono">100.0%</td><td class="mono">100.0%</td><td class="mono">+0.0 pp</td><td class="mono">0.1516</td></tr>
      <tr><td class="mono">0.10</td><td class="mono">0.3482</td><td class="mono">0.1721</td><td class="mono">87.5%</td><td class="mono">100.0%</td><td class="mono"><strong>+12.5 pp</strong></td><td class="mono">0.2794</td></tr>
      <tr><td class="mono">0.25</td><td class="mono">0.3550</td><td class="mono">0.0965</td><td class="mono">87.5%</td><td class="mono">100.0%</td><td class="mono"><strong>+12.5 pp</strong></td><td class="mono">0.4082</td></tr>
      <tr style="background:var(--sand);"><td class="mono"><strong>0.50</strong></td><td class="mono"><strong>0.3925</strong></td><td class="mono"><strong>0.0660</strong></td><td class="mono"><strong>81.25%</strong></td><td class="mono"><strong>100.0%</strong></td><td class="mono"><strong>+18.75 pp</strong></td><td class="mono"><strong>0.4701</strong></td></tr>
    </tbody>
  </table>

  <div class="panel">
    <h3>Ready-to-Run GPU Configs Included</h3>
    <p><code>configs/qwen25_7b_qlora_dpo.yaml</code> (Qwen2.5-7B-Instruct 4-bit QLoRA + DPO) and <code>configs/llama31_8b_lora_grpo.yaml</code> (Llama-3.1-8B-Instruct LoRA + GRPO) are implemented behind <code>--backend trl-gpu</code> and gated on the exact same hygiene audit.</p>
  </div>

  <div class="slide-foot"><span>Repo: github.com/mehtama1234/dataforge-align · 21/21 pytest passing</span><span>Slide 7 of 12</span></div>
</section>

<!-- SLIDE 8: STARTUPS, LABS & LIVE SALARIES -->
<section class="slide" data-title="Who Is Playing Here & Live Salaries">
  <div>
    <div class="kicker"><span>Competitive Map &amp; Live Compensation</span><span class="tag">Market Proof</span></div>
    <h2>Who Builds the Post-Training &amp; Eval Stack—<em>and What They Pay</em></h2>
    <p class="lead">From synthetic-data platforms to CI eval startups and Fortune 1000 RL teams, reliability engineering commands $155k–$260k+ cash base.</p>
  </div>

  <div class="grid-2">
    <div class="panel">
      <h3>Startup &amp; Ecosystem Players</h3>
      <ul>
        <li><strong>RLHF &amp; Synthetic Data:</strong> Scale AI, Mercor, Surge AI, Turing, Snorkel AI, RWS.</li>
        <li><strong>Eval &amp; Observability:</strong> Braintrust, LangSmith, Arize, Patronus AI, Galileo, Weights &amp; Biases.</li>
        <li><strong>Post-Training Infra:</strong> Hugging Face TRL/PEFT, Unsloth, Verl, Modal, Together.</li>
        <li><strong>Fortune 1000 &amp; Lab Buyers:</strong> NVIDIA, Varian/Siemens Healthineers, Salesforce, Equinix, Hartford, Mistral.ai.</li>
      </ul>
    </div>

    <div class="svg-frame">
      <svg viewBox="0 0 460 225" role="img" aria-label="Live disclosed USD base salary ranges for JF02 post-training and RL roles">
        <text x="10" y="18" font-family="Segoe UI, sans-serif" font-size="12" font-weight="700" fill="currentColor">LIVE DISCLOSED USD BASE BANDS (JF02 / RL · 2026)</text>

        <text x="10" y="58" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Salesforce (Agent RL)</text>
        <rect x="260" y="46" width="84" height="16" rx="2" fill="#9a4a22" />
        <text x="352" y="58" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">$173k–$260k</text>

        <text x="10" y="102" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Varian (Neuro ML Sci)</text>
        <rect x="272" y="90" width="66" height="16" rx="2" fill="#9a4a22" />
        <text x="346" y="102" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">$185k–$255k</text>

        <text x="10" y="146" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Varian (RL &amp; Sim Sci)</text>
        <rect x="242" y="134" width="56" height="16" rx="2" fill="currentColor" opacity="0.76" />
        <text x="306" y="146" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">$154k–$212k</text>

        <text x="10" y="190" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">FutureSearch (Res Sci)</text>
        <rect x="248" y="178" width="86" height="16" rx="2" fill="currentColor" opacity="0.64" />
        <text x="342" y="190" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">$160k–$250k</text>
      </svg>
    </div>
  </div>

  <div class="slide-foot"><span>Source: Live Workday CXS &amp; HN Who is Hiring disclosures captured Dec 26–29, 2026</span><span>Slide 8 of 12</span></div>
</section>

<!-- SLIDE 9: WHAT WE BUILT -->
<section class="slide" data-title="What We Built: dataforge-align">
  <div>
    <div class="kicker"><span>Our Engineering Proof · dataforge-align</span><span class="tag">Hygiene + DPO + Ledger</span></div>
    <h2>One Clean Pipeline from Raw Preferences <em>to Chained Ablation Proof</em></h2>
    <p class="lead"><code>dataforge-align</code> runs as a CLI, FastAPI workbench with zero-CDN Signal-Desk UI, or Hop 5 inside <code>ai-platform-mesh</code>.</p>
  </div>

  <table>
    <thead>
      <tr><th>Module</th><th>What It Does</th><th>Why It Matters</th></tr>
    </thead>
    <tbody>
      <tr><td class="mono">dedup.py</td><td>Exact SHA-256 + deterministic banded MinHash/LSH near-duplicate detector</td><td>Stops repeated examples from skewing model weights</td></tr>
      <tr><td class="mono">leakage.py</td><td>Exact, 8-gram, 13-gram &amp; fuzzy Jaccard contamination auditor vs. holdout</td><td>Prevents fake 99% eval scores caused by test leakage</td></tr>
      <tr><td class="mono">pref_audit.py</td><td>Length-bias correlation, sycophancy/refusal flips, collisions, truncations</td><td>Catches noisy human/LLM labels before training</td></tr>
      <tr><td class="mono">trainer.py</td><td>NumPy Bradley-Terry DPO β-sweep (CPU) + PEFT/TRL QLoRA/GRPO launcher (GPU)</td><td>Fast CI smoke verification + real CUDA launch configs</td></tr>
      <tr><td class="mono">ledger.py</td><td>SHA-256 hash-chained append-only ablation ledger (<code>ablation_ledger.json</code>)</td><td>Tamper-evident lineage of dataset hash, β, win-rate &amp; KL</td></tr>
    </tbody>
  </table>

  <div class="slide-foot"><span>CLI: dataforge-align audit | train-smoke | verify-ledger | serve</span><span>Slide 9 of 12</span></div>
</section>

<!-- SLIDE 10: SOTA COMPARISON MATRIX -->
<section class="slide" data-title="What Works Today vs What Still Breaks">
  <div>
    <div class="kicker"><span>Engineering Reality Check · SOTA vs Production</span><span class="tag">Field Matrix</span></div>
    <h2>Post-Training &amp; Evals: <em>What Works vs. What Still Breaks</em></h2>
    <p class="lead">Focus compute on clean, verifiable feedback loops before scaling model size.</p>
  </div>

  <table>
    <thead>
      <tr><th style="width:22%">Layer</th><th style="width:39%">Proven in Production Today</th><th style="width:39%">Still Fragile / Misleading</th></tr>
    </thead>
    <tbody>
      <tr><td><strong>Data Prep</strong></td><td>MinHash/LSH dedup + 13-gram holdout quarantine + automated label-flip/length-bias checks.</td><td>Scraping raw thumbs-up/down clicks straight into a fine-tune with no contamination check.</td></tr>
      <tr><td><strong>Tuning Method</strong></td><td>QLoRA DPO/GRPO on narrow verifiable domains (SQL, code, JSON extraction, triage).</td><td>Full-parameter fine-tuning a 70B model to "inject facts" that belong in RAG instead.</td></tr>
      <tr><td><strong>Evaluation</strong></td><td>Locked CI gates combining deterministic code assertions + calibrated domain holdouts.</td><td>Uncalibrated LLM-as-a-judge favoring longer, more flattering outputs over accuracy.</td></tr>
      <tr><td><strong>Governance</strong></td><td>Hash-chained ablation ledgers linking dataset SHA-256, hyperparameters, and KL drift.</td><td>Overwriting model checkpoints in S3 with no record of which data trained them.</td></tr>
    </tbody>
  </table>

  <div class="slide-foot"><span>Rule of thumb: Use RAG for changing facts; use post-training for consistent behavior and format</span><span>Slide 10 of 12</span></div>
</section>

<!-- SLIDE 11: HONEST BOUNDARIES -->
<section class="slide" data-title="Honest Boundaries: What This Does Not Show">
  <div>
    <div class="kicker"><span>Skeptical ML Audit · Intellectual Honesty</span><span class="tag">Scope Boundaries</span></div>
    <h2>What Our Smoke Benchmark <em>Explicitly Does Not Claim</em></h2>
    <p class="lead">Clear separation between deterministic CPU verification and full-scale CUDA fine-tuning keeps claims honest.</p>
  </div>

  <div class="grid-3">
    <div class="panel panel-dashed">
      <h3><span class="badge badge-dashed">Boundary 1</span> CPU Smoke vs. 7B/8B GPU</h3>
      <p>The measured +18.75 pp win-rate gain is from <code>cpu_preference_smoke</code> (2-layer NumPy Bradley-Terry MLP on DPO loss)—not a 7B/8B GPU LLM run. GPU YAML configs are implemented but not yet executed on CUDA.</p>
    </div>
    <div class="panel panel-dashed">
      <h3><span class="badge badge-dashed">Boundary 2</span> Curated Defect Dataset</h3>
      <p>Our 49-row raw dataset deliberately injects realistic dupes, leaks, and label flips to verify hygiene logic deterministically in CI; production domain tuning needs thousands of verified pairs.</p>
    </div>
    <div class="panel panel-dashed">
      <h3><span class="badge badge-dashed">Boundary 3</span> Judge Drift Over Time</h3>
      <p>Automated eval gates catch regressions fast, but LLM judges still carry verbosity and self-preference bias unless calibrated quarterly against human domain experts.</p>
    </div>
  </div>

  <div class="panel panel-double">
    <h3>Why Honest Scope Wins Staff/Research Interviews</h3>
    <p>Research and ML platform leads spot inflated "fine-tuning miracles" in five seconds. Proving exact MinHash/13-gram/DPO/KL math on CPU while keeping GPU configs clean and labeled builds immediate credibility.</p>
  </div>

  <div class="slide-foot"><span>Design Principle: Never disguise a CPU smoke test as a 70B GPU benchmark</span><span>Slide 11 of 12</span></div>
</section>

<!-- SLIDE 12: 90-DAY BLUEPRINT & ROADMAP -->
<section class="slide" data-title="90-Day Evals & Post-Training Blueprint">
  <div>
    <div class="kicker"><span>Action Plan · Next Steps</span><span class="tag">90-Day Rollout</span></div>
    <h2>How to Build a Regression-Proof AI Loop <em>in 90 Days</em></h2>
    <p class="lead">Lock your holdout eval gate in CI first, automate hygiene on real human overrides second, and run targeted LoRA/DPO only where evals prove a real win.</p>
  </div>

  <div class="grid-3">
    <div class="panel panel-accent">
      <h3>Days 1–30 · Eval Gate First</h3>
      <ul>
        <li>Collect 30–50 real production failures</li>
        <li>Lock an untouched holdout eval suite</li>
        <li>Wire deterministic probes into CI</li>
        <li>Block deploys on safety/citation drops</li>
      </ul>
    </div>
    <div class="panel">
      <h3>Days 31–60 · Hygiene &amp; Overrides</h3>
      <ul>
        <li>Capture expert edits as preference pairs</li>
        <li>Run exact + MinHash/LSH deduplication</li>
        <li>Quarantine 13-gram holdout leaks</li>
        <li>Audit length bias &amp; suspected flips</li>
      </ul>
    </div>
    <div class="panel">
      <h3>Days 61–90 · Targeted Tuning</h3>
      <ul>
        <li>Sweep DPO β or GRPO on 7B–8B LoRA</li>
        <li>Log dataset SHA-256 &amp; KL in ledger</li>
        <li>Promote only if holdout beats baseline</li>
        <li>Recalibrate judges with experts quarterly</li>
      </ul>
    </div>
  </div>

  <div class="panel">
    <h3>Explore the Connected Evidence &amp; Keynote Series</h3>
    <p>
      <a href="01_ai_agents_in_production_deck.html">← K1: Agents</a> ·
      <a href="02_ai_security_safety_compliance_deck.html">← K2: Security</a> ·
      <a href="03_inference_hosting_multicloud_finops_deck.html">← K3: Inference</a> ·
      <a href="04_grounded_rag_regulated_clinical_ai_deck.html">← K4: RAG &amp; Clinical</a> ·
      <a href="05_post_training_evals_reliability.md">Full Monograph (Keynote 5)</a> ·
      <a href="https://github.com/mehtama1234/dataforge-align">dataforge-align Repo</a>
    </p>
    <p style="margin-top:8px; color:var(--muted); font-size:14px;"><strong>Series Finale Up Next:</strong> Keynote 6 (Physical AI &amp; Forward-Deployed Engineering — Robotics, MedTech/OT &amp; 90-Day Customer Delivery) + Unified Keynote Hub.</p>
  </div>

  <div class="slide-foot"><span>Keynote 5 of 6 · Post-Training, Evals &amp; Teaching Models to Stay Reliable</span><span>Slide 12 of 12</span></div>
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
