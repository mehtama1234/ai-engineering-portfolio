"""Build zero-CDN Interactive Trend -> Sub-Trend -> Sub-Sub-Trend Explorer at docs/keynotes/taxonomy.html."""
from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_HTML = REPO_ROOT / "docs" / "keynotes" / "taxonomy.html"

TAXONOMY = [
    {
        "id": "01",
        "group": "production",
        "trend": "AI Agents in Production",
        "pay_signal": "104 All-Market (#3) · 112 F1000 (#2)",
        "deck": "01_ai_agents_in_production_deck.html",
        "md": "01_ai_agents_in_production.md",
        "companies": "Anthropic, OpenAI, Sierra, LangChain, CrewAI, Temporal",
        "anchors": "ReAct · Toolformer · Model Context Protocol (MCP) · ai-platform-mesh (24/24)",
        "subtrends": [
            {"name": "Bounded Execution & Control Planes", "subsubs": ["Step & token loop budgets", "Durable state-machine checkpoints", "Deterministic retry & fallback routing"]},
            {"name": "Tool & Protocol Standardization", "subsubs": ["Read vs. write tool allowlists", "Schema-validated MCP servers", "Idempotent external API actions"]},
            {"name": "Pre-Release Replay & Release Gates", "subsubs": ["Non-destructive historical trace replay diff", "24-probe automated CI release gates", "Multi-role human promotion sign-off"]},
        ],
    },
    {
        "id": "02",
        "group": "production",
        "trend": "AI Security, Safety & Proof-of-Compliance",
        "pay_signal": "$240,000 Open-Market Median (#1 Pay) · 70 roles (tied #4)",
        "deck": "02_ai_security_safety_compliance_deck.html",
        "md": "02_ai_security_safety_compliance.md",
        "companies": "Lakera, Robust Intelligence, Palo Alto Networks, OneTrust AI Governance",
        "anchors": "OWASP LLM Top 10 · NIST AI RMF 1.0 · trustplane-firewall (41/42 blocked)",
        "subtrends": [
            {"name": "Runtime Prompt-Injection Firewalls", "subsubs": ["Direct jailbreak signature & semantic detection", "Indirect PDF/email/web payload sanitization", "Tool-call privilege boundary enforcement"]},
            {"name": "Privacy & Data-Leakage Prevention", "subsubs": ["Pre-inference PII/PHI entity scrubbing", "Zero-leak memory-only BYOK key handling", "Egress secret & token exfiltration blocks"]},
            {"name": "Cryptographic Audit & Red-Teaming", "subsubs": ["Tamper-evident SHA-256 decision receipts", "Automated adversarial regression suites", "Continuous bypass logging & disclosure"]},
        ],
    },
    {
        "id": "03",
        "group": "production",
        "trend": "Production Inference, Hosting & Multi-Cloud FinOps",
        "pay_signal": "$228,675 F1000 Median (#1 F1000 Pay) · 56 F1000 roles",
        "deck": "03_inference_hosting_multicloud_finops_deck.html",
        "md": "03_inference_hosting_multicloud_finops.md",
        "companies": "vLLM, SGLang, Fireworks AI, Together AI, Baseten, AWS Bedrock",
        "anchors": "PagedAttention · Continuous Batching · Speculative Decoding · inferlens-bench",
        "subtrends": [
            {"name": "Memory-Bandwidth & KV-Cache Serving", "subsubs": ["PagedAttention virtual KV blocks", "Prefix-cache reuse across shared prompts", "FP8/INT8 KV-cache & weight quantization"]},
            {"name": "Tail-Latency SLOs & Failover", "subsubs": ["Separate TTFT vs. ITL p95/p99 budgets", "Disaggregated prefill and decode pools", "EWMA circuit-breaker multi-cloud failover"]},
            {"name": "Unit-Economics FinOps Governance", "subsubs": ["Cost per verified outcome tracking", "Hard per-tenant spend caps (HTTP 429)", "Automated CSV/JSON BU chargeback ledgers"]},
        ],
    },
    {
        "id": "04",
        "group": "production",
        "trend": "Grounded Search, Citation Verification & Regulated Clinical AI",
        "pay_signal": "694 F1000 (#1 Vol, 65.6%) · 427 All-Market (#1 Vol)",
        "deck": "04_grounded_rag_regulated_clinical_ai_deck.html",
        "md": "04_grounded_rag_regulated_clinical_ai.md",
        "companies": "Glean, Hebbia, Harvey, Abridge, Hippocratic AI, Tempus",
        "anchors": "Reciprocal Rank Fusion · HIPAA Safe Harbor · 21 CFR Part 11 · vericite-rag",
        "subtrends": [
            {"name": "Hybrid Retrieval & Reranking", "subsubs": ["BM25 lexical + dense semantic vector fusion", "Reciprocal Rank Fusion (RRF) scoring", "Permission-aware enterprise ACL filtering"]},
            {"name": "Span Verification & Calibrated Abstention", "subsubs": ["Sentence-to-source span alignment checks", "Confidence-thresholded ABSTAIN_ESCALATE", "Zero silent guesses under missing evidence"]},
            {"name": "Regulated Clinical & Legal Audit Trails", "subsubs": ["HIPAA Safe Harbor PHI de-identification", "Durable SQLite human clinician sign-off queues", "21 CFR Part 11 / EU AI Act ZIP audit exports"]},
        ],
    },
    {
        "id": "05",
        "group": "production",
        "trend": "Post-Training, Evals & Teaching Models to Stay Reliable",
        "pay_signal": "$201,751 F1000 Median (Varian $254.8k · Salesforce $260.1k)",
        "deck": "05_post_training_evals_reliability_deck.html",
        "md": "05_post_training_evals_reliability.md",
        "companies": "Scale AI, Surge AI, Mercor, Braintrust, Weights & Biases, Arize",
        "anchors": "DPO · GRPO · MinHash/LSH Deduplication · dataforge-align (+18.75 pp)",
        "subtrends": [
            {"name": "Preference Data Hygiene & Leakage Audits", "subsubs": ["Exact SHA-256 & MinHash/LSH deduplication", "Train/holdout contamination detection", "Label-flip, collision & length-bias filtering"]},
            {"name": "Targeted Post-Training & Alignment", "subsubs": ["LoRA / QLoRA parameter-efficient fine-tuning", "DPO beta-sweep KL divergence control", "GRPO verifiable-reward reinforcement learning"]},
            {"name": "Automated Eval-Driven Development", "subsubs": ["Locked operator-graded golden eval suites", "Hash-chained experiment & model ledgers", "CI regression gates blocking silent drift"]},
        ],
    },
    {
        "id": "06",
        "group": "reality",
        "trend": "Physical AI & Forward-Deployed Engineering",
        "pay_signal": "20.0% All-Market (188/938: JF11 #2, JF08 #4) · F1000 #2 ($222.8k) & #3 ($202.3k)",
        "deck": "06_physical_ai_forward_deployed_engineering_deck.html",
        "md": "06_physical_ai_forward_deployed_engineering.md",
        "companies": "Physical Intelligence, Figure AI, Anduril, Palantir, Sierra, Decagon",
        "anchors": "RT-2 · Diffusion Policy · pi0 · NIST AI RMF · Embedded Mode Pilots",
        "subtrends": [
            {"name": "VLA Policies & Deterministic Safety Envelopes", "subsubs": ["Vision-Language-Action 20–50 Hz control", "External Control Barrier Functions & torque clamps", "Paired-seed .mcap sim-to-real gauntlets"]},
            {"name": "30–90 Day Forward-Deployed Delivery", "subsubs": ["Day-1 live customer-doc workshops (BYOK)", "Read-only HITL wedges bypassing legacy write APIs", "Clearing InfoSec, Legal, Finance & Ops vetoes"]},
            {"name": "Outcome-Based Enterprise Economics", "subsubs": ["Transitioning from seat licenses to outcomes", "Live ERP/CRM/AS400 workflow integration", "Field-to-core product feedback loops"]},
        ],
    },
    {
        "id": "07",
        "group": "reality",
        "trend": "The 2026–2028 Frontier Horizon",
        "pay_signal": "Next 24–36 Month R&D & CapEx Frontier",
        "deck": "07_frontier_horizon_2026_2028_deck.html",
        "md": "07_frontier_horizon_2026_2028.md",
        "companies": "Groq, Cerebras, Ayar Labs, ElevenLabs, Cartesia, LiveKit, Isomorphic, Recursion, World Labs, Goodfire",
        "anchors": "TPU v4 Optics · Moshi Duplex · AlphaFold 3 / Boltz-2 · Genie · Scaling Monosemanticity",
        "subtrends": [
            {"name": "Custom Silicon & Co-Packaged Optics", "subsubs": ["On-chip SRAM vs. HBM ~100x energy wall", "Wafer-scale & RISC-V chiplet architectures", "Photonic laser links replacing 1–2m copper"]},
            {"name": "Sub-350ms Full-Duplex Voice", "subsubs": ["Semantic endpointing & clean WebRTC barge-in", "Sub-100ms State-Space Model (SSM) TTS", "Voice-consent provenance & PCI DTMF masking"]},
            {"name": "Biotech Wet Labs, World Models & Neural MRI", "subsubs": ["Active-learning robotic wet labs & 20-yr molecule patents", "Action-conditioned persistent 3D world physics", "Sparse Autoencoder (SAE) causal feature auditing"]},
        ],
    },
    {
        "id": "08",
        "group": "specialist",
        "trend": "Autonomous Coding Agents & AI-Native Software Engineering",
        "pay_signal": "Fastest-Growing Applied AI Revenue Category",
        "deck": "08_coding_agents_ai_software_engineering_deck.html",
        "md": "08_coding_agents_ai_software_engineering.md",
        "companies": "Cursor (Anysphere), Cognition (Devin), Claude Code, Factory, Poolside",
        "anchors": "SWE-bench · SWE-agent (ACI) · Formal Verification / Verus / Kani",
        "subtrends": [
            {"name": "IDE-Native vs. Async Cloud Engineering", "subsubs": ["Fast-apply diff models & Tab next-edit prediction", "Incremental AST/LSP monorepo symbol graphs", "Cloud-sandboxed ticket-to-PR workers"]},
            {"name": "Evaluator Isolation & Anti-Reward-Hacking", "subsubs": ["Read-only holdout test harnesses", "Detecting weakened assertions & mocked flags", "Minimal-diff discipline to cut review fatigue"]},
            {"name": "Proof-Driven & Contract-First Coding", "subsubs": ["Formal requires/ensures invariants first", "Adversarial mutation checks against specs", "SMT/Verus/Kani machine-checked proofs"]},
        ],
    },
    {
        "id": "09",
        "group": "specialist",
        "trend": "GPU Kernels, Compilers & Mega-Cluster Training Infrastructure",
        "pay_signal": "$170k–$310k+ Base (NVIDIA, Nebius, Fireworks, Together)",
        "deck": "09_gpu_kernels_compilers_megaclusters_deck.html",
        "md": "09_gpu_kernels_compilers_megaclusters.md",
        "companies": "NVIDIA, Nebius, CoreWeave, Crusoe, Modular, Fireworks, Together",
        "anchors": "Roofline Model · FlashAttention-3 · Megatron-LM · DeepSeek-V3 DualPipe",
        "subtrends": [
            {"name": "Custom Kernel Fusion & SRAM Tiling", "subsubs": ["Triton & CUTLASS/CuTe fused operators", "FlashAttention/FlashDecoding on-chip SRAM", "FP8/FP4 GEMMs with ncu/nsys counter profiling"]},
            {"name": "ML Compilers & Graph Capture", "subsubs": ["torch.compile / TorchInductor codegen", "MLIR/LLVM lowering pipelines", "CUDA Graphs killing CPU launch overhead"]},
            {"name": "5D Parallelism & Cluster Goodput", "subsubs": ["DP x TP x PP x CP x MoE Expert Parallelism", "Overlapping NCCL AllToAll behind GEMMs", "Automated Xid eviction, SDC probes & async checkpoints"]},
        ],
    },
    {
        "id": "10",
        "group": "specialist",
        "trend": "Executive AI Strategy, Product UX, Legal/IP & Sovereign AI",
        "pay_signal": "CAIO $280k–$500k+ · AI Product 24 F1000 (2x) & 40 All-Market ($224.8k)",
        "deck": "10_executive_strategy_product_legal_sovereign_ai_deck.html",
        "md": "10_executive_strategy_product_legal_sovereign_ai.md",
        "companies": "Fortune 1000 CAIO Offices, PE Operating Teams, Federal / Defense Agencies",
        "anchors": "OMB M-24-10 / M-25-21 · EU AI Act · ISO/IEC 42001 · 17-Track Career Kit",
        "subtrends": [
            {"name": "CAIO Portfolio Triage & AI-Native UX", "subsubs": ["Killing bottom 70% of fragmented pilots", "Inline diffs, source spans & 1-click sign-off UX", "Hub-and-spoke CoE with named P&L owners"]},
            {"name": "AI Legal, IP & Capacity Procurement", "subsubs": ["Zero-retention DPAs & output IP indemnification", "EU AI Act risk tiers & Board audit vaults", "Multi-provider gateways avoiding vendor lock-in"]},
            {"name": "Workforce Redesign & Sovereign/Defense AI", "subsubs": ["SOP redesign around human verification loops", "Air-gapped self-hosted open weights (GovCloud/IL5)", "Zero-CDN local UIs & cryptographic mission logs"]},
        ],
    },
]


