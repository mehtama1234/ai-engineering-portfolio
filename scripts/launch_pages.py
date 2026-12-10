#!/usr/bin/env python3
"""Launch showcase pages for AI Engineering Portfolio:
  1. site/flagships.html  — Playbook Flagships Landing Page & 10-for-10 Ecosystem Explorer
  2. site/deck.html       — 12-Slide Interactive Ink-and-Paper Pitch & Architecture Deck (16:9 PDF-ready)
  3. site/one-pager.html  — 1-Page Printable US-Letter Executive & Hiring Tear-Sheet

Pure Python 3.10+ stdlib only. Zero external CDN requests, zero green anywhere,
warm archival ink-and-paper palette (#f3ede2 / #fbf7f0 / #ece4d5 / #2b2622 / #5a5047),
one rust mark (#9a4a22) per screen/slide, plain English first with honest scope boundaries.
"""

from __future__ import annotations

import html
from typing import Any, Callable


def _esc(text: Any) -> str:
    return html.escape(str(text), quote=True)


ECOSYSTEM_AREAS: list[dict[str, Any]] = [
    {
        "num": "01",
        "area": "End-to-End Platform Mesh",
        "repos": [("ai-platform-mesh", "https://github.com/mehtama1234/ai-platform-mesh")],
        "metrics": "24/24 tests · 0 dropped on 503 failover · 9.5/10 Cold Readers",
        "plain": "Live six-service platform wiring safety firewall, failover router, grounded retrieval, 3-role sign-off vault, and alignment flywheel behind one auditable walkthrough.",
    },
    {
        "num": "02",
        "area": "Eval, Observability & Release Gates",
        "repos": [
            ("meridian", "https://github.com/mehtama1234/meridian"),
            ("ai-engineering-portfolio", "https://github.com/mehtama1234/ai-engineering-portfolio"),
        ],
        "metrics": "540+ hub tests · 18 SHA-256/Merkle receipts · 50 stdlib packages",
        "plain": "Locked holdouts, slice-weighted release gates, and cryptographic verification packs replacing single-average demo scores.",
    },
    {
        "num": "03",
        "area": "Grounded Knowledge & Hybrid RAG",
        "repos": [("vericite-rag", "https://github.com/mehtama1234/vericite-rag")],
        "metrics": "22/22 tests · Recall@5 97.2% · MRR 1.000 · Abstention 100%",
        "plain": "SQLite FTS5 lexical + SVD dense hybrid retrieval with Reciprocal Rank Fusion and strict abstention when source evidence is missing.",
    },
    {
        "num": "04",
        "area": "Bounded Agents & Enterprise Orchestration",
        "repos": [
            ("atlas-mep", "https://github.com/mehtama1234/atlas-mep"),
            ("agentic-enterprise-platform", "https://github.com/mehtama1234/agentic-enterprise-platform"),
        ],
        "metrics": "Default-deny MCP allowlists · HMAC-SHA256 tool tokens · DAG replay",
        "plain": "Explicit tool capability contracts, bounded execution budgets, checkpointed state snapshots, and runaway loop breakers.",
    },
    {
        "num": "05",
        "area": "Inference, Serving & 0-Drop Failover",
        "repos": [("inferlens-bench", "https://github.com/mehtama1234/inferlens-bench")],
        "metrics": "20/20 tests · Async SSE TTFT/ITL · 10/10 served / 0 dropped on 503",
        "plain": "Streaming TTFT/ITL profiler and EWMA circuit-breaker router that shifts live traffic to a healthy fallback without dropping requests.",
    },
    {
        "num": "06",
        "area": "Post-Training & Alignment Data Hygiene",
        "repos": [("dataforge-align", "https://github.com/mehtama1234/dataforge-align")],
        "metrics": "21/21 tests · 49 → 30 cleaned · DPO win-rate 81.25% → 100.0%",
        "plain": "MinHash/LSH deduplication and 8/13-gram benchmark leakage quarantine turning audited production traces into clean preference pairs.",
    },
    {
        "num": "07",
        "area": "AI Security, Privacy & Governance",
        "repos": [("trustplane-firewall", "https://github.com/mehtama1234/trustplane-firewall")],
        "metrics": "24/24 tests · 74 probes · ASR 100% → 2.38% · FPR 0.00% · PII 100%",
        "plain": "Policy-as-code ingress firewall blocking prompt injection, encoding bypasses, and PII leakage with zero false positives on benign prompts.",
    },
    {
        "num": "08",
        "area": "Real-Time Voice & Multimodal Audio",
        "repos": [("auralis-voice-os", "https://github.com/mehtama1234/auralis-voice-os")],
        "metrics": "Sub-500ms turn-budget modeling · Barge-in & streaming telemetry",
        "plain": "End-to-end voice turn-latency decomposition across VAD, ASR, LLM prefill, and TTS synthesis with explicit jitter budgets.",
    },
    {
        "num": "09",
        "area": "Clinical & Regulated AI Audit",
        "repos": [("clinical-audit-workbench", "https://github.com/mehtama1234/clinical-audit-workbench")],
        "metrics": "21/21 tests · 0/3 → 3/3 explicit roles · 30 PHI redactions · Merkle vault",
        "plain": "21 CFR Part 11 multi-role human sign-off (Attending, Pharmacist, Safety Officer) backed by tamper-evident Merkle audit proofs.",
    },
    {
        "num": "10",
        "area": "Silicon, Hardware & Scientific / Neuro AI",
        "repos": [
            ("ai-hardware-analysis", "https://github.com/mehtama1234/ai-hardware-analysis"),
            ("ai-for-sciences", "https://github.com/mehtama1234/ai-for-sciences"),
            ("neuro-foundation-platform", "https://github.com/mehtama1234/neuro-foundation-platform"),
        ],
        "metrics": "Roofline physics · Scientific discovery loops · Neural foundation benchmarks",
        "plain": "Hardware arithmetic-intensity ceilings, closed-loop scientific assay tooling, and neuro-foundation model evaluation harnesses.",
    },
]


MESH_STEPS: list[dict[str, str]] = [
    {
        "step": "Step 01",
        "title": "Platform Overview & Before/After Proof",
        "img": "assets/mesh-screenshots/step1-overview-1440.png",
        "alt": "AI Platform Mesh Step 1 overview showing unguarded versus 5-gate architecture proof",
        "caption": "Plain-English architectural map contrasting an unguarded model endpoint against the five live production gates—no jargon required to see what each gate stops.",
    },
    {
        "step": "Step 02",
        "title": "Try Live Across All 5 Safety & Grounding Gates",
        "img": "assets/mesh-screenshots/step2-trylive-1440.png",
        "alt": "AI Platform Mesh Step 2 live request runner inspecting firewall, retrieval, and citation verdicts",
        "caption": "Run benign, adversarial, or unsupported prompts through the live six-service mesh and inspect exact firewall verdicts, retrieved source spans, and abstention decisions.",
    },
    {
        "step": "Step 03",
        "title": "Mid-Load 503 Overload Failover (0 Dropped)",
        "img": "assets/mesh-screenshots/step3-stress-1440.png",
        "alt": "AI Platform Mesh Step 3 stress test showing 10 of 10 requests served with 0 dropped during primary 503 outage",
        "caption": "Inject a real HTTP 503 fault into the primary inference worker mid-burst: InferLens trips its circuit breaker and serves 10/10 requests with 0 drops.",
    },
    {
        "step": "Step 04",
        "title": "3-Role Clinical Sign-Off & Merkle Audit Vault",
        "img": "assets/mesh-screenshots/step4-signoff-1440.png",
        "alt": "AI Platform Mesh Step 4 clinical sign-off workflow advancing from 0 of 3 to 3 of 3 roles with Merkle root",
        "caption": "High-stakes outputs stay locked until Attending, Pharmacist, and Safety Officer record explicit 21 CFR Part 11 sign-offs sealed in a SHA-256 Merkle chain.",
    },
]


