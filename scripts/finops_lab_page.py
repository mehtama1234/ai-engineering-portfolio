"""HTML generator for site/finops-lab.html (Enterprise AI FinOps, API-vs-GPU Break-Even & Carbon Ledger)."""
from __future__ import annotations

import html
import json
import math
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai_jobs.finops_lab import (
    CACHE_LOOKUP_USD_PER_1M_REQ,
    CACHE_LOOKUP_WH_PER_1M_TOK,
    DEFAULT_CONFIG,
    FORECAST_MONTHS,
    GPU_POWER_KW,
    GRID_REGION_CATALOG,
    HOURS_PER_MONTH,
    HYBRID_OPS_FRACTION,
    MIN_HA_GPUS,
    ROUTER_USD_PER_1M_IN_TOK,
    SECONDS_PER_MONTH,
    WORKLOAD_CATALOG,
    forecast_finops,
    load_or_run_receipt,
)


def _esc(v: Any) -> str:
    return html.escape(str(v if v is not None else ""), quote=True)


def _fmt_usd_compact(val: float) -> str:
    abs_v = abs(val)
    sign = "-" if val < 0 else ""
    if abs_v >= 1_000_000.0:
        return f"{sign}${abs_v / 1_000_000.0:.2f}M"
    if abs_v >= 1_000.0:
        return f"{sign}${abs_v / 1_000.0:.0f}k"
    return f"{sign}${abs_v:.0f}"


def _render_crossover_svg(sim: dict[str, Any]) -> str:
    """Render an initial server-side inline theme-aware 12-Month Cumulative Cost Crossover SVG."""
    w, h = 720, 320
    pl, pr, pt, pb = 78, 28, 44, 48
    pw, ph = w - pl - pr, h - pt - pb

    traj = sim["monthly_trajectory"]
    max_val = max(
        [10_000.0]
        + [float(m["api_cumulative_usd"]) for m in traj]
        + [float(m["gpu_cumulative_usd"]) for m in traj]
        + [float(m["hybrid_cumulative_usd"]) for m in traj]
    )
    magnitude = 10.0 ** max(3, math.floor(math.log10(max_val)))
    step_base = magnitude / 2.0
    y_max = math.ceil(max_val / step_base) * step_base

    def sx(month_idx: int) -> float:
        return pl + (month_idx / max(1, len(traj) - 1)) * pw

    def sy(usd: float) -> float:
        clamped = max(0.0, min(y_max, usd))
        return pt + ph - (clamped / y_max) * ph

    grid_y_parts: list[str] = []
    for i in range(5):
        yv = (y_max / 4.0) * i
        yp = sy(yv)
        grid_y_parts.append(
            f'<line x1="{pl}" y1="{yp:.1f}" x2="{pl + pw}" y2="{yp:.1f}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
            f'<text x="{pl - 8}" y="{yp + 3.5:.1f}" text-anchor="end" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{_esc(_fmt_usd_compact(yv))}</text>'
        )

    grid_x_parts: list[str] = []
    for idx, row in enumerate(traj):
        xp = sx(idx)
        grid_x_parts.append(
            f'<text x="{xp:.1f}" y="{pt + ph + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">M{row["month"]}</text>'
        )

    def _polyline(key: str, color: str, dash: str = "") -> str:
        pts = " ".join(f"{sx(i):.1f},{sy(float(r[key])):.1f}" for i, r in enumerate(traj))
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        dots = "".join(
            f'<circle cx="{sx(i):.1f}" cy="{sy(float(r[key])):.1f}" r="3.2" fill="{color}"/>'
            for i, r in enumerate(traj)
            if i in (0, 5, len(traj) - 1)
        )
        return (
            f'<polyline fill="none" stroke="{color}" stroke-width="2.6" '
            f'stroke-linejoin="round" stroke-linecap="round"{dash_attr} points="{pts}"/>'
            f"{dots}"
        )

    crossover_svg = ""
    cross_m = sim["summary"].get("crossover_month_gpu")
    if isinstance(cross_m, int) and 1 <= cross_m <= len(traj):
        cx = sx(cross_m - 1)
        crossover_svg = (
            f'<line x1="{cx:.1f}" y1="{pt - 4}" x2="{cx:.1f}" y2="{pt + ph}" '
            f'stroke="var(--rust)" stroke-width="1.6" stroke-dasharray="5 4"/>'
            f'<text x="{min(pl + pw - 42, max(pl + 42, cx)):.1f}" y="{pt - 8}" text-anchor="middle" '
            f'fill="var(--rust)" font-family="var(--font-label)" font-size="10.5" font-weight="700">'
            f'GPU Crossover M{cross_m}</text>'
        )

    legend_svg = (
        f'<rect x="{pl}" y="11" width="12" height="4" rx="2" fill="var(--hold)"/>'
        f'<text x="{pl + 17}" y="17" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Frontier API</text>'
        f'<rect x="{pl + 115}" y="11" width="12" height="4" rx="2" fill="var(--mark-1)"/>'
        f'<text x="{pl + 132}" y="17" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Reserved GPU</text>'
        f'<rect x="{pl + 240}" y="11" width="12" height="4" rx="2" fill="var(--rust)"/>'
        f'<text x="{pl + 257}" y="17" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Hybrid Cascade</text>'
    )

    return (
        f'<svg class="sd-svg" id="fn-svg-crossover" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="12-month cumulative cost crossover comparing Frontier API, Reserved Self-Hosted GPU, and Hybrid Model-Cascading">'
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
        f'{legend_svg}{"".join(grid_y_parts)}{"".join(grid_x_parts)}{crossover_svg}'
        f'{_polyline("api_cumulative_usd", "var(--hold)", "6 3")}'
        f'{_polyline("gpu_cumulative_usd", "var(--mark-1)")}'
        f'{_polyline("hybrid_cumulative_usd", "var(--rust)")}'
        f'<line x1="{pl}" y1="{pt + ph}" x2="{pl + pw}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<line x1="{pl}" y1="{pt}" x2="{pl}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<text x="{pl + pw / 2:.1f}" y="{h - 8}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'12-Month Cumulative Spend (USD) &middot; API vs. Reserved GPU vs. Hybrid Model-Cascading</text>'
        f"</svg>"
    )


