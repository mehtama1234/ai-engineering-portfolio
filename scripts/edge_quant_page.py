"""Interactive On-Device Quantization & Edge NPU Deployment Lab page renderer.

Self-contained static + live-API dual-mode workbench:
  - Server-renders initial theme-aware inline SVGs (Perplexity vs. RAM Pareto
    and Decode Speed across Quantization Formats) using site/kit/tokens.css
    variables only (zero hardcoded hex colors, zero external CDN assets).
  - Probes runtime-mode.json first: on live workbench_server.py calls
    POST /api/edge-quant/simulate; on static GitHub Pages runs an exact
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

from ai_jobs.edge_quant_lab import (
    DEFAULT_CONFIG,
    DEVICE_CATALOG,
    DEVICE_ORDER,
    KV_PRECISION_CATALOG,
    MODEL_CATALOG,
    QUANT_CATALOG,
    QUANT_ORDER,
    load_or_run_receipt,
    simulate_edge_quant,
)


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def _render_pareto_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware Perplexity Delta vs. RAM Footprint Pareto SVG."""
    w, h = 720, 280
    pad_l, pad_r, pad_t, pad_b = 64, 28, 36, 48
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    rows = sim["format_comparison"]
    usable_ram = float(sim["memory"]["usable_ram_gb"])
    active_qid = sim["quant_format"]["id"]

    max_ram = max([usable_ram * 1.15] + [float(r["total_ram_gb"]) * 1.08 for r in rows])
    max_ppl = max([0.40] + [float(r["ppl_delta"]) * 1.18 for r in rows])

    def sx(ram: float) -> float:
        return pad_l + (ram / max_ram) * plot_w

    def sy(ppl: float) -> float:
        return pad_t + plot_h - (ppl / max_ppl) * plot_h

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="eq-svg-pareto" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="Perplexity delta versus RAM footprint across 6 quantization formats">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
    ]

    # Gridlines (horizontal & vertical)
    for step in range(5):
        frac = step / 4.0
        yv = max_ppl * frac
        yy = sy(yv)
        parts.append(
            f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{w - pad_r}" y2="{yy:.1f}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{pad_l - 8}" y="{yy + 3.5:.1f}" text-anchor="end" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">+{yv:.2f}</text>'
        )

        xv = max_ram * frac
        xx = sx(xv)
        parts.append(
            f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{pad_t + plot_h}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{xx:.1f}" y="{pad_t + plot_h + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{xv:.1f} GB</text>'
        )

    # Shaded OOM zone right of usable_ram_gb
    ceil_x = sx(usable_ram)
    if ceil_x < w - pad_r:
        parts.append(
            f'<rect x="{ceil_x:.1f}" y="{pad_t}" width="{(w - pad_r - ceil_x):.1f}" height="{plot_h}" '
            f'fill="var(--hold-wash)" opacity="0.55"/>'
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

    # Device usable RAM ceiling line
    parts.append(
        f'<line x1="{ceil_x:.1f}" y1="{pad_t}" x2="{ceil_x:.1f}" y2="{pad_t + plot_h}" '
        f'stroke="var(--hold)" stroke-width="2" stroke-dasharray="5 4"/>'
    )
    ceil_anchor = "end" if ceil_x > w - pad_r - 120 else "start"
    ceil_dx = -6 if ceil_anchor == "end" else 6
    parts.append(
        f'<text x="{ceil_x + ceil_dx:.1f}" y="{pad_t + 14}" text-anchor="{ceil_anchor}" '
        f'fill="var(--hold)" font-family="var(--font-label)" font-size="10.5" font-weight="700">'
        f'RAM Ceiling: {usable_ram:.1f} GB</text>'
    )

    # Connect Pareto curve points ordered by RAM descending
    ordered = sorted(rows, key=lambda r: float(r["total_ram_gb"]))
    poly_pts = " ".join(
        f"{sx(float(r['total_ram_gb'])):.1f},{sy(float(r['ppl_delta'])):.1f}" for r in ordered
    )
    parts.append(
        f'<polyline fill="none" stroke="var(--mark-2)" stroke-width="1.8" '
        f'stroke-dasharray="4 3" points="{poly_pts}"/>'
    )

    # Scatter points with offset labels to prevent overlap
    for idx, r in enumerate(ordered):
        cx = sx(float(r["total_ram_gb"]))
        cy = sy(float(r["ppl_delta"]))
        is_active = r["quant_id"] == active_qid
        is_oom = bool(r["oom"])
        fill = "var(--hold)" if is_oom else ("var(--rust)" if is_active else "var(--mark-1)")
        radius = 7.5 if is_active else 5.5

        if is_active:
            parts.append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="12" fill="none" '
                f'stroke="var(--rust)" stroke-width="2" stroke-dasharray="3 2"/>'
            )
        parts.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{radius}" fill="{fill}" '
            f'stroke="var(--paper)" stroke-width="1.5"/>'
        )
        ly = cy - 11 if idx % 2 == 0 else cy + 17
        ly = max(pad_t + 12, min(pad_t + plot_h - 6, ly))
        anchor = "end" if cx > w - pad_r - 70 else "start"
        lx = cx - 8 if anchor == "end" else cx + 8
        suffix = " (OOM)" if is_oom else ""
        parts.append(
            f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" '
            f'fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" '
            f'font-weight="{"700" if is_active else "500"}">{_esc(r["quant_short"])}{suffix}</text>'
        )

    # Axis titles & legend
    parts.append(
        f'<text x="{pad_l + plot_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Total RAM Footprint (Weights + KV-Cache + Runtime, GB) — Lower is Better</text>'
    )
    parts.append(
        f'<text x="16" y="{pad_t + plot_h / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 16 {pad_t + plot_h / 2:.1f})" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Perplexity Delta (+PPL)</text>'
    )
    parts.append(
        f'<text x="{pad_l}" y="20" fill="var(--ink)" font-family="var(--font-label)" '
        f'font-size="11" font-weight="600">{_esc(sim["model"]["short_label"])} on '
        f'{_esc(sim["device"]["name"])} &middot; Lower-Left = Best Quality &amp; Smallest RAM</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _render_tps_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware Decode Speed (tok/s) Horizontal Bar Chart SVG."""
    w, h = 720, 260
    pad_l, pad_r, pad_t, pad_b = 112, 92, 34, 34
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    rows = sim["format_comparison"]
    active_qid = sim["quant_format"]["id"]
    max_tps = max([20.0] + [float(r["decode_tps"]) * 1.12 for r in rows])

    n = len(rows)
    row_h = plot_h / max(1, n)
    bar_h = min(22.0, row_h * 0.62)

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="eq-svg-tps" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="Decode speed in tokens per second across 6 quantization formats">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
        (
            f'<text x="{pad_l}" y="20" fill="var(--ink)" font-family="var(--font-label)" '
            f'font-size="11" font-weight="600">Decode Throughput (tok/s) &middot; '
            f'{_esc(sim["model"]["short_label"])} on {_esc(sim["device"]["name"])}</text>'
        ),
    ]

    # Vertical gridlines
    for step in range(5):
        frac = step / 4.0
        xv = max_tps * frac
        xx = pad_l + frac * plot_w
        parts.append(
            f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{pad_t + plot_h}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{xx:.1f}" y="{pad_t + plot_h + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{xv:.0f}</text>'
        )

    parts.append(
        f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + plot_h}" '
        f'stroke="var(--line-strong)" stroke-width="1.5"/>'
    )

    for idx, r in enumerate(rows):
        cy = pad_t + idx * row_h + row_h / 2.0
        y0 = cy - bar_h / 2.0
        tps = float(r["decode_tps"])
        is_active = r["quant_id"] == active_qid
        is_oom = bool(r["oom"])
        bw = (tps / max_tps) * plot_w if tps > 0.0 else 0.0

        parts.append(
            f'<text x="{pad_l - 10}" y="{cy + 4:.1f}" text-anchor="end" '
            f'fill="var(--ink)" font-family="var(--font-label)" font-size="11" '
            f'font-weight="{"700" if is_active else "500"}">{_esc(r["quant_short"])}</text>'
        )

        if is_oom:
            parts.append(
                f'<rect x="{pad_l + 2}" y="{y0:.1f}" width="110" height="{bar_h:.1f}" rx="3" '
                f'fill="var(--hold-wash)" stroke="var(--hold)" stroke-width="1"/>'
            )
            parts.append(
                f'<text x="{pad_l + 10}" y="{cy + 4:.1f}" fill="var(--hold)" '
                f'font-family="var(--font-label)" font-size="10.5" font-weight="700">'
                f'OOM ({r["total_ram_gb"]:.1f} GB)</text>'
            )
        else:
            fill = "var(--rust)" if is_active else "var(--mark-2)"
            parts.append(
                f'<rect x="{pad_l}" y="{y0:.1f}" width="{max(2.0, bw):.1f}" height="{bar_h:.1f}" '
                f'rx="3" fill="{fill}"/>'
            )
            parts.append(
                f'<text x="{pad_l + bw + 7:.1f}" y="{cy + 4:.1f}" fill="var(--ink)" '
                f'font-family="var(--font-label)" font-size="10.5" '
                f'font-weight="{"700" if is_active else "500"}">{tps:.1f} tok/s</text>'
            )

    parts.append("</svg>")
    return "".join(parts)


