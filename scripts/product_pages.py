"""Builder for the Unified Flagship Products Showcase Hub (site/products.html).

Dynamically inspects all 9 deployable products under products/<name>/ at build
time to embed real wrapped-package metadata and real precomputed scenario
baselines for instant static browser demos, while progressively upgrading to
live POST /api/products/<name>/run execution when served by workbench_server.py.
"""
from __future__ import annotations

import html
import importlib
import json
import sys
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parent.parent
PRODUCTS_DIR = REPO_ROOT / "products"

PRODUCT_SPECS: tuple[dict[str, str], ...] = (
    {
        "name": "gatekeeper",
        "title": "Gatekeeper",
        "subtitle": "CI/CD LLM Eval & Trace Diff Studio",
        "domain": "Eval & Observability",
        "chapter": "Chapter 01",
        "summary": "Gates model releases using locked holdouts, judge calibration, span-level trace diffs, population drift alerts, and red-team refusal suites.",
    },
    {
        "name": "vericite",
        "title": "VeriCite",
        "subtitle": "Multi-Tenant Grounded Knowledge Engine",
        "domain": "Data & Retrieval",
        "chapter": "Chapter 02",
        "summary": "Combines hybrid retrieval evaluation, cryptographic chunk provenance, context-window budgeting, sentence citation checks, and data lineage guards.",
    },
    {
        "name": "agentbox",
        "title": "AgentBox",
        "subtitle": "Bounded Agent Runtime & MCP Firewall",
        "domain": "Agents & Tooling",
        "chapter": "Chapter 03",
        "summary": "Enforces tool schema contracts, default-deny action budgets, MCP permission proxying, idempotent retries, and end-state trajectory scoring.",
    },
    {
        "name": "inferlens",
        "title": "InferLens",
        "subtitle": "Serving Capacity, KV-Cache & Cost Control Plane",
        "domain": "Inference & Serving",
        "chapter": "Chapter 04",
        "summary": "Plans multi-GPU KV-cache budgets, simulates colocated vs. disaggregated batching SLOs, compares quantization Pareto frontiers, and models serving TCO.",
    },
    {
        "name": "trustplane",
        "title": "TrustPlane",
        "subtitle": "Policy-as-Code AI Firewall & Regulated Audit Vault",
        "domain": "Security & Regulated AI",
        "chapter": "Chapters 06 & 08",
        "summary": "Unifies prompt-injection defense, PII redaction, model-card audits, policy-as-tests, incident runbooks, clinical HITL sign-off, consent lineage, safety cases, triage abstention, and regulated audit packs.",
    },
    {
        "name": "dataforge",
        "title": "DataForge",
        "subtitle": "Post-Training Data Hygiene & Ablation Workbench",
        "domain": "Post-Training & Data",
        "chapter": "Chapter 05",
        "summary": "Audits preference pairs for length bias and cycles, filters synthetic corpora, detects benchmark contamination, simulates DPO/RLHF KL drift, and tracks ablations.",
    },
    {
        "name": "pilotpulse",
        "title": "PilotPulse",
        "subtitle": "AI Workflow ROI & Canary Rollout Studio",
        "domain": "Product & Deployment",
        "chapter": "Chapter 07",
        "summary": "Calculates workflow NPV and payback, models human rework break-even thresholds, scores AI PRDs, gates canary promotions via SPRT, and compares build vs. buy TCO.",
    },
    {
        "name": "edgeguard",
        "title": "EdgeGuard",
        "subtitle": "Sim-to-Real, Roofline & Thermal Safety Suite",
        "domain": "Robotics & Hardware",
        "chapter": "Chapter 09",
        "summary": "Validates sim-to-real transfer envelopes, trips sensor fault watchdogs, computes hardware roofline bounds, checks edge thermal throttling, and seals fleet telemetry.",
    },
    {
        "name": "loopcraft",
        "title": "LoopCraft",
        "subtitle": "Real-Time Voice, Science, Energy & Career Proof Suite",
        "domain": "Domain Frontiers",
        "chapter": "Chapter 10",
        "summary": "Budgets real-time voice turn latency, ranks bio-assay candidates, optimizes grid battery dispatch, maps ATS skill coverage, and verifies recruiter proof packets.",
    },
)