def build_html() -> str:
    data_json = json.dumps(TAXONOMY, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="en" data-theme="light">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>2026 AI Trend → Sub-Trend → Sub-Sub-Trend Taxonomy Explorer</title>
<style>
  :root {{
    --paper: #f3ede2; --card: #fbf7f0; --sand: #ece4d5; --ink: #2b2622;
    --muted: #5a5047; --espresso: #3a2e26; --rule: #d5cbb9; --rust: #9a4a22;
    --rust-soft: rgba(154, 74, 34, 0.10);
    --serif: Georgia, "Times New Roman", serif;
    --sans: "Segoe UI", system-ui, -apple-system, sans-serif;
    --mono: ui-monospace, "Cascadia Code", Consolas, monospace;
  }}
  [data-theme="dark"] {{
    --paper: #1c1815; --card: #26211d; --sand: #322b25; --ink: #f3ede2;
    --muted: #bfb4a4; --espresso: #e6dccb; --rule: #463d35; --rust: #d97848;
    --rust-soft: rgba(217, 120, 72, 0.14);
  }}
  * {{ box-sizing: border-box; }}
  html, body {{ margin: 0; padding: 0; background: var(--paper); color: var(--ink); font-family: var(--serif); font-size: 16px; line-height: 1.5; }}
  a {{ color: var(--rust); text-decoration: none; }}
  a:hover {{ opacity: 0.82; }}
  .topbar {{ position: sticky; top: 0; z-index: 40; min-height: 50px; padding: 8px 22px; background: var(--card); border-bottom: 1px solid var(--rule); display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; font-family: var(--sans); font-size: 14px; }}
  .topbar-left, .topbar-right {{ display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }}
  .brand {{ font-weight: 700; letter-spacing: 0.04em; text-transform: uppercase; font-size: 13px; color: var(--ink); }}
  .pill {{ font-family: var(--mono); font-size: 12px; color: var(--muted); padding: 3px 10px; border: 1px solid var(--rule); border-radius: 999px; background: var(--paper); }}
  .btn {{ min-height: 36px; padding: 0 12px; font-family: var(--sans); font-size: 13px; font-weight: 600; background: var(--paper); color: var(--ink); border: 1px solid var(--rule); border-radius: 4px; cursor: pointer; display: inline-flex; align-items: center; }}
  .btn:hover {{ background: var(--sand); }}
  .btn-accent {{ background: var(--rust); color: #fbf7f0; border-color: var(--rust); }}
  .wrap {{ max-width: 1220px; margin: 26px auto 64px; padding: 0 22px; }}
  .hero {{ background: var(--card); border: 1px solid var(--rule); border-top: 3px double var(--ink); border-bottom: 3px double var(--ink); padding: 28px 34px; margin-bottom: 22px; }}
  .kicker {{ font-family: var(--sans); font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.1em; color: var(--rust); margin-bottom: 6px; }}
  h1 {{ font-family: var(--serif); font-size: clamp(26px, 3.2vw, 38px); margin: 0 0 8px; line-height: 1.15; }}
  h1 em {{ font-style: italic; font-weight: 400; color: var(--rust); }}
  .lead {{ font-size: 16.5px; color: var(--muted); margin: 0 0 16px; max-width: 80ch; }}
  .controls {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }}
  .search-input {{ flex: 1; min-width: 240px; min-height: 40px; padding: 8px 14px; font-family: var(--sans); font-size: 14px; background: var(--paper); color: var(--ink); border: 1px solid var(--rule); border-radius: 4px; }}
  .filter-btn {{ min-height: 38px; padding: 0 12px; font-family: var(--sans); font-size: 13px; font-weight: 600; background: var(--paper); color: var(--muted); border: 1px solid var(--rule); border-radius: 4px; cursor: pointer; }}
  .filter-btn.active {{ background: var(--rust); color: #fbf7f0; border-color: var(--rust); }}
  .count-bar {{ font-family: var(--mono); font-size: 12.5px; color: var(--muted); margin: 14px 0 16px; }}
  .trend-list {{ display: flex; flex-direction: column; gap: 18px; }}
  .trend-card {{ background: var(--card); border: 1px solid var(--rule); border-left: 4px solid var(--rust); border-radius: 4px; padding: 20px 24px; }}
  .trend-head {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: baseline; gap: 10px; border-bottom: 1px solid var(--rule); padding-bottom: 10px; margin-bottom: 14px; }}
  .trend-num {{ font-family: var(--mono); font-size: 12px; font-weight: 700; color: var(--rust); }}
  .trend-title {{ font-family: var(--serif); font-size: 22px; margin: 2px 0 0; }}
  .pay-tag {{ font-family: var(--mono); font-size: 12px; color: var(--espresso); background: var(--paper); border: 1px solid var(--rule); padding: 4px 10px; border-radius: 4px; }}
  .sub-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; margin-bottom: 14px; }}
  .sub-box {{ background: var(--paper); border: 1px solid var(--rule); border-radius: 4px; padding: 12px 14px; }}
  .sub-box h3 {{ font-family: var(--sans); font-size: 13px; font-weight: 700; color: var(--espresso); margin: 0 0 8px; text-transform: uppercase; letter-spacing: 0.04em; }}
  .sub-box ul {{ margin: 0; padding-left: 16px; font-size: 13.5px; color: var(--ink); }}
  .sub-box li {{ margin-bottom: 4px; }}
  .meta-row {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 10px; font-family: var(--sans); font-size: 12.5px; color: var(--muted); padding-top: 10px; border-top: 1px solid var(--rule); }}
  .actions {{ display: flex; gap: 8px; flex-wrap: wrap; }}
  @media (max-width: 860px) {{ .sub-grid {{ grid-template-columns: 1fr; }} }}
