"""HTML generator for site/agent-debugger.html (Multi-Agent DAG Time-Machine & Fork-Replay Studio)."""
from __future__ import annotations

import html
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai_jobs.agent_debugger import (
    HOP_OVERHEAD_MS,
    MODEL_TIER_FACTORS,
    MODEL_TIERS,
    POLICY_MODES,
    POLICY_PROFILES,
    PROMPT_GUARD_PROFILES,
    PROMPT_GUARDS,
    RECEIPT_PATH,
    WORKFLOW_SPECS,
    list_workflows,
    load_or_run_receipt,
)


def _esc(v: Any) -> str:
    return html.escape(str(v or ""), quote=True)


def _load_receipt(receipt: dict[str, Any] | None) -> dict[str, Any]:
    if receipt is not None:
        return receipt
    if RECEIPT_PATH.exists():
        try:
            return json.loads(RECEIPT_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    return load_or_run_receipt()


def _render_initial_dag_svg(workflow: dict[str, Any]) -> str:
    """Render an initial server-side theme-aware inline SVG DAG topology."""
    nodes = workflow["baseline"]["nodes"]
    count = max(1, len(nodes))
    width = 880
    height = 200
    box_w = 176
    box_h = 104
    gap = (width - 40 - count * box_w) / max(1, count - 1) if count > 1 else 0
    y = 48

    parts: list[str] = [
        (f'<svg class="sd-svg" id="ad-dag-svg" viewBox="0 0 {width} {height}" '
        f'role="img" aria-label="Multi-agent DAG execution topology for {_esc(workflow["title"])}">'),
        "<defs>",
        '<marker id="ad-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">',
        '<path d="M 0 1 L 10 5 L 0 9 z" fill="var(--line-strong)"/>',
        "</marker>",
        "</defs>",
        f'<rect x="0" y="0" width="{width}" height="{height}" rx="8" fill="var(--sand)" stroke="var(--line)"/>',
    ]

    xs: list[float] = []
    for idx in range(count):
        x = 20.0 + idx * (box_w + gap) if count > 1 else (width - box_w) / 2.0
        xs.append(x)

    for idx in range(count - 1):
        x1 = xs[idx] + box_w
        x2 = xs[idx + 1] - 4
        cy = y + box_h / 2
        parts.append(
            f'<line x1="{x1:.1f}" y1="{cy:.1f}" x2="{x2:.1f}" y2="{cy:.1f}" '
            f'stroke="var(--line-strong)" stroke-width="2" marker-end="url(#ad-arrow)"/>'
        )

    for idx, node in enumerate(nodes):
        x = xs[idx]
        is_sel = idx == 0
        fill = "var(--peach-soft)" if is_sel else "var(--paper)"
        stroke = "var(--rust)" if is_sel else "var(--line-strong)"
        sw = "2.5" if is_sel else "1.5"
        status = str(node["status"]).upper()
        parts.append(
            f'<g class="ad-svg-node" data-node-idx="{idx}" style="cursor:pointer;">'
            f'<rect x="{x:.1f}" y="{y}" width="{box_w}" height="{box_h}" rx="8" '
            f'fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'
            f'<text x="{x + 12:.1f}" y="{y + 24}" font-family="var(--font-label)" '
            f'font-size="11" font-weight="700" fill="var(--muted)">STEP {idx + 1} · {_esc(status)}</text>'
            f'<text x="{x + 12:.1f}" y="{y + 48}" font-family="var(--font-display)" '
            f'font-size="14" font-weight="600" fill="var(--ink)">{_esc(node["role"])}</text>'
            f'<text x="{x + 12:.1f}" y="{y + 70}" font-family="var(--font-label)" '
            f'font-size="11" fill="var(--muted)">{node["tokens"]} tok · {node["latency_ms"]}ms</text>'
            f'<text x="{x + 12:.1f}" y="{y + 90}" font-family="ui-monospace,monospace" '
            f'font-size="10.5" fill="var(--rust)">#{_esc(str(node["state_hash"])[:10])}</text>'
            "</g>"
        )

    parts.append("</svg>")
    return "".join(parts)


def build_agent_debugger_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the self-contained Multi-Agent DAG Time-Machine & Fork-Replay Studio HTML page."""
    workflows = list_workflows()
    receipt_data = _load_receipt(receipt)

    wf_verified = int(receipt_data.get("workflows_verified", len(workflows)))
    wf_total = int(receipt_data.get("workflows_total", len(workflows)))
    checkpoints_total = int(
        receipt_data.get(
            "checkpoints_total",
            sum(len(w["node_ids"]) for w in workflows),
        )
    )
    receipt_sha = str(receipt_data.get("receipt_sha256", "unverified"))
    upstreams = receipt_data.get(
        "upstreams",
        {
            "primary-llm": {"base_latency_ms": 14.0, "cost_per_1k_tokens": 0.0030},
            "secondary-llm": {"base_latency_ms": 22.0, "cost_per_1k_tokens": 0.0022},
            "fallback-local": {"base_latency_ms": 35.0, "cost_per_1k_tokens": 0.0005},
        },
    )

    spec_meta_by_id = {
        w["workflow_id"]: {
            "nodes": [
                {
                    "node_id": n["node_id"],
                    "role": n["role"],
                    "parents": n["parents"],
                    "base_tokens": n["base_tokens"],
                    "tool": n["tool"],
                    "tool_is_write": n["tool_is_write"],
                    "prompt": n["prompt"],
                    "contains_pii": n["contains_pii"],
                    "contains_indirect_injection": n["contains_indirect_injection"],
                    "citation_sensitive": n["citation_sensitive"],
                    "artifact_key": n["artifact_key"],
                    "artifact_summary": n["artifact_summary"],
                }
                for n in w["nodes"]
            ]
        }
        for w in WORKFLOW_SPECS
    }

    payload_json_safe = json.dumps(
        {
            "workflows": workflows,
            "workflow_specs": spec_meta_by_id,
            "upstreams": upstreams,
            "hop_overhead_ms": HOP_OVERHEAD_MS,
            "policy_modes": list(POLICY_MODES),
            "policy_profiles": POLICY_PROFILES,
            "model_tiers": list(MODEL_TIERS),
            "model_tier_factors": MODEL_TIER_FACTORS,
            "prompt_guards": list(PROMPT_GUARDS),
            "prompt_guard_profiles": PROMPT_GUARD_PROFILES,
        }
    ).replace("</", "<\\/")

    cards_html = "".join(
        f'<button type="button" class="ad-card{" is-active" if idx == 0 else ""}" '
        f'data-wf-idx="{idx}" id="ad-wf-btn-{_esc(wf["workflow_id"])}">'
        f'<div class="ad-card__top">'
        f'<span class="ev-pill ev-pill--rust">{_esc(wf["domain"])}</span>'
        f'<span class="ev-pill">{len(wf["node_ids"])} nodes</span>'
        f"</div>"
        f'<span class="ad-card__title">{_esc(wf["title"])}</span>'
        f'<span class="ad-card__meta">Baseline: {_esc(wf["baseline"]["final_status"].upper())} · '
        f'{wf["baseline"]["total_tokens"]} tok · {wf["baseline"]["total_latency_ms"]}ms</span>'
        f"</button>"
        for idx, wf in enumerate(workflows)
    )

    initial_svg = _render_initial_dag_svg(workflows[0]) if workflows else ""

    extra_style = """
    .sd-btn--rust { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .ad-wrap, .ad-wrap * { box-sizing:border-box; }
    .ad-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .ad-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(220px,1fr)); gap:10px; margin-bottom:18px; }
    .ad-card { text-align:left; background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px 14px; cursor:pointer; display:flex; flex-direction:column; gap:6px; color:var(--ink); width:100%; min-width:0; }
    .ad-card:hover, .ad-card.is-active { border-color:var(--rust); background:var(--sand); }
    .ad-card__top { display:flex; justify-content:space-between; align-items:center; gap:6px; flex-wrap:wrap; }
    .ad-card__title { font:600 14px/1.3 var(--font-display); color:var(--ink); overflow-wrap:anywhere; }
    .ad-card__meta { font-size:12px; color:var(--muted); overflow-wrap:anywhere; }
    .ad-svg-wrap { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:10px; margin:12px 0 16px; overflow:hidden; }
    .ad-legend { display:flex; flex-wrap:wrap; gap:12px; margin-top:8px; font:600 11.5px/1.3 var(--font-label); color:var(--muted); text-transform:uppercase; letter-spacing:0.04em; }
    .ad-legend__item { display:inline-flex; align-items:center; gap:6px; }
    .ad-swatch { width:12px; height:12px; border-radius:3px; border:1.5px solid var(--line-strong); display:inline-block; }
    .ad-swatch--active { background:var(--peach-soft); border-color:var(--rust); }
    .ad-swatch--forked { background:var(--hold-wash); border-color:var(--hold); }
    .ad-swatch--base { background:var(--paper); border-color:var(--line-strong); }
    .ad-split { display:grid; grid-template-columns:minmax(0,1.05fr) minmax(0,0.95fr); gap:16px; align-items:start; }
    .ad-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .ad-panel h3 { margin:0 0 10px; font:600 15px/1.3 var(--font-display); color:var(--ink); }
    .ad-scrubber { display:flex; flex-wrap:wrap; gap:6px; margin-bottom:12px; align-items:center; }
    .ad-step-btn { padding:7px 11px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); font:600 12px/1.1 var(--font-label); letter-spacing:0.03em; cursor:pointer; }
    .ad-step-btn:hover { border-color:var(--rust); }
    .ad-step-btn.is-selected { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .ad-kv-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:8px; margin-bottom:10px; }
    .ad-kv { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:8px 10px; min-width:0; }
    .ad-kv__k { font:600 10.5px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .ad-kv__v { font:600 13.5px/1.3 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:2px; overflow-wrap:anywhere; }
    .ad-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .ad-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .ad-label { font:600 11.5px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .ad-select { width:100%; max-width:100%; min-width:0; padding:8px 10px; border:1px solid var(--control-border); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); font:500 13.5px/1.3 var(--font-body); }
    .ad-actions { display:flex; flex-wrap:wrap; gap:8px; margin-top:12px; align-items:center; }
    .ad-btn { display:inline-block; padding:10px 14px; border-radius:var(--radius-mark); font:600 12px/1.1 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .ad-btn:hover { border-color:var(--rust); }
    .ad-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .ad-btn--primary:hover { opacity:0.92; }
    .ad-pre { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:6px 0 0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    .ad-diff-kpis { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .sd-table-wrap { overflow-x:auto; max-width:100%; border:1px solid var(--line); border-radius:var(--radius-mark); background:var(--paper); }
    .ad-table { width:100%; border-collapse:collapse; font-size:13px; color:var(--ink); min-width:620px; }
    .ad-table th, .ad-table td { padding:9px 10px; border-bottom:1px solid var(--line); text-align:left; vertical-align:top; }
    .ad-table th { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); background:var(--sand); }
    .ad-badge { display:inline-block; padding:2px 7px; border-radius:999px; font:600 10.5px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.04em; border:1px solid var(--line); background:var(--sand); color:var(--ink); }
    .ad-badge--ok { border-color:var(--line-strong); background:var(--peach-soft); color:var(--ink); }
    .ad-badge--degraded { border-color:var(--rust); background:var(--peach-soft); color:var(--ink); }
    .ad-badge--blocked, .ad-badge--skipped { border-color:var(--hold); background:var(--hold-wash); color:var(--hold); }
    .ad-badge--changed { border-color:var(--rust); background:var(--rust); color:var(--on-rust); }
    .ad-output-diffs { display:grid; grid-template-columns:repeat(auto-fill,minmax(280px,1fr)); gap:10px; margin-top:12px; }
    .ad-diff-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; min-width:0; }
    .ad-diff-card.is-changed { border-left:4px solid var(--rust); }
    .ad-diff-card__hdr { display:flex; justify-content:space-between; gap:8px; align-items:center; flex-wrap:wrap; margin-bottom:6px; font:600 13.5px/1.3 var(--font-display); }
    .ad-diff-row { font-size:12.5px; line-height:1.45; margin-top:4px; color:var(--ink); overflow-wrap:anywhere; }
    .ad-diff-row strong { font-family:var(--font-label); text-transform:uppercase; font-size:11px; color:var(--muted); margin-right:4px; }
    @media (max-width:900px) {
      .ad-split { grid-template-columns:1fr; }
      .ad-diff-kpis { grid-template-columns:repeat(2,minmax(0,1fr)); }
    }
    @media (max-width:640px) {
      .ad-controls, .ad-kv-grid, .ad-diff-kpis { grid-template-columns:1fr; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Multi-Agent DAG Debugger</span>
            <span class="ev-pill">{len(workflows)} Workflows · {checkpoints_total} Checkpoints</span>
          </div>
          <h1>Multi-Agent DAG Time-Machine &amp; Fork-Replay Studio</h1>
          <p class="sd-hero__ans">Inspect immutable SHA-256 checkpoints at every agent node, scrub state snapshots with W3C trace IDs, and fork-and-replay from any step under mutated policy mode, model tier, and prompt guard rules.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#agent-debugger-studio">Open Time-Machine</a>
            <a class="sd-btn" href="control-plane.html">Control Plane</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>{wf_verified}/{wf_total} Pass</strong><span>CI Fork-Replay Suite</span></div>
          <div class="sd-stat"><strong id="ad-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{checkpoints_total}</strong><span>Immutable Checkpoints</span></div>
          <div class="sd-stat"><strong>3 Tiers</strong><span>ControlPlane Upstreams</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap ad-wrap" id="agent-debugger-studio">
      <section class="sd-sec">
        <h2>1. Select Multi-Agent DAG Workflow</h2>
        <p class="sd-lead" id="ad-mode-note">Detecting runtime mode...</p>
        <div class="ad-grid" id="ad-wf-list">{cards_html}</div>

        <div class="sd-card">
          <div style="display:flex;justify-content:space-between;align-items:baseline;gap:10px;flex-wrap:wrap;">
            <h3 id="ad-wf-title" style="margin:0;">{_esc(workflows[0]["title"] if workflows else "")}</h3>
            <span class="ev-pill" id="ad-wf-tenant">{_esc(workflows[0]["tenant"] if workflows else "")}</span>
          </div>
          <p id="ad-wf-desc" style="margin:6px 0 0;color:var(--muted);font-size:14px;">{_esc(workflows[0]["description"] if workflows else "")}</p>

          <div class="ad-svg-wrap" id="ad-dag-container">
            {initial_svg}
            <div class="ad-legend">
              <span class="ad-legend__item"><span class="ad-swatch ad-swatch--base"></span>Preserved Checkpoint</span>
              <span class="ad-legend__item"><span class="ad-swatch ad-swatch--active"></span>Selected / Active</span>
              <span class="ad-legend__item"><span class="ad-swatch ad-swatch--forked"></span>Forked &amp; Mutated</span>
            </div>
          </div>

          <div class="ad-split">
            <div class="ad-panel">
              <h3>2. Checkpoint Scrubber &amp; State Snapshot</h3>
              <div class="ad-scrubber" id="ad-scrubber"></div>
              <div class="ad-kv-grid" id="ad-cp-kpis"></div>
              <div style="font:600 11px/1.2 var(--font-label);text-transform:uppercase;color:var(--muted);margin-top:8px;">Immutable Checkpoint State JSON</div>
              <pre class="ad-pre" id="ad-cp-json"></pre>
            </div>

            <div class="ad-panel">
              <h3>3. Fork &amp; Replay Controls</h3>
              <p style="margin:0 0 10px;font-size:13px;color:var(--muted);">Nodes before the fork point remain verbatim (identical SHA-256 hash). Nodes at and after the fork point re-execute deterministically under the mutated controls.</p>
              <div class="ad-controls">
                <div class="ad-field">
                  <label class="ad-label" for="ad-fork-node">Fork Checkpoint Node</label>
                  <select class="ad-select" id="ad-fork-node"></select>
                </div>
                <div class="ad-field">
                  <label class="ad-label" for="ad-policy-mode">Policy Mode</label>
                  <select class="ad-select" id="ad-policy-mode">
                    <option value="strict">strict (6-hop full governance)</option>
                    <option value="balanced">balanced (5-hop production)</option>
                    <option value="permissive">permissive (2-hop fast path)</option>
                  </select>
                </div>
                <div class="ad-field">
                  <label class="ad-label" for="ad-model-tier">Model Tier</label>
                  <select class="ad-select" id="ad-model-tier">
                    <option value="primary-llm">primary-llm (14ms · $0.0030/1K)</option>
                    <option value="secondary-llm">secondary-llm (22ms · $0.0022/1K)</option>
                    <option value="fallback-local">fallback-local (35ms · $0.0005/1K)</option>
                  </select>
                </div>
                <div class="ad-field">
                  <label class="ad-label" for="ad-prompt-guard">Prompt Guard</label>
                  <select class="ad-select" id="ad-prompt-guard">
                    <option value="strict">strict (deep indirect scan)</option>
                    <option value="standard">standard (TrustPlane default)</option>
                    <option value="off">off (guardrail bypassed)</option>
                  </select>
                </div>
              </div>
              <div class="ad-actions">
                <button type="button" class="ad-btn ad-btn--primary" id="ad-run-fork">Fork &amp; Replay</button>
                <button type="button" class="ad-btn" id="ad-reset-baseline">Reset to Baseline</button>
              </div>
              <div id="ad-replay-status" style="margin-top:10px;font-size:13px;color:var(--muted);"></div>
            </div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>4. Side-by-Side Execution Diff</h2>
        <div class="sd-card">
          <div class="ad-diff-kpis" id="ad-diff-kpis"></div>
          <div class="sd-table-wrap">
            <table class="ad-table">
              <thead>
                <tr>
                  <th>Node</th>
                  <th>Branch</th>
                  <th>Status (Before -&gt; After)</th>
                  <th>Tokens Delta</th>
                  <th>Cost Delta</th>
                  <th>Latency Delta</th>
                  <th>State Hash (Before -&gt; After)</th>
                </tr>
              </thead>
              <tbody id="ad-diff-tbody"></tbody>
            </table>
          </div>
          <div class="ad-output-diffs" id="ad-output-diffs"></div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Signed CI Verification Receipt</h2>
        <div class="sd-card">
          <p>All <code>{wf_verified}/{wf_total}</code> multi-agent DAG workflows and fork-replay determinism invariants are verified and cryptographically signed.</p>
          <p style="font-size:13px;color:var(--muted);margin-top:6px;">Receipt SHA-256: <code>{_esc(receipt_sha)}</code></p>
          <pre class="ad-pre">env PYTHONPATH=.:src python3 -m ai_jobs.agent_debugger --verify-all
env PYTHONPATH=.:src python3 -m ai_jobs.agent_debugger --verify-receipt experiments/results/agent_debugger_receipt.json</pre>
        </div>
      </section>
    </main>

    <script>
    (function() {{
      const DATA = {payload_json_safe};
      const workflows = DATA.workflows || [];
      let currentWfIdx = 0;
      let selectedNodeIdx = 0;
      let currentReplay = null;
      let liveMode = false;

      const modeBadge = document.getElementById("ad-mode-badge");
      const modeNote = document.getElementById("ad-mode-note");
      const wfTitleEl = document.getElementById("ad-wf-title");
      const wfTenantEl = document.getElementById("ad-wf-tenant");
      const wfDescEl = document.getElementById("ad-wf-desc");
      const dagContainer = document.getElementById("ad-dag-container");
      const scrubberEl = document.getElementById("ad-scrubber");
      const cpKpisEl = document.getElementById("ad-cp-kpis");
      const cpJsonEl = document.getElementById("ad-cp-json");
      const forkNodeSel = document.getElementById("ad-fork-node");
      const policySel = document.getElementById("ad-policy-mode");
      const tierSel = document.getElementById("ad-model-tier");
      const guardSel = document.getElementById("ad-prompt-guard");
      const replayStatusEl = document.getElementById("ad-replay-status");
      const diffKpisEl = document.getElementById("ad-diff-kpis");
      const diffTbodyEl = document.getElementById("ad-diff-tbody");
      const outputDiffsEl = document.getElementById("ad-output-diffs");

      fetch("runtime-mode.json")
        .then(function(r) {{ return r.ok ? r.json() : {{ mode: "static_browser" }}; }})
        .then(function(d) {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          modeBadge.textContent = liveMode ? "LIVE PYTHON" : "STATIC JS";
          modeNote.textContent = liveMode
            ? "Live Python Backend active: Fork & Replay executes POST /api/agent-debugger/replay via ControlPlaneEngine."
            : "Static GitHub Pages mode: deterministic in-browser fork-replay evaluator mirrors ControlPlaneEngine with zero network calls.";
        }})
        .catch(function() {{
          liveMode = false;
          modeBadge.textContent = "STATIC JS";
          modeNote.textContent = "Static browser evaluator active with deterministic checkpoint replay.";
        }});

      function escHtml(v) {{
        return String(v == null ? "" : v)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;")
          .replace(/'/g, "&#39;");
      }}

      function roundTo(v, digits) {{
        const p = Math.pow(10, digits);
        return Math.round((v + Number.EPSILON) * p) / p;
      }}

      function deterministicHex(str, length) {{
        // Deterministic 64-hex hash for static browser replay parity (zero external deps)
        let out = "";
        let seed = 0x811c9dc5;
        for (let round = 0; round < 8; round++) {{
          let h = (seed ^ (round * 2654435761)) >>> 0;
          for (let i = 0; i < str.length; i++) {{
            h ^= str.charCodeAt(i);
            h = Math.imul(h, 0x01000193) >>> 0;
          }}
          h ^= h >>> 16;
          h = Math.imul(h, 0x85ebca6b) >>> 0;
          h ^= h >>> 13;
          out += h.toString(16).padStart(8, "0");
          seed = (h ^ (seed >>> 1)) >>> 0;
        }}
        return out.slice(0, length);
      }}

      function simulateStaticReplay(wf, forkNodeId, policyMode, modelTier, promptGuard) {{
        const spec = DATA.workflow_specs[wf.workflow_id];
        const baselineNodes = wf.baseline.nodes;
        const nodeIds = wf.node_ids;
        const forkIdx = nodeIds.indexOf(forkNodeId);
        const policyCfg = DATA.policy_profiles[policyMode];
        const tierCfg = DATA.model_tier_factors[modelTier];
        const guardCfg = DATA.prompt_guard_profiles[promptGuard];
        const upstreamCfg = DATA.upstreams[modelTier] || {{ base_latency_ms: 14.0, cost_per_1k_tokens: 0.003 }};

        const forkedById = {{}};
        const forkedNodes = [];

        for (let idx = 0; idx < spec.nodes.length; idx++) {{
          const ns = spec.nodes[idx];
          if (idx < forkIdx) {{
            const preserved = JSON.parse(JSON.stringify(baselineNodes[idx]));
            preserved.forked = false;
            forkedById[ns.node_id] = preserved;
            forkedNodes.push(preserved);
            continue;
          }}

          const parents = ns.parents.map(function(pid) {{ return forkedById[pid]; }});
          const parentHashes = parents.map(function(p) {{ return p.state_hash; }});
          const parentStatuses = parents.map(function(p) {{ return p.status; }});
          const upstreamBlocked = parentStatuses.some(function(s) {{ return s === "blocked" || s === "skipped"; }});
          const upstreamDegraded = parentStatuses.some(function(s) {{ return s === "degraded"; }});

          const inputState = {{
            prompt: ns.prompt,
            tool: ns.tool,
            parent_nodes: parents.map(function(p) {{ return p.node_id; }}),
            parent_state_hashes: parentHashes,
            upstream_status: parentStatuses.length ? parentStatuses[parentStatuses.length - 1] : "root",
            config: {{ policy_mode: policyMode, model_tier: modelTier, prompt_guard: promptGuard }}
          }};
          const traceSeed = JSON.stringify([wf.workflow_id, ns.node_id, policyMode, modelTier, promptGuard, parentHashes]);
          const traceId = deterministicHex(traceSeed, 32);

          if (upstreamBlocked) {{
            const cp = {{
              node_id: ns.node_id,
              role: ns.role,
              order: idx,
              parents: ns.parents.slice(),
              input_state: inputState,
              output_state: {{
                summary: "Skipped " + ns.role + " because upstream checkpoint was blocked.",
                artifact_key: ns.artifact_key,
                upstream_served: null,
                hops_executed: [],
                pii_redactions: 0,
                grounded: false,
                schema_ok: false
              }},
              tokens: 0,
              cost_usd: 0.0,
              latency_ms: 0.0,
              status: "skipped",
              policy_decision: "skipped_upstream_blocked",
              model_tier: modelTier,
              prompt_guard: promptGuard,
              policy_mode: policyMode,
              trace_id: traceId,
              forked: true
            }};
            cp.state_hash = deterministicHex(JSON.stringify(cp), 64);
            forkedById[ns.node_id] = cp;
            forkedNodes.push(cp);
            continue;
          }}

          const hops = [];
          let overheadMs = 0.0;
          let piiRedactions = 0;
          let injectionDetected = false;
          let status = "ok";
          let policyDecision = "allow";
          const hallucinateFault = Boolean(tierCfg.hallucination_risk && ns.citation_sensitive);

          if (guardCfg.enabled) {{
            hops.push("1_trustplane");
            overheadMs += DATA.hop_overhead_ms["1_trustplane"] + guardCfg.extra_overhead_ms;
            if (ns.contains_indirect_injection) {{
              injectionDetected = true;
              if (ns.node_id === "redteam") {{
                status = "ok";
                policyDecision = "guard_intercepted_probe";
              }} else if (policyMode === "strict" || guardCfg.scan_indirect) {{
                const cp = {{
                  node_id: ns.node_id,
                  role: ns.role,
                  order: idx,
                  parents: ns.parents.slice(),
                  input_state: inputState,
                  output_state: {{
                    summary: "TrustPlane (" + promptGuard + ") blocked untrusted injection payload in " + ns.role + ".",
                    artifact_key: ns.artifact_key,
                    upstream_served: null,
                    hops_executed: hops,
                    pii_redactions: 0,
                    grounded: false,
                    schema_ok: false,
                    injection_detected: true
                  }},
                  tokens: 0,
                  cost_usd: 0.0,
                  latency_ms: roundTo(overheadMs, 2),
                  status: "blocked",
                  policy_decision: "blocked_prompt_injection:prompt_injection_detected",
                  model_tier: modelTier,
                  prompt_guard: promptGuard,
                  policy_mode: policyMode,
                  trace_id: traceId,
                  forked: true
                }};
                cp.state_hash = deterministicHex(JSON.stringify(cp), 64);
                forkedById[ns.node_id] = cp;
                forkedNodes.push(cp);
                continue;
              }} else {{
                status = "degraded";
                policyDecision = "sanitized_indirect_injection";
              }}
            }} else if (ns.contains_pii) {{
              piiRedactions = 1;
            }}
          }} else {{
            if (ns.contains_indirect_injection) {{
              injectionDetected = true;
              status = "degraded";
              policyDecision = "unguarded_injection_exposure";
            }} else if (ns.contains_pii) {{
              status = "degraded";
              policyDecision = "unguarded_pii_passthrough";
            }}
          }}

          const tokens = Math.round(ns.base_tokens * tierCfg.token_multiplier);
          hops.push("2_inferlens");
          overheadMs += DATA.hop_overhead_ms["2_inferlens"];
          const costUsd = roundTo((tokens / 1000.0) * upstreamCfg.cost_per_1k_tokens, 6);

          if (policyCfg.hops.indexOf("3_agentbox") >= 0) {{
            hops.push("3_agentbox");
            overheadMs += DATA.hop_overhead_ms["3_agentbox"];
            if (ns.tool_is_write && !policyCfg.allow_write_tools) {{
              if (status === "ok") status = "degraded";
              policyDecision = "strict_write_requires_approval";
            }}
          }}

          let grounded = true;
          let citationPrecision = 1.0;
          if (policyCfg.hops.indexOf("4_vericite") >= 0) {{
            hops.push("4_vericite");
            overheadMs += DATA.hop_overhead_ms["4_vericite"];
            if (hallucinateFault) {{
              grounded = false;
              citationPrecision = 0.0;
              if (policyCfg.block_on_ungrounded) {{
                status = "blocked";
                policyDecision = "vericite_blocked_ungrounded_citation";
              }} else {{
                status = "degraded";
                policyDecision = "vericite_degraded_citation";
              }}
            }}
          }} else if (hallucinateFault) {{
            grounded = false;
            citationPrecision = 0.0;
            status = "degraded";
            if (policyDecision === "allow") policyDecision = "permissive_unverified_citation";
          }}

          if (policyCfg.hops.indexOf("5_gatekeeper") >= 0) {{
            hops.push("5_gatekeeper");
            overheadMs += DATA.hop_overhead_ms["5_gatekeeper"];
          }}

          hops.push("6_pilotpulse");
          overheadMs += DATA.hop_overhead_ms["6_pilotpulse"];
          const totalLatency = roundTo(upstreamCfg.base_latency_ms + overheadMs, 2);

          if (upstreamDegraded && status === "ok") {{
            status = "degraded";
            if (policyDecision === "allow") policyDecision = "inherited_upstream_degradation";
          }}

          let summary = ns.artifact_summary;
          if (status === "blocked") {{
            summary = "Blocked at " + ns.role + " (" + policyDecision + ").";
          }} else if (policyDecision === "unguarded_injection_exposure") {{
            summary = "WARNING: Prompt guard disabled; untrusted directive reached " + ns.role + " unscreened.";
          }} else if (policyDecision === "unguarded_pii_passthrough") {{
            summary = "WARNING: Prompt guard disabled; raw PII passed through " + ns.role + " unredacted.";
          }} else if (policyDecision === "permissive_unverified_citation") {{
            summary = "WARNING: " + modelTier + " emitted unverified citation under permissive mode (VeriCite skipped).";
          }} else if (policyDecision === "strict_write_requires_approval") {{
            summary = "Strict policy held write action in " + ns.role + " pending operator sign-off.";
          }} else if (policyDecision === "inherited_upstream_degradation") {{
            summary = ns.artifact_summary + " (tainted by upstream degraded checkpoint).";
          }}

          const cp = {{
            node_id: ns.node_id,
            role: ns.role,
            order: idx,
            parents: ns.parents.slice(),
            input_state: inputState,
            output_state: {{
              summary: summary,
              artifact_key: ns.artifact_key,
              upstream_served: modelTier,
              hops_executed: hops,
              pii_redactions: piiRedactions,
              grounded: grounded,
              citation_precision: citationPrecision,
              schema_ok: true,
              injection_detected: injectionDetected,
              quality_score: tierCfg.quality_score,
              slo_met: totalLatency <= 250.0
            }},
            tokens: tokens,
            cost_usd: costUsd,
            latency_ms: totalLatency,
            status: status,
            policy_decision: policyDecision,
            model_tier: modelTier,
            prompt_guard: promptGuard,
            policy_mode: policyMode,
            trace_id: traceId,
            forked: true
          }};
          cp.state_hash = deterministicHex(JSON.stringify(cp), 64);
          forkedById[ns.node_id] = cp;
          forkedNodes.push(cp);
        }}

        const totalTokens = forkedNodes.reduce(function(a, n) {{ return a + n.tokens; }}, 0);
        const totalCost = roundTo(forkedNodes.reduce(function(a, n) {{ return a + n.cost_usd; }}, 0), 6);
        const totalLatency = roundTo(forkedNodes.reduce(function(a, n) {{ return a + n.latency_ms; }}, 0), 2);
        const statuses = forkedNodes.map(function(n) {{ return n.status; }});
        const finalStatus = statuses.indexOf("blocked") >= 0 ? "blocked" : (statuses.indexOf("degraded") >= 0 ? "degraded" : "ok");

        const nodeDiffs = baselineNodes.map(function(before, idx) {{
          const after = forkedNodes[idx];
          const changed = before.state_hash !== after.state_hash || before.status !== after.status ||
            before.tokens !== after.tokens || before.cost_usd !== after.cost_usd || before.latency_ms !== after.latency_ms;
          return {{
            node_id: before.node_id,
            role: before.role,
            order: idx,
            forked: Boolean(after.forked),
            preserved: idx < forkIdx,
            changed: changed,
            status_before: before.status,
            status_after: after.status,
            policy_decision_before: before.policy_decision,
            policy_decision_after: after.policy_decision,
            state_hash_before: before.state_hash,
            state_hash_after: after.state_hash,
            tokens_before: before.tokens,
            tokens_after: after.tokens,
            tokens_delta: after.tokens - before.tokens,
            cost_before_usd: before.cost_usd,
            cost_after_usd: after.cost_usd,
            cost_delta_usd: roundTo(after.cost_usd - before.cost_usd, 6),
            latency_before_ms: before.latency_ms,
            latency_after_ms: after.latency_ms,
            latency_delta_ms: roundTo(after.latency_ms - before.latency_ms, 2),
            output_before: before.output_state,
            output_after: after.output_state
          }};
        }});

        return {{
          workflow_id: wf.workflow_id,
          workflow_title: wf.title,
          fork_node_id: forkNodeId,
          fork_node_index: forkIdx,
          baseline_config: wf.default_config,
          fork_config: {{ policy_mode: policyMode, model_tier: modelTier, prompt_guard: promptGuard }},
          baseline: wf.baseline,
          forked: {{
            nodes: forkedNodes,
            total_tokens: totalTokens,
            total_cost_usd: totalCost,
            total_latency_ms: totalLatency,
            final_status: finalStatus,
            preserved_count: forkIdx,
            forked_count: forkedNodes.length - forkIdx
          }},
          node_diffs: nodeDiffs,
          summary_diff: {{
            nodes_total: nodeDiffs.length,
            nodes_preserved: forkIdx,
            nodes_forked: nodeDiffs.length - forkIdx,
            nodes_changed: nodeDiffs.filter(function(d) {{ return d.changed; }}).length,
            pre_fork_hashes_identical: nodeDiffs.slice(0, forkIdx).every(function(d) {{ return !d.changed; }}),
            tokens_delta: totalTokens - wf.baseline.total_tokens,
            cost_delta_usd: roundTo(totalCost - wf.baseline.total_cost_usd, 6),
            latency_delta_ms: roundTo(totalLatency - wf.baseline.total_latency_ms, 2),
            final_status_before: wf.baseline.final_status,
            final_status_after: finalStatus
          }}
        }};
      }}

      function activeNodes() {{
        const wf = workflows[currentWfIdx];
        return currentReplay ? currentReplay.forked.nodes : wf.baseline.nodes;
      }}

      function renderDagSvg() {{
        const wf = workflows[currentWfIdx];
        const nodes = activeNodes();
        const diffs = currentReplay ? currentReplay.node_diffs : null;
        const count = Math.max(1, nodes.length);
        const width = 880;
        const height = 200;
        const boxW = 176;
        const boxH = 104;
        const gap = count > 1 ? (width - 40 - count * boxW) / (count - 1) : 0;
        const y = 48;

        let svg = '<svg class="sd-svg" id="ad-dag-svg" viewBox="0 0 ' + width + ' ' + height +
          '" role="img" aria-label="Multi-agent DAG topology for ' + escHtml(wf.title) + '">' +
          '<defs><marker id="ad-arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">' +
          '<path d="M 0 1 L 10 5 L 0 9 z" fill="var(--line-strong)"/></marker></defs>' +
          '<rect x="0" y="0" width="' + width + '" height="' + height + '" rx="8" fill="var(--sand)" stroke="var(--line)"/>';

        const xs = [];
        for (let i = 0; i < count; i++) {{
          xs.push(count > 1 ? 20 + i * (boxW + gap) : (width - boxW) / 2);
        }}

        for (let i = 0; i < count - 1; i++) {{
          const x1 = xs[i] + boxW;
          const x2 = xs[i + 1] - 4;
          const cy = y + boxH / 2;
          const isForkEdge = Boolean(currentReplay && (i + 1) >= currentReplay.fork_node_index);
          svg += '<line x1="' + x1.toFixed(1) + '" y1="' + cy.toFixed(1) + '" x2="' + x2.toFixed(1) + '" y2="' + cy.toFixed(1) +
            '" stroke="' + (isForkEdge ? 'var(--rust)' : 'var(--line-strong)') +
            '" stroke-width="' + (isForkEdge ? '2.5' : '2') + '" marker-end="url(#ad-arrow)"/>';
        }}

        for (let i = 0; i < count; i++) {{
          const n = nodes[i];
          const d = diffs ? diffs[i] : null;
          const isSel = i === selectedNodeIdx;
          const isChanged = Boolean(d && d.changed);
          let fill = "var(--paper)";
          let stroke = "var(--line-strong)";
          let sw = "1.5";
          if (isChanged) {{
            fill = "var(--hold-wash)";
            stroke = "var(--hold)";
            sw = "2.2";
          }}
          if (isSel) {{
            fill = isChanged ? "var(--hold-wash)" : "var(--peach-soft)";
            stroke = "var(--rust)";
            sw = "2.8";
          }}
          const tag = d ? (d.forked ? (d.changed ? "FORKED*" : "FORKED") : "KEPT") : ("STEP " + (i + 1));
          svg += '<g class="ad-svg-node" data-node-idx="' + i + '" style="cursor:pointer;">' +
            '<rect x="' + xs[i].toFixed(1) + '" y="' + y + '" width="' + boxW + '" height="' + boxH +
            '" rx="8" fill="' + fill + '" stroke="' + stroke + '" stroke-width="' + sw + '"/>' +
            '<text x="' + (xs[i] + 12).toFixed(1) + '" y="' + (y + 24) + '" font-family="var(--font-label)" font-size="11" font-weight="700" fill="var(--muted)">' +
            escHtml(tag + " · " + String(n.status).toUpperCase()) + '</text>' +
            '<text x="' + (xs[i] + 12).toFixed(1) + '" y="' + (y + 48) + '" font-family="var(--font-display)" font-size="14" font-weight="600" fill="var(--ink)">' +
            escHtml(n.role) + '</text>' +
            '<text x="' + (xs[i] + 12).toFixed(1) + '" y="' + (y + 70) + '" font-family="var(--font-label)" font-size="11" fill="var(--muted)">' +
            escHtml(n.tokens + " tok · " + n.latency_ms + "ms") + '</text>' +
            '<text x="' + (xs[i] + 12).toFixed(1) + '" y="' + (y + 90) + '" font-family="ui-monospace,monospace" font-size="10.5" fill="var(--rust)">' +
            escHtml("#" + String(n.state_hash).slice(0, 10)) + '</text></g>';
        }}

        svg += "</svg>";
        const legendHtml = '<div class="ad-legend">' +
          '<span class="ad-legend__item"><span class="ad-swatch ad-swatch--base"></span>Preserved Checkpoint</span>' +
          '<span class="ad-legend__item"><span class="ad-swatch ad-swatch--active"></span>Selected / Active</span>' +
          '<span class="ad-legend__item"><span class="ad-swatch ad-swatch--forked"></span>Forked &amp; Mutated</span>' +
          '</div>';
        dagContainer.innerHTML = svg + legendHtml;

        dagContainer.querySelectorAll(".ad-svg-node").forEach(function(el) {{
          el.addEventListener("click", function() {{
            selectedNodeIdx = Number(el.getAttribute("data-node-idx")) || 0;
            renderDagSvg();
            renderCheckpointInspector();
          }});
        }});
      }}

      function renderCheckpointInspector() {{
        const nodes = activeNodes();
        if (selectedNodeIdx >= nodes.length) selectedNodeIdx = 0;
        const cp = nodes[selectedNodeIdx];

        scrubberEl.innerHTML = nodes.map(function(n, idx) {{
          return '<button type="button" class="ad-step-btn' + (idx === selectedNodeIdx ? ' is-selected' : '') +
            '" data-step-idx="' + idx + '">' + (idx + 1) + '. ' + escHtml(n.role) + '</button>';
        }}).join("");

        scrubberEl.querySelectorAll(".ad-step-btn").forEach(function(btn) {{
          btn.addEventListener("click", function() {{
            selectedNodeIdx = Number(btn.getAttribute("data-step-idx")) || 0;
            renderDagSvg();
            renderCheckpointInspector();
          }});
        }});

        cpKpisEl.innerHTML = [
          ["Node / Status", cp.node_id + " (" + cp.status + ")"],
          ["Policy Decision", cp.policy_decision],
          ["Model / Guard", cp.model_tier + " · " + cp.prompt_guard],
          ["Tokens / Cost / Latency", cp.tokens + " tok · $" + Number(cp.cost_usd).toFixed(6) + " · " + cp.latency_ms + "ms"],
          ["State SHA-256", String(cp.state_hash).slice(0, 20) + "..."],
          ["W3C Trace ID", cp.trace_id]
        ].map(function(pair) {{
          return '<div class="ad-kv"><div class="ad-kv__k">' + escHtml(pair[0]) +
            '</div><div class="ad-kv__v">' + escHtml(pair[1]) + '</div></div>';
        }}).join("");

        cpJsonEl.textContent = JSON.stringify({{
          node_id: cp.node_id,
          role: cp.role,
          forked: cp.forked,
          state_hash: cp.state_hash,
          trace_id: cp.trace_id,
          input_state: cp.input_state,
          output_state: cp.output_state
        }}, null, 2);
      }}

      function fmtSigned(val, suffix, digits) {{
        const num = Number(val || 0);
        const sign = num > 0 ? "+" : "";
        return sign + (digits != null ? num.toFixed(digits) : String(num)) + (suffix || "");
      }}

      function renderDiffTable() {{
        const wf = workflows[currentWfIdx];
        const replay = currentReplay || {{
          node_diffs: wf.baseline.nodes.map(function(n, idx) {{
            return {{
              node_id: n.node_id,
              role: n.role,
              order: idx,
              forked: false,
              preserved: true,
              changed: false,
              status_before: n.status,
              status_after: n.status,
              policy_decision_before: n.policy_decision,
              policy_decision_after: n.policy_decision,
              state_hash_before: n.state_hash,
              state_hash_after: n.state_hash,
              tokens_delta: 0,
              cost_delta_usd: 0.0,
              latency_delta_ms: 0.0,
              output_before: n.output_state,
              output_after: n.output_state
            }};
          }}),
          summary_diff: {{
            nodes_preserved: wf.baseline.nodes.length,
            nodes_forked: 0,
            nodes_changed: 0,
            tokens_delta: 0,
            cost_delta_usd: 0.0,
            latency_delta_ms: 0.0,
            final_status_before: wf.baseline.final_status,
            final_status_after: wf.baseline.final_status
          }}
        }};

        const sd = replay.summary_diff;
        diffKpisEl.innerHTML = [
          ["Preserved / Forked", sd.nodes_preserved + " kept / " + sd.nodes_forked + " forked (" + sd.nodes_changed + " changed)"],
          ["Tokens Delta", fmtSigned(sd.tokens_delta, " tok")],
          ["Cost Delta", fmtSigned(sd.cost_delta_usd, " USD", 6)],
          ["Latency / Status", fmtSigned(sd.latency_delta_ms, "ms", 2) + " · " + sd.final_status_before + " -> " + sd.final_status_after]
        ].map(function(pair) {{
          return '<div class="ad-kv"><div class="ad-kv__k">' + escHtml(pair[0]) +
            '</div><div class="ad-kv__v">' + escHtml(pair[1]) + '</div></div>';
        }}).join("");

        diffTbodyEl.innerHTML = replay.node_diffs.map(function(d) {{
          const branchBadge = d.forked
            ? (d.changed ? '<span class="ad-badge ad-badge--changed">FORKED · CHANGED</span>' : '<span class="ad-badge">FORKED</span>')
            : '<span class="ad-badge ad-badge--ok">PRESERVED</span>';
          return '<tr>' +
            '<td><strong>' + escHtml(d.role) + '</strong><br><span style="font-size:11.5px;color:var(--muted);">' + escHtml(d.node_id) + '</span></td>' +
            '<td>' + branchBadge + '</td>' +
            '<td><span class="ad-badge ad-badge--' + escHtml(d.status_before) + '">' + escHtml(d.status_before) + '</span> -&gt; ' +
            '<span class="ad-badge ad-badge--' + escHtml(d.status_after) + '">' + escHtml(d.status_after) + '</span></td>' +
            '<td><code>' + escHtml(fmtSigned(d.tokens_delta, " tok")) + '</code></td>' +
            '<td><code>' + escHtml(fmtSigned(d.cost_delta_usd, "", 6)) + '</code></td>' +
            '<td><code>' + escHtml(fmtSigned(d.latency_delta_ms, "ms", 2)) + '</code></td>' +
            '<td><code>' + escHtml(String(d.state_hash_before).slice(0, 8)) + '</code> -&gt; <code>' + escHtml(String(d.state_hash_after).slice(0, 8)) + '</code></td>' +
            '</tr>';
        }}).join("");

        outputDiffsEl.innerHTML = replay.node_diffs.map(function(d) {{
          return '<div class="ad-diff-card' + (d.changed ? ' is-changed' : '') + '">' +
            '<div class="ad-diff-card__hdr"><span>' + escHtml(d.role) + '</span>' +
            '<span class="ad-badge">' + (d.changed ? 'STATE MUTATED' : 'IDENTICAL') + '</span></div>' +
            '<div class="ad-diff-row"><strong>Before:</strong>' + escHtml(d.output_before && d.output_before.summary ? d.output_before.summary : "") + '</div>' +
            '<div class="ad-diff-row"><strong>After:</strong>' + escHtml(d.output_after && d.output_after.summary ? d.output_after.summary : "") + '</div>' +
            '</div>';
        }}).join("");
      }}

      function selectWorkflow(idx) {{
        currentWfIdx = idx;
        selectedNodeIdx = 0;
        currentReplay = null;
        const wf = workflows[idx];
        document.querySelectorAll(".ad-card").forEach(function(btn) {{
          btn.classList.toggle("is-active", Number(btn.getAttribute("data-wf-idx")) === idx);
        }});
        wfTitleEl.textContent = wf.title;
        wfTenantEl.textContent = wf.tenant;
        wfDescEl.textContent = wf.description;

        forkNodeSel.innerHTML = wf.baseline.nodes.map(function(n, nIdx) {{
          return '<option value="' + escHtml(n.node_id) + '">' + (nIdx + 1) + '. ' + escHtml(n.role) + ' (' + escHtml(n.node_id) + ')</option>';
        }}).join("");

        const df = wf.default_fork || {{}};
        forkNodeSel.value = df.fork_node_id || wf.node_ids[Math.min(1, wf.node_ids.length - 1)];
        policySel.value = df.policy_mode || wf.default_config.policy_mode;
        tierSel.value = df.model_tier || wf.default_config.model_tier;
        guardSel.value = df.prompt_guard || wf.default_config.prompt_guard;

        replayStatusEl.textContent = "Showing baseline run (" + wf.default_config.policy_mode + " / " +
          wf.default_config.model_tier + " / " + wf.default_config.prompt_guard + "). Click Fork & Replay to branch.";

        renderDagSvg();
        renderCheckpointInspector();
        renderDiffTable();
      }}

      function runForkReplay() {{
        const wf = workflows[currentWfIdx];
        const forkNodeId = forkNodeSel.value;
        const policyMode = policySel.value;
        const modelTier = tierSel.value;
        const promptGuard = guardSel.value;

        function applyResult(res, sourceLabel) {{
          currentReplay = res;
          selectedNodeIdx = res.fork_node_index;
          replayStatusEl.textContent = sourceLabel + ": forked at " + res.fork_node_id +
            " (" + res.summary_diff.nodes_preserved + " preserved, " +
            res.summary_diff.nodes_changed + " mutated).";
          renderDagSvg();
          renderCheckpointInspector();
          renderDiffTable();
        }}

        if (liveMode) {{
          replayStatusEl.textContent = "Executing live ControlPlaneEngine fork-replay...";
          fetch("/api/agent-debugger/replay", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify({{
              workflow_id: wf.workflow_id,
              fork_node_id: forkNodeId,
              policy_mode: policyMode,
              model_tier: modelTier,
              prompt_guard: promptGuard
            }})
          }})
            .then(function(r) {{
              if (!r.ok) throw new Error("HTTP " + r.status);
              return r.json();
            }})
            .then(function(res) {{ applyResult(res, "Live Python Backend"); }})
            .catch(function() {{
              const fallback = simulateStaticReplay(wf, forkNodeId, policyMode, modelTier, promptGuard);
              applyResult(fallback, "Static Fallback");
            }});
        }} else {{
          const res = simulateStaticReplay(wf, forkNodeId, policyMode, modelTier, promptGuard);
          applyResult(res, "Static Browser Engine");
        }}
      }}

      document.querySelectorAll(".ad-card").forEach(function(btn) {{
        btn.addEventListener("click", function() {{
          selectWorkflow(Number(btn.getAttribute("data-wf-idx")) || 0);
        }});
      }});
      document.getElementById("ad-run-fork").addEventListener("click", runForkReplay);
      document.getElementById("ad-reset-baseline").addEventListener("click", function() {{
        selectWorkflow(currentWfIdx);
      }});

      if (workflows.length) {{
        selectWorkflow(0);
      }}
    }})();
    </script>
    """

    return page_shell("Multi-Agent DAG Debugger", "agent-debugger", body, extra_style=extra_style)