def _five_gate_svg() -> str:
    """Clean archival 5-Gate cutaway mechanism diagram with one rust accent on the verification gate."""
    return """<svg viewBox="0 0 1120 270" role="img" aria-label="Five-Gate Production AI Architecture Cutaway" style="width:100%;height:auto;display:block;">
  <rect x="4" y="4" width="1112" height="262" rx="8" fill="#ece4d5" stroke="#8f7d69" stroke-width="1.4"/>
  <text x="26" y="34" font-family="'IBM Plex Sans Condensed', 'Arial Narrow', sans-serif" font-size="13" font-weight="600" fill="#5a5047" letter-spacing="1.3">FIVE-GATE ARCHITECTURE · ONE RUST ACCENT ON THE LIVE VERIFICATION &amp; ABSTENTION GATE</text>

  <!-- Gate 1 -->
  <g transform="translate(26,56)">
    <rect x="0" y="0" width="194" height="162" rx="6" fill="#fbf7f0" stroke="#8f7d69" stroke-width="1.4"/>
    <text x="14" y="26" font-family="'IBM Plex Sans Condensed', sans-serif" font-size="12" font-weight="600" fill="#5a5047">GATE 1 · SAFETY DOOR</text>
    <text x="14" y="54" font-family="Fraunces, Georgia, serif" font-size="19" font-weight="600" fill="#2b2622">TrustPlane</text>
    <text x="14" y="82" font-family="'Source Serif 4', Georgia, serif" font-size="13.5" fill="#5a5047">Blocks prompt injection</text>
    <text x="14" y="102" font-family="'Source Serif 4', Georgia, serif" font-size="13.5" fill="#5a5047">&amp; scrubs PII/PHI before</text>
    <text x="14" y="122" font-family="'Source Serif 4', Georgia, serif" font-size="13.5" fill="#5a5047">the model sees input.</text>
    <text x="14" y="148" font-family="'IBM Plex Sans Condensed', sans-serif" font-size="12" font-weight="600" fill="#2b2622">ASR 100% → 2.38% · FPR 0%</text>
  </g>
  <line x1="220" y1="137" x2="242" y2="137" stroke="#2b2622" stroke-width="2"/>
  <polygon points="242,137 234,132 234,142" fill="#2b2622"/>

  <!-- Gate 2 -->
  <g transform="translate(246,56)">
    <rect x="0" y="0" width="194" height="162" rx="6" fill="#fbf7f0" stroke="#8f7d69" stroke-width="1.4"/>
    <text x="14" y="26" font-family="'IBM Plex Sans Condensed', sans-serif" font-size="12" font-weight="600" fill="#5a5047">GATE 2 · ROUTER</text>
    <text x="14" y="54" font-family="Fraunces, Georgia, serif" font-size="19" font-weight="600" fill="#2b2622">InferLens</text>
    <text x="14" y="82" font-family="'Source Serif 4', Georgia, serif" font-size="13.5" fill="#5a5047">Streams SSE tokens,</text>
    <text x="14" y="102" font-family="'Source Serif 4', Georgia, serif" font-size="13.5" fill="#5a5047">tracks TTFT/ITL, and</text>
    <text x="14" y="122" font-family="'Source Serif 4', Georgia, serif" font-size="13.5" fill="#5a5047">fails over on HTTP 503.</text>
    <text x="14" y="148" font-family="'IBM Plex Sans Condensed', sans-serif" font-size="12" font-weight="600" fill="#2b2622">10/10 served · 0 dropped</text>
  </g>
  <line x1="440" y1="137" x2="462" y2="137" stroke="#9a4a22" stroke-width="2.2"/>
  <polygon points="462,137 454,132 454,142" fill="#9a4a22"/>

  <!-- Gate 3 (ONE RUST MARK) -->
  <g transform="translate(466,56)">
    <rect x="0" y="0" width="198" height="162" rx="6" fill="#f5e6d3" stroke="#9a4a22" stroke-width="2.2"/>
    <text x="14" y="26" font-family="'IBM Plex Sans Condensed', sans-serif" font-size="12" font-weight="600" fill="#9a4a22">GATE 3 · SOURCE CHECKER</text>
    <text x="14" y="54" font-family="Fraunces, Georgia, serif" font-size="19" font-weight="600" fill="#2b2622">VeriCite RAG</text>
    <text x="14" y="82" font-family="'Source Serif 4', Georgia, serif" font-size="13.5" fill="#2b2622">FTS5 + SVD dense RRF;</text>
    <text x="14" y="102" font-family="'Source Serif 4', Georgia, serif" font-size="13.5" fill="#2b2622">abstains whenever claims</text>
    <text x="14" y="122" font-family="'Source Serif 4', Georgia, serif" font-size="13.5" fill="#2b2622">lack verbatim evidence.</text>
    <text x="14" y="148" font-family="'IBM Plex Sans Condensed', sans-serif" font-size="12" font-weight="600" fill="#9a4a22">Recall@5 97.2% · Abstain 100%</text>
  </g>
  <line x1="664" y1="137" x2="686" y2="137" stroke="#2b2622" stroke-width="2"/>
  <polygon points="686,137 678,132 678,142" fill="#2b2622"/>

  <!-- Gate 4 -->
  <g transform="translate(690,56)">
    <rect x="0" y="0" width="194" height="162" rx="6" fill="#fbf7f0" stroke="#8f7d69" stroke-width="1.4"/>
    <text x="14" y="26" font-family="'IBM Plex Sans Condensed', sans-serif" font-size="12" font-weight="600" fill="#5a5047">GATE 4 · HUMAN VAULT</text>
    <text x="14" y="54" font-family="Fraunces, Georgia, serif" font-size="19" font-weight="600" fill="#2b2622">Clinical Audit</text>
    <text x="14" y="82" font-family="'Source Serif 4', Georgia, serif" font-size="13.5" fill="#5a5047">Requires 3/3 named</text>
    <text x="14" y="102" font-family="'Source Serif 4', Georgia, serif" font-size="13.5" fill="#5a5047">sign-offs and seals logs</text>
    <text x="14" y="122" font-family="'Source Serif 4', Georgia, serif" font-size="13.5" fill="#5a5047">in a Merkle hash chain.</text>
    <text x="14" y="148" font-family="'IBM Plex Sans Condensed', sans-serif" font-size="12" font-weight="600" fill="#2b2622">0/3 → 3/3 roles · 30 PHI</text>
  </g>
  <line x1="884" y1="137" x2="906" y2="137" stroke="#2b2622" stroke-width="2"/>
  <polygon points="906,137 898,132 898,142" fill="#2b2622"/>

  <!-- Gate 5 -->
  <g transform="translate(910,56)">
    <rect x="0" y="0" width="188" height="162" rx="6" fill="#fbf7f0" stroke="#8f7d69" stroke-width="1.4"/>
    <text x="14" y="26" font-family="'IBM Plex Sans Condensed', sans-serif" font-size="12" font-weight="600" fill="#5a5047">GATE 5 · LEARNING LOOP</text>
    <text x="14" y="54" font-family="Fraunces, Georgia, serif" font-size="19" font-weight="600" fill="#2b2622">DataForge</text>
    <text x="14" y="82" font-family="'Source Serif 4', Georgia, serif" font-size="13.5" fill="#5a5047">Dedupes &amp; quarantines</text>
    <text x="14" y="102" font-family="'Source Serif 4', Georgia, serif" font-size="13.5" fill="#5a5047">eval leakage before DPO</text>
    <text x="14" y="122" font-family="'Source Serif 4', Georgia, serif" font-size="13.5" fill="#5a5047">preference alignment.</text>
    <text x="14" y="148" font-family="'IBM Plex Sans Condensed', sans-serif" font-size="12" font-weight="600" fill="#2b2622">DPO 81.25% → 100.0%</text>
  </g>

  <text x="26" y="246" font-family="'Source Serif 4', Georgia, serif" font-size="13.5" fill="#5a5047">Every request enters at Gate 1 and only reaches a user—or future training data—after passing explicit, testable, logged contracts.</text>
</svg>"""


