"""Interactive Multi-Region Active-Active AI Routing, Prefix-Cache Affinity & Fairness Lab page.

Self-contained static + live-API dual-mode workbench:
  - Server-renders 2 theme-aware inline SVGs using site/kit/tokens.css variables
    only (zero hardcoded hex colors, zero external CDN assets):
      (a) Regional GPU Saturation, Prefix-Cache Hit Rate & Failover Flow (5 regions)
      (b) Policy Comparison: p99 TTFT (ms) vs. Jain's Fairness Index (5 policies)
  - Includes plain-language Everyday Mental Model and 5-Rung Why-Ladder.
  - Probes runtime-mode.json first: on live workbench_server.py calls
    POST /api/multiregion/simulate; on static GitHub Pages runs an exact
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

from ai_jobs.multiregion_lab import (
    DEFAULT_CONFIG,
    POLICY_CATALOG,
    POLICY_ORDER,
    REGION_CATALOG,
    REGION_ORDER,
    RTT_MS,
    SCENARIO_CATALOG,
    SCENARIO_ORDER,
    load_or_run_receipt,
    simulate_multiregion,
)


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def _render_regions_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware Regional Saturation, Prefix-Cache Hit Rate & Failover Flow SVG."""
    w, h = 720, 290
    pad_l, pad_r, pad_t, pad_b = 118, 128, 42, 34
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    regions = sim["regions"]
    n = len(regions)
    row_h = plot_h / max(1, n)
    bar_h = min(13.0, row_h * 0.30)

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="mr-svg-regions" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="Regional GPU saturation, prefix-cache hit rate, and failover flow across 5 regions">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
        (
            f'<text x="{pad_l}" y="22" fill="var(--ink)" font-family="var(--font-label)" '
            f'font-size="11" font-weight="600">5-Region GPU Saturation (Top Bar) &amp; Prefix-Cache Hit Rate (Bottom Bar) &middot; '
            f'{_esc(sim["policy"]["short_label"])} / {_esc(sim["scenario"]["short_label"])}</text>'
        ),
    ]

    # Vertical 0..100% gridlines
    for step in range(5):
        pct = step * 25
        xx = pad_l + (pct / 100.0) * plot_w
        parts.append(
            f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{pad_t + plot_h}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{xx:.1f}" y="{pad_t + plot_h + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{pct}%</text>'
        )

    parts.append(
        f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + plot_h}" '
        f'stroke="var(--line-strong)" stroke-width="1.5"/>'
    )

    for idx, reg in enumerate(regions):
        y_top = pad_t + idx * row_h + 6.0
        sat = float(reg["saturation_pct"])
        hit = float(reg["prefix_hit_rate_pct"])
        shed = float(reg["shed_rps"])
        fout = float(reg["failover_out_rps"])
        fin = float(reg["failover_in_rps"])

        sat_w = max(2.0, (min(100.0, sat) / 100.0) * plot_w)
        hit_w = max(2.0, (min(100.0, hit) / 100.0) * plot_w)
        sat_fill = "var(--hold)" if (sat >= 95.0 or shed > 0.0) else "var(--rust)"

        eu_tag = " [EU]" if reg["is_eu"] else ""
        parts.append(
            f'<text x="{pad_l - 10}" y="{y_top + bar_h + 2:.1f}" text-anchor="end" '
            f'fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">'
            f'{_esc(reg["region_short"])}{eu_tag}</text>'
        )

        # Saturation bar
        parts.append(
            f'<rect x="{pad_l}" y="{y_top:.1f}" width="{sat_w:.1f}" height="{bar_h:.1f}" '
            f'rx="2.5" fill="{sat_fill}"/>'
        )
        # Prefix-cache hit rate bar
        parts.append(
            f'<rect x="{pad_l}" y="{y_top + bar_h + 3.0:.1f}" width="{hit_w:.1f}" height="{bar_h:.1f}" '
            f'rx="2.5" fill="var(--mark-2)"/>'
        )

        # Right-side failover / shed summary badge
        if shed > 0.5:
            flow_note = f"SHED {shed:.0f} RPS"
            note_fill = "var(--hold)"
        elif fout > 1.0:
            flow_note = f"OUT -{fout:.0f} RPS"
            note_fill = "var(--rust)"
        elif fin > 1.0:
            flow_note = f"IN +{fin:.0f} RPS"
            note_fill = "var(--mark-1)"
        else:
            flow_note = "LOCAL"
            note_fill = "var(--muted)"

        parts.append(
            f'<text x="{pad_l + plot_w + 8}" y="{y_top + bar_h - 1.5:.1f}" fill="var(--ink)" '
            f'font-family="var(--font-label)" font-size="10" font-weight="600">'
            f'Sat {sat:.0f}% &middot; Hit {hit:.0f}%</text>'
        )
        parts.append(
            f'<text x="{pad_l + plot_w + 8}" y="{y_top + bar_h * 2 + 1.5:.1f}" fill="{note_fill}" '
            f'font-family="var(--font-label)" font-size="9.5" font-weight="700">{_esc(flow_note)}</text>'
        )

    # Legend
    parts.append(
        f'<rect x="{pad_l}" y="{h - 14}" width="10" height="8" rx="2" fill="var(--rust)"/>'
        f'<text x="{pad_l + 14}" y="{h - 6.5}" fill="var(--muted)" font-family="var(--font-label)" font-size="10">GPU Saturation %</text>'
        f'<rect x="{pad_l + 116}" y="{h - 14}" width="10" height="8" rx="2" fill="var(--mark-2)"/>'
        f'<text x="{pad_l + 130}" y="{h - 6.5}" fill="var(--muted)" font-family="var(--font-label)" font-size="10">Prefix-Cache Hit %</text>'
        f'<rect x="{pad_l + 242}" y="{h - 14}" width="10" height="8" rx="2" fill="var(--hold)"/>'
        f'<text x="{pad_l + 256}" y="{h - 6.5}" fill="var(--muted)" font-family="var(--font-label)" font-size="10">Saturated / 429 Shed</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _render_policy_pareto_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware Policy Comparison SVG (p99 TTFT ms vs. Jain's Fairness Index)."""
    w, h = 720, 280
    pad_l, pad_r, pad_t, pad_b = 68, 34, 38, 48
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    rows = sim["policy_comparison"]
    active_pid = sim["policy"]["id"]
    slo_ms = float(sim["latency"]["ttft_slo_ms"])

    max_p99 = max([slo_ms * 1.15, 450.0] + [float(r["p99_ttft_ms"]) * 1.12 for r in rows])
    min_j = min([0.65] + [max(0.45, float(r["jains_fairness_index"]) - 0.05) for r in rows])
    max_j = 1.02

    def sx(p99: float) -> float:
        return pad_l + (p99 / max_p99) * plot_w

    def sy(jain: float) -> float:
        return pad_t + plot_h - ((jain - min_j) / max(1e-6, max_j - min_j)) * plot_h

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="mr-svg-policies" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="Policy comparison of p99 TTFT latency versus Jains fairness index">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
        (
            f'<text x="{pad_l}" y="21" fill="var(--ink)" font-family="var(--font-label)" '
            f'font-size="11" font-weight="600">Policy Tradeoff Frontier: p99 TTFT (ms) vs. Jain\'s Fairness Index &middot; '
            f'Upper-Left = Fastest &amp; Fairest</text>'
        ),
    ]

    # Gridlines
    for step in range(5):
        frac = step / 4.0
        yv = min_j + (max_j - min_j) * frac
        yy = sy(yv)
        parts.append(
            f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{w - pad_r}" y2="{yy:.1f}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{pad_l - 8}" y="{yy + 3.5:.1f}" text-anchor="end" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{yv:.2f}</text>'
        )

        xv = max_p99 * frac
        xx = sx(xv)
        parts.append(
            f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{pad_t + plot_h}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{xx:.1f}" y="{pad_t + plot_h + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{xv:.0f} ms</text>'
        )

    # SLO vertical reference line
    slo_x = sx(slo_ms)
    if pad_l < slo_x < w - pad_r:
        parts.append(
            f'<line x1="{slo_x:.1f}" y1="{pad_t}" x2="{slo_x:.1f}" y2="{pad_t + plot_h}" '
            f'stroke="var(--hold)" stroke-width="1.8" stroke-dasharray="5 4"/>'
        )
        slo_anchor = "end" if slo_x > w - pad_r - 110 else "start"
        slo_dx = -6 if slo_anchor == "end" else 6
        parts.append(
            f'<text x="{slo_x + slo_dx:.1f}" y="{pad_t + 14}" text-anchor="{slo_anchor}" '
            f'fill="var(--hold)" font-family="var(--font-label)" font-size="10.5" font-weight="700">'
            f'TTFT SLO: {slo_ms:.0f} ms</text>'
        )

    # Axes
    parts.append(
        f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + plot_h}" '
        f'stroke="var(--line-strong)" stroke-width="1.5"/>'
    )
    parts.append(
        f'<line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{w - pad_r}" y2="{pad_t + plot_h}" '
        f'stroke="var(--line-strong)" stroke-width="1.5"/>'
    )

    # Points for 5 policies
    ordered = sorted(rows, key=lambda r: float(r["p99_ttft_ms"]))
    for idx, r in enumerate(ordered):
        cx = sx(float(r["p99_ttft_ms"]))
        cy = sy(float(r["jains_fairness_index"]))
        is_active = r["policy_id"] == active_pid
        is_fail = str(r["verdict_code"]).startswith("FAIL")
        fill = "var(--hold)" if is_fail else ("var(--rust)" if is_active else "var(--mark-1)")
        radius = 8.0 if is_active else 6.0

        if is_active:
            parts.append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="13" fill="none" '
                f'stroke="var(--rust)" stroke-width="2" stroke-dasharray="3 2"/>'
            )
        parts.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{radius}" fill="{fill}" '
            f'stroke="var(--paper)" stroke-width="1.5"/>'
        )
        ly = cy - 12 if idx % 2 == 0 else cy + 18
        ly = max(pad_t + 14, min(pad_t + plot_h - 6, ly))
        anchor = "end" if cx > w - pad_r - 115 else "start"
        lx = cx - 10 if anchor == "end" else cx + 10
        suffix = f" ({r['verdict_code']})" if is_fail else ""
        parts.append(
            f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" '
            f'fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" '
            f'font-weight="{"700" if is_active else "500"}">{_esc(r["policy_short"])}{_esc(suffix)}</text>'
        )

    parts.append(
        f'<text x="{pad_l + plot_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Global p99 TTFT (ms) — Lower is Faster</text>'
    )
    parts.append(
        f'<text x="16" y="{pad_t + plot_h / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 16 {pad_t + plot_h / 2:.1f})" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Jain\'s Fairness Index (0..1)</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _build_body_and_style(receipt: dict[str, Any] | None = None) -> tuple[str, str]:
    receipt_data = receipt if receipt is not None else load_or_run_receipt()
    default_sim = receipt_data.get("default_simulation") or simulate_multiregion(DEFAULT_CONFIG)
    benchmarks = receipt_data.get("benchmarks") or []
    invariants = receipt_data.get("invariants") or []
    inv_passed = int(receipt_data.get("invariants_passed", 0))
    inv_total = int(receipt_data.get("invariants_total", 8))
    signature = str(receipt_data.get("signature", "unverified"))

    payload_json_safe = json.dumps(
        {
            "policies": POLICY_CATALOG,
            "regions": REGION_CATALOG,
            "scenarios": SCENARIO_CATALOG,
            "rtt_ms": RTT_MS,
            "policy_order": list(POLICY_ORDER),
            "region_order": list(REGION_ORDER),
            "scenario_order": list(SCENARIO_ORDER),
            "default_config": DEFAULT_CONFIG,
        }
    ).replace("</", "<\\/")

    preset_defs = [
        ("drf_tenant_fair_affinity", "steady_global", 1200, 0.65, 0.25, "Steady / DRF-Fair Affinity"),
        ("prefix_cache_affinity", "steady_global", 1200, 0.75, 0.25, "High Prefix / Affinity"),
        ("drf_tenant_fair_affinity", "us_east_brownout", 1200, 0.65, 0.25, "US-East Brownout / DRF"),
        ("nearest_geo", "us_east_brownout", 1200, 0.65, 0.25, "US-East Brownout / Nearest-Geo"),
        ("drf_tenant_fair_affinity", "eu_sovereignty_lock", 1200, 0.65, 0.25, "EU Lock / DRF (100% GDPR)"),
        ("round_robin_active", "eu_sovereignty_lock", 1200, 0.65, 0.25, "EU Lock / Round-Robin (FAIL)"),
        ("drf_tenant_fair_affinity", "whale_tenant_burst", 1200, 0.65, 0.50, "Whale Burst / DRF Fair"),
    ]
    preset_buttons = "".join(
        f'<button type="button" class="mr-btn{" mr-btn--primary" if (p == DEFAULT_CONFIG["policy_id"] and s == DEFAULT_CONFIG["scenario_id"]) else ""}" '
        f'data-policy="{_esc(p)}" data-scenario="{_esc(s)}" data-rps="{rps}" data-prefix="{pr:.2f}" data-whale="{wh:.2f}">{_esc(lbl)}</button>'
        for p, s, rps, pr, wh, lbl in preset_defs
    )

    policy_options = "".join(
        f'<option value="{_esc(pid)}"{" selected" if pid == DEFAULT_CONFIG["policy_id"] else ""}>{_esc(POLICY_CATALOG[pid]["name"])}</option>'
        for pid in POLICY_ORDER
    )
    scenario_options = "".join(
        f'<option value="{_esc(sid)}"{" selected" if sid == DEFAULT_CONFIG["scenario_id"] else ""}>{_esc(SCENARIO_CATALOG[sid]["name"])}</option>'
        for sid in SCENARIO_ORDER
    )

    bench_rows = "".join(
        f"<tr>"
        f"<td><strong>{_esc(b['policy_name'])}</strong></td>"
        f"<td>{_esc(b['scenario_name'])}</td>"
        f"<td>{b['p50_ttft_ms']:.1f} / {b['p95_ttft_ms']:.1f} / <strong>{b['p99_ttft_ms']:.1f} ms</strong></td>"
        f"<td>{b['prefix_cache_hit_rate_pct']:.1f}%</td>"
        f"<td>{b['jains_fairness_index']:.4f}</td>"
        f"<td>{b['eu_gdpr_compliance_pct']:.1f}%</td>"
        f"<td>{b['shed_429_rate_pct']:.2f}%</td>"
        f"<td>${b['cost_per_1m_tokens_usd']:.3f}</td>"
        f"<td><code>{_esc(b['verdict'])}</code></td>"
        f"</tr>"
        for b in benchmarks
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

    initial_regions_svg = _render_regions_svg(default_sim)
    initial_policies_svg = _render_policy_pareto_svg(default_sim)
    lat = default_sim["latency"]
    cache = default_sim["cache"]
    fair = default_sim["fairness"]
    sov = default_sim["sovereignty"]
    cap = default_sim["capacity_cost"]
    verd = default_sim["verdict"]
    banner_cls = "mr-banner mr-banner--ok" if verd["pass_all"] else "mr-banner mr-banner--warn"

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .mr-wrap, .mr-wrap * { box-sizing:border-box; }
    .mr-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .mr-presets { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
    .mr-btn { display:inline-block; padding:9px 13px; border-radius:var(--radius-mark); font:600 12px/1.15 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .mr-btn:hover { border-color:var(--rust); }
    .mr-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .mr-btn--primary:hover { opacity:0.92; }
    .mr-workbench { display:grid; grid-template-columns:minmax(0,0.95fr) minmax(0,1.25fr); gap:16px; align-items:start; }
    .mr-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .mr-panel h3 { margin:0 0 10px; font:600 15px/1.3 var(--font-display); color:var(--ink); }
    .mr-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .mr-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .mr-field--wide { grid-column:1 / -1; }
    .mr-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .mr-label strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .mr-select { width:100%; max-width:100%; padding:7px 9px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); font:500 13px/1.25 var(--font-body); }
    .mr-range { width:100%; max-width:100%; accent-color:var(--rust); cursor:pointer; }
    .mr-banner { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--line); font-size:14px; line-height:1.45; color:var(--ink); margin-bottom:12px; }
    .mr-banner--ok { border-left:4px solid var(--rust); background:var(--peach-soft); }
    .mr-banner--warn { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .mr-metrics { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .mr-metric { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .mr-metric__k { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .mr-metric__v { font:700 15.5px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:3px; overflow-wrap:anywhere; }
    .mr-metric__sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .mr-charts { display:grid; grid-template-columns:1fr; gap:14px; margin-top:14px; }
    .mr-chart-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px; min-width:0; }
    .mr-chart-card h3 { margin:0 0 8px; font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .mr-ladder { display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:10px; margin-top:10px; }
    .mr-rung { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px; }
    .mr-rung__n { font:700 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.06em; color:var(--rust); }
    .mr-rung p { margin:5px 0 0; font-size:13px; line-height:1.45; color:var(--ink); }
    .mr-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:8px 0 0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    @media (max-width:960px) {
      .mr-ladder { grid-template-columns:1fr; }
    }
    @media (max-width:860px) {
      .mr-workbench { grid-template-columns:1fr; }
    }
    @media (max-width:640px) {
      .mr-controls, .mr-metrics { grid-template-columns:1fr; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Multi-Region Active-Active AI Routing</span>
            <span class="ev-pill">5 Policies &middot; 5 GPU Regions &middot; 4 Failure Scenarios</span>
          </div>
          <h1>Multi-Region Active-Active AI Routing, Prefix-Cache Affinity &amp; Fairness Lab</h1>
          <p class="sd-hero__ans">Compare Nearest-Geo DNS, Global Round-Robin, Prefix-Cache Affinity, Latency-SLO Hedged, and DRF Tenant-Fair Affinity across Virginia, Oregon, Frankfurt, Tokyo, and Mumbai. Measure p50/p95/p99 TTFT, prefix-cache hit rates, Jain's fairness under whale bursts, EU GDPR residency compliance, brownout 429 shedding, and $/1M-token serving cost.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#multiregion-lab">Launch Simulator</a>
            <a class="sd-btn" href="roofline.html">Serving Roofline</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>5 Regions</strong><span>US-E, US-W, EU, TYO, MUM</span></div>
          <div class="sd-stat"><strong id="mr-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{inv_passed}/{inv_total} Pass</strong><span>CI Physics Invariants</span></div>
          <div class="sd-stat"><strong><code>{_esc(signature[:10])}</code></strong><span>Receipt SHA-256</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap mr-wrap" id="multiregion-lab">
      <section class="sd-sec">
        <div class="sd-card" style="border-left:4px solid var(--rust);">
          <div class="ev-pills"><span class="ev-pill ev-pill--rust">Everyday Mental Model</span></div>
          <h3>Five Kitchens, Warm Prep Stations, and One Loud Catering Order</h3>
          <p>Running a global AI service across five GPU regions is like operating five city kitchens. Sending every diner to a random kitchen (Round-Robin) forces cooks to re-chop the same base ingredients from scratch on every ticket (cold prefix caches) and accidentally ships European orders across the ocean (breaking EU residency rules). Prefix-cache affinity keeps repeat menus at the kitchen whose prep station is already warm, while Dominant Resource Fairness (DRF) puts one huge catering order (a whale tenant burst) in its own quota lane so regular tables still get served on time. When Virginia loses power (a regional brownout), headroom-aware failover shifts overflow to Oregon without spilling Frankfurt's regulated orders.</p>
          <p class="sd-strip" style="margin-top:6px;"><strong>Plain Rule:</strong> Route by prefix hash inside each sovereign region first, reserve failover headroom for brownouts, and enforce per-tenant DRF quotas so one noisy customer cannot starve the fleet.</p>
        </div>
      </section>

      <section class="sd-sec">
        <div class="sd-card">
          <div class="ev-pills"><span class="ev-pill">5-Rung Why-Ladder</span></div>
          <h3>Why Naive Global Load Balancing Fails on LLM Inference</h3>
          <div class="mr-ladder">
            <div class="mr-rung">
              <div class="mr-rung__n">Rung 1 &middot; Symptom</div>
              <p>Why did p99 TTFT and GPU spend double after switching to global Round-Robin? Because requests stopped hitting warm KV prefix caches and paid trans-oceanic fiber RTT.</p>
            </div>
            <div class="mr-rung">
              <div class="mr-rung__n">Rung 2 &middot; Mechanism</div>
              <p>Why does spraying requests across 5 regions destroy cache hits? Because KV prefix blocks live in local HBM/DRAM; splitting the same system prompt across 5 clusters cuts hit rate by ~5x.</p>
            </div>
            <div class="mr-rung">
              <div class="mr-rung__n">Rung 3 &middot; Contention</div>
              <p>Why do standard users still stall during a whale burst even with sticky affinity? Because FIFO queues let a single high-RPS tenant monopolize prefill slots, collapsing Jain's fairness index.</p>
            </div>
            <div class="mr-rung">
              <div class="mr-rung__n">Rung 4 &middot; Policy Boundary</div>
              <p>Why can't brownout failover simply dump overflow into any idle region? Because EU GDPR sovereignty locks European prompts inside Frankfurt; cross-border spillover is a hard compliance failure.</p>
            </div>
            <div class="mr-rung">
              <div class="mr-rung__n">Rung 5 &middot; First Principles</div>
              <p>Speed-of-light fiber RTT, HBM KV-cache locality, queueing convexity near 100% saturation, and legal residency fences force a coupled design: sovereign prefix affinity + headroom failover + DRF quotas.</p>
            </div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Interactive Multi-Region Routing &amp; Fairness Workbench</h2>
        <p class="sd-lead" id="mr-mode-note">Detecting runtime mode...</p>

        <div class="mr-presets" role="group" aria-label="Multi-region routing presets">
          {preset_buttons}
        </div>

        <div class="mr-workbench">
          <div class="mr-panel">
            <h3>Routing Policy, Scenario &amp; Load Controls</h3>
            <div class="mr-controls">
              <label class="mr-field mr-field--wide">
                <span class="mr-label">Routing Policy</span>
                <select id="mr-policy" class="mr-select">{policy_options}</select>
              </label>
              <label class="mr-field mr-field--wide">
                <span class="mr-label">Failure / Load Scenario</span>
                <select id="mr-scenario" class="mr-select">{scenario_options}</select>
              </label>
              <label class="mr-field">
                <span class="mr-label">Global Traffic <strong id="mr-rps-val">{DEFAULT_CONFIG['total_rps']:,} RPS</strong></span>
                <input id="mr-rps" class="mr-range" type="range" min="50" max="4000" step="50" value="{DEFAULT_CONFIG['total_rps']}"/>
              </label>
              <label class="mr-field">
                <span class="mr-label">Shared Prefix Ratio <strong id="mr-prefix-val">{int(round(DEFAULT_CONFIG['shared_prefix_ratio'] * 100))}%</strong></span>
                <input id="mr-prefix" class="mr-range" type="range" min="0.00" max="0.95" step="0.05" value="{DEFAULT_CONFIG['shared_prefix_ratio']:.2f}"/>
              </label>
              <label class="mr-field">
                <span class="mr-label">Whale Traffic Share <strong id="mr-whale-val">{int(round(DEFAULT_CONFIG['whale_traffic_share'] * 100))}%</strong></span>
                <input id="mr-whale" class="mr-range" type="range" min="0.05" max="0.85" step="0.05" value="{DEFAULT_CONFIG['whale_traffic_share']:.2f}"/>
              </label>
              <label class="mr-field">
                <span class="mr-label">TTFT SLO Target <strong id="mr-slo-val">{DEFAULT_CONFIG['ttft_slo_ms']} ms</strong></span>
                <input id="mr-slo" class="mr-range" type="range" min="150" max="1500" step="25" value="{DEFAULT_CONFIG['ttft_slo_ms']}"/>
              </label>
              <label class="mr-field mr-field--wide">
                <span class="mr-label">Failover Headroom Reserve <strong id="mr-headroom-val">{DEFAULT_CONFIG['failover_headroom_pct']}%</strong></span>
                <input id="mr-headroom" class="mr-range" type="range" min="10" max="50" step="5" value="{DEFAULT_CONFIG['failover_headroom_pct']}"/>
              </label>
            </div>
          </div>

          <div class="mr-panel">
            <h3>Live Global TTFT, Fairness, GDPR &amp; Cost Verdict</h3>
            <div id="mr-banner" class="{banner_cls}">
              <strong>{_esc(verd['label'])}</strong> &mdash;
              {_esc(default_sim['policy']['name'])} under {_esc(default_sim['scenario']['name'])}:
              p95 TTFT {lat['p95_ttft_ms']:.1f} ms (SLO {lat['ttft_slo_ms']:.0f} ms), Jain's {fair['jains_fairness_index']:.4f}, EU GDPR {sov['eu_gdpr_compliance_pct']:.1f}%.
            </div>

            <div class="mr-metrics">
              <div class="mr-metric">
                <div class="mr-metric__k">Global TTFT (p50 / p95 / p99)</div>
                <div class="mr-metric__v" id="mr-m-ttft">{lat['p95_ttft_ms']:.1f} ms</div>
                <div class="mr-metric__sub" id="mr-m-ttft-sub">p50 {lat['p50_ttft_ms']:.1f} &middot; p99 {lat['p99_ttft_ms']:.1f} ms (RTT {lat['avg_rtt_ms']:.1f} ms)</div>
              </div>
              <div class="mr-metric">
                <div class="mr-metric__k">Prefix-Cache Hit Rate</div>
                <div class="mr-metric__v" id="mr-m-cache">{cache['prefix_cache_hit_rate_pct']:.1f}%</div>
                <div class="mr-metric__sub" id="mr-m-cache-sub">Prefill saved {cache['prefill_compute_savings_pct']:.1f}% &middot; X-region {cache['cross_region_traffic_pct']:.1f}%</div>
              </div>
              <div class="mr-metric">
                <div class="mr-metric__k">Jain's Fairness Index</div>
                <div class="mr-metric__v" id="mr-m-jain">{fair['jains_fairness_index']:.4f}</div>
                <div class="mr-metric__sub" id="mr-m-jain-sub">Whale {fair['whale_service_ratio']:.2f}x vs Std {fair['standard_service_ratio']:.2f}x</div>
              </div>
              <div class="mr-metric">
                <div class="mr-metric__k">EU GDPR Residency</div>
                <div class="mr-metric__v" id="mr-m-gdpr">{sov['eu_gdpr_compliance_pct']:.1f}%</div>
                <div class="mr-metric__sub" id="mr-m-gdpr-sub">{sov['eu_gdpr_violations']} RPS violations</div>
              </div>
              <div class="mr-metric">
                <div class="mr-metric__k">429 Shed / Max Sat</div>
                <div class="mr-metric__v" id="mr-m-shed">{cap['shed_429_rate_pct']:.2f}%</div>
                <div class="mr-metric__sub" id="mr-m-shed-sub">Peak GPU sat {cap['max_region_saturation_pct']:.1f}% &middot; Served {cap['served_total_rps']:.0f} RPS</div>
              </div>
              <div class="mr-metric">
                <div class="mr-metric__k">Effective Cost / 1M Tok</div>
                <div class="mr-metric__v" id="mr-m-cost">${cap['cost_per_1m_tokens_usd']:.3f}</div>
                <div class="mr-metric__sub" id="mr-m-cost-sub">Prefill {lat['prefill_ms']:.1f} ms avg</div>
              </div>
            </div>
          </div>
        </div>

        <div class="mr-charts">
          <div class="mr-chart-card">
            <h3>Regional GPU Saturation, Prefix-Cache Hit Rate &amp; Failover Flow (5 Regions)</h3>
            <div id="mr-regions-host">{initial_regions_svg}</div>
          </div>
          <div class="mr-chart-card">
            <h3>Policy Comparison: p99 TTFT (ms) vs. Jain's Fairness Index (All 5 Policies)</h3>
            <div id="mr-policies-host">{initial_policies_svg}</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Reference Multi-Region Routing Benchmark Matrix</h2>
        <p class="sd-lead">Verified baseline profiles across steady global load, US-East 60% GPU brownout, EU GDPR sovereignty lock, and whale tenant bursts.</p>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>Policy</th>
                <th>Scenario</th>
                <th>TTFT (p50 / p95 / p99)</th>
                <th>Cache Hit</th>
                <th>Jain's Index</th>
                <th>EU GDPR</th>
                <th>429 Shed</th>
                <th>$/1M Tok</th>
                <th>Verdict</th>
              </tr>
            </thead>
            <tbody>{bench_rows}</tbody>
          </table>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Signed CI Verification Receipt</h2>
        <p class="sd-lead">Canonical timestamp-free SHA-256 signature verifying {inv_passed}/{inv_total} deterministic multi-region routing invariants: <code>{_esc(signature)}</code></p>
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
        <pre class="mr-pre">PYTHONPATH=src python3 -m ai_jobs.multiregion_lab --write
PYTHONPATH=src python3 -m ai_jobs.multiregion_lab --verify</pre>
      </section>
    </main>

    <script>
    (function() {{
      const PAYLOAD = {payload_json_safe};
      const POLICY_CATALOG = PAYLOAD.policies;
      const REGION_CATALOG = PAYLOAD.regions;
      const SCENARIO_CATALOG = PAYLOAD.scenarios;
      const RTT_MS = PAYLOAD.rtt_ms;
      const POLICY_ORDER = PAYLOAD.policy_order;
      const REGION_ORDER = PAYLOAD.region_order;
      const DEFAULT_CONFIG = PAYLOAD.default_config;

      let liveMode = false;

      function round2(v) {{
        return Math.round(Number(v) * 100) / 100;
      }}

      function round4(v) {{
        return Math.round(Number(v) * 10000) / 10000;
      }}

      function evaluatePolicyStatic(policy, scenario, totalRps, sharedPrefixRatio, whaleTrafficShare, ttftSloMs, failoverHeadroomPct) {{
        const rawDemand = {{}};
        let effectiveTotalRps = 0.0;
        REGION_ORDER.forEach((rid) => {{
          const d = totalRps * REGION_CATALOG[rid].demand_share * scenario.demand_mults[rid];
          rawDemand[rid] = d;
          effectiveTotalRps += d;
        }});

        const prelimHit = Math.min(0.95, sharedPrefixRatio * policy.prefix_locality_factor * 0.95);
        const capGain = 1.0 + 0.45 * prelimHit;
        const hedgeDiv = 1.0 + policy.hedging_overhead;

        const effCap = {{}};
        const softCap = {{}};
        const softMult = Math.max(0.50, Math.min(0.90, 1.0 - failoverHeadroomPct / 100.0));
        let totalEffCap = 0.0;
        REGION_ORDER.forEach((rid) => {{
          effCap[rid] = REGION_CATALOG[rid].capacity_rps * scenario.capacity_mults[rid] * capGain / hedgeDiv;
          softCap[rid] = effCap[rid] * softMult;
          totalEffCap += effCap[rid];
        }});

        const flow = {{}};
        REGION_ORDER.forEach((src) => {{
          flow[src] = {{}};
          REGION_ORDER.forEach((dst) => {{ flow[src][dst] = 0.0; }});
        }});

        const euLocked = Boolean(scenario.eu_sovereignty_enforced);
        const respectsEu = Boolean(policy.respects_eu_sovereignty);

        if (policy.id === "round_robin_active") {{
          const denom = Math.max(1e-6, totalEffCap);
          REGION_ORDER.forEach((src) => {{
            const dem = rawDemand[src];
            REGION_ORDER.forEach((dst) => {{
              flow[src][dst] = dem * (effCap[dst] / denom);
            }});
          }});
        }} else {{
          const regionLoad = {{}};
          const overflow = {{}};
          REGION_ORDER.forEach((rid) => {{ regionLoad[rid] = 0.0; overflow[rid] = 0.0; }});

          REGION_ORDER.forEach((src) => {{
            const dem = rawDemand[src];
            const isEuSrc = Boolean(REGION_CATALOG[src].is_eu);
            if (isEuSrc && euLocked && respectsEu) {{
              flow[src][src] = dem;
              regionLoad[src] += dem;
              overflow[src] = 0.0;
            }} else {{
              const localLimit = policy.id === "nearest_geo" ? effCap[src] : softCap[src];
              const placed = Math.min(dem, localLimit);
              flow[src][src] = placed;
              regionLoad[src] += placed;
              overflow[src] = Math.max(0.0, dem - placed);
            }}
          }});

          const spillEff = Number(policy.failover_spill_efficiency);
          REGION_ORDER.forEach((src) => {{
            const remTotal = overflow[src];
            if (remTotal <= 0.0) return;
            let spillable = remTotal * spillEff;
            const unspillable = remTotal - spillable;

            const peers = REGION_ORDER.filter((d) => d !== src).sort((a, b) => RTT_MS[src][a] - RTT_MS[src][b]);
            for (let i = 0; i < peers.length; i++) {{
              const dst = peers[i];
              if (spillable <= 0.0) break;
              if (euLocked && respectsEu && REGION_CATALOG[dst].is_eu && !REGION_CATALOG[src].is_eu) {{
                continue;
              }}
              const avail = Math.max(0.0, effCap[dst] - regionLoad[dst]);
              if (avail <= 0.0) continue;
              const moved = Math.min(spillable, avail);
              flow[src][dst] += moved;
              regionLoad[dst] += moved;
              spillable -= moved;
            }}

            const leftover = spillable + unspillable;
            if (leftover > 0.0) {{
              flow[src][src] += leftover;
              regionLoad[src] += leftover;
            }}
          }});
        }}

        const routedIn = {{}};
        const servedRps = {{}};
        const shedRps = {{}};
        const rawUtil = {{}};
        const qMs = {{}};
        let totalServedRps = 0.0;
        let totalShedRps = 0.0;
        let sumSatFrac = 0.0;

        REGION_ORDER.forEach((dst) => {{
          let rin = 0.0;
          REGION_ORDER.forEach((src) => {{ rin += flow[src][dst]; }});
          routedIn[dst] = rin;
          const cap = Math.max(1e-6, effCap[dst]);
          const uRaw = rin / cap;
          rawUtil[dst] = uRaw;
          servedRps[dst] = Math.min(rin, cap);
          shedRps[dst] = Math.max(0.0, rin - cap);
          totalServedRps += servedRps[dst];
          totalShedRps += shedRps[dst];
          sumSatFrac += Math.min(1.0, uRaw);
          const uQ = Math.min(0.96, uRaw);
          qMs[dst] = 28.0 * (uQ / (1.0 - uQ));
        }});

        const shed429RatePct = (totalShedRps / Math.max(1e-6, effectiveTotalRps)) * 100.0;

        let localRps = 0.0;
        let weightedRtt = 0.0;
        REGION_ORDER.forEach((s) => {{
          localRps += flow[s][s];
          REGION_ORDER.forEach((d) => {{ weightedRtt += flow[s][d] * RTT_MS[s][d]; }});
        }});
        const localFrac = localRps / Math.max(1e-6, effectiveTotalRps);
        const crossFrac = Math.max(0.0, 1.0 - localFrac);
        const avgRttMs = weightedRtt / Math.max(1e-6, effectiveTotalRps);

        const euOriginRps = rawDemand["eu_central_fra"];
        let euOutsideRps = 0.0;
        REGION_ORDER.forEach((dst) => {{
          if (!REGION_CATALOG[dst].is_eu) euOutsideRps += flow["eu_central_fra"][dst];
        }});
        const euGdprViolations = Math.round(euOutsideRps);
        const euGdprCompliancePct = Math.max(0.0, Math.min(100.0, 100.0 * (1.0 - euOutsideRps / Math.max(1e-6, euOriginRps))));

        const avgSatFrac = sumSatFrac / REGION_ORDER.length;
        const evictionFactor = Math.max(0.72, 1.0 - 0.18 * avgSatFrac);
        const cacheHitRate = Math.min(
          0.95,
          Math.max(0.0, sharedPrefixRatio * policy.prefix_locality_factor * (0.35 + 0.65 * localFrac) * evictionFactor)
        );
        const prefixCacheHitRatePct = cacheHitRate * 100.0;
        const prefillComputeSavingsPct = cacheHitRate * 82.0;

        const prefillMs = 195.0 * (1.0 - prefillComputeSavingsPct / 100.0);
        let weightedQ = 0.0;
        let maxQMs = 0.0;
        REGION_ORDER.forEach((rid) => {{
          weightedQ += routedIn[rid] * qMs[rid];
          if (qMs[rid] > maxQMs) maxQMs = qMs[rid];
        }});
        const avgQMs = weightedQ / Math.max(1e-6, effectiveTotalRps);

        const effWhale = Math.min(0.92, whaleTrafficShare * scenario.whale_burst_mult);
        const holJitterMs = 140.0 * effWhale * (1.0 - policy.fairness_protection);

        const rttP50 = avgRttMs;
        const rttP95 = avgRttMs + crossFrac * 58.0 + 8.0;
        const rttP99 = avgRttMs + crossFrac * 105.0 + 18.0;

        const p50TtftMs = rttP50 + prefillMs + avgQMs * 0.65;
        const p95TtftMs = Math.max(
          p50TtftMs + 15.0,
          rttP95 + prefillMs * 1.18 + (avgQMs * 1.35 + maxQMs * 0.25 + holJitterMs * 0.65) * policy.tail_dampening
        );
        const p99TtftMs = Math.max(
          p95TtftMs + 20.0,
          rttP99 + prefillMs * 1.32 + (avgQMs * 1.95 + maxQMs * 0.55 + holJitterMs * 1.30) * policy.tail_dampening
        );

        const globalUtil = Math.min(1.2, effectiveTotalRps / Math.max(1e-6, totalEffCap));
        const contention = Math.min(1.0, 0.35 + 0.65 * globalUtil);
        const unfairSkew = effWhale * contention * (1.0 - policy.fairness_protection);
        const xWhale = 1.0 + 0.85 * unfairSkew;
        const xStd = Math.max(0.12, 1.0 - 0.78 * unfairSkew);
        const cohorts = [xWhale, xStd, xStd, xStd];
        const sumX = cohorts.reduce((a, b) => a + b, 0.0);
        const sumX2 = cohorts.reduce((a, b) => a + b * b, 0.0);
        const jainsFairnessIndex = (sumX * sumX) / (cohorts.length * sumX2);

        let weightedGpuHrNum = 0.0;
        REGION_ORDER.forEach((rid) => {{
          weightedGpuHrNum += servedRps[rid] * REGION_CATALOG[rid].gpu_cost_per_hr;
        }});
        const weightedGpuHr = weightedGpuHrNum / Math.max(1e-6, totalServedRps);
        const gpuCostMult = weightedGpuHr / 3.25;
        const computeMult = 1.0 - 0.55 * (prefillComputeSavingsPct / 100.0);
        const costPer1mTokensUsd = 1.85 * gpuCostMult * computeMult * (1.0 + policy.hedging_overhead) + 0.18 * crossFrac;

        const regionMetrics = REGION_ORDER.map((rid) => {{
          const reg = REGION_CATALOG[rid];
          const rLocalFrac = routedIn[rid] > 0.0 ? flow[rid][rid] / Math.max(1e-6, routedIn[rid]) : 1.0;
          const rHitPct = Math.min(
            95.0,
            sharedPrefixRatio * policy.prefix_locality_factor * (0.35 + 0.65 * rLocalFrac) *
            Math.max(0.72, 1.0 - 0.18 * Math.min(1.0, rawUtil[rid])) * 100.0
          );
          let failoverOut = 0.0;
          let failoverIn = 0.0;
          REGION_ORDER.forEach((other) => {{
            if (other !== rid) {{
              failoverOut += flow[rid][other];
              failoverIn += flow[other][rid];
            }}
          }});
          return {{
            region_id: rid,
            region_name: reg.name,
            region_short: reg.short_label,
            is_eu: reg.is_eu,
            origin_demand_rps: round2(rawDemand[rid]),
            routed_in_rps: round2(routedIn[rid]),
            served_rps: round2(servedRps[rid]),
            shed_rps: round2(shedRps[rid]),
            effective_capacity_rps: round2(effCap[rid]),
            saturation_pct: round2(Math.min(100.0, rawUtil[rid] * 100.0)),
            offered_load_pct: round2(rawUtil[rid] * 100.0),
            prefix_hit_rate_pct: round2(rHitPct),
            failover_out_rps: round2(failoverOut),
            failover_in_rps: round2(failoverIn),
            queue_delay_ms: round2(qMs[rid]),
          }};
        }});

        let verdictCode = "PASS";
        let verdictLabel = "PASS \u2014 SLO, Fairness & Sovereignty Met";
        let passAll = true;
        if (euGdprViolations > 0 && euLocked) {{
          verdictCode = "FAIL_GDPR";
          verdictLabel = "FAIL \u2014 EU Data Sovereignty Violation";
          passAll = false;
        }} else if (shed429RatePct > 5.0) {{
          verdictCode = "FAIL_SHEDDING";
          verdictLabel = "FAIL \u2014 Regional Overload & 429 Shedding";
          passAll = false;
        }} else if (jainsFairnessIndex < 0.85) {{
          verdictCode = "WARN_FAIRNESS";
          verdictLabel = "WARN \u2014 Whale Tenant Starvation";
          passAll = false;
        }} else if (p95TtftMs > ttftSloMs) {{
          verdictCode = "WARN_SLO";
          verdictLabel = "WARN \u2014 p95 TTFT Exceeds SLO";
          passAll = false;
        }}

        const maxSatPct = Math.max(...regionMetrics.map((rm) => rm.saturation_pct));
        const avgSatPct = regionMetrics.reduce((acc, rm) => acc + rm.saturation_pct, 0.0) / regionMetrics.length;

        return {{
          policy_id: policy.id,
          policy_name: policy.name,
          policy_short: policy.short_label,
          scenario_id: scenario.id,
          scenario_name: scenario.name,
          effective_total_rps: round2(effectiveTotalRps),
          served_total_rps: round2(totalServedRps),
          p50_ttft_ms: round2(p50TtftMs),
          p95_ttft_ms: round2(p95TtftMs),
          p99_ttft_ms: round2(p99TtftMs),
          avg_rtt_ms: round2(avgRttMs),
          prefill_ms: round2(prefillMs),
          prefix_cache_hit_rate_pct: round2(prefixCacheHitRatePct),
          prefill_compute_savings_pct: round2(prefillComputeSavingsPct),
          jains_fairness_index: round4(jainsFairnessIndex),
          whale_service_ratio: round2(xWhale),
          standard_service_ratio: round2(xStd),
          eu_gdpr_compliance_pct: round2(euGdprCompliancePct),
          eu_gdpr_violations: euGdprViolations,
          max_region_saturation_pct: round2(maxSatPct),
          avg_region_saturation_pct: round2(avgSatPct),
          shed_429_rate_pct: round2(shed429RatePct),
          cross_region_traffic_pct: round2(crossFrac * 100.0),
          cost_per_1m_tokens_usd: round4(costPer1mTokensUsd),
          slo_met: p95TtftMs <= ttftSloMs,
          verdict_code: verdictCode,
          verdict_label: verdictLabel,
          pass_all: passAll,
          regions: regionMetrics,
        }};
      }}

      function simulateMultiregionStatic(rawCfg) {{
        const cfg = Object.assign({{}}, DEFAULT_CONFIG, rawCfg || {{}});
        const policy = POLICY_CATALOG[cfg.policy_id] || POLICY_CATALOG[DEFAULT_CONFIG.policy_id];
        const scenario = SCENARIO_CATALOG[cfg.scenario_id] || SCENARIO_CATALOG[DEFAULT_CONFIG.scenario_id];
        const totalRps = Number(cfg.total_rps);
        const sharedPrefixRatio = Number(cfg.shared_prefix_ratio);
        const whaleTrafficShare = Number(cfg.whale_traffic_share);
        const ttftSloMs = Number(cfg.ttft_slo_ms);
        const failoverHeadroomPct = Number(cfg.failover_headroom_pct);

        const primary = evaluatePolicyStatic(
          policy, scenario, totalRps, sharedPrefixRatio, whaleTrafficShare, ttftSloMs, failoverHeadroomPct
        );
        const policyComparison = POLICY_ORDER.map((pid) => {{
          const row = evaluatePolicyStatic(
            POLICY_CATALOG[pid], scenario, totalRps, sharedPrefixRatio, whaleTrafficShare, ttftSloMs, failoverHeadroomPct
          );
          delete row.regions;
          return row;
        }});

        return {{
          config: cfg,
          policy: policy,
          scenario: scenario,
          latency: {{
            p50_ttft_ms: primary.p50_ttft_ms,
            p95_ttft_ms: primary.p95_ttft_ms,
            p99_ttft_ms: primary.p99_ttft_ms,
            avg_rtt_ms: primary.avg_rtt_ms,
            prefill_ms: primary.prefill_ms,
            ttft_slo_ms: ttftSloMs,
            slo_met: primary.slo_met,
          }},
          cache: {{
            prefix_cache_hit_rate_pct: primary.prefix_cache_hit_rate_pct,
            prefill_compute_savings_pct: primary.prefill_compute_savings_pct,
            cross_region_traffic_pct: primary.cross_region_traffic_pct,
          }},
          fairness: {{
            jains_fairness_index: primary.jains_fairness_index,
            whale_service_ratio: primary.whale_service_ratio,
            standard_service_ratio: primary.standard_service_ratio,
          }},
          sovereignty: {{
            eu_gdpr_compliance_pct: primary.eu_gdpr_compliance_pct,
            eu_gdpr_violations: primary.eu_gdpr_violations,
            eu_sovereignty_enforced: Boolean(scenario.eu_sovereignty_enforced),
          }},
          capacity_cost: {{
            effective_total_rps: primary.effective_total_rps,
            served_total_rps: primary.served_total_rps,
            max_region_saturation_pct: primary.max_region_saturation_pct,
            avg_region_saturation_pct: primary.avg_region_saturation_pct,
            shed_429_rate_pct: primary.shed_429_rate_pct,
            cost_per_1m_tokens_usd: primary.cost_per_1m_tokens_usd,
          }},
          verdict: {{
            code: primary.verdict_code,
            label: primary.verdict_label,
            pass_all: primary.pass_all,
          }},
          regions: primary.regions,
          policy_comparison: policyComparison,
          mode: "static_browser_simulator",
        }};
      }}

      function escHtml(s) {{
        return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
      }}

      function renderRegionsSvg(sim) {{
        const w = 720, h = 290;
        const padL = 118, padR = 128, padT = 42, padB = 34;
        const plotW = w - padL - padR;
        const plotH = h - padT - padB;
        const regions = sim.regions;
        const rowH = plotH / Math.max(1, regions.length);
        const barH = Math.min(13.0, rowH * 0.30);

        const out = [
          `<svg class="sd-svg" id="mr-svg-regions" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="Regional GPU saturation, prefix-cache hit rate, and failover flow across 5 regions">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`,
          `<text x="${{padL}}" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">5-Region GPU Saturation (Top Bar) &amp; Prefix-Cache Hit Rate (Bottom Bar) \u00b7 ${{escHtml(sim.policy.short_label)}} / ${{escHtml(sim.scenario.short_label)}}</text>`
        ];

        for (let step = 0; step < 5; step++) {{
          const pct = step * 25;
          const xx = padL + (pct / 100.0) * plotW;
          out.push(`<line x1="${{xx.toFixed(1)}}" y1="${{padT}}" x2="${{xx.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{xx.toFixed(1)}}" y="${{padT + plotH + 16}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{pct}}%</text>`);
        }}
        out.push(`<line x1="${{padL}}" y1="${{padT}}" x2="${{padL}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);

        regions.forEach((reg, idx) => {{
          const yTop = padT + idx * rowH + 6.0;
          const sat = Number(reg.saturation_pct);
          const hit = Number(reg.prefix_hit_rate_pct);
          const shed = Number(reg.shed_rps);
          const fout = Number(reg.failover_out_rps);
          const fin = Number(reg.failover_in_rps);
          const satW = Math.max(2.0, (Math.min(100.0, sat) / 100.0) * plotW);
          const hitW = Math.max(2.0, (Math.min(100.0, hit) / 100.0) * plotW);
          const satFill = (sat >= 95.0 || shed > 0.0) ? "var(--hold)" : "var(--rust)";
          const euTag = reg.is_eu ? " [EU]" : "";

          out.push(`<text x="${{padL - 10}}" y="${{(yTop + barH + 2).toFixed(1)}}" text-anchor="end" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">${{escHtml(reg.region_short)}}${{euTag}}</text>`);
          out.push(`<rect x="${{padL}}" y="${{yTop.toFixed(1)}}" width="${{satW.toFixed(1)}}" height="${{barH.toFixed(1)}}" rx="2.5" fill="${{satFill}}"/>`);
          out.push(`<rect x="${{padL}}" y="${{(yTop + barH + 3.0).toFixed(1)}}" width="${{hitW.toFixed(1)}}" height="${{barH.toFixed(1)}}" rx="2.5" fill="var(--mark-2)"/>`);

          let flowNote = "LOCAL";
          let noteFill = "var(--muted)";
          if (shed > 0.5) {{ flowNote = "SHED " + shed.toFixed(0) + " RPS"; noteFill = "var(--hold)"; }}
          else if (fout > 1.0) {{ flowNote = "OUT -" + fout.toFixed(0) + " RPS"; noteFill = "var(--rust)"; }}
          else if (fin > 1.0) {{ flowNote = "IN +" + fin.toFixed(0) + " RPS"; noteFill = "var(--mark-1)"; }}

          out.push(`<text x="${{padL + plotW + 8}}" y="${{(yTop + barH - 1.5).toFixed(1)}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10" font-weight="600">Sat ${{sat.toFixed(0)}}% \u00b7 Hit ${{hit.toFixed(0)}}%</text>`);
          out.push(`<text x="${{padL + plotW + 8}}" y="${{(yTop + barH * 2 + 1.5).toFixed(1)}}" fill="${{noteFill}}" font-family="var(--font-label)" font-size="9.5" font-weight="700">${{escHtml(flowNote)}}</text>`);
        }});

        out.push(`<rect x="${{padL}}" y="${{h - 14}}" width="10" height="8" rx="2" fill="var(--rust)"/><text x="${{padL + 14}}" y="${{h - 6.5}}" fill="var(--muted)" font-family="var(--font-label)" font-size="10">GPU Saturation %</text>`);
        out.push(`<rect x="${{padL + 116}}" y="${{h - 14}}" width="10" height="8" rx="2" fill="var(--mark-2)"/><text x="${{padL + 130}}" y="${{h - 6.5}}" fill="var(--muted)" font-family="var(--font-label)" font-size="10">Prefix-Cache Hit %</text>`);
        out.push(`<rect x="${{padL + 242}}" y="${{h - 14}}" width="10" height="8" rx="2" fill="var(--hold)"/><text x="${{padL + 256}}" y="${{h - 6.5}}" fill="var(--muted)" font-family="var(--font-label)" font-size="10">Saturated / 429 Shed</text>`);
        out.push("</svg>");
        return out.join("");
      }}

      function renderPoliciesSvg(sim) {{
        const w = 720, h = 280;
        const padL = 68, padR = 34, padT = 38, padB = 48;
        const plotW = w - padL - padR;
        const plotH = h - padT - padB;
        const rows = sim.policy_comparison;
        const activePid = sim.policy.id;
        const sloMs = Number(sim.latency.ttft_slo_ms);

        const maxP99 = Math.max(sloMs * 1.15, 450.0, ...rows.map((r) => Number(r.p99_ttft_ms) * 1.12));
        const minJ = Math.min(0.65, ...rows.map((r) => Math.max(0.45, Number(r.jains_fairness_index) - 0.05)));
        const maxJ = 1.02;
        const sx = (p99) => padL + (p99 / maxP99) * plotW;
        const sy = (j) => padT + plotH - ((j - minJ) / Math.max(1e-6, maxJ - minJ)) * plotH;

        const out = [
          `<svg class="sd-svg" id="mr-svg-policies" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="Policy comparison of p99 TTFT latency versus Jains fairness index">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`,
          `<text x="${{padL}}" y="21" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">Policy Tradeoff Frontier: p99 TTFT (ms) vs. Jain's Fairness Index \u00b7 Upper-Left = Fastest &amp; Fairest</text>`
        ];

        for (let step = 0; step < 5; step++) {{
          const frac = step / 4.0;
          const yv = minJ + (maxJ - minJ) * frac;
          const yy = sy(yv);
          out.push(`<line x1="${{padL}}" y1="${{yy.toFixed(1)}}" x2="${{w - padR}}" y2="${{yy.toFixed(1)}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{padL - 8}}" y="${{(yy + 3.5).toFixed(1)}}" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{yv.toFixed(2)}}</text>`);
          const xv = maxP99 * frac;
          const xx = sx(xv);
          out.push(`<line x1="${{xx.toFixed(1)}}" y1="${{padT}}" x2="${{xx.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{xx.toFixed(1)}}" y="${{padT + plotH + 16}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{xv.toFixed(0)}} ms</text>`);
        }}

        const sloX = sx(sloMs);
        if (sloX > padL && sloX < w - padR) {{
          out.push(`<line x1="${{sloX.toFixed(1)}}" y1="${{padT}}" x2="${{sloX.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--hold)" stroke-width="1.8" stroke-dasharray="5 4"/>`);
          const sloAnchor = sloX > w - padR - 110 ? "end" : "start";
          const sloDx = sloAnchor === "end" ? -6 : 6;
          out.push(`<text x="${{(sloX + sloDx).toFixed(1)}}" y="${{padT + 14}}" text-anchor="${{sloAnchor}}" fill="var(--hold)" font-family="var(--font-label)" font-size="10.5" font-weight="700">TTFT SLO: ${{sloMs.toFixed(0)}} ms</text>`);
        }}

        out.push(`<line x1="${{padL}}" y1="${{padT}}" x2="${{padL}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        out.push(`<line x1="${{padL}}" y1="${{padT + plotH}}" x2="${{w - padR}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);

        const ordered = rows.slice().sort((a, b) => Number(a.p99_ttft_ms) - Number(b.p99_ttft_ms));
        ordered.forEach((r, idx) => {{
          const cx = sx(Number(r.p99_ttft_ms));
          const cy = sy(Number(r.jains_fairness_index));
          const isActive = r.policy_id === activePid;
          const isFail = String(r.verdict_code).startsWith("FAIL");
          const fill = isFail ? "var(--hold)" : (isActive ? "var(--rust)" : "var(--mark-1)");
          const radius = isActive ? 8.0 : 6.0;
          if (isActive) {{
            out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="13" fill="none" stroke="var(--rust)" stroke-width="2" stroke-dasharray="3 2"/>`);
          }}
          out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="${{radius}}" fill="${{fill}}" stroke="var(--paper)" stroke-width="1.5"/>`);
          const rawLy = idx % 2 === 0 ? cy - 12 : cy + 18;
          const ly = Math.max(padT + 14, Math.min(padT + plotH - 6, rawLy));
          const anchor = cx > w - padR - 115 ? "end" : "start";
          const lx = anchor === "end" ? cx - 10 : cx + 10;
          const suffix = isFail ? " (" + r.verdict_code + ")" : "";
          out.push(`<text x="${{lx.toFixed(1)}}" y="${{ly.toFixed(1)}}" text-anchor="${{anchor}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="${{isActive ? "700" : "500"}}">${{escHtml(r.policy_short)}}${{escHtml(suffix)}}</text>`);
        }});

        out.push(`<text x="${{(padL + plotW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Global p99 TTFT (ms) \u2014 Lower is Faster</text>`);
        out.push(`<text x="16" y="${{(padT + plotH / 2).toFixed(1)}}" text-anchor="middle" transform="rotate(-90 16 ${{(padT + plotH / 2).toFixed(1)}})" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Jain's Fairness Index (0..1)</text>`);
        out.push("</svg>");
        return out.join("");
      }}

      function readConfig() {{
        return {{
          policy_id: document.getElementById("mr-policy").value,
          scenario_id: document.getElementById("mr-scenario").value,
          total_rps: Number(document.getElementById("mr-rps").value),
          shared_prefix_ratio: Number(document.getElementById("mr-prefix").value),
          whale_traffic_share: Number(document.getElementById("mr-whale").value),
          ttft_slo_ms: Number(document.getElementById("mr-slo").value),
          failover_headroom_pct: Number(document.getElementById("mr-headroom").value),
        }};
      }}

      function syncLabels(cfg) {{
        document.getElementById("mr-rps-val").textContent = cfg.total_rps.toLocaleString() + " RPS";
        document.getElementById("mr-prefix-val").textContent = Math.round(cfg.shared_prefix_ratio * 100) + "%";
        document.getElementById("mr-whale-val").textContent = Math.round(cfg.whale_traffic_share * 100) + "%";
        document.getElementById("mr-slo-val").textContent = cfg.ttft_slo_ms + " ms";
        document.getElementById("mr-headroom-val").textContent = cfg.failover_headroom_pct + "%";
      }}

      function applyResult(res) {{
        const lat = res.latency;
        const cache = res.cache;
        const fair = res.fairness;
        const sov = res.sovereignty;
        const cap = res.capacity_cost;
        const verd = res.verdict;

        const banner = document.getElementById("mr-banner");
        banner.className = verd.pass_all ? "mr-banner mr-banner--ok" : "mr-banner mr-banner--warn";
        banner.innerHTML =
          `<strong>${{escHtml(verd.label)}}</strong> \u2014 ` +
          `${{escHtml(res.policy.name)}} under ${{escHtml(res.scenario.name)}}: ` +
          `p95 TTFT ${{Number(lat.p95_ttft_ms).toFixed(1)}} ms (SLO ${{Number(lat.ttft_slo_ms).toFixed(0)}} ms), ` +
          `Jain's ${{Number(fair.jains_fairness_index).toFixed(4)}}, EU GDPR ${{Number(sov.eu_gdpr_compliance_pct).toFixed(1)}}%.`;

        document.getElementById("mr-m-ttft").textContent = Number(lat.p95_ttft_ms).toFixed(1) + " ms";
        document.getElementById("mr-m-ttft-sub").textContent =
          `p50 ${{Number(lat.p50_ttft_ms).toFixed(1)}} \u00b7 p99 ${{Number(lat.p99_ttft_ms).toFixed(1)}} ms (RTT ${{Number(lat.avg_rtt_ms).toFixed(1)}} ms)`;
        document.getElementById("mr-m-cache").textContent = Number(cache.prefix_cache_hit_rate_pct).toFixed(1) + "%";
        document.getElementById("mr-m-cache-sub").textContent =
          `Prefill saved ${{Number(cache.prefill_compute_savings_pct).toFixed(1)}}% \u00b7 X-region ${{Number(cache.cross_region_traffic_pct).toFixed(1)}}%`;
        document.getElementById("mr-m-jain").textContent = Number(fair.jains_fairness_index).toFixed(4);
        document.getElementById("mr-m-jain-sub").textContent =
          `Whale ${{Number(fair.whale_service_ratio).toFixed(2)}}x vs Std ${{Number(fair.standard_service_ratio).toFixed(2)}}x`;
        document.getElementById("mr-m-gdpr").textContent = Number(sov.eu_gdpr_compliance_pct).toFixed(1) + "%";
        document.getElementById("mr-m-gdpr-sub").textContent = `${{sov.eu_gdpr_violations}} RPS violations`;
        document.getElementById("mr-m-shed").textContent = Number(cap.shed_429_rate_pct).toFixed(2) + "%";
        document.getElementById("mr-m-shed-sub").textContent =
          `Peak GPU sat ${{Number(cap.max_region_saturation_pct).toFixed(1)}}% \u00b7 Served ${{Number(cap.served_total_rps).toFixed(0)}} RPS`;
        document.getElementById("mr-m-cost").textContent = "$" + Number(cap.cost_per_1m_tokens_usd).toFixed(3);
        document.getElementById("mr-m-cost-sub").textContent = `Prefill ${{Number(lat.prefill_ms).toFixed(1)}} ms avg`;

        document.getElementById("mr-regions-host").innerHTML = renderRegionsSvg(res);
        document.getElementById("mr-policies-host").innerHTML = renderPoliciesSvg(res);
      }}

      function runSimulation() {{
        const cfg = readConfig();
        syncLabels(cfg);
        if (liveMode) {{
          fetch("/api/multiregion/simulate", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(cfg),
          }})
            .then((r) => (r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status))))
            .then((data) => applyResult(data))
            .catch(() => applyResult(simulateMultiregionStatic(cfg)));
        }} else {{
          applyResult(simulateMultiregionStatic(cfg));
        }}
      }}

      ["mr-policy", "mr-scenario", "mr-rps", "mr-prefix", "mr-whale", "mr-slo", "mr-headroom"].forEach((id) => {{
        const el = document.getElementById(id);
        if (el) {{
          el.addEventListener("input", runSimulation);
          el.addEventListener("change", runSimulation);
        }}
      }});

      document.querySelectorAll(".mr-presets .mr-btn").forEach((btn) => {{
        btn.addEventListener("click", () => {{
          document.querySelectorAll(".mr-presets .mr-btn").forEach((b) => b.classList.remove("mr-btn--primary"));
          btn.classList.add("mr-btn--primary");
          document.getElementById("mr-policy").value = btn.dataset.policy;
          document.getElementById("mr-scenario").value = btn.dataset.scenario;
          document.getElementById("mr-rps").value = btn.dataset.rps;
          document.getElementById("mr-prefix").value = btn.dataset.prefix;
          document.getElementById("mr-whale").value = btn.dataset.whale;
          runSimulation();
        }});
      }});

      fetch("runtime-mode.json")
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          const badge = document.getElementById("mr-mode-badge");
          const note = document.getElementById("mr-mode-note");
          if (badge) badge.textContent = liveMode ? "LIVE API" : "STATIC JS";
          if (note) {{
            note.textContent = liveMode
              ? "Connected to local Python backend (POST /api/multiregion/simulate)."
              : "Running deterministic Python-parity simulator directly in your browser (zero server dependency).";
          }}
        }})
        .catch(() => {{
          liveMode = false;
          const badge = document.getElementById("mr-mode-badge");
          const note = document.getElementById("mr-mode-note");
          if (badge) badge.textContent = "STATIC JS";
          if (note) {{
            note.textContent = "Running deterministic Python-parity simulator directly in your browser (zero server dependency).";
          }}
        }});
    }})();
    </script>
    """
    return body, extra_style


