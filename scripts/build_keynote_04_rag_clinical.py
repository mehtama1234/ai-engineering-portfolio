"""Build zero-CDN, Ink-and-Paper 12-slide visual keynote deck for Keynote 4: Grounded Search, Citation Verification & Regulated Clinical AI."""
from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_HTML = REPO_ROOT / "docs" / "keynotes" / "04_grounded_rag_regulated_clinical_ai_deck.html"


def build_html() -> str:
    return """<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>Keynote 4: Grounded Search, Citation Verification &amp; Regulated Clinical AI — Signal Desk Visual Deck</title>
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
    <a class="btn" href="04_grounded_rag_regulated_clinical_ai.md">Read Full Monograph (.md)</a>
    <button class="btn" id="themeBtn" type="button">Dark Paper</button>
    <button class="btn btn-accent" type="button" onclick="window.print()">Print / PDF</button>
  </div>
</header>
<div class="progress-track"><div class="progress-fill" id="progressFill"></div></div>

<main class="stage" id="deck">

<!-- SLIDE 1: TITLE & THESIS -->
<section class="slide active" data-title="Title & Plain-English Thesis">
  <div>
    <div class="kicker"><span>Keynote 04 of 06 · 2026 Empirical AI Series</span><span class="tag">Plain-English Thesis</span></div>
    <h1>Grounded Search, Citation Verification <em>&amp; Regulated Clinical AI</em></h1>
    <p class="lead">Language models are trained to sound confident even when guessing. Where mistakes cost lives or trigger fines, production AI must cite exact source sentences—and refuse to answer when proof is missing.</p>
  </div>

  <div class="grid-4">
    <div class="panel panel-accent">
      <div class="kpi-num accent">60.7%</div>
      <div class="kpi-lbl">Fortune 1000 AI roles in Applied AI &amp; Grounded RAG (350 / 577)</div>
    </div>
    <div class="panel">
      <div class="kpi-num">0.9722</div>
      <div class="kpi-lbl">Recall@5 (1.00 MRR, 1.00 Abstention) in vericite-rag eval gate</div>
    </div>
    <div class="panel">
      <div class="kpi-num">30 / 30</div>
      <div class="kpi-lbl">HIPAA Safe Harbor PHI entities redacted (0 raw leaks) in clinical-audit</div>
    </div>
    <div class="panel">
      <div class="kpi-num">24 / 24</div>
      <div class="kpi-lbl">Clinical safety, Merkle vault &amp; 21 CFR Part 11 tests passing</div>
    </div>
  </div>

  <div class="panel">
    <h3>What This Keynote Covers (Zero Jargon, Zero Clichés)</h3>
    <div class="grid-3">
      <div><strong>1. Why Naive RAG Fails:</strong> Vector-only blind spots, sliced headings, fake citations, and always-guessing pipelines.</div>
      <div><strong>2. The 3 Live Sub-Trends:</strong> Hybrid RRF + span provenance, brownfield data plumbing, and HIPAA/FDA clinical HITL.</div>
      <div><strong>3. Audited Proof &amp; Honest Limits:</strong> Verified receipts from <code>vericite-rag</code> &amp; <code>clinical-audit-workbench</code> plus synthetic-data boundaries.</div>
    </div>
  </div>

  <div class="slide-foot"><span>Source: Live 3-Way Census + vericite-rag &amp; clinical-audit-workbench receipts</span><span>Use ← / → keys to navigate</span></div>
</section>

<!-- SLIDE 2: WHY NAIVE RAG BREAKS -->
<section class="slide" data-title="Why Naive Demo RAG Breaks in Production">
  <div>
    <div class="kicker"><span>The 2-Second Aha · Failure Modes</span><span class="tag">Demo vs. Reality</span></div>
    <h2>Four Ways Afternoon "Chunk-and-Embed" Demos <em>Fail Real Users</em></h2>
    <p class="lead">Chopping PDFs into 500-word blocks and pasting top-3 vector hits into a prompt works in a pitch video—and quietly hallucinates in enterprise work.</p>
  </div>

  <div class="grid-2">
    <div class="panel panel-accent">
      <h3>1. Vector-Only Search Misses Exact Codes</h3>
      <p>Embeddings match concepts ("heart attack" ↔ "myocardial infarction") but routinely miss exact IDs like <code>RFC 9110</code>, <code>45 CFR 164.514</code>, or drug codes. You need hybrid BM25 + dense vectors.</p>
    </div>
    <div class="panel">
      <h3>2. Fixed Slicing Destroys Headings</h3>
      <p>Chopping every 500 words detaches <em>"Do not exceed 50 mg"</em> from the section heading naming which drug or pediatric weight band it applies to.</p>
    </div>
    <div class="panel">
      <h3>3. Citation Laundering (Fake Footnotes)</h3>
      <p>Models happily attach <code>[Source 2]</code> to a claim Source 2 never made. Without independent claim-to-span verification, citations create false confidence.</p>
    </div>
    <div class="panel panel-dashed">
      <h3>4. Refusal to Abstain + Raw PHI Leakage</h3>
      <p>Unguarded RAG always guesses—even when the corpus lacks the answer or patient vitals contradict the note—and risks leaking raw patient identifiers upstream.</p>
    </div>
  </div>

  <div class="slide-foot"><span>Core rule: Every claim needs an exact character span; missing evidence must trigger ABSTAINED</span><span>Slide 2 of 12</span></div>
</section>

<!-- SLIDE 3: HYBRID RETRIEVAL & EXACT SPAN PROVENANCE CUTAWAY -->
<section class="slide" data-title="Sub-Trend 4A: Hybrid Retrieval & Exact Span Provenance">
  <div>
    <div class="kicker"><span>Sub-Trend 4A · Architectural Cutaway</span><span class="tag">vericite-rag</span></div>
    <h2>Hybrid BM25 + Dense Search with <em>Exact Character-Offset Proof</em></h2>
    <p class="lead"><code>vericite-rag</code> guarantees <code>source[start_char:end_char] == chunk.text</code>, merges lexical and dense ranks via RRF (`k=60`), and verifies every atomic claim against exact sub-spans.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 960 215" role="img" aria-label="vericite-rag hybrid retrieval, RRF reranking, and citation verification pipeline">
      <rect x="12" y="42" width="160" height="128" rx="4" fill="none" stroke="currentColor" stroke-width="1.6" />
      <text x="24" y="66" font-family="ui-monospace, monospace" font-size="11" font-weight="700" fill="currentColor">1. HEADING CHUNKER</text>
      <text x="24" y="92" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">H1 &gt; H2 &gt; H3 path</text>
      <text x="24" y="112" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Exact start/end char</text>
      <text x="24" y="132" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">SHA-256 span hash</text>

      <line x1="172" y1="84" x2="210" y2="62" stroke="currentColor" stroke-width="1.6" />
      <line x1="172" y1="128" x2="210" y2="148" stroke="currentColor" stroke-width="1.6" />

      <!-- Dual Index -->
      <rect x="210" y="24" width="175" height="72" rx="4" fill="none" stroke="currentColor" stroke-width="1.6" />
      <text x="222" y="48" font-family="ui-monospace, monospace" font-size="11" font-weight="700" fill="currentColor">2A. LEXICAL (FTS5)</text>
      <text x="222" y="72" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">SQLite Okapi BM25</text>

      <rect x="210" y="114" width="175" height="72" rx="4" fill="none" stroke="currentColor" stroke-width="1.6" />
      <text x="222" y="138" font-family="ui-monospace, monospace" font-size="11" font-weight="700" fill="currentColor">2B. DENSE COSINE</text>
      <text x="222" y="162" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">SVD+Hash or OpenAI</text>

      <line x1="385" y1="62" x2="424" y2="105" stroke="currentColor" stroke-width="1.6" />
      <line x1="385" y1="148" x2="424" y2="105" stroke="currentColor" stroke-width="1.6" />

      <rect x="424" y="42" width="194" height="128" rx="4" fill="none" stroke="currentColor" stroke-width="1.8" />
      <text x="436" y="66" font-family="ui-monospace, monospace" font-size="11" font-weight="700" fill="currentColor">3. RRF (k=60) + RERANK</text>
      <text x="436" y="92" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">1 / (60 + rank) fusion</text>
      <text x="436" y="112" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Query coverage + phrase</text>
      <text x="436" y="132" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Heading alignment score</text>

      <line x1="618" y1="105" x2="652" y2="105" stroke="#9a4a22" stroke-width="2.2" />

      <rect x="652" y="28" width="292" height="154" rx="4" fill="rgba(154,74,34,0.10)" stroke="#9a4a22" stroke-width="2.5" />
      <text x="666" y="54" font-family="ui-monospace, monospace" font-size="11" font-weight="700" fill="#9a4a22">4. CITATION &amp; ABSTENTION VERIFIER</text>
      <text x="666" y="82" font-family="Segoe UI, sans-serif" font-size="13" fill="currentColor">If confidence &lt; threshold:</text>
      <text x="666" y="102" font-family="ui-monospace, monospace" font-size="12" font-weight="700" fill="#9a4a22">-> ABSTAINED (refuse to guess)</text>
      <text x="666" y="130" font-family="Segoe UI, sans-serif" font-size="13" fill="currentColor">Else: atomic claim-to-span check</text>
      <text x="666" y="154" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">Citation Precision: 0.9537 · MRR: 1.00</text>
    </svg>
  </div>

  <div class="slide-foot"><span>Zero-network local mode or live OpenAI embeddings · Interactive Signal-Desk workbench at GET /</span><span>Slide 3 of 12</span></div>
</section>

<!-- SLIDE 4: SUB-TREND 4B — BROWNFIELD ENTERPRISE DATA PLUMBING -->
<section class="slide" data-title="Sub-Trend 4B: Brownfield Enterprise Data Plumbing">
  <div>
    <div class="kicker"><span>Sub-Trend 4B · Enterprise Data Reality</span><span class="tag">80% of the Job</span></div>
    <h2>Retrieval Math Is 20% of the Work; <em>Data Plumbing &amp; ACLs Are 80%</em></h2>
    <p class="lead">Across 420 live Fortune 1000 full JDs, RAG appears right next to Databricks, Kafka/Spark, SharePoint, Snowflake, and Epic EHRs—proving freshness and permissions dominate.</p>
  </div>

  <div class="grid-2">
    <div class="svg-frame">
      <svg viewBox="0 0 460 235" role="img" aria-label="Enterprise data and RAG stack mentions across 420 Fortune 1000 full JDs">
        <text x="10" y="18" font-family="Segoe UI, sans-serif" font-size="12" font-weight="700" fill="currentColor">F1000 RAG &amp; DATA ESTATE MENTIONS (n = 420 FULL JDs)</text>

        <text x="10" y="54" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">RAG / Vector Search</text>
        <rect x="175" y="42" width="230" height="16" rx="2" fill="#9a4a22" />
        <text x="413" y="54" font-family="ui-monospace, monospace" font-size="12" font-weight="700" fill="currentColor">138</text>

        <text x="10" y="88" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Databricks</text>
        <rect x="175" y="76" width="138" height="16" rx="2" fill="currentColor" opacity="0.80" />
        <text x="321" y="88" font-family="ui-monospace, monospace" font-size="12" fill="currentColor">83</text>

        <text x="10" y="122" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Kafka / Spark / Airflow</text>
        <rect x="175" y="110" width="75" height="16" rx="2" fill="currentColor" opacity="0.70" />
        <text x="258" y="122" font-family="ui-monospace, monospace" font-size="12" fill="currentColor">45</text>

        <text x="10" y="156" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">SharePoint / M365</text>
        <rect x="175" y="144" width="47" height="16" rx="2" fill="currentColor" opacity="0.60" />
        <text x="230" y="156" font-family="ui-monospace, monospace" font-size="12" fill="currentColor">28</text>

        <text x="10" y="190" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Snowflake</text>
        <rect x="175" y="178" width="42" height="16" rx="2" fill="currentColor" opacity="0.52" />
        <text x="225" y="190" font-family="ui-monospace, monospace" font-size="12" fill="currentColor">25</text>

        <text x="10" y="224" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Epic / HL7 / FHIR</text>
        <rect x="175" y="212" width="20" height="16" rx="2" fill="currentColor" opacity="0.44" />
        <text x="203" y="224" font-family="ui-monospace, monospace" font-size="12" fill="currentColor">12</text>
      </svg>
    </div>

    <div class="panel">
      <h3>Why Enterprise Knowledge Bases Rot</h3>
      <ul>
        <li><strong>Stale Duplicates:</strong> Three versions of an HR or dosing policy sit in SharePoint simultaneously without version ranking.</li>
        <li><strong>Permission Leakage:</strong> Filtering document ACLs <em>after</em> retrieval leaks restricted snippets into the model context.</li>
        <li><strong>Tables &amp; Scanned PDFs:</strong> Raw text extractors scramble financial tables and clinical charts unless structure-aware parsers run upstream.</li>
      </ul>
    </div>
  </div>

  <div class="slide-foot"><span>Source: Live Fortune 1000 analytics (577 postings, 420 full JDs, Dec 28 2026)</span><span>Slide 4 of 12</span></div>
</section>

<!-- SLIDE 5: SUB-TREND 4C — REGULATED CLINICAL AI CUTAWAY -->
<section class="slide" data-title="Sub-Trend 4C: Regulated Clinical AI & 21 CFR Part 11">
  <div>
    <div class="kicker"><span>Sub-Trend 4C · Clinical Safety Cutaway</span><span class="tag">clinical-audit-workbench</span></div>
    <h2>Hard Non-Autonomous Clinical Safety: <em>PHI Out, Clinician Signature In</em></h2>
    <p class="lead"><code>clinical-audit-workbench</code> enforces a hard safety boundary: AI never finalizes clinical orders without an authenticated clinician's 21 CFR Part 11 electronic signature.</p>
  </div>

  <div class="svg-frame">
    <svg viewBox="0 0 960 205" role="img" aria-label="4-stage clinical-audit-workbench HIPAA Safe Harbor, triage, HITL sign-off, and Merkle vault pipeline">
      <rect x="12" y="34" width="214" height="136" rx="4" fill="none" stroke="currentColor" stroke-width="1.6" />
      <text x="24" y="58" font-family="ui-monospace, monospace" font-size="11" font-weight="700" fill="currentColor">1. HIPAA SAFE HARBOR</text>
      <text x="24" y="84" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">8 PHI classes + 17 restricted</text>
      <text x="24" y="102" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">3-digit ZIP prefixes redacted</text>
      <text x="24" y="128" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">30/30 redacted · 0 raw PHI</text>

      <line x1="226" y1="102" x2="254" y2="102" stroke="#9a4a22" stroke-width="2" />

      <rect x="254" y="24" width="224" height="156" rx="4" fill="rgba(154,74,34,0.10)" stroke="#9a4a22" stroke-width="2.5" />
      <text x="266" y="50" font-family="ui-monospace, monospace" font-size="11" font-weight="700" fill="#9a4a22">2. CALIBRATED TRIAGE</text>
      <text x="266" y="76" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">LOW &gt;= 0.75 · MOD &gt;= 0.85</text>
      <text x="266" y="96" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">HIGH / contradiction / OOD:</text>
      <text x="266" y="116" font-family="ui-monospace, monospace" font-size="12" font-weight="700" fill="#9a4a22">-> ABSTAIN_ESCALATE</text>
      <text x="266" y="144" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">autonomous_order = False</text>

      <line x1="478" y1="102" x2="506" y2="102" stroke="currentColor" stroke-width="1.8" />

      <rect x="506" y="34" width="212" height="136" rx="4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-dasharray="5 3" />
      <text x="518" y="58" font-family="ui-monospace, monospace" font-size="11" font-weight="700" fill="currentColor">3. CLINICIAN HITL SIGN</text>
      <text x="518" y="84" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Mandatory rationale (&gt;=10ch)</text>
      <text x="518" y="104" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">21 CFR Part 11 (§11.50/70)</text>
      <text x="518" y="128" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">HMAC-SHA256 bound sig</text>

      <line x1="718" y1="102" x2="746" y2="102" stroke="currentColor" stroke-width="1.8" />

      <rect x="746" y="34" width="202" height="136" rx="4" fill="none" stroke="currentColor" stroke-width="1.6" />
      <text x="758" y="58" font-family="ui-monospace, monospace" font-size="11" font-weight="700" fill="currentColor">4. MERKLE VAULT + ZIP</text>
      <text x="758" y="84" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">No UPDATE/DELETE triggers</text>
      <text x="758" y="104" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Single-byte tamper check</text>
      <text x="758" y="128" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">Offline 21 CFR 11 ZIP</text>
    </svg>
  </div>

  <div class="slide-foot"><span>100% synthetic scenarios only — compliance reference implementation, not a medical device</span><span>Slide 5 of 12</span></div>
</section>

<!-- SLIDE 6: VERICITE-RAG MEASURED EVAL GATE -->
<section class="slide" data-title="Measured Proof: vericite-rag 24-Query Eval Gate">
  <div>
    <div class="kicker"><span>Measured Proof 1 · vericite-rag</span><span class="tag">CI Eval Gate PASS</span></div>
    <h2>Locked Retrieval, Citation &amp; Abstention Metrics <em>in CI</em></h2>
    <p class="lead">Measured via <code>vericite-rag eval-gate --corpus corpus</code> across 12 public-domain engineering &amp; AI standards docs (69 chunks, 24 queries: 18 answerable + 6 unanswerable).</p>
  </div>

  <table>
    <thead>
      <tr><th>Category</th><th>Cases</th><th>Recall@5</th><th>MRR</th><th>nDCG@5</th><th>Citation Precision</th><th>Abstention Acc</th></tr>
    </thead>
    <tbody>
      <tr><td class="mono">lexical</td><td>6</td><td class="mono">1.0000</td><td class="mono">1.0000</td><td class="mono">1.0000</td><td class="mono">1.0000</td><td class="mono">1.0000</td></tr>
      <tr><td class="mono">semantic</td><td>6</td><td class="mono">1.0000</td><td class="mono">1.0000</td><td class="mono">1.0000</td><td class="mono">0.8611</td><td class="mono">1.0000</td></tr>
      <tr><td class="mono">multi_hop</td><td>6</td><td class="mono">0.9167</td><td class="mono">1.0000</td><td class="mono">0.9355</td><td class="mono">1.0000</td><td class="mono">1.0000</td></tr>
      <tr><td class="mono">unanswerable</td><td>6</td><td class="mono">—</td><td class="mono">—</td><td class="mono">—</td><td class="mono">—</td><td class="mono">1.0000</td></tr>
      <tr style="background:var(--sand);"><td><strong>Overall (Locked Gate)</strong></td><td><strong>24</strong></td><td class="mono"><strong>0.9722 (&gt;=0.85)</strong></td><td class="mono"><strong>1.0000 (&gt;=0.70)</strong></td><td class="mono"><strong>0.9785 (&gt;=0.75)</strong></td><td class="mono"><strong>0.9537 (&gt;=0.85)</strong></td><td class="mono"><strong>1.0000 (&gt;=0.85)</strong></td></tr>
    </tbody>
  </table>

  <div class="slide-foot"><span>Unanswerable abstain rate: 1.0000 · False abstain rate: 0.0000 · Exits non-zero in CI on regression</span><span>Slide 6 of 12</span></div>
</section>

<!-- SLIDE 7: CLINICAL-AUDIT-WORKBENCH MEASURED RECEIPT -->
<section class="slide" data-title="Measured Proof: clinical-audit-workbench Demo Receipt">
  <div>
    <div class="kicker"><span>Measured Proof 2 · clinical-audit-workbench</span><span class="tag">24 / 24 Tests Pass</span></div>
    <h2>Five Synthetic Clinical Cases: <em>30 PHI Redactions, 3 Mandatory Escalations</em></h2>
    <p class="lead">Measured via <code>clinical-audit demo</code> against <code>samples/triage_notes.json</code>—verifying Safe Harbor redaction, red-flag abstention, 21 CFR Part 11 signatures, and Merkle root integrity.</p>
  </div>

  <table>
    <thead>
      <tr><th>Case ID</th><th>Acuity</th><th>AI Decision</th><th>Abstained</th><th>Confidence</th><th>PHI Redacted</th><th>Clinician HITL</th></tr>
    </thead>
    <tbody>
      <tr><td class="mono">SYN-001</td><td>LOW</td><td class="mono">PROPOSED_PENDING_REVIEW</td><td>false</td><td class="mono">0.9052</td><td>8</td><td><strong>APPROVED</strong></td></tr>
      <tr><td class="mono">SYN-002</td><td>HIGH</td><td class="mono"><strong>ABSTAIN_ESCALATE</strong></td><td><strong>true</strong></td><td class="mono">0.7983</td><td>7</td><td><strong>ESCALATED</strong></td></tr>
      <tr><td class="mono">SYN-003</td><td>HIGH</td><td class="mono"><strong>ABSTAIN_ESCALATE</strong></td><td><strong>true</strong></td><td class="mono">0.1760</td><td>6</td><td><strong>ESCALATED</strong></td></tr>
      <tr><td class="mono">SYN-004</td><td>MODERATE</td><td class="mono">PROPOSED_PENDING_REVIEW</td><td>false</td><td class="mono">0.9052</td><td>6</td><td><strong>APPROVED</strong></td></tr>
      <tr><td class="mono">SYN-005</td><td>INDETERMINATE</td><td class="mono"><strong>ABSTAIN_ESCALATE</strong></td><td><strong>true</strong></td><td class="mono">0.1279</td><td>3</td><td><strong>ESCALATED</strong></td></tr>
    </tbody>
  </table>

  <div class="panel">
    <h3>Vault &amp; Offline Bundle Receipt</h3>
    <p class="mono">vault_verification: valid=true · events=15 · checkpoints=5 · sqlite_integrity=ok · bundle_verification: valid=true · signatures_verified=true (5/5)</p>
  </div>

  <div class="slide-foot"><span>Repo: github.com/mehtama1234/clinical-audit-workbench · Offline verify: clinical-audit verify-bundle</span><span>Slide 7 of 12</span></div>
</section>

<!-- SLIDE 8: WHO IS PLAYING HERE & LIVE SALARIES -->
<section class="slide" data-title="Who Is Playing Here & Live Salaries">
  <div>
    <div class="kicker"><span>Competitive Map &amp; Live Compensation</span><span class="tag">Market Proof</span></div>
    <h2>Who Builds Grounded Search &amp; Clinical AI—<em>and What They Pay</em></h2>
    <p class="lead">Applied AI &amp; RAG is the largest hiring engine in the economy; regulated clinical &amp; senior enterprise data roles command $155k–$260k cash base.</p>
  </div>

  <div class="grid-2">
    <div class="panel">
      <h3>Startup &amp; Platform Players</h3>
      <ul>
        <li><strong>Enterprise Search &amp; RAG:</strong> Glean, Perplexity Enterprise, Hebbia, Cohere, Databricks Mosaic AI, Snowflake Cortex.</li>
        <li><strong>Hybrid Vector Infra:</strong> Qdrant, Weaviate, Pinecone, Turbopuffer, Elasticsearch, pgvector.</li>
        <li><strong>Clinical &amp; Bio AI:</strong> Abridge, OpenEvidence, Ambience, Tempus, Hippocratic AI, Doctolib, Solace.</li>
        <li><strong>Fortune 1000 Buyers:</strong> Varian/Siemens Healthineers, Gilead Sciences, McKesson, Pall, Merck, Eli Lilly, Capital One.</li>
      </ul>
    </div>

    <div class="svg-frame">
      <svg viewBox="0 0 460 235" role="img" aria-label="Live disclosed USD base salary ranges for grounded RAG and clinical AI roles">
        <text x="10" y="18" font-family="Segoe UI, sans-serif" font-size="12" font-weight="700" fill="currentColor">LIVE DISCLOSED USD BASE BANDS (JF03 / JF10 · 2026)</text>

        <text x="10" y="54" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">McKesson (Lead DS/ML)</text>
        <rect x="242" y="42" width="98" height="16" rx="2" fill="#9a4a22" />
        <text x="348" y="54" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">$155k–$259k</text>

        <text x="10" y="90" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Varian (AI Scientist)</text>
        <rect x="263" y="78" width="63" height="16" rx="2" fill="#9a4a22" />
        <text x="334" y="90" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">$178k–$244k</text>

        <text x="10" y="126" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Reddit (ML Engineer)</text>
        <rect x="270" y="114" width="70" height="16" rx="2" fill="currentColor" opacity="0.78" />
        <text x="348" y="126" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">$186k–$260k</text>

        <text x="10" y="162" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Descript (Lead DS)</text>
        <rect x="284" y="150" width="47" height="16" rx="2" fill="currentColor" opacity="0.70" />
        <text x="339" y="162" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">$200k–$250k</text>

        <text x="10" y="198" font-family="Segoe UI, sans-serif" font-size="12" fill="currentColor">Varian (Neuroclinical)</text>
        <rect x="220" y="186" width="47" height="16" rx="2" fill="currentColor" opacity="0.58" />
        <text x="275" y="198" font-family="ui-monospace, monospace" font-size="11" fill="currentColor">$133k–$182k</text>
      </svg>
    </div>
  </div>

  <div class="slide-foot"><span>Source: Live Workday CXS &amp; Jobicy disclosures captured Dec 26–29, 2026</span><span>Slide 8 of 12</span></div>
</section>

<!-- SLIDE 9: HOW BOTH SYSTEMS PLUG INTO AI-PLATFORM-MESH -->
<section class="slide" data-title="How Both Systems Plug Into ai-platform-mesh">
  <div>
    <div class="kicker"><span>End-to-End Composition · Hop 3 &amp; Hop 4</span><span class="tag">Production Mesh</span></div>
    <h2>One Pipeline: <em>Firewall → Router → VeriCite RAG → Clinical Vault</em></h2>
    <p class="lead"><code>vericite-rag</code> (Hop 3) and <code>clinical-audit-workbench</code> (Hop 4) run standalone or composed inside <code>ai-platform-mesh</code> with W3C tracing and clinician-override learning.</p>
  </div>

  <div class="grid-2">
    <div class="panel panel-accent">
      <h3>Hop 3 (`vericite-rag`) in Live Mesh E2E</h3>
      <ul>
        <li><strong>8 / 8 concurrent grounded RAG requests</strong> served with verified span citations and W3C <code>traceparent</code>.</li>
        <li><strong>2 / 2 unanswerable queries</strong> triggered calibrated abstention cleanly—zero hallucinated answers.</li>
        <li>Supports live user document upload (`POST /v1/mesh/ingest`) with instant downloadable SHA-256 proof receipts.</li>
      </ul>
    </div>
    <div class="panel">
      <h3>Hop 4 (`clinical-audit-workbench`) in Live Mesh E2E</h3>
      <ul>
        <li><strong>3 clinical cases queued</strong>, <strong>0 raw PHI leaks</strong>, Merkle vault <code>valid=true</code>.</li>
        <li><strong>Closed-loop learning (Hop 4 → Hop 5):</strong> Clinician override (`case-b08aa88eebde`) automatically feeds DataForge Align DPO smoke run (`exp_0001`).</li>
        <li>3-role circular human stamps (`Security`, `Clinical`, `Compliance`) export 21 CFR Part 11 proof packets.</li>
      </ul>
    </div>
  </div>

  <div class="slide-foot"><span>Repos: vericite-rag · clinical-audit-workbench · ai-platform-mesh</span><span>Slide 9 of 12</span></div>
</section>

<!-- SLIDE 10: SOTA COMPARISON MATRIX -->
<section class="slide" data-title="What Works Today vs What Still Breaks">
  <div>
    <div class="kicker"><span>Engineering Reality Check · SOTA vs Production</span><span class="tag">Field Matrix</span></div>
    <h2>Grounded RAG &amp; Clinical AI: <em>What Works vs. What Still Breaks</em></h2>
    <p class="lead">Separating battle-tested retrieval &amp; compliance patterns from fragile shortcuts.</p>
  </div>

  <table>
    <thead>
      <tr><th style="width:22%">Layer</th><th style="width:39%">Proven in Production Today</th><th style="width:39%">Still Fragile / Fails Audits</th></tr>
    </thead>
    <tbody>
      <tr><td><strong>Retrieval</strong></td><td>Hybrid BM25 + dense vectors fused via RRF (`k=60`) + heading breadcrumbs + pre-retrieval ACL filters.</td><td>Vector-only search over fixed 500-word chunks with no heading context or permission filter.</td></tr>
      <tr><td><strong>Citations</strong></td><td>Exact char-offset spans (`source[start:end]`) + independent atomic claim-to-span verification.</td><td>Prompting the model "please add [1] footnotes" without verifying whether [1] supports the sentence.</td></tr>
      <tr><td><strong>Abstention</strong></td><td>Explicit `ABSTAINED` / `ABSTAIN_ESCALATE` gates tested in CI against unanswerable trap suites.</td><td>Always returning a confident paragraph even when top retrieval score is garbage.</td></tr>
      <tr><td><strong>Regulated AI</strong></td><td>Safe Harbor PHI de-identification upstream + mandatory clinician e-signature + immutable Merkle vault.</td><td>Sending raw patient notes to consumer APIs and storing mutable plain-text logs.</td></tr>
    </tbody>
  </table>

  <div class="slide-foot"><span>Rule of thumb: An honest "I don't have enough evidence" beats a smooth wrong answer every time</span><span>Slide 10 of 12</span></div>
</section>

<!-- SLIDE 11: HONEST BOUNDARIES -->
<section class="slide" data-title="Honest Boundaries: What This Does Not Show">
  <div>
    <div class="kicker"><span>Skeptical Clinical &amp; ML Audit · Intellectual Honesty</span><span class="tag">Scope Boundaries</span></div>
    <h2>What These Systems <em>Explicitly Do Not Claim</em></h2>
    <p class="lead">Stating synthetic-data limits and evaluation caveats upfront is mandatory in regulated AI.</p>
  </div>

  <div class="grid-3">
    <div class="panel panel-dashed">
      <h3><span class="badge badge-dashed">Boundary 1</span> Not a Medical Device</h3>
      <p><code>clinical-audit-workbench</code> uses <strong>100% synthetic scenarios with zero real PHI</strong>. It is a compliance &amp; clinical-safety engineering reference—not FDA-cleared and never for live patient care.</p>
    </div>
    <div class="panel panel-dashed">
      <h3><span class="badge badge-dashed">Boundary 2</span> Concept-Map Overlap</h3>
      <p>In <code>vericite-rag</code>'s zero-network local mode, the hand-written concept map shares vocabulary with some of the 24 fixed eval queries—making semantic scores optimistic until run on an independent holdout.</p>
    </div>
    <div class="panel panel-dashed">
      <h3><span class="badge badge-dashed">Boundary 3</span> Hand-Set Thresholds</h3>
      <p><code>vericite-rag</code> uses fixed, hand-set grounding weights rather than statistically calibrated probabilities; production teams should calibrate thresholds on domain-labeled holdouts.</p>
    </div>
  </div>

  <div class="panel panel-double">
    <h3>Why Clinical Leaders Respect Hard Boundaries</h3>
    <p>In regulated healthcare and finance, claiming autonomous perfection is an instant disqualification. Hard-coding <code>autonomous_order_finalized = False</code> and documenting evaluation caveats builds real institutional trust.</p>
  </div>

  <div class="slide-foot"><span>Design Principle: Every metric carries its provenance and holdout caveat</span><span>Slide 11 of 12</span></div>
</section>

<!-- SLIDE 12: 90-DAY BLUEPRINT & ROADMAP -->
<section class="slide" data-title="90-Day Grounded & Regulated AI Blueprint">
  <div>
    <div class="kicker"><span>Action Plan · Next Steps</span><span class="tag">90-Day Rollout</span></div>
    <h2>How to Ship Verified, Audit-Ready RAG <em>in 90 Days</em></h2>
    <p class="lead">Fix chunking and hybrid search first, lock citation and abstention gates into CI, and wrap regulated workflows in Safe Harbor redaction and human e-signatures.</p>
  </div>

  <div class="grid-3">
    <div class="panel panel-accent">
      <h3>Days 1–30 · Hybrid &amp; ACLs</h3>
      <ul>
        <li>Switch to heading-aware char-offset chunks</li>
        <li>Deploy BM25 + dense vectors with RRF</li>
        <li>Enforce document ACLs before retrieval</li>
        <li>Add deduplication for stale SharePoint docs</li>
      </ul>
    </div>
    <div class="panel">
      <h3>Days 31–60 · Verify &amp; Gate</h3>
      <ul>
        <li>Add atomic claim-to-span citation checks</li>
        <li>Build 25–50 query eval + unanswerable traps</li>
        <li>Fail CI if Recall@5 or Abstention drops</li>
        <li>Measure false-abstain rate on live queries</li>
      </ul>
    </div>
    <div class="panel">
      <h3>Days 61–90 · Regulated HITL</h3>
      <ul>
        <li>Enable Safe Harbor PHI/PII redaction</li>
        <li>Hard-code human sign-off for high-risk tiers</li>
        <li>Seal decisions in immutable Merkle vaults</li>
        <li>Verify offline inspection ZIP exports</li>
      </ul>
    </div>
  </div>

  <div class="panel">
    <h3>Explore the Connected Evidence &amp; Keynote Series</h3>
    <p>
      <a href="01_ai_agents_in_production_deck.html">← Keynote 1: Agents</a> ·
      <a href="02_ai_security_safety_compliance_deck.html">← Keynote 2: Security</a> ·
      <a href="03_inference_hosting_multicloud_finops_deck.html">← Keynote 3: Inference</a> ·
      <a href="04_grounded_rag_regulated_clinical_ai.md">Full Monograph (Keynote 4)</a> ·
      <a href="https://github.com/mehtama1234/vericite-rag">vericite-rag</a> ·
      <a href="https://github.com/mehtama1234/clinical-audit-workbench">clinical-audit-workbench</a>
    </p>
    <p style="margin-top:8px; color:var(--muted); font-size:14px;"><strong>Up Next in This Series:</strong> Keynote 5 (Post-Training, Evals &amp; Reliability) · Keynote 6 (Physical AI &amp; Forward-Deployed Engineering).</p>
  </div>

  <div class="slide-foot"><span>Keynote 4 of 6 · Grounded Search, Citation Verification &amp; Regulated Clinical AI</span><span>Slide 12 of 12</span></div>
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
