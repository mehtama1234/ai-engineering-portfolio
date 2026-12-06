"""HTML generator for site/roofline.html (GPU Roofline & Diurnal Autoscaling Simulator)."""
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

from ai_jobs.roofline_sim import (
    ACCELERATOR_CATALOG,
    DEFAULT_CONFIG,
    DIURNAL_CURVE_24H,
    MODEL_CATALOG,
    QUANT_CATALOG,
    load_or_run_receipt,
    simulate_roofline,
)


def _esc(v: Any) -> str:
    return html.escape(str(v if v is not None else ""), quote=True)


def _render_roofline_svg(sim: dict[str, Any]) -> str:
    """Render an initial server-side inline theme-aware log-log Roofline SVG."""
    w, h = 680, 340
    pl, pr, pt, pb = 64, 28, 34, 48
    pw, ph = w - pl - pr, h - pt - pb

    min_x, max_x = math.log10(0.5), math.log10(4096.0)
    min_y, max_y = math.log10(1.0), math.log10(10000.0)

    def sx(ai: float) -> float:
        clamped = max(0.5, min(4096.0, ai))
        return pl + ((math.log10(clamped) - min_x) / (max_x - min_x)) * pw

    def sy(tf: float) -> float:
        clamped = max(1.0, min(10000.0, tf))
        return pt + ph - ((math.log10(clamped) - min_y) / (max_y - min_y)) * ph

    hw = sim["hardware"]
    rf = sim["roofline"]
    curve = sim["roofline_curve_points"]

    pts = " ".join(
        f"{sx(p['ai_flops_per_byte']):.1f},{sy(p['attainable_tflops']):.1f}"
        for p in curve
    )
    ridge_x = sx(rf["ridge_point_flops_per_byte"])
    ridge_y = sy(hw["peak_tflops"])
    dec_x = sx(rf["decode_ai_flops_per_byte"])
    dec_y = sy(rf["attainable_decode_tflops"])
    pre_x = sx(rf["prefill_ai_flops_per_byte"])
    pre_y = sy(rf["attainable_prefill_tflops"])

    x_ticks = [1, 4, 16, 64, 256, 1024, 4096]
    y_ticks = [1, 10, 100, 1000, 10000]

    grid_x = "".join(
        f'<line x1="{sx(t):.1f}" y1="{pt}" x2="{sx(t):.1f}" y2="{pt + ph}" '
        f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        f'<text x="{sx(t):.1f}" y="{pt + ph + 18}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11">{t}</text>'
        for t in x_ticks
    )
    grid_y = "".join(
        f'<line x1="{pl}" y1="{sy(t):.1f}" x2="{pl + pw}" y2="{sy(t):.1f}" '
        f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        f'<text x="{pl - 8}" y="{sy(t) + 4:.1f}" text-anchor="end" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11">{t}</text>'
        for t in y_ticks
    )

    dec_fill = "var(--hold)" if rf["decode_regime"] == "memory_bandwidth_bound" else "var(--rust)"
    return (
        f'<svg class="sd-svg" id="rf-svg-roofline" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="Log-log GPU Roofline chart showing ridge point, prefill, and decode operating points">'
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
        f"{grid_x}{grid_y}"
        f'<line x1="{pl}" y1="{pt + ph}" x2="{pl + pw}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<line x1="{pl}" y1="{pt}" x2="{pl}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<line x1="{ridge_x:.1f}" y1="{ridge_y:.1f}" x2="{ridge_x:.1f}" y2="{pt + ph}" '
        f'stroke="var(--line-strong)" stroke-width="1.5" stroke-dasharray="5 4"/>'
        f'<polyline fill="none" stroke="var(--rust)" stroke-width="3" points="{pts}"/>'
        f'<circle cx="{ridge_x:.1f}" cy="{ridge_y:.1f}" r="5" fill="var(--paper)" stroke="var(--rust)" stroke-width="2.5"/>'
        f'<text x="{min(pl + pw - 90, ridge_x + 8):.1f}" y="{max(pt + 14, ridge_y - 8):.1f}" '
        f'fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Ridge {rf["ridge_point_flops_per_byte"]:.1f} F/B</text>'
        f'<circle cx="{dec_x:.1f}" cy="{dec_y:.1f}" r="6.5" fill="{dec_fill}" stroke="var(--paper)" stroke-width="2"/>'
        f'<text x="{min(pl + pw - 110, dec_x + 10):.1f}" y="{min(pt + ph - 8, dec_y + 4):.1f}" '
        f'fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Decode ({rf["decode_ai_flops_per_byte"]:.1f} F/B)</text>'
        f'<circle cx="{pre_x:.1f}" cy="{pre_y:.1f}" r="6.5" fill="var(--mark-1)" stroke="var(--paper)" stroke-width="2"/>'
        f'<text x="{max(pl + 8, min(pl + pw - 125, pre_x - 45)):.1f}" y="{max(pt + 16, pre_y + 18):.1f}" '
        f'fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Prefill ({rf["prefill_ai_flops_per_byte"]:.1f} F/B)</text>'
        f'<text x="{pl + pw / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11.5" font-weight="600">'
        f'Arithmetic Intensity (FLOPs / Byte, log scale)</text>'
        f'<text x="18" y="{pt + ph / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 18 {pt + ph / 2:.1f})" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11.5" font-weight="600">'
        f'Attainable TFLOPs/s (log)</text>'
        f'<text x="{pl}" y="20" fill="var(--ink)" font-family="var(--font-label)" font-size="12" font-weight="600">'
        f'{_esc(hw["name"])} &middot; Peak {hw["peak_tflops"]:.0f} TFLOPs &middot; {hw["hbm_bw_gbps"]:.0f} GB/s HBM</text>'
        f"</svg>"
    )