def _render_carbon_svg(sim: dict[str, Any]) -> str:
    """Render an initial server-side inline theme-aware Carbon Intensity SVG across US/EU grids."""
    w, h = 720, 300
    pl, pr, pt, pb = 164, 96, 42, 44
    pw, ph = w - pl - pr, h - pt - pb

    grids = sim["grid_comparison"]
    active_grid_id = sim["grid_region"]["id"]
    max_co2 = max([50.0] + [float(g["api_gco2e_per_1m_tokens"]) for g in grids])
    x_max = math.ceil(max_co2 / 25.0) * 25.0

    def sx(co2: float) -> float:
        clamped = max(0.0, min(x_max, co2))
        return pl + (clamped / x_max) * pw

    grid_x_parts: list[str] = []
    for i in range(5):
        xv = (x_max / 4.0) * i
        xp = sx(xv)
        grid_x_parts.append(
            f'<line x1="{xp:.1f}" y1="{pt}" x2="{xp:.1f}" y2="{pt + ph}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
            f'<text x="{xp:.1f}" y="{pt + ph + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{xv:.0f}g</text>'
        )

    legend_svg = (
        f'<rect x="{pl}" y="12" width="10" height="10" rx="2" fill="var(--mark-2)"/>'
        f'<text x="{pl + 14}" y="21" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Frontier API</text>'
        f'<rect x="{pl + 108}" y="12" width="10" height="10" rx="2" fill="var(--peach)"/>'
        f'<text x="{pl + 122}" y="21" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Reserved GPU</text>'
        f'<rect x="{pl + 228}" y="12" width="10" height="10" rx="2" fill="var(--rust)"/>'
        f'<text x="{pl + 242}" y="21" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Hybrid Cascade</text>'
    )

    row_slot = ph / max(1, len(grids))
    bar_h = min(11.0, (row_slot - 12.0) / 3.0)
    bars_parts: list[str] = []
    for idx, g in enumerate(grids):
        y0 = pt + idx * row_slot
        cy = y0 + row_slot / 2.0
        is_active = g["grid_region"] == active_grid_id
        if is_active:
            bars_parts.append(
                f'<rect x="{pl}" y="{y0 + 3:.1f}" width="{pw}" height="{row_slot - 6:.1f}" '
                f'rx="3" fill="var(--peach-soft)" opacity="0.5"/>'
            )
        label_fill = "var(--rust)" if is_active else "var(--ink)"
        label_weight = "700" if is_active else "500"
        bars_parts.append(
            f'<text x="{pl - 8}" y="{cy + 4:.1f}" text-anchor="end" '
            f'fill="{label_fill}" font-family="var(--font-label)" font-size="11" font-weight="{label_weight}">'
            f'{_esc(g["name"])}</text>'
        )

        series = (
            ("api_gco2e_per_1m_tokens", "var(--mark-2)", -bar_h - 1.5),
            ("gpu_gco2e_per_1m_tokens", "var(--peach)", -bar_h / 2.0),
            ("hybrid_gco2e_per_1m_tokens", "var(--rust)", 1.5 + bar_h / 2.0 - bar_h / 2.0),
        )
        # Stack 3 compact bars centered around cy
        bar_top = cy - (bar_h * 3.0 + 4.0) / 2.0
        for s_idx, (key, color, _unused) in enumerate(series):
            val = float(g[key])
            bw = max(2.0, sx(val) - pl)
            by = bar_top + s_idx * (bar_h + 2.0)
            bars_parts.append(
                f'<rect x="{pl:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bar_h:.1f}" '
                f'rx="2" fill="{color}" stroke="var(--sand)" stroke-width="0.5"/>'
            )

        right_x = sx(float(g["api_gco2e_per_1m_tokens"])) + 6.0
        bars_parts.append(
            f'<text x="{min(w - 4, right_x):.1f}" y="{cy + 3.5:.1f}" text-anchor="start" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10">'
            f'{float(g["hybrid_gco2e_per_1m_tokens"]):.1f}g / {float(g["hybrid_kwh_per_1m_tokens"]):.2f}kWh</text>'
        )

    return (
        f'<svg class="sd-svg" id="fn-svg-carbon" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="Carbon intensity in gCO2e and kWh per 1M tokens across US and EU electricity grid regions">'
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
        f'{legend_svg}{"".join(grid_x_parts)}{"".join(bars_parts)}'
        f'<line x1="{pl}" y1="{pt + ph}" x2="{pl + pw}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<line x1="{pl}" y1="{pt}" x2="{pl}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<text x="{pl + pw / 2:.1f}" y="{h - 8}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Carbon Intensity (gCO2e per 1M Tokens) &middot; US &amp; EU Grid Regions (Right: Hybrid gCO2e / kWh)</text>'
        f"</svg>"
    )