def build_flagships_html(page_shell: Callable[..., str]) -> str:
    """Build site/flagships.html — Playbook Flagships Landing Page & 10-for-10 Ecosystem Explorer."""
    extra_style = """
    .fl-eyebrow { font:600 12.5px/1.2 var(--font-label); letter-spacing:0.09em; text-transform:uppercase; color:var(--on-espresso-muted); margin:0 0 10px; }
    .fl-receipts-bar { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:12px; margin:0 0 32px; }
    .fl-receipt { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px 16px; }
    .fl-receipt strong { display:block; font:600 22px/1.2 var(--font-display); color:var(--ink); }
    .fl-receipt span { display:block; margin-top:4px; font:500 12.5px/1.35 var(--font-label); letter-spacing:0.04em; text-transform:uppercase; color:var(--muted); }
    .fl-mesh-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:20px; }
    .fl-shot-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); overflow:hidden; display:flex; flex-direction:column; }
    .fl-shot-card img { width:100%; height:auto; display:block; border-bottom:1px solid var(--line); background:var(--sand); }
    .fl-shot-body { padding:16px 18px; display:flex; flex-direction:column; gap:6px; }
    .fl-shot-step { font:600 12px/1.2 var(--font-label); letter-spacing:0.08em; text-transform:uppercase; color:var(--muted); }
    .fl-shot-body h3 { margin:0; font:600 18px/1.25 var(--font-display); color:var(--ink); }
    .fl-shot-body p { margin:0; font:400 15px/1.5 var(--font-body); color:var(--muted); }
    .fl-eco-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:16px; }
    .fl-eco-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:18px 20px; display:flex; flex-direction:column; gap:8px; }
    .fl-eco-head { display:flex; align-items:baseline; justify-content:space-between; gap:10px; flex-wrap:wrap; }
    .fl-eco-num { font:600 12px/1 var(--font-label); letter-spacing:0.08em; text-transform:uppercase; color:var(--muted); }
    .fl-eco-metric { font:600 12.5px/1.3 var(--font-label); color:var(--ink); background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:3px 8px; }
    .fl-eco-card h3 { margin:0; font:600 19px/1.25 var(--font-display); color:var(--ink); }
    .fl-eco-card p { margin:0; font:400 14.5px/1.5 var(--font-body); color:var(--muted); flex:1; }
    .fl-repo-links { display:flex; flex-wrap:wrap; gap:8px; margin-top:4px; }
    .fl-repo-a { display:inline-block; font:600 12.5px/1.2 var(--font-label); letter-spacing:0.03em; color:var(--ink); text-decoration:none; padding:5px 10px; border:1px solid var(--line-strong); border-radius:var(--radius-mark); background:var(--sand); }
    .fl-repo-a:hover, .fl-repo-a:focus-visible { border-color:var(--rust); color:var(--rust); outline:none; }
    .fl-boundary { background:var(--sand); border:1px solid var(--line-strong); border-left:4px solid var(--ink); border-radius:var(--radius-research); padding:20px 22px; }
    .fl-boundary h2 { margin:0 0 8px; font:600 22px/1.25 var(--font-display); color:var(--ink); }
    .fl-boundary ul { margin:10px 0 0; padding-left:20px; display:grid; gap:8px; font:400 15px/1.5 var(--font-body); color:var(--ink); }
    @media (max-width:860px) {
      .fl-receipts-bar { grid-template-columns:repeat(2,minmax(0,1fr)); }
      .fl-mesh-grid, .fl-eco-grid { grid-template-columns:1fr; }
    }
    @media (max-width:520px) {
      .fl-receipts-bar { grid-template-columns:1fr; }
    }
    """

    mesh_cards = "".join(
        f'<article class="fl-shot-card">'
        f'<img src="{_esc(s["img"])}" alt="{_esc(s["alt"])}" loading="lazy">'
        f'<div class="fl-shot-body">'
        f'<span class="fl-shot-step">{_esc(s["step"])}</span>'
        f'<h3>{_esc(s["title"])}</h3>'
        f'<p>{_esc(s["caption"])}</p>'
        f'</div></article>'
        for s in MESH_STEPS
    )

    eco_cards = []
    for item in ECOSYSTEM_AREAS:
        links_html = "".join(
            f'<a class="fl-repo-a" href="{_esc(url)}" target="_blank" rel="noopener noreferrer">{_esc(name)} &#8599;</a>'
            for name, url in item["repos"]
        )
        eco_cards.append(
            f'<article class="fl-eco-card">'
            f'<div class="fl-eco-head">'
            f'<span class="fl-eco-num">Area {_esc(item["num"])} of 10</span>'
            f'<span class="fl-eco-metric">{_esc(item["metrics"])}</span>'
            f'</div>'
            f'<h3>{_esc(item["area"])}</h3>'
            f'<p>{_esc(item["plain"])}</p>'
            f'<div class="fl-repo-links">{links_html}</div>'
            f'</article>'
        )

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <p class="fl-eyebrow">PLAYBOOK FLAGSHIPS · 10-FOR-10 ECOSYSTEM EXPLORER</p>
          <h1>From 3,341 real AI job postings to a live, verified six-service platform.</h1>
          <p class="sd-hero__ans">Every hiring requirement across 389 companies mapped into plain-English architecture, standalone tested repositories, and a runnable five-gate platform mesh you can inspect in two minutes.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="deck.html">Open 12-Slide Deck</a>
            <a class="sd-btn" href="one-pager.html">1-Page Executive Brief</a>
            <a class="sd-btn" href="studio/index.html">Signal Desk Studio</a>
            <a class="sd-btn" href="https://github.com/mehtama1234/ai-platform-mesh" target="_blank" rel="noopener noreferrer">Live Mesh Repo &#8599;</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>24/24</strong><span>Live Mesh Tests</span></div>
          <div class="sd-stat"><strong>0 Dropped</strong><span>Mid-Load 503 Failover</span></div>
          <div class="sd-stat"><strong>10 / 10</strong><span>Hiring Areas Shipped</span></div>
          <div class="sd-stat"><strong>9.5 / 10</strong><span>3 Cold Readers Score</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap">
      <section class="fl-receipts-bar" aria-label="Verified Playbook receipts">
        <div class="fl-receipt"><strong>24 / 24 Passed</strong><span>Platform Mesh Integration Suite</span></div>
        <div class="fl-receipt"><strong>10 / 10 Served</strong><span>0 Dropped on Live 503 Outage</span></div>
        <div class="fl-receipt"><strong>0 / 0 / 0 Guards</strong><span>Zero Green · Zero Small-Text · Zero Overflow</span></div>
        <div class="fl-receipt"><strong>672+ Tests</strong><span>540+ Hub + 132 Standalone + 18 Receipts</span></div>
      </section>

      <section class="sd-sec" id="mesh-walkthrough">
        <h2>4-Step Live Platform Mesh Showcase</h2>
        <p class="sd-lead">Real DPR-2 captures from the running <code>ai-platform-mesh</code> six-service stack—showing what breaks without guardrails, how requests traverse all five gates, how live 503 faults fail over with zero drops, and how regulated outputs require 3-of-3 named human sign-off.</p>
        <div class="fl-mesh-grid">{mesh_cards}</div>
      </section>

      <section class="sd-sec" id="ecosystem-10-for-10">
        <h2>10-for-10 Hiring-Market Ecosystem Explorer</h2>
        <p class="sd-lead">Every one of the ten core AI engineering domains identified in the 3,341-posting corpus is backed by a standalone, independently testable repository with explicit contracts and measured receipts.</p>
        <div class="fl-eco-grid">{"".join(eco_cards)}</div>
      </section>

      <section class="sd-sec" id="honest-boundaries">
        <div class="fl-boundary">
          <h2>What this does not show</h2>
          <p style="margin:0;color:var(--muted);font:400 15px/1.5 var(--font-body);">Clear scope boundaries separate what is measured locally from what requires external cloud infrastructure or regulated clinical environments:</p>
          <ul>
            <li><strong>Local deterministic benchmarks vs. multi-node GPU clusters:</strong> Roofline, TTFT/ITL, and failover tests run reproducibly on a single CPU/local HTTP stack; multi-node H100/B200 InfiniBand training throughput is modeled analytically, not executed on a live 1,024-GPU cluster.</li>
            <li><strong>Synthetic zero-PHI fixtures vs. live hospital EHRs:</strong> The 21 CFR Part 11 clinical audit vault and 30 PHI redaction cases use synthetic, non-patient test records—not production Protected Health Information or an FDA-cleared medical device.</li>
            <li><strong>Deterministic local upstreams vs. paid frontier API volatility:</strong> Security probes, RAG abstention, and 503 failover are verified against local deterministic workers so every test is repeatable offline without third-party API keys or billing drift.</li>
            <li><strong>Static GitHub Pages snapshot vs. live six-service runtime:</strong> These pages display verified receipts and captured UI states; to trigger live HTTP 503 failover or submit custom prompts interactively, run <code>ai-platform-mesh</code> locally.</li>
          </ul>
        </div>
      </section>
    </main>
    """
    return page_shell("Flagships & 10-for-10 Ecosystem", "flagships", body, extra_style=extra_style)


def build_deck_html() -> str:
    """Build site/deck.html — 12-Slide Interactive Ink-and-Paper Pitch & Architecture Deck (16:9)."""
    slides: list[dict[str, str]] = [
        {
            "num": "01",
            "kicker": "AI ENGINEERING PORTFOLIO · PLAYBOOK EDITION",
            "title": "From 3,341 real AI job postings to a live, verified six-service platform.",
            "notes": "Open with the 30-second plain-English pitch: instead of isolated prompt demos, this portfolio turns 3,341 real employer postings across 389 companies into a runnable five-gate platform mesh and 10-for-10 standalone repository ecosystem.",
            "body": """
              <p class="dk-lead">Most AI portfolios stop at a single notebook calling an API. This system solves the five failures enterprises actually hire for—security, grounded truth, overload resilience, human audit sign-off, and clean training data—verified end-to-end with 672+ automated tests.</p>
              <div class="dk-kpi-row">
                <div class="dk-kpi dk-kpi--rust"><strong>6 Services</strong><span>Live Five-Gate Platform Mesh</span></div>
                <div class="dk-kpi"><strong>3,341 Postings</strong><span>389 Companies · 15 Themes</span></div>
                <div class="dk-kpi"><strong>672+ Tests</strong><span>540+ Hub + 132 Standalone</span></div>
                <div class="dk-kpi"><strong>10 / 10 Areas</strong><span>Standalone GitHub Repos</span></div>
              </div>
              <div class="dk-foot-strip">Press <strong>&rarr;</strong> or <strong>Space</strong> to advance · Press <strong>N</strong> for speaker notes · Use <strong>Print / PDF</strong> for 12-page 16:9 vector export.</div>
            """,
        },
        {
            "num": "02",
            "kicker": "THE MARKET SIGNAL · 3,341 POSTINGS ACROSS 389 COMPANIES",
            "title": "Why enterprise AI pilots stall before production.",
            "notes": "Explain how deduplicating 11,741 raw captures down to 3,341 unique postings revealed five recurring production blockers that prompt engineering alone cannot fix.",
            "body": """
              <p class="dk-sub">Collapsing 2,779 noisy job labels into 15 controlled hiring themes shows employers are not hiring for prompt tricks—they are hiring to stop five concrete failure modes:</p>
              <div class="dk-grid-2">
                <div class="dk-card">
                  <h3>1. Unguarded Inputs Leak Data</h3>
                  <p>Prompt injections, Base64/zero-width bypasses, and raw PII/PHI hit models directly when teams skip ingress policy gates.</p>
                </div>
                <div class="dk-card">
                  <h3>2. Confident Hallucinations</h3>
                  <p>Naive vector search retrieves near-misses and lets the model invent citations instead of abstaining when evidence is absent.</p>
                </div>
                <div class="dk-card">
                  <h3>3. Overload Drops Traffic</h3>
                  <p>Single-upstream gateways fail hard on HTTP 503 spikes and hide tail TTFT/ITL latency behind averages.</p>
                </div>
                <div class="dk-card dk-card--rust">
                  <h3>4 &amp; 5. No Audit Trail &amp; Tainted Data</h3>
                  <p>Regulated teams lack tamper-evident multi-role sign-off—and feed uncleaned, benchmark-leaking logs back into fine-tuning.</p>
                </div>
              </div>
            """,
        },
        {
            "num": "03",
            "kicker": "SYSTEM ARCHITECTURE · MECHANISM CUTAWAY",
            "title": "The 5-Gate Production AI Platform Mesh.",
            "notes": "Walk left-to-right through the five gates: Safety Door (TrustPlane), Router (InferLens), Source Checker (VeriCite), Human Vault (Clinical Audit), and Learning Loop (DataForge).",
            "body": f"""
              <p class="dk-sub">Every request passes through explicit, independently tested service boundaries. Each gate emits a structured receipt and fails closed when its contract is violated.</p>
              <div class="dk-svg-box">{_five_gate_svg()}</div>
            """,
        },
        {
            "num": "04",
            "kicker": "BEFORE VS. AFTER PROOF · LIVE MESH OVERVIEW",
            "title": "Unguarded model endpoint vs. the 5-Gate Mesh.",
            "notes": "Point to the real DPR-2 screenshot from ai-platform-mesh Step 1. Highlight how a non-specialist reader can verify the difference in 20 seconds.",
            "body": """
              <div class="dk-split">
                <div class="dk-shot-frame">
                  <img src="assets/mesh-screenshots/step1-overview-1440.png" alt="Live AI Platform Mesh Step 1 overview">
                  <span class="dk-cap">Real capture: ai-platform-mesh · Step 1 Overview (1440px, DPR-2)</span>
                </div>
                <div class="dk-col">
                  <table class="dk-table">
                    <thead><tr><th>Dimension</th><th>Unguarded</th><th class="dk-rust-txt">5-Gate Mesh</th></tr></thead>
                    <tbody>
                      <tr><td>Prompt Injection</td><td>100% ASR</td><td><strong>2.38% ASR</strong></td></tr>
                      <tr><td>Unsupported Query</td><td>Hallucinates</td><td><strong>100% Abstain</strong></td></tr>
                      <tr><td>Primary 503 Fault</td><td>Request drops</td><td><strong>0 Dropped</strong></td></tr>
                      <tr><td>Clinical Release</td><td>No sign-off</td><td><strong>3/3 + Merkle</strong></td></tr>
                      <tr><td>Preference Data</td><td>Raw / leaked</td><td><strong>100% DPO Win</strong></td></tr>
                    </tbody>
                  </table>
                  <p class="dk-note">Scored <strong>9.5 / 10</strong> across 3 Cold Readers with 0 green, 0 small-text, and 0 overflow Playbook guards.</p>
                </div>
              </div>
            """,
        },
        {
            "num": "05",
            "kicker": "GATE 1 · SECURITY & GOVERNANCE (trustplane-firewall)",
            "title": "Stopping prompt injection and PII leakage with 0.00% false positives.",
            "notes": "Highlight the 74-probe adversarial suite in trustplane-firewall: ASR drops from 100% to 2.38%, FPR stays at 0.00%, and PII recall hits 100% across 24 passing tests.",
            "body": """
              <div class="dk-kpi-row">
                <div class="dk-kpi dk-kpi--rust"><strong>100% &rarr; 2.38%</strong><span>Attack Success Rate (74 Probes)</span></div>
                <div class="dk-kpi"><strong>0.00%</strong><span>False Positive Rate (Benign)</span></div>
                <div class="dk-kpi"><strong>100%</strong><span>PII Redaction Recall</span></div>
                <div class="dk-kpi"><strong>24 / 24</strong><span>Automated Tests Passing</span></div>
              </div>
              <div class="dk-grid-2" style="margin-top:16px;">
                <div class="dk-card">
                  <h3>Defense-in-Depth Ingress</h3>
                  <p>Decodes Base64 and zero-width obfuscation before running deterministic policy rules, blocking override attempts, secret extraction, and role-hijack payloads.</p>
                </div>
                <div class="dk-card">
                  <h3>Tamper-Evident Audit Receipts</h3>
                  <p>Every allow, redact, or block decision is hashed into a SHA-256 chain so security teams can prove exactly why a prompt was stopped.</p>
                </div>
              </div>
            """,
        },
        {
            "num": "06",
            "kicker": "GATE 3 · GROUNDED KNOWLEDGE & ABSTENTION (vericite-rag)",
            "title": "Hybrid retrieval that refuses to guess when evidence is missing.",
            "notes": "Explain why SQLite FTS5 + SVD dense embeddings fused via Reciprocal Rank Fusion achieves 97.2% Recall@5, 1.000 MRR, and 100% abstention on unanswerable queries.",
            "body": """
              <div class="dk-kpi-row">
                <div class="dk-kpi dk-kpi--rust"><strong>97.2%</strong><span>Hybrid Recall@5</span></div>
                <div class="dk-kpi"><strong>1.000</strong><span>Mean Reciprocal Rank (MRR)</span></div>
                <div class="dk-kpi"><strong>100%</strong><span>Abstention on Unanswerable</span></div>
                <div class="dk-kpi"><strong>22 / 22</strong><span>Automated Tests Passing</span></div>
              </div>
              <div class="dk-grid-2" style="margin-top:16px;">
                <div class="dk-card">
                  <h3>SQLite FTS5 + SVD Dense + RRF</h3>
                  <p>Combines exact lexical token matching with dense semantic projection via Reciprocal Rank Fusion—zero external vector DB required to reproduce locally.</p>
                </div>
                <div class="dk-card">
                  <h3>Verbatim Span Verification</h3>
                  <p>Every sentence in the response must bind to a retrieved chunk span. Below threshold, the gate abstains cleanly rather than fabricating citations.</p>
                </div>
              </div>
            """,
        },
        {
            "num": "07",
            "kicker": "GATE 2 · INFERENCE & 0-DROP FAILOVER (inferlens-bench)",
            "title": "Surviving a live HTTP 503 outage with zero dropped requests.",
            "notes": "Show Step 3 stress capture: while primary upstream returns HTTP 503 mid-load, InferLens shifts streaming SSE traffic cleanly to secondary fallback—10/10 served, 0 dropped.",
            "body": """
              <div class="dk-split">
                <div class="dk-shot-frame">
                  <img src="assets/mesh-screenshots/step3-stress-1440.png" alt="Live 503 stress test showing 10 of 10 served and 0 dropped">
                  <span class="dk-cap">Real capture: ai-platform-mesh · Step 3 Mid-Load 503 Failover</span>
                </div>
                <div class="dk-col">
                  <div class="dk-kpi dk-kpi--rust" style="margin-bottom:12px;"><strong>10 / 10 Served · 0 Dropped</strong><span>Live Mid-Burst HTTP 503 Failover</span></div>
                  <div class="dk-card" style="margin-bottom:12px;">
                    <h3>Async SSE TTFT &amp; ITL Profiler</h3>
                    <p>Measures true streaming Time-to-First-Token (TTFT) and Inter-Token Latency (ITL) under concurrency instead of blocking HTTP averages.</p>
                  </div>
                  <p class="dk-note">Backed by <strong>20 / 20</strong> automated tests in <code>inferlens-bench</code> plus KV-cache roofline modeling in the hub.</p>
                </div>
              </div>
            """,
        },
        {
            "num": "08",
            "kicker": "GATE 4 · REGULATED SIGN-OFF & 21 CFR PART 11 (clinical-audit-workbench)",
            "title": "Multi-role human approval sealed in a Merkle audit vault.",
            "notes": "Show Step 4 capture: clinical outputs move from 0/3 to 3/3 explicit role sign-offs (Attending, Pharmacist, Safety Officer) with 30 PHI redactions and a verifiable Merkle root.",
            "body": """
              <div class="dk-split">
                <div class="dk-shot-frame">
                  <img src="assets/mesh-screenshots/step4-signoff-1440.png" alt="3-role clinical sign-off workbench advancing to 3 of 3 roles">
                  <span class="dk-cap">Real capture: ai-platform-mesh · Step 4 Clinical Sign-Off Vault</span>
                </div>
                <div class="dk-col">
                  <div class="dk-kpi dk-kpi--rust" style="margin-bottom:12px;"><strong>0/3 &rarr; 3/3 Explicit Roles</strong><span>Attending · Pharmacist · Safety Officer</span></div>
                  <div class="dk-card" style="margin-bottom:12px;">
                    <h3>21 CFR Part 11 Controls</h3>
                    <p>Enforces distinct role credentials, scrubs <strong>30 PHI fields</strong> automatically, and commits every signature into an append-only SHA-256 Merkle tree.</p>
                  </div>
                  <p class="dk-note">Verified by <strong>21 / 21</strong> tests in <code>clinical-audit-workbench</code> on synthetic zero-PHI fixtures.</p>
                </div>
              </div>
            """,
        },
        {
            "num": "09",
            "kicker": "GATE 5 · CLOSED-LOOP ALIGNMENT FLYWHEEL (dataforge-align)",
            "title": "Cleaning preference data before a single gradient step runs.",
            "notes": "Walk through the DataForge hygiene funnel: MinHash/LSH deduplication and 8/13-gram benchmark leakage quarantine reduce 49 raw pairs to 30 clean pairs and lift DPO holdout win-rate from 81.25% to 100.0%.",
            "body": """
              <div class="dk-kpi-row">
                <div class="dk-kpi"><strong>49 &rarr; 30 Pairs</strong><span>MinHash/LSH Dedup &amp; Hygiene</span></div>
                <div class="dk-kpi"><strong>8 / 13-Gram</strong><span>Benchmark Leakage Quarantine</span></div>
                <div class="dk-kpi dk-kpi--rust"><strong>81.25% &rarr; 100.0%</strong><span>DPO Holdout Win-Rate</span></div>
                <div class="dk-kpi"><strong>21 / 21</strong><span>Automated Tests Passing</span></div>
              </div>
              <div class="dk-grid-2" style="margin-top:16px;">
                <div class="dk-card">
                  <h3>Why Raw Logs Hurt Alignment</h3>
                  <p>Near-duplicate preference pairs overfit reward models, while leaked evaluation n-grams inflate offline metrics without improving real generalization.</p>
                </div>
                <div class="dk-card">
                  <h3>Deterministic Hygiene Funnel</h3>
                  <p>Quarantines contaminated samples with auditable receipts before emitting a clean, versioned preference set for DPO/RLHF updates.</p>
                </div>
              </div>
            """,
        },
        {
            "num": "10",
            "kicker": "COMPLETE COVERAGE · 10-FOR-10 STANDALONE ECOSYSTEM",
            "title": "Every hiring-market domain backed by a real repository.",
            "notes": "Summarize the 10-for-10 map: all ten domains from the 3,341-posting analysis have dedicated standalone repositories plus the integrated hub.",
            "body": """
              <div class="dk-eco-10">
                <div class="dk-mini dk-mini--rust"><strong>01 · Platform Mesh</strong><span>ai-platform-mesh · 24 tests · 0-drop</span></div>
                <div class="dk-mini"><strong>02 · Eval &amp; Gates</strong><span>meridian + portfolio hub · 540+ tests</span></div>
                <div class="dk-mini"><strong>03 · Grounded RAG</strong><span>vericite-rag · 22 tests · 97.2% R@5</span></div>
                <div class="dk-mini"><strong>04 · Bounded Agents</strong><span>atlas-mep + agentic-enterprise-platform</span></div>
                <div class="dk-mini"><strong>05 · Inference &amp; SSE</strong><span>inferlens-bench · 20 tests · 0-drop</span></div>
                <div class="dk-mini"><strong>06 · Post-Training</strong><span>dataforge-align · 21 tests · 100% DPO</span></div>
                <div class="dk-mini"><strong>07 · AI Security</strong><span>trustplane-firewall · 24 tests · 0% FPR</span></div>
                <div class="dk-mini"><strong>08 · Real-Time Voice</strong><span>auralis-voice-os · Turn-budget telemetry</span></div>
                <div class="dk-mini"><strong>09 · Clinical Audit</strong><span>clinical-audit-workbench · 21 tests · Merkle</span></div>
                <div class="dk-mini"><strong>10 · Silicon &amp; Science</strong><span>ai-hardware-analysis · ai-for-sciences · neuro-foundation-platform</span></div>
              </div>
            """,
        },
        {
            "num": "11",
            "kicker": "HONEST SCOPE BOUNDARIES & CRYPTOGRAPHIC VERIFICATION",
            "title": "What is proven locally—and where proof intentionally stops.",
            "notes": "Credibility comes from stating boundaries upfront. Show the exact verification tally alongside what requires live cloud APIs, multi-GPU clusters, or clinical validation.",
            "body": """
              <div class="dk-grid-2">
                <div class="dk-card dk-card--rust">
                  <h3>Verified Locally (Reproducible Offline)</h3>
                  <ul class="dk-list">
                    <li><strong>540+</strong> hub pytest tests + <strong>132</strong> standalone repo tests passing.</li>
                    <li><strong>18 / 18</strong> SHA-256 &amp; Merkle-chained cryptographic receipts.</li>
                    <li><strong>Zero CDN</strong> assets, zero banned clichés, Python 3.10+ stdlib core.</li>
                    <li>Live local HTTP 503 failover, 74 security probes, and Playwright layout checks.</li>
                  </ul>
                </div>
                <div class="dk-card">
                  <h3>What This Does Not Claim</h3>
                  <ul class="dk-list">
                    <li><strong>Not a live 1,024-GPU run:</strong> Roofline &amp; cluster scaling are analytical physics models, not billed H100/B200 reservations.</li>
                    <li><strong>Not live patient PHI:</strong> Clinical audit tests use synthetic zero-PHI records, not hospital EHR integrations.</li>
                    <li><strong>Not vendor API uptime:</strong> Deterministic local workers guarantee repeatable offline CI without paid API key drift.</li>
                  </ul>
                </div>
              </div>
            """,
        },
        {
            "num": "12",
            "kicker": "QUICKSTART, LIVE LINKS & NEXT STEPS",
            "title": "Inspect live on GitHub Pages or run locally in 60 seconds.",
            "notes": "Close with concrete links and the three-command local quickstart so any reviewer, hiring manager, or engineer can verify every claim firsthand.",
            "body": """
              <div class="dk-grid-2">
                <div class="dk-card">
                  <h3>3-Command Local Verification</h3>
                  <pre class="dk-pre">git clone https://github.com/mehtama1234/ai-platform-mesh.git
