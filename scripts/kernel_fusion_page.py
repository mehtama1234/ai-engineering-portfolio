"""Interactive GPU Kernel Fusion, FlashAttention-3 & PagedAttention Memory-Layout Lab page renderer.

Self-contained static + live-API dual-mode workbench:
  - Server-renders 2 theme-aware inline SVGs using ONLY site/kit/tokens.css
    variables (zero hardcoded hex colors, zero external CDN assets):
      (a) HBM Bytes Moved vs. Sequence Length (4k..256k) across 5 engines (O(N^2) wall vs. O(N) tiling)
      (b) Achieved TFLOPS & MFU (%) across 5 attention execution engines
  - Includes plain-language Everyday Mental Model and 5-Rung Why-Ladder.
  - Probes runtime-mode.json first: on live workbench_server.py calls
    POST /api/kernel-fusion/simulate; on static GitHub Pages runs an exact
    Python-parity JavaScript simulator with zero 404 console errors.
"""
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

from ai_jobs.kernel_fusion_lab import (
    DEFAULT_CONFIG,
    ENGINE_CATALOG,
    ENGINE_ORDER,
    GPU_CATALOG,
    GPU_ORDER,
    PRECISION_CATALOG,
    PRECISION_ORDER,
    load_or_run_receipt,
    simulate_kernel_fusion,
)


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def _fmt_seq(seq_len: int) -> str:
    if seq_len >= 1024 and seq_len % 1024 == 0:
        return f"{seq_len // 1024}k"
    return f"{seq_len:,}"