def _render_diurnal_svg(sim: dict[str, Any]) -> str:
    """Render an initial server-side inline theme-aware 24h Diurnal Autoscaling SVG."""
    w, h = 680, 320
    pl, pr, pt, pb = 58, 26, 36, 46
    pw, ph = w - pl - pr, h - pt - pb

    rows = sim["diurnal_24h"]
    econ = sim["economics"]
    max_gpus = max(2, int(econ["peak_gpus"]))
    y_max = math.ceil(max_gpus * 1.15)

    def sx(hr: int) -> float:
        return pl + (hr / 23.0) * pw

    def sy(gpus: float) -> float:
        return pt + ph - (gpus / max(1.0, float(y_max))) * ph

    auto_pts = " ".join(f"{sx(r['hour']):.1f},{sy(r['autoscale_gpus']):.1f}" for r in rows)
    area_pts = (
        f"{sx(0):.1f},{pt + ph:.1f} "
        + auto_pts
        + f" {sx(23):.1f},{pt + ph:.1f}"
    )
    static_y = sy(econ["peak_gpus"])
    savings_poly = (
        f"{sx(0):.1f},{static_y:.1f} {sx(23):.1f},{static_y:.1f} "
        + " ".join(f"{sx(r['hour']):.1f},{sy(r['autoscale_gpus']):.1f}" for r in reversed(rows))
    )

    x_ticks = [0, 4, 8, 12, 16, 20, 23]
    y_steps = 4
    grid_x = "".join(
        f'<line x1="{sx(hr):.1f}" y1="{pt}" x2="{sx(hr):.1f}" y2="{pt + ph}" '
        f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        f'<text x="{sx(hr):.1f}" y="{pt + ph + 18}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11">{hr:02d}:00</text>'
        for hr in x_ticks
    )
    grid_y = "".join(
        f'<line x1="{pl}" y1="{sy(y_max * i / y_steps):.1f}" x2="{pl + pw}" y2="{sy(y_max * i / y_steps):.1f}" '
        f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        f'<text x="{pl - 8}" y="{sy(y_max * i / y_steps) + 4:.1f}" text-anchor="end" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11">{round(y_max * i / y_steps)}</text>'
        for i in range(y_steps + 1)
    )

    return (
        f'<svg class="sd-svg" id="rf-svg-diurnal" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="24-hour diurnal autoscaling GPU count and cost savings curve versus static peak provisioning">'
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
        f"{grid_x}{grid_y}"
        f'<polygon points="{savings_poly}" fill="var(--peach-soft)" opacity="0.72"/>'
        f'<polygon points="{area_pts}" fill="var(--rust)" opacity="0.22"/>'
        f'<line x1="{pl}" y1="{static_y:.1f}" x2="{pl + pw}" y2="{static_y:.1f}" '
        f'stroke="var(--hold)" stroke-width="2.2" stroke-dasharray="6 4"/>'
        f'<polyline fill="none" stroke="var(--rust)" stroke-width="3" points="{auto_pts}"/>'
        f'<line x1="{pl}" y1="{pt + ph}" x2="{pl + pw}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<line x1="{pl}" y1="{pt}" x2="{pl}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<text x="{pl + pw - 6}" y="{max(pt + 14, static_y - 6):.1f}" text-anchor="end" '
        f'fill="var(--hold)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Static Peak: {econ["peak_gpus"]} GPUs (${econ["daily_static_usd"]:,.0f}/day)</text>'
        f'<text x="{pl}" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="12" font-weight="600">'
        f'Autoscale ${econ["daily_autoscale_usd"]:,.0f}/day &middot; Saves ${econ["daily_savings_usd"]:,.0f}/day ({econ["daily_savings_pct"]:.1f}%)</text>'
        f'<text x="{pl + pw / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11.5" font-weight="600">'
        f'UTC Hour of Day (Diurnal Traffic Profile)</text>'
        f'<text x="18" y="{pt + ph / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 18 {pt + ph / 2:.1f})" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11.5" font-weight="600">'
        f'Active GPUs</text>'
        f"</svg>"
    )