</style>
</head>
<body>
<header class="topbar">
  <div class="topbar-left">
    <a class="brand" href="index.html">← 136-Slide Keynote Hub</a>
    <span class="pill">10 Trends · 30 Sub-Trends · 90 Sub-Sub-Trends</span>
  </div>
  <div class="topbar-right">
    <a class="btn btn-accent" href="00_state_of_production_ai_2026_keynote.html">16-Slide Master Keynote →</a>
    <button class="btn" id="themeBtn" type="button">Dark Paper</button>
  </div>
</header>

<main class="wrap">
  <section class="hero">
    <div class="kicker">Complete 2026 AI Engineering &amp; Executive Taxonomy</div>
    <h1>Interactive <em>Trend → Sub-Trend → Sub-Sub-Trend</em> Explorer</h1>
    <p class="lead">Search or filter every major 2026 AI engineering, frontier physics, and executive governance trend — down to all 90 sub-sub-trends — with live hiring signals, competing companies, anchor papers, and 1-click links into every Keynote deck and monograph.</p>
    <div class="controls">
      <input class="search-input" id="searchBox" type="search" placeholder="Search any topic (e.g., FlashAttention, barge-in, EU AI Act, DPO, hERG, Cursor, MinHash)..." />
      <button class="filter-btn active" data-group="all" type="button">All 10 Trends</button>
      <button class="filter-btn" data-group="production" type="button">Production Core (01–05)</button>
      <button class="filter-btn" data-group="reality" type="button">Reality &amp; Frontier (06–07)</button>
      <button class="filter-btn" data-group="specialist" type="button">Coding, Kernels &amp; Exec (08–10)</button>
    </div>
  </section>

  <div class="count-bar" id="countBar">Showing 10 Trends · 30 Sub-Trends · 90 Sub-Sub-Trends</div>
  <section class="trend-list" id="trendList"></section>