def build_finops_lab_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the self-contained Enterprise AI FinOps, API-vs-GPU Break-Even & Carbon Ledger page."""
    receipt_data = receipt if receipt is not None else load_or_run_receipt()
    default_sim = receipt_data.get("default_simulation") or forecast_finops(DEFAULT_CONFIG)
    benchmarks = receipt_data.get("workload_benchmarks") or []
    invariants = receipt_data.get("invariants") or []
    inv_passed = int(receipt_data.get("invariants_passed", 0))
    inv_total = int(receipt_data.get("invariants_total", 8))
    receipt_sha = str(receipt_data.get("receipt_sha256", "unverified"))

    payload_json_safe = json.dumps(
        {
            "workloads": WORKLOAD_CATALOG,
            "grid_regions": GRID_REGION_CATALOG,
            "default_config": DEFAULT_CONFIG,
            "constants": {
                "HOURS_PER_MONTH": HOURS_PER_MONTH,
                "SECONDS_PER_MONTH": SECONDS_PER_MONTH,
                "FORECAST_MONTHS": FORECAST_MONTHS,
                "GPU_POWER_KW": GPU_POWER_KW,
                "CACHE_LOOKUP_USD_PER_1M_REQ": CACHE_LOOKUP_USD_PER_1M_REQ,
                "CACHE_LOOKUP_WH_PER_1M_TOK": CACHE_LOOKUP_WH_PER_1M_TOK,
                "ROUTER_USD_PER_1M_IN_TOK": ROUTER_USD_PER_1M_IN_TOK,
                "HYBRID_OPS_FRACTION": HYBRID_OPS_FRACTION,
                "MIN_HA_GPUS": MIN_HA_GPUS,
            },
        }
    ).replace("</", "<\\/")

    workload_buttons = "".join(
        f'<button type="button" class="fn-btn{" fn-btn--primary" if wid == DEFAULT_CONFIG["workload"] else ""}" '
        f'data-workload="{_esc(wid)}">{_esc(wl["name"])}</button>'
        for wid, wl in WORKLOAD_CATALOG.items()
    )

    grid_buttons = "".join(
        f'<button type="button" class="fn-btn{" fn-btn--primary" if gid == DEFAULT_CONFIG["grid_region"] else ""}" '
        f'data-grid="{_esc(gid)}">{_esc(g["name"])}</button>'
        for gid, g in GRID_REGION_CATALOG.items()
    )

    bench_rows = "".join(
        f"<tr>"
        f"<td><strong>{_esc(b['name'])}</strong></td>"
        f"<td>{b['base_qps']:.1f} QPS</td>"
        f"<td>{_esc(_fmt_usd_compact(float(b['api_total_12m_usd'])))}</td>"
        f"<td>{_esc(_fmt_usd_compact(float(b['gpu_total_12m_usd'])))}</td>"
        f"<td>{_esc(_fmt_usd_compact(float(b['hybrid_total_12m_usd'])))}</td>"
        f"<td>{b['break_even_qps_api_vs_gpu']:.2f} QPS</td>"
        f"<td>{b['api_gross_margin_pct']:.1f}% &rarr; {b['hybrid_gross_margin_pct']:.1f}%</td>"
        f"<td>{b['hybrid_gco2e_per_1m_tokens']:.1f} g</td>"
        f"</tr>"
        for b in benchmarks
    )

    inv_rows = "".join(
        f"<tr>"
        f"<td><code>{_esc(inv['id'])}</code></td>"
        f"<td>{_esc(inv['name'])}</td>"
        f"<td><strong>{'PASS' if inv['passed'] else 'FAIL'}</strong></td>"
        f"<td>{_esc(inv['detail'])}</td>"
        f"</tr>"
        for inv in invariants
    )

    initial_crossover_svg = _render_crossover_svg(default_sim)
    initial_carbon_svg = _render_carbon_svg(default_sim)

    summ = default_sim["summary"]
    sav = default_sim["savings"]
    mar = default_sim["margins"]
    carb = default_sim["carbon"]
    cfg = default_sim["config"]

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .fn-wrap, .fn-wrap * { box-sizing:border-box; }
    .fn-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .fn-presets { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:10px; }
    .fn-btn { display:inline-block; padding:8px 12px; border-radius:var(--radius-mark); font:600 12px/1.15 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .fn-btn:hover { border-color:var(--rust); }
    .fn-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .fn-btn--primary:hover { opacity:0.92; }
    .fn-workbench { display:grid; grid-template-columns:minmax(0,0.95fr) minmax(0,1.25fr); gap:16px; align-items:start; }
    .fn-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .fn-panel h3 { margin:0 0 10px; font:600 15px/1.3 var(--font-display); color:var(--ink); }
    .fn-subhead { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.06em; color:var(--muted); margin:0 0 6px; }
    .fn-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .fn-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .fn-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .fn-label strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .fn-range { width:100%; max-width:100%; accent-color:var(--rust); cursor:pointer; }
    .fn-banner { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--line); font-size:14px; line-height:1.45; color:var(--ink); margin-bottom:12px; }
    .fn-banner--ok { border-left:4px solid var(--rust); background:var(--peach-soft); }
    .fn-banner--warn { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .fn-metrics { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .fn-metric { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .fn-metric__k { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .fn-metric__v { font:700 15.5px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:3px; overflow-wrap:anywhere; }
    .fn-metric__sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .fn-charts-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:14px; margin-top:14px; }
    .fn-chart-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px; min-width:0; }
    .fn-chart-card h3 { margin:0 0 8px; font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .fn-pills-grid { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-top:10px; }
    .fn-pill-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:7px 9px; font-size:12px; display:flex; justify-content:space-between; gap:6px; min-width:0; }
    .fn-pill-card strong { font-family:ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); }
    @media (max-width:960px) {
      .fn-charts-grid { grid-template-columns:1fr; }
    }
    @media (max-width:860px) {
      .fn-workbench { grid-template-columns:1fr; }
    }
    @media (max-width:640px) {
      .fn-controls, .fn-metrics, .fn-pills-grid { grid-template-columns:1fr; }
    }
    """

    be_gpu_label = f"{summ['break_even_qps_api_vs_gpu']:.2f} QPS" if summ["break_even_qps_api_vs_gpu"] is not None else "N/A"
    cross_m_label = f"Month {summ['crossover_month_gpu']}" if summ["crossover_month_gpu"] is not None else "Beyond M12"

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Enterprise AI FinOps &amp; Carbon Ledger</span>
            <span class="ev-pill">{len(WORKLOAD_CATALOG)} Workloads &middot; {len(GRID_REGION_CATALOG)} US/EU Grids</span>
          </div>
          <h1>Enterprise AI FinOps, API-vs-GPU Break-Even &amp; Carbon Ledger</h1>
          <p class="sd-hero__ans">Forecast 12-month spend across Frontier API, Reserved Self-Hosted GPU, and Hybrid Model-Cascading. Quantify break-even QPS crossover points, gross-margin lift, semantic-cache savings, and kWh + gCO2e per 1M tokens across US and EU electricity grids.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#finops-lab">Launch Forecaster</a>
            <a class="sd-btn" href="roofline.html">Serving Roofline</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>12 Months</strong><span>Forecast Horizon</span></div>
          <div class="sd-stat"><strong id="fn-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{inv_passed}/{inv_total} Pass</strong><span>CI FinOps Invariants</span></div>
          <div class="sd-stat"><strong><code>{_esc(receipt_sha[:10])}</code></strong><span>Receipt SHA-256</span></div>
        </div>
      </div>
    </section>

    <div class="sd-wrap fn-wrap">
      <section class="sd-sec" id="finops-lab">
        <h2>Interactive 12-Month FinOps &amp; Carbon Forecaster</h2>
        <p class="sd-lead">Select an enterprise workload and electricity grid region, then adjust traffic growth, semantic-cache hit rate, small-model cascade routing, GPU reservation pricing, and SaaS revenue attribution to evaluate break-even crossover and carbon intensity.</p>

        <div class="fn-subhead">Workload Preset</div>
        <div class="fn-presets" role="group" aria-label="Workload presets">{workload_buttons}</div>

        <div class="fn-subhead">US / EU Electricity Grid Region</div>
        <div class="fn-presets" role="group" aria-label="Grid regions">{grid_buttons}</div>

        <div class="fn-workbench">
          <div class="fn-panel">
            <h3>Traffic, Caching, Routing &amp; Pricing Controls</h3>
            <div class="fn-controls">
              <div class="fn-field">
                <label class="fn-label" for="fn-qps">Base QPS <strong id="fn-qps-val">{cfg['base_qps']:.1f} QPS</strong></label>
                <input class="fn-range" id="fn-qps" type="range" min="0.5" max="200" step="0.1" value="{cfg['base_qps']}"/>
              </div>
              <div class="fn-field">
                <label class="fn-label" for="fn-growth">Monthly Growth <strong id="fn-growth-val">{cfg['monthly_growth_pct']:.1f}%</strong></label>
                <input class="fn-range" id="fn-growth" type="range" min="0" max="35" step="0.5" value="{cfg['monthly_growth_pct']}"/>
              </div>
              <div class="fn-field">
                <label class="fn-label" for="fn-cache">Semantic Cache Hit <strong id="fn-cache-val">{cfg['semantic_cache_hit_pct']:.0f}%</strong></label>
                <input class="fn-range" id="fn-cache" type="range" min="0" max="80" step="1" value="{cfg['semantic_cache_hit_pct']}"/>
              </div>
              <div class="fn-field">
                <label class="fn-label" for="fn-cascade">Small-Model Cascade <strong id="fn-cascade-val">{cfg['cascade_small_pct']:.0f}%</strong></label>
                <input class="fn-range" id="fn-cascade" type="range" min="0" max="90" step="1" value="{cfg['cascade_small_pct']}"/>
              </div>
              <div class="fn-field">
                <label class="fn-label" for="fn-gpu-rate">Reserved GPU Rate <strong id="fn-gpu-rate-val">${cfg['gpu_hourly_rate_usd']:.2f}/hr</strong></label>
                <input class="fn-range" id="fn-gpu-rate" type="range" min="1.0" max="12.0" step="0.1" value="{cfg['gpu_hourly_rate_usd']}"/>
              </div>
              <div class="fn-field">
                <label class="fn-label" for="fn-gpu-util">GPU Utilization <strong id="fn-gpu-util-val">{cfg['gpu_target_utilization_pct']:.0f}%</strong></label>
                <input class="fn-range" id="fn-gpu-util" type="range" min="20" max="90" step="1" value="{cfg['gpu_target_utilization_pct']}"/>
              </div>
              <div class="fn-field">
                <label class="fn-label" for="fn-ops">Platform Ops / Mo <strong id="fn-ops-val">${cfg['platform_ops_monthly_usd']:,.0f}</strong></label>
                <input class="fn-range" id="fn-ops" type="range" min="2000" max="150000" step="1000" value="{cfg['platform_ops_monthly_usd']}"/>
              </div>
              <div class="fn-field">
                <label class="fn-label" for="fn-rev">Revenue / 1k Req <strong id="fn-rev-val">${cfg['revenue_per_1k_requests_usd']:.0f}</strong></label>
                <input class="fn-range" id="fn-rev" type="range" min="1" max="250" step="1" value="{cfg['revenue_per_1k_requests_usd']}"/>
              </div>
            </div>
          </div>

          <div class="fn-panel">
            <h3>12-Month Unit Economics &amp; Margin Verdict</h3>
            <div id="fn-status-banner" class="fn-banner fn-banner--ok">
              <strong>{_esc(summ['recommended_label'])}</strong> leads on {_esc(default_sim['workload']['name'])} ({_esc(default_sim['grid_region']['name'])}): 12-month spend {_esc(_fmt_usd_compact(float(summ['hybrid_total_12m_usd'])))} vs. API {_esc(_fmt_usd_compact(float(summ['api_total_12m_usd'])))} (gross margin {mar['hybrid_gross_margin_pct']:.1f}%, +{mar['hybrid_margin_lift_pp']:.1f}pp lift).
            </div>

            <div class="fn-metrics">
              <div class="fn-metric">
                <div class="fn-metric__k">12m Frontier API</div>
                <div class="fn-metric__v" id="fn-m-api">{_esc(_fmt_usd_compact(float(summ['api_total_12m_usd'])))}</div>
                <div class="fn-metric__sub" id="fn-m-api-sub">${summ['api_usd_per_1m_tokens']:.2f}/1M tok &middot; {mar['api_gross_margin_pct']:.1f}% GM</div>
              </div>
              <div class="fn-metric">
                <div class="fn-metric__k">12m Reserved GPU</div>
                <div class="fn-metric__v" id="fn-m-gpu">{_esc(_fmt_usd_compact(float(summ['gpu_total_12m_usd'])))}</div>
                <div class="fn-metric__sub" id="fn-m-gpu-sub">Peak {summ['peak_gpus_needed']} GPUs &middot; {mar['gpu_gross_margin_pct']:.1f}% GM</div>
              </div>
              <div class="fn-metric">
                <div class="fn-metric__k">12m Hybrid Cascade</div>
                <div class="fn-metric__v" id="fn-m-hybrid">{_esc(_fmt_usd_compact(float(summ['hybrid_total_12m_usd'])))}</div>
                <div class="fn-metric__sub" id="fn-m-hybrid-sub">{sav['hybrid_cost_reduction_pct']:.1f}% vs API &middot; {mar['hybrid_gross_margin_pct']:.1f}% GM</div>
              </div>
              <div class="fn-metric">
                <div class="fn-metric__k">API vs GPU Break-Even</div>
                <div class="fn-metric__v" id="fn-m-be">{_esc(be_gpu_label)}</div>
                <div class="fn-metric__sub" id="fn-m-be-sub">Cumulative crossover: {_esc(cross_m_label)}</div>
              </div>
              <div class="fn-metric">
                <div class="fn-metric__k">Cache + Cascade Savings</div>
                <div class="fn-metric__v" id="fn-m-sav">{_esc(_fmt_usd_compact(float(sav['semantic_cache_savings_12m_usd'])))}</div>
                <div class="fn-metric__sub" id="fn-m-sav-sub">Routing lift: {_esc(_fmt_usd_compact(float(sav['cascade_savings_vs_api_12m_usd'])))}</div>
              </div>
              <div class="fn-metric">
                <div class="fn-metric__k">Carbon Intensity</div>
                <div class="fn-metric__v" id="fn-m-co2">{carb['hybrid_gco2e_per_1m_tokens']:.1f} gCO2e</div>
                <div class="fn-metric__sub" id="fn-m-co2-sub">{carb['hybrid_kwh_per_1m_tokens']:.3f} kWh/1M &middot; {carb['hybrid_tco2e_12m']:.1f} tCO2e/yr</div>
              </div>
            </div>

            <div class="fn-pills-grid">
              <div class="fn-pill-card"><span>12m Tokens</span><strong id="fn-p-tokens">{summ['total_tokens_12m_billions']:.1f}B</strong></div>
              <div class="fn-pill-card"><span>12m Revenue</span><strong id="fn-p-rev">{_esc(_fmt_usd_compact(float(mar['total_revenue_12m_usd'])))}</strong></div>
              <div class="fn-pill-card"><span>Nordic Shift Cut</span><strong id="fn-p-shift">-{carb['max_grid_shift_reduction_pct']:.1f}%</strong></div>
            </div>
          </div>
        </div>

        <div class="fn-charts-grid">
          <div class="fn-chart-card">
            <h3>12-Month Cumulative Cost Crossover</h3>
            <div id="fn-chart-crossover">{initial_crossover_svg}</div>
          </div>
          <div class="fn-chart-card">
            <h3>Carbon Intensity Across US &amp; EU Grids</h3>
            <div id="fn-chart-carbon">{initial_carbon_svg}</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Reference Enterprise Workload Matrix</h2>
        <p class="sd-lead">Baseline 12-month forecasts across all four enterprise workloads on US-Virginia (PJM) verified by the deterministic CI receipt.</p>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>Workload</th>
                <th>Base QPS</th>
                <th>12m API</th>
                <th>12m GPU</th>
                <th>12m Hybrid</th>
                <th>GPU Break-Even</th>
                <th>Margin (API &rarr; Hybrid)</th>
                <th>Hybrid gCO2e/1M</th>
              </tr>
            </thead>
            <tbody>{bench_rows}</tbody>
          </table>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Signed Verification Receipt &amp; 8 FinOps Invariants</h2>
        <p class="sd-lead">Canonical timestamp-free SHA-256 receipt <code>experiments/results/finops_receipt.json</code> (digest <code>{_esc(receipt_sha)}</code>).</p>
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
      </section>
    </div>

    <script>
    (function() {{
      const PAYLOAD = {payload_json_safe};
      const WORKLOAD_CATALOG = PAYLOAD.workloads;
      const GRID_REGION_CATALOG = PAYLOAD.grid_regions;
      const DEFAULT_CONFIG = PAYLOAD.default_config;
      const C = PAYLOAD.constants;

      let activeWorkloadId = DEFAULT_CONFIG.workload;
      let activeGridId = DEFAULT_CONFIG.grid_region;
      let liveMode = false;

      const modeBadge = document.getElementById("fn-mode-badge");
      fetch("runtime-mode.json")
        .then(function(r) {{ return r.ok ? r.json() : null; }})
        .then(function(d) {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          if (modeBadge) modeBadge.textContent = liveMode ? "LIVE PYTHON" : "STATIC JS";
        }})
        .catch(function() {{
          liveMode = false;
          if (modeBadge) modeBadge.textContent = "STATIC JS";
        }});

      function round2(v) {{
        return Math.round((Number(v) + Number.EPSILON) * 100) / 100;
      }}

      function round4(v) {{
        return Math.round((Number(v) + Number.EPSILON) * 10000) / 10000;
      }}

      function forecastFinopsStatic(rawCfg) {{
        const wlId = (rawCfg && rawCfg.workload && WORKLOAD_CATALOG[rawCfg.workload]) ? rawCfg.workload : DEFAULT_CONFIG.workload;
        const gridId = (rawCfg && rawCfg.grid_region && GRID_REGION_CATALOG[rawCfg.grid_region]) ? rawCfg.grid_region : DEFAULT_CONFIG.grid_region;
        const wl = WORKLOAD_CATALOG[wlId];
        const grid = GRID_REGION_CATALOG[gridId];

        const cfg = Object.assign({{}}, DEFAULT_CONFIG, {{
          workload: wlId,
          grid_region: gridId,
          base_qps: wl.default_qps,
          monthly_growth_pct: wl.default_monthly_growth_pct,
          semantic_cache_hit_pct: wl.default_semantic_cache_hit_pct,
          cascade_small_pct: wl.default_cascade_small_pct,
          revenue_per_1k_requests_usd: wl.default_revenue_per_1k_requests_usd,
        }}, rawCfg || {{}});

        const avgIn = Number(wl.avg_input_tokens);
        const avgOut = Number(wl.avg_output_tokens);
        const tokensPerReq = avgIn + avgOut;

        const baseQps = Number(cfg.base_qps);
        const growthRate = Number(cfg.monthly_growth_pct) / 100.0;
        const cacheHitPct = Number(cfg.semantic_cache_hit_pct);
        const cacheMiss = 1.0 - (cacheHitPct / 100.0);
        const cascadeSmallPct = Number(cfg.cascade_small_pct);
        const smallFrac = cascadeSmallPct / 100.0;
        const gpuHourly = Number(cfg.gpu_hourly_rate_usd);
        const gpuUtil = Number(cfg.gpu_target_utilization_pct) / 100.0;
        const opsMonthly = Number(cfg.platform_ops_monthly_usd);
        const revPer1k = Number(cfg.revenue_per_1k_requests_usd);

        const usableTpsPerGpu = Number(wl.gpu_tokens_per_sec_per_gpu) * gpuUtil;
        const gpuPowerKwhPerGpuMo = C.GPU_POWER_KW * C.HOURS_PER_MONTH * Number(grid.pue);
        const gpuMonthlyUnitCost = gpuHourly * C.HOURS_PER_MONTH + gpuPowerKwhPerGpuMo * Number(grid.power_usd_per_kwh);

        const monthlyTrajectory = [];
        let cumApi = 0.0;
        let cumGpu = 0.0;
        let cumHybrid = 0.0;
        let cumApiUncached = 0.0;
        let cumRevenue = 0.0;
        let totalRequests12m = 0.0;
        let totalTokens12m = 0.0;
        let maxGpusNeeded = C.MIN_HA_GPUS;
        let crossoverMonthGpu = null;
        let crossoverMonthHybrid = null;

        for (let month = 1; month <= C.FORECAST_MONTHS; month += 1) {{
          const qpsM = baseQps * Math.pow(1.0 + growthRate, month - 1);
          const reqM = qpsM * C.SECONDS_PER_MONTH;
          const inTokM = reqM * avgIn;
          const outTokM = reqM * avgOut;
          const totTokM = inTokM + outTokM;

          const cacheLookupUsd = cacheHitPct > 0.0 ? (reqM / 1e6) * C.CACHE_LOOKUP_USD_PER_1M_REQ : 0.0;
          const apiUncachedM = (inTokM / 1e6) * Number(wl.frontier_input_usd_per_1m) + (outTokM / 1e6) * Number(wl.frontier_output_usd_per_1m);
          const apiCostM = apiUncachedM * cacheMiss + cacheLookupUsd;

          const effTpsM = qpsM * tokensPerReq * cacheMiss;
          const gpusNeededM = Math.max(C.MIN_HA_GPUS, Math.ceil(effTpsM / usableTpsPerGpu));
          if (gpusNeededM > maxGpusNeeded) maxGpusNeeded = gpusNeededM;
          const gpuCostM = opsMonthly + gpusNeededM * gpuMonthlyUnitCost + cacheLookupUsd;

          const smallTokenCostM = ((inTokM / 1e6) * Number(wl.small_input_usd_per_1m) + (outTokM / 1e6) * Number(wl.small_output_usd_per_1m)) * cacheMiss * smallFrac;
          const frontierEscalationM = apiUncachedM * cacheMiss * (1.0 - smallFrac);
          const routerOverheadM = (inTokM / 1e6) * C.ROUTER_USD_PER_1M_IN_TOK * cacheMiss + opsMonthly * C.HYBRID_OPS_FRACTION;
          const hybridCostM = smallTokenCostM + frontierEscalationM + routerOverheadM + cacheLookupUsd;

          const revM = (reqM / 1000.0) * revPer1k;

          cumApi += apiCostM;
          cumGpu += gpuCostM;
          cumHybrid += hybridCostM;
          cumApiUncached += apiUncachedM;
          cumRevenue += revM;
          totalRequests12m += reqM;
          totalTokens12m += totTokM;

          if (crossoverMonthGpu === null && cumGpu <= cumApi) crossoverMonthGpu = month;
          if (crossoverMonthHybrid === null && cumHybrid <= cumApi) crossoverMonthHybrid = month;

          monthlyTrajectory.push({{
            month: month,
            qps: round2(qpsM),
            gpus_needed: gpusNeededM,
            tokens_billions: round4(totTokM / 1e9),
            api_monthly_usd: round2(apiCostM),
            gpu_monthly_usd: round2(gpuCostM),
            hybrid_monthly_usd: round2(hybridCostM),
            api_cumulative_usd: round2(cumApi),
            gpu_cumulative_usd: round2(cumGpu),
            hybrid_cumulative_usd: round2(cumHybrid),
            revenue_monthly_usd: round2(revM),
          }});
        }}

        const apiPerQps = (C.SECONDS_PER_MONTH / 1e6) * (avgIn * Number(wl.frontier_input_usd_per_1m) + avgOut * Number(wl.frontier_output_usd_per_1m)) * cacheMiss;
        const gpusPerQps = (tokensPerReq * cacheMiss) / usableTpsPerGpu;
        const gpuVarPerQps = gpusPerQps * gpuMonthlyUnitCost;

        let beQpsGpu = null;
        if (apiPerQps > gpuVarPerQps) {{
          const floorQps = (opsMonthly + C.MIN_HA_GPUS * gpuMonthlyUnitCost) / apiPerQps;
          if (floorQps * gpusPerQps <= C.MIN_HA_GPUS) {{
            beQpsGpu = round2(floorQps);
          }} else {{
            beQpsGpu = round2(opsMonthly / (apiPerQps - gpuVarPerQps));
          }}
        }}

        const smallPerQps = (C.SECONDS_PER_MONTH / 1e6) * (avgIn * Number(wl.small_input_usd_per_1m) + avgOut * Number(wl.small_output_usd_per_1m)) * cacheMiss;
        const routerVarPerQps = (C.SECONDS_PER_MONTH / 1e6) * avgIn * C.ROUTER_USD_PER_1M_IN_TOK * cacheMiss;
        const hybridVarPerQps = apiPerQps * (1.0 - smallFrac) + smallPerQps * smallFrac + routerVarPerQps;
        const beQpsHybrid = apiPerQps > hybridVarPerQps ? round2((opsMonthly * C.HYBRID_OPS_FRACTION) / (apiPerQps - hybridVarPerQps)) : null;

        const cacheSavings12m = Math.max(0.0, cumApiUncached - cumApi);
        const cascadeSavingsVsApi12m = cumApi - cumHybrid;
        const gpuSavingsVsApi12m = cumApi - cumGpu;

        const gmApiPct = ((cumRevenue - cumApi) / cumRevenue) * 100.0;
        const gmGpuPct = ((cumRevenue - cumGpu) / cumRevenue) * 100.0;
        const gmHybridPct = ((cumRevenue - cumHybrid) / cumRevenue) * 100.0;

        const modeTotals = [
          ["api", cumApi, "Frontier API"],
          ["reserved_gpu", cumGpu, "Reserved Self-Hosted GPU"],
          ["hybrid_cascade", cumHybrid, "Hybrid Model-Cascading"],
        ];
        modeTotals.sort(function(a, b) {{ return a[1] - b[1]; }});
        const recommendedMode = modeTotals[0][0];
        const recommendedLabel = modeTotals[0][2];

        const millions12m = totalTokens12m / 1e6;
        const gridComparison = Object.keys(GRID_REGION_CATALOG).map(function(gid) {{
          const g = GRID_REGION_CATALOG[gid];
          const pue = Number(g.pue);
          const intensity = Number(g.gco2e_per_kwh);
          const cacheHit = cacheHitPct / 100.0;
          const apiWh = Number(wl.api_energy_wh_per_1m_tokens) * cacheMiss + C.CACHE_LOOKUP_WH_PER_1M_TOK * cacheHit;
          const gpuWh = Number(wl.gpu_energy_wh_per_1m_tokens) * cacheMiss + C.CACHE_LOOKUP_WH_PER_1M_TOK * cacheHit;
          const hybridCompWh = Number(wl.api_energy_wh_per_1m_tokens) * (1.0 - smallFrac) + Number(wl.hybrid_energy_wh_per_1m_tokens) * smallFrac;
          const hybridWh = hybridCompWh * cacheMiss + C.CACHE_LOOKUP_WH_PER_1M_TOK * cacheHit;

          const apiKwh1m = (apiWh * pue) / 1000.0;
          const gpuKwh1m = (gpuWh * pue) / 1000.0;
          const hybridKwh1m = (hybridWh * pue) / 1000.0;

          const apiGco21m = apiKwh1m * intensity;
          const gpuGco21m = gpuKwh1m * intensity;
          const hybridGco21m = hybridKwh1m * intensity;

          return {{
            grid_region: g.id,
            name: g.name,
            region_group: g.region_group,
            gco2e_per_kwh: round2(intensity),
            pue: round2(pue),
            renewable_pct: round2(Number(g.renewable_pct)),
            api_kwh_per_1m_tokens: round4(apiKwh1m),
            gpu_kwh_per_1m_tokens: round4(gpuKwh1m),
            hybrid_kwh_per_1m_tokens: round4(hybridKwh1m),
            api_gco2e_per_1m_tokens: round2(apiGco21m),
            gpu_gco2e_per_1m_tokens: round2(gpuGco21m),
            hybrid_gco2e_per_1m_tokens: round2(hybridGco21m),
            api_mwh_12m: round2((apiKwh1m * millions12m) / 1000.0),
            gpu_mwh_12m: round2((gpuKwh1m * millions12m) / 1000.0),
            hybrid_mwh_12m: round2((hybridKwh1m * millions12m) / 1000.0),
            api_tco2e_12m: round2((apiGco21m * millions12m) / 1e6),
            gpu_tco2e_12m: round2((gpuGco21m * millions12m) / 1e6),
            hybrid_tco2e_12m: round2((hybridGco21m * millions12m) / 1e6),
          }};
        }});

        const activeCarbon = gridComparison.find(function(x) {{ return x.grid_region === gridId; }});
        let cleanest = gridComparison[0];
        let dirtiest = gridComparison[0];
        gridComparison.forEach(function(item) {{
          if (item.hybrid_gco2e_per_1m_tokens < cleanest.hybrid_gco2e_per_1m_tokens) cleanest = item;
          if (item.hybrid_gco2e_per_1m_tokens > dirtiest.hybrid_gco2e_per_1m_tokens) dirtiest = item;
        }});
        const maxCarbonReductionPct = ((dirtiest.hybrid_gco2e_per_1m_tokens - cleanest.hybrid_gco2e_per_1m_tokens) / dirtiest.hybrid_gco2e_per_1m_tokens) * 100.0;

        return {{
          workload: {{
            id: wl.id,
            name: wl.name,
            description: wl.description,
            avg_input_tokens: wl.avg_input_tokens,
            avg_output_tokens: wl.avg_output_tokens,
          }},
          grid_region: {{
            id: grid.id,
            name: grid.name,
            region_group: grid.region_group,
            gco2e_per_kwh: grid.gco2e_per_kwh,
            pue: grid.pue,
            renewable_pct: grid.renewable_pct,
          }},
          config: cfg,
          summary: {{
            recommended_mode: recommendedMode,
            recommended_label: recommendedLabel,
            total_requests_12m_millions: round2(totalRequests12m / 1e6),
            total_tokens_12m_billions: round2(totalTokens12m / 1e9),
            peak_gpus_needed: maxGpusNeeded,
            api_total_12m_usd: round2(cumApi),
            gpu_total_12m_usd: round2(cumGpu),
            hybrid_total_12m_usd: round2(cumHybrid),
            api_usd_per_1m_tokens: round4(cumApi / millions12m),
            gpu_usd_per_1m_tokens: round4(cumGpu / millions12m),
            hybrid_usd_per_1m_tokens: round4(cumHybrid / millions12m),
            break_even_qps_api_vs_gpu: beQpsGpu,
            break_even_qps_api_vs_hybrid: beQpsHybrid,
            crossover_month_gpu: crossoverMonthGpu,
            crossover_month_hybrid: crossoverMonthHybrid,
          }},
          savings: {{
            api_uncached_12m_usd: round2(cumApiUncached),
            semantic_cache_savings_12m_usd: round2(cacheSavings12m),
            cascade_savings_vs_api_12m_usd: round2(cascadeSavingsVsApi12m),
            gpu_savings_vs_api_12m_usd: round2(gpuSavingsVsApi12m),
            hybrid_cost_reduction_pct: round2((cascadeSavingsVsApi12m / cumApi) * 100.0),
            gpu_cost_reduction_pct: round2((gpuSavingsVsApi12m / cumApi) * 100.0),
          }},
          margins: {{
            total_revenue_12m_usd: round2(cumRevenue),
            api_gross_margin_pct: round2(gmApiPct),
            gpu_gross_margin_pct: round2(gmGpuPct),
            hybrid_gross_margin_pct: round2(gmHybridPct),
            hybrid_margin_lift_pp: round2(gmHybridPct - gmApiPct),
            gpu_margin_lift_pp: round2(gmGpuPct - gmApiPct),
          }},
          carbon: Object.assign({{}}, activeCarbon, {{
            cleanest_grid: cleanest.grid_region,
            dirtiest_grid: dirtiest.grid_region,
            max_grid_shift_reduction_pct: round2(maxCarbonReductionPct),
          }}),
          grid_comparison: gridComparison,
          monthly_trajectory: monthlyTrajectory,
          mode: "static_browser_simulator",
        }};
      }}

      function fmtUsdCompact(val) {{
        const absV = Math.abs(val);
        const sign = val < 0 ? "-" : "";
        if (absV >= 1e6) return sign + "$" + (absV / 1e6).toFixed(2) + "M";
        if (absV >= 1e3) return sign + "$" + Math.round(absV / 1e3) + "k";
        return sign + "$" + Math.round(absV);
      }}

      function renderCrossoverSvg(sim) {{
        const w = 720, h = 320, pl = 78, pr = 28, pt = 44, pb = 48;
        const pw = w - pl - pr, ph = h - pt - pb;
        const traj = sim.monthly_trajectory;
        let maxVal = 10000.0;
        traj.forEach(function(m) {{
          if (m.api_cumulative_usd > maxVal) maxVal = m.api_cumulative_usd;
          if (m.gpu_cumulative_usd > maxVal) maxVal = m.gpu_cumulative_usd;
          if (m.hybrid_cumulative_usd > maxVal) maxVal = m.hybrid_cumulative_usd;
        }});
        const mag = Math.pow(10, Math.max(3, Math.floor(Math.log10(maxVal))));
        const stepBase = mag / 2.0;
        const yMax = Math.ceil(maxVal / stepBase) * stepBase;

        function sx(i) {{ return pl + (i / Math.max(1, traj.length - 1)) * pw; }}
        function sy(u) {{ return pt + ph - (Math.max(0, Math.min(yMax, u)) / yMax) * ph; }}

        let gridY = "";
        for (let i = 0; i < 5; i += 1) {{
          const yv = (yMax / 4.0) * i;
          const yp = sy(yv);
          gridY += '<line x1="' + pl + '" y1="' + yp.toFixed(1) + '" x2="' + (pl + pw) + '" y2="' + yp.toFixed(1) + '" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>' +
            '<text x="' + (pl - 8) + '" y="' + (yp + 3.5).toFixed(1) + '" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">' + fmtUsdCompact(yv) + '</text>';
        }}
        let gridX = "";
        traj.forEach(function(r, i) {{
          gridX += '<text x="' + sx(i).toFixed(1) + '" y="' + (pt + ph + 16) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">M' + r.month + '</text>';
        }});

        function poly(key, color, dash) {{
          const pts = traj.map(function(r, i) {{ return sx(i).toFixed(1) + "," + sy(r[key]).toFixed(1); }}).join(" ");
          const dashAttr = dash ? ' stroke-dasharray="' + dash + '"' : "";
          let dots = "";
          [0, 5, traj.length - 1].forEach(function(i) {{
            dots += '<circle cx="' + sx(i).toFixed(1) + '" cy="' + sy(traj[i][key]).toFixed(1) + '" r="3.2" fill="' + color + '"/>';
          }});
          return '<polyline fill="none" stroke="' + color + '" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"' + dashAttr + ' points="' + pts + '"/>' + dots;
        }}

        let crossSvg = "";
        const cm = sim.summary.crossover_month_gpu;
        if (cm !== null && cm >= 1 && cm <= traj.length) {{
          const cx = sx(cm - 1);
          const lx = Math.min(pl + pw - 42, Math.max(pl + 42, cx));
          crossSvg = '<line x1="' + cx.toFixed(1) + '" y1="' + (pt - 4) + '" x2="' + cx.toFixed(1) + '" y2="' + (pt + ph) + '" stroke="var(--rust)" stroke-width="1.6" stroke-dasharray="5 4"/>' +
            '<text x="' + lx.toFixed(1) + '" y="' + (pt - 8) + '" text-anchor="middle" fill="var(--rust)" font-family="var(--font-label)" font-size="10.5" font-weight="700">GPU Crossover M' + cm + '</text>';
        }}

        const legend =
          '<rect x="' + pl + '" y="11" width="12" height="4" rx="2" fill="var(--hold)"/>' +
          '<text x="' + (pl + 17) + '" y="17" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Frontier API</text>' +
          '<rect x="' + (pl + 115) + '" y="11" width="12" height="4" rx="2" fill="var(--mark-1)"/>' +
          '<text x="' + (pl + 132) + '" y="17" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Reserved GPU</text>' +
          '<rect x="' + (pl + 240) + '" y="11" width="12" height="4" rx="2" fill="var(--rust)"/>' +
          '<text x="' + (pl + 257) + '" y="17" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Hybrid Cascade</text>';

        return '<svg class="sd-svg" id="fn-svg-crossover" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="12-month cumulative cost crossover comparing Frontier API, Reserved Self-Hosted GPU, and Hybrid Model-Cascading">' +
          '<rect x="0" y="0" width="' + w + '" height="' + h + '" rx="6" fill="var(--sand)" stroke="var(--line)"/>' +
          legend + gridY + gridX + crossSvg +
          poly("api_cumulative_usd", "var(--hold)", "6 3") +
          poly("gpu_cumulative_usd", "var(--mark-1)", "") +
          poly("hybrid_cumulative_usd", "var(--rust)", "") +
          '<line x1="' + pl + '" y1="' + (pt + ph) + '" x2="' + (pl + pw) + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>' +
          '<line x1="' + pl + '" y1="' + pt + '" x2="' + pl + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>' +
          '<text x="' + (pl + pw / 2).toFixed(1) + '" y="' + (h - 8) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">12-Month Cumulative Spend (USD) \u00b7 API vs. Reserved GPU vs. Hybrid Model-Cascading</text></svg>';
      }}

      function renderCarbonSvg(sim) {{
        const w = 720, h = 300, pl = 164, pr = 96, pt = 42, pb = 44;
        const pw = w - pl - pr, ph = h - pt - pb;
        const grids = sim.grid_comparison;
        const activeGrid = sim.grid_region.id;
        let maxCo2 = 50.0;
        grids.forEach(function(g) {{ if (g.api_gco2e_per_1m_tokens > maxCo2) maxCo2 = g.api_gco2e_per_1m_tokens; }});
        const xMax = Math.ceil(maxCo2 / 25.0) * 25.0;
        function sx(v) {{ return pl + (Math.max(0, Math.min(xMax, v)) / xMax) * pw; }}

        let gridX = "";
        for (let i = 0; i < 5; i += 1) {{
          const xv = (xMax / 4.0) * i;
          const xp = sx(xv);
          gridX += '<line x1="' + xp.toFixed(1) + '" y1="' + pt + '" x2="' + xp.toFixed(1) + '" y2="' + (pt + ph) + '" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>' +
            '<text x="' + xp.toFixed(1) + '" y="' + (pt + ph + 16) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">' + Math.round(xv) + 'g</text>';
        }}
        const legend =
          '<rect x="' + pl + '" y="12" width="10" height="10" rx="2" fill="var(--mark-2)"/>' +
          '<text x="' + (pl + 14) + '" y="21" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Frontier API</text>' +
          '<rect x="' + (pl + 108) + '" y="12" width="10" height="10" rx="2" fill="var(--peach)"/>' +
          '<text x="' + (pl + 122) + '" y="21" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Reserved GPU</text>' +
          '<rect x="' + (pl + 228) + '" y="12" width="10" height="10" rx="2" fill="var(--rust)"/>' +
          '<text x="' + (pl + 242) + '" y="21" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Hybrid Cascade</text>';

        const rowSlot = ph / Math.max(1, grids.length);
        const barH = Math.min(11.0, (rowSlot - 12.0) / 3.0);
        let bars = "";
        grids.forEach(function(g, idx) {{
          const y0 = pt + idx * rowSlot;
          const cy = y0 + rowSlot / 2.0;
          const isActive = g.grid_region === activeGrid;
          if (isActive) {{
            bars += '<rect x="' + pl + '" y="' + (y0 + 3).toFixed(1) + '" width="' + pw + '" height="' + (rowSlot - 6).toFixed(1) + '" rx="3" fill="var(--peach-soft)" opacity="0.5"/>';
          }}
          bars += '<text x="' + (pl - 8) + '" y="' + (cy + 4).toFixed(1) + '" text-anchor="end" fill="' + (isActive ? "var(--rust)" : "var(--ink)") + '" font-family="var(--font-label)" font-size="11" font-weight="' + (isActive ? "700" : "500") + '">' + g.name + '</text>';
          const barTop = cy - (barH * 3.0 + 4.0) / 2.0;
          [
            ["api_gco2e_per_1m_tokens", "var(--mark-2)"],
            ["gpu_gco2e_per_1m_tokens", "var(--peach)"],
            ["hybrid_gco2e_per_1m_tokens", "var(--rust)"],
          ].forEach(function(pair, sIdx) {{
            const bw = Math.max(2.0, sx(g[pair[0]]) - pl);
            const by = barTop + sIdx * (barH + 2.0);
            bars += '<rect x="' + pl.toFixed(1) + '" y="' + by.toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + barH.toFixed(1) + '" rx="2" fill="' + pair[1] + '" stroke="var(--sand)" stroke-width="0.5"/>';
          }});
          const rx = Math.min(w - 4, sx(g.api_gco2e_per_1m_tokens) + 6.0);
          bars += '<text x="' + rx.toFixed(1) + '" y="' + (cy + 3.5).toFixed(1) + '" text-anchor="start" fill="var(--muted)" font-family="var(--font-label)" font-size="10">' + g.hybrid_gco2e_per_1m_tokens.toFixed(1) + 'g / ' + g.hybrid_kwh_per_1m_tokens.toFixed(2) + 'kWh</text>';
        }});

        return '<svg class="sd-svg" id="fn-svg-carbon" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="Carbon intensity in gCO2e and kWh per 1M tokens across US and EU electricity grid regions">' +
          '<rect x="0" y="0" width="' + w + '" height="' + h + '" rx="6" fill="var(--sand)" stroke="var(--line)"/>' +
          legend + gridX + bars +
          '<line x1="' + pl + '" y1="' + (pt + ph) + '" x2="' + (pl + pw) + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>' +
          '<line x1="' + pl + '" y1="' + pt + '" x2="' + pl + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>' +
          '<text x="' + (pl + pw / 2).toFixed(1) + '" y="' + (h - 8) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Carbon Intensity (gCO2e per 1M Tokens) \u00b7 US &amp; EU Grid Regions (Right: Hybrid gCO2e / kWh)</text></svg>';
      }}

      function readConfig() {{
        return {{
          workload: activeWorkloadId,
          grid_region: activeGridId,
          base_qps: parseFloat(document.getElementById("fn-qps").value),
          monthly_growth_pct: parseFloat(document.getElementById("fn-growth").value),
          semantic_cache_hit_pct: parseFloat(document.getElementById("fn-cache").value),
          cascade_small_pct: parseFloat(document.getElementById("fn-cascade").value),
          gpu_hourly_rate_usd: parseFloat(document.getElementById("fn-gpu-rate").value),
          gpu_target_utilization_pct: parseFloat(document.getElementById("fn-gpu-util").value),
          platform_ops_monthly_usd: parseFloat(document.getElementById("fn-ops").value),
          revenue_per_1k_requests_usd: parseFloat(document.getElementById("fn-rev").value),
        }};
      }}

      function syncLabels(cfg) {{
        document.getElementById("fn-qps-val").textContent = cfg.base_qps.toFixed(1) + " QPS";
        document.getElementById("fn-growth-val").textContent = cfg.monthly_growth_pct.toFixed(1) + "%";
        document.getElementById("fn-cache-val").textContent = Math.round(cfg.semantic_cache_hit_pct) + "%";
        document.getElementById("fn-cascade-val").textContent = Math.round(cfg.cascade_small_pct) + "%";
        document.getElementById("fn-gpu-rate-val").textContent = "$" + cfg.gpu_hourly_rate_usd.toFixed(2) + "/hr";
        document.getElementById("fn-gpu-util-val").textContent = Math.round(cfg.gpu_target_utilization_pct) + "%";
        document.getElementById("fn-ops-val").textContent = "$" + Math.round(cfg.platform_ops_monthly_usd).toLocaleString();
        document.getElementById("fn-rev-val").textContent = "$" + Math.round(cfg.revenue_per_1k_requests_usd);
      }}

      function applyResult(res) {{
        const s = res.summary, sav = res.savings, m = res.margins, carb = res.carbon;
        const banner = document.getElementById("fn-status-banner");
        const bestGm = s.recommended_mode === "reserved_gpu" ? m.gpu_gross_margin_pct : (s.recommended_mode === "hybrid_cascade" ? m.hybrid_gross_margin_pct : m.api_gross_margin_pct);
        const bestSpend = s.recommended_mode === "reserved_gpu" ? s.gpu_total_12m_usd : (s.recommended_mode === "hybrid_cascade" ? s.hybrid_total_12m_usd : s.api_total_12m_usd);
        banner.className = bestGm >= 50.0 ? "fn-banner fn-banner--ok" : "fn-banner fn-banner--warn";
        banner.textContent = s.recommended_label + " leads on " + res.workload.name + " (" + res.grid_region.name + "): 12-month spend " + fmtUsdCompact(bestSpend) + " vs. API " + fmtUsdCompact(s.api_total_12m_usd) + " (gross margin " + bestGm.toFixed(1) + "%).";

        document.getElementById("fn-m-api").textContent = fmtUsdCompact(s.api_total_12m_usd);
        document.getElementById("fn-m-api-sub").textContent = "$" + s.api_usd_per_1m_tokens.toFixed(2) + "/1M tok \u00b7 " + m.api_gross_margin_pct.toFixed(1) + "% GM";
        document.getElementById("fn-m-gpu").textContent = fmtUsdCompact(s.gpu_total_12m_usd);
        document.getElementById("fn-m-gpu-sub").textContent = "Peak " + s.peak_gpus_needed + " GPUs \u00b7 " + m.gpu_gross_margin_pct.toFixed(1) + "% GM";
        document.getElementById("fn-m-hybrid").textContent = fmtUsdCompact(s.hybrid_total_12m_usd);
        document.getElementById("fn-m-hybrid-sub").textContent = sav.hybrid_cost_reduction_pct.toFixed(1) + "% vs API \u00b7 " + m.hybrid_gross_margin_pct.toFixed(1) + "% GM";
        document.getElementById("fn-m-be").textContent = s.break_even_qps_api_vs_gpu !== null ? s.break_even_qps_api_vs_gpu.toFixed(2) + " QPS" : "N/A";
        document.getElementById("fn-m-be-sub").textContent = "Cumulative crossover: " + (s.crossover_month_gpu !== null ? "Month " + s.crossover_month_gpu : "Beyond M12");
        document.getElementById("fn-m-sav").textContent = fmtUsdCompact(sav.semantic_cache_savings_12m_usd);
        document.getElementById("fn-m-sav-sub").textContent = "Routing lift: " + fmtUsdCompact(sav.cascade_savings_vs_api_12m_usd);
        document.getElementById("fn-m-co2").textContent = carb.hybrid_gco2e_per_1m_tokens.toFixed(1) + " gCO2e";
        document.getElementById("fn-m-co2-sub").textContent = carb.hybrid_kwh_per_1m_tokens.toFixed(3) + " kWh/1M \u00b7 " + carb.hybrid_tco2e_12m.toFixed(1) + " tCO2e/yr";

        document.getElementById("fn-p-tokens").textContent = s.total_tokens_12m_billions.toFixed(1) + "B";
        document.getElementById("fn-p-rev").textContent = fmtUsdCompact(m.total_revenue_12m_usd);
        document.getElementById("fn-p-shift").textContent = "-" + carb.max_grid_shift_reduction_pct.toFixed(1) + "%";

        document.getElementById("fn-chart-crossover").innerHTML = renderCrossoverSvg(res);
        document.getElementById("fn-chart-carbon").innerHTML = renderCarbonSvg(res);
      }}

      function runForecast() {{
        const cfg = readConfig();
        syncLabels(cfg);
        if (liveMode) {{
          fetch("/api/finops/forecast", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(cfg),
          }})
            .then(function(r) {{ return r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status)); }})
            .then(function(res) {{ applyResult(res); }})
            .catch(function() {{ applyResult(forecastFinopsStatic(cfg)); }});
        }} else {{
          applyResult(forecastFinopsStatic(cfg));
        }}
      }}

      function applyWorkloadPreset(wlId) {{
        const wl = WORKLOAD_CATALOG[wlId];
        if (!wl) return;
        activeWorkloadId = wlId;
        document.getElementById("fn-qps").value = String(wl.default_qps);
        document.getElementById("fn-growth").value = String(wl.default_monthly_growth_pct);
        document.getElementById("fn-cache").value = String(wl.default_semantic_cache_hit_pct);
        document.getElementById("fn-cascade").value = String(wl.default_cascade_small_pct);
        document.getElementById("fn-rev").value = String(wl.default_revenue_per_1k_requests_usd);
        runForecast();
      }}

      [
        "fn-qps", "fn-growth", "fn-cache", "fn-cascade",
        "fn-gpu-rate", "fn-gpu-util", "fn-ops", "fn-rev"
      ].forEach(function(id) {{
        const el = document.getElementById(id);
        if (el) {{
          el.addEventListener("input", runForecast);
          el.addEventListener("change", runForecast);
        }}
      }});

      document.querySelectorAll("[data-workload]").forEach(function(btn) {{
        btn.addEventListener("click", function() {{
          document.querySelectorAll("[data-workload]").forEach(function(b) {{ b.classList.remove("fn-btn--primary"); }});
          btn.classList.add("fn-btn--primary");
          applyWorkloadPreset(btn.getAttribute("data-workload"));
        }});
      }});

      document.querySelectorAll("[data-grid]").forEach(function(btn) {{
        btn.addEventListener("click", function() {{
          document.querySelectorAll("[data-grid]").forEach(function(b) {{ b.classList.remove("fn-btn--primary"); }});
          btn.classList.add("fn-btn--primary");
          activeGridId = btn.getAttribute("data-grid");
          runForecast();
        }});
      }});
    }})();
    </script>
    """

    return page_shell("Enterprise AI FinOps & Carbon Ledger", "finops-lab", body, extra_style=extra_style)