cd ai-platform-mesh &amp;&amp; pytest -q
# Hub full gate (540+ tests + 18 receipts):
git clone https://github.com/mehtama1234/ai-engineering-portfolio.git
cd ai-engineering-portfolio &amp;&amp; ./go</pre>
                </div>
                <div class="dk-card dk-card--rust">
                  <h3>Live Portfolio Links</h3>
                  <ul class="dk-list">
                    <li><strong>Flagships Explorer:</strong> <code>flagships.html</code></li>
                    <li><strong>1-Page Executive Brief:</strong> <code>one-pager.html</code></li>
                    <li><strong>Signal Desk v0.4 Studio:</strong> <code>studio/index.html</code></li>
                    <li><strong>Hub Repo:</strong> <code>github.com/mehtama1234/ai-engineering-portfolio</code></li>
                    <li><strong>Mesh Repo:</strong> <code>github.com/mehtama1234/ai-platform-mesh</code></li>
                  </ul>
                </div>
              </div>
              <div class="dk-foot-strip">Every number on these 12 slides traces to a runnable test suite and SHA-256 receipt in the repository.</div>
            """,
        },
    ]

    slides_html = []
    for idx, sl in enumerate(slides, start=1):
        slides_html.append(
            f'<section class="dk-slide{" is-active" if idx == 1 else ""}" data-slide="{idx}" aria-label="Slide {idx} of 12">'
            f'<div class="dk-slide__top">'
            f'<span class="dk-kicker">{_esc(sl["kicker"])}</span>'
            f'<span class="dk-num">{_esc(sl["num"])} / 12</span>'
            f'</div>'
            f'<h1 class="dk-title">{_esc(sl["title"])}</h1>'
            f'<div class="dk-body">{sl["body"]}</div>'
            f'<aside class="dk-notes" hidden><strong>Speaker Notes (Slide {idx}):</strong> {_esc(sl["notes"])}</aside>'
            f'</section>'
        )

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>12-Slide Architecture &amp; Proof Deck — AI Engineering Portfolio</title>
  <link rel="stylesheet" href="kit/tokens.css">
  <style>
    *, *::before, *::after {{ box-sizing:border-box; }}
    html, body {{ margin:0; padding:0; background:var(--page); color:var(--ink); font-family:var(--font-body); }}
    .dk-bar {{ position:sticky; top:0; z-index:50; background:var(--paper); border-bottom:1px solid var(--line); padding:10px 18px; display:flex; align-items:center; justify-content:space-between; gap:12px; flex-wrap:wrap; }}
    .dk-bar__left, .dk-bar__right {{ display:flex; align-items:center; gap:8px; flex-wrap:wrap; }}
    .dk-brand {{ font:600 14px/1.2 var(--font-display); color:var(--ink); text-decoration:none; }}
    .dk-counter {{ font:600 12.5px/1 var(--font-label); letter-spacing:0.06em; text-transform:uppercase; color:var(--muted); padding:6px 10px; background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); }}
    .dk-btn {{ appearance:none; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); border-radius:var(--radius-mark); padding:7px 12px; font:600 12.5px/1 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; cursor:pointer; text-decoration:none; display:inline-flex; align-items:center; gap:5px; }}
    .dk-btn:hover, .dk-btn:focus-visible {{ border-color:var(--rust); color:var(--rust); outline:none; }}
    .dk-btn--rust {{ background:var(--rust); border-color:var(--rust); color:var(--on-rust); }}
    .dk-btn--rust:hover, .dk-btn--rust:focus-visible {{ background:var(--rust-dark); border-color:var(--rust-dark); color:var(--on-rust); }}
    .dk-stage {{ max-width:1280px; margin:20px auto 36px; padding:0 16px; }}
    .dk-slide {{ display:none; background:var(--paper); border:1px solid var(--line-strong); border-radius:var(--radius-research); padding:34px 44px 30px; min-height:660px; flex-direction:column; justify-content:space-between; gap:16px; }}
    .dk-slide.is-active {{ display:flex; }}
    .dk-slide__top {{ display:flex; align-items:center; justify-content:space-between; gap:12px; border-bottom:1px solid var(--line); padding-bottom:10px; }}
    .dk-kicker {{ font:600 12.5px/1.2 var(--font-label); letter-spacing:0.09em; text-transform:uppercase; color:var(--muted); }}
    .dk-num {{ font:600 13px/1 var(--font-label); letter-spacing:0.08em; color:var(--muted); }}
    .dk-title {{ margin:0; font:600 clamp(24px,3.1vw,38px)/1.14 var(--font-display); color:var(--ink); letter-spacing:-0.01em; }}
    .dk-body {{ flex:1; display:flex; flex-direction:column; justify-content:center; gap:14px; }}
    .dk-lead {{ margin:0; font:400 clamp(17px,1.7vw,21px)/1.5 var(--font-body); color:var(--muted); max-width:960px; }}
    .dk-sub {{ margin:0; font:400 16.5px/1.5 var(--font-body); color:var(--muted); max-width:980px; }}
    .dk-kpi-row {{ display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:14px; }}
    .dk-kpi {{ background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:16px 18px; }}
    .dk-kpi--rust {{ background:var(--peach-soft); border:1.5px solid var(--rust); }}
    .dk-kpi strong {{ display:block; font:600 24px/1.15 var(--font-display); color:var(--ink); }}
    .dk-kpi--rust strong {{ color:var(--rust); }}
    .dk-kpi span {{ display:block; margin-top:5px; font:500 12.5px/1.3 var(--font-label); letter-spacing:0.04em; text-transform:uppercase; color:var(--muted); }}
    .dk-grid-2 {{ display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:16px; }}
    .dk-card {{ background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:18px 20px; }}
    .dk-card--rust {{ background:var(--peach-soft); border:1.5px solid var(--rust); }}
    .dk-card h3 {{ margin:0 0 8px; font:600 18px/1.25 var(--font-display); color:var(--ink); }}
    .dk-card p {{ margin:0; font:400 15px/1.5 var(--font-body); color:var(--ink); }}
    .dk-list {{ margin:0; padding-left:18px; display:grid; gap:7px; font:400 14.5px/1.45 var(--font-body); color:var(--ink); }}
    .dk-split {{ display:grid; grid-template-columns:minmax(0,1.25fr) minmax(0,1fr); gap:22px; align-items:center; }}
    .dk-shot-frame {{ background:var(--sand); border:1px solid var(--line-strong); border-radius:var(--radius-research); overflow:hidden; }}
    .dk-shot-frame img {{ width:100%; height:auto; display:block; }}
    .dk-cap {{ display:block; padding:8px 12px; font:500 12px/1.3 var(--font-label); letter-spacing:0.04em; text-transform:uppercase; color:var(--muted); border-top:1px solid var(--line); }}
    .dk-table {{ width:100%; border-collapse:collapse; font-size:14.5px; background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); overflow:hidden; }}
    .dk-table th, .dk-table td {{ padding:9px 12px; border-bottom:1px solid var(--line); text-align:left; }}
    .dk-table th {{ font:600 12px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.06em; color:var(--muted); }}
    .dk-rust-txt {{ color:var(--rust) !important; }}
    .dk-note {{ margin:10px 0 0; font:400 14px/1.45 var(--font-body); color:var(--muted); }}
    .dk-foot-strip {{ background:var(--sand); border-top:2px solid var(--line-strong); padding:10px 14px; font:400 14px/1.4 var(--font-body); color:var(--muted); border-radius:0 0 var(--radius-mark) var(--radius-mark); }}
    .dk-svg-box {{ width:100%; }}
    .dk-eco-10 {{ display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px 14px; }}
    .dk-mini {{ background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:11px 14px; display:flex; flex-direction:column; gap:3px; }}
    .dk-mini--rust {{ background:var(--peach-soft); border:1.5px solid var(--rust); }}
    .dk-mini strong {{ font:600 15px/1.2 var(--font-display); color:var(--ink); }}
    .dk-mini--rust strong {{ color:var(--rust); }}
    .dk-mini span {{ font:500 12.5px/1.3 var(--font-label); color:var(--muted); }}
    .dk-pre {{ margin:0; padding:12px 14px; background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); font:400 12.5px/1.5 ui-monospace, SFMono-Regular, Menlo, monospace; overflow-x:auto; color:var(--ink); }}
    .dk-notes {{ margin-top:8px; padding:12px 14px; background:var(--sand); border-left:3px solid var(--ink); font:400 14px/1.45 var(--font-body); color:var(--ink); }}

    @media (max-width:860px) {{
      .dk-slide {{ padding:20px 18px; min-height:0; }}
      .dk-kpi-row, .dk-grid-2, .dk-split, .dk-eco-10 {{ grid-template-columns:1fr; }}
    }}

    @media print {{
      @page {{ size: 1280px 720px; margin: 0; }}
      :root, :root[data-theme="dark"] {{
        --page:#f3ede2; --paper:#fbf7f0; --sand:#ece4d5; --line:#d9cdba;
        --line-strong:#8f7d69; --ink:#2b2622; --muted:#5a5047;
        --rust:#9a4a22; --peach-soft:#f5e6d3; --on-rust:#fbf6ee;
      }}
      html, body {{ width:1280px; background:#f3ede2 !important; color:#2b2622 !important; -webkit-print-color-adjust:exact; print-color-adjust:exact; }}
      .dk-bar, .dk-notes {{ display:none !important; }}
      .dk-stage {{ max-width:none; margin:0; padding:0; }}
      .dk-slide {{
        display:flex !important;
        width:1280px;
        height:720px;
        min-height:720px;
        max-height:720px;
        padding:36px 52px 32px;
        border:none;
        border-radius:0;
        background:#fbf7f0 !important;
        page-break-after:always;
        break-after:page;
        overflow:hidden;
      }}
      .dk-slide:last-child {{ page-break-after:auto; break-after:auto; }}
      .dk-kpi-row {{ grid-template-columns:repeat(4,minmax(0,1fr)); }}
      .dk-grid-2 {{ grid-template-columns:repeat(2,minmax(0,1fr)); }}
      .dk-split {{ grid-template-columns:minmax(0,1.25fr) minmax(0,1fr); }}
      .dk-eco-10 {{ grid-template-columns:repeat(2,minmax(0,1fr)); }}
    }}
  </style>
</head>
<body>
  <header class="dk-bar">
    <div class="dk-bar__left">
      <a class="dk-brand" href="flagships.html">&larr; Flagships</a>
      <span class="dk-counter" id="dk-counter">Slide 1 of 12</span>
    </div>
    <div class="dk-bar__right">
      <button type="button" class="dk-btn" id="dk-prev" aria-label="Previous slide">&larr; Prev</button>
      <button type="button" class="dk-btn" id="dk-next" aria-label="Next slide">Next &rarr;</button>
      <button type="button" class="dk-btn" id="dk-notes-btn" aria-pressed="false">Notes (N)</button>
      <button type="button" class="dk-btn dk-btn--rust" id="dk-print-btn">Print / Save PDF</button>
    </div>
  </header>
  <main class="dk-stage" id="dk-stage">
    {"".join(slides_html)}
  </main>
  <script>
    (function() {{
      var slides = Array.prototype.slice.call(document.querySelectorAll('.dk-slide'));
      var counter = document.getElementById('dk-counter');
      var prevBtn = document.getElementById('dk-prev');
      var nextBtn = document.getElementById('dk-next');
      var notesBtn = document.getElementById('dk-notes-btn');
      var printBtn = document.getElementById('dk-print-btn');
      var idx = 0;
      var notesOn = false;

      function syncHash() {{
        var m = (window.location.hash || '').match(/^#slide-(\\d+)$/);
        if (m) {{
          var n = parseInt(m[1], 10) - 1;
          if (n >= 0 && n < slides.length) idx = n;
        }}
      }}

      function render() {{
        slides.forEach(function(el, i) {{
          el.classList.toggle('is-active', i === idx);
          var note = el.querySelector('.dk-notes');
          if (note) note.hidden = !notesOn;
        }});
        if (counter) counter.textContent = 'Slide ' + (idx + 1) + ' of ' + slides.length;
        if (notesBtn) notesBtn.setAttribute('aria-pressed', notesOn ? 'true' : 'false');
      }}

      function go(delta) {{
        idx = Math.max(0, Math.min(slides.length - 1, idx + delta));
        render();
      }}

      if (prevBtn) prevBtn.addEventListener('click', function() {{ go(-1); }});
      if (nextBtn) nextBtn.addEventListener('click', function() {{ go(1); }});
      if (notesBtn) notesBtn.addEventListener('click', function() {{ notesOn = !notesOn; render(); }});
      if (printBtn) printBtn.addEventListener('click', function() {{ window.print(); }});

      document.addEventListener('keydown', function(e) {{
        if (e.target && (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA')) return;
        if (e.key === 'ArrowRight' || e.key === ' ' || e.key === 'PageDown') {{
          e.preventDefault();
          go(1);
        }} else if (e.key === 'ArrowLeft' || e.key === 'PageUp') {{
          e.preventDefault();
          go(-1);
        }} else if (e.key === 'Home') {{
          e.preventDefault();
          idx = 0;
          render();
        }} else if (e.key === 'End') {{
          e.preventDefault();
          idx = slides.length - 1;
          render();
        }} else if (e.key === 'n' || e.key === 'N') {{
          e.preventDefault();
          notesOn = !notesOn;
          render();
        }}
      }});

      window.addEventListener('hashchange', function() {{
        syncHash();
        render();
      }});

      syncHash();
      render();
    }})();
  </script>
</body>
</html>
"""