</main>

<script>
(function() {{
  const DATA = {data_json};
  const listEl = document.getElementById("trendList");
  const countBar = document.getElementById("countBar");
  const searchBox = document.getElementById("searchBox");
  const filterBtns = Array.from(document.querySelectorAll(".filter-btn"));
  const themeBtn = document.getElementById("themeBtn");
  let activeGroup = "all";

  function render() {{
    const q = searchBox.value.trim().toLowerCase();
    const filtered = DATA.filter(item => {{
      if (activeGroup !== "all" && item.group !== activeGroup) return false;
      if (!q) return true;
      return JSON.stringify(item).toLowerCase().includes(q);
    }});

    const subCount = filtered.reduce((acc, t) => acc + t.subtrends.length, 0);
    const subSubCount = filtered.reduce((acc, t) => acc + t.subtrends.reduce((a, s) => a + s.subsubs.length, 0), 0);
    countBar.textContent = "Showing " + filtered.length + " Trends · " + subCount + " Sub-Trends · " + subSubCount + " Sub-Sub-Trends";

    listEl.innerHTML = filtered.map(t => `
      <article class="trend-card">
        <div class="trend-head">
          <div>
            <div class="trend-num">TREND ${{t.id}} OF 10</div>
            <h2 class="trend-title">${{t.trend}}</h2>
          </div>
          <span class="pay-tag">${{t.pay_signal}}</span>
        </div>
        <div class="sub-grid">
          ${{t.subtrends.map(s => `
            <div class="sub-box">
              <h3>${{s.name}}</h3>
              <ul>${{s.subsubs.map(ss => `<li>${{ss}}</li>`).join("")}}</ul>
            </div>
          `).join("")}}
        </div>
        <div class="meta-row">
          <div><strong>Players:</strong> ${{t.companies}} &nbsp;·&nbsp; <strong>Anchors:</strong> ${{t.anchors}}</div>
          <div class="actions">
            <a class="btn btn-accent" href="${{t.deck}}">Open 12-Slide Deck →</a>
            <a class="btn" href="${{t.md}}">Monograph (.md)</a>
          </div>
        </div>
      </article>
    `).join("");
  }}

  searchBox.addEventListener("input", render);
  filterBtns.forEach(btn => btn.addEventListener("click", () => {{
    activeGroup = btn.dataset.group;
    filterBtns.forEach(b => b.classList.toggle("active", b === btn));
    render();
  }}));

  const saved = localStorage.getItem("signal_desk_theme") || "light";
  document.documentElement.setAttribute("data-theme", saved);
  themeBtn.textContent = saved === "dark" ? "Warm Paper" : "Dark Paper";
  themeBtn.addEventListener("click", () => {{
    const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("signal_desk_theme", next);
    themeBtn.textContent = next === "dark" ? "Warm Paper" : "Dark Paper";
  }});

  render();
}})();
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