def build_multiregion_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the Multi-Region AI Routing Lab page using build_site.page_shell."""
    body, extra_style = _build_body_and_style(receipt=receipt)
    return page_shell(
        "Multi-Region Active-Active AI Routing, Prefix-Cache Affinity & Fairness Lab",
        "multiregion-lab",
        body,
        extra_style=extra_style,
    )


def render_multiregion_page(
    nav_fn: Callable[..., str],
    footer_fn: Callable[..., str] | None = None,
    *,
    receipt: dict[str, Any] | None = None,
) -> str:
    """Render the Multi-Region Active-Active AI Routing Lab page.

    Supports both `render_multiregion_page(nav_fn, footer_fn)` and single-arg
    `render_multiregion_page(page_shell)` calling conventions.
    """
    if footer_fn is None:
        return build_multiregion_html(nav_fn, receipt=receipt)

    body, extra_style = _build_body_and_style(receipt=receipt)
    try:
        nav_html = nav_fn("multiregion-lab")
    except TypeError:
        nav_html = nav_fn()
    footer_html = footer_fn()

    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8">\n'
        '  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        "  <title>Multi-Region Active-Active AI Routing, Prefix-Cache Affinity &amp; Fairness Lab</title>\n"
        '  <link rel="stylesheet" href="kit/tokens.css">\n'
        '  <link rel="stylesheet" href="kit/boards.css">\n'
        '  <link rel="stylesheet" href="kit/course.css">\n'
        '  <link rel="stylesheet" href="kit/site.css">\n'
        '  <link rel="stylesheet" href="reader.css">\n'
        f"  <style>{extra_style}</style>\n"
        "</head>\n"
        "<body>\n"
        f"{nav_html}\n"
        f"{body}\n"
        f"{footer_html}\n"
        "</body>\n"
        "</html>\n"
    )
