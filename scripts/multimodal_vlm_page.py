"""Interactive Multimodal Vision-Language Tokenization, Dynamic Resolution & Video-Stream Serving Lab page renderer.

Self-contained static + live-API dual-mode workbench:
  - Server-renders 2 theme-aware inline SVGs using ONLY site/kit/tokens.css
    variables (zero hardcoded hex colors, zero external CDN assets):
      (a) Visual Token Count & Prefill TTFT across 5 VLM pipelines
      (b) OCR / Fine-Detail Retention (%) vs. Visual KV-Cache Footprint (GB) Pareto
  - Includes plain-language Everyday Mental Model and 5-Rung Why-Ladder.
  - Probes runtime-mode.json first: on live workbench_server.py calls
    POST /api/multimodal-vlm/simulate; on static GitHub Pages runs an exact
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

from ai_jobs.multimodal_vlm_lab import (
    DEFAULT_CONFIG,
    GPU_CATALOG,
    GPU_ORDER,
    PIPELINE_CATALOG,
    PIPELINE_ORDER,
    WORKLOAD_CATALOG,
    WORKLOAD_ORDER,
    load_or_run_receipt,
    simulate_multimodal_vlm,
)


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def _fmt_tok(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 10_000:
        return f"{n / 1000:.1f}k"
    return f"{n:,}"


def _render_tokens_ttft_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware Visual Token Count & Prefill TTFT across 5 VLM pipelines SVG."""
    w, h = 720, 260
    panel_gap = 28
    left_x0, left_w = 114, 196
    right_x0, right_w = left_x0 + left_w + panel_gap + 76, 192
    pad_t, pad_b = 44, 34
    plot_h = h - pad_t - pad_b

    rows = sim["pipeline_comparison"]
    active_pid = sim["pipeline"]["id"]
    max_tok = max([100.0] + [float(r["compressed_visual_tokens"]) * 1.18 for r in rows])
    max_ttft = max([50.0] + [float(r["total_ttft_ms"]) * 1.18 for r in rows])

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="mv-svg-tokens-ttft" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="Compressed visual token count and total prefill TTFT across 5 VLM pipelines">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
        (
            f'<text x="{left_x0}" y="24" fill="var(--ink)" font-family="var(--font-label)" '
            f'font-size="11" font-weight="700">Compressed Visual Tokens</text>'
        ),
        (
            f'<text x="{right_x0}" y="24" fill="var(--ink)" font-family="var(--font-label)" '
            f'font-size="11" font-weight="700">Total Multimodal TTFT (ms)</text>'
        ),
    ]

    row_h = plot_h / max(1, len(rows))
    bar_h = min(22.0, row_h * 0.58)

    # Left panel: Compressed Visual Tokens
    parts.append(
        f'<line x1="{left_x0}" y1="{pad_t}" x2="{left_x0}" y2="{pad_t + plot_h}" '
        f'stroke="var(--line-strong)" stroke-width="1.5"/>'
    )
    for idx, r in enumerate(rows):
        cy = pad_t + idx * row_h + row_h / 2.0
        y0 = cy - bar_h / 2.0
        tok = int(r["compressed_visual_tokens"])
        is_active = r["pipeline_id"] == active_pid
        bw = (float(tok) / max_tok) * left_w
        fill = "var(--rust)" if is_active else ("var(--hold)" if r["oom"] else "var(--mark-2)")

        parts.append(
            f'<text x="{left_x0 - 8}" y="{cy + 4:.1f}" text-anchor="end" '
            f'fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" '
            f'font-weight="{"700" if is_active else "500"}">{_esc(r["pipeline_short"])}</text>'
        )
        parts.append(
            f'<rect x="{left_x0}" y="{y0:.1f}" width="{max(3.0, bw):.1f}" height="{bar_h:.1f}" '
            f'rx="3" fill="{fill}"/>'
        )
        parts.append(
            f'<text x="{left_x0 + bw + 6:.1f}" y="{cy + 4:.1f}" fill="var(--ink)" '
            f'font-family="var(--font-label)" font-size="10" '
            f'font-weight="{"700" if is_active else "500"}">{_fmt_tok(tok)}</text>'
        )

    # Divider
    div_x = left_x0 + left_w + panel_gap + 4
    parts.append(
        f'<line x1="{div_x}" y1="{pad_t - 10}" x2="{div_x}" y2="{pad_t + plot_h + 10}" '
        f'stroke="var(--line)" stroke-width="1" stroke-dasharray="3 3"/>'
    )

    # Right panel: Total TTFT (ms)
    parts.append(
        f'<line x1="{right_x0}" y1="{pad_t}" x2="{right_x0}" y2="{pad_t + plot_h}" '
        f'stroke="var(--line-strong)" stroke-width="1.5"/>'
    )
    for idx, r in enumerate(rows):
        cy = pad_t + idx * row_h + row_h / 2.0
        y0 = cy - bar_h / 2.0
        ttft = float(r["total_ttft_ms"])
        is_active = r["pipeline_id"] == active_pid
        bw = (ttft / max_ttft) * right_w
        fill = "var(--rust)" if is_active else ("var(--hold)" if r["oom"] else "var(--mark-1)")

        parts.append(
            f'<text x="{right_x0 - 8}" y="{cy + 4:.1f}" text-anchor="end" '
            f'fill="var(--ink)" font-family="var(--font-label)" font-size="10" '
            f'font-weight="{"700" if is_active else "500"}">{r["compression_ratio"]:.1f}x</text>'
        )
        parts.append(
            f'<rect x="{right_x0}" y="{y0:.1f}" width="{max(3.0, bw):.1f}" height="{bar_h:.1f}" '
            f'rx="3" fill="{fill}"/>'
        )
        parts.append(
            f'<text x="{right_x0 + bw + 6:.1f}" y="{cy + 4:.1f}" fill="var(--ink)" '
            f'font-family="var(--font-label)" font-size="10" '
            f'font-weight="{"700" if is_active else "500"}">{ttft:.0f} ms</text>'
        )

    parts.append(
        f'<text x="{left_x0 + left_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">'
        f'Lower Tokens = Smaller LLM Prefill &amp; KV Footprint</text>'
    )
    parts.append(
        f'<text x="{right_x0 + right_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">'
        f'Compression Ratio &amp; ViT + Prefill TTFT (ms)</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _render_pareto_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware OCR/Detail Retention (%) vs. Visual KV-Cache Footprint (GB) Pareto SVG."""
    w, h = 720, 290
    pad_l, pad_r, pad_t, pad_b = 64, 154, 38, 48
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    rows = sim["pipeline_comparison"]
    active_pid = sim["pipeline"]["id"]
    min_ocr_floor = float(sim["workload"]["min_ocr_retention_pct"])
    gpu_hbm = float(sim["gpu"]["hbm_gb"])

    min_log_x = -1.5  # ~0.03 GB
    max_log_x = 3.0   # 1000 GB

    def sx(kv_gb: float) -> float:
        lv = max(min_log_x, min(max_log_x, math.log10(max(kv_gb, 0.03))))
        return pad_l + ((lv - min_log_x) / (max_log_x - min_log_x)) * plot_w

    def sy(ocr_pct: float) -> float:
        clamped = max(0.0, min(100.0, ocr_pct))
        return pad_t + plot_h - (clamped / 100.0) * plot_h

    color_map = {
        "fixed_crop_vit_336": "var(--mark-3)",
        "anyres_tiled_llava": "var(--mark-2)",
        "native_dynamic_rope_qwen2vl": "var(--mark-1)",
        "perceiver_resampler_64tok": "var(--rust-dark)",
        "temporal_pooling_video_stream": "var(--espresso)",
    }

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="mv-svg-pareto" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="OCR and fine-detail retention percentage versus visual KV-cache HBM footprint in GB Pareto frontier">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
    ]

    # Y gridlines (0..100%)
    for yv in (20, 40, 60, 80, 100):
        yy = sy(float(yv))
        parts.append(
            f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{pad_l + plot_w}" y2="{yy:.1f}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{pad_l - 8}" y="{yy + 3.5:.1f}" text-anchor="end" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10">{yv}%</text>'
        )

    # X gridlines (log10 GB)
    for xv, xlbl in ((0.1, "0.1 GB"), (1.0, "1 GB"), (10.0, "10 GB"), (100.0, "100 GB"), (1000.0, "1k GB")):
        xx = sx(xv)
        parts.append(
            f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{pad_t + plot_h}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{xx:.1f}" y="{pad_t + plot_h + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{xlbl}</text>'
        )

    # Workload OCR floor reference line
    floor_y = sy(min_ocr_floor)
    parts.append(
        f'<line x1="{pad_l}" y1="{floor_y:.1f}" x2="{pad_l + plot_w}" y2="{floor_y:.1f}" '
        f'stroke="var(--hold)" stroke-width="1.4" stroke-dasharray="5 3"/>'
    )
    parts.append(
        f'<text x="{pad_l + 6}" y="{max(pad_t + 12, floor_y - 5):.1f}" '
        f'fill="var(--hold)" font-family="var(--font-label)" font-size="9.5" font-weight="600">'
        f'Workload Detail Floor ({min_ocr_floor:.0f}%)</text>'
    )

    # GPU HBM budget vertical marker
    kv_budget_gb = max(1.0, gpu_hbm - float(sim["gpu"]["model_weights_gb"]) - 1.8)
    budget_x = sx(kv_budget_gb)
    parts.append(
        f'<line x1="{budget_x:.1f}" y1="{pad_t}" x2="{budget_x:.1f}" y2="{pad_t + plot_h}" '
        f'stroke="var(--hold)" stroke-width="1.3" stroke-dasharray="3 3"/>'
    )
    parts.append(
        f'<text x="{budget_x - 4:.1f}" y="{pad_t + 12}" text-anchor="end" '
        f'fill="var(--hold)" font-family="var(--font-label)" font-size="9.5" font-weight="600">'
        f'KV Ceiling ~{kv_budget_gb:.0f} GB</text>'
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

    # Pareto frontier line (sorted by KV ascending, non-dominated OCR envelope)
    sorted_rows = sorted(rows, key=lambda r: float(r["visual_kv_cache_gb"]))
    pareto_pts: list[tuple[float, float]] = []
    best_ocr = -1.0
    for r in sorted_rows:
        ocr = float(r["ocr_retention_pct"])
        if ocr > best_ocr:
            best_ocr = ocr
            pareto_pts.append((sx(float(r["visual_kv_cache_gb"])), sy(ocr)))
    if len(pareto_pts) >= 2:
        poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pareto_pts)
        parts.append(
            f'<polyline fill="none" stroke="var(--rust)" stroke-width="1.6" stroke-dasharray="4 3" points="{poly}"/>'
        )

    # Scatter points & legend
    for idx, r in enumerate(rows):
        pid = r["pipeline_id"]
        is_active = pid == active_pid
        cx = sx(float(r["visual_kv_cache_gb"]))
        cy = sy(float(r["ocr_retention_pct"]))
        fill = "var(--rust)" if is_active else ("var(--hold)" if r["oom"] else color_map[pid])
        rad = 7.0 if is_active else 5.2

        if is_active:
            parts.append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="11.5" fill="none" '
                f'stroke="var(--rust)" stroke-width="2" stroke-dasharray="3 2"/>'
            )
        parts.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{rad:.1f}" fill="{fill}" '
            f'stroke="var(--paper)" stroke-width="1.5"/>'
        )

        # Legend entry
        lx = pad_l + plot_w + 14
        ly = pad_t + 18 + idx * 30
        parts.append(
            f'<circle cx="{lx + 6}" cy="{ly - 3}" r="5" fill="{fill}" stroke="var(--paper)" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{lx + 16}" y="{ly}" fill="{"var(--rust)" if is_active else "var(--ink)"}" '
            f'font-family="var(--font-label)" font-size="10" font-weight="{"700" if is_active else "500"}">'
            f'{_esc(r["pipeline_short"])}</text>'
        )
        parts.append(
            f'<text x="{lx + 16}" y="{ly + 11}" fill="var(--muted)" '
            f'font-family="var(--font-label)" font-size="9">'
            f'{r["ocr_retention_pct"]:.0f}% &middot; {r["visual_kv_cache_gb"]:.2f} GB</text>'
        )

    # Titles
    parts.append(
        f'<text x="{pad_l + plot_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Visual KV-Cache HBM Footprint (GB, Log10 — Further Left is Cheaper)</text>'
    )
    parts.append(
        f'<text x="15" y="{pad_t + plot_h / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 15 {pad_t + plot_h / 2:.1f})" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'OCR / Fine-Detail Retention (%)</text>'
    )
    parts.append(
        f'<text x="{pad_l}" y="22" fill="var(--ink)" font-family="var(--font-label)" '
        f'font-size="11" font-weight="600">{_esc(sim["workload"]["short_label"])} &middot; '
        f'{sim["config"]["image_width"]}x{sim["config"]["image_height"]} &middot; '
        f'{sim["tokenization"]["frame_count"]} frame(s) &middot; {_esc(sim["gpu"]["short_label"])}</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _build_multimodal_vlm_body_and_style(receipt: dict[str, Any] | None = None) -> tuple[str, str]:
    """Return (body_html, extra_style) for the Multimodal VLM Serving Lab page."""
    receipt_data = receipt if receipt is not None else load_or_run_receipt()
    default_sim = receipt_data.get("default_simulation") or simulate_multimodal_vlm(DEFAULT_CONFIG)
    benchmarks = receipt_data.get("benchmarks") or []
    invariants = receipt_data.get("invariants") or []
    inv_passed = int(receipt_data.get("invariants_passed", 0))
    inv_total = int(receipt_data.get("invariants_total", 8))
    receipt_sig = str(receipt_data.get("signature", "unverified"))

    payload_json_safe = json.dumps(
        {
            "pipelines": PIPELINE_CATALOG,
            "workloads": WORKLOAD_CATALOG,
            "gpus": GPU_CATALOG,
            "pipeline_order": list(PIPELINE_ORDER),
            "workload_order": list(WORKLOAD_ORDER),
            "gpu_order": list(GPU_ORDER),
            "default_config": DEFAULT_CONFIG,
        }
    ).replace("</", "<\\/")

    preset_defs = [
        ("native_dynamic_rope_qwen2vl", "dense_ocr_document", "h100_80gb_vllm", 1920, 1080, 0, 0, 14, 2.0, "H100 Dynamic 2D-RoPE OCR"),
        ("fixed_crop_vit_336", "dense_ocr_document", "h100_80gb_vllm", 1920, 1080, 0, 0, 14, 2.0, "Fixed-Crop 336 OCR Collapse"),
        ("anyres_tiled_llava", "ui_screenshot_agent", "l40s_48gb_trt", 1920, 1080, 0, 0, 14, 1.5, "L40S AnyRes UI Agent"),
        ("native_dynamic_rope_qwen2vl", "medical_radiology_4k", "h100_80gb_vllm", 3840, 2160, 0, 0, 14, 1.0, "H100 4K Radiology Scan"),
        ("temporal_pooling_video_stream", "live_video_30fps_qa", "h100_80gb_vllm", 1280, 720, 30, 20, 14, 2.0, "H100 30fps Temporal Video"),
        ("perceiver_resampler_64tok", "live_video_30fps_qa", "edge_orin_64gb", 1280, 720, 10, 15, 16, 2.0, "Orin Edge Perceiver Video"),
    ]
    preset_buttons = "".join(
        f'<button type="button" class="mv-btn{" mv-btn--primary" if (pid == DEFAULT_CONFIG["pipeline_id"] and wid == DEFAULT_CONFIG["workload_id"] and gid == DEFAULT_CONFIG["gpu_profile"]) else ""}" '
        f'data-pipeline="{_esc(pid)}" data-workload="{_esc(wid)}" data-gpu="{_esc(gid)}" '
        f'data-w="{w}" data-h="{h}" data-fps="{fps}" data-dur="{dur}" '
        f'data-psize="{psize}" data-merge="{merge}">{_esc(lbl)}</button>'
        for pid, wid, gid, w, h, fps, dur, psize, merge, lbl in preset_defs
    )

    pipeline_options = "".join(
        f'<option value="{_esc(pid)}"{" selected" if pid == DEFAULT_CONFIG["pipeline_id"] else ""}>{_esc(PIPELINE_CATALOG[pid]["name"])}</option>'
        for pid in PIPELINE_ORDER
    )
    workload_options = "".join(
        f'<option value="{_esc(wid)}"{" selected" if wid == DEFAULT_CONFIG["workload_id"] else ""}>{_esc(WORKLOAD_CATALOG[wid]["name"])}</option>'
        for wid in WORKLOAD_ORDER
    )
    gpu_options = "".join(
        f'<option value="{_esc(gid)}"{" selected" if gid == DEFAULT_CONFIG["gpu_profile"] else ""}>{_esc(GPU_CATALOG[gid]["name"])}</option>'
        for gid in GPU_ORDER
    )
    patch_options = "".join(
        f'<option value="{ps}"{" selected" if ps == DEFAULT_CONFIG["patch_size"] else ""}>{ps}x{ps} px patch</option>'
        for ps in (14, 16, 28)
    )

    bench_rows = "".join(
        f"<tr>"
        f"<td><strong>{_esc(b['pipeline_name'])}</strong></td>"
        f"<td>{_esc(b['workload_name'])}</td>"
        f"<td>{_esc(b['gpu_name'])}</td>"
        f"<td>{_esc(b['resolution'])} ({_esc(b['video_spec'])})</td>"
        f"<td>{_fmt_tok(int(b['raw_visual_patches']))} &rarr; <strong>{_fmt_tok(int(b['compressed_visual_tokens']))}</strong></td>"
        f"<td><strong>{b['total_ttft_ms']:.1f} ms</strong></td>"
        f"<td>{b['visual_kv_cache_gb']:.2f} GB</td>"
        f"<td><strong>{b['ocr_retention_pct']:.1f}%</strong></td>"
        f"<td>{b['effective_video_fps']:.1f} fps</td>"
        f"<td>${b['cost_per_1k_requests_usd']:.3f}</td>"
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

    initial_tokens_svg = _render_tokens_ttft_svg(default_sim)
    initial_pareto_svg = _render_pareto_svg(default_sim)
    tok = default_sim["tokenization"]
    srv = default_sim["serving"]
    verd = default_sim["verdict"]
    banner_cls = "mv-banner mv-banner--ok" if verd["status"] == "PASS" else "mv-banner mv-banner--warn"

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .mv-wrap, .mv-wrap * { box-sizing:border-box; }
    .mv-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .mv-presets { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
    .mv-btn { display:inline-block; padding:9px 13px; border-radius:var(--radius-mark); font:600 12px/1.15 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .mv-btn:hover { border-color:var(--rust); }
    .mv-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .mv-btn--primary:hover { opacity:0.92; }
    .mv-workbench { display:grid; grid-template-columns:minmax(0,0.95fr) minmax(0,1.25fr); gap:16px; align-items:start; }
    .mv-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .mv-panel h3 { margin:0 0 10px; font:600 15px/1.3 var(--font-display); color:var(--ink); }
    .mv-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .mv-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .mv-field--wide { grid-column:1 / -1; }
    .mv-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .mv-label strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .mv-select { width:100%; max-width:100%; padding:7px 9px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); font:500 13px/1.25 var(--font-body); }
    .mv-range { width:100%; max-width:100%; accent-color:var(--rust); cursor:pointer; }
    .mv-banner { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--line); font-size:14px; line-height:1.45; color:var(--ink); margin-bottom:12px; }
    .mv-banner--ok { border-left:4px solid var(--rust); background:var(--peach-soft); }
    .mv-banner--warn { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .mv-metrics { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .mv-metric { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .mv-metric__k { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .mv-metric__v { font:700 15.5px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:3px; overflow-wrap:anywhere; }
    .mv-metric__sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .mv-charts { display:grid; grid-template-columns:1fr; gap:14px; margin-top:14px; }
    .mv-chart-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px; min-width:0; }
    .mv-chart-card h3 { margin:0 0 8px; font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .mv-ladder { display:grid; grid-template-columns:1fr; gap:8px; margin-top:10px; }
    .mv-rung { background:var(--paper); border:1px solid var(--line); border-left:3px solid var(--rust); border-radius:var(--radius-mark); padding:9px 12px; font-size:14px; line-height:1.45; }
    .mv-rung strong { color:var(--ink); }
    .mv-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:8px 0 0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    @media (max-width:860px) {
      .mv-workbench { grid-template-columns:1fr; }
    }
    @media (max-width:640px) {
      .mv-controls, .mv-metrics { grid-template-columns:1fr; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Multimodal Systems &amp; Video Serving</span>
            <span class="ev-pill">5 VLM Pipelines &middot; 4 Workloads &middot; 4 GPUs</span>
          </div>
          <h1>Multimodal Vision-Language Tokenization, Dynamic Resolution &amp; Video-Stream Serving Lab</h1>
          <p class="sd-hero__ans">Compare Fixed-Crop ViT-336, AnyRes Tiled LLaVA-NeXT, Native Dynamic-Res 2D-RoPE (Qwen2-VL), Perceiver 64-Token Resampler, and Temporal-Pooled Video Streams across H100 vLLM, L40S TensorRT-LLM, A100 SGLang, and Jetson Orin. Measure visual token explosion, ViT vs. prefill TTFT, visual KV-cache HBM footprint, OCR detail retention, effective video FPS, and $/1K requests.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#multimodal-vlm-lab">Launch Simulator</a>
            <a class="sd-btn" href="kernel-fusion-lab.html">Kernel Fusion Lab</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>5 Pipelines</strong><span>Crop to 3D Temporal Pool</span></div>
          <div class="sd-stat"><strong id="mv-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{inv_passed}/{inv_total} Pass</strong><span>CI Physics Invariants</span></div>
          <div class="sd-stat"><strong><code>{_esc(receipt_sig[:10])}</code></strong><span>Receipt SHA-256</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap mv-wrap" id="multimodal-vlm-lab">
      <section class="sd-sec">
        <div class="sd-card" style="border-left:4px solid var(--rust);">
          <div class="ev-pills"><span class="ev-pill ev-pill--rust">Everyday Mental Model</span></div>
          <h3>Packing a Photo Album Into a Carry-On Bag Before Boarding the LLM</h3>
          <p>A language model reads pictures by chopping each image into tiny postage-stamp squares called patches (14&times;14 or 16&times;16 pixels) and treating every square like a word. A single 4K medical scan produces over 42,000 visual squares&mdash;longer than a novella&mdash;and a 20-second 30fps video produces millions. If you shrink every photo into a 336&times;336 thumbnail (Fixed-Crop ViT), it fits in your pocket in 35 ms, but small receipts and X-ray lesions blur into unreadable smudges. If you keep every square untouched, the GPU memory fills up and crashes with OOM. Dynamic 2D-RoPE keeps native pixels with a clean 2&times;2 patch merger for dense OCR, Perceiver Resamplers squeeze each frame into 64 summary notes for fast browsing, and Temporal Pooling merges neighboring video frames so a 30fps stream fits inside HBM without choking the server.</p>
          <p class="sd-strip" style="margin-top:6px;"><strong>Plain Rule:</strong> Every extra visual token pays quadratic prefill compute and linear HBM KV-cache rent. Match spatial resolution to text density and pool across time whenever video frames repeat.</p>
        </div>

        <div class="sd-card" style="margin-top:14px;">
          <div class="ev-pills"><span class="ev-pill">5-Rung Why-Ladder</span></div>
          <h3>From Postage-Stamp Patch Explosion to Detail-Preserving Video Compression</h3>
          <div class="mv-ladder">
            <div class="mv-rung"><strong>Rung 1 &mdash; Why do high-resolution images and videos blow up VLM latency and GPU memory?</strong> Patch count grows quadratically with linear resolution (<code>W &times; H / P^2</code>) and linearly with frames (<code>FPS &times; seconds</code>), so uncompressed streams push tens of thousands of visual tokens into LLM prefill and KV-cache.</div>
            <div class="mv-rung"><strong>Rung 2 &mdash; Why does Fixed-Crop ViT-336 fail on OCR documents and 4K radiology?</strong> Downsampling a 3840&times;2160 scan to 336&times;336 discards over 98% of pixel area, dropping fine-detail retention below 40% even though prefill finishes in ~35 ms.</div>
            <div class="mv-rung"><strong>Rung 3 &mdash; Why does Native Dynamic-Res + 2D-RoPE outperform AnyRes Tiling on dense text?</strong> 2D rotary embeddings encode arbitrary aspect ratios in one continuous grid with a 2&times;2 MLP merger, avoiding AnyRes tile-seam breaks and redundant global thumbnail tokens.</div>
            <div class="mv-rung"><strong>Rung 4 &mdash; Why do Perceiver Resamplers trade OCR accuracy for constant-size KV-cache?</strong> Cross-attending an entire frame into 64 fixed latent queries caps visual KV-cache regardless of resolution, ideal for scene QA on edge Orin GPUs, but creates an information bottleneck on tiny glyphs.</div>
            <div class="mv-rung"><strong>Rung 5 &mdash; Why is 3D Temporal Pooling mandatory for live 30fps video QA?</strong> Consecutive frames at 30fps are mostly static; pooling 12-frame tubelets cuts visual tokens and KV-cache by more than 10x, keeping a 600-frame clip inside H100 80GB HBM where unpooled pipelines OOM.</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Interactive Multimodal Tokenization &amp; Video-Stream Workbench</h2>
        <p class="sd-lead" id="mv-mode-note">Detecting runtime mode...</p>

        <div class="mv-presets" role="group" aria-label="Multimodal VLM presets">
          {preset_buttons}
        </div>

        <div class="mv-workbench">
          <div class="mv-panel">
            <h3>Pipeline, Workload, GPU &amp; Stream Controls</h3>
            <div class="mv-controls">
              <label class="mv-field">
                <span class="mv-label">Vision-Language Pipeline</span>
                <select id="mv-pipeline" class="mv-select">{pipeline_options}</select>
              </label>
              <label class="mv-field">
                <span class="mv-label">Multimodal Workload</span>
                <select id="mv-workload" class="mv-select">{workload_options}</select>
              </label>
              <label class="mv-field">
                <span class="mv-label">GPU Serving Profile</span>
                <select id="mv-gpu" class="mv-select">{gpu_options}</select>
              </label>
              <label class="mv-field">
                <span class="mv-label">ViT Patch Size</span>
                <select id="mv-psize" class="mv-select">{patch_options}</select>
              </label>
              <label class="mv-field">
                <span class="mv-label">Image Width <strong id="mv-w-val">{DEFAULT_CONFIG['image_width']} px</strong></span>
                <input id="mv-w" class="mv-range" type="range" min="336" max="3840" step="16" value="{DEFAULT_CONFIG['image_width']}"/>
              </label>
              <label class="mv-field">
                <span class="mv-label">Image Height <strong id="mv-h-val">{DEFAULT_CONFIG['image_height']} px</strong></span>
                <input id="mv-h" class="mv-range" type="range" min="336" max="2160" step="16" value="{DEFAULT_CONFIG['image_height']}"/>
              </label>
              <label class="mv-field">
                <span class="mv-label">Video FPS (0 = Still) <strong id="mv-fps-val">{DEFAULT_CONFIG['video_fps']} fps</strong></span>
                <input id="mv-fps" class="mv-range" type="range" min="0" max="30" step="1" value="{DEFAULT_CONFIG['video_fps']}"/>
              </label>
              <label class="mv-field">
                <span class="mv-label">Clip Duration <strong id="mv-dur-val">{DEFAULT_CONFIG['clip_duration_sec']} s</strong></span>
                <input id="mv-dur" class="mv-range" type="range" min="0" max="120" step="1" value="{DEFAULT_CONFIG['clip_duration_sec']}"/>
              </label>
              <label class="mv-field mv-field--wide">
                <span class="mv-label">Token Merge Ratio (Compression vs. Detail) <strong id="mv-merge-val">{DEFAULT_CONFIG['token_merge_ratio']:.1f}x</strong></span>
                <input id="mv-merge" class="mv-range" type="range" min="1.0" max="4.0" step="0.1" value="{DEFAULT_CONFIG['token_merge_ratio']:.1f}"/>
              </label>
            </div>
          </div>

          <div class="mv-panel">
            <h3>Live Token Budget, TTFT, KV-Cache &amp; Detail Verdict</h3>
            <div id="mv-banner" class="{banner_cls}">
              <strong>{_esc(verd['label'])}</strong> &mdash;
              {_esc(default_sim['pipeline']['name'])} on {_esc(default_sim['gpu']['short_label'])} compresses
              {_fmt_tok(int(tok['raw_visual_patches']))} patches to {_fmt_tok(int(tok['compressed_visual_tokens']))} tokens
              ({tok['compression_ratio']:.1f}x), hitting {srv['total_ttft_ms']:.1f} ms TTFT and {tok['ocr_retention_pct']:.1f}% OCR retention.
            </div>

            <div class="mv-metrics">
              <div class="mv-metric">
                <div class="mv-metric__k">Visual Tokens</div>
                <div class="mv-metric__v" id="mv-m-tok">{_fmt_tok(int(tok['compressed_visual_tokens']))}</div>
                <div class="mv-metric__sub" id="mv-m-tok-sub">Raw {_fmt_tok(int(tok['raw_visual_patches']))} ({tok['compression_ratio']:.1f}x cut)</div>
              </div>
              <div class="mv-metric">
                <div class="mv-metric__k">Total Multimodal TTFT</div>
                <div class="mv-metric__v" id="mv-m-ttft">{srv['total_ttft_ms']:.1f} ms</div>
                <div class="mv-metric__sub" id="mv-m-ttft-sub">ViT {srv['vit_encoder_latency_ms']:.1f} ms &middot; Prefill {srv['llm_prefill_ttft_ms']:.1f} ms</div>
              </div>
              <div class="mv-metric">
                <div class="mv-metric__k">Visual KV-Cache HBM</div>
                <div class="mv-metric__v" id="mv-m-kv">{srv['visual_kv_cache_gb']:.2f} GB</div>
                <div class="mv-metric__sub" id="mv-m-kv-sub">Total {srv['total_hbm_gb']:.1f} / {srv['gpu_hbm_gb']:.0f} GB ({srv['hbm_utilization_pct']:.0f}%)</div>
              </div>
              <div class="mv-metric">
                <div class="mv-metric__k">OCR / Detail Retention</div>
                <div class="mv-metric__v" id="mv-m-ocr">{tok['ocr_retention_pct']:.1f}%</div>
                <div class="mv-metric__sub" id="mv-m-ocr-sub">Floor {default_sim['workload']['min_ocr_retention_pct']:.0f}% &middot; {tok['frame_count']} frame(s)</div>
              </div>
              <div class="mv-metric">
                <div class="mv-metric__k">Effective Video FPS</div>
                <div class="mv-metric__v" id="mv-m-fps">{srv['effective_video_fps']:.1f} fps</div>
                <div class="mv-metric__sub" id="mv-m-fps-sub">{tok['tokens_per_frame']:.0f} visual tok / frame</div>
              </div>
              <div class="mv-metric">
                <div class="mv-metric__k">Serving Cost / 1K Reqs</div>
                <div class="mv-metric__v" id="mv-m-cost">${srv['cost_per_1k_requests_usd']:.3f}</div>
                <div class="mv-metric__sub" id="mv-m-cost-sub">{_esc(default_sim['gpu']['short_label'])} (${default_sim['gpu']['hourly_usd']:.2f}/hr)</div>
              </div>
            </div>
          </div>
        </div>

        <div class="mv-charts">
          <div class="mv-chart-card">
            <h3>Visual Token Count &amp; Total Prefill TTFT Across 5 VLM Pipelines</h3>
            <div id="mv-tokens-host">{initial_tokens_svg}</div>
          </div>
          <div class="mv-chart-card">
            <h3>OCR / Fine-Detail Retention (%) vs. Visual KV-Cache Footprint (GB) Pareto</h3>
            <div id="mv-pareto-host">{initial_pareto_svg}</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Reference Multimodal VLM Benchmark Matrix</h2>
        <p class="sd-lead">Verified vision-language serving profiles spanning 1080p dense OCR, desktop UI agents, 4K radiology scans, and 30fps live video streams.</p>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>Pipeline</th>
                <th>Workload</th>
                <th>GPU</th>
                <th>Input</th>
                <th>Patches &rarr; Tokens</th>
                <th>TTFT</th>
                <th>Visual KV</th>
                <th>OCR Detail</th>
                <th>Eff. FPS</th>
                <th>$/1K Reqs</th>
                <th>Verdict</th>
              </tr>
            </thead>
            <tbody>{bench_rows}</tbody>
          </table>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Signed CI Verification Receipt</h2>
        <p class="sd-lead">Canonical timestamp-free SHA-256 receipt verifying {inv_passed}/{inv_total} deterministic multimodal VLM serving invariants: <code>{_esc(receipt_sig)}</code></p>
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
        <pre class="mv-pre">PYTHONPATH=src python3 -m ai_jobs.multimodal_vlm_lab --write
PYTHONPATH=src python3 -m ai_jobs.multimodal_vlm_lab --verify</pre>
      </section>
    </main>

    <script>
    (function() {{
      const PAYLOAD = {payload_json_safe};
      const PIPELINE_CATALOG = PAYLOAD.pipelines;
      const WORKLOAD_CATALOG = PAYLOAD.workloads;
      const GPU_CATALOG = PAYLOAD.gpus;
      const PIPELINE_ORDER = PAYLOAD.pipeline_order;
      const WORKLOAD_ORDER = PAYLOAD.workload_order;
      const GPU_ORDER = PAYLOAD.gpu_order;
      const DEFAULT_CONFIG = PAYLOAD.default_config;

      const KV_BYTES_PER_TOKEN_BATCH = 2621440.0;
      const CUDA_RUNTIME_OVERHEAD_GB = 1.8;

      let liveMode = false;

      function round2(v) {{
        return Math.round(Number(v) * 100) / 100;
      }}

      function round4(v) {{
        return Math.round(Number(v) * 10000) / 10000;
      }}

      function evaluateSingleStatic(pipeline, workload, gpu, imageWidth, imageHeight, videoFps, clipDurationSec, patchSize, tokenMergeRatio) {{
        const frameCount = (videoFps === 0 || clipDurationSec === 0) ? 1 : (videoFps * clipDurationSec);
        const nativeGridW = Math.ceil(imageWidth / patchSize);
        const nativeGridH = Math.ceil(imageHeight / patchSize);
        const nativePatchesPerFrame = nativeGridW * nativeGridH;
        const rawVisualPatches = nativePatchesPerFrame * frameCount;

        const strategy = pipeline.strategy;
        const imgArea = Number(imageWidth) * Number(imageHeight);

        let encodedPatchesPerFrame = nativePatchesPerFrame;
        let tokensPerFrameF = 32.0;
        let spatialCoverage = 1.0;

        if (strategy === "fixed_crop") {{
          const cropSide = Math.ceil(Number(pipeline.crop_px) / Number(patchSize));
          encodedPatchesPerFrame = cropSide * cropSide;
          tokensPerFrameF = Math.max(16.0, encodedPatchesPerFrame / tokenMergeRatio);
          spatialCoverage = Math.min(1.0, (Number(pipeline.crop_px) * Number(pipeline.crop_px)) / imgArea);
        }} else if (strategy === "anyres_tiled") {{
          const cropPx = Number(pipeline.crop_px);
          const tilesX = Math.ceil(imageWidth / cropPx);
          const tilesY = Math.ceil(imageHeight / cropPx);
          const numTiles = Math.min(Number(pipeline.max_tiles), tilesX * tilesY);
          const totalTiles = numTiles + 1;
          const tileSide = Math.ceil(cropPx / patchSize);
          encodedPatchesPerFrame = totalTiles * tileSide * tileSide;
          tokensPerFrameF = Math.max(32.0, encodedPatchesPerFrame / (Number(pipeline.base_spatial_merge) * tokenMergeRatio));
          spatialCoverage = Math.min(1.0, (numTiles * cropPx * cropPx) / imgArea);
        }} else if (strategy === "native_dynamic_rope") {{
          encodedPatchesPerFrame = nativePatchesPerFrame;
          tokensPerFrameF = Math.max(32.0, encodedPatchesPerFrame / (Number(pipeline.base_spatial_merge) * tokenMergeRatio));
          spatialCoverage = 1.0;
        }} else if (strategy === "perceiver_resampler") {{
          const encW = Math.min(imageWidth, Number(pipeline.crop_px));
          const encH = Math.min(imageHeight, Number(pipeline.crop_px));
          encodedPatchesPerFrame = Math.ceil(encW / patchSize) * Math.ceil(encH / patchSize);
          tokensPerFrameF = Math.max(16.0, Number(pipeline.latent_queries) / (0.5 + 0.5 * tokenMergeRatio));
          spatialCoverage = Math.min(1.0, tokensPerFrameF / Math.max(1.0, nativePatchesPerFrame / 4.0));
        }} else {{
          encodedPatchesPerFrame = nativePatchesPerFrame;
          const temporalPoolFactor = frameCount === 1 ? 1.0 : Math.min(frameCount, Number(pipeline.temporal_pool_max));
          tokensPerFrameF = Math.max(8.0, encodedPatchesPerFrame / (Number(pipeline.base_spatial_merge) * temporalPoolFactor * tokenMergeRatio));
          spatialCoverage = frameCount === 1 ? 0.90 : 0.84;
        }}

        const compressedVisualTokens = Math.max(16, Math.round(tokensPerFrameF * frameCount));
        const tokensPerFrame = compressedVisualTokens / frameCount;
        const compressionRatio = rawVisualPatches / Math.max(1, compressedVisualTokens);

        const totalEncodedPatches = encodedPatchesPerFrame * frameCount;
        const windowPatches = Math.min(encodedPatchesPerFrame, 1024.0);
        const vitGflops = totalEncodedPatches * (0.62 + 0.00018 * windowPatches) * Number(pipeline.vit_attn_cost_mult);
        const vitEncoderLatencyMs = (vitGflops / (Number(gpu.vit_tflops) * 1000.0)) * 1000.0 + 1.5;

        const textTokens = Number(workload.text_prompt_tokens);
        const totalLlmTokens = compressedVisualTokens + textTokens;
        const prefillTokS = Number(gpu.prefill_tok_s);
        const linearPrefillMs = (totalLlmTokens / prefillTokS) * 1000.0;
        const quadAttnMs = ((totalLlmTokens * totalLlmTokens) / (prefillTokS * 24000.0)) * 1000.0;
        const llmPrefillTtftMs = linearPrefillMs + quadAttnMs;

        const totalTtftMs = vitEncoderLatencyMs + llmPrefillTtftMs + Number(pipeline.connector_overhead_ms);

        const visualKvCacheGb = (compressedVisualTokens * KV_BYTES_PER_TOKEN_BATCH) / 1e9;
        const textKvCacheGb = (textTokens * KV_BYTES_PER_TOKEN_BATCH) / 1e9;
        const vitActivationGb = (encodedPatchesPerFrame * 24.0 * 1024.0 * 4.0) / 1e9;
        const totalHbmGb = Number(gpu.model_weights_gb) + visualKvCacheGb + textKvCacheGb + vitActivationGb + CUDA_RUNTIME_OVERHEAD_GB;
        const gpuHbmGb = Number(gpu.hbm_gb);
        const hbmUtilizationPct = (totalHbmGb / gpuHbmGb) * 100.0;
        const oom = totalHbmGb > gpuHbmGb;

        const detailSens = Number(workload.detail_sensitivity);
        const linearRes = Math.sqrt(Math.max(1e-6, spatialCoverage));
        const resRetention = 0.28 + 0.72 * Math.pow(linearRes, 0.35 + 0.55 * detailSens);
        const mergeRetention = 1.0 - (tokenMergeRatio - 1.0) * (0.04 + 0.06 * detailSens);

        let patchFactor = 0.89;
        if (patchSize === 14) patchFactor = 1.0;
        else if (patchSize === 16) patchFactor = 0.97;

        const temporalPenalty = (strategy === "temporal_pooling" && frameCount > 1) ? 0.96 : 1.0;
        const rawOcr = 100.0 * Number(pipeline.arch_fidelity) * patchFactor * resRetention * mergeRetention * temporalPenalty;
        const ocrRetentionPct = Math.max(5.0, Math.min(99.5, rawOcr));

        const effectiveVideoFps = frameCount / Math.max(totalTtftMs / 1000.0, 1e-6);
        const decodeSec = 0.08 * (18500.0 / prefillTokS);
        const reqGpuSec = (totalTtftMs / 1000.0) + decodeSec;
        const costPer1kRequestsUsd = 1000.0 * (reqGpuSec / 3600.0) * Number(gpu.hourly_usd);

        const minOcr = Number(workload.min_ocr_retention_pct);
        const ttftSlo = Number(workload.ttft_slo_ms);

        let verdictStatus = "PASS";
        let verdictCode = "PASS";
        let verdictLabel = "PASS \u2014 HBM-Safe, Detail-Preserving & Within Multimodal TTFT SLO";
        let passAll = true;
        if (oom) {{
          verdictStatus = "FAIL";
          verdictCode = "FAIL_HBM_OOM";
          verdictLabel = "FAIL \u2014 Visual KV-Cache Exceeds GPU HBM (Enable Temporal Pooling, Resampler, or Higher Token Merge)";
          passAll = false;
        }} else if (ocrRetentionPct < minOcr) {{
          verdictStatus = "WARN";
          verdictCode = "WARN_LOW_DETAIL_RETENTION";
          verdictLabel = "WARN \u2014 Fine-Detail / OCR Retention Below Workload Floor (Use Dynamic 2D-RoPE or AnyRes Tiling)";
          passAll = true;
        }} else if (totalTtftMs > ttftSlo) {{
          verdictStatus = "WARN";
          verdictCode = "WARN_TTFT_SLO_EXCEEDED";
          verdictLabel = "WARN \u2014 Multimodal TTFT Exceeds Workload SLO (Increase Token Merge or Upgrade GPU)";
          passAll = true;
        }}

        return {{
          pipeline_id: pipeline.id,
          pipeline_name: pipeline.name,
          pipeline_short: pipeline.short_label,
          workload_id: workload.id,
          workload_short: workload.short_label,
          gpu_profile: gpu.id,
          gpu_short: gpu.short_label,
          frame_count: frameCount,
          raw_visual_patches: rawVisualPatches,
          compressed_visual_tokens: compressedVisualTokens,
          tokens_per_frame: round2(tokensPerFrame),
          compression_ratio: round2(compressionRatio),
          vit_encoder_latency_ms: round2(vitEncoderLatencyMs),
          llm_prefill_ttft_ms: round2(llmPrefillTtftMs),
          total_ttft_ms: round2(totalTtftMs),
          visual_kv_cache_gb: round4(visualKvCacheGb),
          total_hbm_gb: round2(totalHbmGb),
          gpu_hbm_gb: round2(gpuHbmGb),
          hbm_utilization_pct: round2(hbmUtilizationPct),
          oom: oom,
          ocr_retention_pct: round2(ocrRetentionPct),
          effective_video_fps: round2(effectiveVideoFps),
          cost_per_1k_requests_usd: round4(costPer1kRequestsUsd),
          verdict_status: verdictStatus,
          verdict_code: verdictCode,
          verdict_label: verdictLabel,
          pass_all: passAll,
        }};
      }}

      function simulateMultimodalVlmStatic(rawCfg) {{
        const cfg = Object.assign({{}}, DEFAULT_CONFIG, rawCfg || {{}});
        const pipeline = PIPELINE_CATALOG[cfg.pipeline_id] || PIPELINE_CATALOG[DEFAULT_CONFIG.pipeline_id];
        const workload = WORKLOAD_CATALOG[cfg.workload_id] || WORKLOAD_CATALOG[DEFAULT_CONFIG.workload_id];
        const gpu = GPU_CATALOG[cfg.gpu_profile] || GPU_CATALOG[DEFAULT_CONFIG.gpu_profile];
        const imageWidth = Number(cfg.image_width);
        const imageHeight = Number(cfg.image_height);
        const videoFps = Number(cfg.video_fps);
        const clipDurationSec = Number(cfg.clip_duration_sec);
        const patchSize = Number(cfg.patch_size);
        const tokenMergeRatio = Number(cfg.token_merge_ratio);

        const primary = evaluateSingleStatic(pipeline, workload, gpu, imageWidth, imageHeight, videoFps, clipDurationSec, patchSize, tokenMergeRatio);
        const pipelineComparison = PIPELINE_ORDER.map((pid) =>
          evaluateSingleStatic(PIPELINE_CATALOG[pid], workload, gpu, imageWidth, imageHeight, videoFps, clipDurationSec, patchSize, tokenMergeRatio)
        );
        const gpuComparison = GPU_ORDER.map((gid) =>
          evaluateSingleStatic(pipeline, workload, GPU_CATALOG[gid], imageWidth, imageHeight, videoFps, clipDurationSec, patchSize, tokenMergeRatio)
        );

        return {{
          config: cfg,
          pipeline: pipeline,
          workload: workload,
          gpu: gpu,
          tokenization: {{
            frame_count: primary.frame_count,
            raw_visual_patches: primary.raw_visual_patches,
            compressed_visual_tokens: primary.compressed_visual_tokens,
            tokens_per_frame: primary.tokens_per_frame,
            compression_ratio: primary.compression_ratio,
            ocr_retention_pct: primary.ocr_retention_pct,
          }},
          serving: {{
            vit_encoder_latency_ms: primary.vit_encoder_latency_ms,
            llm_prefill_ttft_ms: primary.llm_prefill_ttft_ms,
            total_ttft_ms: primary.total_ttft_ms,
            visual_kv_cache_gb: primary.visual_kv_cache_gb,
            total_hbm_gb: primary.total_hbm_gb,
            gpu_hbm_gb: primary.gpu_hbm_gb,
            hbm_utilization_pct: primary.hbm_utilization_pct,
            oom: primary.oom,
            effective_video_fps: primary.effective_video_fps,
            cost_per_1k_requests_usd: primary.cost_per_1k_requests_usd,
          }},
          verdict: {{
            status: primary.verdict_status,
            code: primary.verdict_code,
            label: primary.verdict_label,
            pass_all: primary.pass_all,
          }},
          pipeline_comparison: pipelineComparison,
          gpu_comparison: gpuComparison,
          mode: "static_browser_simulator",
        }};
      }}

      function escHtml(s) {{
        return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
      }}

      function fmtTok(n) {{
        if (n >= 1000000) return (n / 1000000).toFixed(2) + "M";
        if (n >= 10000) return (n / 1000).toFixed(1) + "k";
        return Number(n).toLocaleString();
      }}

      function renderTokensTtftSvg(sim) {{
        const w = 720, h = 260;
        const panelGap = 28;
        const leftX0 = 114, leftW = 196;
        const rightX0 = leftX0 + leftW + panelGap + 76, rightW = 192;
        const padT = 44, padB = 34;
        const plotH = h - padT - padB;
        const rows = sim.pipeline_comparison;
        const activePid = sim.pipeline.id;
        const maxTok = Math.max(100.0, ...rows.map((r) => Number(r.compressed_visual_tokens) * 1.18));
        const maxTtft = Math.max(50.0, ...rows.map((r) => Number(r.total_ttft_ms) * 1.18));

        const out = [
          `<svg class="sd-svg" id="mv-svg-tokens-ttft" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="Compressed visual token count and total prefill TTFT across 5 VLM pipelines">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`,
          `<text x="${{leftX0}}" y="24" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="700">Compressed Visual Tokens</text>`,
          `<text x="${{rightX0}}" y="24" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="700">Total Multimodal TTFT (ms)</text>`
        ];

        const rowH = plotH / Math.max(1, rows.length);
        const barH = Math.min(22.0, rowH * 0.58);

        out.push(`<line x1="${{leftX0}}" y1="${{padT}}" x2="${{leftX0}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        rows.forEach((r, idx) => {{
          const cy = padT + idx * rowH + rowH / 2.0;
          const y0 = cy - barH / 2.0;
          const tok = Number(r.compressed_visual_tokens);
          const isActive = r.pipeline_id === activePid;
          const bw = (tok / maxTok) * leftW;
          const fill = isActive ? "var(--rust)" : (r.oom ? "var(--hold)" : "var(--mark-2)");
          out.push(`<text x="${{leftX0 - 8}}" y="${{(cy + 4).toFixed(1)}}" text-anchor="end" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="${{isActive ? "700" : "500"}}">${{escHtml(r.pipeline_short)}}</text>`);
          out.push(`<rect x="${{leftX0}}" y="${{y0.toFixed(1)}}" width="${{Math.max(3.0, bw).toFixed(1)}}" height="${{barH.toFixed(1)}}" rx="3" fill="${{fill}}"/>`);
          out.push(`<text x="${{(leftX0 + bw + 6).toFixed(1)}}" y="${{(cy + 4).toFixed(1)}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10" font-weight="${{isActive ? "700" : "500"}}">${{fmtTok(tok)}}</text>`);
        }});

        const divX = leftX0 + leftW + panelGap + 4;
        out.push(`<line x1="${{divX}}" y1="${{padT - 10}}" x2="${{divX}}" y2="${{padT + plotH + 10}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="3 3"/>`);

        out.push(`<line x1="${{rightX0}}" y1="${{padT}}" x2="${{rightX0}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        rows.forEach((r, idx) => {{
          const cy = padT + idx * rowH + rowH / 2.0;
          const y0 = cy - barH / 2.0;
          const ttft = Number(r.total_ttft_ms);
          const isActive = r.pipeline_id === activePid;
          const bw = (ttft / maxTtft) * rightW;
          const fill = isActive ? "var(--rust)" : (r.oom ? "var(--hold)" : "var(--mark-1)");
          out.push(`<text x="${{rightX0 - 8}}" y="${{(cy + 4).toFixed(1)}}" text-anchor="end" fill="var(--ink)" font-family="var(--font-label)" font-size="10" font-weight="${{isActive ? "700" : "500"}}">${{Number(r.compression_ratio).toFixed(1)}}x</text>`);
          out.push(`<rect x="${{rightX0}}" y="${{y0.toFixed(1)}}" width="${{Math.max(3.0, bw).toFixed(1)}}" height="${{barH.toFixed(1)}}" rx="3" fill="${{fill}}"/>`);
          out.push(`<text x="${{(rightX0 + bw + 6).toFixed(1)}}" y="${{(cy + 4).toFixed(1)}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10" font-weight="${{isActive ? "700" : "500"}}">${{ttft.toFixed(0)}} ms</text>`);
        }});

        out.push(`<text x="${{(leftX0 + leftW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">Lower Tokens = Smaller LLM Prefill &amp; KV Footprint</text>`);
        out.push(`<text x="${{(rightX0 + rightW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">Compression Ratio &amp; ViT + Prefill TTFT (ms)</text>`);
        out.push("</svg>");
        return out.join("");
      }}

      function renderParetoSvg(sim) {{
        const w = 720, h = 290;
        const padL = 64, padR = 154, padT = 38, padB = 48;
        const plotW = w - padL - padR;
        const plotH = h - padT - padB;
        const rows = sim.pipeline_comparison;
        const activePid = sim.pipeline.id;
        const minOcrFloor = Number(sim.workload.min_ocr_retention_pct);
        const gpuHbm = Number(sim.gpu.hbm_gb);

        const minLogX = -1.5, maxLogX = 3.0;
        const sx = (kv) => {{
          const lv = Math.max(minLogX, Math.min(maxLogX, Math.log10(Math.max(kv, 0.03))));
          return padL + ((lv - minLogX) / (maxLogX - minLogX)) * plotW;
        }};
        const sy = (ocr) => padT + plotH - (Math.max(0.0, Math.min(100.0, ocr)) / 100.0) * plotH;

        const colorMap = {{
          fixed_crop_vit_336: "var(--mark-3)",
          anyres_tiled_llava: "var(--mark-2)",
          native_dynamic_rope_qwen2vl: "var(--mark-1)",
          perceiver_resampler_64tok: "var(--rust-dark)",
          temporal_pooling_video_stream: "var(--espresso)",
        }};

        const out = [
          `<svg class="sd-svg" id="mv-svg-pareto" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="OCR and fine-detail retention percentage versus visual KV-cache HBM footprint in GB Pareto frontier">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`
        ];

        [20, 40, 60, 80, 100].forEach((yv) => {{
          const yy = sy(yv);
          out.push(`<line x1="${{padL}}" y1="${{yy.toFixed(1)}}" x2="${{padL + plotW}}" y2="${{yy.toFixed(1)}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{padL - 8}}" y="${{(yy + 3.5).toFixed(1)}}" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="10">${{yv}}%</text>`);
        }});

        [[0.1, "0.1 GB"], [1.0, "1 GB"], [10.0, "10 GB"], [100.0, "100 GB"], [1000.0, "1k GB"]].forEach(([xv, xlbl]) => {{
          const xx = sx(xv);
          out.push(`<line x1="${{xx.toFixed(1)}}" y1="${{padT}}" x2="${{xx.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{xx.toFixed(1)}}" y="${{padT + plotH + 16}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{xlbl}}</text>`);
        }});

        const floorY = sy(minOcrFloor);
        out.push(`<line x1="${{padL}}" y1="${{floorY.toFixed(1)}}" x2="${{padL + plotW}}" y2="${{floorY.toFixed(1)}}" stroke="var(--hold)" stroke-width="1.4" stroke-dasharray="5 3"/>`);
        out.push(`<text x="${{padL + 6}}" y="${{Math.max(padT + 12, floorY - 5).toFixed(1)}}" fill="var(--hold)" font-family="var(--font-label)" font-size="9.5" font-weight="600">Workload Detail Floor (${{minOcrFloor.toFixed(0)}}%)</text>`);

        const kvBudgetGb = Math.max(1.0, gpuHbm - Number(sim.gpu.model_weights_gb) - 1.8);
        const budgetX = sx(kvBudgetGb);
        out.push(`<line x1="${{budgetX.toFixed(1)}}" y1="${{padT}}" x2="${{budgetX.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--hold)" stroke-width="1.3" stroke-dasharray="3 3"/>`);
        out.push(`<text x="${{(budgetX - 4).toFixed(1)}}" y="${{padT + 12}}" text-anchor="end" fill="var(--hold)" font-family="var(--font-label)" font-size="9.5" font-weight="600">KV Ceiling ~${{kvBudgetGb.toFixed(0)}} GB</text>`);

        out.push(`<line x1="${{padL}}" y1="${{padT}}" x2="${{padL}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        out.push(`<line x1="${{padL}}" y1="${{padT + plotH}}" x2="${{padL + plotW}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);

        const sortedRows = rows.slice().sort((a, b) => Number(a.visual_kv_cache_gb) - Number(b.visual_kv_cache_gb));
        const paretoPts = [];
        let bestOcr = -1.0;
        sortedRows.forEach((r) => {{
          const ocr = Number(r.ocr_retention_pct);
          if (ocr > bestOcr) {{
            bestOcr = ocr;
            paretoPts.push(`${{sx(Number(r.visual_kv_cache_gb)).toFixed(1)}},${{sy(ocr).toFixed(1)}}`);
          }}
        }});
        if (paretoPts.length >= 2) {{
          out.push(`<polyline fill="none" stroke="var(--rust)" stroke-width="1.6" stroke-dasharray="4 3" points="${{paretoPts.join(" ")}}"/>`);
        }}

        rows.forEach((r, idx) => {{
          const pid = r.pipeline_id;
          const isActive = pid === activePid;
          const cx = sx(Number(r.visual_kv_cache_gb));
          const cy = sy(Number(r.ocr_retention_pct));
          const fill = isActive ? "var(--rust)" : (r.oom ? "var(--hold)" : colorMap[pid]);
          const rad = isActive ? 7.0 : 5.2;
          if (isActive) {{
            out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="11.5" fill="none" stroke="var(--rust)" stroke-width="2" stroke-dasharray="3 2"/>`);
          }}
          out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="${{rad.toFixed(1)}}" fill="${{fill}}" stroke="var(--paper)" stroke-width="1.5"/>`);

          const lx = padL + plotW + 14;
          const ly = padT + 18 + idx * 30;
          out.push(`<circle cx="${{lx + 6}}" cy="${{ly - 3}}" r="5" fill="${{fill}}" stroke="var(--paper)" stroke-width="1"/>`);
          out.push(`<text x="${{lx + 16}}" y="${{ly}}" fill="${{isActive ? "var(--rust)" : "var(--ink)"}}" font-family="var(--font-label)" font-size="10" font-weight="${{isActive ? "700" : "500"}}">${{escHtml(r.pipeline_short)}}</text>`);
          out.push(`<text x="${{lx + 16}}" y="${{ly + 11}}" fill="var(--muted)" font-family="var(--font-label)" font-size="9">${{Number(r.ocr_retention_pct).toFixed(0)}}% \u00b7 ${{Number(r.visual_kv_cache_gb).toFixed(2)}} GB</text>`);
        }});

        out.push(`<text x="${{(padL + plotW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Visual KV-Cache HBM Footprint (GB, Log10 \u2014 Further Left is Cheaper)</text>`);
        out.push(`<text x="15" y="${{(padT + plotH / 2).toFixed(1)}}" text-anchor="middle" transform="rotate(-90 15 ${{(padT + plotH / 2).toFixed(1)}})" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">OCR / Fine-Detail Retention (%)</text>`);
        out.push(`<text x="${{padL}}" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">${{escHtml(sim.workload.short_label)}} \u00b7 ${{sim.config.image_width}}x${{sim.config.image_height}} \u00b7 ${{sim.tokenization.frame_count}} frame(s) \u00b7 ${{escHtml(sim.gpu.short_label)}}</text>`);
        out.push("</svg>");
        return out.join("");
      }}

      function readConfig() {{
        return {{
          pipeline_id: document.getElementById("mv-pipeline").value,
          workload_id: document.getElementById("mv-workload").value,
          gpu_profile: document.getElementById("mv-gpu").value,
          image_width: Number(document.getElementById("mv-w").value),
          image_height: Number(document.getElementById("mv-h").value),
          video_fps: Number(document.getElementById("mv-fps").value),
          clip_duration_sec: Number(document.getElementById("mv-dur").value),
          patch_size: Number(document.getElementById("mv-psize").value),
          token_merge_ratio: Number(document.getElementById("mv-merge").value),
        }};
      }}

      function syncLabels(cfg) {{
        document.getElementById("mv-w-val").textContent = `${{cfg.image_width}} px`;
        document.getElementById("mv-h-val").textContent = `${{cfg.image_height}} px`;
        document.getElementById("mv-fps-val").textContent = `${{cfg.video_fps}} fps`;
        document.getElementById("mv-dur-val").textContent = `${{cfg.clip_duration_sec}} s`;
        document.getElementById("mv-merge-val").textContent = `${{Number(cfg.token_merge_ratio).toFixed(1)}}x`;
      }}

      function applyResult(res) {{
        const tok = res.tokenization;
        const srv = res.serving;
        const verd = res.verdict;

        const banner = document.getElementById("mv-banner");
        banner.className = verd.status === "PASS" ? "mv-banner mv-banner--ok" : "mv-banner mv-banner--warn";
        banner.innerHTML =
          `<strong>${{escHtml(verd.label)}}</strong> \u2014 ` +
          `${{escHtml(res.pipeline.name)}} on ${{escHtml(res.gpu.short_label)}} compresses ` +
          `${{fmtTok(tok.raw_visual_patches)}} patches to ${{fmtTok(tok.compressed_visual_tokens)}} tokens ` +
          `(${{Number(tok.compression_ratio).toFixed(1)}}x), hitting ${{Number(srv.total_ttft_ms).toFixed(1)}} ms TTFT and ${{Number(tok.ocr_retention_pct).toFixed(1)}}% OCR retention.`;

        document.getElementById("mv-m-tok").textContent = fmtTok(tok.compressed_visual_tokens);
        document.getElementById("mv-m-tok-sub").textContent = `Raw ${{fmtTok(tok.raw_visual_patches)}} (${{Number(tok.compression_ratio).toFixed(1)}}x cut)`;
        document.getElementById("mv-m-ttft").textContent = `${{Number(srv.total_ttft_ms).toFixed(1)}} ms`;
        document.getElementById("mv-m-ttft-sub").textContent = `ViT ${{Number(srv.vit_encoder_latency_ms).toFixed(1)}} ms \u00b7 Prefill ${{Number(srv.llm_prefill_ttft_ms).toFixed(1)}} ms`;
        document.getElementById("mv-m-kv").textContent = `${{Number(srv.visual_kv_cache_gb).toFixed(2)}} GB`;
        document.getElementById("mv-m-kv-sub").textContent = `Total ${{Number(srv.total_hbm_gb).toFixed(1)}} / ${{Number(srv.gpu_hbm_gb).toFixed(0)}} GB (${{Number(srv.hbm_utilization_pct).toFixed(0)}}%)`;
        document.getElementById("mv-m-ocr").textContent = `${{Number(tok.ocr_retention_pct).toFixed(1)}}%`;
        document.getElementById("mv-m-ocr-sub").textContent = `Floor ${{Number(res.workload.min_ocr_retention_pct).toFixed(0)}}% \u00b7 ${{tok.frame_count}} frame(s)`;
        document.getElementById("mv-m-fps").textContent = `${{Number(srv.effective_video_fps).toFixed(1)}} fps`;
        document.getElementById("mv-m-fps-sub").textContent = `${{Number(tok.tokens_per_frame).toFixed(0)}} visual tok / frame`;
        document.getElementById("mv-m-cost").textContent = `$${{Number(srv.cost_per_1k_requests_usd).toFixed(3)}}`;
        document.getElementById("mv-m-cost-sub").textContent = `${{res.gpu.short_label}} ($${{Number(res.gpu.hourly_usd).toFixed(2)}}/hr)`;

        document.getElementById("mv-tokens-host").innerHTML = renderTokensTtftSvg(res);
        document.getElementById("mv-pareto-host").innerHTML = renderParetoSvg(res);
      }}

      function runSimulation() {{
        const cfg = readConfig();
        syncLabels(cfg);
        if (liveMode) {{
          fetch("/api/multimodal-vlm/simulate", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(cfg),
          }})
            .then((r) => (r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status))))
            .then((data) => applyResult(data))
            .catch(() => applyResult(simulateMultimodalVlmStatic(cfg)));
        }} else {{
          applyResult(simulateMultimodalVlmStatic(cfg));
        }}
      }}

      ["mv-pipeline", "mv-workload", "mv-gpu", "mv-psize", "mv-w", "mv-h", "mv-fps", "mv-dur", "mv-merge"].forEach((id) => {{
        const el = document.getElementById(id);
        if (el) {{
          el.addEventListener("input", runSimulation);
          el.addEventListener("change", runSimulation);
        }}
      }});

      document.querySelectorAll(".mv-presets .mv-btn").forEach((btn) => {{
        btn.addEventListener("click", () => {{
          document.querySelectorAll(".mv-presets .mv-btn").forEach((b) => b.classList.remove("mv-btn--primary"));
          btn.classList.add("mv-btn--primary");
          document.getElementById("mv-pipeline").value = btn.dataset.pipeline;
          document.getElementById("mv-workload").value = btn.dataset.workload;
          document.getElementById("mv-gpu").value = btn.dataset.gpu;
          document.getElementById("mv-w").value = btn.dataset.w;
          document.getElementById("mv-h").value = btn.dataset.h;
          document.getElementById("mv-fps").value = btn.dataset.fps;
          document.getElementById("mv-dur").value = btn.dataset.dur;
          document.getElementById("mv-psize").value = btn.dataset.psize;
          document.getElementById("mv-merge").value = btn.dataset.merge;
          runSimulation();
        }});
      }});

      fetch("runtime-mode.json")
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          const badge = document.getElementById("mv-mode-badge");
          const note = document.getElementById("mv-mode-note");
          if (badge) badge.textContent = liveMode ? "LIVE API" : "STATIC JS";
          if (note) {{
            note.textContent = liveMode
              ? "Connected to local Python backend (POST /api/multimodal-vlm/simulate)."
              : "Running deterministic Python-parity simulator directly in your browser (zero server dependency).";
          }}
        }})
        .catch(() => {{
          liveMode = false;
          const badge = document.getElementById("mv-mode-badge");
          const note = document.getElementById("mv-mode-note");
          if (badge) badge.textContent = "STATIC JS";
          if (note) {{
            note.textContent = "Running deterministic Python-parity simulator directly in your browser (zero server dependency).";
          }}
        }});
    }})();
    </script>
    """
    return body, extra_style


def build_multimodal_vlm_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the Multimodal VLM Lab page using build_site.page_shell."""
    body, extra_style = _build_multimodal_vlm_body_and_style(receipt=receipt)
    return page_shell(
        "Multimodal Vision-Language Tokenization, Dynamic Resolution & Video-Stream Serving Lab",
        "multimodal-vlm-lab",
        body,
        extra_style=extra_style,
    )


def render_multimodal_vlm_page(
    nav_fn: Callable[..., str],
    footer_fn: Callable[..., str],
    *,
    receipt: dict[str, Any] | None = None,
) -> str:
    """Render the complete self-contained Multimodal VLM Lab HTML page."""
    body, extra_style = _build_multimodal_vlm_body_and_style(receipt=receipt)
    try:
        nav_html = nav_fn("multimodal-vlm-lab")
    except TypeError:
        nav_html = nav_fn()
    footer_html = footer_fn()
    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8"/>\n'
        '  <meta name="viewport" content="width=device-width,initial-scale=1"/>\n'
        "  <title>Multimodal Vision-Language Tokenization, Dynamic Resolution &amp; Video-Stream Serving Lab</title>\n"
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