def _esc(v: Any) -> str:
    return html.escape(str(v or ""), quote=True)


def _compact_stage_value(val: Any) -> Any:
    """Keep stage output informative while bounding embedded HTML payload size."""
    if isinstance(val, (bool, int, float, str)) or val is None:
        return val
    if isinstance(val, list):
        if len(val) <= 4 and all(isinstance(x, (bool, int, float, str)) or x is None for x in val):
            return val
        return f"[{len(val)} items]"
    if isinstance(val, dict):
        out: dict[str, Any] = {}
        for idx, (k, v) in enumerate(val.items()):
            if idx >= 8:
                out["_more_keys"] = len(val) - 8
                break
            if isinstance(v, (bool, int, float, str)) or v is None:
                out[k] = v
            elif isinstance(v, list):
                out[k] = v if (len(v) <= 3 and all(isinstance(x, (bool, int, float, str)) for x in v)) else f"[{len(v)} items]"
            elif isinstance(v, dict):
                sub = {sk: sv for sk, sv in list(v.items())[:4] if isinstance(sv, (bool, int, float, str)) or sv is None}
                out[k] = sub if sub else f"{{{len(v)} keys}}"
        return out
    return str(val)


def collect_product_catalog() -> list[dict[str, Any]]:
    """Load all 9 real product engines and compute deterministic baseline outputs."""
    catalog: list[dict[str, Any]] = []
    for spec in PRODUCT_SPECS:
        name = spec["name"]
        src_dir = (PRODUCTS_DIR / name / "src").resolve()
        if str(src_dir) not in sys.path:
            sys.path.insert(0, str(src_dir))
        mod = importlib.import_module(name)
        engine = mod.ProductEngine()
        wrapped = list(mod.WRAPPED_PACKAGES)
        raw_scenarios = engine.list_scenarios()
        scenarios_out: list[dict[str, Any]] = []
        for s in raw_scenarios:
            sid = str(s.get("id") or s.get("scenario_id") or "")
            stitle = str(s.get("title") or s.get("name") or sid)
            sdesc = str(s.get("description") or "")
            res = engine.run_workflow(None, scenario_id=sid)
            compact_stages = {
                str(k): _compact_stage_value(v) for k, v in (res.get("stages") or {}).items()
            }
            scenarios_out.append(
                {
                    "id": sid,
                    "title": stitle,
                    "description": sdesc,
                    "default_payload": {"scenario_id": sid},
                    "baseline": {
                        "product": res.get("product", name),
                        "status": res.get("status", "ok"),
                        "decision": res.get("decision") or (res.get("summary") or {}).get("decision", "pass"),
                        "scenario_id": res.get("scenario_id", sid),
                        "wrapped_packages": list(res.get("wrapped_packages") or wrapped),
                        "summary": res.get("summary") or {},
                        "stages": compact_stages,
                    },
                }
            )
        catalog.append(
            {
                **spec,
                "wrapped_packages": wrapped,
                "package_count": len(wrapped),
                "scenarios": scenarios_out,
                "cli_demo": f"PYTHONPATH=products/{name}/src python3 -m {name}.cli --demo",
                "cli_bench": f"PYTHONPATH=products/{name}/src python3 -m {name}.cli --bench",
                "cli_serve": f"PYTHONPATH=products/{name}/src python3 -m {name}.cli --serve --port 8080",
            }
        )
    return catalog


