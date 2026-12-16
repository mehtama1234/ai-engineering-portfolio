"""Interactive Agentic Tool-Use Pass^k Reliability, Schema Fuzzing & Verifiable-Reward Lab page renderer.

Self-contained static + live-API dual-mode workbench:
  - Server-renders 2 theme-aware inline SVGs (pass@k vs pass^k divergence curve
    across k = 1..16, and Architecture Reliability & Duplicate-Side-Effect Risk
    comparison) using site/kit/tokens.css variables only (zero hardcoded hex
    colors, zero external CDN assets).
  - Probes runtime-mode.json first: on live workbench_server.py calls
    POST /api/toolbench/simulate; on static GitHub Pages runs an exact
    Python-parity JavaScript simulator with zero 404 console errors.
"""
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

from ai_jobs.toolbench_lab import (
    ARCH_CATALOG,
    ARCH_ORDER,
    DEFAULT_CONFIG,
    FAULT_CATALOG,
    FAULT_ORDER,
    WORKFLOW_CATALOG,
    WORKFLOW_ORDER,
    load_or_run_receipt,
    simulate_toolbench,
)


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def _render_passk_curve_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware pass@k vs pass^k Divergence Curve SVG (k = 1..16)."""
    w, h = 720, 280
    pad_l, pad_r, pad_t, pad_b = 62, 30, 38, 46
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    curve = sim["k_curve"]
    active_k = int(sim["config"]["trials_k"])
    p1 = float(sim["metrics"]["pass_at_1"])

    def sx(k: int) -> float:
        return pad_l + ((k - 1) / 15.0) * plot_w

    def sy(prob: float) -> float:
        return pad_t + plot_h - max(0.0, min(1.0, prob)) * plot_h

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="tb-svg-passk" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="pass@k versus pass^k divergence curve across k from 1 to 16 trials">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
        (
            f'<text x="{pad_l}" y="22" fill="var(--ink)" font-family="var(--font-label)" '
            f'font-size="11" font-weight="600">{_esc(sim["architecture"]["short_label"])} on '
            f'{_esc(sim["workflow"]["short_label"])} ({_esc(sim["fault"]["short_label"])}) '
            f'&middot; pass@k (Optimistic) vs. pass^k (Consistency)</text>'
        ),
    ]

    # Horizontal gridlines (0%..100%)
    for step in range(5):
        frac = step / 4.0
        yy = sy(frac)
        parts.append(
            f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{w - pad_r}" y2="{yy:.1f}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{pad_l - 8}" y="{yy + 3.5:.1f}" text-anchor="end" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{int(frac * 100)}%</text>'
        )

    # Vertical gridlines for k = 1, 4, 8, 12, 16
    for kv in (1, 4, 8, 12, 16):
        xx = sx(kv)
        parts.append(
            f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{pad_t + plot_h}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{xx:.1f}" y="{pad_t + plot_h + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">k={kv}</text>'
        )

    # Shaded divergence band between pass@k (top) and pass^k (bottom)
    top_pts = [f"{sx(int(pt['k'])):.1f},{sy(float(pt['pass_at_k'])):.1f}" for pt in curve]
    bot_pts = [
        f"{sx(int(pt['k'])):.1f},{sy(float(pt['pass_hat_k'])):.1f}" for pt in reversed(curve)
    ]
    poly_band = " ".join(top_pts + bot_pts)
    parts.append(f'<polygon points="{poly_band}" fill="var(--peach-soft)" opacity="0.65"/>')

    # Axes
    parts.append(
        f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + plot_h}" '
        f'stroke="var(--line-strong)" stroke-width="1.5"/>'
    )
    parts.append(
        f'<line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{w - pad_r}" y2="{pad_t + plot_h}" '
        f'stroke="var(--line-strong)" stroke-width="1.5"/>'
    )

    # Horizontal pass@1 reference line
    p1_y = sy(p1)
    parts.append(
        f'<line x1="{pad_l}" y1="{p1_y:.1f}" x2="{w - pad_r}" y2="{p1_y:.1f}" '
        f'stroke="var(--mark-2)" stroke-width="1.3" stroke-dasharray="4 3"/>'
    )

    # Active k vertical marker
    ak_x = sx(active_k)
    parts.append(
        f'<line x1="{ak_x:.1f}" y1="{pad_t}" x2="{ak_x:.1f}" y2="{pad_t + plot_h}" '
        f'stroke="var(--rust)" stroke-width="1.6" stroke-dasharray="4 3"/>'
    )

    # pass@k polyline (upper) and pass^k polyline (lower)
    parts.append(
        f'<polyline fill="none" stroke="var(--mark-1)" stroke-width="2.2" '
        f'points="{" ".join(top_pts)}"/>'
    )
    bot_forward = " ".join(
        f"{sx(int(pt['k'])):.1f},{sy(float(pt['pass_hat_k'])):.1f}" for pt in curve
    )
    parts.append(
        f'<polyline fill="none" stroke="var(--rust)" stroke-width="2.4" '
        f'points="{bot_forward}"/>'
    )

    # Active k highlight dots
    active_pt = curve[max(0, min(len(curve) - 1, active_k - 1))]
    y_pk = sy(float(active_pt["pass_at_k"]))
    y_phk = sy(float(active_pt["pass_hat_k"]))
    parts.append(
        f'<circle cx="{ak_x:.1f}" cy="{y_pk:.1f}" r="5.5" fill="var(--mark-1)" '
        f'stroke="var(--paper)" stroke-width="1.5"/>'
    )
    parts.append(
        f'<circle cx="{ak_x:.1f}" cy="{y_phk:.1f}" r="6" fill="var(--rust)" '
        f'stroke="var(--paper)" stroke-width="1.5"/>'
    )

    lbl_anchor = "end" if ak_x > w - pad_r - 120 else "start"
    lbl_dx = -8 if lbl_anchor == "end" else 8
    parts.append(
        f'<text x="{ak_x + lbl_dx:.1f}" y="{max(pad_t + 12, y_pk - 6):.1f}" '
        f'text-anchor="{lbl_anchor}" fill="var(--ink)" font-family="var(--font-label)" '
        f'font-size="10.5" font-weight="700">pass@{active_k}: {float(active_pt["pass_at_k"]) * 100:.1f}%</text>'
    )
    parts.append(
        f'<text x="{ak_x + lbl_dx:.1f}" y="{min(pad_t + plot_h - 6, y_phk + 15):.1f}" '
        f'text-anchor="{lbl_anchor}" fill="var(--rust)" font-family="var(--font-label)" '
        f'font-size="10.5" font-weight="700">pass^{active_k}: {float(active_pt["pass_hat_k"]) * 100:.1f}%</text>'
    )

    # Axis titles
    parts.append(
        f'<text x="{pad_l + plot_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Independent Trials (k = 1..16) &mdash; Shaded Band = Optimistic vs. Production Consistency Gap</text>'
    )
    parts.append(
        f'<text x="16" y="{pad_t + plot_h / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 16 {pad_t + plot_h / 2:.1f})" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Success Probability (%)</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _render_arch_comparison_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware Architecture Reliability & Duplicate-Side-Effect Risk SVG."""
    w, h = 720, 286
    pad_l, pad_r, pad_t, pad_b = 132, 136, 40, 34
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    rows = sim["arch_comparison"]
    active_aid = sim["architecture"]["id"]
    trials_k = int(sim["config"]["trials_k"])
    n = len(rows)
    row_h = plot_h / max(1, n)
    bar_h = min(13.0, row_h * 0.34)

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="tb-svg-arch" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="Architecture reliability pass^k and duplicate side-effect risk comparison">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
        (
            f'<text x="{pad_l}" y="22" fill="var(--ink)" font-family="var(--font-label)" '
            f'font-size="11" font-weight="600">Architecture Comparison &middot; '
            f'Top Bar = pass^{trials_k} Consistency (%) &middot; Bottom Bar = Duplicate Side-Effect Risk (%)</text>'
        ),
    ]

    # Vertical gridlines (0..100%)
    for step in range(5):
        frac = step / 4.0
        xx = pad_l + frac * plot_w
        parts.append(
            f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{pad_t + plot_h}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{xx:.1f}" y="{pad_t + plot_h + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{int(frac * 100)}%</text>'
        )

    parts.append(
        f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + plot_h}" '
        f'stroke="var(--line-strong)" stroke-width="1.5"/>'
    )

    for idx, r in enumerate(rows):
        cy = pad_t + idx * row_h + row_h / 2.0
        y_top = cy - bar_h - 1.5
        y_bot = cy + 1.5
        is_active = r["arch_id"] == active_aid

        phk_pct = float(r["pass_hat_k"]) * 100.0
        dup_pct = float(r["duplicate_side_effect_risk_pct"])
        bw_phk = max(2.0, (phk_pct / 100.0) * plot_w)
        bw_dup = (dup_pct / 100.0) * plot_w

        parts.append(
            f'<text x="{pad_l - 10}" y="{cy + 4:.1f}" text-anchor="end" '
            f'fill="var(--ink)" font-family="var(--font-label)" font-size="11" '
            f'font-weight="{"700" if is_active else "500"}">{_esc(r["arch_short"])}</text>'
        )

        # pass^k bar
        fill_phk = "var(--rust)" if is_active else "var(--mark-1)"
        parts.append(
            f'<rect x="{pad_l}" y="{y_top:.1f}" width="{bw_phk:.1f}" height="{bar_h:.1f}" '
            f'rx="2.5" fill="{fill_phk}"/>'
        )
        parts.append(
            f'<text x="{pad_l + bw_phk + 6:.1f}" y="{y_top + bar_h - 2:.1f}" fill="var(--ink)" '
            f'font-family="var(--font-label)" font-size="10" font-weight="{"700" if is_active else "500"}">'
            f'pass^{trials_k} {phk_pct:.1f}%</text>'
        )

        # Duplicate side-effect risk bar
        if dup_pct <= 0.0:
            parts.append(
                f'<rect x="{pad_l + 1}" y="{y_bot:.1f}" width="64" height="{bar_h:.1f}" rx="2.5" '
                f'fill="var(--peach-soft)" stroke="var(--line-strong)" stroke-width="0.9"/>'
            )
            parts.append(
                f'<text x="{pad_l + 6}" y="{y_bot + bar_h - 2.2:.1f}" fill="var(--ink)" '
                f'font-family="var(--font-label)" font-size="9.5" font-weight="600">0.0% SAFE</text>'
            )
        else:
            parts.append(
                f'<rect x="{pad_l}" y="{y_bot:.1f}" width="{max(3.0, bw_dup):.1f}" height="{bar_h:.1f}" '
                f'rx="2.5" fill="var(--hold)"/>'
            )
            parts.append(
                f'<text x="{pad_l + max(3.0, bw_dup) + 6:.1f}" y="{y_bot + bar_h - 2:.1f}" '
                f'fill="var(--hold)" font-family="var(--font-label)" font-size="10" font-weight="700">'
                f'Dup Risk {dup_pct:.1f}%</text>'
            )

    parts.append("</svg>")
    return "".join(parts)