def build_roofline_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the self-contained GPU Roofline & Diurnal Autoscaling Simulator page."""
    receipt_data = receipt if receipt is not None else load_or_run_receipt()
    default_sim = receipt_data.get("default_simulation") or simulate_roofline(DEFAULT_CONFIG)
    benchmarks = receipt_data.get("accelerator_benchmarks") or []
    inv_passed = int(receipt_data.get("invariants_passed", 0))
    inv_total = int(receipt_data.get("invariants_total", 8))
    receipt_sha = str(receipt_data.get("receipt_sha256", "unverified"))

    payload_json_safe = json.dumps(
        {
            "accelerators": ACCELERATOR_CATALOG,
            "models": MODEL_CATALOG,
            "quantizations": QUANT_CATALOG,
            "diurnal_curve_24h": list(DIURNAL_CURVE_24H),
            "default_config": DEFAULT_CONFIG,
        }
    ).replace("</", "<\\/")

    accel_options = "".join(
        f'<option value="{_esc(k)}"{" selected" if k == DEFAULT_CONFIG["accelerator"] else ""}>'
        f'{_esc(v["name"])} ({int(v["hbm_bw_gbps"])} GB/s)</option>'
        for k, v in ACCELERATOR_CATALOG.items()
    )
    model_options = "".join(
        f'<option value="{_esc(k)}"{" selected" if k == DEFAULT_CONFIG["model"] else ""}>'
        f'{_esc(v["name"])}</option>'
        for k, v in MODEL_CATALOG.items()
    )
    quant_options = "".join(
        f'<option value="{_esc(k)}"{" selected" if k == DEFAULT_CONFIG["quantization"] else ""}>'
        f'{_esc(v["label"])}</option>'
        for k, v in QUANT_CATALOG.items()
    )

    bench_rows = "".join(
        f"<tr>"
        f"<td><strong>{_esc(b['name'])}</strong></td>"
        f"<td><code>{_esc(b['model'])}</code> / <code>{_esc(b['quantization'])}</code> (TP{int(b['tp_degree'])})</td>"
        f"<td>{b['ridge_point_flops_per_byte']:.1f}</td>"
        f"<td>{b['ttft_ms']:.1f} ms</td>"
        f"<td>{b['itl_ms']:.2f} ms</td>"
        f"<td>{b['vram_used_gb']:.1f} / {b['vram_gb']:.0f} GB</td>"
        f"<td>${b['daily_autoscale_usd']:,.0f}</td>"
        f"<td>-{b['daily_savings_pct']:.1f}%</td>"
        f"</tr>"
        for b in benchmarks
    )

    initial_roofline_svg = _render_roofline_svg(default_sim)
    initial_diurnal_svg = _render_diurnal_svg(default_sim)

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .rf-wrap, .rf-wrap * { box-sizing:border-box; }
    .rf-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .rf-presets { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
    .rf-btn { display:inline-block; padding:9px 13px; border-radius:var(--radius-mark); font:600 12px/1.15 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .rf-btn:hover { border-color:var(--rust); }
    .rf-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .rf-btn--primary:hover { opacity:0.92; }
    .rf-workbench { display:grid; grid-template-columns:minmax(0,0.95fr) minmax(0,1.25fr); gap:16px; align-items:start; }
    .rf-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .rf-panel h3 { margin:0 0 10px; font:600 15px/1.3 var(--font-display); color:var(--ink); }
    .rf-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .rf-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .rf-field--full { grid-column:1 / -1; }
    .rf-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .rf-label strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .rf-select { width:100%; max-width:100%; min-width:0; padding:8px 10px; border:1px solid var(--control-border); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); font:500 13.5px/1.3 var(--font-body); }
    .rf-range { width:100%; max-width:100%; accent-color:var(--rust); cursor:pointer; }
    .rf-checkrow { display:flex; align-items:center; gap:8px; padding:7px 10px; border:1px solid var(--line); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); font-size:13.5px; cursor:pointer; min-width:0; }
    .rf-checkrow input { accent-color:var(--rust); flex:0 0 auto; }
    .rf-banner { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--line); font-size:14px; line-height:1.45; color:var(--ink); margin-bottom:12px; }
    .rf-banner--ok { border-left:4px solid var(--rust); background:var(--peach-soft); }
    .rf-banner--oom { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .rf-metrics { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .rf-metric { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .rf-metric__k { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .rf-metric__v { font:700 15.5px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:3px; overflow-wrap:anywhere; }
    .rf-metric__sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .rf-charts { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:14px; margin-top:14px; }
    .rf-chart-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px; min-width:0; }
    .rf-chart-card h3 { margin:0 0 8px; font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .rf-vram-track { width:100%; height:10px; border-radius:999px; background:var(--paper); border:1px solid var(--line); overflow:hidden; margin:6px 0 12px; }
    .rf-vram-fill { height:100%; background:var(--rust); transition:width 0.15s ease; }
    .rf-vram-fill.is-oom { background:var(--hold); }
    .rf-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:8px 0 0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    @media (max-width:920px) {
      .rf-workbench, .rf-charts { grid-template-columns:1fr; }
    }
    @media (max-width:640px) {
      .rf-controls, .rf-metrics { grid-template-columns:1fr; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Hardware-to-Cloud Physics</span>
            <span class="ev-pill">{len(ACCELERATOR_CATALOG)} Accelerator Profiles</span>
          </div>
          <h1>GPU Roofline &amp; Diurnal Autoscaling Simulator</h1>
          <p class="sd-hero__ans">Model arithmetic intensity, HBM bandwidth versus compute ceilings, KV-cache VRAM limits, TTFT/ITL latency, and 24-hour diurnal autoscaling savings across H100, H200, B200, A100, L40S, and Apple M3 Ultra.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#roofline-lab">Launch Simulator</a>
            <a class="sd-btn" href="design-studio.html">Design Studio</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>{len(ACCELERATOR_CATALOG)} Profiles</strong><span>H100 to M3 Ultra</span></div>
          <div class="sd-stat"><strong id="rf-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{inv_passed}/{inv_total} Pass</strong><span>CI Physics Invariants</span></div>
          <div class="sd-stat"><strong><code>{_esc(receipt_sha[:10])}</code></strong><span>Receipt SHA-256</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap rf-wrap" id="roofline-lab">
      <section class="sd-sec">
        <h2>Interactive Roofline &amp; Fleet Autoscaling Controls</h2>
        <p class="sd-lead" id="rf-mode-note">Detecting runtime mode...</p>

        <div class="rf-presets">
          <button type="button" class="rf-btn rf-btn--primary" data-preset="h100_default">H100 70B FP8 Disagg</button>
          <button type="button" class="rf-btn" data-preset="b200_scale">B200 70B High-QPS</button>
          <button type="button" class="rf-btn" data-preset="m3_local">M3 Ultra 32B INT4</button>
          <button type="button" class="rf-btn" data-preset="l40s_oom">L40S 70B FP16 (OOM)</button>
        </div>

        <div class="rf-workbench">
          <div class="rf-panel">
            <h3>Hardware &amp; Serving Configuration</h3>
            <div class="rf-controls">
              <label class="rf-field">
                <span class="rf-label">Accelerator</span>
                <select id="rf-accel" class="rf-select">{accel_options}</select>
              </label>
              <label class="rf-field">
                <span class="rf-label">Model</span>
                <select id="rf-model" class="rf-select">{model_options}</select>
              </label>
              <label class="rf-field">
                <span class="rf-label">Quantization</span>
                <select id="rf-quant" class="rf-select">{quant_options}</select>
              </label>
              <label class="rf-field">
                <span class="rf-label">TP Degree <strong id="rf-tp-val">2</strong></span>
                <input id="rf-tp" class="rf-range" type="range" min="1" max="8" step="1" value="{DEFAULT_CONFIG['tp_degree']}"/>
              </label>
              <label class="rf-field">
                <span class="rf-label">Batch Size <strong id="rf-batch-val">16</strong></span>
                <input id="rf-batch" class="rf-range" type="range" min="1" max="64" step="1" value="{DEFAULT_CONFIG['batch_size']}"/>
              </label>
              <label class="rf-field">
                <span class="rf-label">Prompt Tokens <strong id="rf-prompt-val">2048</strong></span>
                <input id="rf-prompt" class="rf-range" type="range" min="256" max="16384" step="256" value="{DEFAULT_CONFIG['prompt_tokens']}"/>
              </label>
              <label class="rf-field">
                <span class="rf-label">Output Tokens <strong id="rf-output-val">512</strong></span>
                <input id="rf-output" class="rf-range" type="range" min="64" max="4096" step="64" value="{DEFAULT_CONFIG['output_tokens']}"/>
              </label>
              <label class="rf-field">
                <span class="rf-label">Prefix Cache Hit <strong id="rf-cache-val">35%</strong></span>
                <input id="rf-cache" class="rf-range" type="range" min="0" max="80" step="5" value="{int(DEFAULT_CONFIG['prefix_cache_hit_rate'] * 100)}"/>
              </label>
              <label class="rf-field">
                <span class="rf-label">Peak QPS <strong id="rf-qps-val">40</strong></span>
                <input id="rf-qps" class="rf-range" type="range" min="2" max="200" step="2" value="{int(DEFAULT_CONFIG['peak_qps'])}"/>
              </label>
              <label class="rf-field">
                <span class="rf-label">Target Util <strong id="rf-util-val">75%</strong></span>
                <input id="rf-util" class="rf-range" type="range" min="40" max="95" step="5" value="{int(DEFAULT_CONFIG['target_util'] * 100)}"/>
              </label>
              <label class="rf-checkrow rf-field--full">
                <input id="rf-cont-batch" type="checkbox"{" checked" if DEFAULT_CONFIG["continuous_batching"] else ""}/>
                <span>Continuous Batching (iteration-level scheduling)</span>
              </label>
              <label class="rf-checkrow rf-field--full">
                <input id="rf-spec-dec" type="checkbox"{" checked" if DEFAULT_CONFIG["speculative_decoding"] else ""}/>
                <span>Speculative Decoding (1.45x decode token speedup)</span>
              </label>
              <label class="rf-checkrow rf-field--full">
                <input id="rf-disagg" type="checkbox"{" checked" if DEFAULT_CONFIG["disaggregated_prefill_decode"] else ""}/>
                <span>Disaggregated Prefill &amp; Decode Pools (eliminates prefill-stall ITL jitter)</span>
              </label>
            </div>
          </div>

          <div class="rf-panel">
            <h3>Live Telemetry &amp; Unit Economics</h3>
            <div id="rf-status-banner" class="rf-banner rf-banner--ok">
              Ready: inspecting deterministic roofline and 24-hour diurnal autoscaling curves.
            </div>
            <div class="rf-label" style="margin-bottom:2px;">
              <span>VRAM Footprint per GPU</span>
              <strong id="rf-vram-label">{default_sim['memory']['vram_used_gb']:.1f} / {default_sim['memory']['vram_gb']:.0f} GB</strong>
            </div>
            <div class="rf-vram-track">
              <div id="rf-vram-fill" class="rf-vram-fill" style="width:{min(100.0, default_sim['memory']['vram_utilization_pct']):.1f}%;"></div>
            </div>
            <div class="rf-metrics" id="rf-metrics-grid">
              <div class="rf-metric">
                <div class="rf-metric__k">Ridge Point</div>
                <div class="rf-metric__v" id="rf-m-ridge">{default_sim['roofline']['ridge_point_flops_per_byte']:.1f} F/B</div>
                <div class="rf-metric__sub" id="rf-m-regime">{_esc(default_sim['roofline']['decode_regime'])}</div>
              </div>
              <div class="rf-metric">
                <div class="rf-metric__k">TTFT / ITL</div>
                <div class="rf-metric__v" id="rf-m-lat">{default_sim['latency']['ttft_ms']:.1f} / {default_sim['latency']['itl_ms']:.2f} ms</div>
                <div class="rf-metric__sub" id="rf-m-tps">{default_sim['latency']['tokens_per_sec_per_replica']:.0f} tok/s per replica</div>
              </div>
              <div class="rf-metric">
                <div class="rf-metric__k">KV Cache / GPU</div>
                <div class="rf-metric__v" id="rf-m-kv">{default_sim['memory']['kv_cache_gb_per_gpu']:.2f} GB</div>
                <div class="rf-metric__sub" id="rf-m-wt">Weights: {default_sim['memory']['weights_gb_per_gpu']:.1f} GB</div>
              </div>
              <div class="rf-metric">
                <div class="rf-metric__k">24h Autoscale Cost</div>
                <div class="rf-metric__v" id="rf-m-auto">${default_sim['economics']['daily_autoscale_usd']:,.0f}</div>
                <div class="rf-metric__sub" id="rf-m-static">Static peak: ${default_sim['economics']['daily_static_usd']:,.0f}</div>
              </div>
              <div class="rf-metric">
                <div class="rf-metric__k">Daily Savings</div>
                <div class="rf-metric__v" id="rf-m-save">-{default_sim['economics']['daily_savings_pct']:.1f}%</div>
                <div class="rf-metric__sub" id="rf-m-save-usd">${default_sim['economics']['daily_savings_usd']:,.0f}/day saved</div>
              </div>
              <div class="rf-metric">
                <div class="rf-metric__k">Cost / 1M Out Tok</div>
                <div class="rf-metric__v" id="rf-m-cpm">${default_sim['economics']['cost_per_1m_output_tokens_usd']:.2f}</div>
                <div class="rf-metric__sub" id="rf-m-gpus">{default_sim['economics']['min_gpus']}-{default_sim['economics']['peak_gpus']} GPUs active</div>
              </div>
            </div>
          </div>
        </div>

        <div class="rf-charts">
          <div class="rf-chart-card">
            <h3>Roofline: Arithmetic Intensity vs. Attainable TFLOPs/s</h3>
            <div id="rf-chart-roofline">{initial_roofline_svg}</div>
          </div>
          <div class="rf-chart-card">
            <h3>24-Hour Diurnal Autoscaling vs. Static Peak Provisioning</h3>
            <div id="rf-chart-diurnal">{initial_diurnal_svg}</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>6-Accelerator Verified Baseline Matrix</h2>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>Accelerator</th>
                <th>Reference Workload</th>
                <th>Ridge (F/B)</th>
                <th>TTFT</th>
                <th>ITL</th>
                <th>VRAM / GPU</th>
                <th>24h Autoscale</th>
                <th>Diurnal Savings</th>
              </tr>
            </thead>
            <tbody>{bench_rows}</tbody>
          </table>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Signed CI Verification Receipt</h2>
        <div class="sd-card">
          <p>All <code>{len(ACCELERATOR_CATALOG)}</code> accelerator profiles and <code>{inv_passed}/{inv_total}</code> physics/economics invariants are deterministically verified and sealed with SHA-256.</p>
          <p style="font-size:13px;color:var(--muted);margin-top:6px;">Receipt SHA-256: <code>{_esc(receipt_sha)}</code></p>
          <pre class="rf-pre">env PYTHONPATH=src python3 -m ai_jobs.roofline_sim --verify-all
env PYTHONPATH=src python3 -m ai_jobs.roofline_sim --verify-receipt experiments/results/roofline_receipt.json</pre>
        </div>
      </section>
    </main>

    <script>
    (function() {{
      const payload = {payload_json_safe};
      const ACCELERATOR_CATALOG = payload.accelerators;
      const MODEL_CATALOG = payload.models;
      const QUANT_CATALOG = payload.quantizations;
      const DIURNAL_CURVE_24H = payload.diurnal_curve_24h;
      const DEFAULT_CONFIG = payload.default_config;
      const ROOFLINE_SAMPLE_AIS = [0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0, 64.0, 128.0, 256.0, 512.0, 1024.0, 2048.0, 4096.0];

      let liveMode = false;
      const modeBadge = document.getElementById("rf-mode-badge");
      const modeNote = document.getElementById("rf-mode-note");

      fetch("runtime-mode.json")
        .then(function(r) {{ return r.ok ? r.json() : {{ mode: "static_browser" }}; }})
        .then(function(d) {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          modeBadge.textContent = liveMode ? "LIVE PYTHON" : "STATIC JS";
          modeNote.textContent = liveMode
            ? "Live Python Backend active: parameters simulate via POST /api/roofline/simulate using src/ai_jobs/roofline_sim.py."
            : "Static GitHub Pages mode: deterministic in-browser physics mirrors src/ai_jobs/roofline_sim.py with zero API calls.";
        }})
        .catch(function() {{
          liveMode = false;
          modeBadge.textContent = "STATIC JS";
          modeNote.textContent = "Static browser simulator active with exact Python physics parity.";
        }});

      function escHtml(v) {{
        return String(v == null ? "" : v)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;")
          .replace(/'/g, "&#39;");
      }}

      function round2(v) {{
        return Math.round((v + Number.EPSILON) * 100) / 100;
      }}

      function simulateRooflineStatic(rawCfg) {{
        const merged = Object.assign({{}}, DEFAULT_CONFIG, rawCfg || {{}});
        const accel = ACCELERATOR_CATALOG[String(merged.accelerator)];
        const model = MODEL_CATALOG[String(merged.model)];
        const quant = QUANT_CATALOG[String(merged.quantization)];
        const tpDegree = Math.max(1, Math.min(8, parseInt(merged.tp_degree, 10)));
        const batchSize = Math.max(1, Math.min(256, parseInt(merged.batch_size, 10)));
        const promptTokens = Math.max(1, parseInt(merged.prompt_tokens, 10));
        const outputTokens = Math.max(1, parseInt(merged.output_tokens, 10));
        const prefixCacheHitRate = Math.max(0.0, Math.min(0.95, Number(merged.prefix_cache_hit_rate)));
        const peakQps = Math.max(0.01, Number(merged.peak_qps));
        const targetUtil = Math.max(0.10, Math.min(0.99, Number(merged.target_util)));
        const continuousBatching = Boolean(merged.continuous_batching);
        const speculativeDecoding = Boolean(merged.speculative_decoding);
        const disaggregated = Boolean(merged.disaggregated_prefill_decode);

        const peakTflops = Number(accel[quant.tflops_key]);
        const hbmBwGbps = Number(accel.hbm_bw_gbps);
        const ridgePoint = (peakTflops * 1000.0) / hbmBwGbps;

        const weightsGbPerGpu = (model.params_b * quant.weight_bytes) / tpDegree;
        const seqLen = promptTokens + outputTokens;
        const kvBytesPerToken = 2.0 * model.layers * model.kv_heads * model.head_dim * quant.kv_bytes;
        const kvCacheGbPerGpu = (kvBytesPerToken * seqLen * batchSize / Math.pow(1024.0, 3)) / tpDegree;
        const overheadGbPerGpu = accel.base_overhead_gb + 0.08 * weightsGbPerGpu;
        const vramUsedGb = weightsGbPerGpu + kvCacheGbPerGpu + overheadGbPerGpu;
        const vramGb = Number(accel.vram_gb);
        const vramHeadroomGb = vramGb - vramUsedGb;
        const vramUtilizationPct = (vramUsedGb / vramGb) * 100.0;
        const oom = vramUsedGb > vramGb;

        const effPromptTokens = promptTokens * (1.0 - 0.80 * prefixCacheHitRate);
        const prefillFlops = 2.0 * model.params_b * 1e9 * effPromptTokens * batchSize;
        const prefillBytes = (weightsGbPerGpu * tpDegree + kvCacheGbPerGpu * tpDegree * 0.5) * 1e9;
        const prefillAi = prefillFlops / Math.max(1.0, prefillBytes);
        const prefillRegime = prefillAi >= ridgePoint ? "compute_bound" : "memory_bandwidth_bound";
        const attainablePrefillTflops = Math.min(peakTflops, (prefillAi * hbmBwGbps) / 1000.0);

        const decodeFlopsPerStep = 2.0 * model.params_b * 1e9 * batchSize;
        const decodeBytesPerStep = (weightsGbPerGpu * tpDegree + 0.5 * kvCacheGbPerGpu * tpDegree) * 1e9;
        const decodeAi = decodeFlopsPerStep / Math.max(1.0, decodeBytesPerStep);
        const decodeRegime = decodeAi >= ridgePoint ? "compute_bound" : "memory_bandwidth_bound";
        const attainableDecodeTflops = Math.min(peakTflops, (decodeAi * hbmBwGbps) / 1000.0);

        const tpEff = tpDegree === 1 ? 1.0 : tpDegree * (1.0 - 0.06 * Math.log2(tpDegree));

        const prefillComputeS = prefillFlops / (peakTflops * 1e12 * quant.compute_eff * tpEff);
        const prefillBwS = prefillBytes / (hbmBwGbps * 1e9 * quant.bw_eff * tpEff);
        const ttftMs = Math.max(prefillComputeS, prefillBwS) * 1000.0 * (disaggregated ? 0.85 : 1.0);

        const decodeComputeS = decodeFlopsPerStep / (peakTflops * 1e12 * quant.compute_eff * tpEff);
        const decodeBwS = decodeBytesPerStep / (hbmBwGbps * 1e9 * quant.bw_eff * tpEff);
        const itlBaseMs = Math.max(decodeComputeS, decodeBwS) * 1000.0;
        const batchFactor = 1.0 + (continuousBatching ? 0.012 : 0.045) * (batchSize - 1);
        const specSpeedup = speculativeDecoding ? 1.45 : 1.0;
        const disaggItlFactor = disaggregated ? 1.0 : 1.18;
        const itlMs = (itlBaseMs * batchFactor * disaggItlFactor) / specSpeedup;

        const e2eMs = ttftMs + itlMs * outputTokens;
        const tokensPerSecPerReplica = (batchSize * (continuousBatching ? 1.0 : 0.65)) / Math.max(0.0001, itlMs / 1000.0);
        const prefillReqPerSecPerReplica = (batchSize * (continuousBatching ? 1.0 : 0.70)) / Math.max(0.001, ttftMs / 1000.0);

        const rawHours = [];
        let staticPeakGpus = 0;
        for (let hour = 0; hour < 24; hour++) {{
          const mult = DIURNAL_CURVE_24H[hour];
          const qpsH = peakQps * mult;
          const reqTokPerS = qpsH * outputTokens;
          let prefillReplicasH = 0;
          let decodeReplicasH = 1;
          let autoscaleReplicasH = 1;
          if (disaggregated) {{
            prefillReplicasH = Math.max(1, Math.ceil(qpsH / Math.max(0.1, prefillReqPerSecPerReplica * targetUtil)));
            decodeReplicasH = Math.max(1, Math.ceil(reqTokPerS / Math.max(1.0, tokensPerSecPerReplica * targetUtil)));
            autoscaleReplicasH = prefillReplicasH + decodeReplicasH;
          }} else {{
            decodeReplicasH = Math.max(1, Math.ceil(reqTokPerS / Math.max(1.0, tokensPerSecPerReplica * targetUtil)));
            autoscaleReplicasH = decodeReplicasH;
          }}
          const autoscaleGpusH = autoscaleReplicasH * tpDegree;
          if (autoscaleGpusH > staticPeakGpus) {{
            staticPeakGpus = autoscaleGpusH;
          }}
          rawHours.push({{
            hour: hour,
            load_multiplier: mult,
            qps: qpsH,
            prefill_replicas: prefillReplicasH,
            decode_replicas: decodeReplicasH,
            autoscale_replicas: autoscaleReplicasH,
            autoscale_gpus: autoscaleGpusH,
          }});
        }}

        const hourlyUsdRate = Number(accel.hourly_usd);
        const staticHourlyUsd = staticPeakGpus * hourlyUsdRate;
        const diurnal24h = [];
        let dailyAutoscaleUsd = 0.0;
        let dailyStaticUsd = 0.0;
        let dailyOutputTokens = 0.0;
        let totalAutoscaleGpuHours = 0;
        let minGpus = staticPeakGpus;

        for (let i = 0; i < rawHours.length; i++) {{
          const row = rawHours[i];
          const autoUsd = row.autoscale_gpus * hourlyUsdRate;
          const savingsUsd = staticHourlyUsd - autoUsd;
          dailyAutoscaleUsd += autoUsd;
          dailyStaticUsd += staticHourlyUsd;
          dailyOutputTokens += row.qps * outputTokens * 3600.0;
          totalAutoscaleGpuHours += row.autoscale_gpus;
          if (row.autoscale_gpus < minGpus) {{
            minGpus = row.autoscale_gpus;
          }}
          diurnal24h.push({{
            hour: row.hour,
            load_multiplier: round2(row.load_multiplier),
            qps: round2(row.qps),
            prefill_replicas: row.prefill_replicas,
            decode_replicas: row.decode_replicas,
            autoscale_replicas: row.autoscale_replicas,
            autoscale_gpus: row.autoscale_gpus,
            static_gpus: staticPeakGpus,
            autoscale_hourly_usd: round2(autoUsd),
            static_hourly_usd: round2(staticHourlyUsd),
            hourly_savings_usd: round2(savingsUsd),
          }});
        }}

        const dailySavingsUsd = dailyStaticUsd - dailyAutoscaleUsd;
        const dailySavingsPct = dailyStaticUsd > 0.0 ? (dailySavingsUsd / dailyStaticUsd) * 100.0 : 0.0;
        const costPer1mOut = dailyOutputTokens > 0.0 ? dailyAutoscaleUsd / (dailyOutputTokens / 1e6) : 0.0;
        const staticCostPer1mOut = dailyOutputTokens > 0.0 ? dailyStaticUsd / (dailyOutputTokens / 1e6) : 0.0;
        const avgAutoscaleGpus = totalAutoscaleGpuHours / 24.0;
        const dailyEnergyKwh = (totalAutoscaleGpuHours * Number(accel.tdp_w)) / 1000.0;

        const aiSet = Array.from(new Set(ROOFLINE_SAMPLE_AIS.concat([ridgePoint]))).sort(function(a, b) {{ return a - b; }});
        const rooflineCurvePoints = aiSet.map(function(ai) {{
          return {{
            ai_flops_per_byte: round2(ai),
            attainable_tflops: round2(Math.min(peakTflops, (ai * hbmBwGbps) / 1000.0)),
          }};
        }});

        return {{
          config: {{
            accelerator: accel.id,
            model: model.id,
            quantization: quant.id,
            tp_degree: tpDegree,
            batch_size: batchSize,
            prompt_tokens: promptTokens,
            output_tokens: outputTokens,
            prefix_cache_hit_rate: round2(prefixCacheHitRate),
            peak_qps: round2(peakQps),
            target_util: round2(targetUtil),
            continuous_batching: continuousBatching,
            speculative_decoding: speculativeDecoding,
            disaggregated_prefill_decode: disaggregated,
          }},
          hardware: {{
            id: accel.id,
            name: accel.name,
            vendor: accel.vendor,
            vram_gb: round2(vramGb),
            hbm_bw_gbps: round2(hbmBwGbps),
            peak_tflops: round2(peakTflops),
            hourly_usd: round2(hourlyUsdRate),
            tdp_w: round2(accel.tdp_w),
          }},
          roofline: {{
            ridge_point_flops_per_byte: round2(ridgePoint),
            prefill_ai_flops_per_byte: round2(prefillAi),
            prefill_regime: prefillRegime,
            attainable_prefill_tflops: round2(attainablePrefillTflops),
            decode_ai_flops_per_byte: round2(decodeAi),
            decode_regime: decodeRegime,
            attainable_decode_tflops: round2(attainableDecodeTflops),
          }},
          memory: {{
            weights_gb_per_gpu: round2(weightsGbPerGpu),
            kv_cache_gb_per_gpu: round2(kvCacheGbPerGpu),
            overhead_gb_per_gpu: round2(overheadGbPerGpu),
            vram_used_gb: round2(vramUsedGb),
            vram_gb: round2(vramGb),
            vram_headroom_gb: round2(vramHeadroomGb),
            vram_utilization_pct: round2(vramUtilizationPct),
            oom: oom,
          }},
          latency: {{
            ttft_ms: round2(ttftMs),
            itl_ms: round2(itlMs),
            e2e_ms: round2(e2eMs),
            tokens_per_sec_per_replica: round2(tokensPerSecPerReplica),
            prefill_req_per_sec_per_replica: round2(prefillReqPerSecPerReplica),
          }},
          economics: {{
            daily_autoscale_usd: round2(dailyAutoscaleUsd),
            daily_static_usd: round2(dailyStaticUsd),
            daily_savings_usd: round2(dailySavingsUsd),
            daily_savings_pct: round2(dailySavingsPct),
            cost_per_1m_output_tokens_usd: round2(costPer1mOut),
            static_cost_per_1m_output_tokens_usd: round2(staticCostPer1mOut),
            peak_gpus: staticPeakGpus,
            min_gpus: minGpus,
            avg_autoscale_gpus: round2(avgAutoscaleGpus),
            daily_energy_kwh: round2(dailyEnergyKwh),
          }},
          diurnal_24h: diurnal24h,
          roofline_curve_points: rooflineCurvePoints,
          mode: "static_browser_simulator",
        }};
      }}

      function renderRooflineSvg(sim) {{
        const w = 680, h = 340, pl = 64, pr = 28, pt = 34, pb = 48;
        const pw = w - pl - pr, ph = h - pt - pb;
        const minX = Math.log10(0.5), maxX = Math.log10(4096.0);
        const minY = Math.log10(1.0), maxY = Math.log10(10000.0);
        function sx(ai) {{
          const c = Math.max(0.5, Math.min(4096.0, ai));
          return pl + ((Math.log10(c) - minX) / (maxX - minX)) * pw;
        }}
        function sy(tf) {{
          const c = Math.max(1.0, Math.min(10000.0, tf));
          return pt + ph - ((Math.log10(c) - minY) / (maxY - minY)) * ph;
        }}
        const hw = sim.hardware, rf = sim.roofline, curve = sim.roofline_curve_points;
        const pts = curve.map(function(p) {{ return sx(p.ai_flops_per_byte).toFixed(1) + "," + sy(p.attainable_tflops).toFixed(1); }}).join(" ");
        const ridgeX = sx(rf.ridge_point_flops_per_byte), ridgeY = sy(hw.peak_tflops);
        const decX = sx(rf.decode_ai_flops_per_byte), decY = sy(rf.attainable_decode_tflops);
        const preX = sx(rf.prefill_ai_flops_per_byte), preY = sy(rf.attainable_prefill_tflops);
        const xTicks = [1, 4, 16, 64, 256, 1024, 4096];
        const yTicks = [1, 10, 100, 1000, 10000];
        let grid = "";
        xTicks.forEach(function(t) {{
          const x = sx(t).toFixed(1);
          grid += '<line x1="' + x + '" y1="' + pt + '" x2="' + x + '" y2="' + (pt + ph) + '" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>';
          grid += '<text x="' + x + '" y="' + (pt + ph + 18) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11">' + t + '</text>';
        }});
        yTicks.forEach(function(t) {{
          const y = sy(t).toFixed(1);
          grid += '<line x1="' + pl + '" y1="' + y + '" x2="' + (pl + pw) + '" y2="' + y + '" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>';
          grid += '<text x="' + (pl - 8) + '" y="' + (Number(y) + 4).toFixed(1) + '" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="11">' + t + '</text>';
        }});
        const decFill = rf.decode_regime === "memory_bandwidth_bound" ? "var(--hold)" : "var(--rust)";
        return (
          '<svg class="sd-svg" id="rf-svg-roofline" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="Log-log GPU Roofline chart">' +
          '<rect x="0" y="0" width="' + w + '" height="' + h + '" rx="6" fill="var(--sand)" stroke="var(--line)"/>' +
          grid +
          '<line x1="' + pl + '" y1="' + (pt + ph) + '" x2="' + (pl + pw) + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>' +
          '<line x1="' + pl + '" y1="' + pt + '" x2="' + pl + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>' +
          '<line x1="' + ridgeX.toFixed(1) + '" y1="' + ridgeY.toFixed(1) + '" x2="' + ridgeX.toFixed(1) + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5" stroke-dasharray="5 4"/>' +
          '<polyline fill="none" stroke="var(--rust)" stroke-width="3" points="' + pts + '"/>' +
          '<circle cx="' + ridgeX.toFixed(1) + '" cy="' + ridgeY.toFixed(1) + '" r="5" fill="var(--paper)" stroke="var(--rust)" stroke-width="2.5"/>' +
          '<text x="' + Math.min(pl + pw - 90, ridgeX + 8).toFixed(1) + '" y="' + Math.max(pt + 14, ridgeY - 8).toFixed(1) + '" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">Ridge ' + rf.ridge_point_flops_per_byte.toFixed(1) + ' F/B</text>' +
          '<circle cx="' + decX.toFixed(1) + '" cy="' + decY.toFixed(1) + '" r="6.5" fill="' + decFill + '" stroke="var(--paper)" stroke-width="2"/>' +
          '<text x="' + Math.min(pl + pw - 110, decX + 10).toFixed(1) + '" y="' + Math.min(pt + ph - 8, decY + 4).toFixed(1) + '" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">Decode (' + rf.decode_ai_flops_per_byte.toFixed(1) + ' F/B)</text>' +
          '<circle cx="' + preX.toFixed(1) + '" cy="' + preY.toFixed(1) + '" r="6.5" fill="var(--mark-1)" stroke="var(--paper)" stroke-width="2"/>' +
          '<text x="' + Math.max(pl + 8, Math.min(pl + pw - 125, preX - 45)).toFixed(1) + '" y="' + Math.max(pt + 16, preY + 18).toFixed(1) + '" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">Prefill (' + rf.prefill_ai_flops_per_byte.toFixed(1) + ' F/B)</text>' +
          '<text x="' + (pl + pw / 2).toFixed(1) + '" y="' + (h - 10) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11.5" font-weight="600">Arithmetic Intensity (FLOPs / Byte, log scale)</text>' +
          '<text x="18" y="' + (pt + ph / 2).toFixed(1) + '" text-anchor="middle" transform="rotate(-90 18 ' + (pt + ph / 2).toFixed(1) + ')" fill="var(--muted)" font-family="var(--font-label)" font-size="11.5" font-weight="600">Attainable TFLOPs/s (log)</text>' +
          '<text x="' + pl + '" y="20" fill="var(--ink)" font-family="var(--font-label)" font-size="12" font-weight="600">' + escHtml(hw.name) + ' &middot; Peak ' + hw.peak_tflops.toFixed(0) + ' TFLOPs &middot; ' + hw.hbm_bw_gbps.toFixed(0) + ' GB/s HBM</text>' +
          '</svg>'
        );
      }}

      function renderDiurnalSvg(sim) {{
        const w = 680, h = 320, pl = 58, pr = 26, pt = 36, pb = 46;
        const pw = w - pl - pr, ph = h - pt - pb;
        const rows = sim.diurnal_24h, econ = sim.economics;
        const maxGpus = Math.max(2, econ.peak_gpus);
        const yMax = Math.ceil(maxGpus * 1.15);
        function sx(hr) {{ return pl + (hr / 23.0) * pw; }}
        function sy(g) {{ return pt + ph - (g / Math.max(1.0, yMax)) * ph; }}
        const autoPts = rows.map(function(r) {{ return sx(r.hour).toFixed(1) + "," + sy(r.autoscale_gpus).toFixed(1); }}).join(" ");
        const areaPts = sx(0).toFixed(1) + "," + (pt + ph).toFixed(1) + " " + autoPts + " " + sx(23).toFixed(1) + "," + (pt + ph).toFixed(1);
        const staticY = sy(econ.peak_gpus);
        const revPts = rows.slice().reverse().map(function(r) {{ return sx(r.hour).toFixed(1) + "," + sy(r.autoscale_gpus).toFixed(1); }}).join(" ");
        const savingsPoly = sx(0).toFixed(1) + "," + staticY.toFixed(1) + " " + sx(23).toFixed(1) + "," + staticY.toFixed(1) + " " + revPts;
        let grid = "";
        [0, 4, 8, 12, 16, 20, 23].forEach(function(hr) {{
          const x = sx(hr).toFixed(1);
          grid += '<line x1="' + x + '" y1="' + pt + '" x2="' + x + '" y2="' + (pt + ph) + '" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>';
          grid += '<text x="' + x + '" y="' + (pt + ph + 18) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11">' + String(hr).padStart(2, "0") + ':00</text>';
        }});
        for (let i = 0; i <= 4; i++) {{
          const val = yMax * i / 4;
          const y = sy(val).toFixed(1);
          grid += '<line x1="' + pl + '" y1="' + y + '" x2="' + (pl + pw) + '" y2="' + y + '" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>';
          grid += '<text x="' + (pl - 8) + '" y="' + (Number(y) + 4).toFixed(1) + '" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="11">' + Math.round(val) + '</text>';
        }}
        return (
          '<svg class="sd-svg" id="rf-svg-diurnal" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="24-hour diurnal autoscaling curve">' +
          '<rect x="0" y="0" width="' + w + '" height="' + h + '" rx="6" fill="var(--sand)" stroke="var(--line)"/>' +
          grid +
          '<polygon points="' + savingsPoly + '" fill="var(--peach-soft)" opacity="0.72"/>' +
          '<polygon points="' + areaPts + '" fill="var(--rust)" opacity="0.22"/>' +
          '<line x1="' + pl + '" y1="' + staticY.toFixed(1) + '" x2="' + (pl + pw) + '" y2="' + staticY.toFixed(1) + '" stroke="var(--hold)" stroke-width="2.2" stroke-dasharray="6 4"/>' +
          '<polyline fill="none" stroke="var(--rust)" stroke-width="3" points="' + autoPts + '"/>' +
          '<line x1="' + pl + '" y1="' + (pt + ph) + '" x2="' + (pl + pw) + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>' +
          '<line x1="' + pl + '" y1="' + pt + '" x2="' + pl + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>' +
          '<text x="' + (pl + pw - 6) + '" y="' + Math.max(pt + 14, staticY - 6).toFixed(1) + '" text-anchor="end" fill="var(--hold)" font-family="var(--font-label)" font-size="11" font-weight="600">Static Peak: ' + econ.peak_gpus + ' GPUs ($' + Math.round(econ.daily_static_usd).toLocaleString() + '/day)</text>' +
          '<text x="' + pl + '" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="12" font-weight="600">Autoscale $' + Math.round(econ.daily_autoscale_usd).toLocaleString() + '/day &middot; Saves $' + Math.round(econ.daily_savings_usd).toLocaleString() + '/day (' + econ.daily_savings_pct.toFixed(1) + '%)</text>' +
          '<text x="' + (pl + pw / 2).toFixed(1) + '" y="' + (h - 10) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11.5" font-weight="600">UTC Hour of Day (Diurnal Traffic Profile)</text>' +
          '<text x="18" y="' + (pt + ph / 2).toFixed(1) + '" text-anchor="middle" transform="rotate(-90 18 ' + (pt + ph / 2).toFixed(1) + ')" fill="var(--muted)" font-family="var(--font-label)" font-size="11.5" font-weight="600">Active GPUs</text>' +
          '</svg>'
        );
      }}

      function readConfig() {{
        return {{
          accelerator: document.getElementById("rf-accel").value,
          model: document.getElementById("rf-model").value,
          quantization: document.getElementById("rf-quant").value,
          tp_degree: parseInt(document.getElementById("rf-tp").value, 10),
          batch_size: parseInt(document.getElementById("rf-batch").value, 10),
          prompt_tokens: parseInt(document.getElementById("rf-prompt").value, 10),
          output_tokens: parseInt(document.getElementById("rf-output").value, 10),
          prefix_cache_hit_rate: parseInt(document.getElementById("rf-cache").value, 10) / 100.0,
          peak_qps: parseFloat(document.getElementById("rf-qps").value),
          target_util: parseInt(document.getElementById("rf-util").value, 10) / 100.0,
          continuous_batching: document.getElementById("rf-cont-batch").checked,
          speculative_decoding: document.getElementById("rf-spec-dec").checked,
          disaggregated_prefill_decode: document.getElementById("rf-disagg").checked,
        }};
      }}

      function syncLabels(cfg) {{
        document.getElementById("rf-tp-val").textContent = String(cfg.tp_degree);
        document.getElementById("rf-batch-val").textContent = String(cfg.batch_size);
        document.getElementById("rf-prompt-val").textContent = String(cfg.prompt_tokens);
        document.getElementById("rf-output-val").textContent = String(cfg.output_tokens);
        document.getElementById("rf-cache-val").textContent = Math.round(cfg.prefix_cache_hit_rate * 100) + "%";
        document.getElementById("rf-qps-val").textContent = String(Math.round(cfg.peak_qps));
        document.getElementById("rf-util-val").textContent = Math.round(cfg.target_util * 100) + "%";
      }}

      function applyResult(res) {{
        const mem = res.memory, rf = res.roofline, lat = res.latency, econ = res.economics;
        const banner = document.getElementById("rf-status-banner");
        if (mem.oom) {{
          banner.className = "rf-banner rf-banner--oom";
          banner.textContent = "OOM DETECTED: " + mem.vram_used_gb.toFixed(1) + " GB required exceeds " + mem.vram_gb.toFixed(0) + " GB VRAM per GPU. Increase TP degree, lower batch size, or quantize weights.";
        }} else {{
          banner.className = "rf-banner rf-banner--ok";
          banner.textContent = "HEALTHY (" + rf.decode_regime.replace(/_/g, " ") + "): " + mem.vram_headroom_gb.toFixed(1) + " GB VRAM headroom per GPU; diurnal autoscaling saves $" + Math.round(econ.daily_savings_usd).toLocaleString() + "/day (" + econ.daily_savings_pct.toFixed(1) + "%).";
        }}
        document.getElementById("rf-vram-label").textContent = mem.vram_used_gb.toFixed(1) + " / " + mem.vram_gb.toFixed(0) + " GB (" + mem.vram_utilization_pct.toFixed(1) + "%)";
        const fill = document.getElementById("rf-vram-fill");
        fill.style.width = Math.min(100, mem.vram_utilization_pct).toFixed(1) + "%";
        fill.className = mem.oom ? "rf-vram-fill is-oom" : "rf-vram-fill";

        document.getElementById("rf-m-ridge").textContent = rf.ridge_point_flops_per_byte.toFixed(1) + " F/B";
        document.getElementById("rf-m-regime").textContent = rf.decode_regime;
        document.getElementById("rf-m-lat").textContent = lat.ttft_ms.toFixed(1) + " / " + lat.itl_ms.toFixed(2) + " ms";
        document.getElementById("rf-m-tps").textContent = Math.round(lat.tokens_per_sec_per_replica) + " tok/s per replica";
        document.getElementById("rf-m-kv").textContent = mem.kv_cache_gb_per_gpu.toFixed(2) + " GB";
        document.getElementById("rf-m-wt").textContent = "Weights: " + mem.weights_gb_per_gpu.toFixed(1) + " GB";
        document.getElementById("rf-m-auto").textContent = "$" + Math.round(econ.daily_autoscale_usd).toLocaleString();
        document.getElementById("rf-m-static").textContent = "Static peak: $" + Math.round(econ.daily_static_usd).toLocaleString();
        document.getElementById("rf-m-save").textContent = "-" + econ.daily_savings_pct.toFixed(1) + "%";
        document.getElementById("rf-m-save-usd").textContent = "$" + Math.round(econ.daily_savings_usd).toLocaleString() + "/day saved";
        document.getElementById("rf-m-cpm").textContent = "$" + econ.cost_per_1m_output_tokens_usd.toFixed(2);
        document.getElementById("rf-m-gpus").textContent = econ.min_gpus + "-" + econ.peak_gpus + " GPUs active";

        document.getElementById("rf-chart-roofline").innerHTML = renderRooflineSvg(res);
        document.getElementById("rf-chart-diurnal").innerHTML = renderDiurnalSvg(res);
      }}

      function runSimulation() {{
        const cfg = readConfig();
        syncLabels(cfg);
        if (liveMode) {{
          fetch("/api/roofline/simulate", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(cfg),
          }})
            .then(function(r) {{ return r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status)); }})
            .then(function(res) {{ applyResult(res); }})
            .catch(function() {{ applyResult(simulateRooflineStatic(cfg)); }});
        }} else {{
          applyResult(simulateRooflineStatic(cfg));
        }}
      }}

      const PRESETS = {{
        h100_default: {{ accelerator: "h100_sxm", model: "llama_70b", quantization: "fp8", tp_degree: 2, batch_size: 16, prompt_tokens: 2048, output_tokens: 512, prefix_cache_hit_rate: 0.35, peak_qps: 40, target_util: 0.75, continuous_batching: true, speculative_decoding: false, disaggregated_prefill_decode: true }},
        b200_scale: {{ accelerator: "b200_sxm", model: "llama_70b", quantization: "fp8", tp_degree: 1, batch_size: 32, prompt_tokens: 4096, output_tokens: 512, prefix_cache_hit_rate: 0.50, peak_qps: 120, target_util: 0.80, continuous_batching: true, speculative_decoding: true, disaggregated_prefill_decode: true }},
        m3_local: {{ accelerator: "m3_ultra", model: "coder_32b", quantization: "int4", tp_degree: 1, batch_size: 4, prompt_tokens: 2048, output_tokens: 512, prefix_cache_hit_rate: 0.40, peak_qps: 4, target_util: 0.75, continuous_batching: true, speculative_decoding: true, disaggregated_prefill_decode: false }},
        l40s_oom: {{ accelerator: "l40s_48gb", model: "llama_70b", quantization: "fp16", tp_degree: 1, batch_size: 16, prompt_tokens: 2048, output_tokens: 512, prefix_cache_hit_rate: 0.0, peak_qps: 20, target_util: 0.75, continuous_batching: true, speculative_decoding: false, disaggregated_prefill_decode: false }},
      }};

      function applyPreset(name) {{
        const p = PRESETS[name];
        if (!p) return;
        document.getElementById("rf-accel").value = p.accelerator;
        document.getElementById("rf-model").value = p.model;
        document.getElementById("rf-quant").value = p.quantization;
        document.getElementById("rf-tp").value = String(p.tp_degree);
        document.getElementById("rf-batch").value = String(p.batch_size);
        document.getElementById("rf-prompt").value = String(p.prompt_tokens);
        document.getElementById("rf-output").value = String(p.output_tokens);
        document.getElementById("rf-cache").value = String(Math.round(p.prefix_cache_hit_rate * 100));
        document.getElementById("rf-qps").value = String(p.peak_qps);
        document.getElementById("rf-util").value = String(Math.round(p.target_util * 100));
        document.getElementById("rf-cont-batch").checked = Boolean(p.continuous_batching);
        document.getElementById("rf-spec-dec").checked = Boolean(p.speculative_decoding);
        document.getElementById("rf-disagg").checked = Boolean(p.disaggregated_prefill_decode);
        runSimulation();
      }}

      ["rf-accel", "rf-model", "rf-quant", "rf-tp", "rf-batch", "rf-prompt", "rf-output", "rf-cache", "rf-qps", "rf-util", "rf-cont-batch", "rf-spec-dec", "rf-disagg"].forEach(function(id) {{
        const el = document.getElementById(id);
        if (el) {{
          el.addEventListener("input", runSimulation);
          el.addEventListener("change", runSimulation);
        }}
      }});

      document.querySelectorAll("[data-preset]").forEach(function(btn) {{
        btn.addEventListener("click", function() {{
          document.querySelectorAll("[data-preset]").forEach(function(b) {{ b.classList.remove("rf-btn--primary"); }});
          btn.classList.add("rf-btn--primary");
          applyPreset(btn.getAttribute("data-preset"));
        }});
      }});
    }})();
    </script>
    """

    return page_shell("GPU Roofline Simulator", "roofline", body, extra_style=extra_style)