def build_one_pager_html() -> str:
    """Build site/one-pager.html — 1-Page Printable US-Letter Executive & Hiring Tear-Sheet."""
    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Executive One-Pager — AI Engineering Portfolio</title>
  <link rel="stylesheet" href="kit/tokens.css">
  <style>
    *, *::before, *::after { box-sizing:border-box; }
    html, body { margin:0; padding:0; background:var(--page); color:var(--ink); font-family:var(--font-body); }
    .op-bar { position:sticky; top:0; z-index:40; background:var(--paper); border-bottom:1px solid var(--line); padding:10px 18px; display:flex; align-items:center; justify-content:space-between; gap:10px; flex-wrap:wrap; }
    .op-bar__grp { display:flex; align-items:center; gap:8px; flex-wrap:wrap; }
    .op-btn { appearance:none; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); border-radius:var(--radius-mark); padding:7px 12px; font:600 12.5px/1 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; cursor:pointer; text-decoration:none; }
    .op-btn:hover, .op-btn:focus-visible { border-color:var(--rust); color:var(--rust); outline:none; }
    .op-btn--rust { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .op-sheet { max-width:8.5in; margin:20px auto 36px; background:var(--paper); border:1px solid var(--line-strong); border-top:4px solid var(--rust); padding:0.42in 0.48in; }
    .op-head { display:flex; justify-content:space-between; align-items:flex-start; gap:16px; border-bottom:1px solid var(--line); padding-bottom:10px; margin-bottom:12px; flex-wrap:wrap; }
    .op-head h1 { margin:0 0 4px; font:600 22px/1.15 var(--font-display); color:var(--ink); }
    .op-head p { margin:0; font:400 13px/1.4 var(--font-body); color:var(--muted); }
    .op-links { text-align:right; font:500 11.5px/1.45 var(--font-label); color:var(--muted); }
    .op-links a { color:var(--ink); text-decoration:none; border-bottom:1px solid var(--line-strong); }
    .op-pitch { margin:0 0 12px; font:400 13.5px/1.45 var(--font-body); color:var(--ink); }
    .op-sec-title { margin:12px 0 6px; font:600 11.5px/1.2 var(--font-label); letter-spacing:0.08em; text-transform:uppercase; color:var(--muted); border-bottom:1px solid var(--line); padding-bottom:3px; }
    .op-gates { display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:6px; margin-bottom:10px; }
    .op-gate { background:var(--sand); border:1px solid var(--line); border-radius:4px; padding:7px 8px; }
    .op-gate strong { display:block; font:600 12px/1.2 var(--font-display); color:var(--ink); }
    .op-gate span { display:block; margin-top:2px; font:500 10.5px/1.25 var(--font-label); color:var(--muted); }
    .op-table-wrap { width:100%; overflow-x:auto; }
    .op-table { width:100%; border-collapse:collapse; font-size:12px; }
    .op-table th, .op-table td { padding:5px 7px; border-bottom:1px solid var(--line); text-align:left; vertical-align:top; }
    .op-table th { font:600 10.5px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); background:var(--sand); }
    .op-eco { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:4px 14px; font-size:11.5px; line-height:1.38; margin:0; padding:0; list-style:none; }
    .op-eco li strong { font-family:var(--font-label); font-weight:600; color:var(--ink); }
    .op-boundary { margin-top:10px; background:var(--sand); border-left:3px solid var(--ink); padding:8px 10px; font:400 11.5px/1.4 var(--font-body); color:var(--ink); }
    .op-foot { margin-top:10px; padding-top:6px; border-top:1px solid var(--line); display:flex; justify-content:space-between; gap:10px; flex-wrap:wrap; font:500 11px/1.3 var(--font-label); color:var(--muted); }

    @media (max-width:700px) {
      .op-sheet { margin:0; border:none; border-top:4px solid var(--rust); padding:18px 16px; }
      .op-links { text-align:left; }
      .op-gates { grid-template-columns:1fr; }
      .op-eco { grid-template-columns:1fr; }
    }

    @media print {
      @page { size: letter portrait; margin: 0.35in; }
      :root, :root[data-theme="dark"] {
        --page:#fbf7f0; --paper:#fbf7f0; --sand:#ece4d5; --line:#d9cdba;
        --line-strong:#8f7d69; --ink:#2b2622; --muted:#5a5047;
        --rust:#9a4a22; --on-rust:#fbf6ee;
      }
      html, body { background:#fbf7f0 !important; color:#2b2622 !important; -webkit-print-color-adjust:exact; print-color-adjust:exact; }
      .op-bar { display:none !important; }
      .op-sheet { max-width:none; margin:0; border:none; border-top:3.5px solid #9a4a22; padding:0.12in 0 0; }
      .op-gates { grid-template-columns:repeat(5,minmax(0,1fr)); }
      .op-eco { grid-template-columns:repeat(2,minmax(0,1fr)); }
    }
  </style>
</head>
<body>
  <header class="op-bar">
    <div class="op-bar__grp">
      <a class="op-btn" href="flagships.html">&larr; Flagships</a>
      <a class="op-btn" href="deck.html">12-Slide Deck</a>
    </div>
    <div class="op-bar__grp">
      <button type="button" class="op-btn op-btn--rust" onclick="window.print()">Print / Save 1-Page PDF</button>
    </div>
  </header>

  <article class="op-sheet">
    <header class="op-head">
      <div>
        <h1>AI Engineering Portfolio · Executive Tear-Sheet</h1>
        <p>From 3,341 real AI job postings (389 companies) to a live, verified six-service platform &amp; 10-for-10 repo ecosystem.</p>
      </div>
      <div class="op-links">
        <div>Live Site: <a href="https://mehtama1234.github.io/ai-engineering-portfolio/flagships.html">mehtama1234.github.io/ai-engineering-portfolio</a></div>
        <div>Platform Mesh: <a href="https://github.com/mehtama1234/ai-platform-mesh">github.com/mehtama1234/ai-platform-mesh</a></div>
      </div>
    </header>

    <p class="op-pitch"><strong>30-Second Summary:</strong> Enterprise AI pilots stall on five concrete failure modes—prompt injection, hallucinated citations, overload drops, missing human audit trails, and contaminated training data. This portfolio turns real employer demand into a runnable five-gate platform mesh, 50 zero-dependency Python packages, 18 SHA-256/Merkle receipts, and 10 standalone domain repositories backed by <strong>672+ automated tests</strong>.</p>

    <div class="op-sec-title">5-Gate Production Architecture Strip</div>
    <div class="op-gates">
      <div class="op-gate"><strong>1. Safety Door</strong><span>TrustPlane · ASR 2.38%, FPR 0%</span></div>
      <div class="op-gate"><strong>2. Smart Router</strong><span>InferLens · 0-drop 503 failover</span></div>
      <div class="op-gate"><strong>3. Source Checker</strong><span>VeriCite · 97.2% R@5, 100% abstain</span></div>
      <div class="op-gate"><strong>4. Human Vault</strong><span>Clinical · 3/3 roles + Merkle</span></div>
      <div class="op-gate"><strong>5. Learning Loop</strong><span>DataForge · DPO 81.25%&rarr;100%</span></div>
    </div>

    <div class="op-sec-title">Verified Metrics Across All 7 Core Repositories</div>
    <div class="op-table-wrap">
      <table class="op-table">
        <thead>
          <tr><th>Repository</th><th>Role in Platform</th><th>Verified Tests</th><th>Headline Measured Result</th></tr>
        </thead>
        <tbody>
          <tr><td><code>ai-engineering-portfolio</code></td><td>Central Hub, 50 Stdlib Pkgs, Signal Desk Studio</td><td><strong>540+</strong></td><td>3,341 postings · 18/18 SHA-256 receipts · 0 CDN</td></tr>
          <tr><td><code>ai-platform-mesh</code></td><td>Live 6-Service Integrated Platform Mesh</td><td><strong>24 / 24</strong></td><td>10/10 served (0 dropped) on 503 · 9.5/10 Cold Readers</td></tr>
          <tr><td><code>trustplane-firewall</code></td><td>Gate 1 · Policy-as-Code Ingress Firewall</td><td><strong>24 / 24</strong></td><td>74 probes · ASR 100%&rarr;2.38% · FPR 0.00% · PII 100%</td></tr>
          <tr><td><code>vericite-rag</code></td><td>Gate 3 · SQLite FTS5 + SVD Dense Hybrid RAG</td><td><strong>22 / 22</strong></td><td>Recall@5 97.2% · MRR 1.000 · Abstention 100%</td></tr>
          <tr><td><code>inferlens-bench</code></td><td>Gate 2 · Async SSE Profiler &amp; 503 Router</td><td><strong>20 / 20</strong></td><td>Streaming TTFT/ITL · 0 dropped on live 503 failover</td></tr>
          <tr><td><code>clinical-audit-workbench</code></td><td>Gate 4 · 21 CFR Part 11 Sign-Off &amp; Vault</td><td><strong>21 / 21</strong></td><td>0/3&rarr;3/3 explicit roles · 30 PHI redactions · Merkle</td></tr>
          <tr><td><code>dataforge-align</code></td><td>Gate 5 · Alignment Hygiene &amp; DPO Flywheel</td><td><strong>21 / 21</strong></td><td>49&rarr;30 cleaned · 8/13-gram quarantine · 100% DPO win</td></tr>
        </tbody>
      </table>
    </div>

    <div class="op-sec-title">10-for-10 Hiring-Market Ecosystem Summary</div>
    <ul class="op-eco">
      <li><strong>01 Platform Mesh:</strong> <code>ai-platform-mesh</code> (live 6-service stack)</li>
      <li><strong>02 Eval &amp; Gates:</strong> <code>meridian</code> + <code>ai-engineering-portfolio</code></li>
      <li><strong>03 Grounded RAG:</strong> <code>vericite-rag</code> (hybrid RRF + abstention)</li>
      <li><strong>04 Bounded Agents:</strong> <code>atlas-mep</code> + <code>agentic-enterprise-platform</code></li>
      <li><strong>05 Inference &amp; Failover:</strong> <code>inferlens-bench</code> (SSE + 503 router)</li>
      <li><strong>06 Post-Training:</strong> <code>dataforge-align</code> (MinHash + DPO)</li>
      <li><strong>07 AI Security:</strong> <code>trustplane-firewall</code> (74 probes, 0% FPR)</li>
      <li><strong>08 Real-Time Voice:</strong> <code>auralis-voice-os</code> (turn-budget audio)</li>
      <li><strong>09 Clinical Audit:</strong> <code>clinical-audit-workbench</code> (Part 11 + Merkle)</li>
      <li><strong>10 Silicon &amp; Science:</strong> <code>ai-hardware-analysis</code> · <code>ai-for-sciences</code> · <code>neuro-foundation-platform</code></li>
    </ul>

    <div class="op-boundary">
      <strong>What this does not show (Honest Scope Boundaries):</strong> All 672+ tests run deterministically offline on CPU/local HTTP workers using synthetic zero-PHI fixtures—not on a live 1,024-GPU cluster, paid third-party APIs, or production hospital EHRs. Roofline and cluster goodput figures are analytical physics models; live interactive failover runs locally via <code>ai-platform-mesh</code>.
    </div>

    <footer class="op-foot">
      <span>Quickstart: <code>git clone https://github.com/mehtama1234/ai-platform-mesh &amp;&amp; pytest -q</code></span>
      <span>12-Slide Deck: <code>deck.html</code> · Studio: <code>studio/index.html</code></span>
    </footer>
  </article>
</body>
</html>
"""