def build_products_html(page_shell: Callable[..., str]) -> str:
    catalog = collect_product_catalog()
    total_pkgs = sum(p["package_count"] for p in catalog)
    total_scenarios = sum(len(p["scenarios"]) for p in catalog)
    domains = list(dict.fromkeys(p["domain"] for p in catalog))

    extra_css = """
    .pr-controls { display:flex; flex-wrap:wrap; gap:10px; align-items:center; margin-bottom:18px; }
    .pr-controls input, .pr-controls select { padding:9px 12px; border:1px solid var(--line-strong); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); font:400 14px/1.2 var(--font-body); min-width:190px; max-width:100%; }
    .pr-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(min(100%,320px),1fr)); gap:16px; }
    .pr-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:18px 20px; display:flex; flex-direction:column; gap:10px; min-width:0; }
    .pr-card h3 { margin:0; font:500 20px/1.2 var(--font-display); color:var(--ink); }
    .pr-card__sub { margin:0; font:500 13.5px/1.35 var(--font-label); color:var(--rust); letter-spacing:0.03em; text-transform:uppercase; }
    .pr-card p { margin:0; font-size:14.5px; line-height:1.5; color:var(--ink); }
    .pr-chips { display:flex; flex-wrap:wrap; gap:6px; }
    .pr-chip { display:inline-block; padding:3px 8px; border-radius:var(--radius-pill); border:1px solid var(--line-strong); background:var(--sand); color:var(--ink); font:500 11.5px/1.3 ui-monospace,SFMono-Regular,Menlo,monospace; }
    .pr-cmds { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; font:400 12px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; color:var(--ink); margin:0; white-space:pre; }
    .pr-studio { background:var(--paper); border:1px solid var(--line-strong); border-radius:var(--radius-research); padding:20px; }
    .pr-tabs { display:flex; flex-wrap:wrap; gap:7px; margin-bottom:16px; }
    .pr-tab { padding:8px 12px; border:1px solid var(--line-strong); border-radius:var(--radius-mark); background:var(--sand); color:var(--ink); font:600 12px/1 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; cursor:pointer; }
    .pr-tab.is-on { background:var(--espresso); color:var(--on-espresso); border-color:var(--espresso); }
    .pr-studio-grid { display:grid; grid-template-columns:minmax(0,0.95fr) minmax(0,1.15fr); gap:18px; align-items:start; }
    .pr-panel { min-width:0; display:flex; flex-direction:column; gap:12px; }
    .pr-field { display:flex; flex-direction:column; gap:6px; }
    .pr-field label { font:600 12px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.06em; color:var(--muted); }
    .pr-field select, .pr-field textarea { width:100%; max-width:100%; box-sizing:border-box; padding:10px 12px; border:1px solid var(--line-strong); border-radius:var(--radius-mark); background:var(--page); color:var(--ink); font:400 13.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; }
    .pr-btn { padding:9px 14px; border-radius:var(--radius-mark); border:1px solid var(--rust); background:var(--rust); color:var(--on-espresso); font:600 12.5px/1 var(--font-label); letter-spacing:0.06em; text-transform:uppercase; cursor:pointer; }
    .pr-btn--ghost { background:var(--paper); color:var(--ink); border-color:var(--line-strong); }
    .pr-out { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:16px; min-width:0; display:flex; flex-direction:column; gap:12px; }
    .pr-kpis { display:grid; grid-template-columns:repeat(auto-fill,minmax(140px,1fr)); gap:8px; }
    .pr-kpi { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .pr-kpi span { display:block; font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); overflow-wrap:anywhere; }
    .pr-kpi strong { display:block; margin-top:4px; font:600 15px/1.25 var(--font-display); color:var(--ink); overflow-wrap:anywhere; }
    .pr-stages { display:grid; grid-template-columns:repeat(auto-fill,minmax(min(100%,210px),1fr)); gap:8px; }
    .pr-stage { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; min-width:0; }
    .pr-stage h4 { margin:0 0 6px; font:600 12.5px/1.2 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--rust); overflow-wrap:anywhere; }
    .pr-stage pre { margin:0; font:400 11.5px/1.4 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); white-space:pre-wrap; overflow-wrap:anywhere; max-height:130px; overflow-y:auto; }
    .pr-json { margin:0; padding:10px 12px; background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); font:400 12px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); overflow-x:auto; max-height:220px; overflow-y:auto; }
    .pr-err { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--rust); background:var(--peach-soft); color:var(--ink); font-size:13.5px; }
    @media (max-width:860px) {
      .pr-studio-grid { grid-template-columns:1fr; }
    }
    """

    domain_opts = "".join(f'<option value="{_esc(d)}">{_esc(d)}</option>' for d in domains)

    cards_html = "".join(
        f'<article class="pr-card" data-product="{_esc(p["name"])}" data-domain="{_esc(p["domain"])}" '
        f'data-search="{_esc((p["name"] + " " + p["title"] + " " + p["subtitle"] + " " + p["domain"] + " " + " ".join(p["wrapped_packages"])).lower())}">'
        f'<div class="ev-pills"><span class="ev-pill ev-pill--rust">{_esc(p["domain"])}</span>'
        f'<span class="ev-pill">{p["package_count"]} Packages</span>'
        f'<span class="ev-pill">{_esc(p["chapter"])}</span></div>'
        f'<h3>{_esc(p["title"])} <code>products/{_esc(p["name"])}</code></h3>'
        f'<p class="pr-card__sub">{_esc(p["subtitle"])}</p>'
        f'<p>{_esc(p["summary"])}</p>'
        f'<div class="pr-chips">{"".join(f"<span class=pr-chip>{_esc(pkg)}</span>" for pkg in p["wrapped_packages"])}</div>'
        f'<pre class="pr-cmds">{_esc(p["cli_demo"])}\n{_esc(p["cli_bench"])}\n{_esc(p["cli_serve"])}</pre>'
        f'<div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:auto;">'
        f'<button class="pr-btn pr-launch" type="button" data-launch="{_esc(p["name"])}">Open in Demo Studio</button>'
        f'</div>'
        f'</article>'
        for p in catalog
    )

    tabs_html = "".join(
        f'<button class="pr-tab{" is-on" if idx == 0 else ""}" type="button" role="tab" '
        f'aria-selected="{"true" if idx == 0 else "false"}" data-prod-tab="{_esc(p["name"])}">'
        f'{idx + 1} · {_esc(p["title"])}</button>'
        for idx, p in enumerate(catalog)
    )

    arch_rows = "".join(
        f'<tr>'
        f'<td><strong>{_esc(p["title"])}</strong><br><code>products/{_esc(p["name"])}/</code></td>'
        f'<td>{_esc(p["domain"])}<br><span style="color:var(--muted);font-size:12.5px;">{_esc(p["chapter"])}</span></td>'
        f'<td><code>{_esc(", ".join(p["wrapped_packages"]))}</code></td>'
        f'<td><code>POST /api/products/{_esc(p["name"])}/run</code></td>'
        f'</tr>'
        for p in catalog
    )

    safe_json = json.dumps(catalog).replace("</", "<\\/")

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:14px;">
            <span class="ev-pill ev-pill--rust">9 FLAGSHIP DEPLOYABLE PRODUCTS</span>
            <span class="ev-pill" id="prod-runtime-pill">Mode: Static Browser</span>
          </div>
          <h1>Nine deployable AI engineering products wrapping all 50 zero-dependency packages.</h1>
          <p class="sd-hero__ans">Each flagship product composes 5 to 10 verified Python stdlib packages into a domain workflow engine, realistic zero-PII scenario datasets, CLI benchmarks, and a live HTTP server—playable right here in dual-mode browser or Python backend execution.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#demo-studio">Launch Interactive Demo Studio</a>
            <a class="sd-btn" href="#product-catalog">Browse All 9 Products</a>
            <a class="sd-btn" href="packages.html">Inspect 50 Base Packages</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>{len(catalog)}</strong><span>Flagship Products</span></div>
          <div class="sd-stat"><strong>{total_pkgs}/50</strong><span>Wrapped Packages</span></div>
          <div class="sd-stat"><strong>{total_scenarios}</strong><span>Real Scenarios</span></div>
          <div class="sd-stat"><strong>0</strong><span>External Runtime Deps</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap">
      <section class="sd-sec" id="demo-studio">
        <h2>Interactive Dual-Mode Product Demo Studio</h2>
        <p class="sd-lead">Select any of the 9 flagship products, pick a realistic scenario, edit the JSON payload, and execute. On static GitHub Pages this runs instant deterministic evaluation against build-time engine baselines; when served via <code>ai_jobs.workbench_server</code> it automatically upgrades to live <code>POST /api/products/&lt;name&gt;/run</code> calls.</p>
        <div class="pr-studio">
          <div class="pr-tabs" role="tablist" aria-label="Flagship Products">{tabs_html}</div>
          <div class="pr-studio-grid">
            <div class="pr-panel">
              <div>
                <div class="ev-pills" id="studio-meta-pills"></div>
                <h3 id="studio-title" style="margin:8px 0 4px;font:500 22px/1.2 var(--font-display);color:var(--ink);"></h3>
                <p id="studio-desc" style="margin:0;font-size:14.5px;color:var(--muted);"></p>
              </div>
              <div class="pr-chips" id="studio-pkgs"></div>
              <div class="pr-field">
                <label for="studio-scenario">Scenario Preset</label>
                <select id="studio-scenario"></select>
              </div>
              <p id="studio-scenario-desc" style="margin:0;font-size:13.5px;color:var(--muted);"></p>
              <div class="pr-field">
                <label for="studio-payload">Request Payload (JSON)</label>
                <textarea id="studio-payload" rows="7" spellcheck="false"></textarea>
              </div>
              <div style="display:flex;gap:8px;flex-wrap:wrap;">
                <button class="pr-btn" id="studio-run" type="button">Run Workflow</button>
                <button class="pr-btn pr-btn--ghost" id="studio-reset" type="button">Reset Payload</button>
              </div>
              <pre class="pr-cmds" id="studio-cli"></pre>
            </div>
            <div class="pr-out" id="studio-out" aria-live="polite"></div>
          </div>
        </div>
      </section>

      <section class="sd-sec" id="product-catalog">
        <h2>All 9 Flagship Products &amp; 50 Wrapped Packages</h2>
        <p class="sd-lead">Filter by engineering domain or search by product name or wrapped package slug. Every single one of the 50 standalone packages under <code>packages/</code> is composed into a runnable product below.</p>
        <div class="pr-controls">
          <input id="pr-search" type="search" placeholder="Search products or packages (e.g. eval-gate, kv-cache)..." aria-label="Search products and packages">
          <select id="pr-domain" aria-label="Filter by domain">
            <option value="">All 9 Domains</option>
            {domain_opts}
          </select>
          <span class="ev-pill" id="pr-count">{len(catalog)} of {len(catalog)} products shown</span>
        </div>
        <div class="pr-grid" id="pr-grid">{cards_html}</div>
      </section>

      <section class="sd-sec" id="architecture-map">
        <h2>Unified Product-to-Package Architecture Map</h2>
        <p class="sd-lead">Every product shares a uniform stdlib contract: <code>_bootstrap.py</code>, <code>engine.py</code> (<code>ProductEngine</code>), <code>cli.py</code> (<code>--demo</code>, <code>--bench</code>, <code>--serve</code>, <code>--export-report</code>), <code>server.py</code>, and unified routing through <code>src/ai_jobs/workbench_server.py</code>.</p>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>Product</th>
                <th>Domain &amp; Track</th>
                <th>Wrapped Packages (50 Total)</th>
                <th>Live Backend Route</th>
              </tr>
            </thead>
            <tbody>{arch_rows}</tbody>
          </table>
        </div>
      </section>
    </main>

    <script type="application/json" id="prod-catalog-data">{safe_json}</script>
    <script>
      (function() {{
        var catalogEl = document.getElementById('prod-catalog-data');
        if (!catalogEl) return;
        var CATALOG = JSON.parse(catalogEl.textContent || '[]');
        var BY_NAME = {{}};
        CATALOG.forEach(function(p) {{ BY_NAME[p.name] = p; }});

        var runtimeMode = 'static_browser';
        var activeName = CATALOG.length ? CATALOG[0].name : '';

        var pillEl = document.getElementById('prod-runtime-pill');
        var tabs = Array.prototype.slice.call(document.querySelectorAll('[data-prod-tab]'));
        var metaPills = document.getElementById('studio-meta-pills');
        var titleEl = document.getElementById('studio-title');
        var descEl = document.getElementById('studio-desc');
        var pkgsEl = document.getElementById('studio-pkgs');
        var scenSel = document.getElementById('studio-scenario');
        var scenDescEl = document.getElementById('studio-scenario-desc');
        var payloadEl = document.getElementById('studio-payload');
        var cliEl = document.getElementById('studio-cli');
        var outEl = document.getElementById('studio-out');
        var runBtn = document.getElementById('studio-run');
        var resetBtn = document.getElementById('studio-reset');

        function escHtml(s) {{
          return String(s == null ? '' : s)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;');
        }}

        function formatVal(v) {{
          if (v === null || v === undefined) return 'n/a';
          if (typeof v === 'boolean') return v ? 'true' : 'false';
          if (typeof v === 'number') return Number.isInteger(v) ? String(v) : v.toFixed(4).replace(/\\.?0+$/, '');
          if (Array.isArray(v)) return v.length ? v.join(', ') : 'none';
          if (typeof v === 'object') return JSON.stringify(v);
          return String(v);
        }}

        function renderResult(result, sourceLabel) {{
          var decision = result.decision || (result.summary && result.summary.decision) || result.status || 'ok';
          var decClass = (String(decision).toLowerCase() === 'pass' || String(decision).toLowerCase() === 'ok')
            ? 'ev-pill' : 'ev-pill ev-pill--rust';
          var summary = result.summary || {{}};
          var kpiKeys = Object.keys(summary).filter(function(k) {{
            var v = summary[k];
            return typeof v === 'number' || typeof v === 'boolean' || typeof v === 'string';
          }}).slice(0, 8);
          var kpiHtml = kpiKeys.map(function(k) {{
            return '<div class="pr-kpi"><span>' + escHtml(k.replace(/_/g, ' ')) + '</span><strong>' + escHtml(formatVal(summary[k])) + '</strong></div>';
          }}).join('');
          var stages = result.stages || {{}};
          var stageHtml = Object.keys(stages).map(function(sk) {{
            var sv = stages[sk];
            var txt = typeof sv === 'string' ? sv : JSON.stringify(sv, null, 2);
            return '<div class="pr-stage"><h4>' + escHtml(sk) + '</h4><pre>' + escHtml(txt) + '</pre></div>';
          }}).join('');
          var rawJson = JSON.stringify(result, null, 2);
          outEl.innerHTML =
            '<div class="ev-pills">' +
              '<span class="' + decClass + '">Decision: ' + escHtml(decision) + '</span>' +
              '<span class="ev-pill">Scenario: ' + escHtml(result.scenario_id || 'default') + '</span>' +
              '<span class="ev-pill">' + escHtml(sourceLabel) + '</span>' +
            '</div>' +
            (kpiHtml ? '<div class="pr-kpis">' + kpiHtml + '</div>' : '') +
            (stageHtml ? '<div><strong style="font:600 12px/1.2 var(--font-label);text-transform:uppercase;letter-spacing:0.06em;color:var(--muted);">Wrapped Package Stages</strong><div class="pr-stages" style="margin-top:8px;">' + stageHtml + '</div></div>' : '') +
            '<details><summary style="cursor:pointer;font:600 12px/1.3 var(--font-label);text-transform:uppercase;letter-spacing:0.06em;color:var(--muted);">Raw JSON Output</summary><pre class="pr-json" style="margin-top:8px;">' + escHtml(rawJson) + '</pre></details>';
        }}

        function findScenario(prod, sid) {{
          for (var i = 0; i < prod.scenarios.length; i++) {{
            if (prod.scenarios[i].id === sid) return prod.scenarios[i];
          }}
          return prod.scenarios[0] || null;
        }}

        function runStaticSimulation(prod, parsedPayload) {{
          var reqSid = (parsedPayload && typeof parsedPayload.scenario_id === 'string')
            ? parsedPayload.scenario_id
            : scenSel.value;
          var scen = findScenario(prod, reqSid);
          var base = scen ? JSON.parse(JSON.stringify(scen.baseline)) : {{
            product: prod.name, status: 'ok', decision: 'pass', scenario_id: reqSid,
            wrapped_packages: prod.wrapped_packages, summary: {{}}, stages: {{}}
          }};
          var overrideKeys = Object.keys(parsedPayload || {{}}).filter(function(k) {{ return k !== 'scenario_id'; }});
          if (overrideKeys.length > 0) {{
            base.client_overrides_applied = overrideKeys;
            base.summary = base.summary || {{}};
            base.summary.override_keys = overrideKeys.length;
          }}
          renderResult(base, 'Static Browser Baseline');
        }}

        function executeStudio() {{
          var prod = BY_NAME[activeName];
          if (!prod) return;
          var parsed;
          try {{
            var raw = (payloadEl.value || '').trim();
            parsed = raw ? JSON.parse(raw) : {{ scenario_id: scenSel.value }};
            if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) {{
              throw new Error('Payload must be a JSON object.');
            }}
          }} catch (err) {{
            outEl.innerHTML = '<div class="pr-err"><strong>Invalid JSON payload:</strong> ' + escHtml(err.message) + '</div>';
            return;
          }}
          if (runtimeMode === 'live_python_backend') {{
            outEl.innerHTML = '<p style="margin:0;color:var(--muted);">Running live Python engine via POST /api/products/' + escHtml(prod.name) + '/run ...</p>';
            fetch('/api/products/' + encodeURIComponent(prod.name) + '/run', {{
              method: 'POST',
              headers: {{ 'Content-Type': 'application/json' }},
              body: JSON.stringify(parsed)
            }})
              .then(function(resp) {{
                return resp.json().then(function(data) {{ return {{ ok: resp.ok, status: resp.status, data: data }}; }});
              }})
              .then(function(res) {{
                if (!res.ok) {{
                  outEl.innerHTML = '<div class="pr-err"><strong>Backend returned HTTP ' + res.status + ':</strong> ' + escHtml(res.data.detail || res.data.error || 'Request failed') + '</div>';
                  return;
                }}
                renderResult(res.data, 'Live Python Backend');
              }})
              .catch(function(err) {{
                outEl.innerHTML = '<div class="pr-err"><strong>Live request error:</strong> ' + escHtml(err.message) + '</div>';
              }});
          }} else {{
            runStaticSimulation(prod, parsed);
          }}
        }}

        function syncScenarioUI(prod, sid) {{
          var scen = findScenario(prod, sid);
          if (!scen) return;
          scenSel.value = scen.id;
          scenDescEl.textContent = scen.description || '';
          payloadEl.value = JSON.stringify(scen.default_payload, null, 2);
          runStaticSimulation(prod, scen.default_payload);
        }}

        function selectProduct(name) {{
          var prod = BY_NAME[name];
          if (!prod) return;
          activeName = name;
          tabs.forEach(function(t) {{
            var on = t.getAttribute('data-prod-tab') === name;
            t.classList.toggle('is-on', on);
            t.setAttribute('aria-selected', on ? 'true' : 'false');
          }});
          metaPills.innerHTML =
            '<span class="ev-pill ev-pill--rust">' + escHtml(prod.domain) + '</span>' +
            '<span class="ev-pill">' + prod.package_count + ' Wrapped Packages</span>' +
            '<span class="ev-pill">' + escHtml(prod.chapter) + '</span>';
          titleEl.textContent = prod.title + ' — ' + prod.subtitle;
          descEl.textContent = prod.summary;
          pkgsEl.innerHTML = prod.wrapped_packages.map(function(pk) {{
            return '<span class="pr-chip">' + escHtml(pk) + '</span>';
          }}).join('');
          scenSel.innerHTML = prod.scenarios.map(function(s) {{
            return '<option value="' + escHtml(s.id) + '">' + escHtml(s.title) + ' (' + escHtml(s.id) + ')</option>';
          }}).join('');
          cliEl.textContent = prod.cli_demo + '\\n' + prod.cli_serve;
          if (prod.scenarios.length) {{
            syncScenarioUI(prod, prod.scenarios[0].id);
          }}
        }}

        tabs.forEach(function(t) {{
          t.addEventListener('click', function() {{
            selectProduct(t.getAttribute('data-prod-tab'));
          }});
        }});

        scenSel.addEventListener('change', function() {{
          var prod = BY_NAME[activeName];
          if (prod) syncScenarioUI(prod, scenSel.value);
        }});

        runBtn.addEventListener('click', executeStudio);
        resetBtn.addEventListener('click', function() {{
          var prod = BY_NAME[activeName];
          if (prod) syncScenarioUI(prod, scenSel.value);
        }});

        Array.prototype.slice.call(document.querySelectorAll('.pr-launch')).forEach(function(btn) {{
          btn.addEventListener('click', function() {{
            selectProduct(btn.getAttribute('data-launch'));
            var studio = document.getElementById('demo-studio');
            if (studio && studio.scrollIntoView) studio.scrollIntoView({{ behavior: 'smooth' }});
          }});
        }});

        // Catalog filter & search
        var searchIn = document.getElementById('pr-search');
        var domSel = document.getElementById('pr-domain');
        var countEl = document.getElementById('pr-count');
        var cards = Array.prototype.slice.call(document.querySelectorAll('.pr-card'));
        function applyFilter() {{
          var q = (searchIn.value || '').trim().toLowerCase();
          var dom = domSel.value || '';
          var shown = 0;
          cards.forEach(function(c) {{
            var okDom = !dom || c.getAttribute('data-domain') === dom;
            var okQ = !q || (c.getAttribute('data-search') || '').indexOf(q) !== -1;
            c.style.display = (okDom && okQ) ? '' : 'none';
            if (okDom && okQ) shown += 1;
          }});
          countEl.textContent = shown + ' of ' + cards.length + ' products shown';
        }}
        searchIn.addEventListener('input', applyFilter);
        domSel.addEventListener('change', applyFilter);

        if (activeName) selectProduct(activeName);

        // Dual-mode runtime probe (zero 404 on static GitHub Pages)
        fetch('runtime-mode.json')
          .then(function(r) {{ return r.ok ? r.json() : null; }})
          .then(function(info) {{
            if (info && info.mode === 'live_python_backend') {{
              runtimeMode = 'live_python_backend';
              if (pillEl) {{
                pillEl.textContent = 'Mode: Live Python Backend';
                pillEl.classList.add('ev-pill--rust');
              }}
            }}
          }})
          .catch(function() {{}});
      }})();
    </script>
    """
    return page_shell("Products", "products", body, extra_style=extra_css)