def _build_toolbench_body_and_style(receipt: dict[str, Any] | None = None) -> tuple[str, str]:
    """Build inner HTML body and scoped CSS for the Agentic Tool-Use Pass^k Lab."""
    receipt_data = receipt if receipt is not None else load_or_run_receipt()
    default_sim = receipt_data.get("default_simulation") or simulate_toolbench(DEFAULT_CONFIG)
    presets = receipt_data.get("benchmark_presets") or []
    invariants = receipt_data.get("invariants") or []
    inv_passed = int(receipt_data.get("invariants_passed", 0))
    inv_total = int(receipt_data.get("invariants_total", 8))
    signature = str(receipt_data.get("signature", "unverified"))

    payload_json_safe = json.dumps(
        {
            "architectures": ARCH_CATALOG,
            "workflows": WORKFLOW_CATALOG,
            "fault_profiles": FAULT_CATALOG,
            "arch_order": list(ARCH_ORDER),
            "workflow_order": list(WORKFLOW_ORDER),
            "fault_order": list(FAULT_ORDER),
            "default_config": DEFAULT_CONFIG,
        }
    ).replace("</", "<\\/")

    preset_defs = [
        ("naive_zero_shot", "refund_ledger_tx", "transient_429_503", False, "Naive / Refund 429"),
        ("retry_with_stderr", "refund_ledger_tx", "transient_429_503", False, "Retry (No Idemp) / Double-Charge"),
        ("strict_schema_fsm", "crm_bulk_patch", "schema_drift_nulls", True, "Schema FSM / CRM Drift"),
        ("idempotent_sandbox_verify", "refund_ledger_tx", "transient_429_503", True, "Idemp. Sandbox / Refund 429"),
        ("verifiable_reward_rl_policy", "k8s_canary_rollback", "prompt_injection_tool_output", True, "RLVR / K8s Injection"),
        ("strict_schema_fsm", "sql_analytics_query", "clean_api", False, "Schema FSM / Read-Only SQL"),
    ]
    preset_buttons = "".join(
        f'<button type="button" class="tb-btn{" tb-btn--primary" if (a == DEFAULT_CONFIG["arch_id"] and w == DEFAULT_CONFIG["workflow_id"] and f == DEFAULT_CONFIG["fault_profile"] and i == DEFAULT_CONFIG["idempotency_enforced"]) else ""}" '
        f'data-arch="{_esc(a)}" data-workflow="{_esc(w)}" data-fault="{_esc(f)}" data-idemp="{"1" if i else "0"}">{_esc(lbl)}</button>'
        for a, w, f, i, lbl in preset_defs
    )

    arch_options = "".join(
        f'<option value="{_esc(aid)}"{" selected" if aid == DEFAULT_CONFIG["arch_id"] else ""}>{_esc(ARCH_CATALOG[aid]["name"])}</option>'
        for aid in ARCH_ORDER
    )
    workflow_options = "".join(
        f'<option value="{_esc(wid)}"{" selected" if wid == DEFAULT_CONFIG["workflow_id"] else ""}>{_esc(WORKFLOW_CATALOG[wid]["name"])}</option>'
        for wid in WORKFLOW_ORDER
    )
    fault_options = "".join(
        f'<option value="{_esc(fid)}"{" selected" if fid == DEFAULT_CONFIG["fault_profile"] else ""}>{_esc(FAULT_CATALOG[fid]["name"])}</option>'
        for fid in FAULT_ORDER
    )

    preset_rows = "".join(
        f"<tr>"
        f"<td><strong>{_esc(p['arch_name'])}</strong></td>"
        f"<td>{_esc(p['workflow_name'])}</td>"
        f"<td><code>{_esc(p['fault_name'])}</code></td>"
        f"<td>{'ON' if p['idempotency_enforced'] else 'OFF'}</td>"
        f"<td>{p['pass_at_1'] * 100:.1f}%</td>"
        f"<td>{p['pass_at_k'] * 100:.1f}%</td>"
        f"<td><strong>{p['pass_hat_k'] * 100:.1f}%</strong></td>"
        f"<td>{p['schema_fuzz_survival_pct']:.1f}%</td>"
        f"<td>{p['duplicate_side_effect_risk_pct']:.1f}%</td>"
        f"<td>${p['mean_cost_per_verified_task_usd']:.3f}</td>"
        f"<td><code>{_esc(p['verdict'])}</code></td>"
        f"</tr>"
        for p in presets
    )

    inv_rows = "".join(
        f"<tr>"
        f"<td><code>{_esc(inv['id'])}</code></td>"
        f"<td><code>{_esc(inv['name'])}</code></td>"
        f"<td><strong>{'PASS' if inv['passed'] else 'FAIL'}</strong></td>"
        f"<td>{_esc(inv['detail'])}</td>"
        f"</tr>"
        for inv in invariants
    )

    initial_passk_svg = _render_passk_curve_svg(default_sim)
    initial_arch_svg = _render_arch_comparison_svg(default_sim)
    m = default_sim["metrics"]
    verd = default_sim["verdict"]
    k_val = int(default_sim["config"]["trials_k"])
    banner_cls = "tb-banner tb-banner--ok" if verd["pass_all"] else "tb-banner tb-banner--warn"

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .tb-wrap, .tb-wrap * { box-sizing:border-box; }
    .tb-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .tb-presets { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
    .tb-btn { display:inline-block; padding:9px 13px; border-radius:var(--radius-mark); font:600 12px/1.15 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .tb-btn:hover { border-color:var(--rust); }
    .tb-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .tb-btn--primary:hover { opacity:0.92; }
    .tb-workbench { display:grid; grid-template-columns:minmax(0,0.95fr) minmax(0,1.25fr); gap:16px; align-items:start; }
    .tb-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .tb-panel h3 { margin:0 0 10px; font:600 15px/1.3 var(--font-display); color:var(--ink); }
    .tb-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .tb-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .tb-field--full { grid-column:1 / -1; }
    .tb-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .tb-label strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .tb-select { width:100%; max-width:100%; padding:7px 9px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); font:500 13px/1.25 var(--font-body); }
    .tb-range { width:100%; max-width:100%; accent-color:var(--rust); cursor:pointer; }
    .tb-check { display:flex; align-items:center; gap:8px; padding:8px 10px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); font:500 13px/1.25 var(--font-body); cursor:pointer; }
    .tb-check input { accent-color:var(--rust); width:16px; height:16px; cursor:pointer; }
    .tb-banner { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--line); font-size:14px; line-height:1.45; color:var(--ink); margin-bottom:12px; }
    .tb-banner--ok { border-left:4px solid var(--rust); background:var(--peach-soft); }
    .tb-banner--warn { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .tb-metrics { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .tb-metric { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .tb-metric__k { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .tb-metric__v { font:700 15.5px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:3px; overflow-wrap:anywhere; }
    .tb-metric__sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .tb-charts { display:grid; grid-template-columns:1fr; gap:14px; margin-top:14px; }
    .tb-chart-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px; min-width:0; }
    .tb-chart-card h3 { margin:0 0 8px; font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .tb-ladder { display:grid; gap:8px; margin:10px 0 0; padding:0; list-style:none; }
    .tb-ladder li { background:var(--sand); border:1px solid var(--line); border-left:3px solid var(--rust); border-radius:var(--radius-mark); padding:9px 12px; font-size:14px; line-height:1.45; color:var(--ink); }
    .tb-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:8px 0 0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    @media (max-width:860px) {
      .tb-workbench { grid-template-columns:1fr; }
    }
    @media (max-width:640px) {
      .tb-controls, .tb-metrics { grid-template-columns:1fr; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Agentic Tool-Use Reliability</span>
            <span class="ev-pill">5 Architectures &middot; 5 Workflows &middot; 4 Fault Profiles</span>
          </div>
          <h1>Agentic Tool-Use Pass^k Reliability, Schema Fuzzing &amp; Verifiable-Reward Lab</h1>
          <p class="sd-hero__ans">Benchmark five tool-calling execution architectures across financial ledger refunds, Kubernetes canary rollbacks, SQL analytics, CRM bulk patches, and CI/CD hotfixes. Measure the divergence between optimistic pass@k and production pass^k consistency, schema-drift survival, duplicate side-effect risk, verifier precision, and cost per verified task.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#toolbench-lab">Launch Simulator</a>
            <a class="sd-btn" href="agent-debugger.html">Agent Debugger</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>5 Arch &times; 5 Flow</strong><span>100 Faulted Grid States</span></div>
          <div class="sd-stat"><strong id="tb-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{inv_passed}/{inv_total} Pass</strong><span>CI Math Invariants</span></div>
          <div class="sd-stat"><strong><code>{_esc(signature[:10])}</code></strong><span>Receipt SHA-256</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap tb-wrap" id="toolbench-lab">
      <section class="sd-sec">
        <div class="sd-card" style="border-left:4px solid var(--rust);">
          <div class="ev-pills"><span class="ev-pill ev-pill--rust">Everyday Mental Model</span></div>
          <h3>A Pilot Passing One Flight Check vs. Landing Eight Flights in a Row</h3>
          <p>Evaluating a tool-using agent with <code>pass@k</code> asks whether a pilot can land safely at least once in eight tries. Production operations care about <code>pass^k</code>: whether the pilot lands all eight flights in a row without a single crash. Even a 90% per-step agent succeeds only 53% of the time across a six-step refund workflow (<code>0.90^6</code>), and drops to 0.6% for eight consecutive runs (<code>0.53^8</code>). Adding a blind retry loop without an idempotency key is like clicking the wire-transfer button twice after a slow loading spinner: you raise single-run completion, but you also risk double-charging the customer.</p>
          <p class="sd-strip" style="margin-top:6px;"><strong>Plain Rule:</strong> Pair strict JSON-schema finite-state-machine (FSM) decoding with mandatory idempotency keys to drive duplicate side-effect risk to 0.0%, then use dry-run sandboxes and verifiable-reward RL policies to keep <code>pass^8</code> high under real API faults.</p>
        </div>
      </section>

      <section class="sd-sec">
        <div class="sd-card">
          <div class="ev-pills"><span class="ev-pill">5-Rung Why-Ladder</span></div>
          <h3>Why Demo Agents Fail in Production Tool Chains</h3>
          <ol class="tb-ladder">
            <li><strong>Rung 1 — Why do impressive single-demo agents break in production?</strong> Because benchmarks often report <code>pass@k</code> (at least one success in <code>k</code> tries), which hides variance that <code>pass^k = p^k</code> exposes when every customer request must succeed.</li>
            <li><strong>Rung 2 — Why does per-step reliability collapse so fast on real workflows?</strong> Because multi-step tool chains compound multiplicatively: <code>pass@1 = p_step^depth</code>, so a small 3% per-step fault rate turns a 10-step chain into a 26% failure rate.</li>
            <li><strong>Rung 3 — Why do stderr retry loops create dangerous production incidents?</strong> Because HTTP 503 timeouts and 429 spikes are ambiguous after a write; retrying without deterministic idempotency keys re-executes refunds or cluster mutations twice.</li>
            <li><strong>Rung 4 — Why does free-form prompting fail under schema drift and prompt injection?</strong> Because unconstrained token sampling can emit malformed types, drop idempotency fields, or follow untrusted instructions embedded inside tool responses.</li>
            <li><strong>Rung 5 — What hits the physical and information-theoretic floor?</strong> Grammar-constrained FSM decoding enforces exact schema and idempotency keys (0.0% duplicate write risk), shadow sandboxes check post-conditions before commit, and verifiable-reward RL aligns the policy directly with executable pass/fail outcomes.</li>
          </ol>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Interactive Pass^k Reliability &amp; Schema Fuzzing Workbench</h2>
        <p class="sd-lead" id="tb-mode-note">Detecting runtime mode...</p>

        <div class="tb-presets" role="group" aria-label="Tool-use architecture and fault presets">
          {preset_buttons}
        </div>

        <div class="tb-workbench">
          <div class="tb-panel">
            <h3>Architecture, Workflow &amp; Fault Controls</h3>
            <div class="tb-controls">
              <label class="tb-field tb-field--full">
                <span class="tb-label">Execution Architecture</span>
                <select id="tb-arch" class="tb-select">{arch_options}</select>
              </label>
              <label class="tb-field">
                <span class="tb-label">Tool Workflow</span>
                <select id="tb-workflow" class="tb-select">{workflow_options}</select>
              </label>
              <label class="tb-field">
                <span class="tb-label">Fault / Fuzz Profile</span>
                <select id="tb-fault" class="tb-select">{fault_options}</select>
              </label>
              <label class="tb-field">
                <span class="tb-label">Trials (k) <strong id="tb-k-val">{DEFAULT_CONFIG['trials_k']}</strong></span>
                <input id="tb-k" class="tb-range" type="range" min="1" max="16" step="1" value="{DEFAULT_CONFIG['trials_k']}"/>
              </label>
              <label class="tb-field">
                <span class="tb-label">Step Depth <strong id="tb-depth-val">{DEFAULT_CONFIG['step_depth']} steps</strong></span>
                <input id="tb-depth" class="tb-range" type="range" min="2" max="12" step="1" value="{DEFAULT_CONFIG['step_depth']}"/>
              </label>
              <label class="tb-field tb-field--full">
                <span class="tb-label">Baseline Tool Error Rate <strong id="tb-err-val">{DEFAULT_CONFIG['tool_error_rate'] * 100:.0f}%</strong></span>
                <input id="tb-err" class="tb-range" type="range" min="0.00" max="0.35" step="0.01" value="{DEFAULT_CONFIG['tool_error_rate']:.2f}"/>
              </label>
              <label class="tb-check tb-field--full">
                <input id="tb-idemp" type="checkbox"{" checked" if DEFAULT_CONFIG["idempotency_enforced"] else ""}/>
                <span>Enforce Idempotency Keys on Mutating Tool Calls</span>
              </label>
            </div>
          </div>

          <div class="tb-panel">
            <h3>Live Reliability, Fuzzing &amp; Side-Effect Verdict</h3>
            <div id="tb-banner" class="{banner_cls}">
              <strong>{_esc(verd['label'])}</strong> &mdash;
              {_esc(default_sim['architecture']['short_label'])} on {_esc(default_sim['workflow']['short_label'])}
              achieves pass@1 {m['pass_at_1'] * 100:.1f}%, pass^{k_val} {m['pass_hat_k'] * 100:.1f}%, and
              {m['duplicate_side_effect_risk_pct']:.1f}% duplicate side-effect risk.
            </div>

            <div class="tb-metrics">
              <div class="tb-metric">
                <div class="tb-metric__k">pass@1 (p_step^depth)</div>
                <div class="tb-metric__v" id="tb-m-p1">{m['pass_at_1'] * 100:.2f}%</div>
                <div class="tb-metric__sub" id="tb-m-p1-sub">p_step {m['p_step'] * 100:.2f}% ^ {DEFAULT_CONFIG['step_depth']}</div>
              </div>
              <div class="tb-metric">
                <div class="tb-metric__k">pass@k (Any 1 of k)</div>
                <div class="tb-metric__v" id="tb-m-pk">{m['pass_at_k'] * 100:.2f}%</div>
                <div class="tb-metric__sub" id="tb-m-pk-sub">k={k_val} optimistic bound</div>
              </div>
              <div class="tb-metric">
                <div class="tb-metric__k">pass^k (All k Succeed)</div>
                <div class="tb-metric__v" id="tb-m-phk">{m['pass_hat_k'] * 100:.2f}%</div>
                <div class="tb-metric__sub" id="tb-m-phk-sub">Gap vs pass@k: {m['reliability_gap_k'] * 100:.1f} pts</div>
              </div>
              <div class="tb-metric">
                <div class="tb-metric__k">Schema Fuzz Survival</div>
                <div class="tb-metric__v" id="tb-m-fuzz">{m['schema_fuzz_survival_pct']:.1f}%</div>
                <div class="tb-metric__sub" id="tb-m-fuzz-sub">Null/drift stress survival</div>
              </div>
              <div class="tb-metric">
                <div class="tb-metric__k">Duplicate Side-Effect</div>
                <div class="tb-metric__v" id="tb-m-dup">{m['duplicate_side_effect_risk_pct']:.2f}%</div>
                <div class="tb-metric__sub" id="tb-m-dup-sub">Double-charge / write risk</div>
              </div>
              <div class="tb-metric">
                <div class="tb-metric__k">Cost / Verified Task</div>
                <div class="tb-metric__v" id="tb-m-cost">${m['mean_cost_per_verified_task_usd']:.4f}</div>
                <div class="tb-metric__sub" id="tb-m-cost-sub">Verifier precision {m['verifier_reward_precision'] * 100:.1f}%</div>
              </div>
            </div>
          </div>
        </div>

        <div class="tb-charts">
          <div class="tb-chart-card">
            <h3>pass@k vs. pass^k Divergence Curve (k = 1..16 Trials)</h3>
            <div id="tb-passk-host">{initial_passk_svg}</div>
          </div>
          <div class="tb-chart-card">
            <h3>Architecture Reliability (pass^k) &amp; Duplicate Side-Effect Risk</h3>
            <div id="tb-arch-host">{initial_arch_svg}</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Reference Tool-Use Reliability Benchmark Matrix</h2>
        <p class="sd-lead">Six verified production scenarios contrasting naive retries, strict JSON-schema FSMs, idempotent sandboxes, and verifiable-reward RL policies across mutating and read-only workflows.</p>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>Architecture</th>
                <th>Workflow</th>
                <th>Fault Profile</th>
                <th>Idemp.</th>
                <th>pass@1</th>
                <th>pass@8</th>
                <th>pass^8</th>
                <th>Fuzz Surv.</th>
                <th>Dup Risk</th>
                <th>Cost/Task</th>
                <th>Verdict</th>
              </tr>
            </thead>
            <tbody>{preset_rows}</tbody>
          </table>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Signed CI Verification Receipt</h2>
        <p class="sd-lead">Canonical timestamp-free SHA-256 signature verifying {inv_passed}/{inv_total} deterministic tool-use reliability invariants: <code>{_esc(signature)}</code></p>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Invariant</th>
                <th>Status</th>
                <th>Verified Observation</th>
              </tr>
            </thead>
            <tbody>{inv_rows}</tbody>
          </table>
        </div>
        <pre class="tb-pre">PYTHONPATH=src python3 -m ai_jobs.toolbench_lab --write
PYTHONPATH=src python3 -m ai_jobs.toolbench_lab --verify</pre>
      </section>
    </main>

    <script>
    (function() {{
      const PAYLOAD = {payload_json_safe};
      const ARCH_CATALOG = PAYLOAD.architectures;
      const WORKFLOW_CATALOG = PAYLOAD.workflows;
      const FAULT_CATALOG = PAYLOAD.fault_profiles;
      const ARCH_ORDER = PAYLOAD.arch_order;
      const DEFAULT_CONFIG = PAYLOAD.default_config;

      let liveMode = false;

      function round2(v) {{
        return Math.round(Number(v) * 100) / 100;
      }}

      function round4(v) {{
        return Math.round(Number(v) * 10000) / 10000;
      }}

      function evaluateSingleStatic(arch, workflow, fault, trialsK, stepDepth, toolErrorRate, idempotencyEnforced) {{
        const schemaFail = fault.schema_drift_load * workflow.schema_complexity * (1.0 - arch.schema_fuzz_resilience);
        const transientFail = (fault.transient_error_load + toolErrorRate) * (1.0 - arch.transient_retry_resilience);
        const injectionFail = fault.injection_load * (1.0 - arch.injection_defense);

        const pStep = Math.max(
          0.05,
          Math.min(
            0.998,
            arch.base_step_success - workflow.complexity_penalty - schemaFail - transientFail - injectionFail
          )
        );

        const compoundingReliability = Math.pow(pStep, stepDepth);
        const passAt1 = compoundingReliability;
        const passAtK = 1.0 - Math.pow(1.0 - passAt1, trialsK);
        const passHatK = Math.pow(passAt1, trialsK);
        const passHat8 = Math.pow(passAt1, 8);
        const reliabilityGapK = passAtK - passHatK;

        const fuzzProbeLoad = Math.max(0.18, fault.schema_drift_load) * workflow.schema_complexity;
        const schemaFuzzStepSurvival = Math.max(
          0.05,
          Math.min(0.999, 1.0 - fuzzProbeLoad * (1.0 - arch.schema_fuzz_resilience))
        );
        const schemaFuzzSurvivalPct = Math.pow(schemaFuzzStepSurvival, stepDepth) * 100.0;

        let duplicateSideEffectRiskPct = 0.0;
        if (workflow.mutation_side_effect_weight <= 0.0) {{
          duplicateSideEffectRiskPct = 0.0;
        }} else if (idempotencyEnforced && arch.has_strict_schema_fsm) {{
          duplicateSideEffectRiskPct = 0.0;
        }} else {{
          const retryExposure = arch.avg_retries_per_step * (fault.retry_ambiguity_factor + toolErrorRate);
          const idempFactor = idempotencyEnforced ? 0.25 : 1.0;
          const sandboxFactor = arch.has_sandbox_verify ? 0.20 : 1.0;
          const stepDupProb = Math.min(
            0.45,
            workflow.mutation_side_effect_weight * (0.04 + 0.28 * retryExposure) * idempFactor * sandboxFactor
          );
          duplicateSideEffectRiskPct = (1.0 - Math.pow(1.0 - stepDupProb, stepDepth)) * 100.0;
        }}

        const verifierRewardPrecision = Math.max(
          0.35,
          Math.min(
            0.995,
            arch.verifier_base_precision
              - 0.18 * fault.injection_load * (1.0 - arch.injection_defense)
              - 0.12 * fault.schema_drift_load * (1.0 - arch.schema_fuzz_resilience)
          )
        );

        const attemptCostUsd =
          workflow.base_step_cost_usd
          * stepDepth
          * arch.cost_multiplier
          * (1.0 + 0.65 * (fault.transient_error_load + toolErrorRate) * arch.avg_retries_per_step);
        const expectedAttempts = 1.0 / Math.max(0.05, passAt1 * verifierRewardPrecision);
        const remediationCostUsd = (duplicateSideEffectRiskPct / 100.0) * workflow.mutation_side_effect_weight * 1.50;
        const meanCostPerVerifiedTaskUsd = attemptCostUsd * expectedAttempts + remediationCostUsd;

        let verdict = "PASS";
        let verdictLabel = "PASS \u2014 Consistent pass^" + trialsK + " & Safe Mutations";
        let passAll = true;
        if (duplicateSideEffectRiskPct > 5.0) {{
          verdict = "FAIL_SIDE_EFFECT_RISK";
          verdictLabel = "FAIL \u2014 Unbounded Duplicate Side-Effect Risk";
          passAll = false;
        }} else if (passHatK < 0.50) {{
          verdict = "WARN_LOW_PASS_HAT_K";
          verdictLabel = "WARN \u2014 Low pass^" + trialsK + " Consistency";
          passAll = false;
        }} else if (schemaFuzzSurvivalPct < 75.0) {{
          verdict = "WARN_SCHEMA_FRAGILE";
          verdictLabel = "WARN \u2014 Fragile Under Schema Fuzzing";
          passAll = false;
        }}

        return {{
          arch_id: arch.id,
          arch_name: arch.name,
          arch_short: arch.short_label,
          workflow_id: workflow.id,
          workflow_name: workflow.name,
          fault_profile: fault.id,
          fault_name: fault.name,
          p_step: round4(pStep),
          compounding_reliability: round4(compoundingReliability),
          pass_at_1: round4(passAt1),
          pass_at_k: round4(passAtK),
          pass_hat_k: round4(passHatK),
          pass_hat_8: round4(passHat8),
          reliability_gap_k: round4(reliabilityGapK),
          schema_fuzz_survival_pct: round2(schemaFuzzSurvivalPct),
          duplicate_side_effect_risk_pct: round2(duplicateSideEffectRiskPct),
          verifier_reward_precision: round4(verifierRewardPrecision),
          mean_cost_per_verified_task_usd: round4(meanCostPerVerifiedTaskUsd),
          verdict: verdict,
          verdict_label: verdictLabel,
          pass_all: passAll,
        }};
      }}

      function simulateToolbenchStatic(rawCfg) {{
        const cfg = Object.assign({{}}, DEFAULT_CONFIG, rawCfg || {{}});
        const arch = ARCH_CATALOG[cfg.arch_id] || ARCH_CATALOG[DEFAULT_CONFIG.arch_id];
        const workflow = WORKFLOW_CATALOG[cfg.workflow_id] || WORKFLOW_CATALOG[DEFAULT_CONFIG.workflow_id];
        const fault = FAULT_CATALOG[cfg.fault_profile] || FAULT_CATALOG[DEFAULT_CONFIG.fault_profile];
        const trialsK = Number(cfg.trials_k);
        const stepDepth = Number(cfg.step_depth);
        const toolErrorRate = Number(cfg.tool_error_rate);
        const idempotencyEnforced = Boolean(cfg.idempotency_enforced);

        const primary = evaluateSingleStatic(
          arch, workflow, fault, trialsK, stepDepth, toolErrorRate, idempotencyEnforced
        );

        const p1 = primary.pass_at_1;
        const kCurve = [];
        for (let k = 1; k <= 16; k++) {{
          const pk = round4(1.0 - Math.pow(1.0 - p1, k));
          const phk = round4(Math.pow(p1, k));
          kCurve.push({{
            k: k,
            pass_at_k: pk,
            pass_hat_k: phk,
            divergence_gap: round4(pk - phk),
          }});
        }}

        const archComparison = ARCH_ORDER.map((aid) =>
          evaluateSingleStatic(
            ARCH_CATALOG[aid], workflow, fault, trialsK, stepDepth, toolErrorRate, idempotencyEnforced
          )
        );

        return {{
          config: cfg,
          architecture: arch,
          workflow: workflow,
          fault: fault,
          metrics: {{
            p_step: primary.p_step,
            compounding_reliability: primary.compounding_reliability,
            pass_at_1: primary.pass_at_1,
            pass_at_k: primary.pass_at_k,
            pass_hat_k: primary.pass_hat_k,
            pass_hat_8: primary.pass_hat_8,
            reliability_gap_k: primary.reliability_gap_k,
            schema_fuzz_survival_pct: primary.schema_fuzz_survival_pct,
            duplicate_side_effect_risk_pct: primary.duplicate_side_effect_risk_pct,
            verifier_reward_precision: primary.verifier_reward_precision,
            mean_cost_per_verified_task_usd: primary.mean_cost_per_verified_task_usd,
          }},
          verdict: {{
            code: primary.verdict,
            label: primary.verdict_label,
            pass_all: primary.pass_all,
          }},
          k_curve: kCurve,
          arch_comparison: archComparison,
          mode: "static_browser_simulator",
        }};
      }}

      function escHtml(s) {{
        return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
      }}

      function renderPasskCurveSvg(sim) {{
        const w = 720, h = 280;
        const padL = 62, padR = 30, padT = 38, padB = 46;
        const plotW = w - padL - padR;
        const plotH = h - padT - padB;
        const curve = sim.k_curve;
        const activeK = Number(sim.config.trials_k);
        const p1 = Number(sim.metrics.pass_at_1);
        const sx = (k) => padL + ((k - 1) / 15.0) * plotW;
        const sy = (prob) => padT + plotH - Math.max(0.0, Math.min(1.0, prob)) * plotH;

        const out = [
          `<svg class="sd-svg" id="tb-svg-passk" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="pass@k versus pass^k divergence curve across k from 1 to 16 trials">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`,
          `<text x="${{padL}}" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">${{escHtml(sim.architecture.short_label)}} on ${{escHtml(sim.workflow.short_label)}} (${{escHtml(sim.fault.short_label)}}) \u00b7 pass@k (Optimistic) vs. pass^k (Consistency)</text>`
        ];

        for (let step = 0; step < 5; step++) {{
          const frac = step / 4.0;
          const yy = sy(frac);
          out.push(`<line x1="${{padL}}" y1="${{yy.toFixed(1)}}" x2="${{w - padR}}" y2="${{yy.toFixed(1)}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{padL - 8}}" y="${{(yy + 3.5).toFixed(1)}}" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{Math.round(frac * 100)}}%</text>`);
        }}

        [1, 4, 8, 12, 16].forEach((kv) => {{
          const xx = sx(kv);
          out.push(`<line x1="${{xx.toFixed(1)}}" y1="${{padT}}" x2="${{xx.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{xx.toFixed(1)}}" y="${{padT + plotH + 16}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">k=${{kv}}</text>`);
        }});

        const topPts = curve.map((pt) => `${{sx(Number(pt.k)).toFixed(1)}},${{sy(Number(pt.pass_at_k)).toFixed(1)}}`);
        const botPtsRev = curve.slice().reverse().map((pt) => `${{sx(Number(pt.k)).toFixed(1)}},${{sy(Number(pt.pass_hat_k)).toFixed(1)}}`);
        out.push(`<polygon points="${{topPts.concat(botPtsRev).join(" ")}}" fill="var(--peach-soft)" opacity="0.65"/>`);

        out.push(`<line x1="${{padL}}" y1="${{padT}}" x2="${{padL}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        out.push(`<line x1="${{padL}}" y1="${{padT + plotH}}" x2="${{w - padR}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);

        const p1Y = sy(p1);
        out.push(`<line x1="${{padL}}" y1="${{p1Y.toFixed(1)}}" x2="${{w - padR}}" y2="${{p1Y.toFixed(1)}}" stroke="var(--mark-2)" stroke-width="1.3" stroke-dasharray="4 3"/>`);

        const akX = sx(activeK);
        out.push(`<line x1="${{akX.toFixed(1)}}" y1="${{padT}}" x2="${{akX.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--rust)" stroke-width="1.6" stroke-dasharray="4 3"/>`);

        out.push(`<polyline fill="none" stroke="var(--mark-1)" stroke-width="2.2" points="${{topPts.join(" ")}}"/>`);
        const botForward = curve.map((pt) => `${{sx(Number(pt.k)).toFixed(1)}},${{sy(Number(pt.pass_hat_k)).toFixed(1)}}`).join(" ");
        out.push(`<polyline fill="none" stroke="var(--rust)" stroke-width="2.4" points="${{botForward}}"/>`);

        const activePt = curve[Math.max(0, Math.min(curve.length - 1, activeK - 1))];
        const yPk = sy(Number(activePt.pass_at_k));
        const yPhk = sy(Number(activePt.pass_hat_k));
        out.push(`<circle cx="${{akX.toFixed(1)}}" cy="${{yPk.toFixed(1)}}" r="5.5" fill="var(--mark-1)" stroke="var(--paper)" stroke-width="1.5"/>`);
        out.push(`<circle cx="${{akX.toFixed(1)}}" cy="${{yPhk.toFixed(1)}}" r="6" fill="var(--rust)" stroke="var(--paper)" stroke-width="1.5"/>`);

        const lblAnchor = akX > w - padR - 120 ? "end" : "start";
        const lblDx = lblAnchor === "end" ? -8 : 8;
        out.push(`<text x="${{(akX + lblDx).toFixed(1)}}" y="${{Math.max(padT + 12, yPk - 6).toFixed(1)}}" text-anchor="${{lblAnchor}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="700">pass@${{activeK}}: ${{(Number(activePt.pass_at_k) * 100).toFixed(1)}}%</text>`);
        out.push(`<text x="${{(akX + lblDx).toFixed(1)}}" y="${{Math.min(padT + plotH - 6, yPhk + 15).toFixed(1)}}" text-anchor="${{lblAnchor}}" fill="var(--rust)" font-family="var(--font-label)" font-size="10.5" font-weight="700">pass^${{activeK}}: ${{(Number(activePt.pass_hat_k) * 100).toFixed(1)}}%</text>`);

        out.push(`<text x="${{(padL + plotW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Independent Trials (k = 1..16) \u2014 Shaded Band = Optimistic vs. Production Consistency Gap</text>`);
        out.push(`<text x="16" y="${{(padT + plotH / 2).toFixed(1)}}" text-anchor="middle" transform="rotate(-90 16 ${{(padT + plotH / 2).toFixed(1)}})" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Success Probability (%)</text>`);
        out.push("</svg>");
        return out.join("");
      }}

      function renderArchComparisonSvg(sim) {{
        const w = 720, h = 286;
        const padL = 132, padR = 136, padT = 40, padB = 34;
        const plotW = w - padL - padR;
        const plotH = h - padT - padB;
        const rows = sim.arch_comparison;
        const activeAid = sim.architecture.id;
        const trialsK = Number(sim.config.trials_k);
        const rowH = plotH / Math.max(1, rows.length);
        const barH = Math.min(13.0, rowH * 0.34);

        const out = [
          `<svg class="sd-svg" id="tb-svg-arch" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="Architecture reliability pass^k and duplicate side-effect risk comparison">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`,
          `<text x="${{padL}}" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">Architecture Comparison \u00b7 Top Bar = pass^${{trialsK}} Consistency (%) \u00b7 Bottom Bar = Duplicate Side-Effect Risk (%)</text>`
        ];

        for (let step = 0; step < 5; step++) {{
          const frac = step / 4.0;
          const xx = padL + frac * plotW;
          out.push(`<line x1="${{xx.toFixed(1)}}" y1="${{padT}}" x2="${{xx.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{xx.toFixed(1)}}" y="${{padT + plotH + 16}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{Math.round(frac * 100)}}%</text>`);
        }}
        out.push(`<line x1="${{padL}}" y1="${{padT}}" x2="${{padL}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);

        rows.forEach((r, idx) => {{
          const cy = padT + idx * rowH + rowH / 2.0;
          const yTop = cy - barH - 1.5;
          const yBot = cy + 1.5;
          const isActive = r.arch_id === activeAid;
          const phkPct = Number(r.pass_hat_k) * 100.0;
          const dupPct = Number(r.duplicate_side_effect_risk_pct);
          const bwPhk = Math.max(2.0, (phkPct / 100.0) * plotW);
          const bwDup = (dupPct / 100.0) * plotW;

          out.push(`<text x="${{padL - 10}}" y="${{(cy + 4).toFixed(1)}}" text-anchor="end" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="${{isActive ? "700" : "500"}}">${{escHtml(r.arch_short)}}</text>`);
          const fillPhk = isActive ? "var(--rust)" : "var(--mark-1)";
          out.push(`<rect x="${{padL}}" y="${{yTop.toFixed(1)}}" width="${{bwPhk.toFixed(1)}}" height="${{barH.toFixed(1)}}" rx="2.5" fill="${{fillPhk}}"/>`);
          out.push(`<text x="${{(padL + bwPhk + 6).toFixed(1)}}" y="${{(yTop + barH - 2).toFixed(1)}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10" font-weight="${{isActive ? "700" : "500"}}">pass^${{trialsK}} ${{phkPct.toFixed(1)}}%</text>`);

          if (dupPct <= 0.0) {{
            out.push(`<rect x="${{padL + 1}}" y="${{yBot.toFixed(1)}}" width="64" height="${{barH.toFixed(1)}}" rx="2.5" fill="var(--peach-soft)" stroke="var(--line-strong)" stroke-width="0.9"/>`);
            out.push(`<text x="${{padL + 6}}" y="${{(yBot + barH - 2.2).toFixed(1)}}" fill="var(--ink)" font-family="var(--font-label)" font-size="9.5" font-weight="600">0.0% SAFE</text>`);
          }} else {{
            const wDup = Math.max(3.0, bwDup);
            out.push(`<rect x="${{padL}}" y="${{yBot.toFixed(1)}}" width="${{wDup.toFixed(1)}}" height="${{barH.toFixed(1)}}" rx="2.5" fill="var(--hold)"/>`);
            out.push(`<text x="${{(padL + wDup + 6).toFixed(1)}}" y="${{(yBot + barH - 2).toFixed(1)}}" fill="var(--hold)" font-family="var(--font-label)" font-size="10" font-weight="700">Dup Risk ${{dupPct.toFixed(1)}}%</text>`);
          }}
        }});

        out.push("</svg>");
        return out.join("");
      }}

      function readConfig() {{
        return {{
          arch_id: document.getElementById("tb-arch").value,
          workflow_id: document.getElementById("tb-workflow").value,
          fault_profile: document.getElementById("tb-fault").value,
          trials_k: Number(document.getElementById("tb-k").value),
          step_depth: Number(document.getElementById("tb-depth").value),
          tool_error_rate: Number(document.getElementById("tb-err").value),
          idempotency_enforced: Boolean(document.getElementById("tb-idemp").checked),
        }};
      }}

      function syncLabels(cfg) {{
        document.getElementById("tb-k-val").textContent = String(cfg.trials_k);
        document.getElementById("tb-depth-val").textContent = cfg.step_depth + " steps";
        document.getElementById("tb-err-val").textContent = Math.round(cfg.tool_error_rate * 100) + "%";
      }}

      function applyResult(res) {{
        const m = res.metrics;
        const verd = res.verdict;
        const k = Number(res.config.trials_k);

        const banner = document.getElementById("tb-banner");
        banner.className = verd.pass_all ? "tb-banner tb-banner--ok" : "tb-banner tb-banner--warn";
        banner.innerHTML =
          `<strong>${{escHtml(verd.label)}}</strong> \u2014 ` +
          `${{escHtml(res.architecture.short_label)}} on ${{escHtml(res.workflow.short_label)}} ` +
          `achieves pass@1 ${{(Number(m.pass_at_1) * 100).toFixed(1)}}%, ` +
          `pass^${{k}} ${{(Number(m.pass_hat_k) * 100).toFixed(1)}}%, and ` +
          `${{Number(m.duplicate_side_effect_risk_pct).toFixed(1)}}% duplicate side-effect risk.`;

        document.getElementById("tb-m-p1").textContent = (Number(m.pass_at_1) * 100).toFixed(2) + "%";
        document.getElementById("tb-m-p1-sub").textContent =
          `p_step ${{(Number(m.p_step) * 100).toFixed(2)}}% ^ ${{res.config.step_depth}}`;
        document.getElementById("tb-m-pk").textContent = (Number(m.pass_at_k) * 100).toFixed(2) + "%";
        document.getElementById("tb-m-pk-sub").textContent = `k=${{k}} optimistic bound`;
        document.getElementById("tb-m-phk").textContent = (Number(m.pass_hat_k) * 100).toFixed(2) + "%";
        document.getElementById("tb-m-phk-sub").textContent =
          `Gap vs pass@k: ${{(Number(m.reliability_gap_k) * 100).toFixed(1)}} pts`;
        document.getElementById("tb-m-fuzz").textContent = Number(m.schema_fuzz_survival_pct).toFixed(1) + "%";
        document.getElementById("tb-m-dup").textContent = Number(m.duplicate_side_effect_risk_pct).toFixed(2) + "%";
        document.getElementById("tb-m-cost").textContent = "$" + Number(m.mean_cost_per_verified_task_usd).toFixed(4);
        document.getElementById("tb-m-cost-sub").textContent =
          `Verifier precision ${{(Number(m.verifier_reward_precision) * 100).toFixed(1)}}%`;

        document.getElementById("tb-passk-host").innerHTML = renderPasskCurveSvg(res);
        document.getElementById("tb-arch-host").innerHTML = renderArchComparisonSvg(res);
      }}

      function runSimulation() {{
        const cfg = readConfig();
        syncLabels(cfg);
        if (liveMode) {{
          fetch("/api/toolbench/simulate", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(cfg),
          }})
            .then((r) => (r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status))))
            .then((data) => applyResult(data))
            .catch(() => applyResult(simulateToolbenchStatic(cfg)));
        }} else {{
          applyResult(simulateToolbenchStatic(cfg));
        }}
      }}

      ["tb-arch", "tb-workflow", "tb-fault", "tb-k", "tb-depth", "tb-err", "tb-idemp"].forEach((id) => {{
        const el = document.getElementById(id);
        if (el) {{
          el.addEventListener("input", runSimulation);
          el.addEventListener("change", runSimulation);
        }}
      }});

      document.querySelectorAll(".tb-presets .tb-btn").forEach((btn) => {{
        btn.addEventListener("click", () => {{
          document.querySelectorAll(".tb-presets .tb-btn").forEach((b) => b.classList.remove("tb-btn--primary"));
          btn.classList.add("tb-btn--primary");
          document.getElementById("tb-arch").value = btn.dataset.arch;
          document.getElementById("tb-workflow").value = btn.dataset.workflow;
          document.getElementById("tb-fault").value = btn.dataset.fault;
          document.getElementById("tb-idemp").checked = btn.dataset.idemp === "1";
          runSimulation();
        }});
      }});

      fetch("runtime-mode.json")
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          const badge = document.getElementById("tb-mode-badge");
          const note = document.getElementById("tb-mode-note");
          if (badge) badge.textContent = liveMode ? "LIVE API" : "STATIC JS";
          if (note) {{
            note.textContent = liveMode
              ? "Connected to local Python backend (POST /api/toolbench/simulate)."
              : "Running deterministic Python-parity simulator directly in your browser (zero server dependency).";
          }}
        }})
        .catch(() => {{
          liveMode = false;
          const badge = document.getElementById("tb-mode-badge");
          const note = document.getElementById("tb-mode-note");
          if (badge) badge.textContent = "STATIC JS";
          if (note) {{
            note.textContent = "Running deterministic Python-parity simulator directly in your browser (zero server dependency).";
          }}
        }});
    }})();
    </script>
    """

    return body, extra_style


def build_toolbench_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the self-contained ToolBench Pass^k Lab page using build_site.page_shell."""
    body, extra_style = _build_toolbench_body_and_style(receipt=receipt)
    return page_shell(
        "Agentic Tool-Use Pass^k Reliability, Schema Fuzzing & Verifiable-Reward Lab",
        "toolbench-lab",
        body,
        extra_style=extra_style,
    )


def render_toolbench_page(
    nav_fn: Callable[..., str],
    footer_fn: Callable[..., str] | None = None,
    *,
    receipt: dict[str, Any] | None = None,
) -> str:
    """Render the Agentic Tool-Use Pass^k Lab HTML page.

    Supports both:
      - render_toolbench_page(nav_fn, footer_fn)
      - render_toolbench_page(page_shell) when footer_fn is None
    """
    if footer_fn is None:
        return build_toolbench_html(nav_fn, receipt=receipt)

    body, extra_style = _build_toolbench_body_and_style(receipt=receipt)
    try:
        nav_html = nav_fn("toolbench-lab")
    except TypeError:
        nav_html = nav_fn()
    footer_html = footer_fn()

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Agentic Tool-Use Pass^k Reliability, Schema Fuzzing &amp; Verifiable-Reward Lab — AI Jobs · Sense to Silicon</title>
  <link rel="stylesheet" href="kit/tokens.css">
  <link rel="stylesheet" href="kit/boards.css">
  <link rel="stylesheet" href="kit/course.css">
  <link rel="stylesheet" href="kit/site.css">
  <link rel="stylesheet" href="reader.css">
  <style>{extra_style}</style>
</head>
<body>
  {nav_html}
  {body}
  {footer_html}
</body>
</html>
"""
