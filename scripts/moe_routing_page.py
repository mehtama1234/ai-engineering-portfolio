"""Interactive Mixture-of-Experts (MoE) Routing, All-to-All Dispatch & Expert Load-Balancing Lab page renderer.

Self-contained static + live-API dual-mode workbench:
  - Server-renders 2 theme-aware inline SVGs using ONLY site/kit/tokens.css
    variables (zero hardcoded hex colors, zero external CDN assets):
      (a) All-to-All Latency (ms) & Effective MFU (%) across EP Degree 1..64
      (b) Expert Load Imbalance Ratio vs. Dropped-Token Rate (%) across 5 strategies
  - Includes plain-language Everyday Mental Model and 5-Rung Why-Ladder.
  - Probes runtime-mode.json first: on live workbench_server.py calls
    POST /api/moe-routing/simulate; on static GitHub Pages runs an exact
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

from ai_jobs.moe_routing_lab import (
    DEFAULT_CONFIG,
    INTERCONNECT_CATALOG,
    INTERCONNECT_ORDER,
    SKEW_CATALOG,
    SKEW_ORDER,
    STRATEGY_CATALOG,
    STRATEGY_ORDER,
    load_or_run_receipt,
    simulate_moe_routing,
)


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def _fmt_toks(tokens: int) -> str:
    if tokens >= 1024 and tokens % 1024 == 0:
        return f"{tokens // 1024}k"
    return f"{tokens:,}"


def _render_ep_scaling_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware All-to-All Latency & Effective MFU across EP Degree 1..64 SVG."""
    w, h = 720, 290
    pad_t, pad_b = 44, 48
    plot_h = h - pad_t - pad_b
    left_x0, left_w = 58, 260
    right_x0, right_w = 396, 200
    leg_x = right_x0 + right_w + 14

    curves = sim["ep_curves"]
    active_iid = sim["interconnect"]["id"]
    cur_ep = int(sim["config"]["ep_degree"])
    cur_lat = float(sim["perf_metrics"]["all_to_all_ms"])
    cur_mfu = float(sim["perf_metrics"]["effective_mfu_pct"])

    all_lats = [float(p["all_to_all_ms"]) for pts in curves.values() for p in pts]
    max_lat = max([2.0] + [v * 1.15 for v in all_lats])

    ep_ticks = (1, 2, 4, 8, 16, 32, 64)
    max_log_ep = math.log2(64.0)

    def sx_left(ep_val: float) -> float:
        clamped = max(1.0, min(64.0, ep_val))
        return left_x0 + (math.log2(clamped) / max_log_ep) * left_w

    def sy_lat(lat_val: float) -> float:
        ratio = max(0.0, min(1.0, lat_val / max_lat))
        return pad_t + plot_h - ratio * plot_h

    def sx_right(ep_val: float) -> float:
        clamped = max(1.0, min(64.0, ep_val))
        return right_x0 + (math.log2(clamped) / max_log_ep) * right_w

    def sy_mfu(mfu_val: float) -> float:
        ratio = max(0.0, min(1.0, mfu_val / 100.0))
        return pad_t + plot_h - ratio * plot_h

    stroke_map = {
        "nvlink5_b200_72": ("var(--mark-1)", "", 2.2),
        "nvlink4_h100_8": ("var(--mark-2)", "6 3", 2.0),
        "infiniband_ndr_400g": ("var(--mark-3)", "4 3", 2.0),
        "roce_v2_200g": ("var(--hold)", "2 2", 2.2),
    }

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="moe-svg-ep" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="All-to-All network latency in milliseconds and Effective MFU percentage across Expert Parallelism degrees 1 to 64">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
        (
            f'<text x="{left_x0}" y="24" fill="var(--ink)" font-family="var(--font-label)" '
            f'font-size="11" font-weight="700">All-to-All Dispatch+Combine (ms)</text>'
        ),
        (
            f'<text x="{right_x0}" y="24" fill="var(--ink)" font-family="var(--font-label)" '
            f'font-size="11" font-weight="700">Effective MFU (% of Peak)</text>'
        ),
    ]

    # Horizontal gridlines for both panels
    for frac in (0.0, 0.25, 0.5, 0.75, 1.0):
        yy = pad_t + plot_h - frac * plot_h
        lat_lbl = f"{max_lat * frac:.1f}"
        mfu_lbl = f"{int(round(100 * frac))}%"
        parts.append(
            f'<line x1="{left_x0}" y1="{yy:.1f}" x2="{left_x0 + left_w}" y2="{yy:.1f}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{left_x0 - 7}" y="{yy + 3.5:.1f}" text-anchor="end" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="9.5">{lat_lbl}</text>'
        )
        parts.append(
            f'<line x1="{right_x0}" y1="{yy:.1f}" x2="{right_x0 + right_w}" y2="{yy:.1f}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{right_x0 - 7}" y="{yy + 3.5:.1f}" text-anchor="end" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="9.5">{mfu_lbl}</text>'
        )

    # Vertical gridlines (EP 1..64)
    for ep_t in ep_ticks:
        xl = sx_left(float(ep_t))
        xr = sx_right(float(ep_t))
        parts.append(
            f'<line x1="{xl:.1f}" y1="{pad_t}" x2="{xl:.1f}" y2="{pad_t + plot_h}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{xl:.1f}" y="{pad_t + plot_h + 15}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10">{ep_t}</text>'
        )
        parts.append(
            f'<line x1="{xr:.1f}" y1="{pad_t}" x2="{xr:.1f}" y2="{pad_t + plot_h}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{xr:.1f}" y="{pad_t + plot_h + 15}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10">{ep_t}</text>'
        )

    # Axes
    parts.append(
        f'<line x1="{left_x0}" y1="{pad_t}" x2="{left_x0}" y2="{pad_t + plot_h}" stroke="var(--line-strong)" stroke-width="1.5"/>'
    )
    parts.append(
        f'<line x1="{left_x0}" y1="{pad_t + plot_h}" x2="{left_x0 + left_w}" y2="{pad_t + plot_h}" stroke="var(--line-strong)" stroke-width="1.5"/>'
    )
    parts.append(
        f'<line x1="{right_x0}" y1="{pad_t}" x2="{right_x0}" y2="{pad_t + plot_h}" stroke="var(--line-strong)" stroke-width="1.5"/>'
    )
    parts.append(
        f'<line x1="{right_x0}" y1="{pad_t + plot_h}" x2="{right_x0 + right_w}" y2="{pad_t + plot_h}" stroke="var(--line-strong)" stroke-width="1.5"/>'
    )

    # Polylines & legend
    for idx, iid in enumerate(INTERCONNECT_ORDER):
        pts = curves[iid]
        is_active = iid == active_iid
        base_stroke, dash, base_w = stroke_map[iid]
        stroke = "var(--rust)" if is_active else base_stroke
        sw = 3.0 if is_active else base_w
        dash_attr = f' stroke-dasharray="{dash}"' if (dash and not is_active) else ""

        lat_pts = " ".join(
            f"{sx_left(float(p['ep_degree'])):.1f},{sy_lat(float(p['all_to_all_ms'])):.1f}" for p in pts
        )
        mfu_pts = " ".join(
            f"{sx_right(float(p['ep_degree'])):.1f},{sy_mfu(float(p['effective_mfu_pct'])):.1f}" for p in pts
        )
        parts.append(
            f'<polyline fill="none" stroke="{stroke}" stroke-width="{sw:.1f}"{dash_attr} points="{lat_pts}"/>'
        )
        parts.append(
            f'<polyline fill="none" stroke="{stroke}" stroke-width="{sw:.1f}"{dash_attr} points="{mfu_pts}"/>'
        )

        ly = pad_t + 18 + idx * 34
        parts.append(
            f'<line x1="{leg_x}" y1="{ly}" x2="{leg_x + 14}" y2="{ly}" stroke="{stroke}" stroke-width="{sw:.1f}"{dash_attr}/>'
        )
        parts.append(
            f'<text x="{leg_x + 19}" y="{ly + 4}" fill="{"var(--rust)" if is_active else "var(--ink)"}" '
            f'font-family="var(--font-label)" font-size="9.5" font-weight="{"700" if is_active else "500"}">'
            f'{_esc(INTERCONNECT_CATALOG[iid]["short_label"])}</text>'
        )

    # Operating point markers
    cxl = sx_left(float(cur_ep))
    cyl = sy_lat(cur_lat)
    cxr = sx_right(float(cur_ep))
    cyr = sy_mfu(cur_mfu)
    parts.append(
        f'<circle cx="{cxl:.1f}" cy="{cyl:.1f}" r="5.5" fill="var(--rust)" stroke="var(--paper)" stroke-width="1.5"/>'
    )
    parts.append(
        f'<circle cx="{cxr:.1f}" cy="{cyr:.1f}" r="5.5" fill="var(--rust)" stroke="var(--paper)" stroke-width="1.5"/>'
    )
    lbl_l_anchor = "end" if cxl > left_x0 + left_w - 80 else "start"
    lbl_l_dx = -9 if lbl_l_anchor == "end" else 9
    parts.append(
        f'<text x="{cxl + lbl_l_dx:.1f}" y="{max(pad_t + 12, cyl - 8):.1f}" text-anchor="{lbl_l_anchor}" '
        f'fill="var(--ink)" font-family="var(--font-label)" font-size="10" font-weight="700">'
        f'{cur_lat:.2f} ms @ EP={cur_ep}</text>'
    )
    lbl_r_anchor = "end" if cxr > right_x0 + right_w - 70 else "start"
    lbl_r_dx = -9 if lbl_r_anchor == "end" else 9
    parts.append(
        f'<text x="{cxr + lbl_r_dx:.1f}" y="{max(pad_t + 12, cyr - 8):.1f}" text-anchor="{lbl_r_anchor}" '
        f'fill="var(--ink)" font-family="var(--font-label)" font-size="10" font-weight="700">'
        f'{cur_mfu:.1f}% MFU</text>'
    )

    parts.append(
        f'<text x="{left_x0 + left_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5" font-weight="600">'
        f'EP Degree (Log2 Scale: 1..64 GPUs)</text>'
    )
    parts.append(
        f'<text x="{right_x0 + right_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5" font-weight="600">'
        f'EP Degree (Strategy: {_esc(sim["strategy"]["short_label"])})</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _render_imbalance_drop_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware Expert Load Imbalance vs. Dropped-Token Rate across 5 strategies SVG."""
    w, h = 720, 260
    panel_gap = 26
    left_x0, left_w = 114, 200
    right_x0, right_w = left_x0 + left_w + panel_gap + 74, 195
    pad_t, pad_b = 44, 34
    plot_h = h - pad_t - pad_b

    rows = sim["strategy_comparison"]
    active_sid = sim["strategy"]["id"]
    max_imb = max([2.0] + [float(r["load_imbalance_ratio"]) * 1.15 for r in rows])
    max_drop = max([12.0] + [float(r["dropped_token_pct"]) * 1.18 for r in rows])

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="moe-svg-balance" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="Max to mean expert load imbalance ratio and dropped token rate percentage across 5 MoE strategies">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
        (
            f'<text x="{left_x0}" y="24" fill="var(--ink)" font-family="var(--font-label)" '
            f'font-size="11" font-weight="700">Max / Mean Expert Load Imbalance (1.0x = Ideal)</text>'
        ),
        (
            f'<text x="{right_x0}" y="24" fill="var(--ink)" font-family="var(--font-label)" '
            f'font-size="11" font-weight="700">Dropped-Token Rate (%)</text>'
        ),
    ]

    row_h = plot_h / max(1, len(rows))
    bar_h = min(22.0, row_h * 0.58)

    # Left panel: Load Imbalance Ratio
    parts.append(
        f'<line x1="{left_x0}" y1="{pad_t}" x2="{left_x0}" y2="{pad_t + plot_h}" '
        f'stroke="var(--line-strong)" stroke-width="1.5"/>'
    )
    # 1.0x reference line
    ref_x = left_x0 + (1.0 / max_imb) * left_w
    parts.append(
        f'<line x1="{ref_x:.1f}" y1="{pad_t}" x2="{ref_x:.1f}" y2="{pad_t + plot_h}" '
        f'stroke="var(--muted)" stroke-width="1" stroke-dasharray="3 2"/>'
    )
    for idx, r in enumerate(rows):
        cy = pad_t + idx * row_h + row_h / 2.0
        y0 = cy - bar_h / 2.0
        imb = float(r["load_imbalance_ratio"])
        is_active = r["strategy_id"] == active_sid
        bw = (imb / max_imb) * left_w
        fill = (
            "var(--rust)"
            if is_active
            else ("var(--hold)" if imb >= 2.0 else "var(--mark-2)")
        )
        parts.append(
            f'<text x="{left_x0 - 8}" y="{cy + 4:.1f}" text-anchor="end" '
            f'fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" '
            f'font-weight="{"700" if is_active else "500"}">{_esc(r["strategy_short"])}</text>'
        )
        parts.append(
            f'<rect x="{left_x0}" y="{y0:.1f}" width="{max(3.0, bw):.1f}" height="{bar_h:.1f}" '
            f'rx="3" fill="{fill}"/>'
        )
        parts.append(
            f'<text x="{left_x0 + bw + 6:.1f}" y="{cy + 4:.1f}" fill="var(--ink)" '
            f'font-family="var(--font-label)" font-size="10" '
            f'font-weight="{"700" if is_active else "500"}">{imb:.2f}x</text>'
        )

    # Divider
    div_x = left_x0 + left_w + panel_gap + 10
    parts.append(
        f'<line x1="{div_x}" y1="{pad_t - 10}" x2="{div_x}" y2="{pad_t + plot_h + 10}" '
        f'stroke="var(--line)" stroke-width="1" stroke-dasharray="3 3"/>'
    )

    # Right panel: Dropped-Token Rate (%)
    parts.append(
        f'<line x1="{right_x0}" y1="{pad_t}" x2="{right_x0}" y2="{pad_t + plot_h}" '
        f'stroke="var(--line-strong)" stroke-width="1.5"/>'
    )
    for idx, r in enumerate(rows):
        cy = pad_t + idx * row_h + row_h / 2.0
        y0 = cy - bar_h / 2.0
        drop = float(r["dropped_token_pct"])
        is_active = r["strategy_id"] == active_sid
        bw = (drop / max_drop) * right_w
        fill = (
            "var(--rust)"
            if is_active
            else ("var(--hold)" if drop >= 5.0 else "var(--mark-1)")
        )
        parts.append(
            f'<text x="{right_x0 - 8}" y="{cy + 4:.1f}" text-anchor="end" '
            f'fill="var(--ink)" font-family="var(--font-label)" font-size="10" '
            f'font-weight="{"700" if is_active else "500"}">{r["effective_mfu_pct"]:.1f}% MFU</text>'
        )
        parts.append(
            f'<rect x="{right_x0}" y="{y0:.1f}" width="{max(2.0, bw):.1f}" height="{bar_h:.1f}" '
            f'rx="3" fill="{fill}"/>'
        )
        parts.append(
            f'<text x="{right_x0 + max(2.0, bw) + 6:.1f}" y="{cy + 4:.1f}" fill="var(--ink)" '
            f'font-family="var(--font-label)" font-size="10" '
            f'font-weight="{"700" if is_active else "500"}">{drop:.2f}%</text>'
        )

    parts.append(
        f'<text x="{left_x0 + left_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">'
        f'Skew: {_esc(sim["skew"]["short_label"])} &middot; CF={sim["config"]["capacity_factor"]:.2f}</text>'
    )
    parts.append(
        f'<text x="{right_x0 + right_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">'
        f'Lower Drop % = Higher Token Fidelity</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _build_moe_routing_body_and_style(receipt: dict[str, Any] | None = None) -> tuple[str, str]:
    """Return (body_html, extra_style) for the MoE Routing & Load-Balancing Lab page."""
    receipt_data = receipt if receipt is not None else load_or_run_receipt()
    default_sim = receipt_data.get("default_simulation") or simulate_moe_routing(DEFAULT_CONFIG)
    benchmarks = receipt_data.get("benchmarks") or []
    invariants = receipt_data.get("invariants") or []
    inv_passed = int(receipt_data.get("invariants_passed", 0))
    inv_total = int(receipt_data.get("invariants_total", 8))
    receipt_sig = str(receipt_data.get("signature", "unverified"))

    payload_json_safe = json.dumps(
        {
            "strategies": STRATEGY_CATALOG,
            "interconnects": INTERCONNECT_CATALOG,
            "skew_profiles": SKEW_CATALOG,
            "strategy_order": list(STRATEGY_ORDER),
            "interconnect_order": list(INTERCONNECT_ORDER),
            "skew_order": list(SKEW_ORDER),
            "default_config": DEFAULT_CONFIG,
        }
    ).replace("</", "<\\/")

    preset_defs = [
        ("shared_plus_routed_deepseek_ep", "nvlink5_b200_72", "domain_skew_code_math", 64, 2, 1.25, 8, 32768, "NVL72 Shared+DualPipe"),
        ("dense_baseline", "nvlink5_b200_72", "balanced_pretrain", 64, 2, 1.25, 8, 32768, "NVL72 Dense Baseline"),
        ("top2_aux_loss_ep", "nvlink4_h100_8", "domain_skew_code_math", 64, 2, 1.25, 8, 32768, "H100 Top-2 AuxLoss"),
        ("aux_loss_free_bias_ep", "infiniband_ndr_400g", "multilingual_tail_burst", 64, 2, 1.25, 16, 32768, "IB NDR Aux-Free EP=16"),
        ("expert_choice_routing", "nvlink5_b200_72", "hot_expert_collapse", 128, 4, 1.25, 32, 32768, "Expert-Choice Collapse"),
        ("top2_aux_loss_ep", "roce_v2_200g", "hot_expert_collapse", 64, 2, 1.25, 32, 32768, "RoCEv2 Collapse FAIL"),
    ]
    preset_buttons = "".join(
        f'<button type="button" class="moe-btn{" moe-btn--primary" if (sid == DEFAULT_CONFIG["strategy_id"] and iid == DEFAULT_CONFIG["interconnect_id"] and skid == DEFAULT_CONFIG["skew_profile"]) else ""}" '
        f'data-strategy="{_esc(sid)}" data-interconnect="{_esc(iid)}" data-skew="{_esc(skid)}" '
        f'data-experts="{ne}" data-k="{k}" data-cf="{cf}" data-ep="{ep}" data-toks="{toks}">{_esc(lbl)}</button>'
        for sid, iid, skid, ne, k, cf, ep, toks, lbl in preset_defs
    )

    strategy_options = "".join(
        f'<option value="{_esc(sid)}"{" selected" if sid == DEFAULT_CONFIG["strategy_id"] else ""}>{_esc(STRATEGY_CATALOG[sid]["name"])}</option>'
        for sid in STRATEGY_ORDER
    )
    interconnect_options = "".join(
        f'<option value="{_esc(iid)}"{" selected" if iid == DEFAULT_CONFIG["interconnect_id"] else ""}>{_esc(INTERCONNECT_CATALOG[iid]["name"])}</option>'
        for iid in INTERCONNECT_ORDER
    )
    skew_options = "".join(
        f'<option value="{_esc(skid)}"{" selected" if skid == DEFAULT_CONFIG["skew_profile"] else ""}>{_esc(SKEW_CATALOG[skid]["name"])}</option>'
        for skid in SKEW_ORDER
    )

    bench_rows = "".join(
        f"<tr>"
        f"<td><strong>{_esc(b['strategy_name'])}</strong></td>"
        f"<td>{_esc(b['interconnect_name'])}</td>"
        f"<td>{_esc(b['skew_name'])}</td>"
        f"<td>E={b['num_experts']} / k={b['active_experts_k']}</td>"
        f"<td>EP={b['ep_degree']}</td>"
        f"<td>{b['active_flops_ratio'] * 100.0:.2f}%</td>"
        f"<td><strong>{b['all_to_all_ms']:.2f} ms</strong></td>"
        f"<td>{b['load_imbalance_ratio']:.2f}x</td>"
        f"<td>{b['dropped_token_pct']:.2f}%</td>"
        f"<td><strong>{b['effective_mfu_pct']:.1f}%</strong></td>"
        f"<td>{b['token_throughput_tps_gpu']:,.0f}</td>"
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

    initial_ep_svg = _render_ep_scaling_svg(default_sim)
    initial_balance_svg = _render_imbalance_drop_svg(default_sim)
    rm = default_sim["routing_metrics"]
    pm = default_sim["perf_metrics"]
    verd = default_sim["verdict"]
    banner_cls = "moe-banner moe-banner--ok" if verd["pass_all"] else "moe-banner moe-banner--warn"

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .moe-wrap, .moe-wrap * { box-sizing:border-box; }
    .moe-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .moe-presets { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
    .moe-btn { display:inline-block; padding:9px 13px; border-radius:var(--radius-mark); font:600 12px/1.15 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .moe-btn:hover { border-color:var(--rust); }
    .moe-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .moe-btn--primary:hover { opacity:0.92; }
    .moe-workbench { display:grid; grid-template-columns:minmax(0,0.95fr) minmax(0,1.25fr); gap:16px; align-items:start; }
    .moe-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .moe-panel h3 { margin:0 0 10px; font:600 15px/1.3 var(--font-display); color:var(--ink); }
    .moe-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .moe-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .moe-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .moe-label strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .moe-select { width:100%; max-width:100%; padding:7px 9px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); font:500 13px/1.25 var(--font-body); }
    .moe-range { width:100%; max-width:100%; accent-color:var(--rust); cursor:pointer; }
    .moe-banner { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--line); font-size:14px; line-height:1.45; color:var(--ink); margin-bottom:12px; }
    .moe-banner--ok { border-left:4px solid var(--rust); background:var(--peach-soft); }
    .moe-banner--warn { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .moe-metrics { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .moe-metric { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .moe-metric__k { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .moe-metric__v { font:700 15.5px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:3px; overflow-wrap:anywhere; }
    .moe-metric__sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .moe-charts { display:grid; grid-template-columns:1fr; gap:14px; margin-top:14px; }
    .moe-chart-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px; min-width:0; }
    .moe-chart-card h3 { margin:0 0 8px; font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .moe-ladder { display:grid; grid-template-columns:1fr; gap:8px; margin-top:10px; }
    .moe-rung { background:var(--paper); border:1px solid var(--line); border-left:3px solid var(--rust); border-radius:var(--radius-mark); padding:9px 12px; font-size:14px; line-height:1.45; }
    .moe-rung strong { color:var(--ink); }
    .moe-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:8px 0 0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    @media (max-width:860px) {
      .moe-workbench { grid-template-columns:1fr; }
    }
    @media (max-width:640px) {
      .moe-controls, .moe-metrics { grid-template-columns:1fr; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Sparse Frontier Systems &amp; Expert Parallelism</span>
            <span class="ev-pill">5 Routing Strategies &middot; 4 Interconnects &middot; 4 Skew Profiles</span>
          </div>
          <h1>Mixture-of-Experts (MoE) Routing, All-to-All Dispatch &amp; Load-Balancing Lab</h1>
          <p class="sd-hero__ans">Compare Dense FFN baselines, Top-2 Auxiliary-Loss EP, Aux-Loss-Free Dynamic Bias EP, Expert-Choice Routing, and Shared+Routed DualPipe EP across NVLink 5.0 NVL72, NVLink 4.0 H100, InfiniBand NDR 400G, and RoCEv2 200G fabrics. Quantify active FLOPs sparsity, All-to-All dispatch latency, straggler load imbalance, dropped-token rates, overlap efficiency, and effective MFU.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#moe-routing-lab">Launch Simulator</a>
            <a class="sd-btn" href="kernel-fusion-lab.html">Kernel Fusion Lab</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>5 Strategies</strong><span>Dense to DualPipe EP</span></div>
          <div class="sd-stat"><strong id="moe-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{inv_passed}/{inv_total} Pass</strong><span>CI Physics Invariants</span></div>
          <div class="sd-stat"><strong><code>{_esc(receipt_sig[:10])}</code></strong><span>Receipt SHA-256</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap moe-wrap" id="moe-routing-lab">
      <section class="sd-sec">
        <div class="sd-card" style="border-left:4px solid var(--rust);">
          <div class="ev-pills"><span class="ev-pill ev-pill--rust">Everyday Mental Model</span></div>
          <h3>A Hospital Triage Desk Routing Patients Across Specialist Clinics Connected by Hallways</h3>
          <p>A dense Transformer sends every single token through every weight in the building&mdash;like making every patient visit all 64 hospital departments even for a sprained ankle. A Mixture-of-Experts model puts a fast triage nurse (the router) at the front door to send each token to just 2 specialists. That slashes compute per token by more than 10x, but introduces two real-world bottlenecks. First, if the 64 clinics sit in different buildings across a narrow hallway (All-to-All network dispatch over InfiniBand or Ethernet), shuttling patients back and forth takes longer than the exam itself. Second, if a sudden flu wave sends 3x as many patients to one popular clinic (hot-expert skew), every other doctor waits idle while the overloaded waiting room turns patients away (dropped tokens). Aux-loss-free bias nudges triage queues smoothly, Expert-Choice lets each doctor pull an equal caseload, and Shared+DualPipe keeps general practitioners on every floor while overlapping hallway walks with exams.</p>
          <p class="sd-strip" style="margin-top:6px;"><strong>Plain Rule:</strong> Sparse MoE trades dense FLOPs for All-to-All network traffic and load-balance risk. Keep hot experts damped, stay inside NVLink domains when possible, and overlap dispatch with compute.</p>
        </div>

        <div class="sd-card" style="margin-top:14px;">
          <div class="ev-pills"><span class="ev-pill">5-Rung Why-Ladder</span></div>
          <h3>From Sparse Compute Gains to Rack-Scale NVLink All-to-All &amp; Aux-Loss-Free Balancing</h3>
          <div class="moe-ladder">
            <div class="moe-rung"><strong>Rung 1 &mdash; Why do frontier models replace dense FFNs with sparse MoE layers?</strong> Activating <code>k=2</code> out of <code>E=64</code> experts cuts active FFN FLOPs per token to ~3&ndash;6% of total capacity, multiplying token throughput per GPU by over 10x at constant parameter count.</div>
            <div class="moe-rung"><strong>Rung 2 &mdash; Why does Expert Parallelism slow down as EP degree grows from 1 to 64?</strong> Every MoE layer runs two All-to-All collectives (dispatch and combine) moving <code>2 &middot; T &middot; k &middot; d &middot; b &middot; (EP-1)/EP</code> bytes across GPUs; crossing out of an 8-GPU NVLink4 domain into 50 GB/s InfiniBand or 25 GB/s RoCEv2 exposes massive wire and congestion latency.</div>
            <div class="moe-rung"><strong>Rung 3 &mdash; Why does classic Top-2 auxiliary loss fail under domain skew or hot-expert collapse?</strong> Strong auxiliary loss penalties fight the language-modeling gradient, while weak penalties let hot experts hit &gt;3x mean load, stalling all peer GPUs and overflowing fixed <code>capacity_factor</code> buffers so 10&ndash;45% of tokens get dropped.</div>
            <div class="moe-rung"><strong>Rung 4 &mdash; Why do Aux-Loss-Free Dynamic Bias and Expert-Choice prevent routing collapse?</strong> Aux-loss-free balancing adjusts per-expert bias terms outside gradient descent to damp load imbalance without hurting model quality, while Expert-Choice lets each expert pick exactly <code>C</code> tokens to hold imbalance near <code>1.0x</code>.</div>
            <div class="moe-rung"><strong>Rung 5 &mdash; Why combine Shared + Fine-Grained Routed Experts with DualPipe on NVLink5 NVL72?</strong> Local shared experts absorb common tokens with zero network hops, node-limited routing trims cross-rank payload, DualPipe overlaps up to 88% of All-to-All latency with GEMM compute, and a 72-GPU NVLink5 switch keeps EP=64 inside a single 900 GB/s fabric.</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Interactive MoE Routing &amp; All-to-All Dispatch Workbench</h2>
        <p class="sd-lead" id="moe-mode-note">Detecting runtime mode...</p>

        <div class="moe-presets" role="group" aria-label="MoE routing presets">
          {preset_buttons}
        </div>

        <div class="moe-workbench">
          <div class="moe-panel">
            <h3>Routing, Fabric, Skew &amp; Parallelism Controls</h3>
            <div class="moe-controls">
              <label class="moe-field">
                <span class="moe-label">Routing Strategy</span>
                <select id="moe-strategy" class="moe-select">{strategy_options}</select>
              </label>
              <label class="moe-field">
                <span class="moe-label">Cluster Interconnect</span>
                <select id="moe-interconnect" class="moe-select">{interconnect_options}</select>
              </label>
              <label class="moe-field">
                <span class="moe-label">Workload Skew Profile</span>
                <select id="moe-skew" class="moe-select">{skew_options}</select>
              </label>
              <label class="moe-field">
                <span class="moe-label">Total Experts (E) <strong id="moe-experts-val">{DEFAULT_CONFIG['num_experts']}</strong></span>
                <input id="moe-experts" class="moe-range" type="range" min="8" max="256" step="8" value="{DEFAULT_CONFIG['num_experts']}"/>
              </label>
              <label class="moe-field">
                <span class="moe-label">Active Experts (k) <strong id="moe-k-val">{DEFAULT_CONFIG['active_experts_k']}</strong></span>
                <input id="moe-k" class="moe-range" type="range" min="1" max="8" step="1" value="{DEFAULT_CONFIG['active_experts_k']}"/>
              </label>
              <label class="moe-field">
                <span class="moe-label">Capacity Factor <strong id="moe-cf-val">{DEFAULT_CONFIG['capacity_factor']:.2f}</strong></span>
                <input id="moe-cf" class="moe-range" type="range" min="1.0" max="2.0" step="0.05" value="{DEFAULT_CONFIG['capacity_factor']}"/>
              </label>
              <label class="moe-field">
                <span class="moe-label">EP Degree (GPUs) <strong id="moe-ep-val">{DEFAULT_CONFIG['ep_degree']}</strong></span>
                <input id="moe-ep" class="moe-range" type="range" min="1" max="64" step="1" value="{DEFAULT_CONFIG['ep_degree']}"/>
              </label>
              <label class="moe-field">
                <span class="moe-label">Tokens / Batch <strong id="moe-toks-val">{DEFAULT_CONFIG['tokens_per_batch']:,}</strong></span>
                <input id="moe-toks" class="moe-range" type="range" min="4096" max="131072" step="4096" value="{DEFAULT_CONFIG['tokens_per_batch']}"/>
              </label>
            </div>
          </div>

          <div class="moe-panel">
            <h3>Live All-to-All, Load Balance &amp; MFU Verdict</h3>
            <div id="moe-banner" class="{banner_cls}">
              <strong>{_esc(verd['label'])}</strong> &mdash;
              {_esc(default_sim['strategy']['name'])} on {_esc(default_sim['interconnect']['short_label'])}
              ({default_sim['config']['ep_degree']}x EP, {_esc(default_sim['skew']['short_label'])}) incurs
              {pm['all_to_all_ms']:.2f} ms All-to-All, {rm['load_imbalance_ratio']:.2f}x imbalance,
              {rm['dropped_token_pct']:.2f}% drops, and {pm['effective_mfu_pct']:.1f}% effective MFU.
            </div>

            <div class="moe-metrics">
              <div class="moe-metric">
                <div class="moe-metric__k">Active FLOPs Ratio</div>
                <div class="moe-metric__v" id="moe-m-active">{rm['active_flops_pct']:.2f}%</div>
                <div class="moe-metric__sub" id="moe-m-active-sub">Ratio {rm['active_flops_ratio']:.4f} of total FFN</div>
              </div>
              <div class="moe-metric">
                <div class="moe-metric__k">All-to-All Latency</div>
                <div class="moe-metric__v" id="moe-m-a2a">{pm['all_to_all_ms']:.2f} ms</div>
                <div class="moe-metric__sub" id="moe-m-a2a-sub">{pm['all_to_all_bytes_mb']:.0f} MB @ {pm['eff_bw_gb_s']:.0f} GB/s</div>
              </div>
              <div class="moe-metric">
                <div class="moe-metric__k">Load Imbalance</div>
                <div class="moe-metric__v" id="moe-m-imb">{rm['load_imbalance_ratio']:.2f}x</div>
                <div class="moe-metric__sub" id="moe-m-imb-sub">Max / Mean expert tokens</div>
              </div>
              <div class="moe-metric">
                <div class="moe-metric__k">Dropped Tokens</div>
                <div class="moe-metric__v" id="moe-m-drop">{rm['dropped_token_pct']:.2f}%</div>
                <div class="moe-metric__sub" id="moe-m-drop-sub">Buffer CF={DEFAULT_CONFIG['capacity_factor']:.2f}</div>
              </div>
              <div class="moe-metric">
                <div class="moe-metric__k">Comm Overlap &amp; MFU</div>
                <div class="moe-metric__v" id="moe-m-mfu">{pm['effective_mfu_pct']:.1f}%</div>
                <div class="moe-metric__sub" id="moe-m-mfu-sub">Overlap {rm['comm_overlap_pct']:.1f}% &middot; {pm['achieved_tflops']:.0f} TF</div>
              </div>
              <div class="moe-metric">
                <div class="moe-metric__k">Token Throughput</div>
                <div class="moe-metric__v" id="moe-m-tps">{pm['token_throughput_tps_gpu']:,.0f}</div>
                <div class="moe-metric__sub" id="moe-m-tps-sub">tok/s/GPU (32-layer stack)</div>
              </div>
            </div>
          </div>
        </div>

        <div class="moe-charts">
          <div class="moe-chart-card">
            <h3>All-to-All Dispatch Latency (ms) &amp; Effective MFU (%) Across EP Degree 1&ndash;64</h3>
            <div id="moe-ep-host">{initial_ep_svg}</div>
          </div>
          <div class="moe-chart-card">
            <h3>Expert Load Imbalance Ratio vs. Dropped-Token Rate (%) Across 5 Routing Strategies</h3>
            <div id="moe-balance-host">{initial_balance_svg}</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Reference MoE Routing Benchmark Matrix</h2>
        <p class="sd-lead">Verified cluster profiles spanning Dense FFN, Top-2 AuxLoss, Aux-Loss-Free Bias, Expert-Choice, and Shared+Routed DualPipe EP.</p>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>Strategy</th>
                <th>Interconnect</th>
                <th>Skew</th>
                <th>Experts</th>
                <th>EP</th>
                <th>Active %</th>
                <th>All-to-All</th>
                <th>Imbalance</th>
                <th>Drops</th>
                <th>MFU</th>
                <th>Tok/s/GPU</th>
                <th>Verdict</th>
              </tr>
            </thead>
            <tbody>{bench_rows}</tbody>
          </table>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Signed CI Verification Receipt</h2>
        <p class="sd-lead">Canonical timestamp-free SHA-256 receipt verifying {inv_passed}/{inv_total} deterministic MoE routing invariants: <code>{_esc(receipt_sig)}</code></p>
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
        <pre class="moe-pre">PYTHONPATH=src python3 -m ai_jobs.moe_routing_lab --write
PYTHONPATH=src python3 -m ai_jobs.moe_routing_lab --verify</pre>
      </section>
    </main>

    <script>
    (function() {{
      const PAYLOAD = {payload_json_safe};
      const STRATEGY_CATALOG = PAYLOAD.strategies;
      const INTERCONNECT_CATALOG = PAYLOAD.interconnects;
      const SKEW_CATALOG = PAYLOAD.skew_profiles;
      const STRATEGY_ORDER = PAYLOAD.strategy_order;
      const INTERCONNECT_ORDER = PAYLOAD.interconnect_order;
      const SKEW_ORDER = PAYLOAD.skew_order;
      const DEFAULT_CONFIG = PAYLOAD.default_config;

      const HIDDEN_DIM = 4096;
      const EXPERT_D_FF = 2048;
      const BYTES_PER_ACTIVATION = 2.0;
      const SHARED_EXPERTS_COUNT = 2;
      const REF_MOE_LAYERS = 32;

      let liveMode = false;

      function round2(v) {{
        return Math.round(Number(v) * 100) / 100;
      }}

      function round4(v) {{
        return Math.round(Number(v) * 10000) / 10000;
      }}

      function evaluateSingleStatic(strategy, interconnect, skew, numExperts, activeExpertsK, capacityFactor, epDegree, tokensPerBatch) {{
        const e = Number(numExperts);
        const k = Number(activeExpertsK);
        const cf = Number(capacityFactor);
        const ep = Number(epDegree);
        const toks = Number(tokensPerBatch);
        const isDense = Boolean(strategy.is_dense);
        const isExpertChoice = Boolean(strategy.is_expert_choice);
        const hasShared = Boolean(strategy.has_shared_experts);

        let activeFlopsRatio = 1.0;
        let activeExpertsEquiv = e;
        if (isDense) {{
          activeFlopsRatio = 1.0;
          activeExpertsEquiv = e;
        }} else if (hasShared) {{
          activeFlopsRatio = (k + SHARED_EXPERTS_COUNT) / (e + SHARED_EXPERTS_COUNT);
          activeExpertsEquiv = k + SHARED_EXPERTS_COUNT;
        }} else {{
          activeFlopsRatio = k / e;
          activeExpertsEquiv = k;
        }}

        const activeFfnFlopsPerToken = 6.0 * HIDDEN_DIM * EXPERT_D_FF * activeExpertsEquiv;

        let loadImbalanceRatio = 1.0;
        if (!isDense) {{
          const expertScale = 1.0 + 0.08 * Math.log2(Math.max(e / 8.0, 1.0));
          const excess = (Number(skew.base_imbalance) - 1.0) * Number(strategy.imbalance_damping) * expertScale;
          loadImbalanceRatio = Math.max(1.0, 1.0 + excess);
        }}

        let droppedTokenPct = 0.0;
        if (isDense) {{
          droppedTokenPct = 0.0;
        }} else if (isExpertChoice) {{
          droppedTokenPct = Math.min(25.0, Number(skew.tail_drop_factor) * 0.42 * Math.exp(-3.2 * (cf - 1.0)));
        }} else {{
          const overflowPct =
            Math.max(0.0, (loadImbalanceRatio - cf) / Math.max(loadImbalanceRatio, 1e-9)) *
            100.0 *
            Number(strategy.drop_sensitivity);
          const tailPct =
            Number(skew.tail_drop_factor) *
            Number(strategy.imbalance_damping) *
            2.2 *
            Math.exp(-4.0 * (cf - 1.0));
          droppedTokenPct = Math.min(65.0, overflowPct + tailPct);
        }}

        let allToAllBytesMb = 0.0;
        let effBwGbS = Number(interconnect.intra_bw_gb_s);
        let allToAllMs = 0.0;
        if (!isDense && epDegree > 1) {{
          const remoteFrac = (ep - 1.0) / ep;
          const payloadBytes =
            2.0 *
            toks *
            k *
            HIDDEN_DIM *
            BYTES_PER_ACTIVATION *
            remoteFrac *
            Number(strategy.comm_traffic_mult);
          allToAllBytesMb = payloadBytes / 1e6;

          const domainGpus = Number(interconnect.nvlink_domain_gpus);
          let intraFrac = 0.0;
          if (ep <= domainGpus) {{
            intraFrac = 1.0;
          }} else if (domainGpus <= 1.0) {{
            intraFrac = 0.0;
          }} else {{
            intraFrac = (domainGpus - 1.0) / (ep - 1.0);
          }}
          const interFrac = 1.0 - intraFrac;
          effBwGbS = 1.0 / ((intraFrac / Number(interconnect.intra_bw_gb_s)) + (interFrac / Number(interconnect.inter_bw_gb_s)));

          const congestionMult = 1.0 + Number(interconnect.congestion_alpha) * Math.log2(ep);
          const imbalanceNetMult = 0.65 + 0.35 * loadImbalanceRatio;
          const bwTimeMs = (payloadBytes / (effBwGbS * 1e9)) * 1000.0 * congestionMult * imbalanceNetMult;
          const startupMs = 2.0 * (Number(interconnect.base_latency_us) / 1000.0) * (1.0 + 0.35 * Math.log2(ep));
          allToAllMs = bwTimeMs + startupMs;
        }}

        const peakTflops = Number(interconnect.gpu_peak_tflops_bf16);
        let stragglerMult = 1.0;
        let routerMs = 0.0;
        if (isDense) {{
          stragglerMult = 1.0;
          routerMs = 0.0;
        }} else if (isExpertChoice) {{
          stragglerMult = cf;
          routerMs = 0.04 + 0.0005 * e;
        }} else {{
          stragglerMult = Math.min(cf, loadImbalanceRatio);
          routerMs = 0.04 + 0.0005 * e;
        }}

        const totalActiveFlops = toks * activeFfnFlopsPerToken;
        const rawComputeMs = ((totalActiveFlops * stragglerMult) / (peakTflops * Number(strategy.gemm_eff) * 1e12)) * 1000.0;

        let overlappedMs = 0.0;
        let commOverlapPct = 0.0;
        if (allToAllMs > 0.0) {{
          const maxCap = Number(strategy.max_overlap_cap);
          overlappedMs = Math.min(allToAllMs * maxCap, rawComputeMs * maxCap);
          commOverlapPct = Math.min(100.0, (overlappedMs / allToAllMs) * 100.0);
        }}

        const exposedCommMs = Math.max(0.0, allToAllMs - overlappedMs);
        const stepLatencyMs = rawComputeMs + exposedCommMs + routerMs;

        const usefulFrac = Math.max(0.01, 1.0 - droppedTokenPct / 100.0);
        const usefulFlops = totalActiveFlops * usefulFrac;
        const achievedTflops = (usefulFlops / (stepLatencyMs / 1000.0)) / 1e12;
        const effectiveMfuPct = Math.min(100.0, (achievedTflops / peakTflops) * 100.0);

        const usefulTokens = toks * usefulFrac;
        const tokenThroughputTpsGpu = usefulTokens / ((stepLatencyMs * REF_MOE_LAYERS) / 1000.0);

        let verdict = "PASS";
        let verdictCode = "PASS";
        let verdictLabel = "PASS \u2014 Balanced Routing, Low Token Drops & High Effective MFU";
        let passAll = true;
        if (droppedTokenPct >= 10.0) {{
          verdict = "FAIL";
          verdictCode = "FAIL_TOKEN_DROP_COLLAPSE";
          verdictLabel = "FAIL \u2014 Severe Token Drop Collapse (Switch to Aux-Loss-Free / Expert-Choice or Raise Capacity Factor)";
          passAll = false;
        }} else if (effectiveMfuPct < 15.0) {{
          verdict = "FAIL";
          verdictCode = "FAIL_COMM_BOTTLENECK";
          verdictLabel = "FAIL \u2014 All-to-All Network Bottleneck Crushing MFU (Reduce EP Degree or Use NVLink/DualPipe)";
          passAll = false;
        }} else if (loadImbalanceRatio >= 2.5) {{
          verdict = "FAIL";
          verdictCode = "FAIL_EXPERT_COLLAPSE";
          verdictLabel = "FAIL \u2014 Hot-Expert Load Collapse (Enable Aux-Loss-Free Bias or Expert-Choice Routing)";
          passAll = false;
        }} else if (droppedTokenPct >= 2.0) {{
          verdict = "WARN";
          verdictCode = "WARN_ELEVATED_TOKEN_DROP";
          verdictLabel = "WARN \u2014 Elevated Token Drop Rate (Raise Capacity Factor or Improve Load Balancing)";
          passAll = true;
        }} else if (loadImbalanceRatio >= 1.5) {{
          verdict = "WARN";
          verdictCode = "WARN_LOAD_IMBALANCE";
          verdictLabel = "WARN \u2014 Moderate Expert Load Imbalance Causing Straggler Stalls";
          passAll = true;
        }} else if (effectiveMfuPct < 30.0) {{
          verdict = "WARN";
          verdictCode = "WARN_LOW_MFU_COMM_TAX";
          verdictLabel = "WARN \u2014 High All-to-All Communication Tax Lowering Effective MFU";
          passAll = true;
        }}

        return {{
          strategy_id: strategy.id,
          strategy_name: strategy.name,
          strategy_short: strategy.short_label,
          interconnect_id: interconnect.id,
          interconnect_short: interconnect.short_label,
          skew_profile: skew.id,
          skew_short: skew.short_label,
          active_flops_ratio: round4(activeFlopsRatio),
          active_flops_pct: round2(activeFlopsRatio * 100.0),
          all_to_all_ms: round4(allToAllMs),
          all_to_all_bytes_mb: round2(allToAllBytesMb),
          eff_bw_gb_s: round2(effBwGbS),
          load_imbalance_ratio: round4(loadImbalanceRatio),
          dropped_token_pct: round2(droppedTokenPct),
          comm_overlap_pct: round2(commOverlapPct),
          raw_compute_ms: round4(rawComputeMs),
          exposed_comm_ms: round4(exposedCommMs),
          step_latency_ms: round4(stepLatencyMs),
          peak_tflops: round2(peakTflops),
          achieved_tflops: round2(achievedTflops),
          effective_mfu_pct: round2(effectiveMfuPct),
          token_throughput_tps_gpu: round2(tokenThroughputTpsGpu),
          verdict: verdict,
          verdict_code: verdictCode,
          verdict_label: verdictLabel,
          pass_all: passAll,
        }};
      }}

      function simulateMoeRoutingStatic(rawCfg) {{
        const cfg = Object.assign({{}}, DEFAULT_CONFIG, rawCfg || {{}});
        const strategy = STRATEGY_CATALOG[cfg.strategy_id] || STRATEGY_CATALOG[DEFAULT_CONFIG.strategy_id];
        const interconnect = INTERCONNECT_CATALOG[cfg.interconnect_id] || INTERCONNECT_CATALOG[DEFAULT_CONFIG.interconnect_id];
        const skew = SKEW_CATALOG[cfg.skew_profile] || SKEW_CATALOG[DEFAULT_CONFIG.skew_profile];
        const numExperts = Number(cfg.num_experts);
        const activeExpertsK = Number(cfg.active_experts_k);
        const capacityFactor = Number(cfg.capacity_factor);
        const epDegree = Number(cfg.ep_degree);
        const tokensPerBatch = Number(cfg.tokens_per_batch);

        const primary = evaluateSingleStatic(strategy, interconnect, skew, numExperts, activeExpertsK, capacityFactor, epDegree, tokensPerBatch);
        const strategyComparison = STRATEGY_ORDER.map((sid) =>
          evaluateSingleStatic(STRATEGY_CATALOG[sid], interconnect, skew, numExperts, activeExpertsK, capacityFactor, epDegree, tokensPerBatch)
        );
        const interconnectComparison = INTERCONNECT_ORDER.map((iid) =>
          evaluateSingleStatic(strategy, INTERCONNECT_CATALOG[iid], skew, numExperts, activeExpertsK, capacityFactor, epDegree, tokensPerBatch)
        );
        const skewComparison = SKEW_ORDER.map((skid) =>
          evaluateSingleStatic(strategy, interconnect, SKEW_CATALOG[skid], numExperts, activeExpertsK, capacityFactor, epDegree, tokensPerBatch)
        );

        const epGrid = [1, 2, 4, 8, 16, 32, 64];
        const epCurves = {{}};
        INTERCONNECT_ORDER.forEach((iid) => {{
          epCurves[iid] = epGrid.map((epD) => {{
            const pt = evaluateSingleStatic(strategy, INTERCONNECT_CATALOG[iid], skew, numExperts, activeExpertsK, capacityFactor, epD, tokensPerBatch);
            return {{
              ep_degree: epD,
              all_to_all_ms: pt.all_to_all_ms,
              effective_mfu_pct: pt.effective_mfu_pct,
              token_throughput_tps_gpu: pt.token_throughput_tps_gpu,
            }};
          }});
        }});

        return {{
          config: cfg,
          strategy: strategy,
          interconnect: interconnect,
          skew: skew,
          routing_metrics: {{
            active_flops_ratio: primary.active_flops_ratio,
            active_flops_pct: primary.active_flops_pct,
            load_imbalance_ratio: primary.load_imbalance_ratio,
            dropped_token_pct: primary.dropped_token_pct,
            comm_overlap_pct: primary.comm_overlap_pct,
          }},
          perf_metrics: {{
            all_to_all_ms: primary.all_to_all_ms,
            all_to_all_bytes_mb: primary.all_to_all_bytes_mb,
            eff_bw_gb_s: primary.eff_bw_gb_s,
            raw_compute_ms: primary.raw_compute_ms,
            exposed_comm_ms: primary.exposed_comm_ms,
            step_latency_ms: primary.step_latency_ms,
            peak_tflops: primary.peak_tflops,
            achieved_tflops: primary.achieved_tflops,
            effective_mfu_pct: primary.effective_mfu_pct,
            token_throughput_tps_gpu: primary.token_throughput_tps_gpu,
          }},
          verdict: {{
            status: primary.verdict,
            code: primary.verdict_code,
            label: primary.verdict_label,
            pass_all: primary.pass_all,
          }},
          strategy_comparison: strategyComparison,
          interconnect_comparison: interconnectComparison,
          skew_comparison: skewComparison,
          ep_curves: epCurves,
          mode: "static_browser_simulator",
        }};
      }}

      function escHtml(s) {{
        return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
      }}

      function renderEpScalingSvg(sim) {{
        const w = 720, h = 290;
        const padT = 44, padB = 48;
        const plotH = h - padT - padB;
        const leftX0 = 58, leftW = 260;
        const rightX0 = 396, rightW = 200;
        const legX = rightX0 + rightW + 14;

        const curves = sim.ep_curves;
        const activeIid = sim.interconnect.id;
        const curEp = Number(sim.config.ep_degree);
        const curLat = Number(sim.perf_metrics.all_to_all_ms);
        const curMfu = Number(sim.perf_metrics.effective_mfu_pct);

        let maxLat = 2.0;
        INTERCONNECT_ORDER.forEach((iid) => {{
          curves[iid].forEach((p) => {{
            const v = Number(p.all_to_all_ms) * 1.15;
            if (v > maxLat) maxLat = v;
          }});
        }});

        const epTicks = [1, 2, 4, 8, 16, 32, 64];
        const maxLogEp = Math.log2(64.0);
        const sxLeft = (ev) => leftX0 + (Math.log2(Math.max(1.0, Math.min(64.0, ev))) / maxLogEp) * leftW;
        const syLat = (lv) => padT + plotH - Math.max(0.0, Math.min(1.0, lv / maxLat)) * plotH;
        const sxRight = (ev) => rightX0 + (Math.log2(Math.max(1.0, Math.min(64.0, ev))) / maxLogEp) * rightW;
        const syMfu = (mv) => padT + plotH - Math.max(0.0, Math.min(1.0, mv / 100.0)) * plotH;

        const strokeMap = {{
          nvlink5_b200_72: ["var(--mark-1)", "", 2.2],
          nvlink4_h100_8: ["var(--mark-2)", "6 3", 2.0],
          infiniband_ndr_400g: ["var(--mark-3)", "4 3", 2.0],
          roce_v2_200g: ["var(--hold)", "2 2", 2.2],
        }};

        const out = [
          `<svg class="sd-svg" id="moe-svg-ep" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="All-to-All network latency in milliseconds and Effective MFU percentage across Expert Parallelism degrees 1 to 64">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`,
          `<text x="${{leftX0}}" y="24" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="700">All-to-All Dispatch+Combine (ms)</text>`,
          `<text x="${{rightX0}}" y="24" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="700">Effective MFU (% of Peak)</text>`
        ];

        [0.0, 0.25, 0.5, 0.75, 1.0].forEach((frac) => {{
          const yy = padT + plotH - frac * plotH;
          out.push(`<line x1="${{leftX0}}" y1="${{yy.toFixed(1)}}" x2="${{leftX0 + leftW}}" y2="${{yy.toFixed(1)}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{leftX0 - 7}}" y="${{(yy + 3.5).toFixed(1)}}" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="9.5">${{(maxLat * frac).toFixed(1)}}</text>`);
          out.push(`<line x1="${{rightX0}}" y1="${{yy.toFixed(1)}}" x2="${{rightX0 + rightW}}" y2="${{yy.toFixed(1)}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{rightX0 - 7}}" y="${{(yy + 3.5).toFixed(1)}}" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="9.5">${{Math.round(100 * frac)}}%</text>`);
        }});

        epTicks.forEach((et) => {{
          const xl = sxLeft(et), xr = sxRight(et);
          out.push(`<line x1="${{xl.toFixed(1)}}" y1="${{padT}}" x2="${{xl.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{xl.toFixed(1)}}" y="${{padT + plotH + 15}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10">${{et}}</text>`);
          out.push(`<line x1="${{xr.toFixed(1)}}" y1="${{padT}}" x2="${{xr.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{xr.toFixed(1)}}" y="${{padT + plotH + 15}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10">${{et}}</text>`);
        }});

        out.push(`<line x1="${{leftX0}}" y1="${{padT}}" x2="${{leftX0}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        out.push(`<line x1="${{leftX0}}" y1="${{padT + plotH}}" x2="${{leftX0 + leftW}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        out.push(`<line x1="${{rightX0}}" y1="${{padT}}" x2="${{rightX0}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        out.push(`<line x1="${{rightX0}}" y1="${{padT + plotH}}" x2="${{rightX0 + rightW}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);

        INTERCONNECT_ORDER.forEach((iid, idx) => {{
          const pts = curves[iid];
          const isActive = iid === activeIid;
          const [baseStroke, dash, baseW] = strokeMap[iid];
          const stroke = isActive ? "var(--rust)" : baseStroke;
          const sw = isActive ? 3.0 : baseW;
          const dashAttr = (dash && !isActive) ? ` stroke-dasharray="${{dash}}"` : "";
          const latPts = pts.map((p) => `${{sxLeft(Number(p.ep_degree)).toFixed(1)}},${{syLat(Number(p.all_to_all_ms)).toFixed(1)}}`).join(" ");
          const mfuPts = pts.map((p) => `${{sxRight(Number(p.ep_degree)).toFixed(1)}},${{syMfu(Number(p.effective_mfu_pct)).toFixed(1)}}`).join(" ");
          out.push(`<polyline fill="none" stroke="${{stroke}}" stroke-width="${{sw.toFixed(1)}}"${{dashAttr}} points="${{latPts}}"/>`);
          out.push(`<polyline fill="none" stroke="${{stroke}}" stroke-width="${{sw.toFixed(1)}}"${{dashAttr}} points="${{mfuPts}}"/>`);
          const ly = padT + 18 + idx * 34;
          out.push(`<line x1="${{legX}}" y1="${{ly}}" x2="${{legX + 14}}" y2="${{ly}}" stroke="${{stroke}}" stroke-width="${{sw.toFixed(1)}}"${{dashAttr}}/>`);
          out.push(`<text x="${{legX + 19}}" y="${{ly + 4}}" fill="${{isActive ? "var(--rust)" : "var(--ink)"}}" font-family="var(--font-label)" font-size="9.5" font-weight="${{isActive ? "700" : "500"}}">${{escHtml(INTERCONNECT_CATALOG[iid].short_label)}}</text>`);
        }});

        const cxl = sxLeft(curEp), cyl = syLat(curLat);
        const cxr = sxRight(curEp), cyr = syMfu(curMfu);
        out.push(`<circle cx="${{cxl.toFixed(1)}}" cy="${{cyl.toFixed(1)}}" r="5.5" fill="var(--rust)" stroke="var(--paper)" stroke-width="1.5"/>`);
        out.push(`<circle cx="${{cxr.toFixed(1)}}" cy="${{cyr.toFixed(1)}}" r="5.5" fill="var(--rust)" stroke="var(--paper)" stroke-width="1.5"/>`);

        const lblLAnchor = cxl > leftX0 + leftW - 80 ? "end" : "start";
        const lblLDx = lblLAnchor === "end" ? -9 : 9;
        out.push(`<text x="${{(cxl + lblLDx).toFixed(1)}}" y="${{Math.max(padT + 12, cyl - 8).toFixed(1)}}" text-anchor="${{lblLAnchor}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10" font-weight="700">${{curLat.toFixed(2)}} ms @ EP=${{curEp}}</text>`);

        const lblRAnchor = cxr > rightX0 + rightW - 70 ? "end" : "start";
        const lblRDx = lblRAnchor === "end" ? -9 : 9;
        out.push(`<text x="${{(cxr + lblRDx).toFixed(1)}}" y="${{Math.max(padT + 12, cyr - 8).toFixed(1)}}" text-anchor="${{lblRAnchor}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10" font-weight="700">${{curMfu.toFixed(1)}}% MFU</text>`);

        out.push(`<text x="${{(leftX0 + leftW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5" font-weight="600">EP Degree (Log2 Scale: 1..64 GPUs)</text>`);
        out.push(`<text x="${{(rightX0 + rightW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5" font-weight="600">EP Degree (Strategy: ${{escHtml(sim.strategy.short_label)}})</text>`);
        out.push("</svg>");
        return out.join("");
      }}

      function renderImbalanceDropSvg(sim) {{
        const w = 720, h = 260;
        const panelGap = 26;
        const leftX0 = 114, leftW = 200;
        const rightX0 = leftX0 + leftW + panelGap + 74, rightW = 195;
        const padT = 44, padB = 34;
        const plotH = h - padT - padB;
        const rows = sim.strategy_comparison;
        const activeSid = sim.strategy.id;
        const maxImb = Math.max(2.0, ...rows.map((r) => Number(r.load_imbalance_ratio) * 1.15));
        const maxDrop = Math.max(12.0, ...rows.map((r) => Number(r.dropped_token_pct) * 1.18));

        const out = [
          `<svg class="sd-svg" id="moe-svg-balance" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="Max to mean expert load imbalance ratio and dropped token rate percentage across 5 MoE strategies">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`,
          `<text x="${{leftX0}}" y="24" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="700">Max / Mean Expert Load Imbalance (1.0x = Ideal)</text>`,
          `<text x="${{rightX0}}" y="24" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="700">Dropped-Token Rate (%)</text>`
        ];

        const rowH = plotH / Math.max(1, rows.length);
        const barH = Math.min(22.0, rowH * 0.58);

        out.push(`<line x1="${{leftX0}}" y1="${{padT}}" x2="${{leftX0}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        const refX = leftX0 + (1.0 / maxImb) * leftW;
        out.push(`<line x1="${{refX.toFixed(1)}}" y1="${{padT}}" x2="${{refX.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--muted)" stroke-width="1" stroke-dasharray="3 2"/>`);

        rows.forEach((r, idx) => {{
          const cy = padT + idx * rowH + rowH / 2.0;
          const y0 = cy - barH / 2.0;
          const imb = Number(r.load_imbalance_ratio);
          const isActive = r.strategy_id === activeSid;
          const bw = (imb / maxImb) * leftW;
          const fill = isActive ? "var(--rust)" : (imb >= 2.0 ? "var(--hold)" : "var(--mark-2)");
          out.push(`<text x="${{leftX0 - 8}}" y="${{(cy + 4).toFixed(1)}}" text-anchor="end" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="${{isActive ? "700" : "500"}}">${{escHtml(r.strategy_short)}}</text>`);
          out.push(`<rect x="${{leftX0}}" y="${{y0.toFixed(1)}}" width="${{Math.max(3.0, bw).toFixed(1)}}" height="${{barH.toFixed(1)}}" rx="3" fill="${{fill}}"/>`);
          out.push(`<text x="${{(leftX0 + bw + 6).toFixed(1)}}" y="${{(cy + 4).toFixed(1)}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10" font-weight="${{isActive ? "700" : "500"}}">${{imb.toFixed(2)}}x</text>`);
        }});

        const divX = leftX0 + leftW + panelGap + 10;
        out.push(`<line x1="${{divX}}" y1="${{padT - 10}}" x2="${{divX}}" y2="${{padT + plotH + 10}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="3 3"/>`);

        out.push(`<line x1="${{rightX0}}" y1="${{padT}}" x2="${{rightX0}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        rows.forEach((r, idx) => {{
          const cy = padT + idx * rowH + rowH / 2.0;
          const y0 = cy - barH / 2.0;
          const drop = Number(r.dropped_token_pct);
          const isActive = r.strategy_id === activeSid;
          const bw = (drop / maxDrop) * rightW;
          const fill = isActive ? "var(--rust)" : (drop >= 5.0 ? "var(--hold)" : "var(--mark-1)");
          out.push(`<text x="${{rightX0 - 8}}" y="${{(cy + 4).toFixed(1)}}" text-anchor="end" fill="var(--ink)" font-family="var(--font-label)" font-size="10" font-weight="${{isActive ? "700" : "500"}}">${{Number(r.effective_mfu_pct).toFixed(1)}}% MFU</text>`);
          out.push(`<rect x="${{rightX0}}" y="${{y0.toFixed(1)}}" width="${{Math.max(2.0, bw).toFixed(1)}}" height="${{barH.toFixed(1)}}" rx="3" fill="${{fill}}"/>`);
          out.push(`<text x="${{(rightX0 + Math.max(2.0, bw) + 6).toFixed(1)}}" y="${{(cy + 4).toFixed(1)}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10" font-weight="${{isActive ? "700" : "500"}}">${{drop.toFixed(2)}}%</text>`);
        }});

        out.push(`<text x="${{(leftX0 + leftW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">Skew: ${{escHtml(sim.skew.short_label)}} \u00b7 CF=${{Number(sim.config.capacity_factor).toFixed(2)}}</text>`);
        out.push(`<text x="${{(rightX0 + rightW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">Lower Drop % = Higher Token Fidelity</text>`);
        out.push("</svg>");
        return out.join("");
      }}

      function readConfig() {{
        return {{
          strategy_id: document.getElementById("moe-strategy").value,
          interconnect_id: document.getElementById("moe-interconnect").value,
          skew_profile: document.getElementById("moe-skew").value,
          num_experts: Number(document.getElementById("moe-experts").value),
          active_experts_k: Number(document.getElementById("moe-k").value),
          capacity_factor: Number(document.getElementById("moe-cf").value),
          ep_degree: Number(document.getElementById("moe-ep").value),
          tokens_per_batch: Number(document.getElementById("moe-toks").value),
        }};
      }}

      function syncLabels(cfg) {{
        document.getElementById("moe-experts-val").textContent = String(cfg.num_experts);
        document.getElementById("moe-k-val").textContent = String(cfg.active_experts_k);
        document.getElementById("moe-cf-val").textContent = Number(cfg.capacity_factor).toFixed(2);
        document.getElementById("moe-ep-val").textContent = String(cfg.ep_degree);
        document.getElementById("moe-toks-val").textContent = cfg.tokens_per_batch.toLocaleString();
      }}

      function applyResult(res) {{
        const rm = res.routing_metrics;
        const pm = res.perf_metrics;
        const verd = res.verdict;

        const banner = document.getElementById("moe-banner");
        banner.className = verd.pass_all ? "moe-banner moe-banner--ok" : "moe-banner moe-banner--warn";
        banner.innerHTML =
          `<strong>${{escHtml(verd.label)}}</strong> \u2014 ` +
          `${{escHtml(res.strategy.name)}} on ${{escHtml(res.interconnect.short_label)}} ` +
          `(${{res.config.ep_degree}}x EP, ${{escHtml(res.skew.short_label)}}) incurs ` +
          `${{Number(pm.all_to_all_ms).toFixed(2)}} ms All-to-All, ${{Number(rm.load_imbalance_ratio).toFixed(2)}}x imbalance, ` +
          `${{Number(rm.dropped_token_pct).toFixed(2)}}% drops, and ${{Number(pm.effective_mfu_pct).toFixed(1)}}% effective MFU.`;

        document.getElementById("moe-m-active").textContent = Number(rm.active_flops_pct).toFixed(2) + "%";
        document.getElementById("moe-m-active-sub").textContent = `Ratio ${{Number(rm.active_flops_ratio).toFixed(4)}} of total FFN`;
        document.getElementById("moe-m-a2a").textContent = Number(pm.all_to_all_ms).toFixed(2) + " ms";
        document.getElementById("moe-m-a2a-sub").textContent = `${{Number(pm.all_to_all_bytes_mb).toFixed(0)}} MB @ ${{Number(pm.eff_bw_gb_s).toFixed(0)}} GB/s`;
        document.getElementById("moe-m-imb").textContent = Number(rm.load_imbalance_ratio).toFixed(2) + "x";
        document.getElementById("moe-m-imb-sub").textContent = "Max / Mean expert tokens";
        document.getElementById("moe-m-drop").textContent = Number(rm.dropped_token_pct).toFixed(2) + "%";
        document.getElementById("moe-m-drop-sub").textContent = `Buffer CF=${{Number(res.config.capacity_factor).toFixed(2)}}`;
        document.getElementById("moe-m-mfu").textContent = Number(pm.effective_mfu_pct).toFixed(1) + "%";
        document.getElementById("moe-m-mfu-sub").textContent = `Overlap ${{Number(rm.comm_overlap_pct).toFixed(1)}}% \u00b7 ${{Number(pm.achieved_tflops).toFixed(0)}} TF`;
        document.getElementById("moe-m-tps").textContent = Math.round(Number(pm.token_throughput_tps_gpu)).toLocaleString();
        document.getElementById("moe-m-tps-sub").textContent = "tok/s/GPU (32-layer stack)";

        document.getElementById("moe-ep-host").innerHTML = renderEpScalingSvg(res);
        document.getElementById("moe-balance-host").innerHTML = renderImbalanceDropSvg(res);
      }}

      function runSimulation() {{
        const cfg = readConfig();
        syncLabels(cfg);
        if (liveMode) {{
          fetch("/api/moe-routing/simulate", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(cfg),
          }})
            .then((r) => (r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status))))
            .then((data) => applyResult(data))
            .catch(() => applyResult(simulateMoeRoutingStatic(cfg)));
        }} else {{
          applyResult(simulateMoeRoutingStatic(cfg));
        }}
      }}

      ["moe-strategy", "moe-interconnect", "moe-skew", "moe-experts", "moe-k", "moe-cf", "moe-ep", "moe-toks"].forEach((id) => {{
        const el = document.getElementById(id);
        if (el) {{
          el.addEventListener("input", runSimulation);
          el.addEventListener("change", runSimulation);
        }}
      }});

      document.querySelectorAll(".moe-presets .moe-btn").forEach((btn) => {{
        btn.addEventListener("click", () => {{
          document.querySelectorAll(".moe-presets .moe-btn").forEach((b) => b.classList.remove("moe-btn--primary"));
          btn.classList.add("moe-btn--primary");
          document.getElementById("moe-strategy").value = btn.dataset.strategy;
          document.getElementById("moe-interconnect").value = btn.dataset.interconnect;
          document.getElementById("moe-skew").value = btn.dataset.skew;
          document.getElementById("moe-experts").value = btn.dataset.experts;
          document.getElementById("moe-k").value = btn.dataset.k;
          document.getElementById("moe-cf").value = btn.dataset.cf;
          document.getElementById("moe-ep").value = btn.dataset.ep;
          document.getElementById("moe-toks").value = btn.dataset.toks;
          runSimulation();
        }});
      }});

      fetch("runtime-mode.json")
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          const badge = document.getElementById("moe-mode-badge");
          const note = document.getElementById("moe-mode-note");
          if (badge) badge.textContent = liveMode ? "LIVE API" : "STATIC JS";
          if (note) {{
            note.textContent = liveMode
              ? "Connected to local Python backend (POST /api/moe-routing/simulate)."
              : "Running deterministic Python-parity simulator directly in your browser (zero server dependency).";
          }}
        }})
        .catch(() => {{
          liveMode = false;
          const badge = document.getElementById("moe-mode-badge");
          const note = document.getElementById("moe-mode-note");
          if (badge) badge.textContent = "STATIC JS";
          if (note) {{
            note.textContent = "Running deterministic Python-parity simulator directly in your browser (zero server dependency).";
          }}
        }});
    }})();
    </script>
    """
    return body, extra_style


def build_moe_routing_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the MoE Routing & Load-Balancing Lab page using build_site.page_shell."""
    body, extra_style = _build_moe_routing_body_and_style(receipt=receipt)
    return page_shell(
        "Mixture-of-Experts (MoE) Routing, All-to-All Dispatch & Load-Balancing Lab",
        "moe-routing-lab",
        body,
        extra_style=extra_style,
    )


def render_moe_routing_page(
    nav_fn: Callable[..., str],
    footer_fn: Callable[..., str],
    *,
    receipt: dict[str, Any] | None = None,
) -> str:
    """Render the complete self-contained MoE Routing & Load-Balancing Lab HTML page."""
    body, extra_style = _build_moe_routing_body_and_style(receipt=receipt)
    try:
        nav_html = nav_fn("moe-routing-lab")
    except TypeError:
        nav_html = nav_fn()
    footer_html = footer_fn()
    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8"/>\n'
        '  <meta name="viewport" content="width=device-width,initial-scale=1"/>\n'
        "  <title>Mixture-of-Experts (MoE) Routing, All-to-All Dispatch &amp; Load-Balancing Lab</title>\n"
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
