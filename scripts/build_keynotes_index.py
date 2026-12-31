"""Build zero-CDN, Ink-and-Paper Unified Keynote Series Index at docs/keynotes/index.html."""
from __future__ import annotations

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_HTML = REPO_ROOT / "docs" / "keynotes" / "index.html"


def build_html() -> str:
    return """<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>136-Slide Empirical AI Engineering Keynote Series — Signal Desk Hub</title>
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
    font-family: var(--serif); font-size: 16px; line-height: 1.55;
    -webkit-font-smoothing: antialiased;
  }
  a { color: var(--rust); text-decoration: none; }
  a:hover { opacity: 0.85; }

  .topbar {
    position: sticky; top: 0; z-index: 40;
    min-height: 50px; padding: 8px 22px;
    background: var(--card); border-bottom: 1px solid var(--rule);
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px;
    font-family: var(--sans); font-size: 14px;
  }
  .topbar-left { display: flex; align-items: center; gap: 14px; }
  .brand { font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; font-size: 13px; color: var(--ink); }
  .pill {
    font-family: var(--mono); font-size: 12px; color: var(--muted);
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
  .btn-accent:hover { opacity: 0.92; }

  .wrap { max-width: 1200px; margin: 28px auto 64px; padding: 0 22px; }
  .hero {
    background: var(--card);
    border: 1px solid var(--rule);
    border-top: 3px double var(--ink);
    border-bottom: 3px double var(--ink);
    padding: 32px 38px;
    margin-bottom: 26px;
  }
  .kicker {
    font-family: var(--sans); font-size: 12px; font-weight: 700;
    text-transform: uppercase; letter-spacing: 0.1em; color: var(--rust);
    margin-bottom: 8px;
  }
  h1 {
    font-family: var(--serif); font-size: clamp(28px, 3.4vw, 40px);
    line-height: 1.15; margin: 0 0 10px; letter-spacing: -0.015em;
  }
  h1 em { font-style: italic; font-weight: 400; color: var(--rust); }
  .lead { font-size: 17px; color: var(--muted); margin: 0 0 18px; max-width: 78ch; }

  .kpi-row { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; }
  .kpi {
    background: var(--paper); border: 1px solid var(--rule); border-radius: 4px; padding: 14px 16px;
  }
  .kpi-num { font-family: var(--mono); font-size: 24px; font-weight: 700; color: var(--ink); line-height: 1.1; }
  .kpi-num.accent { color: var(--rust); }
  .kpi-lbl { font-family: var(--sans); font-size: 12px; color: var(--muted); margin-top: 4px; }

  .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
  .card {
    background: var(--card); border: 1px solid var(--rule); border-left: 4px solid var(--rust);
    border-radius: 4px; padding: 22px 24px;
    display: flex; flex-direction: column; justify-content: space-between; gap: 14px;
  }
  .card-meta {
    display: flex; justify-content: space-between; align-items: center; gap: 8px;
    font-family: var(--mono); font-size: 12px; color: var(--muted);
    border-bottom: 1px solid var(--rule); padding-bottom: 8px;
  }
  .card-num { color: var(--rust); font-weight: 700; }
  .card h2 { font-family: var(--serif); font-size: 22px; margin: 6px 0 6px; line-height: 1.22; }
  .card p { margin: 0; font-size: 15px; color: var(--muted); }
  .receipt {
    font-family: var(--mono); font-size: 12px; color: var(--espresso);
    background: var(--paper); border: 1px solid var(--rule); border-radius: 4px;
    padding: 8px 10px;
  }
  .actions { display: flex; flex-wrap: wrap; gap: 8px; }

  .footer-note {
    margin-top: 28px; padding: 18px 22px;
    background: var(--card); border: 1px dashed var(--muted); border-radius: 4px;
    font-family: var(--sans); font-size: 13px; color: var(--muted);
    display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 12px;
  }

  @media (max-width: 860px) {
    .kpi-row, .grid-2 { grid-template-columns: 1fr; }
    .hero { padding: 22px 18px; }
  }
</style>
</head>
<body>

<header class="topbar">
  <div class="topbar-left">
    <a class="brand" href="../index.html">← Portfolio Hub</a>
    <span class="pill">Master Keynote + 10 Deep Dives · 136 Visual Slides</span>
  </div>
  <div class="topbar-right">
    <a class="btn btn-accent" href="taxonomy.html">Interactive Taxonomy (90 Sub-Sub-Trends)</a>
    <a class="btn" href="../tour.html">90-Second Tour</a>
    <a class="btn" href="../career-kit/index.html">17-Track Career Kit</a>
    <button class="btn" id="themeBtn" type="button">Dark Paper</button>
  </div>
</header>

<main class="wrap">
  <section class="hero">
    <div class="kicker">2026 Empirical AI Engineering Keynote Library · Signal Desk Ink &amp; Paper</div>
    <h1>The 2026 State of Production AI — <em>136 Visual Slides</em></h1>
    <p class="lead">
      Start with our 16-slide conference-stage Flagship Master Keynote for executives and hiring leaders, browse our
      Interactive Trend → Sub-Trend → Sub-Sub-Trend Taxonomy (90 topics), or dive deep into any of the 10 companion monographs (.md) and 12-slide visual decks (.html).
    </p>
    <div class="kpi-row">
      <div class="kpi">
        <div class="kpi-num accent">136</div>
        <div class="kpi-lbl">Visual slides (16-slide Master + 10×12 Deep Dives, zero CDNs)</div>
      </div>
      <div class="kpi">
        <div class="kpi-num">23,324</div>
        <div class="kpi-lbl">Live AI postings (1,000/1,000 F1000 verified · 0 opaque sectors)</div>
      </div>
      <div class="kpi">
        <div class="kpi-num">6 Repos</div>
        <div class="kpi-lbl">Audited standalone proof systems backing every claim</div>
      </div>
      <div class="kpi">
        <div class="kpi-num">0 Clichés</div>
        <div class="kpi-lbl">CI-enforced plain-English prose &amp; honest scope limits</div>
      </div>
    </div>
  </section>

  <!-- FEATURED FLAGSHIP MASTER KEYNOTE -->
  <section style="margin-bottom: 24px;" aria-label="Flagship Master Keynote">
    <article class="card" style="border: 3px double var(--rust); background: var(--rust-soft);">
      <div>
        <div class="card-meta"><span class="card-num">START HERE · FLAGSHIP MASTER KEYNOTE (16 SLIDES)</span><span>Executive Stage Deck · Presenter Notes (N)</span></div>
        <h2 style="font-size: 28px;">The 2026 State of Production AI: From Chat Demos to Verified Systems</h2>
        <p style="color: var(--ink);">One unified, jargon-free conference keynote connecting all 6 production pillars and the 2026–2028 frontier horizon — with custom visual diagrams on every slide, live presenter notes, and explicit honest boundaries.</p>
      </div>
      <div class="receipt">Includes: 23,324-Job Reality Check · Iceberg of AI Failure · 6-Layer Verified Stack · 6 Aha Insights · 2026 Battlefield Map · 90-Day Playbook</div>
      <div class="actions">
        <a class="btn btn-accent" href="00_state_of_production_ai_2026_keynote.html">Launch 16-Slide Flagship Master Keynote →</a>
        <a class="btn" href="taxonomy.html">Explore 10 Trends · 30 Sub-Trends · 90 Sub-Sub-Trends →</a>
        <a class="btn" href="00_state_of_production_ai_2026.md">Read Executive Brief (.md)</a>
      </div>
    </article>
  </section>

  <section class="grid-2" aria-label="All 10 Deep-Dive Keynotes">
    <!-- Keynote 1 -->
    <article class="card">
      <div>
        <div class="card-meta"><span class="card-num">KEYNOTE 01 OF 10</span><span>JF04 · Agentic Systems</span></div>
        <h2>AI Agents in Production</h2>
        <p>Why multi-step agents fail in real workflows — and how bounded tool loops, replay diffs, and 24-probe release gates turn fragile prototypes into auditable software.</p>
      </div>
      <div class="receipt">Proof: ai-platform-mesh · PASS_RELEASE 24/24 · p95 41.17 ms · 102 tests</div>
      <div class="actions">
        <a class="btn btn-accent" href="01_ai_agents_in_production_deck.html">Open 12-Slide Deck →</a>
        <a class="btn" href="01_ai_agents_in_production.md">Read Monograph (.md)</a>
      </div>
    </article>

    <!-- Keynote 2 -->
    <article class="card">
      <div>
        <div class="card-meta"><span class="card-num">KEYNOTE 02 OF 10</span><span>JF09 · Security &amp; Safety</span></div>
        <h2>AI Security, Safety &amp; Proof-of-Compliance</h2>
        <p>How prompt injection, indirect data poisoning, and silent PII leaks bypass classic firewalls — and why layered runtime policy engines plus signed audit receipts unblock CISOs.</p>
      </div>
      <div class="receipt">Proof: trustplane-firewall · 41/42 attacks blocked · ATK-DIR-05 honest gap · 64/64 tests</div>
      <div class="actions">
        <a class="btn btn-accent" href="02_ai_security_safety_compliance_deck.html">Open 12-Slide Deck →</a>
        <a class="btn" href="02_ai_security_safety_compliance.md">Read Monograph (.md)</a>
      </div>
    </article>

    <!-- Keynote 3 -->
    <article class="card">
      <div>
        <div class="card-meta"><span class="card-num">KEYNOTE 03 OF 10</span><span>JF05 / JF06 · Inference &amp; FinOps</span></div>
        <h2>Production Inference, Hosting &amp; Multi-Cloud FinOps</h2>
        <p>Why memory bandwidth (not FLOPs) governs LLM latency, how continuous batching and KV-cache reuse cut unit cost, and why hard tenant spend caps prevent runaway bills.</p>
      </div>
      <div class="receipt">Proof: inferlens-bench · 590.8 tok/s · p95 545.11 ms · 10/10 failover · 20 tests</div>
      <div class="actions">
        <a class="btn btn-accent" href="03_inference_hosting_multicloud_finops_deck.html">Open 12-Slide Deck →</a>
        <a class="btn" href="03_inference_hosting_multicloud_finops.md">Read Monograph (.md)</a>
      </div>
    </article>

    <!-- Keynote 4 -->
    <article class="card">
      <div>
        <div class="card-meta"><span class="card-num">KEYNOTE 04 OF 10</span><span>JF03 / JF10 · Grounded RAG &amp; Clinical</span></div>
        <h2>Grounded Search, Citation Verification &amp; Regulated Clinical AI</h2>
        <p>Why naive vector search hallucinates in legal and medical workflows — and how hybrid BM25+dense retrieval, span verification, calibrated abstention, and 21 CFR Part 11 logs fix it.</p>
      </div>
      <div class="receipt">Proof: vericite-rag (Recall@5 0.9722) + clinical-audit-workbench (21 CFR Part 11)</div>
      <div class="actions">
        <a class="btn btn-accent" href="04_grounded_rag_regulated_clinical_ai_deck.html">Open 12-Slide Deck →</a>
        <a class="btn" href="04_grounded_rag_regulated_clinical_ai.md">Read Monograph (.md)</a>
      </div>
    </article>

    <!-- Keynote 5 -->
    <article class="card">
      <div>
        <div class="card-meta"><span class="card-num">KEYNOTE 05 OF 10</span><span>JF02 · Post-Training &amp; Evals</span></div>
        <h2>Post-Training, Evals &amp; Teaching Models to Stay Reliable</h2>
        <p>Why stronger DPO/RL optimization on dirty preference pairs actively degrades accuracy — and how MinHash deduplication, leakage audits, and hash-chained eval gates prevent regressions.</p>
      </div>
      <div class="receipt">Proof: dataforge-align · +18.75 pp at β=0.50 · 6× lower loss (0.0660) · 21/21 tests</div>
      <div class="actions">
        <a class="btn btn-accent" href="05_post_training_evals_reliability_deck.html">Open 12-Slide Deck →</a>
        <a class="btn" href="05_post_training_evals_reliability.md">Read Monograph (.md)</a>
      </div>
    </article>

    <!-- Keynote 6 -->
    <article class="card">
      <div>
        <div class="card-meta"><span class="card-num">KEYNOTE 06 OF 10</span><span>JF08 / JF11 · Physical AI &amp; FDE</span></div>
        <h2>Physical AI &amp; Forward-Deployed Engineering</h2>
        <p>Where AI leaves the browser and collides with metal, glare, 1998 mainframes, and 90-day enterprise buyers — pairing VLA safety envelopes with read-only HITL delivery wedges.</p>
      </div>
      <div class="receipt">Census: 20.0% All-Market (188/938: JF11 #2, JF08 #4) · F1000 #2 ($222.8k) &amp; #3 ($202.3k)</div>
      <div class="actions">
        <a class="btn btn-accent" href="06_physical_ai_forward_deployed_engineering_deck.html">Open 12-Slide Deck →</a>
        <a class="btn" href="06_physical_ai_forward_deployed_engineering.md">Read Monograph (.md)</a>
      </div>
    </article>

    <!-- Keynote 7 -->
    <article class="card">
      <div>
        <div class="card-meta"><span class="card-num">KEYNOTE 07 OF 10 · HORIZON</span><span>2026–2028 Frontier Waves</span></div>
        <h2>The 2026–2028 Frontier Horizon</h2>
        <p>Custom silicon &amp; optical links (~100× memory energy wall), sub-350 ms duplex voice, robotic wet-lab drug discovery (20-yr molecule patents), and 3D world models &amp; Sparse Autoencoder audits.</p>
      </div>
      <div class="receipt">4 Frontier Waves · Anchor Papers (Roofline, Moshi, AlphaFold 3, Genie, Monosemanticity)</div>
      <div class="actions">
        <a class="btn btn-accent" href="07_frontier_horizon_2026_2028_deck.html">Open 12-Slide Deck →</a>
        <a class="btn" href="07_frontier_horizon_2026_2028.md">Read Monograph (.md)</a>
      </div>
    </article>

    <!-- Keynote 8 -->
    <article class="card">
      <div>
        <div class="card-meta"><span class="card-num">KEYNOTE 08 OF 10</span><span>JF04 · Coding Agents &amp; Verification</span></div>
        <h2>Autonomous Coding Agents &amp; AI-Native Software Engineering</h2>
        <p>Why writing code is almost free while verifying minimal, safe Pull Requests is the real bottleneck — covering IDE telemetry, evaluator isolation, and contract-first formal verification.</p>
      </div>
      <div class="receipt">Anchor: SWE-bench · SWE-agent (ACI) · Evaluator Isolation · Cursor, Devin, Poolside</div>
      <div class="actions">
        <a class="btn btn-accent" href="08_coding_agents_ai_software_engineering_deck.html">Open 12-Slide Deck →</a>
        <a class="btn" href="08_coding_agents_ai_software_engineering.md">Read Monograph (.md)</a>
      </div>
    </article>

    <!-- Keynote 9 -->
    <article class="card">
      <div>
        <div class="card-meta"><span class="card-num">KEYNOTE 09 OF 10</span><span>JF06 · GPU Kernels &amp; Mega-Clusters</span></div>
        <h2>GPU Kernels, Compilers &amp; Mega-Cluster Training Infrastructure</h2>
        <p>How lifting MFU from 38% to 50% saves millions per quarter — covering Triton/CuTe SRAM fusion, TorchInductor/CUDA Graphs, 5D parallelism (DP×TP×PP×CP×EP), and Xid/SDC cluster survival.</p>
      </div>
      <div class="receipt">Pay: $170k–$310k+ Base · H100 989 TFLOPS / 3.35 TB/s Roofline · inferlens-bench</div>
      <div class="actions">
        <a class="btn btn-accent" href="09_gpu_kernels_compilers_megaclusters_deck.html">Open 12-Slide Deck →</a>
        <a class="btn" href="09_gpu_kernels_compilers_megaclusters.md">Read Monograph (.md)</a>
      </div>
    </article>

    <!-- Keynote 10 -->
    <article class="card">
      <div>
        <div class="card-meta"><span class="card-num">KEYNOTE 10 OF 10</span><span>JF12 + NE01–NE05 · Executive &amp; Sovereign</span></div>
        <h2>Executive AI Strategy, Product UX, Legal/IP &amp; Sovereign AI</h2>
        <p>Turning $18M pilot sprawl into P&amp;L-backed paved roads — covering CAIO triage, AI-native UX beyond chat boxes, copyright/EU AI Act compliance, FinOps procurement, and air-gapped defense AI.</p>
      </div>
      <div class="receipt">CAIO $280k–$500k+ · AI Product $224.8k · 1,000 F1000 Audited · 5 Non-Eng Tracks</div>
      <div class="actions">
        <a class="btn btn-accent" href="10_executive_strategy_product_legal_sovereign_ai_deck.html">Open 12-Slide Deck →</a>
        <a class="btn" href="10_executive_strategy_product_legal_sovereign_ai.md">Read Monograph (.md)</a>
      </div>
    </article>
  </section>

  <footer class="footer-note">
    <span><strong>Honest Scope Guarantee:</strong> Every keynote includes an explicit "What This Does Not Show" boundary separating local/CI receipts from physical hardware certification or live commercial ARR.</span>
    <a href="../index.html"><strong>Return to Signal Desk Portfolio Hub →</strong></a>
  </footer>
</main>

<script>
(function() {
  const themeBtn = document.getElementById("themeBtn");
  const saved = localStorage.getItem("signal_desk_theme") || "light";
  document.documentElement.setAttribute("data-theme", saved);
  themeBtn.textContent = saved === "dark" ? "Warm Paper" : "Dark Paper";
  themeBtn.addEventListener("click", () => {
    const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("signal_desk_theme", next);
    themeBtn.textContent = next === "dark" ? "Warm Paper" : "Dark Paper";
  });
})();
</script>
</body>
</html>
"""


def main() -> int:
    OUT_HTML.parent.mkdir(parents=True, exist_ok=True)
    html = build_html()
    OUT_HTML.write_text(html, encoding="utf-8", newline="\n")
    print(f"[OK] Wrote {OUT_HTML} ({len(html.encode('utf-8')):,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