def _render_hbm_seq_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware HBM Bytes Moved vs. Sequence Length (4k..256k) SVG."""
    w, h = 720, 290
    pad_l, pad_r, pad_t, pad_b = 68, 148, 38, 48
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    curves = sim["seq_curves"]
    active_eid = sim["engine"]["id"]
    cur_seq = int(sim["config"]["seq_len"])
    cur_gb = float(sim["compute_io"]["hbm_bytes_gb"])

    min_log_x = math.log2(4096.0)
    max_log_x = math.log2(262144.0)
    min_log_y = -2.0  # 0.01 GB
    max_log_y = 5.0   # 100,000 GB

    def sx(seq_val: float) -> float:
        clamped = max(4096.0, min(262144.0, seq_val))
        return pad_l + ((math.log2(clamped) - min_log_x) / (max_log_x - min_log_x)) * plot_w

    def sy(gb_val: float) -> float:
        lv = max(min_log_y, min(max_log_y, math.log10(max(gb_val, 0.01))))
        return pad_t + plot_h - ((lv - min_log_y) / (max_log_y - min_log_y)) * plot_h

    stroke_map = {
        "naive_sdpa_hbm": ("var(--hold)", "5 3", 2.2),
        "flash_attention_2_tiled": ("var(--mark-2)", "", 2.0),
        "flash_attention_3_fp8_async": ("var(--mark-1)", "", 2.2),
        "paged_attention_vllm": ("var(--mark-3)", "6 3", 2.0),
        "ring_attention_seq_parallel": ("var(--rust-dark)", "2 2", 2.0),
    }

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="kf-svg-hbm" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="HBM bytes transferred per attention layer versus sequence length from 4k to 256k across 5 engines">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
    ]

    # Log10 horizontal gridlines
    y_ticks = [
        (0.01, "0.01 GB"),
        (0.1, "0.1 GB"),
        (1.0, "1 GB"),
        (10.0, "10 GB"),
        (100.0, "100 GB"),
        (1000.0, "1k GB"),
        (10000.0, "10k GB"),
        (100000.0, "100k GB"),
    ]
    for yv, ylbl in y_ticks:
        yy = sy(yv)
        parts.append(
            f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{pad_l + plot_w}" y2="{yy:.1f}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{pad_l - 8}" y="{yy + 3.5:.1f}" text-anchor="end" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10">{ylbl}</text>'
        )

    # Log2 vertical gridlines (4k..256k)
    for s_tick in (4096, 8192, 16384, 32768, 65536, 131072, 262144):
        xx = sx(float(s_tick))
        parts.append(
            f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{pad_t + plot_h}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{xx:.1f}" y="{pad_t + plot_h + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{_fmt_seq(s_tick)}</text>'
        )

    # Axes
    parts.append(
        f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + plot_h}" '
        f'stroke="var(--line-strong)" stroke-width="1.5"/>'
    )
    parts.append(
        f'<line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{pad_l + plot_w}" y2="{pad_t + plot_h}" '
        f'stroke="var(--line-strong)" stroke-width="1.5"/>'
    )

    # Polylines & legend
    for idx, eid in enumerate(ENGINE_ORDER):
        pts = curves[eid]
        is_active = eid == active_eid
        base_stroke, dash, base_w = stroke_map[eid]
        stroke = "var(--rust)" if is_active else base_stroke
        sw = 3.0 if is_active else base_w
        dash_attr = f' stroke-dasharray="{dash}"' if (dash and not is_active) else ""
        poly_pts = " ".join(
            f"{sx(float(p['seq_len'])):.1f},{sy(float(p['hbm_bytes_gb'])):.1f}" for p in pts
        )
        parts.append(
            f'<polyline fill="none" stroke="{stroke}" stroke-width="{sw:.1f}"{dash_attr} points="{poly_pts}"/>'
        )

        ly = pad_t + 16 + idx * 28
        lx = pad_l + plot_w + 14
        parts.append(
            f'<line x1="{lx}" y1="{ly}" x2="{lx + 18}" y2="{ly}" stroke="{stroke}" '
            f'stroke-width="{sw:.1f}"{dash_attr}/>'
        )
        parts.append(
            f'<text x="{lx + 24}" y="{ly + 4}" fill="{"var(--rust)" if is_active else "var(--ink)"}" '
            f'font-family="var(--font-label)" font-size="10.5" font-weight="{"700" if is_active else "500"}">'
            f'{_esc(ENGINE_CATALOG[eid]["short_label"])}</text>'
        )

    # Operating point marker
    cx = sx(float(cur_seq))
    cy = sy(cur_gb)
    parts.append(
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="10" fill="none" '
        f'stroke="var(--rust)" stroke-width="2" stroke-dasharray="3 2"/>'
    )
    parts.append(
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5.5" fill="var(--rust)" '
        f'stroke="var(--paper)" stroke-width="1.5"/>'
    )
    lbl_anchor = "end" if cx > pad_l + plot_w - 115 else "start"
    lbl_dx = -12 if lbl_anchor == "end" else 12
    lbl_y = max(pad_t + 14, cy - 10)
    parts.append(
        f'<text x="{cx + lbl_dx:.1f}" y="{lbl_y:.1f}" text-anchor="{lbl_anchor}" '
        f'fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="700">'
        f'{cur_gb:.2f} GB @ {_fmt_seq(cur_seq)}</text>'
    )

    # Titles
    parts.append(
        f'<text x="{pad_l + plot_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Sequence Length N (Log2 Scale: O(N^2) Naive Wall vs. O(N) SRAM Tiling)</text>'
    )
    parts.append(
        f'<text x="15" y="{pad_t + plot_h / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 15 {pad_t + plot_h / 2:.1f})" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'HBM Bytes Moved / Layer (GB, Log10)</text>'
    )
    parts.append(
        f'<text x="{pad_l}" y="22" fill="var(--ink)" font-family="var(--font-label)" '
        f'font-size="11" font-weight="600">{_esc(sim["gpu"]["short_label"])} &middot; '
        f'{_esc(sim["precision_spec"]["short_label"])} &middot; H={sim["config"]["num_heads"]} (GQA {sim["config"]["gqa_ratio"]}:1)</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _render_tflops_mfu_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware Achieved TFLOPS & MFU (%) across 5 engines SVG."""
    w, h = 720, 260
    panel_gap = 26
    left_x0, left_w = 104, 210
    right_x0, right_w = left_x0 + left_w + panel_gap + 74, 195
    pad_t, pad_b = 44, 34
    plot_h = h - pad_t - pad_b

    rows = sim["engine_comparison"]
    active_eid = sim["engine"]["id"]
    peak_tf = float(sim["compute_io"]["peak_tflops"])
    max_tf = max([peak_tf * 0.25] + [float(r["achieved_tflops"]) * 1.18 for r in rows])

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="kf-svg-tflops" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="Achieved TFLOPS and Model FLOPs Utilization percentage across 5 attention engines">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
        (
            f'<text x="{left_x0}" y="24" fill="var(--ink)" font-family="var(--font-label)" '
            f'font-size="11" font-weight="700">Achieved TFLOPS / GPU (Peak {peak_tf:.0f})</text>'
        ),
        (
            f'<text x="{right_x0}" y="24" fill="var(--ink)" font-family="var(--font-label)" '
            f'font-size="11" font-weight="700">Tensor Core MFU (%)</text>'
        ),
    ]

    row_h = plot_h / max(1, len(rows))
    bar_h = min(22.0, row_h * 0.58)

    # Left panel: Achieved TFLOPS
    parts.append(
        f'<line x1="{left_x0}" y1="{pad_t}" x2="{left_x0}" y2="{pad_t + plot_h}" '
        f'stroke="var(--line-strong)" stroke-width="1.5"/>'
    )
    for idx, r in enumerate(rows):
        cy = pad_t + idx * row_h + row_h / 2.0
        y0 = cy - bar_h / 2.0
        tf = float(r["achieved_tflops"])
        is_active = r["engine_id"] == active_eid
        bw = (tf / max_tf) * left_w
        fill = "var(--rust)" if is_active else ("var(--hold)" if r["engine_id"] == "naive_sdpa_hbm" else "var(--mark-2)")

        parts.append(
            f'<text x="{left_x0 - 8}" y="{cy + 4:.1f}" text-anchor="end" '
            f'fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" '
            f'font-weight="{"700" if is_active else "500"}">{_esc(r["engine_short"])}</text>'
        )
        parts.append(
            f'<rect x="{left_x0}" y="{y0:.1f}" width="{max(3.0, bw):.1f}" height="{bar_h:.1f}" '
            f'rx="3" fill="{fill}"/>'
        )
        parts.append(
            f'<text x="{left_x0 + bw + 6:.1f}" y="{cy + 4:.1f}" fill="var(--ink)" '
            f'font-family="var(--font-label)" font-size="10" '
            f'font-weight="{"700" if is_active else "500"}">{tf:.0f} TF</text>'
        )

    # Divider
    div_x = left_x0 + left_w + panel_gap + 4
    parts.append(
        f'<line x1="{div_x}" y1="{pad_t - 10}" x2="{div_x}" y2="{pad_t + plot_h + 10}" '
        f'stroke="var(--line)" stroke-width="1" stroke-dasharray="3 3"/>'
    )

    # Right panel: MFU (%)
    parts.append(
        f'<line x1="{right_x0}" y1="{pad_t}" x2="{right_x0}" y2="{pad_t + plot_h}" '
        f'stroke="var(--line-strong)" stroke-width="1.5"/>'
    )
    for idx, r in enumerate(rows):
        cy = pad_t + idx * row_h + row_h / 2.0
        y0 = cy - bar_h / 2.0
        mfu = float(r["mfu_pct"])
        is_active = r["engine_id"] == active_eid
        bw = (min(100.0, mfu) / 100.0) * right_w
        fill = "var(--rust)" if is_active else ("var(--hold)" if r["engine_id"] == "naive_sdpa_hbm" else "var(--mark-1)")

        parts.append(
            f'<text x="{right_x0 - 8}" y="{cy + 4:.1f}" text-anchor="end" '
            f'fill="var(--ink)" font-family="var(--font-label)" font-size="10" '
            f'font-weight="{"700" if is_active else "500"}">{r["latency_ms"]:.2f} ms</text>'
        )
        parts.append(
            f'<rect x="{right_x0}" y="{y0:.1f}" width="{max(3.0, bw):.1f}" height="{bar_h:.1f}" '
            f'rx="3" fill="{fill}"/>'
        )
        parts.append(
            f'<text x="{right_x0 + bw + 6:.1f}" y="{cy + 4:.1f}" fill="var(--ink)" '
            f'font-family="var(--font-label)" font-size="10" '
            f'font-weight="{"700" if is_active else "500"}">{mfu:.1f}%</text>'
        )

    parts.append(
        f'<text x="{left_x0 + left_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">'
        f'Higher TFLOPS = Better Compute Roofline</text>'
    )
    parts.append(
        f'<text x="{right_x0 + right_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">'
        f'Layer Latency (ms) &amp; MFU (% of Peak)</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _build_kernel_fusion_body_and_style(receipt: dict[str, Any] | None = None) -> tuple[str, str]:
    """Return (body_html, extra_style) for the GPU Kernel Fusion Lab page."""
    receipt_data = receipt if receipt is not None else load_or_run_receipt()
    default_sim = receipt_data.get("default_simulation") or simulate_kernel_fusion(DEFAULT_CONFIG)
    benchmarks = receipt_data.get("benchmarks") or []
    invariants = receipt_data.get("invariants") or []
    inv_passed = int(receipt_data.get("invariants_passed", 0))
    inv_total = int(receipt_data.get("invariants_total", 8))
    receipt_sig = str(receipt_data.get("signature", "unverified"))

    payload_json_safe = json.dumps(
        {
            "engines": ENGINE_CATALOG,
            "gpus": GPU_CATALOG,
            "precisions": PRECISION_CATALOG,
            "engine_order": list(ENGINE_ORDER),
            "gpu_order": list(GPU_ORDER),
            "precision_order": list(PRECISION_ORDER),
            "default_config": DEFAULT_CONFIG,
        }
    ).replace("</", "<\\/")

    preset_defs = [
        ("flash_attention_3_fp8_async", "h100_sxm5", "fp8_e4m3", 16384, 128, 64, 8, 32, "H100 FA3 FP8 16k"),
        ("naive_sdpa_hbm", "h100_sxm5", "bf16", 16384, 128, 64, 8, 32, "H100 Naive O(N^2) Wall"),
        ("flash_attention_2_tiled", "h100_sxm5", "bf16", 16384, 128, 64, 8, 32, "H100 FA2 BF16 16k"),
        ("flash_attention_3_fp8_async", "b200_sxm", "fp8_e4m3", 65536, 128, 64, 8, 32, "B200 FA3 FP8 64k"),
        ("paged_attention_vllm", "h200_sxm", "bf16", 32768, 128, 64, 8, 16, "H200 PagedAttn B=16"),
        ("ring_attention_seq_parallel", "h100_sxm5", "fp8_e4m3", 262144, 128, 64, 8, 32, "8x H100 Ring 256k"),
    ]
    preset_buttons = "".join(
        f'<button type="button" class="kf-btn{" kf-btn--primary" if (eid == DEFAULT_CONFIG["engine_id"] and gid == DEFAULT_CONFIG["gpu_id"] and slen == DEFAULT_CONFIG["seq_len"]) else ""}" '
        f'data-engine="{_esc(eid)}" data-gpu="{_esc(gid)}" data-prec="{_esc(prec)}" '
        f'data-seq="{slen}" data-hdim="{hdim}" data-heads="{nheads}" '
        f'data-gqa="{gqa}" data-bsz="{bsz}">{_esc(lbl)}</button>'
        for eid, gid, prec, slen, hdim, nheads, gqa, bsz, lbl in preset_defs
    )

    engine_options = "".join(
        f'<option value="{_esc(eid)}"{" selected" if eid == DEFAULT_CONFIG["engine_id"] else ""}>{_esc(ENGINE_CATALOG[eid]["name"])}</option>'
        for eid in ENGINE_ORDER
    )
    gpu_options = "".join(
        f'<option value="{_esc(gid)}"{" selected" if gid == DEFAULT_CONFIG["gpu_id"] else ""}>{_esc(GPU_CATALOG[gid]["name"])}</option>'
        for gid in GPU_ORDER
    )
    prec_options = "".join(
        f'<option value="{_esc(pid)}"{" selected" if pid == DEFAULT_CONFIG["precision"] else ""}>{_esc(PRECISION_CATALOG[pid]["name"])}</option>'
        for pid in PRECISION_ORDER
    )
    hdim_options = "".join(
        f'<option value="{d}"{" selected" if d == DEFAULT_CONFIG["head_dim"] else ""}>{d}</option>'
        for d in (64, 128, 256)
    )
    gqa_options = "".join(
        f'<option value="{g}"{" selected" if g == DEFAULT_CONFIG["gqa_ratio"] else ""}>GQA {g}:1 {"(MHA)" if g == 1 else ""}</option>'
        for g in (1, 4, 8)
    )
    bsz_options = "".join(
        f'<option value="{b}"{" selected" if b == DEFAULT_CONFIG["block_size_tokens"] else ""}>{b} tokens / block</option>'
        for b in (16, 32, 64)
    )

    bench_rows = "".join(
        f"<tr>"
        f"<td><strong>{_esc(b['engine_name'])}</strong></td>"
        f"<td>{_esc(b['gpu_name'])}</td>"
        f"<td><code>{_esc(b['precision'])}</code></td>"
        f"<td>{_fmt_seq(int(b['seq_len']))}</td>"
        f"<td><strong>{b['hbm_bytes_gb']:.2f} GB</strong></td>"
        f"<td>{b['arithmetic_intensity']:.0f}</td>"
        f"<td><strong>{b['achieved_tflops']:.0f} TF</strong> ({b['mfu_pct']:.1f}%)</td>"
        f"<td>{b['latency_ms']:.2f} ms</td>"
        f"<td>{b['active_kv_waste_pct']:.2f}%</td>"
        f"<td>{b['peak_activation_hbm_gb']:.2f} GB</td>"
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

    initial_hbm_svg = _render_hbm_seq_svg(default_sim)
    initial_tflops_svg = _render_tflops_mfu_svg(default_sim)
    cio = default_sim["compute_io"]
    ml = default_sim["memory_layout"]
    verd = default_sim["verdict"]
    banner_cls = "kf-banner kf-banner--ok" if verd["pass_all"] else "kf-banner kf-banner--warn"

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .kf-wrap, .kf-wrap * { box-sizing:border-box; }
    .kf-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .kf-presets { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
    .kf-btn { display:inline-block; padding:9px 13px; border-radius:var(--radius-mark); font:600 12px/1.15 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .kf-btn:hover { border-color:var(--rust); }
    .kf-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .kf-btn--primary:hover { opacity:0.92; }
    .kf-workbench { display:grid; grid-template-columns:minmax(0,0.95fr) minmax(0,1.25fr); gap:16px; align-items:start; }
    .kf-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .kf-panel h3 { margin:0 0 10px; font:600 15px/1.3 var(--font-display); color:var(--ink); }
    .kf-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .kf-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .kf-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .kf-label strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .kf-select { width:100%; max-width:100%; padding:7px 9px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); font:500 13px/1.25 var(--font-body); }
    .kf-range { width:100%; max-width:100%; accent-color:var(--rust); cursor:pointer; }
    .kf-banner { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--line); font-size:14px; line-height:1.45; color:var(--ink); margin-bottom:12px; }
    .kf-banner--ok { border-left:4px solid var(--rust); background:var(--peach-soft); }
    .kf-banner--warn { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .kf-metrics { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .kf-metric { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .kf-metric__k { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .kf-metric__v { font:700 15.5px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:3px; overflow-wrap:anywhere; }
    .kf-metric__sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .kf-charts { display:grid; grid-template-columns:1fr; gap:14px; margin-top:14px; }
    .kf-chart-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px; min-width:0; }
    .kf-chart-card h3 { margin:0 0 8px; font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .kf-ladder { display:grid; grid-template-columns:1fr; gap:8px; margin-top:10px; }
    .kf-rung { background:var(--paper); border:1px solid var(--line); border-left:3px solid var(--rust); border-radius:var(--radius-mark); padding:9px 12px; font-size:14px; line-height:1.45; }
    .kf-rung strong { color:var(--ink); }
    .kf-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:8px 0 0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    @media (max-width:860px) {
      .kf-workbench { grid-template-columns:1fr; }
    }
    @media (max-width:640px) {
      .kf-controls, .kf-metrics { grid-template-columns:1fr; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">GPU Systems &amp; Attention Memory Hierarchy</span>
            <span class="ev-pill">5 Engines &middot; 4 GPUs &middot; BF16 &amp; FP8 E4M3</span>
          </div>
          <h1>GPU Kernel Fusion, FlashAttention-3 &amp; PagedAttention Memory-Layout Lab</h1>
          <p class="sd-hero__ans">Compare Naive HBM-Materialized SDPA, FlashAttention-2 SRAM Tiling, FlashAttention-3 Async TMA + FP8, vLLM PagedAttention, and 8x Ring Attention across H100, H200, B200, and L40S GPUs. Inspect the O(N^2) HBM bandwidth wall, arithmetic intensity, Tensor Core MFU, GQA memory scaling, and paged KV-cache fragmentation.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#kernel-fusion-lab">Launch Simulator</a>
            <a class="sd-btn" href="roofline.html">Serving Roofline</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>5 Engines</strong><span>Naive to FA3 &amp; Ring</span></div>
          <div class="sd-stat"><strong id="kf-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{inv_passed}/{inv_total} Pass</strong><span>CI Physics Invariants</span></div>
          <div class="sd-stat"><strong><code>{_esc(receipt_sig[:10])}</code></strong><span>Receipt SHA-256</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap kf-wrap" id="kernel-fusion-lab">
      <section class="sd-sec">
        <div class="sd-card" style="border-left:4px solid var(--rust);">
          <div class="ev-pills"><span class="ev-pill ev-pill--rust">Everyday Mental Model</span></div>
          <h3>A Chef Working at a Tiny Counter Instead of Walking to the Warehouse Every Second</h3>
          <p>A GPU has two places to store numbers: a massive warehouse across the street (HBM, 80&ndash;192 GB, 3&ndash;8 TB/s) and a tiny kitchen counter right next to the stove (on-chip SRAM, ~228 KB per SM, &gt;30 TB/s). Naive attention multiplies every query by every key, hauls the giant <em>N &times; N</em> score sheet back to the HBM warehouse, fetches it again for softmax, hauls it back, and fetches it a third time to multiply by values. At 16,384 tokens, that round trip moves over 137 GB per layer while the Tensor Cores sit almost idle. FlashAttention fuses the entire recipe on the SRAM counter in small tiles using online softmax, never writing the <em>N &times; N</em> sheet to HBM. PagedAttention solves the other half of memory waste: instead of reserving one giant empty banquet table per diner (wasting ~65% of seats), it assigns fixed 16&ndash;64 token tables on demand, cutting waste below 4%.</p>
          <p class="sd-strip" style="margin-top:6px;"><strong>Plain Rule:</strong> Memory bandwidth is 100x scarcer than Tensor Core math. Fuse intermediate matrices inside on-chip SRAM to stay compute-bound, and page KV-cache blocks to eliminate reservation waste.</p>
        </div>

        <div class="sd-card" style="margin-top:14px;">
          <div class="ev-pills"><span class="ev-pill">5-Rung Why-Ladder</span></div>
          <h3>From O(N^2) Memory Walls to Warp-Specialized Async Hardware Pipelines</h3>
          <div class="kf-ladder">
            <div class="kf-rung"><strong>Rung 1 &mdash; Why does naive attention crawl and crash with OOM at 32k context?</strong> Writing and reading the materialized <code>N &times; N</code> score and probability tensors moves <code>4 &middot; H &middot; N^2 &middot; 2</code> bytes through HBM and peaks above 270 GB on a single 80 GB H100.</div>
            <div class="kf-rung"><strong>Rung 2 &mdash; Why does FlashAttention-2 cut HBM traffic by over 100x without approximation?</strong> Online softmax tracks running tile maxima and normalization sums inside fast on-chip SRAM, so HBM only streams <code>Q, K, V, O</code> in <code>O(N)</code> bytes.</div>
            <div class="kf-rung"><strong>Rung 3 &mdash; Why does FlashAttention-3 in FP8 beat FlashAttention-2 BF16 by ~2x on H100 and B200?</strong> Hopper and Blackwell hardware support asynchronous Tensor Memory Accelerator (TMA) loads and warp-group matrix multiply (WGMMA), overlapping softmax math with FP8 GEMM cycles that double peak Tensor Core throughput.</div>
            <div class="kf-rung"><strong>Rung 4 &mdash; Why do PagedAttention and GQA matter even after kernel fusion?</strong> Contiguous KV pre-allocation wastes ~64.5% of GPU memory in reserved slack, while PagedAttention limits waste to half of one 16&ndash;64 token block (&lt;4%); Grouped-Query Attention (8:1) shrinks active KV memory another 8x.</div>
            <div class="kf-rung"><strong>Rung 5 &mdash; Why add Ring Attention at 128k&ndash;256k tokens?</strong> Even with <code>O(N)</code> activation memory, multi-layer KV-caches and activations outgrow one GPU's HBM; sharding the sequence across an 8-GPU NVLink ring overlaps peer KV transfers with tiled compute.</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Interactive Attention Kernel &amp; Memory-Layout Workbench</h2>
        <p class="sd-lead" id="kf-mode-note">Detecting runtime mode...</p>

        <div class="kf-presets" role="group" aria-label="Kernel fusion presets">
          {preset_buttons}
        </div>

        <div class="kf-workbench">
          <div class="kf-panel">
            <h3>Engine, GPU, Precision &amp; Shape Controls</h3>
            <div class="kf-controls">
              <label class="kf-field">
                <span class="kf-label">Execution Engine</span>
                <select id="kf-engine" class="kf-select">{engine_options}</select>
              </label>
              <label class="kf-field">
                <span class="kf-label">Target GPU</span>
                <select id="kf-gpu" class="kf-select">{gpu_options}</select>
              </label>
              <label class="kf-field">
                <span class="kf-label">Precision Mode</span>
                <select id="kf-prec" class="kf-select">{prec_options}</select>
              </label>
              <label class="kf-field">
                <span class="kf-label">Head Dimension</span>
                <select id="kf-hdim" class="kf-select">{hdim_options}</select>
              </label>
              <label class="kf-field">
                <span class="kf-label">GQA Ratio</span>
                <select id="kf-gqa" class="kf-select">{gqa_options}</select>
              </label>
              <label class="kf-field">
                <span class="kf-label">Paged Block Size</span>
                <select id="kf-bsz" class="kf-select">{bsz_options}</select>
              </label>
              <label class="kf-field">
                <span class="kf-label">Sequence Length N <strong id="kf-seq-val">{DEFAULT_CONFIG['seq_len']:,}</strong></span>
                <input id="kf-seq" class="kf-range" type="range" min="1024" max="262144" step="1024" value="{DEFAULT_CONFIG['seq_len']}"/>
              </label>
              <label class="kf-field">
                <span class="kf-label">Query Heads <strong id="kf-heads-val">{DEFAULT_CONFIG['num_heads']}</strong></span>
                <input id="kf-heads" class="kf-range" type="range" min="16" max="128" step="8" value="{DEFAULT_CONFIG['num_heads']}"/>
              </label>
            </div>
          </div>

          <div class="kf-panel">
            <h3>Live HBM IO, Roofline MFU &amp; Memory Verdict</h3>
            <div id="kf-banner" class="{banner_cls}">
              <strong>{_esc(verd['label'])}</strong> &mdash;
              {_esc(default_sim['engine']['name'])} on {_esc(default_sim['gpu']['short_label'])} ({_esc(default_sim['precision_spec']['short_label'])}) moves
              {cio['hbm_bytes_gb']:.2f} GB/layer and achieves {cio['achieved_tflops']:.0f} TFLOPS ({cio['mfu_pct']:.1f}% MFU, {_esc(cio['regime'])}).
            </div>

            <div class="kf-metrics">
              <div class="kf-metric">
                <div class="kf-metric__k">HBM IO / Layer</div>
                <div class="kf-metric__v" id="kf-m-hbm">{cio['hbm_bytes_gb']:.2f} GB</div>
                <div class="kf-metric__sub" id="kf-m-hbm-sub">Attn Matrix IO {cio['attn_matrix_io_gb']:.2f} GB</div>
              </div>
              <div class="kf-metric">
                <div class="kf-metric__k">Achieved TFLOPS &amp; MFU</div>
                <div class="kf-metric__v" id="kf-m-tflops">{cio['achieved_tflops']:.0f} TF</div>
                <div class="kf-metric__sub" id="kf-m-tflops-sub">{cio['mfu_pct']:.1f}% MFU of {cio['peak_tflops']:.0f} TF peak</div>
              </div>
              <div class="kf-metric">
                <div class="kf-metric__k">Layer Latency</div>
                <div class="kf-metric__v" id="kf-m-lat">{cio['latency_ms']:.2f} ms</div>
                <div class="kf-metric__sub" id="kf-m-lat-sub">Mem {cio['t_mem_ms']:.2f} ms &middot; Comp {cio['t_comp_ms']:.2f} ms</div>
              </div>
              <div class="kf-metric">
                <div class="kf-metric__k">Arithmetic Intensity</div>
                <div class="kf-metric__v" id="kf-m-ai">{cio['arithmetic_intensity']:.0f} F/B</div>
                <div class="kf-metric__sub" id="kf-m-ai-sub">Regime: {_esc(cio['regime'])}</div>
              </div>
              <div class="kf-metric">
                <div class="kf-metric__k">KV Fragmentation Waste</div>
                <div class="kf-metric__v" id="kf-m-waste">{ml['active_kv_waste_pct']:.2f}%</div>
                <div class="kf-metric__sub" id="kf-m-waste-sub">Paged {ml['paged_waste_pct']:.2f}% vs Contig {ml['contiguous_waste_pct']:.1f}%</div>
              </div>
              <div class="kf-metric">
                <div class="kf-metric__k">Peak HBM / GPU</div>
                <div class="kf-metric__v" id="kf-m-peak">{ml['total_hbm_gb']:.1f} / {ml['gpu_hbm_gb']:.0f} GB</div>
                <div class="kf-metric__sub" id="kf-m-peak-sub">Act {ml['peak_activation_hbm_gb']:.2f} GB &middot; GQA {ml['gqa_kv_reduction_x']:.1f}x KV cut</div>
              </div>
            </div>
          </div>
        </div>

        <div class="kf-charts">
          <div class="kf-chart-card">
            <h3>HBM Bytes Moved vs. Sequence Length (4k&ndash;256k): O(N^2) Wall vs. O(N) SRAM Tiling</h3>
            <div id="kf-hbm-host">{initial_hbm_svg}</div>
          </div>
          <div class="kf-chart-card">
            <h3>Achieved TFLOPS &amp; Tensor Core MFU (%) Across Attention Engines</h3>
            <div id="kf-tflops-host">{initial_tflops_svg}</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Reference Kernel Fusion Benchmark Matrix</h2>
        <p class="sd-lead">Verified GPU profiles comparing Naive HBM-materialized SDPA, FlashAttention-2, FlashAttention-3 FP8, PagedAttention, and 8x Ring Attention up to 256k context.</p>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>Engine</th>
                <th>GPU</th>
                <th>Precision</th>
                <th>Seq Len</th>
                <th>HBM IO</th>
                <th>AI (F/B)</th>
                <th>TFLOPS (MFU)</th>
                <th>Latency</th>
                <th>KV Waste</th>
                <th>Peak Act</th>
                <th>Verdict</th>
              </tr>
            </thead>
            <tbody>{bench_rows}</tbody>
          </table>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Signed CI Verification Receipt</h2>
        <p class="sd-lead">Canonical timestamp-free SHA-256 receipt verifying {inv_passed}/{inv_total} deterministic GPU kernel fusion invariants: <code>{_esc(receipt_sig)}</code></p>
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
        <pre class="kf-pre">PYTHONPATH=src python3 -m ai_jobs.kernel_fusion_lab --write
PYTHONPATH=src python3 -m ai_jobs.kernel_fusion_lab --verify</pre>
      </section>
    </main>

    <script>
    (function() {{
      const PAYLOAD = {payload_json_safe};
      const ENGINE_CATALOG = PAYLOAD.engines;
      const GPU_CATALOG = PAYLOAD.gpus;
      const PRECISION_CATALOG = PAYLOAD.precisions;
      const ENGINE_ORDER = PAYLOAD.engine_order;
      const GPU_ORDER = PAYLOAD.gpu_order;
      const DEFAULT_CONFIG = PAYLOAD.default_config;

      const REF_MODEL_LAYERS = 64;
      const CONTIGUOUS_KV_WASTE_PCT = 64.5;
      const CUDA_RUNTIME_OVERHEAD_GB = 2.0;

      let liveMode = false;

      function round2(v) {{
        return Math.round(Number(v) * 100) / 100;
      }}

      function round4(v) {{
        return Math.round(Number(v) * 10000) / 10000;
      }}

      function evaluateSingleStatic(engine, gpu, prec, seqLen, headDim, numHeads, gqaRatio, blockSizeTokens) {{
        const n = Number(seqLen);
        const hQ = Number(numHeads);
        const hKv = Math.max(1, Math.floor(numHeads / gqaRatio));
        const d = Number(headDim);
        const b = Number(prec.bytes_per_elem);
        const ringDegree = Number(engine.ring_degree);

        const totalFlops = 2.0 * hQ * n * n * d;
        const flopsPerGpu = totalFlops / ringDegree;

        const qOBytes = 2.0 * hQ * (n / ringDegree) * d * b * Number(engine.q_io_mult);
        const kvBytes = 2.0 * hKv * n * d * b * Number(engine.kv_io_mult);
        const lseBytes = 4.0 * hQ * (n / ringDegree);

        let attnMatrixIoBytes = 0.0;
        let hbmBytesPerGpu = 0.0;
        if (engine.materializes_attn_matrix) {{
          attnMatrixIoBytes = 4.0 * hQ * n * n * 2.0;
          hbmBytesPerGpu = qOBytes + kvBytes + attnMatrixIoBytes;
        }} else {{
          hbmBytesPerGpu = qOBytes + kvBytes + lseBytes;
        }}

        const hbmBytesGb = hbmBytesPerGpu / 1e9;
        const arithmeticIntensity = flopsPerGpu / Math.max(hbmBytesPerGpu, 1.0);

        const isFp8 = prec.id === "fp8_e4m3";
        const peakTflops = Number(isFp8 ? gpu.peak_tflops_fp8 : gpu.peak_tflops_bf16);

        let computeEff = 0.0;
        if (engine.uses_tma_async && !gpu.supports_tma_wgmma) {{
          computeEff = Number(isFp8 ? engine.fallback_fp8_eff : engine.fallback_bf16_eff);
        }} else {{
          computeEff = Number(isFp8 ? engine.fp8_compute_eff : engine.bf16_compute_eff);
        }}

        if (engine.uses_paged_kv) {{
          if (blockSizeTokens === 16) computeEff *= 0.95;
          else if (blockSizeTokens === 64) computeEff *= 1.03;
        }}

        if (headDim === 64) computeEff *= 0.94;
        else if (headDim === 256) computeEff *= 0.96;

        const effectiveComputeTflops = peakTflops * computeEff;
        const tMemMs = (hbmBytesPerGpu / (Number(gpu.hbm_bw_gb_s) * 1e9)) * 1000.0;
        const tCompMs = (flopsPerGpu / (effectiveComputeTflops * 1e12)) * 1000.0;

        let tCommMs = 0.0;
        let tComputeCommMs = tCompMs;
        if (ringDegree > 1) {{
          const kvRingBytes = 2.0 * hKv * n * d * b * (1.0 - 1.0 / ringDegree);
          tCommMs = (kvRingBytes / (Number(gpu.nvlink_bw_gb_s) * 1e9)) * 1000.0;
          tComputeCommMs = Math.max(tCompMs, tCommMs) + 0.08 * Math.min(tCompMs, tCommMs);
        }}

        const latencyMs =
          Math.max(tMemMs, tComputeCommMs) +
          0.12 * Math.min(tMemMs, tComputeCommMs) +
          Number(engine.kernel_launch_ms);
        const achievedTflops = (flopsPerGpu / (latencyMs / 1000.0)) / 1e12;
        const mfuPct = Math.min(100.0, (achievedTflops / peakTflops) * 100.0);

        let regime = "compute_bound";
        if (tMemMs >= tComputeCommMs) regime = "memory_bound";
        else if (tCommMs > tCompMs) regime = "comm_bound";

        const kvActiveModelGb = (REF_MODEL_LAYERS * 2.0 * hKv * n * d * b) / 1e9;
        const kvMhaRefGb = (REF_MODEL_LAYERS * 2.0 * hQ * n * d * b) / 1e9;
        const gqaKvReductionX = kvMhaRefGb / Math.max(kvActiveModelGb, 1e-9);

        const pagedWastePct = ((0.5 * Number(blockSizeTokens)) / (n + 0.5 * Number(blockSizeTokens))) * 100.0 + 0.15;
        const contiguousWastePct = CONTIGUOUS_KV_WASTE_PCT;
        const activeKvWastePct = engine.uses_paged_kv ? pagedWastePct : contiguousWastePct;

        const kvAllocatedPerGpuGb = (kvActiveModelGb / (1.0 - activeKvWastePct / 100.0)) / ringDegree;

        let peakActivationHbmGb = 0.0;
        if (engine.materializes_attn_matrix) {{
          peakActivationHbmGb = ((2.0 * hQ * n * n * 2.0) + ((2.0 * hQ + 2.0 * hKv) * n * d * b)) / 1e9;
        }} else if (ringDegree > 1) {{
          const nShard = n / ringDegree;
          peakActivationHbmGb = ((2.0 * hQ * nShard * d * b) + (4.0 * hKv * nShard * d * b) + (4.0 * hQ * nShard)) / 1e9;
        }} else {{
          peakActivationHbmGb = (((2.0 * hQ + 2.0 * hKv) * n * d * b) + (4.0 * hQ * n)) / 1e9;
        }}

        const totalHbmGb = peakActivationHbmGb + kvAllocatedPerGpuGb + CUDA_RUNTIME_OVERHEAD_GB;
        const gpuHbmGb = Number(gpu.hbm_gb);
        const hbmUtilizationPct = (totalHbmGb / gpuHbmGb) * 100.0;
        const oom = totalHbmGb > gpuHbmGb;

        let verdictCode = "PASS";
        let verdictLabel = "PASS \u2014 Fused, HBM-Safe & High Tensor Core Utilization";
        let passAll = true;
        if (oom) {{
          verdictCode = "FAIL_HBM_OOM";
          verdictLabel = "FAIL \u2014 HBM Capacity Exceeded (Switch to FlashAttention / Ring Attention or Reduce Seq Len)";
          passAll = false;
        }} else if (engine.materializes_attn_matrix && seqLen >= 8192) {{
          verdictCode = "WARN_QUADRATIC_HBM_WALL";
          verdictLabel = "WARN \u2014 Quadratic O(N^2) HBM Bottleneck (Fuse with FlashAttention)";
          passAll = true;
        }} else if (engine.uses_tma_async && !gpu.supports_tma_wgmma) {{
          verdictCode = "WARN_NO_TMA_FALLBACK";
          verdictLabel = "WARN \u2014 GPU Lacks Hopper/Blackwell TMA Async Pipeline (Fallback Efficiency)";
          passAll = true;
        }}

        return {{
          engine_id: engine.id,
          engine_name: engine.name,
          engine_short: engine.short_label,
          gpu_id: gpu.id,
          gpu_short: gpu.short_label,
          precision: prec.id,
          precision_short: prec.short_label,
          ring_degree: ringDegree,
          num_kv_heads: hKv,
          hbm_bytes_gb: round4(hbmBytesGb),
          attn_matrix_io_gb: round4(attnMatrixIoBytes / 1e9),
          arithmetic_intensity: round2(arithmeticIntensity),
          peak_tflops: round2(peakTflops),
          achieved_tflops: round2(achievedTflops),
          mfu_pct: round2(mfuPct),
          latency_ms: round4(latencyMs),
          t_mem_ms: round4(tMemMs),
          t_comp_ms: round4(tCompMs),
          t_comm_ms: round4(tCommMs),
          regime: regime,
          kv_active_model_gb: round4(kvActiveModelGb),
          kv_allocated_per_gpu_gb: round4(kvAllocatedPerGpuGb),
          gqa_kv_reduction_x: round2(gqaKvReductionX),
          paged_waste_pct: round2(pagedWastePct),
          contiguous_waste_pct: round2(contiguousWastePct),
          active_kv_waste_pct: round2(activeKvWastePct),
          peak_activation_hbm_gb: round4(peakActivationHbmGb),
          total_hbm_gb: round2(totalHbmGb),
          gpu_hbm_gb: round2(gpuHbmGb),
          hbm_utilization_pct: round2(hbmUtilizationPct),
          oom: oom,
          verdict_code: verdictCode,
          verdict_label: verdictLabel,
          pass_all: passAll,
        }};
      }}

      function simulateKernelFusionStatic(rawCfg) {{
        const cfg = Object.assign({{}}, DEFAULT_CONFIG, rawCfg || {{}});
        const engine = ENGINE_CATALOG[cfg.engine_id] || ENGINE_CATALOG[DEFAULT_CONFIG.engine_id];
        const gpu = GPU_CATALOG[cfg.gpu_id] || GPU_CATALOG[DEFAULT_CONFIG.gpu_id];
        const prec = PRECISION_CATALOG[cfg.precision] || PRECISION_CATALOG[DEFAULT_CONFIG.precision];
        const seqLen = Number(cfg.seq_len);
        const headDim = Number(cfg.head_dim);
        const numHeads = Number(cfg.num_heads);
        const gqaRatio = Number(cfg.gqa_ratio);
        const blockSizeTokens = Number(cfg.block_size_tokens);

        const primary = evaluateSingleStatic(engine, gpu, prec, seqLen, headDim, numHeads, gqaRatio, blockSizeTokens);
        const engineComparison = ENGINE_ORDER.map((eid) =>
          evaluateSingleStatic(ENGINE_CATALOG[eid], gpu, prec, seqLen, headDim, numHeads, gqaRatio, blockSizeTokens)
        );
        const gpuComparison = GPU_ORDER.map((gid) =>
          evaluateSingleStatic(engine, GPU_CATALOG[gid], prec, seqLen, headDim, numHeads, gqaRatio, blockSizeTokens)
        );

        const seqGrid = [4096, 8192, 16384, 32768, 65536, 131072, 262144];
        const seqCurves = {{}};
        ENGINE_ORDER.forEach((eid) => {{
          seqCurves[eid] = seqGrid.map((sLen) => {{
            const pt = evaluateSingleStatic(ENGINE_CATALOG[eid], gpu, prec, sLen, headDim, numHeads, gqaRatio, blockSizeTokens);
            return {{ seq_len: sLen, hbm_bytes_gb: pt.hbm_bytes_gb, latency_ms: pt.latency_ms, achieved_tflops: pt.achieved_tflops }};
          }});
        }});

        return {{
          config: cfg,
          engine: engine,
          gpu: gpu,
          precision_spec: prec,
          compute_io: {{
            hbm_bytes_gb: primary.hbm_bytes_gb,
            attn_matrix_io_gb: primary.attn_matrix_io_gb,
            arithmetic_intensity: primary.arithmetic_intensity,
            peak_tflops: primary.peak_tflops,
            achieved_tflops: primary.achieved_tflops,
            mfu_pct: primary.mfu_pct,
            latency_ms: primary.latency_ms,
            t_mem_ms: primary.t_mem_ms,
            t_comp_ms: primary.t_comp_ms,
            t_comm_ms: primary.t_comm_ms,
            regime: primary.regime,
            ring_degree: primary.ring_degree,
          }},
          memory_layout: {{
            num_kv_heads: primary.num_kv_heads,
            kv_active_model_gb: primary.kv_active_model_gb,
            kv_allocated_per_gpu_gb: primary.kv_allocated_per_gpu_gb,
            gqa_kv_reduction_x: primary.gqa_kv_reduction_x,
            paged_waste_pct: primary.paged_waste_pct,
            contiguous_waste_pct: primary.contiguous_waste_pct,
            active_kv_waste_pct: primary.active_kv_waste_pct,
            peak_activation_hbm_gb: primary.peak_activation_hbm_gb,
            total_hbm_gb: primary.total_hbm_gb,
            gpu_hbm_gb: primary.gpu_hbm_gb,
            hbm_utilization_pct: primary.hbm_utilization_pct,
            oom: primary.oom,
          }},
          verdict: {{
            code: primary.verdict_code,
            label: primary.verdict_label,
            pass_all: primary.pass_all,
          }},
          engine_comparison: engineComparison,
          gpu_comparison: gpuComparison,
          seq_curves: seqCurves,
          mode: "static_browser_simulator",
        }};
      }}

      function escHtml(s) {{
        return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
      }}

      function fmtSeq(s) {{
        return (s >= 1024 && s % 1024 === 0) ? `${{s / 1024}}k` : Number(s).toLocaleString();
      }}

      function renderHbmSeqSvg(sim) {{
        const w = 720, h = 290;
        const padL = 68, padR = 148, padT = 38, padB = 48;
        const plotW = w - padL - padR;
        const plotH = h - padT - padB;
        const curves = sim.seq_curves;
        const activeEid = sim.engine.id;
        const curSeq = Number(sim.config.seq_len);
        const curGb = Number(sim.compute_io.hbm_bytes_gb);

        const minLogX = Math.log2(4096.0), maxLogX = Math.log2(262144.0);
        const minLogY = -2.0, maxLogY = 5.0;
        const sx = (sv) => padL + ((Math.log2(Math.max(4096.0, Math.min(262144.0, sv))) - minLogX) / (maxLogX - minLogX)) * plotW;
        const sy = (gb) => {{
          const lv = Math.max(minLogY, Math.min(maxLogY, Math.log10(Math.max(gb, 0.01))));
          return padT + plotH - ((lv - minLogY) / (maxLogY - minLogY)) * plotH;
        }};

        const strokeMap = {{
          naive_sdpa_hbm: ["var(--hold)", "5 3", 2.2],
          flash_attention_2_tiled: ["var(--mark-2)", "", 2.0],
          flash_attention_3_fp8_async: ["var(--mark-1)", "", 2.2],
          paged_attention_vllm: ["var(--mark-3)", "6 3", 2.0],
          ring_attention_seq_parallel: ["var(--rust-dark)", "2 2", 2.0],
        }};

        const out = [
          `<svg class="sd-svg" id="kf-svg-hbm" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="HBM bytes transferred per attention layer versus sequence length from 4k to 256k across 5 engines">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`
        ];

        [[0.01, "0.01 GB"], [0.1, "0.1 GB"], [1.0, "1 GB"], [10.0, "10 GB"], [100.0, "100 GB"], [1000.0, "1k GB"], [10000.0, "10k GB"], [100000.0, "100k GB"]].forEach(([yv, ylbl]) => {{
          const yy = sy(yv);
          out.push(`<line x1="${{padL}}" y1="${{yy.toFixed(1)}}" x2="${{padL + plotW}}" y2="${{yy.toFixed(1)}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{padL - 8}}" y="${{(yy + 3.5).toFixed(1)}}" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="10">${{ylbl}}</text>`);
        }});

        [4096, 8192, 16384, 32768, 65536, 131072, 262144].forEach((st) => {{
          const xx = sx(st);
          out.push(`<line x1="${{xx.toFixed(1)}}" y1="${{padT}}" x2="${{xx.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{xx.toFixed(1)}}" y="${{padT + plotH + 16}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{fmtSeq(st)}}</text>`);
        }});

        out.push(`<line x1="${{padL}}" y1="${{padT}}" x2="${{padL}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        out.push(`<line x1="${{padL}}" y1="${{padT + plotH}}" x2="${{padL + plotW}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);

        ENGINE_ORDER.forEach((eid, idx) => {{
          const pts = curves[eid];
          const isActive = eid === activeEid;
          const [baseStroke, dash, baseW] = strokeMap[eid];
          const stroke = isActive ? "var(--rust)" : baseStroke;
          const sw = isActive ? 3.0 : baseW;
          const dashAttr = (dash && !isActive) ? ` stroke-dasharray="${{dash}}"` : "";
          const polyPts = pts.map((p) => `${{sx(Number(p.seq_len)).toFixed(1)}},${{sy(Number(p.hbm_bytes_gb)).toFixed(1)}}`).join(" ");
          out.push(`<polyline fill="none" stroke="${{stroke}}" stroke-width="${{sw.toFixed(1)}}"${{dashAttr}} points="${{polyPts}}"/>`);
          const ly = padT + 16 + idx * 28;
          const lx = padL + plotW + 14;
          out.push(`<line x1="${{lx}}" y1="${{ly}}" x2="${{lx + 18}}" y2="${{ly}}" stroke="${{stroke}}" stroke-width="${{sw.toFixed(1)}}"${{dashAttr}}/>`);
          out.push(`<text x="${{lx + 24}}" y="${{ly + 4}}" fill="${{isActive ? "var(--rust)" : "var(--ink)"}}" font-family="var(--font-label)" font-size="10.5" font-weight="${{isActive ? "700" : "500"}}">${{escHtml(ENGINE_CATALOG[eid].short_label)}}</text>`);
        }});

        const cx = sx(curSeq);
        const cy = sy(curGb);
        out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="10" fill="none" stroke="var(--rust)" stroke-width="2" stroke-dasharray="3 2"/>`);
        out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="5.5" fill="var(--rust)" stroke="var(--paper)" stroke-width="1.5"/>`);
        const lblAnchor = cx > padL + plotW - 115 ? "end" : "start";
        const lblDx = lblAnchor === "end" ? -12 : 12;
        const lblY = Math.max(padT + 14, cy - 10);
        out.push(`<text x="${{(cx + lblDx).toFixed(1)}}" y="${{lblY.toFixed(1)}}" text-anchor="${{lblAnchor}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="700">${{curGb.toFixed(2)}} GB @ ${{fmtSeq(curSeq)}}</text>`);

        out.push(`<text x="${{(padL + plotW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Sequence Length N (Log2 Scale: O(N^2) Naive Wall vs. O(N) SRAM Tiling)</text>`);
        out.push(`<text x="15" y="${{(padT + plotH / 2).toFixed(1)}}" text-anchor="middle" transform="rotate(-90 15 ${{(padT + plotH / 2).toFixed(1)}})" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">HBM Bytes Moved / Layer (GB, Log10)</text>`);
        out.push(`<text x="${{padL}}" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">${{escHtml(sim.gpu.short_label)}} \u00b7 ${{escHtml(sim.precision_spec.short_label)}} \u00b7 H=${{sim.config.num_heads}} (GQA ${{sim.config.gqa_ratio}}:1)</text>`);
        out.push("</svg>");
        return out.join("");
      }}

      function renderTflopsMfuSvg(sim) {{
        const w = 720, h = 260;
        const panelGap = 26;
        const leftX0 = 104, leftW = 210;
        const rightX0 = leftX0 + leftW + panelGap + 74, rightW = 195;
        const padT = 44, padB = 34;
        const plotH = h - padT - padB;
        const rows = sim.engine_comparison;
        const activeEid = sim.engine.id;
        const peakTf = Number(sim.compute_io.peak_tflops);
        const maxTf = Math.max(peakTf * 0.25, ...rows.map((r) => Number(r.achieved_tflops) * 1.18));

        const out = [
          `<svg class="sd-svg" id="kf-svg-tflops" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="Achieved TFLOPS and Model FLOPs Utilization percentage across 5 attention engines">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`,
          `<text x="${{leftX0}}" y="24" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="700">Achieved TFLOPS / GPU (Peak ${{peakTf.toFixed(0)}})</text>`,
          `<text x="${{rightX0}}" y="24" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="700">Tensor Core MFU (%)</text>`
        ];

        const rowH = plotH / Math.max(1, rows.length);
        const barH = Math.min(22.0, rowH * 0.58);
        out.push(`<line x1="${{leftX0}}" y1="${{padT}}" x2="${{leftX0}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        rows.forEach((r, idx) => {{
          const cy = padT + idx * rowH + rowH / 2.0;
          const y0 = cy - barH / 2.0;
          const tf = Number(r.achieved_tflops);
          const isActive = r.engine_id === activeEid;
          const bw = (tf / maxTf) * leftW;
          const fill = isActive ? "var(--rust)" : (r.engine_id === "naive_sdpa_hbm" ? "var(--hold)" : "var(--mark-2)");
          out.push(`<text x="${{leftX0 - 8}}" y="${{(cy + 4).toFixed(1)}}" text-anchor="end" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="${{isActive ? "700" : "500"}}">${{escHtml(r.engine_short)}}</text>`);
          out.push(`<rect x="${{leftX0}}" y="${{y0.toFixed(1)}}" width="${{Math.max(3.0, bw).toFixed(1)}}" height="${{barH.toFixed(1)}}" rx="3" fill="${{fill}}"/>`);
          out.push(`<text x="${{(leftX0 + bw + 6).toFixed(1)}}" y="${{(cy + 4).toFixed(1)}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10" font-weight="${{isActive ? "700" : "500"}}">${{tf.toFixed(0)}} TF</text>`);
        }});

        const divX = leftX0 + leftW + panelGap + 4;
        out.push(`<line x1="${{divX}}" y1="${{padT - 10}}" x2="${{divX}}" y2="${{padT + plotH + 10}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="3 3"/>`);

        out.push(`<line x1="${{rightX0}}" y1="${{padT}}" x2="${{rightX0}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        rows.forEach((r, idx) => {{
          const cy = padT + idx * rowH + rowH / 2.0;
          const y0 = cy - barH / 2.0;
          const mfu = Number(r.mfu_pct);
          const isActive = r.engine_id === activeEid;
          const bw = (Math.min(100.0, mfu) / 100.0) * rightW;
          const fill = isActive ? "var(--rust)" : (r.engine_id === "naive_sdpa_hbm" ? "var(--hold)" : "var(--mark-1)");
          out.push(`<text x="${{rightX0 - 8}}" y="${{(cy + 4).toFixed(1)}}" text-anchor="end" fill="var(--ink)" font-family="var(--font-label)" font-size="10" font-weight="${{isActive ? "700" : "500"}}">${{Number(r.latency_ms).toFixed(2)}} ms</text>`);
          out.push(`<rect x="${{rightX0}}" y="${{y0.toFixed(1)}}" width="${{Math.max(3.0, bw).toFixed(1)}}" height="${{barH.toFixed(1)}}" rx="3" fill="${{fill}}"/>`);
          out.push(`<text x="${{(rightX0 + bw + 6).toFixed(1)}}" y="${{(cy + 4).toFixed(1)}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10" font-weight="${{isActive ? "700" : "500"}}">${{mfu.toFixed(1)}}%</text>`);
        }});

        out.push(`<text x="${{(leftX0 + leftW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">Higher TFLOPS = Better Compute Roofline</text>`);
        out.push(`<text x="${{(rightX0 + rightW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">Layer Latency (ms) &amp; MFU (% of Peak)</text>`);
        out.push("</svg>");
        return out.join("");
      }}

      function readConfig() {{
        return {{
          engine_id: document.getElementById("kf-engine").value,
          gpu_id: document.getElementById("kf-gpu").value,
          precision: document.getElementById("kf-prec").value,
          seq_len: Number(document.getElementById("kf-seq").value),
          head_dim: Number(document.getElementById("kf-hdim").value),
          num_heads: Number(document.getElementById("kf-heads").value),
          gqa_ratio: Number(document.getElementById("kf-gqa").value),
          block_size_tokens: Number(document.getElementById("kf-bsz").value),
        }};
      }}

      function syncLabels(cfg) {{
        document.getElementById("kf-seq-val").textContent = cfg.seq_len.toLocaleString();
        document.getElementById("kf-heads-val").textContent = String(cfg.num_heads);
      }}

      function applyResult(res) {{
        const cio = res.compute_io;
        const ml = res.memory_layout;
        const verd = res.verdict;

        const banner = document.getElementById("kf-banner");
        banner.className = verd.pass_all ? "kf-banner kf-banner--ok" : "kf-banner kf-banner--warn";
        banner.innerHTML =
          `<strong>${{escHtml(verd.label)}}</strong> \u2014 ` +
          `${{escHtml(res.engine.name)}} on ${{escHtml(res.gpu.short_label)}} (${{escHtml(res.precision_spec.short_label)}}) moves ` +
          `${{Number(cio.hbm_bytes_gb).toFixed(2)}} GB/layer and achieves ${{Number(cio.achieved_tflops).toFixed(0)}} TFLOPS (${{Number(cio.mfu_pct).toFixed(1)}}% MFU, ${{escHtml(cio.regime)}}).`;

        document.getElementById("kf-m-hbm").textContent = Number(cio.hbm_bytes_gb).toFixed(2) + " GB";
        document.getElementById("kf-m-hbm-sub").textContent = `Attn Matrix IO ${{Number(cio.attn_matrix_io_gb).toFixed(2)}} GB`;
        document.getElementById("kf-m-tflops").textContent = Number(cio.achieved_tflops).toFixed(0) + " TF";
        document.getElementById("kf-m-tflops-sub").textContent = `${{Number(cio.mfu_pct).toFixed(1)}}% MFU of ${{Number(cio.peak_tflops).toFixed(0)}} TF peak`;
        document.getElementById("kf-m-lat").textContent = Number(cio.latency_ms).toFixed(2) + " ms";
        document.getElementById("kf-m-lat-sub").textContent = `Mem ${{Number(cio.t_mem_ms).toFixed(2)}} ms \u00b7 Comp ${{Number(cio.t_comp_ms).toFixed(2)}} ms`;
        document.getElementById("kf-m-ai").textContent = Number(cio.arithmetic_intensity).toFixed(0) + " F/B";
        document.getElementById("kf-m-ai-sub").textContent = `Regime: ${{cio.regime}}`;
        document.getElementById("kf-m-waste").textContent = Number(ml.active_kv_waste_pct).toFixed(2) + "%";
        document.getElementById("kf-m-waste-sub").textContent = `Paged ${{Number(ml.paged_waste_pct).toFixed(2)}}% vs Contig ${{Number(ml.contiguous_waste_pct).toFixed(1)}}%`;
        document.getElementById("kf-m-peak").textContent = `${{Number(ml.total_hbm_gb).toFixed(1)}} / ${{Number(ml.gpu_hbm_gb).toFixed(0)}} GB`;
        document.getElementById("kf-m-peak-sub").textContent = `Act ${{Number(ml.peak_activation_hbm_gb).toFixed(2)}} GB \u00b7 GQA ${{Number(ml.gqa_kv_reduction_x).toFixed(1)}}x KV cut`;

        document.getElementById("kf-hbm-host").innerHTML = renderHbmSeqSvg(res);
        document.getElementById("kf-tflops-host").innerHTML = renderTflopsMfuSvg(res);
      }}

      function runSimulation() {{
        const cfg = readConfig();
        syncLabels(cfg);
        if (liveMode) {{
          fetch("/api/kernel-fusion/simulate", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(cfg),
          }})
            .then((r) => (r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status))))
            .then((data) => applyResult(data))
            .catch(() => applyResult(simulateKernelFusionStatic(cfg)));
        }} else {{
          applyResult(simulateKernelFusionStatic(cfg));
        }}
      }}

      ["kf-engine", "kf-gpu", "kf-prec", "kf-hdim", "kf-gqa", "kf-bsz", "kf-seq", "kf-heads"].forEach((id) => {{
        const el = document.getElementById(id);
        if (el) {{
          el.addEventListener("input", runSimulation);
          el.addEventListener("change", runSimulation);
        }}
      }});

      document.querySelectorAll(".kf-presets .kf-btn").forEach((btn) => {{
        btn.addEventListener("click", () => {{
          document.querySelectorAll(".kf-presets .kf-btn").forEach((b) => b.classList.remove("kf-btn--primary"));
          btn.classList.add("kf-btn--primary");
          document.getElementById("kf-engine").value = btn.dataset.engine;
          document.getElementById("kf-gpu").value = btn.dataset.gpu;
          document.getElementById("kf-prec").value = btn.dataset.prec;
          document.getElementById("kf-seq").value = btn.dataset.seq;
          document.getElementById("kf-hdim").value = btn.dataset.hdim;
          document.getElementById("kf-heads").value = btn.dataset.heads;
          document.getElementById("kf-gqa").value = btn.dataset.gqa;
          document.getElementById("kf-bsz").value = btn.dataset.bsz;
          runSimulation();
        }});
      }});

      fetch("runtime-mode.json")
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          const badge = document.getElementById("kf-mode-badge");
          const note = document.getElementById("kf-mode-note");
          if (badge) badge.textContent = liveMode ? "LIVE API" : "STATIC JS";
          if (note) {{
            note.textContent = liveMode
              ? "Connected to local Python backend (POST /api/kernel-fusion/simulate)."
              : "Running deterministic Python-parity simulator directly in your browser (zero server dependency).";
          }}
        }})
        .catch(() => {{
          liveMode = false;
          const badge = document.getElementById("kf-mode-badge");
          const note = document.getElementById("kf-mode-note");
          if (badge) badge.textContent = "STATIC JS";
          if (note) {{
            note.textContent = "Running deterministic Python-parity simulator directly in your browser (zero server dependency).";
          }}
        }});
    }})();
    </script>
    """
    return body, extra_style


def build_kernel_fusion_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the GPU Kernel Fusion Lab page using build_site.page_shell."""
    body, extra_style = _build_kernel_fusion_body_and_style(receipt=receipt)
    return page_shell(
        "GPU Kernel Fusion, FlashAttention-3 & PagedAttention Memory-Layout Lab",
        "kernel-fusion-lab",
        body,
        extra_style=extra_style,
    )


def render_kernel_fusion_page(
    nav_fn: Callable[..., str],
    footer_fn: Callable[..., str],
    *,
    receipt: dict[str, Any] | None = None,
) -> str:
    """Render the complete self-contained GPU Kernel Fusion Lab HTML page."""
    body, extra_style = _build_kernel_fusion_body_and_style(receipt=receipt)
    try:
        nav_html = nav_fn("kernel-fusion-lab")
    except TypeError:
        nav_html = nav_fn()
    footer_html = footer_fn()
    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8"/>\n'
        '  <meta name="viewport" content="width=device-width,initial-scale=1"/>\n'
        "  <title>GPU Kernel Fusion, FlashAttention-3 &amp; PagedAttention Memory-Layout Lab</title>\n"
        '  <link rel="stylesheet" href="kit/tokens.css"/>\n'
        f"  <style>{extra_style}</style>\n"
        "</head>\n"
        "<body>\n"
        f"{nav_html}\n"
        f"{body}\n"
        f"{footer_html}\n"
        "</body>\n"
        "</html>\n"
    )