def build_edge_quant_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the self-contained On-Device Quantization & Edge NPU Deployment Lab page."""
    receipt_data = receipt if receipt is not None else load_or_run_receipt()
    default_sim = receipt_data.get("default_simulation") or simulate_edge_quant(DEFAULT_CONFIG)
    benchmarks = receipt_data.get("device_benchmarks") or []
    invariants = receipt_data.get("invariants") or []
    inv_passed = int(receipt_data.get("invariants_passed", 0))
    inv_total = int(receipt_data.get("invariants_total", 8))
    receipt_sha = str(receipt_data.get("receipt_sha256", "unverified"))

    payload_json_safe = json.dumps(
        {
            "quant_formats": QUANT_CATALOG,
            "devices": DEVICE_CATALOG,
            "models": MODEL_CATALOG,
            "kv_precisions": KV_PRECISION_CATALOG,
            "quant_order": list(QUANT_ORDER),
            "device_order": list(DEVICE_ORDER),
            "default_config": DEFAULT_CONFIG,
        }
    ).replace("</", "<\\/")

    preset_defs = [
        ("14b", "apple_m4_max", "gguf_q4_k_m", "M4 Max / 14B Q4_K_M"),
        ("8b", "snapdragon_x_elite", "gguf_q4_k_m", "Snapdragon X / 8B Q4_K_M"),
        ("3b", "jetson_orin_nano", "awq_int4", "Jetson Orin / 3B AWQ-INT4"),
        ("3b", "iphone_16_pro", "gguf_q4_k_m", "iPhone 16 Pro / 3B Q4_K_M"),
        ("1b", "rpi5_ai_hat", "int8_q8_0", "RPi 5 + HAT / 1B INT8"),
        ("14b", "iphone_16_pro", "fp16", "iPhone 16 Pro / 14B FP16 (OOM)"),
    ]
    preset_buttons = "".join(
        f'<button type="button" class="eq-btn{" eq-btn--primary" if (m == DEFAULT_CONFIG["model"] and d == DEFAULT_CONFIG["device"] and q == DEFAULT_CONFIG["quant_format"]) else ""}" '
        f'data-model="{_esc(m)}" data-device="{_esc(d)}" data-quant="{_esc(q)}">{_esc(lbl)}</button>'
        for m, d, q, lbl in preset_defs
    )

    model_options = "".join(
        f'<option value="{_esc(mid)}"{" selected" if mid == DEFAULT_CONFIG["model"] else ""}>{_esc(m["name"])}</option>'
        for mid, m in MODEL_CATALOG.items()
    )
    device_options = "".join(
        f'<option value="{_esc(did)}"{" selected" if did == DEFAULT_CONFIG["device"] else ""}>{_esc(DEVICE_CATALOG[did]["name"])} ({DEVICE_CATALOG[did]["usable_ram_gb"]:.0f} GB usable)</option>'
        for did in DEVICE_ORDER
    )
    quant_options = "".join(
        f'<option value="{_esc(qid)}"{" selected" if qid == DEFAULT_CONFIG["quant_format"] else ""}>{_esc(QUANT_CATALOG[qid]["name"])}</option>'
        for qid in QUANT_ORDER
    )
    kv_options = "".join(
        f'<option value="{_esc(kid)}"{" selected" if kid == DEFAULT_CONFIG["kv_precision"] else ""}>{_esc(k["name"])}</option>'
        for kid, k in KV_PRECISION_CATALOG.items()
    )

    bench_rows = "".join(
        f"<tr>"
        f"<td><strong>{_esc(b['device_name'])}</strong></td>"
        f"<td>{_esc(b['model_name'])}</td>"
        f"<td><code>{_esc(b['quant_name'])}</code></td>"
        f"<td>{b['total_ram_gb']:.2f} / {b['usable_ram_gb']:.1f} GB</td>"
        f"<td>+{b['ppl_delta']:.4f}</td>"
        f"<td><strong>{b['decode_tps']:.1f} tok/s</strong></td>"
        f"<td>{b['thermal_watts']:.1f} W</td>"
        f"<td>{('{:.2f} h'.format(b['battery_hours']) if b['battery_hours'] is not None else 'Plugged-in')}</td>"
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

    initial_pareto_svg = _render_pareto_svg(default_sim)
    initial_tps_svg = _render_tps_svg(default_sim)
    mem = default_sim["memory"]
    qual = default_sim["quality"]
    perf = default_sim["performance"]
    therm = default_sim["thermals_power"]
    verd = default_sim["verdict"]
    bat_display = (
        f"{therm['battery_hours']:.2f} h" if therm["battery_hours"] is not None else "Plugged-in"
    )
    banner_cls = "eq-banner eq-banner--ok" if verd["pass_all"] else "eq-banner eq-banner--warn"

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .eq-wrap, .eq-wrap * { box-sizing:border-box; }
    .eq-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .eq-presets { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
    .eq-btn { display:inline-block; padding:9px 13px; border-radius:var(--radius-mark); font:600 12px/1.15 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .eq-btn:hover { border-color:var(--rust); }
    .eq-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .eq-btn--primary:hover { opacity:0.92; }
    .eq-workbench { display:grid; grid-template-columns:minmax(0,0.95fr) minmax(0,1.25fr); gap:16px; align-items:start; }
    .eq-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .eq-panel h3 { margin:0 0 10px; font:600 15px/1.3 var(--font-display); color:var(--ink); }
    .eq-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .eq-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .eq-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .eq-label strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .eq-select { width:100%; max-width:100%; padding:7px 9px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); font:500 13px/1.25 var(--font-body); }
    .eq-range { width:100%; max-width:100%; accent-color:var(--rust); cursor:pointer; }
    .eq-banner { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--line); font-size:14px; line-height:1.45; color:var(--ink); margin-bottom:12px; }
    .eq-banner--ok { border-left:4px solid var(--rust); background:var(--peach-soft); }
    .eq-banner--warn { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .eq-metrics { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .eq-metric { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .eq-metric__k { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .eq-metric__v { font:700 15.5px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:3px; overflow-wrap:anywhere; }
    .eq-metric__sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .eq-charts { display:grid; grid-template-columns:1fr; gap:14px; margin-top:14px; }
    .eq-chart-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px; min-width:0; }
    .eq-chart-card h3 { margin:0 0 8px; font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .eq-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:8px 0 0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    @media (max-width:860px) {
      .eq-workbench { grid-template-columns:1fr; }
    }
    @media (max-width:640px) {
      .eq-controls, .eq-metrics { grid-template-columns:1fr; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">On-Device Quantization &amp; Edge NPU</span>
            <span class="ev-pill">6 Formats &middot; 5 Edge Targets &middot; 1B..14B Models</span>
          </div>
          <h1>On-Device Quantization &amp; Edge NPU Deployment Lab</h1>
          <p class="sd-hero__ans">Compare FP16, INT8/Q8_0, AWQ-INT4, GPTQ-INT4, GGUF Q4_K_M, and Q2_K across Apple M4 Max, iPhone 16 Pro NPU, Jetson Orin Nano, Snapdragon X Elite, and Raspberry Pi 5 + AI HAT. Measure exact RAM and KV-cache footprint, perplexity loss, memory-bandwidth decode speed, thermal watts, battery life, and OOM/thermal pass-fail verdicts.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#edge-quant-lab">Launch Simulator</a>
            <a class="sd-btn" href="roofline.html">Serving Roofline</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>6 Formats</strong><span>FP16 to 2-bit Q2_K</span></div>
          <div class="sd-stat"><strong id="eq-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{inv_passed}/{inv_total} Pass</strong><span>CI Physics Invariants</span></div>
          <div class="sd-stat"><strong><code>{_esc(receipt_sha[:10])}</code></strong><span>Receipt SHA-256</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap eq-wrap" id="edge-quant-lab">
      <section class="sd-sec">
        <div class="sd-card" style="border-left:4px solid var(--rust);">
          <div class="ev-pills"><span class="ev-pill ev-pill--rust">Everyday Mental Model</span></div>
          <h3>Packing a Suitcase for an Overhead Carry-On Bin</h3>
          <p>Deploying a language model on a phone or laptop is like packing winter coats into an airplane carry-on bin. Uncompressed 16-bit weights (FP16) have zero wrinkles, but they burst the memory limit and crash with an Out-of-Memory (OOM) error. 4-bit quantization (GGUF Q4_K_M or AWQ-INT4) vacuum-seals those weights into a quarter of the space so they fit inside RAM and stream out of memory nearly four times faster, adding only tiny creases (small perplexity drift). Pushing down to 2-bit (Q2_K) crushes the numbers so tightly that answer quality visibly frays.</p>
          <p class="sd-strip" style="margin-top:6px;"><strong>Plain Rule:</strong> Single-user token generation on edge hardware is limited by how fast the chip reads weights from RAM (memory bandwidth in GB/s), not just headline NPU TOPS. Shrink weights to 4-bit first to clear the RAM ceiling and multiply decode speed before considering 2-bit.</p>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Interactive Edge Quantization &amp; NPU Workbench</h2>
        <p class="sd-lead" id="eq-mode-note">Detecting runtime mode...</p>

        <div class="eq-presets" role="group" aria-label="Edge hardware and model presets">
          {preset_buttons}
        </div>

        <div class="eq-workbench">
          <div class="eq-panel">
            <h3>Model, Hardware &amp; Thermal Controls</h3>
            <div class="eq-controls">
              <label class="eq-field">
                <span class="eq-label">Model Size</span>
                <select id="eq-model" class="eq-select">{model_options}</select>
              </label>
              <label class="eq-field">
                <span class="eq-label">Edge Target</span>
                <select id="eq-device" class="eq-select">{device_options}</select>
              </label>
              <label class="eq-field">
                <span class="eq-label">Quantization Format</span>
                <select id="eq-quant" class="eq-select">{quant_options}</select>
              </label>
              <label class="eq-field">
                <span class="eq-label">KV-Cache Precision</span>
                <select id="eq-kv" class="eq-select">{kv_options}</select>
              </label>
              <label class="eq-field">
                <span class="eq-label">Context Length <strong id="eq-ctx-val">{DEFAULT_CONFIG['context_length']:,} tok</strong></span>
                <input id="eq-ctx" class="eq-range" type="range" min="512" max="32768" step="512" value="{DEFAULT_CONFIG['context_length']}"/>
              </label>
              <label class="eq-field">
                <span class="eq-label">Batch Size <strong id="eq-batch-val">{DEFAULT_CONFIG['batch_size']}</strong></span>
                <input id="eq-batch" class="eq-range" type="range" min="1" max="8" step="1" value="{DEFAULT_CONFIG['batch_size']}"/>
              </label>
              <label class="eq-field">
                <span class="eq-label">Calibration Quality <strong id="eq-calib-val">{DEFAULT_CONFIG['calibration_quality']:.2f}</strong></span>
                <input id="eq-calib" class="eq-range" type="range" min="0.20" max="1.00" step="0.05" value="{DEFAULT_CONFIG['calibration_quality']:.2f}"/>
              </label>
              <label class="eq-field">
                <span class="eq-label">Ambient Temp <strong id="eq-temp-val">{DEFAULT_CONFIG['ambient_temp_c']:.0f} &deg;C</strong></span>
                <input id="eq-temp" class="eq-range" type="range" min="10" max="55" step="1" value="{DEFAULT_CONFIG['ambient_temp_c']:.0f}"/>
              </label>
            </div>
          </div>

          <div class="eq-panel">
            <h3>Live Footprint, Speed &amp; Thermal Verdict</h3>
            <div id="eq-banner" class="{banner_cls}">
              <strong>{_esc(verd['label'])}</strong> &mdash;
              {_esc(default_sim['model']['short_label'])} in {_esc(default_sim['quant_format']['name'])} uses
              {mem['total_ram_gb']:.2f} GB / {mem['usable_ram_gb']:.1f} GB usable RAM on {_esc(default_sim['device']['name'])}.
            </div>

            <div class="eq-metrics">
              <div class="eq-metric">
                <div class="eq-metric__k">Total RAM Footprint</div>
                <div class="eq-metric__v" id="eq-m-ram">{mem['total_ram_gb']:.2f} GB</div>
                <div class="eq-metric__sub" id="eq-m-ram-sub">W:{mem['weights_gb']:.2f} + KV:{mem['kv_cache_gb']:.2f} + RT:{mem['runtime_gb']:.2f} GB</div>
              </div>
              <div class="eq-metric">
                <div class="eq-metric__k">Decode Speed</div>
                <div class="eq-metric__v" id="eq-m-tps">{perf['decode_tps']:.1f} tok/s</div>
                <div class="eq-metric__sub" id="eq-m-tps-sub">{perf['ms_per_token']:.1f} ms/tok ({_esc(perf['bottleneck'])})</div>
              </div>
              <div class="eq-metric">
                <div class="eq-metric__k">Perplexity Delta</div>
                <div class="eq-metric__v" id="eq-m-ppl">+{qual['ppl_delta']:.4f}</div>
                <div class="eq-metric__sub" id="eq-m-ppl-sub">PPL {qual['effective_ppl']:.2f} (FP16 {qual['base_fp16_ppl']:.2f})</div>
              </div>
              <div class="eq-metric">
                <div class="eq-metric__k">Thermal Draw</div>
                <div class="eq-metric__v" id="eq-m-watts">{therm['thermal_watts']:.2f} W</div>
                <div class="eq-metric__sub" id="eq-m-watts-sub">Ceiling {therm['thermal_tdp_w']:.1f} W (Headroom {therm['thermal_headroom_w']:+.1f} W)</div>
              </div>
              <div class="eq-metric">
                <div class="eq-metric__k">Battery / Energy</div>
                <div class="eq-metric__v" id="eq-m-bat">{_esc(bat_display)}</div>
                <div class="eq-metric__sub" id="eq-m-bat-sub">{therm['energy_wh_per_1k_tok']:.4f} Wh / 1k tok</div>
              </div>
              <div class="eq-metric">
                <div class="eq-metric__k">Effective Bits / Weight</div>
                <div class="eq-metric__v" id="eq-m-bits">{mem['effective_bits_per_weight']:.2f} b/wt</div>
                <div class="eq-metric__sub" id="eq-m-bits-sub">RAM util {mem['ram_utilization_pct']:.1f}%</div>
              </div>
            </div>
          </div>
        </div>

        <div class="eq-charts">
          <div class="eq-chart-card">
            <h3>Perplexity Delta vs. RAM Footprint Pareto Frontier (All 6 Formats)</h3>
            <div id="eq-pareto-host">{initial_pareto_svg}</div>
          </div>
          <div class="eq-chart-card">
            <h3>Decode Throughput (tok/s) Across Quantization Formats</h3>
            <div id="eq-tps-host">{initial_tps_svg}</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Reference Edge Deployment Benchmark Matrix</h2>
        <p class="sd-lead">Verified reference profiles across all five edge hardware targets, including an intentional iPhone 16 Pro 14B FP16 out-of-memory guard check.</p>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>Edge Target</th>
                <th>Model</th>
                <th>Format</th>
                <th>RAM / Usable</th>
                <th>PPL Delta</th>
                <th>Decode Speed</th>
                <th>Power</th>
                <th>Battery</th>
                <th>Verdict</th>
              </tr>
            </thead>
            <tbody>{bench_rows}</tbody>
          </table>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Signed CI Verification Receipt</h2>
        <p class="sd-lead">Canonical timestamp-free SHA-256 receipt verifying {inv_passed}/{inv_total} deterministic edge quantization physics invariants: <code>{_esc(receipt_sha)}</code></p>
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
        <pre class="eq-pre">PYTHONPATH=src python3 -m ai_jobs.edge_quant_lab --verify-all
PYTHONPATH=src python3 -m ai_jobs.edge_quant_lab --verify-receipt experiments/results/edge_quant_receipt.json</pre>
      </section>
    </main>

    <script>
    (function() {{
      const PAYLOAD = {payload_json_safe};
      const QUANT_CATALOG = PAYLOAD.quant_formats;
      const DEVICE_CATALOG = PAYLOAD.devices;
      const MODEL_CATALOG = PAYLOAD.models;
      const KV_PRECISION_CATALOG = PAYLOAD.kv_precisions;
      const QUANT_ORDER = PAYLOAD.quant_order;
      const DEVICE_ORDER = PAYLOAD.device_order;
      const DEFAULT_CONFIG = PAYLOAD.default_config;

      let liveMode = false;

      function round2(v) {{
        return Math.round(Number(v) * 100) / 100;
      }}

      function round4(v) {{
        return Math.round(Number(v) * 10000) / 10000;
      }}

      function evaluateSingleStatic(model, device, quant, kv, contextLength, batchSize, calibrationQuality, ambientTempC) {{
        const effectiveBits = quant.bits_per_weight + quant.scale_overhead_bits;
        const weightsGb = (model.params_b * effectiveBits) / 8.0;
        const kvCacheGb = (
          2.0 * model.num_layers * model.num_kv_heads * model.head_dim *
          contextLength * batchSize * kv.bytes_per_elem
        ) / 1e9;
        const runtimeGb = device.runtime_overhead_gb + 0.03 * model.params_b * batchSize;
        const totalRamGb = weightsGb + kvCacheGb + runtimeGb;
        const usableRamGb = device.usable_ram_gb;
        const ramUtilizationPct = (totalRamGb / usableRamGb) * 100.0;
        const ramHeadroomGb = usableRamGb - totalRamGb;
        const oom = totalRamGb > usableRamGb;

        const calibPenalty = quant.calibration_sensitivity * (1.0 - calibrationQuality) * 1.25;
        const pplDelta = (quant.base_ppl_delta + calibPenalty) * model.quant_sensitivity_mult + kv.ppl_penalty;
        const effectivePpl = model.base_fp16_ppl + pplDelta;
        const pplIncreasePct = (pplDelta / model.base_fp16_ppl) * 100.0;

        const bytesPerTokenGb = weightsGb + kvCacheGb * 0.50;
        const effectiveBwGbS = (device.mem_bw_gb_s * quant.npu_efficiency_factor) / (1.0 + quant.dequant_overhead_frac);
        const bwLimitedTps = (effectiveBwGbS / bytesPerTokenGb) * Math.pow(batchSize, 0.85);

        const precisionComputeMult = quant.bits_per_weight >= 16.0 ? 0.42 : 0.72;
        const effectiveTops = device.npu_tops * precisionComputeMult * quant.npu_efficiency_factor;
        const computeLimitedTps = (
          (effectiveTops * 1000.0) /
          (2.0 * model.params_b * (1.0 + quant.dequant_overhead_frac))
        ) * Math.pow(batchSize, 0.90);

        const ambientDerate = Math.max(0.70, 1.0 - Math.max(0.0, ambientTempC - 25.0) * 0.012);
        const rawDecodeTps = Math.min(bwLimitedTps, computeLimitedTps) * ambientDerate;
        const bottleneck = bwLimitedTps <= computeLimitedTps ? "memory_bandwidth" : "npu_compute";
        const decodeTps = oom ? 0.0 : rawDecodeTps;
        const msPerToken = decodeTps <= 0.0 ? 0.0 : (1000.0 / decodeTps);

        const bwUtil = Math.min(1.0, (rawDecodeTps * bytesPerTokenGb) / Math.max(1e-6, device.mem_bw_gb_s));
        const computeUtil = Math.min(1.0, (rawDecodeTps * 2.0 * model.params_b) / Math.max(1e-6, device.npu_tops * 1000.0));
        const loadFactor = Math.min(
          1.0,
          0.25 + 0.55 * bwUtil + 0.35 * computeUtil + 0.08 * quant.dequant_overhead_frac
        );
        const tempMult = 1.0 + Math.max(0.0, ambientTempC - 25.0) * 0.015;
        const thermalWatts = device.idle_power_w + device.active_power_scale_w * loadFactor * tempMult;
        const effectiveTdpW = device.thermal_tdp_w * Math.max(0.40, (85.0 - ambientTempC) / 60.0);
        const thermalHeadroomW = effectiveTdpW - thermalWatts;
        const thermalThrottled = thermalWatts > effectiveTdpW;

        let batteryHours = null;
        if (device.power_profile === "battery" && device.battery_wh > 0.0) {{
          batteryHours = round2(device.battery_wh / thermalWatts);
        }}

        const energyWhPer1kTok = decodeTps <= 0.0 ? 0.0 : (thermalWatts / decodeTps) * (1000.0 / 3600.0);

        let verdict = "PASS";
        let verdictLabel = "PASS \u2014 Fits RAM & Thermal Envelope";
        let passAll = true;
        if (oom) {{
          verdict = "FAIL_OOM";
          verdictLabel = "FAIL \u2014 Out of Memory (OOM)";
          passAll = false;
        }} else if (thermalThrottled) {{
          verdict = "WARN_THERMAL";
          verdictLabel = "WARN \u2014 Thermal Ceiling Exceeded";
          passAll = false;
        }} else if (pplDelta > 0.75) {{
          verdict = "WARN_QUALITY";
          verdictLabel = "WARN \u2014 High Perplexity Loss";
          passAll = true;
        }}

        return {{
          quant_id: quant.id,
          quant_name: quant.name,
          quant_short: quant.short_label,
          device_id: device.id,
          device_name: device.name,
          device_short: device.short_label,
          effective_bits_per_weight: round2(effectiveBits),
          weights_gb: round2(weightsGb),
          kv_cache_gb: round2(kvCacheGb),
          runtime_gb: round2(runtimeGb),
          total_ram_gb: round2(totalRamGb),
          usable_ram_gb: round2(usableRamGb),
          ram_headroom_gb: round2(ramHeadroomGb),
          ram_utilization_pct: round2(ramUtilizationPct),
          oom: oom,
          base_fp16_ppl: round2(model.base_fp16_ppl),
          ppl_delta: round4(pplDelta),
          effective_ppl: round2(effectivePpl),
          ppl_increase_pct: round2(pplIncreasePct),
          bw_limited_tps: round2(bwLimitedTps),
          compute_limited_tps: round2(computeLimitedTps),
          theoretical_decode_tps: round2(rawDecodeTps),
          decode_tps: round2(decodeTps),
          ms_per_token: round2(msPerToken),
          bottleneck: bottleneck,
          thermal_watts: round2(thermalWatts),
          thermal_tdp_w: round2(effectiveTdpW),
          thermal_headroom_w: round2(thermalHeadroomW),
          thermal_throttled: thermalThrottled,
          power_profile: device.power_profile,
          battery_hours: batteryHours,
          energy_wh_per_1k_tok: round4(energyWhPer1kTok),
          verdict: verdict,
          verdict_label: verdictLabel,
          pass_all: passAll,
        }};
      }}

      function simulateEdgeQuantStatic(rawCfg) {{
        const cfg = Object.assign({{}}, DEFAULT_CONFIG, rawCfg || {{}});
        const model = MODEL_CATALOG[cfg.model] || MODEL_CATALOG[DEFAULT_CONFIG.model];
        const device = DEVICE_CATALOG[cfg.device] || DEVICE_CATALOG[DEFAULT_CONFIG.device];
        const quant = QUANT_CATALOG[cfg.quant_format] || QUANT_CATALOG[DEFAULT_CONFIG.quant_format];
        const kv = KV_PRECISION_CATALOG[cfg.kv_precision] || KV_PRECISION_CATALOG[DEFAULT_CONFIG.kv_precision];
        const contextLength = Number(cfg.context_length);
        const batchSize = Number(cfg.batch_size);
        const calibrationQuality = Number(cfg.calibration_quality);
        const ambientTempC = Number(cfg.ambient_temp_c);

        const primary = evaluateSingleStatic(
          model, device, quant, kv, contextLength, batchSize, calibrationQuality, ambientTempC
        );
        const formatComparison = QUANT_ORDER.map((qid) =>
          evaluateSingleStatic(
            model, device, QUANT_CATALOG[qid], kv, contextLength, batchSize, calibrationQuality, ambientTempC
          )
        );
        const deviceComparison = DEVICE_ORDER.map((did) =>
          evaluateSingleStatic(
            model, DEVICE_CATALOG[did], quant, kv, contextLength, batchSize, calibrationQuality, ambientTempC
          )
        );

        return {{
          config: cfg,
          model: model,
          device: device,
          quant_format: quant,
          kv_precision: kv,
          memory: {{
            weights_gb: primary.weights_gb,
            kv_cache_gb: primary.kv_cache_gb,
            runtime_gb: primary.runtime_gb,
            total_ram_gb: primary.total_ram_gb,
            usable_ram_gb: primary.usable_ram_gb,
            ram_headroom_gb: primary.ram_headroom_gb,
            ram_utilization_pct: primary.ram_utilization_pct,
            effective_bits_per_weight: primary.effective_bits_per_weight,
            oom: primary.oom,
          }},
          quality: {{
            base_fp16_ppl: primary.base_fp16_ppl,
            ppl_delta: primary.ppl_delta,
            effective_ppl: primary.effective_ppl,
            ppl_increase_pct: primary.ppl_increase_pct,
          }},
          performance: {{
            bw_limited_tps: primary.bw_limited_tps,
            compute_limited_tps: primary.compute_limited_tps,
            theoretical_decode_tps: primary.theoretical_decode_tps,
            decode_tps: primary.decode_tps,
            ms_per_token: primary.ms_per_token,
            bottleneck: primary.bottleneck,
          }},
          thermals_power: {{
            thermal_watts: primary.thermal_watts,
            thermal_tdp_w: primary.thermal_tdp_w,
            thermal_headroom_w: primary.thermal_headroom_w,
            thermal_throttled: primary.thermal_throttled,
            power_profile: primary.power_profile,
            battery_hours: primary.battery_hours,
            energy_wh_per_1k_tok: primary.energy_wh_per_1k_tok,
          }},
          verdict: {{
            code: primary.verdict,
            label: primary.verdict_label,
            pass_all: primary.pass_all,
          }},
          format_comparison: formatComparison,
          device_comparison: deviceComparison,
          mode: "static_browser_simulator",
        }};
      }}

      function escHtml(s) {{
        return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
      }}

      function renderParetoSvg(sim) {{
        const w = 720, h = 280;
        const padL = 64, padR = 28, padT = 36, padB = 48;
        const plotW = w - padL - padR;
        const plotH = h - padT - padB;
        const rows = sim.format_comparison;
        const usableRam = Number(sim.memory.usable_ram_gb);
        const activeQid = sim.quant_format.id;
        const maxRam = Math.max(usableRam * 1.15, ...rows.map(r => Number(r.total_ram_gb) * 1.08));
        const maxPpl = Math.max(0.40, ...rows.map(r => Number(r.ppl_delta) * 1.18));
        const sx = (ram) => padL + (ram / maxRam) * plotW;
        const sy = (ppl) => padT + plotH - (ppl / maxPpl) * plotH;

        const out = [
          `<svg class="sd-svg" id="eq-svg-pareto" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="Perplexity delta versus RAM footprint across 6 quantization formats">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`
        ];

        for (let step = 0; step < 5; step++) {{
          const frac = step / 4.0;
          const yv = maxPpl * frac;
          const yy = sy(yv);
          out.push(`<line x1="${{padL}}" y1="${{yy.toFixed(1)}}" x2="${{w - padR}}" y2="${{yy.toFixed(1)}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{padL - 8}}" y="${{(yy + 3.5).toFixed(1)}}" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">+${{yv.toFixed(2)}}</text>`);
          const xv = maxRam * frac;
          const xx = sx(xv);
          out.push(`<line x1="${{xx.toFixed(1)}}" y1="${{padT}}" x2="${{xx.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{xx.toFixed(1)}}" y="${{padT + plotH + 16}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{xv.toFixed(1)}} GB</text>`);
        }}

        const ceilX = sx(usableRam);
        if (ceilX < w - padR) {{
          out.push(`<rect x="${{ceilX.toFixed(1)}}" y="${{padT}}" width="${{(w - padR - ceilX).toFixed(1)}}" height="${{plotH}}" fill="var(--hold-wash)" opacity="0.55"/>`);
        }}

        out.push(`<line x1="${{padL}}" y1="${{padT}}" x2="${{padL}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        out.push(`<line x1="${{padL}}" y1="${{padT + plotH}}" x2="${{w - padR}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        out.push(`<line x1="${{ceilX.toFixed(1)}}" y1="${{padT}}" x2="${{ceilX.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--hold)" stroke-width="2" stroke-dasharray="5 4"/>`);

        const ceilAnchor = ceilX > w - padR - 120 ? "end" : "start";
        const ceilDx = ceilAnchor === "end" ? -6 : 6;
        out.push(`<text x="${{(ceilX + ceilDx).toFixed(1)}}" y="${{padT + 14}}" text-anchor="${{ceilAnchor}}" fill="var(--hold)" font-family="var(--font-label)" font-size="10.5" font-weight="700">RAM Ceiling: ${{usableRam.toFixed(1)}} GB</text>`);

        const ordered = rows.slice().sort((a, b) => Number(a.total_ram_gb) - Number(b.total_ram_gb));
        const polyPts = ordered.map(r => `${{sx(Number(r.total_ram_gb)).toFixed(1)}},${{sy(Number(r.ppl_delta)).toFixed(1)}}`).join(" ");
        out.push(`<polyline fill="none" stroke="var(--mark-2)" stroke-width="1.8" stroke-dasharray="4 3" points="${{polyPts}}"/>`);

        ordered.forEach((r, idx) => {{
          const cx = sx(Number(r.total_ram_gb));
          const cy = sy(Number(r.ppl_delta));
          const isActive = r.quant_id === activeQid;
          const isOom = Boolean(r.oom);
          const fill = isOom ? "var(--hold)" : (isActive ? "var(--rust)" : "var(--mark-1)");
          const radius = isActive ? 7.5 : 5.5;
          if (isActive) {{
            out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="12" fill="none" stroke="var(--rust)" stroke-width="2" stroke-dasharray="3 2"/>`);
          }}
          out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="${{radius}}" fill="${{fill}}" stroke="var(--paper)" stroke-width="1.5"/>`);
          const rawLy = idx % 2 === 0 ? cy - 11 : cy + 17;
          const ly = Math.max(padT + 12, Math.min(padT + plotH - 6, rawLy));
          const anchor = cx > w - padR - 70 ? "end" : "start";
          const lx = anchor === "end" ? cx - 8 : cx + 8;
          const suffix = isOom ? " (OOM)" : "";
          out.push(`<text x="${{lx.toFixed(1)}}" y="${{ly.toFixed(1)}}" text-anchor="${{anchor}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="${{isActive ? "700" : "500"}}">${{escHtml(r.quant_short)}}${{suffix}}</text>`);
        }});

        out.push(`<text x="${{(padL + plotW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Total RAM Footprint (Weights + KV-Cache + Runtime, GB) \u2014 Lower is Better</text>`);
        out.push(`<text x="16" y="${{(padT + plotH / 2).toFixed(1)}}" text-anchor="middle" transform="rotate(-90 16 ${{(padT + plotH / 2).toFixed(1)}})" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Perplexity Delta (+PPL)</text>`);
        out.push(`<text x="${{padL}}" y="20" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">${{escHtml(sim.model.short_label)}} on ${{escHtml(sim.device.name)}} \u00b7 Lower-Left = Best Quality &amp; Smallest RAM</text>`);
        out.push("</svg>");
        return out.join("");
      }}

      function renderTpsSvg(sim) {{
        const w = 720, h = 260;
        const padL = 112, padR = 92, padT = 34, padB = 34;
        const plotW = w - padL - padR;
        const plotH = h - padT - padB;
        const rows = sim.format_comparison;
        const activeQid = sim.quant_format.id;
        const maxTps = Math.max(20.0, ...rows.map(r => Number(r.decode_tps) * 1.12));
        const rowH = plotH / Math.max(1, rows.length);
        const barH = Math.min(22.0, rowH * 0.62);

        const out = [
          `<svg class="sd-svg" id="eq-svg-tps" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="Decode speed in tokens per second across 6 quantization formats">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`,
          `<text x="${{padL}}" y="20" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">Decode Throughput (tok/s) \u00b7 ${{escHtml(sim.model.short_label)}} on ${{escHtml(sim.device.name)}}</text>`
        ];

        for (let step = 0; step < 5; step++) {{
          const frac = step / 4.0;
          const xv = maxTps * frac;
          const xx = padL + frac * plotW;
          out.push(`<line x1="${{xx.toFixed(1)}}" y1="${{padT}}" x2="${{xx.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{xx.toFixed(1)}}" y="${{padT + plotH + 16}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{xv.toFixed(0)}}</text>`);
        }}
        out.push(`<line x1="${{padL}}" y1="${{padT}}" x2="${{padL}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);

        rows.forEach((r, idx) => {{
          const cy = padT + idx * rowH + rowH / 2.0;
          const y0 = cy - barH / 2.0;
          const tps = Number(r.decode_tps);
          const isActive = r.quant_id === activeQid;
          const isOom = Boolean(r.oom);
          const bw = tps > 0.0 ? (tps / maxTps) * plotW : 0.0;
          out.push(`<text x="${{padL - 10}}" y="${{(cy + 4).toFixed(1)}}" text-anchor="end" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="${{isActive ? "700" : "500"}}">${{escHtml(r.quant_short)}}</text>`);
          if (isOom) {{
            out.push(`<rect x="${{padL + 2}}" y="${{y0.toFixed(1)}}" width="110" height="${{barH.toFixed(1)}}" rx="3" fill="var(--hold-wash)" stroke="var(--hold)" stroke-width="1"/>`);
            out.push(`<text x="${{padL + 10}}" y="${{(cy + 4).toFixed(1)}}" fill="var(--hold)" font-family="var(--font-label)" font-size="10.5" font-weight="700">OOM (${{Number(r.total_ram_gb).toFixed(1)}} GB)</text>`);
          }} else {{
            const fill = isActive ? "var(--rust)" : "var(--mark-2)";
            out.push(`<rect x="${{padL}}" y="${{y0.toFixed(1)}}" width="${{Math.max(2.0, bw).toFixed(1)}}" height="${{barH.toFixed(1)}}" rx="3" fill="${{fill}}"/>`);
            out.push(`<text x="${{(padL + bw + 7).toFixed(1)}}" y="${{(cy + 4).toFixed(1)}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="${{isActive ? "700" : "500"}}">${{tps.toFixed(1)}} tok/s</text>`);
          }}
        }});

        out.push("</svg>");
        return out.join("");
      }}

      function readConfig() {{
        return {{
          model: document.getElementById("eq-model").value,
          device: document.getElementById("eq-device").value,
          quant_format: document.getElementById("eq-quant").value,
          kv_precision: document.getElementById("eq-kv").value,
          context_length: Number(document.getElementById("eq-ctx").value),
          batch_size: Number(document.getElementById("eq-batch").value),
          calibration_quality: Number(document.getElementById("eq-calib").value),
          ambient_temp_c: Number(document.getElementById("eq-temp").value),
        }};
      }}

      function syncLabels(cfg) {{
        document.getElementById("eq-ctx-val").textContent = cfg.context_length.toLocaleString() + " tok";
        document.getElementById("eq-batch-val").textContent = String(cfg.batch_size);
        document.getElementById("eq-calib-val").textContent = cfg.calibration_quality.toFixed(2);
        document.getElementById("eq-temp-val").textContent = cfg.ambient_temp_c.toFixed(0) + " \u00b0C";
      }}

      function applyResult(res) {{
        const mem = res.memory;
        const qual = res.quality;
        const perf = res.performance;
        const therm = res.thermals_power;
        const verd = res.verdict;

        const banner = document.getElementById("eq-banner");
        banner.className = verd.pass_all ? "eq-banner eq-banner--ok" : "eq-banner eq-banner--warn";
        banner.innerHTML =
          `<strong>${{escHtml(verd.label)}}</strong> \u2014 ` +
          `${{escHtml(res.model.short_label)}} in ${{escHtml(res.quant_format.name)}} uses ` +
          `${{Number(mem.total_ram_gb).toFixed(2)}} GB / ${{Number(mem.usable_ram_gb).toFixed(1)}} GB usable RAM on ${{escHtml(res.device.name)}}.`;

        document.getElementById("eq-m-ram").textContent = Number(mem.total_ram_gb).toFixed(2) + " GB";
        document.getElementById("eq-m-ram-sub").textContent =
          `W:${{Number(mem.weights_gb).toFixed(2)}} + KV:${{Number(mem.kv_cache_gb).toFixed(2)}} + RT:${{Number(mem.runtime_gb).toFixed(2)}} GB`;
        document.getElementById("eq-m-tps").textContent = Number(perf.decode_tps).toFixed(1) + " tok/s";
        document.getElementById("eq-m-tps-sub").textContent =
          `${{Number(perf.ms_per_token).toFixed(1)}} ms/tok (${{perf.bottleneck}})`;
        document.getElementById("eq-m-ppl").textContent = "+" + Number(qual.ppl_delta).toFixed(4);
        document.getElementById("eq-m-ppl-sub").textContent =
          `PPL ${{Number(qual.effective_ppl).toFixed(2)}} (FP16 ${{Number(qual.base_fp16_ppl).toFixed(2)}})`;
        document.getElementById("eq-m-watts").textContent = Number(therm.thermal_watts).toFixed(2) + " W";
        const hdSign = Number(therm.thermal_headroom_w) >= 0 ? "+" : "";
        document.getElementById("eq-m-watts-sub").textContent =
          `Ceiling ${{Number(therm.thermal_tdp_w).toFixed(1)}} W (Headroom ${{hdSign}}${{Number(therm.thermal_headroom_w).toFixed(1)}} W)`;
        document.getElementById("eq-m-bat").textContent =
          therm.battery_hours !== null && therm.battery_hours !== undefined
            ? Number(therm.battery_hours).toFixed(2) + " h"
            : "Plugged-in";
        document.getElementById("eq-m-bat-sub").textContent =
          Number(therm.energy_wh_per_1k_tok).toFixed(4) + " Wh / 1k tok";
        document.getElementById("eq-m-bits").textContent =
          Number(mem.effective_bits_per_weight).toFixed(2) + " b/wt";
        document.getElementById("eq-m-bits-sub").textContent =
          `RAM util ${{Number(mem.ram_utilization_pct).toFixed(1)}}%`;

        document.getElementById("eq-pareto-host").innerHTML = renderParetoSvg(res);
        document.getElementById("eq-tps-host").innerHTML = renderTpsSvg(res);
      }}

      function runSimulation() {{
        const cfg = readConfig();
        syncLabels(cfg);
        if (liveMode) {{
          fetch("/api/edge-quant/simulate", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(cfg),
          }})
            .then((r) => (r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status))))
            .then((data) => applyResult(data))
            .catch(() => applyResult(simulateEdgeQuantStatic(cfg)));
        }} else {{
          applyResult(simulateEdgeQuantStatic(cfg));
        }}
      }}

      ["eq-model", "eq-device", "eq-quant", "eq-kv", "eq-ctx", "eq-batch", "eq-calib", "eq-temp"].forEach((id) => {{
        const el = document.getElementById(id);
        if (el) {{
          el.addEventListener("input", runSimulation);
          el.addEventListener("change", runSimulation);
        }}
      }});

      document.querySelectorAll(".eq-presets .eq-btn").forEach((btn) => {{
        btn.addEventListener("click", () => {{
          document.querySelectorAll(".eq-presets .eq-btn").forEach((b) => b.classList.remove("eq-btn--primary"));
          btn.classList.add("eq-btn--primary");
          document.getElementById("eq-model").value = btn.dataset.model;
          document.getElementById("eq-device").value = btn.dataset.device;
          document.getElementById("eq-quant").value = btn.dataset.quant;
          runSimulation();
        }});
      }});

      fetch("runtime-mode.json")
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          const badge = document.getElementById("eq-mode-badge");
          const note = document.getElementById("eq-mode-note");
          if (badge) badge.textContent = liveMode ? "LIVE API" : "STATIC JS";
          if (note) {{
            note.textContent = liveMode
              ? "Connected to local Python backend (POST /api/edge-quant/simulate)."
              : "Running deterministic Python-parity simulator directly in your browser (zero server dependency).";
          }}
        }})
        .catch(() => {{
          liveMode = false;
          const badge = document.getElementById("eq-mode-badge");
          const note = document.getElementById("eq-mode-note");
          if (badge) badge.textContent = "STATIC JS";
          if (note) {{
            note.textContent = "Running deterministic Python-parity simulator directly in your browser (zero server dependency).";
          }}
        }});
    }})();
    </script>
    """

    return page_shell(
        "On-Device Quantization & Edge NPU Deployment Lab",
        "edge-quant-lab",
        body,
        extra_style=extra_style,
    )
