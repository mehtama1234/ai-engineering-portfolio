"""Interactive Speculative Decoding, KV-Cache Compression & Constrained Grammar Engine Lab page renderer.

Self-contained static + live-API dual-mode workbench:
  - Server-renders 2 theme-aware inline SVGs using ONLY site/kit/tokens.css
    variables (zero hardcoded hex colors, zero external CDN assets):
      (a) Speedup vs. Acceptance Rate & Speculation Depth (k) across 5 strategies
      (b) KV-Cache Footprint (GB) & Grammar FSM Overhead (ms/tok) breakdown
  - Includes plain-language Everyday Mental Model and 5-Rung Why-Ladder.
  - Probes runtime-mode.json first: on live workbench_server.py calls
    POST /api/specdecode/simulate; on static GitHub Pages runs an exact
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

from ai_jobs.specdecode_lab import (
    DEFAULT_CONFIG,
    GRAMMAR_CATALOG,
    GRAMMAR_ORDER,
    KV_MODE_CATALOG,
    KV_MODE_ORDER,
    MODEL_CATALOG,
    MODEL_ORDER,
    STRATEGY_CATALOG,
    STRATEGY_ORDER,
    load_or_run_receipt,
    simulate_specdecode,
)


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def _render_speedup_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware Speedup vs. Acceptance Rate & Speculation Depth k SVG."""
    w, h = 720, 290
    pad_l, pad_r, pad_t, pad_b = 62, 148, 38, 48
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    curves = sim["alpha_curves"]
    active_sid = sim["strategy"]["id"]
    cur_alpha = float(sim["config"]["acceptance_rate"])
    cur_k = int(sim["config"]["draft_k"])
    cur_speedup = float(sim["speculation"]["speedup_vs_baseline"])

    all_speedups = [1.5, cur_speedup * 1.15]
    for pts in curves.values():
        for p in pts:
            all_speedups.append(float(p["speedup"]) * 1.12)
    max_y = max(all_speedups)
    min_a, max_a = 0.35, 0.95

    def sx(alpha: float) -> float:
        clamped = max(min_a, min(max_a, alpha))
        return pad_l + ((clamped - min_a) / (max_a - min_a)) * plot_w

    def sy(sp: float) -> float:
        return pad_t + plot_h - (sp / max_y) * plot_h

    stroke_map = {
        "vanilla_autoregressive": ("var(--muted)", "4 4", 1.6),
        "draft_target_spec": ("var(--mark-2)", "", 2.0),
        "medusa_multihead": ("var(--mark-3)", "6 3", 2.0),
        "eagle_feature_draft": ("var(--mark-1)", "", 2.2),
        "kv_eviction_h2o_spec": ("var(--rust-dark)", "2 2", 2.0),
    }

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="sp-svg-speedup" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="Effective speedup versus acceptance rate across 5 speculative decoding strategies">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
    ]

    # Horizontal gridlines (speedup)
    for step in range(5):
        frac = step / 4.0
        yv = max_y * frac
        yy = sy(yv)
        parts.append(
            f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{pad_l + plot_w}" y2="{yy:.1f}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{pad_l - 8}" y="{yy + 3.5:.1f}" text-anchor="end" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{yv:.1f}x</text>'
        )

    # Vertical gridlines (alpha)
    for a_tick in (0.35, 0.50, 0.65, 0.80, 0.95):
        xx = sx(a_tick)
        parts.append(
            f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{pad_t + plot_h}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{xx:.1f}" y="{pad_t + plot_h + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{a_tick:.2f}</text>'
        )

    # 1.0x break-even reference line
    y_one = sy(1.0)
    parts.append(
        f'<line x1="{pad_l}" y1="{y_one:.1f}" x2="{pad_l + plot_w}" y2="{y_one:.1f}" '
        f'stroke="var(--hold)" stroke-width="1.3" stroke-dasharray="5 3"/>'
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

    # Strategy polylines & right-side legend
    for idx, sid in enumerate(STRATEGY_ORDER):
        pts = curves[sid]
        is_active = sid == active_sid
        base_stroke, dash, base_w = stroke_map[sid]
        stroke = "var(--rust)" if is_active else base_stroke
        sw = 3.0 if is_active else base_w
        dash_attr = f' stroke-dasharray="{dash}"' if (dash and not is_active) else ""
        poly_pts = " ".join(f"{sx(float(p['alpha'])):.1f},{sy(float(p['speedup'])):.1f}" for p in pts)
        parts.append(
            f'<polyline fill="none" stroke="{stroke}" stroke-width="{sw:.1f}"{dash_attr} points="{poly_pts}"/>'
        )

        # Legend entry on right margin
        ly = pad_t + 16 + idx * 28
        lx = pad_l + plot_w + 14
        parts.append(
            f'<line x1="{lx}" y1="{ly}" x2="{lx + 18}" y2="{ly}" stroke="{stroke}" '
            f'stroke-width="{sw:.1f}"{dash_attr}/>'
        )
        parts.append(
            f'<text x="{lx + 24}" y="{ly + 4}" fill="{"var(--rust)" if is_active else "var(--ink)"}" '
            f'font-family="var(--font-label)" font-size="10.5" font-weight="{"700" if is_active else "500"}">'
            f'{_esc(STRATEGY_CATALOG[sid]["short_label"])}</text>'
        )

    # Current operating point marker
    cx = sx(cur_alpha)
    cy = sy(cur_speedup)
    parts.append(
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="10" fill="none" '
        f'stroke="var(--rust)" stroke-width="2" stroke-dasharray="3 2"/>'
    )
    parts.append(
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5.5" fill="var(--rust)" '
        f'stroke="var(--paper)" stroke-width="1.5"/>'
    )
    lbl_anchor = "end" if cx > pad_l + plot_w - 95 else "start"
    lbl_dx = -12 if lbl_anchor == "end" else 12
    lbl_y = max(pad_t + 14, cy - 10)
    parts.append(
        f'<text x="{cx + lbl_dx:.1f}" y="{lbl_y:.1f}" text-anchor="{lbl_anchor}" '
        f'fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="700">'
        f'{cur_speedup:.2f}x (k={cur_k}, \u03b1={cur_alpha:.2f})</text>'
    )

    # Titles
    parts.append(
        f'<text x="{pad_l + plot_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Draft Token Acceptance Rate (\u03b1) at Speculation Depth k = {cur_k}</text>'
    )
    parts.append(
        f'<text x="16" y="{pad_t + plot_h / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 16 {pad_t + plot_h / 2:.1f})" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Speedup vs. Autoregressive (x)</text>'
    )
    parts.append(
        f'<text x="{pad_l}" y="22" fill="var(--ink)" font-family="var(--font-label)" '
        f'font-size="11" font-weight="600">{_esc(sim["model"]["short_label"])} &middot; '
        f'Batch={sim["config"]["batch_size"]} &middot; Regime: {_esc(sim["speculation"]["regime"])}</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _render_kv_grammar_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware KV-Cache Footprint (GB) & Grammar FSM Overhead (ms/tok) SVG."""
    w, h = 720, 250
    panel_gap = 28
    left_x0, left_w = 96, 210
    right_x0, right_w = left_x0 + left_w + panel_gap + 84, 195
    pad_t, pad_b = 44, 34
    plot_h = h - pad_t - pad_b

    kv_rows = sim["kv_comparison"]
    gram_rows = sim["grammar_comparison"]
    active_kv = sim["kv_mode"]["id"]
    active_gram = sim["grammar_mode"]["id"]

    max_kv = max([1.0] + [float(r["kv_cache_gb"]) * 1.15 for r in kv_rows])
    max_gram = max([0.25] + [float(r["grammar_cpu_ms_per_tok"]) * 1.25 for r in gram_rows])

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="sp-svg-kv-grammar" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="KV-cache footprint across 4 compression modes and grammar FSM CPU overhead across 4 grammar modes">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
        (
            f'<text x="{left_x0}" y="24" fill="var(--ink)" font-family="var(--font-label)" '
            f'font-size="11" font-weight="700">KV-Cache HBM Footprint (GB) &middot; {sim["config"]["context_tokens"]:,} tok</text>'
        ),
        (
            f'<text x="{right_x0}" y="24" fill="var(--ink)" font-family="var(--font-label)" '
            f'font-size="11" font-weight="700">Grammar FSM CPU Mask (ms/tok)</text>'
        ),
    ]

    # Left panel: KV-Cache modes
    kv_row_h = plot_h / max(1, len(kv_rows))
    bar_h = min(22.0, kv_row_h * 0.58)
    parts.append(
        f'<line x1="{left_x0}" y1="{pad_t}" x2="{left_x0}" y2="{pad_t + plot_h}" '
        f'stroke="var(--line-strong)" stroke-width="1.5"/>'
    )
    for idx, r in enumerate(kv_rows):
        cy = pad_t + idx * kv_row_h + kv_row_h / 2.0
        y0 = cy - bar_h / 2.0
        gb = float(r["kv_cache_gb"])
        is_active = r["kv_mode"] == active_kv
        bw = (gb / max_kv) * left_w
        fill = "var(--rust)" if is_active else "var(--mark-2)"

        parts.append(
            f'<text x="{left_x0 - 8}" y="{cy + 4:.1f}" text-anchor="end" '
            f'fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" '
            f'font-weight="{"700" if is_active else "500"}">{_esc(r["kv_short"])}</text>'
        )
        parts.append(
            f'<rect x="{left_x0}" y="{y0:.1f}" width="{max(2.0, bw):.1f}" height="{bar_h:.1f}" '
            f'rx="3" fill="{fill}"/>'
        )
        parts.append(
            f'<text x="{left_x0 + bw + 6:.1f}" y="{cy + 4:.1f}" fill="var(--ink)" '
            f'font-family="var(--font-label)" font-size="10" '
            f'font-weight="{"700" if is_active else "500"}">{gb:.2f} GB (-{r["kv_memory_savings_pct"]:.0f}%)</text>'
        )

    # Divider
    div_x = left_x0 + left_w + panel_gap + 6
    parts.append(
        f'<line x1="{div_x}" y1="{pad_t - 10}" x2="{div_x}" y2="{pad_t + plot_h + 10}" '
        f'stroke="var(--line)" stroke-width="1" stroke-dasharray="3 3"/>'
    )

    # Right panel: Grammar FSM modes
    gram_row_h = plot_h / max(1, len(gram_rows))
    parts.append(
        f'<line x1="{right_x0}" y1="{pad_t}" x2="{right_x0}" y2="{pad_t + plot_h}" '
        f'stroke="var(--line-strong)" stroke-width="1.5"/>'
    )
    for idx, r in enumerate(gram_rows):
        cy = pad_t + idx * gram_row_h + gram_row_h / 2.0
        y0 = cy - bar_h / 2.0
        ms = float(r["grammar_cpu_ms_per_tok"])
        is_active = r["grammar_mode"] == active_gram
        bw = (ms / max_gram) * right_w if ms > 0.0 else 0.0
        fill = "var(--rust)" if is_active else "var(--mark-1)"

        parts.append(
            f'<text x="{right_x0 - 8}" y="{cy + 4:.1f}" text-anchor="end" '
            f'fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" '
            f'font-weight="{"700" if is_active else "500"}">{_esc(r["grammar_short"])}</text>'
        )
        if ms <= 0.0:
            parts.append(
                f'<text x="{right_x0 + 6}" y="{cy + 4:.1f}" fill="var(--hold)" '
                f'font-family="var(--font-label)" font-size="10" font-weight="700">'
                f'0.00 ms ({r["schema_validity_pct"]:.0f}% valid)</text>'
            )
        else:
            parts.append(
                f'<rect x="{right_x0}" y="{y0:.1f}" width="{max(3.0, bw):.1f}" height="{bar_h:.1f}" '
                f'rx="3" fill="{fill}"/>'
            )
            parts.append(
                f'<text x="{right_x0 + bw + 6:.1f}" y="{cy + 4:.1f}" fill="var(--ink)" '
                f'font-family="var(--font-label)" font-size="10" '
                f'font-weight="{"700" if is_active else "500"}">{ms:.2f} ms (100% valid)</text>'
            )

    parts.append(
        f'<text x="{left_x0 + left_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">'
        f'Lower GB = Less HBM Bandwidth Read</text>'
    )
    parts.append(
        f'<text x="{right_x0 + right_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">'
        f'CPU Bitmask Latency vs. Schema Validity</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _build_specdecode_body_and_style(receipt: dict[str, Any] | None = None) -> tuple[str, str]:
    """Return (body_html, extra_style) for the Speculative Decoding Lab page."""
    receipt_data = receipt if receipt is not None else load_or_run_receipt()
    default_sim = receipt_data.get("default_simulation") or simulate_specdecode(DEFAULT_CONFIG)
    benchmarks = receipt_data.get("benchmarks") or []
    invariants = receipt_data.get("invariants") or []
    inv_passed = int(receipt_data.get("invariants_passed", 0))
    inv_total = int(receipt_data.get("invariants_total", 8))
    receipt_sig = str(receipt_data.get("signature", "unverified"))

    payload_json_safe = json.dumps(
        {
            "strategies": STRATEGY_CATALOG,
            "models": MODEL_CATALOG,
            "kv_modes": KV_MODE_CATALOG,
            "grammar_modes": GRAMMAR_CATALOG,
            "strategy_order": list(STRATEGY_ORDER),
            "model_order": list(MODEL_ORDER),
            "kv_mode_order": list(KV_MODE_ORDER),
            "grammar_order": list(GRAMMAR_ORDER),
            "default_config": DEFAULT_CONFIG,
        }
    ).replace("</", "<\\/")

    preset_defs = [
        ("eagle_feature_draft", "70b", "fp8_kv", "json_schema_fsm", 5, 0.78, 4, 8192, "70B EAGLE + FP8 KV + JSON FSM"),
        ("vanilla_autoregressive", "70b", "fp8_kv", "json_schema_fsm", 5, 0.78, 4, 8192, "70B Vanilla Baseline"),
        ("eagle_feature_draft", "70b", "fp8_kv", "json_schema_fsm", 6, 0.78, 64, 8192, "70B Batch-64 Crossover"),
        ("kv_eviction_h2o_spec", "405b", "h2o_sink_eviction", "json_schema_fsm", 5, 0.80, 4, 32768, "405B H2O + Spec 32k"),
        ("medusa_multihead", "32b", "int4_kv_quant", "sql_cfg_mask", 4, 0.75, 2, 8192, "32B Medusa + INT4 + SQL CFG"),
        ("draft_target_spec", "8b", "fp16_full", "regex_trie", 6, 0.85, 1, 4096, "8B Draft-Target + Regex"),
    ]
    preset_buttons = "".join(
        f'<button type="button" class="sp-btn{" sp-btn--primary" if (sid == DEFAULT_CONFIG["strategy_id"] and mid == DEFAULT_CONFIG["target_model_id"] and b == DEFAULT_CONFIG["batch_size"]) else ""}" '
        f'data-strategy="{_esc(sid)}" data-model="{_esc(mid)}" data-kv="{_esc(kid)}" '
        f'data-grammar="{_esc(gid)}" data-k="{k}" data-alpha="{alpha:.2f}" '
        f'data-batch="{b}" data-ctx="{ctx}">{_esc(lbl)}</button>'
        for sid, mid, kid, gid, k, alpha, b, ctx, lbl in preset_defs
    )

    strategy_options = "".join(
        f'<option value="{_esc(sid)}"{" selected" if sid == DEFAULT_CONFIG["strategy_id"] else ""}>{_esc(STRATEGY_CATALOG[sid]["name"])}</option>'
        for sid in STRATEGY_ORDER
    )
    model_options = "".join(
        f'<option value="{_esc(mid)}"{" selected" if mid == DEFAULT_CONFIG["target_model_id"] else ""}>{_esc(MODEL_CATALOG[mid]["name"])}</option>'
        for mid in MODEL_ORDER
    )
    kv_options = "".join(
        f'<option value="{_esc(kid)}"{" selected" if kid == DEFAULT_CONFIG["kv_mode"] else ""}>{_esc(KV_MODE_CATALOG[kid]["name"])}</option>'
        for kid in KV_MODE_ORDER
    )
    grammar_options = "".join(
        f'<option value="{_esc(gid)}"{" selected" if gid == DEFAULT_CONFIG["grammar_mode"] else ""}>{_esc(GRAMMAR_CATALOG[gid]["name"])}</option>'
        for gid in GRAMMAR_ORDER
    )

    bench_rows = "".join(
        f"<tr>"
        f"<td><strong>{_esc(b['strategy_name'])}</strong></td>"
        f"<td>{_esc(b['model_name'])}</td>"
        f"<td><code>{_esc(b['kv_mode'])}</code></td>"
        f"<td><code>{_esc(b['grammar_mode'])}</code></td>"
        f"<td>B={b['batch_size']}, k={b['draft_k']}</td>"
        f"<td>{b['expected_accepted_tokens']:.2f}</td>"
        f"<td><strong>{b['speedup_vs_baseline']:.2f}x</strong></td>"
        f"<td>{b['kv_cache_gb']:.2f} GB (-{b['kv_memory_savings_pct']:.0f}%)</td>"
        f"<td>{b['schema_validity_pct']:.0f}%</td>"
        f"<td>{b['cost_delta_pct']:+.1f}%</td>"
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

    initial_speedup_svg = _render_speedup_svg(default_sim)
    initial_kv_gram_svg = _render_kv_grammar_svg(default_sim)
    spec = default_sim["speculation"]
    lat = default_sim["latency_throughput"]
    kvm = default_sim["kv_memory"]
    gram = default_sim["grammar"]
    econ = default_sim["economics"]
    verd = default_sim["verdict"]
    banner_cls = "sp-banner sp-banner--ok" if verd["pass_all"] else "sp-banner sp-banner--warn"

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .sp-wrap, .sp-wrap * { box-sizing:border-box; }
    .sp-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .sp-presets { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
    .sp-btn { display:inline-block; padding:9px 13px; border-radius:var(--radius-mark); font:600 12px/1.15 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .sp-btn:hover { border-color:var(--rust); }
    .sp-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .sp-btn--primary:hover { opacity:0.92; }
    .sp-workbench { display:grid; grid-template-columns:minmax(0,0.95fr) minmax(0,1.25fr); gap:16px; align-items:start; }
    .sp-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .sp-panel h3 { margin:0 0 10px; font:600 15px/1.3 var(--font-display); color:var(--ink); }
    .sp-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .sp-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .sp-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .sp-label strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .sp-select { width:100%; max-width:100%; padding:7px 9px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); font:500 13px/1.25 var(--font-body); }
    .sp-range { width:100%; max-width:100%; accent-color:var(--rust); cursor:pointer; }
    .sp-banner { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--line); font-size:14px; line-height:1.45; color:var(--ink); margin-bottom:12px; }
    .sp-banner--ok { border-left:4px solid var(--rust); background:var(--peach-soft); }
    .sp-banner--warn { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .sp-metrics { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .sp-metric { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .sp-metric__k { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .sp-metric__v { font:700 15.5px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:3px; overflow-wrap:anywhere; }
    .sp-metric__sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .sp-charts { display:grid; grid-template-columns:1fr; gap:14px; margin-top:14px; }
    .sp-chart-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px; min-width:0; }
    .sp-chart-card h3 { margin:0 0 8px; font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .sp-ladder { display:grid; grid-template-columns:1fr; gap:8px; margin-top:10px; }
    .sp-rung { background:var(--paper); border:1px solid var(--line); border-left:3px solid var(--rust); border-radius:var(--radius-mark); padding:9px 12px; font-size:14px; line-height:1.45; }
    .sp-rung strong { color:var(--ink); }
    .sp-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:8px 0 0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    @media (max-width:860px) {
      .sp-workbench { grid-template-columns:1fr; }
    }
    @media (max-width:640px) {
      .sp-controls, .sp-metrics { grid-template-columns:1fr; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Inference Acceleration &amp; Structured Decoding</span>
            <span class="ev-pill">5 Strategies &middot; 4 Models &middot; 4 KV Modes &middot; 4 Grammars</span>
          </div>
          <h1>Speculative Decoding, KV-Cache Compression &amp; Constrained Grammar Engine Lab</h1>
          <p class="sd-hero__ans">Simulate Vanilla Autoregressive, Draft-Target, Medusa Multi-Head, EAGLE Feature-Draft, and H2O KV-Eviction Speculative Decoding across 8B, 32B, 70B, and 405B H100 clusters. Measure exact expected accepted tokens, memory-bound to compute-bound batch crossovers, KV-cache HBM savings, and 100% valid JSON/Regex/SQL grammar bitmasks.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#specdecode-lab">Launch Simulator</a>
            <a class="sd-btn" href="roofline.html">Serving Roofline</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>5 Strategies</strong><span>Vanilla to EAGLE &amp; H2O</span></div>
          <div class="sd-stat"><strong id="sp-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{inv_passed}/{inv_total} Pass</strong><span>CI Physics Invariants</span></div>
          <div class="sd-stat"><strong><code>{_esc(receipt_sig[:10])}</code></strong><span>Receipt SHA-256</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap sp-wrap" id="specdecode-lab">
      <section class="sd-sec">
        <div class="sd-card" style="border-left:4px solid var(--rust);">
          <div class="ev-pills"><span class="ev-pill ev-pill--rust">Everyday Mental Model</span></div>
          <h3>A Junior Drafter and a Senior Editor Checking Five Words in One Trip</h3>
          <p>Generating text one token at a time with a 70B model is like walking down a long hallway to fetch a 140-pound encyclopedia just to write a single word, then walking back for the next word. Most of the GPU's math cores sit idle while waiting for weights to stream out of High-Bandwidth Memory (HBM). Speculative decoding hires a fast junior drafter to pencil in <em>k</em> likely next words, and the senior 70B model verifies all <em>k + 1</em> words in a single trip to memory. Whenever the senior model disagrees, modified rejection sampling fixes the first mismatch so the final output matches the exact probability distribution of the 70B model with zero quality drift.</p>
          <p class="sd-strip" style="margin-top:6px;"><strong>Plain Rule:</strong> Speculative decoding wins whenever your GPU is starving for memory bandwidth (small batches). Once batch size grows large enough to saturate Tensor Core FLOPs, verifying <em>k + 1</em> tokens costs <em>k + 1</em> times as much compute and the speedup fades.</p>
        </div>

        <div class="sd-card" style="margin-top:14px;">
          <div class="ev-pills"><span class="ev-pill">5-Rung Why-Ladder</span></div>
          <h3>From Slow Token Streaming to Fundamental Memory-Bandwidth Physics</h3>
          <div class="sp-ladder">
            <div class="sp-rung"><strong>Rung 1 &mdash; Why does a 70B model feel slow for a single user?</strong> Each output token requires reading ~141 GB of model weights plus the KV-cache from HBM before the GPU can emit one word.</div>
            <div class="sp-rung"><strong>Rung 2 &mdash; Why does a tiny draft model speed up a giant target model?</strong> Because checking <em>k + 1</em> candidate tokens in parallel reads the 141 GB weights only once, amortizing memory bandwidth across <code>E[accepted] = (1 - &alpha;^(k+1)) / (1 - &alpha;)</code> tokens per step.</div>
            <div class="sp-rung"><strong>Rung 3 &mdash; Why does speculative speedup shrink at batch size 64?</strong> At high batch sizes, matrix multiplications hit the GPU's Tensor Core FLOP ceiling (compute-bound regime), so multiplying compute by <em>k + 1</em> directly stretches verify latency.</div>
            <div class="sp-rung"><strong>Rung 4 &mdash; Why compress the KV-cache with FP8, INT4, or H2O eviction?</strong> At 16k&ndash;64k context lengths, KV-cache reads rival or exceed weight reads; halving or evicting non-heavy-hitter KV entries cuts HBM traffic and prevents out-of-memory failures.</div>
            <div class="sp-rung"><strong>Rung 5 &mdash; Why enforce JSON/Regex/SQL schemas with a CPU bitmask instead of retries?</strong> A precompiled finite-state machine masks invalid token IDs before sampling in under 0.5 ms/token, guaranteeing 0.0% schema violations on the first pass.</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Interactive Speculative Decoding, KV-Cache &amp; Grammar Workbench</h2>
        <p class="sd-lead" id="sp-mode-note">Detecting runtime mode...</p>

        <div class="sp-presets" role="group" aria-label="Speculative decoding presets">
          {preset_buttons}
        </div>

        <div class="sp-workbench">
          <div class="sp-panel">
            <h3>Strategy, Model, KV-Cache &amp; Grammar Controls</h3>
            <div class="sp-controls">
              <label class="sp-field">
                <span class="sp-label">Decoding Strategy</span>
                <select id="sp-strategy" class="sp-select">{strategy_options}</select>
              </label>
              <label class="sp-field">
                <span class="sp-label">Target Model</span>
                <select id="sp-model" class="sp-select">{model_options}</select>
              </label>
              <label class="sp-field">
                <span class="sp-label">KV-Cache Compression</span>
                <select id="sp-kv" class="sp-select">{kv_options}</select>
              </label>
              <label class="sp-field">
                <span class="sp-label">Constrained Grammar</span>
                <select id="sp-grammar" class="sp-select">{grammar_options}</select>
              </label>
              <label class="sp-field">
                <span class="sp-label">Speculation Depth k <strong id="sp-k-val">{DEFAULT_CONFIG['draft_k']}</strong></span>
                <input id="sp-k" class="sp-range" type="range" min="1" max="12" step="1" value="{DEFAULT_CONFIG['draft_k']}"/>
              </label>
              <label class="sp-field">
                <span class="sp-label">Acceptance Rate &alpha; <strong id="sp-alpha-val">{DEFAULT_CONFIG['acceptance_rate']:.2f}</strong></span>
                <input id="sp-alpha" class="sp-range" type="range" min="0.30" max="0.96" step="0.02" value="{DEFAULT_CONFIG['acceptance_rate']:.2f}"/>
              </label>
              <label class="sp-field">
                <span class="sp-label">Batch Size <strong id="sp-batch-val">{DEFAULT_CONFIG['batch_size']}</strong></span>
                <input id="sp-batch" class="sp-range" type="range" min="1" max="64" step="1" value="{DEFAULT_CONFIG['batch_size']}"/>
              </label>
              <label class="sp-field">
                <span class="sp-label">Context Tokens <strong id="sp-ctx-val">{DEFAULT_CONFIG['context_tokens']:,}</strong></span>
                <input id="sp-ctx" class="sp-range" type="range" min="1024" max="65536" step="1024" value="{DEFAULT_CONFIG['context_tokens']}"/>
              </label>
            </div>
          </div>

          <div class="sp-panel">
            <h3>Live Roofline, KV-Memory &amp; Grammar Verdict</h3>
            <div id="sp-banner" class="{banner_cls}">
              <strong>{_esc(verd['label'])}</strong> &mdash;
              {_esc(default_sim['strategy']['name'])} on {_esc(default_sim['model']['short_label'])} achieves
              {spec['speedup_vs_baseline']:.2f}x speedup ({spec['expected_accepted_tokens']:.2f} tok/verify, {_esc(spec['regime'])}).
            </div>

            <div class="sp-metrics">
              <div class="sp-metric">
                <div class="sp-metric__k">Speedup vs. Baseline</div>
                <div class="sp-metric__v" id="sp-m-speedup">{spec['speedup_vs_baseline']:.2f}x</div>
                <div class="sp-metric__sub" id="sp-m-speedup-sub">E[acc]={spec['expected_accepted_tokens']:.2f} tok/step ({_esc(spec['regime'])})</div>
              </div>
              <div class="sp-metric">
                <div class="sp-metric__k">Throughput &amp; TPOT</div>
                <div class="sp-metric__v" id="sp-m-tps">{lat['effective_tps']:.1f} tok/s</div>
                <div class="sp-metric__sub" id="sp-m-tps-sub">TPOT {lat['tpot_ms']:.2f} ms &middot; TTFT {lat['ttft_ms']:.0f} ms</div>
              </div>
              <div class="sp-metric">
                <div class="sp-metric__k">KV-Cache Footprint</div>
                <div class="sp-metric__v" id="sp-m-kv">{kvm['kv_cache_gb']:.2f} GB</div>
                <div class="sp-metric__sub" id="sp-m-kv-sub">Saves {kvm['kv_memory_savings_pct']:.1f}% BW &middot; HBM {kvm['hbm_utilization_pct']:.1f}%</div>
              </div>
              <div class="sp-metric">
                <div class="sp-metric__k">Grammar Validity</div>
                <div class="sp-metric__v" id="sp-m-gram">{gram['schema_validity_pct']:.0f}% valid</div>
                <div class="sp-metric__sub" id="sp-m-gram-sub">CPU mask {gram['grammar_cpu_ms_per_tok']:.3f} ms/tok ({gram['schema_violation_rate_pct']:.0f}% viol)</div>
              </div>
              <div class="sp-metric">
                <div class="sp-metric__k">Verify Compute Overhead</div>
                <div class="sp-metric__v" id="sp-m-verify">{spec['verify_compute_overhead_pct']:+.1f}%</div>
                <div class="sp-metric__sub" id="sp-m-verify-sub">Draft {spec['draft_step_ms']:.2f} ms + Verify {spec['verify_step_ms']:.2f} ms</div>
              </div>
              <div class="sp-metric">
                <div class="sp-metric__k">Cost / 1M Tokens</div>
                <div class="sp-metric__v" id="sp-m-cost">${econ['cost_per_1m_usd']:.2f}</div>
                <div class="sp-metric__sub" id="sp-m-cost-sub">Delta {econ['cost_delta_pct']:+.1f}% vs. Vanilla AR</div>
              </div>
            </div>
          </div>
        </div>

        <div class="sp-charts">
          <div class="sp-chart-card">
            <h3>Speedup vs. Acceptance Rate (&alpha;) &amp; Speculation Depth (k)</h3>
            <div id="sp-speedup-host">{initial_speedup_svg}</div>
          </div>
          <div class="sp-chart-card">
            <h3>KV-Cache Footprint (GB) &amp; Constrained Grammar CPU Overhead (ms/tok)</h3>
            <div id="sp-kv-gram-host">{initial_kv_gram_svg}</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Reference Serving Benchmark Matrix</h2>
        <p class="sd-lead">Verified serving profiles spanning low-batch memory-bound acceleration, batch-64 compute-bound crossover, 405B 32k H2O eviction, and SQL/Regex constrained decoding.</p>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>Strategy</th>
                <th>Target Model</th>
                <th>KV Mode</th>
                <th>Grammar</th>
                <th>Batch / k</th>
                <th>E[acc]</th>
                <th>Speedup</th>
                <th>KV Footprint</th>
                <th>Validity</th>
                <th>Cost Delta</th>
                <th>Verdict</th>
              </tr>
            </thead>
            <tbody>{bench_rows}</tbody>
          </table>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Signed CI Verification Receipt</h2>
        <p class="sd-lead">Canonical timestamp-free SHA-256 receipt verifying {inv_passed}/{inv_total} deterministic speculative decoding invariants: <code>{_esc(receipt_sig)}</code></p>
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
        <pre class="sp-pre">PYTHONPATH=src python3 -m ai_jobs.specdecode_lab --write
PYTHONPATH=src python3 -m ai_jobs.specdecode_lab --verify</pre>
      </section>
    </main>

    <script>
    (function() {{
      const PAYLOAD = {payload_json_safe};
      const STRATEGY_CATALOG = PAYLOAD.strategies;
      const MODEL_CATALOG = PAYLOAD.models;
      const KV_MODE_CATALOG = PAYLOAD.kv_modes;
      const GRAMMAR_CATALOG = PAYLOAD.grammar_modes;
      const STRATEGY_ORDER = PAYLOAD.strategy_order;
      const KV_MODE_ORDER = PAYLOAD.kv_mode_order;
      const GRAMMAR_ORDER = PAYLOAD.grammar_order;
      const DEFAULT_CONFIG = PAYLOAD.default_config;

      let liveMode = false;

      function round2(v) {{
        return Math.round(Number(v) * 100) / 100;
      }}

      function round4(v) {{
        return Math.round(Number(v) * 10000) / 10000;
      }}

      function expectedAcceptedStatic(alpha, draftK) {{
        if (draftK <= 0) return 1.0;
        if (Math.abs(1.0 - alpha) < 1e-9) return Number(draftK + 1);
        return (1.0 - Math.pow(alpha, draftK + 1)) / (1.0 - alpha);
      }}

      function evaluateSingleStatic(strategy, model, kv, grammar, draftK, acceptanceRate, batchSize, contextTokens) {{
        const usesSpec = Boolean(strategy.uses_speculation);
        let alphaEff = 0.0;
        let kEff = 0;
        let expectedAccepted = 1.0;
        if (usesSpec) {{
          const rawAlpha = acceptanceRate + Number(strategy.alpha_offset) - Number(grammar.acceptance_penalty);
          alphaEff = Math.max(0.15, Math.min(0.98, rawAlpha));
          kEff = draftK;
          expectedAccepted = expectedAcceptedStatic(alphaEff, kEff);
        }}

        const weightBytesPerParam = model.id === "405b" ? 1.0 : 2.0;
        const weightsGb = model.params_b * weightBytesPerParam;

        const kvElems = 2.0 * model.num_layers * model.num_kv_heads * model.head_dim * contextTokens * batchSize;
        const kvFp16Gb = (kvElems * 2.0) / 1e9;

        const baseRetention = Number(kv.retention_ratio);
        let effectiveRetention = baseRetention;
        if (strategy.id === "kv_eviction_h2o_spec") {{
          effectiveRetention = kv.id === "h2o_sink_eviction"
            ? baseRetention * 0.80
            : baseRetention * Number(strategy.kv_eviction_mult);
        }}

        const kvCacheGb = (kvElems * Number(kv.effective_bytes_per_elem) * effectiveRetention) / 1e9;
        const kvMemorySavingsPct = Math.max(0.0, (1.0 - (kvCacheGb / Math.max(kvFp16Gb, 1e-9))) * 100.0);
        const kvBandwidthSavingsPct = kvMemorySavingsPct;

        const totalHbmGb = weightsGb + kvCacheGb + (0.04 * model.params_b * model.tp_degree);
        const hbmUtilizationPct = (totalHbmGb / model.gpu_hbm_gb) * 100.0;
        const hbmOom = totalHbmGb > model.gpu_hbm_gb;

        const hbmBwGbS = Number(model.hbm_bw_gb_s);
        const computeTflops = Number(model.compute_tflops_fp16) * 0.50 * (model.id === "405b" ? 1.85 : 1.0);
        const dequantMult = 1.0 + Number(kv.dequant_overhead_frac);

        const bytesBaseGb = weightsGb + kvCacheGb;
        const tMemBaseMs = (bytesBaseGb / hbmBwGbS) * 1000.0 * dequantMult;

        const flopsLinearBase = 2.0 * model.params_b * 1e9 * batchSize;
        const flopsAttnBase = 4.0 * model.num_layers * model.hidden_size * contextTokens * effectiveRetention * batchSize;
        const flopsBase = flopsLinearBase + flopsAttnBase;
        const tCompBaseMs = (flopsBase / (computeTflops * 1e12)) * 1000.0;

        const tBaseGpuMs = Math.max(tMemBaseMs, tCompBaseMs) + 0.15 * Math.min(tMemBaseMs, tCompBaseMs) + 0.35;

        const grammarCpuMsPerTok = Number(grammar.cpu_mask_ms_per_tok) * (1.0 + 0.008 * batchSize);
        const tpotBaseMs = tBaseGpuMs + grammarCpuMsPerTok;
        const tpsBase = (batchSize * 1000.0) / tpotBaseMs;

        let tDraftMs = 0.0;
        let tMemVerifyMs = tMemBaseMs;
        let tCompVerifyMs = tCompBaseMs;
        let tVerifyGpuMs = tBaseGpuMs;
        let verifyComputeOverheadPct = 0.0;
        let tGrammarStepMs = grammarCpuMsPerTok;

        if (usesSpec) {{
          tDraftMs = kEff * (Number(strategy.draft_cost_ratio) * tBaseGpuMs + Number(strategy.draft_fixed_ms));
          const bytesVerifyGb = weightsGb + kvCacheGb * (1.0 + (kEff / Math.max(Number(contextTokens), 1.0)));
          tMemVerifyMs = (bytesVerifyGb / hbmBwGbS) * 1000.0 * dequantMult;
          tCompVerifyMs = tCompBaseMs * Number(kEff + 1) * (1.0 + Number(strategy.verify_tree_overhead));
          tVerifyGpuMs = Math.max(tMemVerifyMs, tCompVerifyMs) + 0.15 * Math.min(tMemVerifyMs, tCompVerifyMs) + 0.35;
          verifyComputeOverheadPct = ((tVerifyGpuMs - tBaseGpuMs) / Math.max(tBaseGpuMs, 1e-6)) * 100.0;
          tGrammarStepMs = grammarCpuMsPerTok * Number(kEff + 1);
        }}

        const tTotalStepMs = tDraftMs + tVerifyGpuMs + tGrammarStepMs;
        const tpotMs = tTotalStepMs / expectedAccepted;
        const effectiveTps = (batchSize * 1000.0) / tpotMs;
        const speedupVsBaseline = tpotBaseMs / tpotMs;

        const regime = tMemVerifyMs >= tCompVerifyMs ? "memory_bound" : "compute_bound";
        const arithmeticIntensity = (flopsBase * Number(kEff + 1)) / Math.max(bytesBaseGb * 1e9, 1.0);

        const prefillLinearFlops = 2.0 * model.params_b * 1e9 * contextTokens * batchSize;
        const prefillAttnFlops = 2.0 * model.num_layers * model.hidden_size * Number(contextTokens * contextTokens) * batchSize * 0.08;
        const ttftMs = ((prefillLinearFlops + prefillAttnFlops) / (computeTflops * 1e12)) * 1000.0 + Number(grammar.fsm_compile_ms) + (usesSpec ? 1.5 : 0.0);

        const costPerSecUsd = Number(model.gpu_hourly_usd) / 3600.0;
        const costPer1mUsd = costPerSecUsd * (1000000.0 / effectiveTps);
        const baselineCostPer1mUsd = costPerSecUsd * (1000000.0 / tpsBase);
        const costDeltaPct = ((costPer1mUsd - baselineCostPer1mUsd) / baselineCostPer1mUsd) * 100.0;

        const kvPplDelta = Number(kv.ppl_delta) + (
          strategy.id === "kv_eviction_h2o_spec" && kv.id !== "h2o_sink_eviction"
            ? Number(strategy.kv_eviction_ppl_delta)
            : 0.0
        );
        const rejectionSamplingLossless = Boolean(strategy.rejection_sampling_lossless);
        const exactDistributionPreserved = rejectionSamplingLossless && (kvPplDelta === 0.0);

        let verdictCode = "PASS";
        let verdictLabel = "PASS \u2014 Accelerated, HBM-Safe & 100% Schema-Valid";
        let passAll = true;
        if (hbmOom) {{
          verdictCode = "FAIL_HBM_OOM";
          verdictLabel = "FAIL \u2014 HBM Capacity Exceeded (Compress KV or Reduce Batch)";
          passAll = false;
        }} else if (usesSpec && speedupVsBaseline < 1.0) {{
          verdictCode = "WARN_COMPUTE_CROSSOVER";
          verdictLabel = "WARN \u2014 Compute-Bound Crossover (SpecDecode Slower Than Baseline)";
          passAll = true;
        }} else if (!grammar.constrained) {{
          verdictCode = "WARN_UNCONSTRAINED_SCHEMA";
          verdictLabel = "WARN \u2014 Unconstrained Freeform Output (Schema Violations Possible)";
          passAll = true;
        }}

        return {{
          strategy_id: strategy.id,
          strategy_name: strategy.name,
          strategy_short: strategy.short_label,
          target_model_id: model.id,
          kv_mode: kv.id,
          kv_short: kv.short_label,
          grammar_mode: grammar.id,
          grammar_short: grammar.short_label,
          uses_speculation: usesSpec,
          draft_k_effective: kEff,
          alpha_effective: round4(alphaEff),
          expected_accepted_tokens: round4(expectedAccepted),
          speedup_vs_baseline: round4(speedupVsBaseline),
          effective_tps: round2(effectiveTps),
          baseline_tps: round2(tpsBase),
          ttft_ms: round2(ttftMs),
          tpot_ms: round2(tpotMs),
          baseline_tpot_ms: round2(tpotBaseMs),
          draft_step_ms: round2(tDraftMs),
          verify_step_ms: round2(tVerifyGpuMs),
          verify_compute_overhead_pct: round2(verifyComputeOverheadPct),
          regime: regime,
          arithmetic_intensity: round2(arithmeticIntensity),
          weights_gb: round2(weightsGb),
          kv_fp16_gb: round2(kvFp16Gb),
          kv_cache_gb: round2(kvCacheGb),
          total_hbm_gb: round2(totalHbmGb),
          gpu_hbm_gb: round2(model.gpu_hbm_gb),
          hbm_utilization_pct: round2(hbmUtilizationPct),
          hbm_oom: hbmOom,
          kv_memory_savings_pct: round2(kvMemorySavingsPct),
          kv_bandwidth_savings_pct: round2(kvBandwidthSavingsPct),
          grammar_cpu_ms_per_tok: round4(grammarCpuMsPerTok),
          schema_validity_pct: round2(Number(grammar.schema_validity_pct)),
          schema_violation_rate_pct: round2(Number(grammar.schema_violation_rate_pct)),
          rejection_sampling_lossless: rejectionSamplingLossless,
          exact_distribution_preserved: exactDistributionPreserved,
          kv_ppl_delta: round4(kvPplDelta),
          cost_per_1m_usd: round4(costPer1mUsd),
          baseline_cost_per_1m_usd: round4(baselineCostPer1mUsd),
          cost_delta_pct: round2(costDeltaPct),
          verdict_code: verdictCode,
          verdict_label: verdictLabel,
          pass_all: passAll,
        }};
      }}

      function simulateSpecdecodeStatic(rawCfg) {{
        const cfg = Object.assign({{}}, DEFAULT_CONFIG, rawCfg || {{}});
        const strategy = STRATEGY_CATALOG[cfg.strategy_id] || STRATEGY_CATALOG[DEFAULT_CONFIG.strategy_id];
        const model = MODEL_CATALOG[cfg.target_model_id] || MODEL_CATALOG[DEFAULT_CONFIG.target_model_id];
        const kv = KV_MODE_CATALOG[cfg.kv_mode] || KV_MODE_CATALOG[DEFAULT_CONFIG.kv_mode];
        const grammar = GRAMMAR_CATALOG[cfg.grammar_mode] || GRAMMAR_CATALOG[DEFAULT_CONFIG.grammar_mode];
        const draftK = Number(cfg.draft_k);
        const acceptanceRate = Number(cfg.acceptance_rate);
        const batchSize = Number(cfg.batch_size);
        const contextTokens = Number(cfg.context_tokens);

        const primary = evaluateSingleStatic(strategy, model, kv, grammar, draftK, acceptanceRate, batchSize, contextTokens);
        const strategyComparison = STRATEGY_ORDER.map((sid) =>
          evaluateSingleStatic(STRATEGY_CATALOG[sid], model, kv, grammar, draftK, acceptanceRate, batchSize, contextTokens)
        );
        const kvComparison = KV_MODE_ORDER.map((kid) =>
          evaluateSingleStatic(strategy, model, KV_MODE_CATALOG[kid], grammar, draftK, acceptanceRate, batchSize, contextTokens)
        );
        const grammarComparison = GRAMMAR_ORDER.map((gid) =>
          evaluateSingleStatic(strategy, model, kv, GRAMMAR_CATALOG[gid], draftK, acceptanceRate, batchSize, contextTokens)
        );

        const alphaGrid = [0.35, 0.45, 0.55, 0.65, 0.75, 0.85, 0.95];
        const alphaCurves = {{}};
        STRATEGY_ORDER.forEach((sid) => {{
          alphaCurves[sid] = alphaGrid.map((a) => {{
            const pt = evaluateSingleStatic(STRATEGY_CATALOG[sid], model, kv, grammar, draftK, a, batchSize, contextTokens);
            return {{ alpha: a, speedup: pt.speedup_vs_baseline, expected_accepted: pt.expected_accepted_tokens }};
          }});
        }});

        return {{
          config: cfg,
          strategy: strategy,
          model: model,
          kv_mode: kv,
          grammar_mode: grammar,
          speculation: {{
            draft_k_effective: primary.draft_k_effective,
            alpha_effective: primary.alpha_effective,
            expected_accepted_tokens: primary.expected_accepted_tokens,
            speedup_vs_baseline: primary.speedup_vs_baseline,
            draft_step_ms: primary.draft_step_ms,
            verify_step_ms: primary.verify_step_ms,
            verify_compute_overhead_pct: primary.verify_compute_overhead_pct,
            regime: primary.regime,
            arithmetic_intensity: primary.arithmetic_intensity,
            rejection_sampling_lossless: primary.rejection_sampling_lossless,
            exact_distribution_preserved: primary.exact_distribution_preserved,
          }},
          latency_throughput: {{
            effective_tps: primary.effective_tps,
            baseline_tps: primary.baseline_tps,
            ttft_ms: primary.ttft_ms,
            tpot_ms: primary.tpot_ms,
            baseline_tpot_ms: primary.baseline_tpot_ms,
          }},
          kv_memory: {{
            weights_gb: primary.weights_gb,
            kv_fp16_gb: primary.kv_fp16_gb,
            kv_cache_gb: primary.kv_cache_gb,
            total_hbm_gb: primary.total_hbm_gb,
            gpu_hbm_gb: primary.gpu_hbm_gb,
            hbm_utilization_pct: primary.hbm_utilization_pct,
            hbm_oom: primary.hbm_oom,
            kv_memory_savings_pct: primary.kv_memory_savings_pct,
            kv_bandwidth_savings_pct: primary.kv_bandwidth_savings_pct,
            kv_ppl_delta: primary.kv_ppl_delta,
          }},
          grammar: {{
            grammar_cpu_ms_per_tok: primary.grammar_cpu_ms_per_tok,
            schema_validity_pct: primary.schema_validity_pct,
            schema_violation_rate_pct: primary.schema_violation_rate_pct,
            fsm_states: grammar.fsm_states,
          }},
          economics: {{
            cost_per_1m_usd: primary.cost_per_1m_usd,
            baseline_cost_per_1m_usd: primary.baseline_cost_per_1m_usd,
            cost_delta_pct: primary.cost_delta_pct,
          }},
          verdict: {{
            code: primary.verdict_code,
            label: primary.verdict_label,
            pass_all: primary.pass_all,
          }},
          strategy_comparison: strategyComparison,
          kv_comparison: kvComparison,
          grammar_comparison: grammarComparison,
          alpha_curves: alphaCurves,
          mode: "static_browser_simulator",
        }};
      }}

      function escHtml(s) {{
        return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
      }}

      function renderSpeedupSvg(sim) {{
        const w = 720, h = 290;
        const padL = 62, padR = 148, padT = 38, padB = 48;
        const plotW = w - padL - padR;
        const plotH = h - padT - padB;
        const curves = sim.alpha_curves;
        const activeSid = sim.strategy.id;
        const curAlpha = Number(sim.config.acceptance_rate);
        const curK = Number(sim.config.draft_k);
        const curSpeedup = Number(sim.speculation.speedup_vs_baseline);

        let maxY = Math.max(1.5, curSpeedup * 1.15);
        Object.values(curves).forEach((pts) => pts.forEach((p) => {{ maxY = Math.max(maxY, Number(p.speedup) * 1.12); }}));
        const minA = 0.35, maxA = 0.95;
        const sx = (a) => padL + ((Math.max(minA, Math.min(maxA, a)) - minA) / (maxA - minA)) * plotW;
        const sy = (sp) => padT + plotH - (sp / maxY) * plotH;

        const strokeMap = {{
          vanilla_autoregressive: ["var(--muted)", "4 4", 1.6],
          draft_target_spec: ["var(--mark-2)", "", 2.0],
          medusa_multihead: ["var(--mark-3)", "6 3", 2.0],
          eagle_feature_draft: ["var(--mark-1)", "", 2.2],
          kv_eviction_h2o_spec: ["var(--rust-dark)", "2 2", 2.0],
        }};

        const out = [
          `<svg class="sd-svg" id="sp-svg-speedup" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="Effective speedup versus acceptance rate across 5 speculative decoding strategies">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`
        ];

        for (let step = 0; step < 5; step++) {{
          const yv = maxY * (step / 4.0);
          const yy = sy(yv);
          out.push(`<line x1="${{padL}}" y1="${{yy.toFixed(1)}}" x2="${{padL + plotW}}" y2="${{yy.toFixed(1)}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{padL - 8}}" y="${{(yy + 3.5).toFixed(1)}}" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{yv.toFixed(1)}}x</text>`);
        }}
        [0.35, 0.50, 0.65, 0.80, 0.95].forEach((at) => {{
          const xx = sx(at);
          out.push(`<line x1="${{xx.toFixed(1)}}" y1="${{padT}}" x2="${{xx.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{xx.toFixed(1)}}" y="${{padT + plotH + 16}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{at.toFixed(2)}}</text>`);
        }});

        const yOne = sy(1.0);
        out.push(`<line x1="${{padL}}" y1="${{yOne.toFixed(1)}}" x2="${{padL + plotW}}" y2="${{yOne.toFixed(1)}}" stroke="var(--hold)" stroke-width="1.3" stroke-dasharray="5 3"/>`);
        out.push(`<line x1="${{padL}}" y1="${{padT}}" x2="${{padL}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        out.push(`<line x1="${{padL}}" y1="${{padT + plotH}}" x2="${{padL + plotW}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);

        STRATEGY_ORDER.forEach((sid, idx) => {{
          const pts = curves[sid];
          const isActive = sid === activeSid;
          const [baseStroke, dash, baseW] = strokeMap[sid];
          const stroke = isActive ? "var(--rust)" : baseStroke;
          const sw = isActive ? 3.0 : baseW;
          const dashAttr = (dash && !isActive) ? ` stroke-dasharray="${{dash}}"` : "";
          const polyPts = pts.map((p) => `${{sx(Number(p.alpha)).toFixed(1)}},${{sy(Number(p.speedup)).toFixed(1)}}`).join(" ");
          out.push(`<polyline fill="none" stroke="${{stroke}}" stroke-width="${{sw.toFixed(1)}}"${{dashAttr}} points="${{polyPts}}"/>`);
          const ly = padT + 16 + idx * 28;
          const lx = padL + plotW + 14;
          out.push(`<line x1="${{lx}}" y1="${{ly}}" x2="${{lx + 18}}" y2="${{ly}}" stroke="${{stroke}}" stroke-width="${{sw.toFixed(1)}}"${{dashAttr}}/>`);
          out.push(`<text x="${{lx + 24}}" y="${{ly + 4}}" fill="${{isActive ? "var(--rust)" : "var(--ink)"}}" font-family="var(--font-label)" font-size="10.5" font-weight="${{isActive ? "700" : "500"}}">${{escHtml(STRATEGY_CATALOG[sid].short_label)}}</text>`);
        }});

        const cx = sx(curAlpha);
        const cy = sy(curSpeedup);
        out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="10" fill="none" stroke="var(--rust)" stroke-width="2" stroke-dasharray="3 2"/>`);
        out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="5.5" fill="var(--rust)" stroke="var(--paper)" stroke-width="1.5"/>`);
        const lblAnchor = cx > padL + plotW - 95 ? "end" : "start";
        const lblDx = lblAnchor === "end" ? -12 : 12;
        const lblY = Math.max(padT + 14, cy - 10);
        out.push(`<text x="${{(cx + lblDx).toFixed(1)}}" y="${{lblY.toFixed(1)}}" text-anchor="${{lblAnchor}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="700">${{curSpeedup.toFixed(2)}}x (k=${{curK}}, \u03b1=${{curAlpha.toFixed(2)}})</text>`);

        out.push(`<text x="${{(padL + plotW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Draft Token Acceptance Rate (\u03b1) at Speculation Depth k = ${{curK}}</text>`);
        out.push(`<text x="16" y="${{(padT + plotH / 2).toFixed(1)}}" text-anchor="middle" transform="rotate(-90 16 ${{(padT + plotH / 2).toFixed(1)}})" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Speedup vs. Autoregressive (x)</text>`);
        out.push(`<text x="${{padL}}" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">${{escHtml(sim.model.short_label)}} \u00b7 Batch=${{sim.config.batch_size}} \u00b7 Regime: ${{escHtml(sim.speculation.regime)}}</text>`);
        out.push("</svg>");
        return out.join("");
      }}

      function renderKvGrammarSvg(sim) {{
        const w = 720, h = 250;
        const panelGap = 28;
        const leftX0 = 96, leftW = 210;
        const rightX0 = leftX0 + leftW + panelGap + 84, rightW = 195;
        const padT = 44, padB = 34;
        const plotH = h - padT - padB;
        const kvRows = sim.kv_comparison;
        const gramRows = sim.grammar_comparison;
        const activeKv = sim.kv_mode.id;
        const activeGram = sim.grammar_mode.id;

        const maxKv = Math.max(1.0, ...kvRows.map((r) => Number(r.kv_cache_gb) * 1.15));
        const maxGram = Math.max(0.25, ...gramRows.map((r) => Number(r.grammar_cpu_ms_per_tok) * 1.25));

        const out = [
          `<svg class="sd-svg" id="sp-svg-kv-grammar" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="KV-cache footprint across 4 compression modes and grammar FSM CPU overhead across 4 grammar modes">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`,
          `<text x="${{leftX0}}" y="24" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="700">KV-Cache HBM Footprint (GB) \u00b7 ${{Number(sim.config.context_tokens).toLocaleString()}} tok</text>`,
          `<text x="${{rightX0}}" y="24" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="700">Grammar FSM CPU Mask (ms/tok)</text>`
        ];

        const kvRowH = plotH / Math.max(1, kvRows.length);
        const barH = Math.min(22.0, kvRowH * 0.58);
        out.push(`<line x1="${{leftX0}}" y1="${{padT}}" x2="${{leftX0}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        kvRows.forEach((r, idx) => {{
          const cy = padT + idx * kvRowH + kvRowH / 2.0;
          const y0 = cy - barH / 2.0;
          const gb = Number(r.kv_cache_gb);
          const isActive = r.kv_mode === activeKv;
          const bw = (gb / maxKv) * leftW;
          const fill = isActive ? "var(--rust)" : "var(--mark-2)";
          out.push(`<text x="${{leftX0 - 8}}" y="${{(cy + 4).toFixed(1)}}" text-anchor="end" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="${{isActive ? "700" : "500"}}">${{escHtml(r.kv_short)}}</text>`);
          out.push(`<rect x="${{leftX0}}" y="${{y0.toFixed(1)}}" width="${{Math.max(2.0, bw).toFixed(1)}}" height="${{barH.toFixed(1)}}" rx="3" fill="${{fill}}"/>`);
          out.push(`<text x="${{(leftX0 + bw + 6).toFixed(1)}}" y="${{(cy + 4).toFixed(1)}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10" font-weight="${{isActive ? "700" : "500"}}">${{gb.toFixed(2)}} GB (-${{Number(r.kv_memory_savings_pct).toFixed(0)}}%)</text>`);
        }});

        const divX = leftX0 + leftW + panelGap + 6;
        out.push(`<line x1="${{divX}}" y1="${{padT - 10}}" x2="${{divX}}" y2="${{padT + plotH + 10}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="3 3"/>`);

        const gramRowH = plotH / Math.max(1, gramRows.length);
        out.push(`<line x1="${{rightX0}}" y1="${{padT}}" x2="${{rightX0}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        gramRows.forEach((r, idx) => {{
          const cy = padT + idx * gramRowH + gramRowH / 2.0;
          const y0 = cy - barH / 2.0;
          const ms = Number(r.grammar_cpu_ms_per_tok);
          const isActive = r.grammar_mode === activeGram;
          const bw = ms > 0.0 ? (ms / maxGram) * rightW : 0.0;
          const fill = isActive ? "var(--rust)" : "var(--mark-1)";
          out.push(`<text x="${{rightX0 - 8}}" y="${{(cy + 4).toFixed(1)}}" text-anchor="end" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="${{isActive ? "700" : "500"}}">${{escHtml(r.grammar_short)}}</text>`);
          if (ms <= 0.0) {{
            out.push(`<text x="${{rightX0 + 6}}" y="${{(cy + 4).toFixed(1)}}" fill="var(--hold)" font-family="var(--font-label)" font-size="10" font-weight="700">0.00 ms (${{Number(r.schema_validity_pct).toFixed(0)}}% valid)</text>`);
          }} else {{
            out.push(`<rect x="${{rightX0}}" y="${{y0.toFixed(1)}}" width="${{Math.max(3.0, bw).toFixed(1)}}" height="${{barH.toFixed(1)}}" rx="3" fill="${{fill}}"/>`);
            out.push(`<text x="${{(rightX0 + bw + 6).toFixed(1)}}" y="${{(cy + 4).toFixed(1)}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10" font-weight="${{isActive ? "700" : "500"}}">${{ms.toFixed(2)}} ms (100% valid)</text>`);
          }}
        }});

        out.push(`<text x="${{(leftX0 + leftW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">Lower GB = Less HBM Bandwidth Read</text>`);
        out.push(`<text x="${{(rightX0 + rightW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">CPU Bitmask Latency vs. Schema Validity</text>`);
        out.push("</svg>");
        return out.join("");
      }}

      function readConfig() {{
        return {{
          strategy_id: document.getElementById("sp-strategy").value,
          target_model_id: document.getElementById("sp-model").value,
          kv_mode: document.getElementById("sp-kv").value,
          grammar_mode: document.getElementById("sp-grammar").value,
          draft_k: Number(document.getElementById("sp-k").value),
          acceptance_rate: Number(document.getElementById("sp-alpha").value),
          batch_size: Number(document.getElementById("sp-batch").value),
          context_tokens: Number(document.getElementById("sp-ctx").value),
        }};
      }}

      function syncLabels(cfg) {{
        document.getElementById("sp-k-val").textContent = String(cfg.draft_k);
        document.getElementById("sp-alpha-val").textContent = cfg.acceptance_rate.toFixed(2);
        document.getElementById("sp-batch-val").textContent = String(cfg.batch_size);
        document.getElementById("sp-ctx-val").textContent = cfg.context_tokens.toLocaleString();
      }}

      function applyResult(res) {{
        const spec = res.speculation;
        const lat = res.latency_throughput;
        const kvm = res.kv_memory;
        const gram = res.grammar;
        const econ = res.economics;
        const verd = res.verdict;

        const banner = document.getElementById("sp-banner");
        banner.className = verd.pass_all ? "sp-banner sp-banner--ok" : "sp-banner sp-banner--warn";
        banner.innerHTML =
          `<strong>${{escHtml(verd.label)}}</strong> \u2014 ` +
          `${{escHtml(res.strategy.name)}} on ${{escHtml(res.model.short_label)}} achieves ` +
          `${{Number(spec.speedup_vs_baseline).toFixed(2)}}x speedup (${{Number(spec.expected_accepted_tokens).toFixed(2)}} tok/verify, ${{escHtml(spec.regime)}}).`;

        document.getElementById("sp-m-speedup").textContent = Number(spec.speedup_vs_baseline).toFixed(2) + "x";
        document.getElementById("sp-m-speedup-sub").textContent =
          `E[acc]=${{Number(spec.expected_accepted_tokens).toFixed(2)}} tok/step (${{spec.regime}})`;
        document.getElementById("sp-m-tps").textContent = Number(lat.effective_tps).toFixed(1) + " tok/s";
        document.getElementById("sp-m-tps-sub").textContent =
          `TPOT ${{Number(lat.tpot_ms).toFixed(2)}} ms \u00b7 TTFT ${{Number(lat.ttft_ms).toFixed(0)}} ms`;
        document.getElementById("sp-m-kv").textContent = Number(kvm.kv_cache_gb).toFixed(2) + " GB";
        document.getElementById("sp-m-kv-sub").textContent =
          `Saves ${{Number(kvm.kv_memory_savings_pct).toFixed(1)}}% BW \u00b7 HBM ${{Number(kvm.hbm_utilization_pct).toFixed(1)}}%`;
        document.getElementById("sp-m-gram").textContent = Number(gram.schema_validity_pct).toFixed(0) + "% valid";
        document.getElementById("sp-m-gram-sub").textContent =
          `CPU mask ${{Number(gram.grammar_cpu_ms_per_tok).toFixed(3)}} ms/tok (${{Number(gram.schema_violation_rate_pct).toFixed(0)}}% viol)`;
        const ovSign = Number(spec.verify_compute_overhead_pct) >= 0 ? "+" : "";
        document.getElementById("sp-m-verify").textContent = ovSign + Number(spec.verify_compute_overhead_pct).toFixed(1) + "%";
        document.getElementById("sp-m-verify-sub").textContent =
          `Draft ${{Number(spec.draft_step_ms).toFixed(2)}} ms + Verify ${{Number(spec.verify_step_ms).toFixed(2)}} ms`;
        document.getElementById("sp-m-cost").textContent = "$" + Number(econ.cost_per_1m_usd).toFixed(2);
        const cSign = Number(econ.cost_delta_pct) >= 0 ? "+" : "";
        document.getElementById("sp-m-cost-sub").textContent =
          `Delta ${{cSign}}${{Number(econ.cost_delta_pct).toFixed(1)}}% vs. Vanilla AR`;

        document.getElementById("sp-speedup-host").innerHTML = renderSpeedupSvg(res);
        document.getElementById("sp-kv-gram-host").innerHTML = renderKvGrammarSvg(res);
      }}

      function runSimulation() {{
        const cfg = readConfig();
        syncLabels(cfg);
        if (liveMode) {{
          fetch("/api/specdecode/simulate", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(cfg),
          }})
            .then((r) => (r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status))))
            .then((data) => applyResult(data))
            .catch(() => applyResult(simulateSpecdecodeStatic(cfg)));
        }} else {{
          applyResult(simulateSpecdecodeStatic(cfg));
        }}
      }}

      ["sp-strategy", "sp-model", "sp-kv", "sp-grammar", "sp-k", "sp-alpha", "sp-batch", "sp-ctx"].forEach((id) => {{
        const el = document.getElementById(id);
        if (el) {{
          el.addEventListener("input", runSimulation);
          el.addEventListener("change", runSimulation);
        }}
      }});

      document.querySelectorAll(".sp-presets .sp-btn").forEach((btn) => {{
        btn.addEventListener("click", () => {{
          document.querySelectorAll(".sp-presets .sp-btn").forEach((b) => b.classList.remove("sp-btn--primary"));
          btn.classList.add("sp-btn--primary");
          document.getElementById("sp-strategy").value = btn.dataset.strategy;
          document.getElementById("sp-model").value = btn.dataset.model;
          document.getElementById("sp-kv").value = btn.dataset.kv;
          document.getElementById("sp-grammar").value = btn.dataset.grammar;
          document.getElementById("sp-k").value = btn.dataset.k;
          document.getElementById("sp-alpha").value = btn.dataset.alpha;
          document.getElementById("sp-batch").value = btn.dataset.batch;
          document.getElementById("sp-ctx").value = btn.dataset.ctx;
          runSimulation();
        }});
      }});

      fetch("runtime-mode.json")
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          const badge = document.getElementById("sp-mode-badge");
          const note = document.getElementById("sp-mode-note");
          if (badge) badge.textContent = liveMode ? "LIVE API" : "STATIC JS";
          if (note) {{
            note.textContent = liveMode
              ? "Connected to local Python backend (POST /api/specdecode/simulate)."
              : "Running deterministic Python-parity simulator directly in your browser (zero server dependency).";
          }}
        }})
        .catch(() => {{
          liveMode = false;
          const badge = document.getElementById("sp-mode-badge");
          const note = document.getElementById("sp-mode-note");
          if (badge) badge.textContent = "STATIC JS";
          if (note) {{
            note.textContent = "Running deterministic Python-parity simulator directly in your browser (zero server dependency).";
          }}
        }});
    }})();
    </script>
    """
    return body, extra_style


def build_specdecode_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the Speculative Decoding Lab page using build_site.page_shell."""
    body, extra_style = _build_specdecode_body_and_style(receipt=receipt)
    return page_shell(
        "Speculative Decoding, KV-Cache Compression & Constrained Grammar Engine Lab",
        "specdecode-lab",
        body,
        extra_style=extra_style,
    )


def render_specdecode_page(
    nav_fn: Callable[..., str],
    footer_fn: Callable[..., str],
    *,
    receipt: dict[str, Any] | None = None,
) -> str:
    """Render the complete self-contained Speculative Decoding Lab HTML page."""
    body, extra_style = _build_specdecode_body_and_style(receipt=receipt)
    try:
        nav_html = nav_fn("specdecode-lab")
    except TypeError:
        nav_html = nav_fn()
    footer_html = footer_fn()
    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8"/>\n'
        '  <meta name="viewport" content="width=device-width,initial-scale=1"/>\n'
        "  <title>Speculative Decoding, KV-Cache Compression &amp; Constrained Grammar Engine Lab</title>\n"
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
