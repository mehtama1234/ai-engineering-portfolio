"""Interactive Continuous Eval Flywheel, LLM-as-Judge Calibration & Shadow-Traffic A/B Lab page renderer.

Self-contained static + live-API dual-mode workbench:
  - Server-renders 2 theme-aware inline SVGs using ONLY site/kit/tokens.css
    variables (zero hardcoded hex colors, zero external CDN assets):
      (a) Statistical Power (1 - beta) vs Sample Size N across MDE thresholds
      (b) Pipeline Agreement (Cohen's kappa) vs Regression Escape Rate across 5 pipelines
  - Includes plain-language Everyday Mental Model and 5-Rung Why-Ladder.
  - Probes runtime-mode.json first: on live workbench_server.py calls
    POST /api/eval-flywheel/simulate; on static GitHub Pages runs an exact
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

from ai_jobs.eval_flywheel_lab import (
    BIAS_CATALOG,
    BIAS_ORDER,
    DEFAULT_CONFIG,
    PIPELINE_CATALOG,
    PIPELINE_ORDER,
    SURFACE_CATALOG,
    SURFACE_ORDER,
    load_or_run_receipt,
    simulate_eval_flywheel,
)


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def _render_power_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware Statistical Power (1 - beta) vs Sample Size N SVG."""
    w, h = 720, 290
    pad_l, pad_r, pad_t, pad_b = 62, 138, 38, 48
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    curves = sim["power_curves"]
    cur_n = int(sim["config"]["sample_size_n"])
    cur_mde = float(sim["config"]["min_detectable_effect_pct"])
    cur_alpha = float(sim["config"]["significance_alpha"])
    cur_power = float(sim["power_stats"]["statistical_power_pct"])

    min_n, max_n = 100.0, 5000.0

    def sx(n_val: float) -> float:
        clamped = max(min_n, min(max_n, n_val))
        return pad_l + ((clamped - min_n) / (max_n - min_n)) * plot_w

    def sy(pwr: float) -> float:
        clamped = max(0.0, min(100.0, pwr))
        return pad_t + plot_h - (clamped / 100.0) * plot_h

    mde_keys = ("1.0", "2.0", "3.0", "4.0")
    stroke_map = {
        "1.0": ("var(--muted)", "4 4", 1.7),
        "2.0": ("var(--mark-2)", "6 3", 2.0),
        "3.0": ("var(--mark-1)", "", 2.2),
        "4.0": ("var(--rust-dark)", "2 2", 2.0),
    }

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="ef-svg-power" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="Statistical power versus sample size N across minimum detectable effect thresholds">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
    ]

    # Horizontal gridlines (0%..100%)
    for yv in (0, 25, 50, 75, 100):
        yy = sy(float(yv))
        parts.append(
            f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{pad_l + plot_w}" y2="{yy:.1f}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{pad_l - 8}" y="{yy + 3.5:.1f}" text-anchor="end" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{yv}%</text>'
        )

    # Vertical gridlines (N ticks)
    for n_tick in (100, 1000, 2000, 3000, 4000, 5000):
        xx = sx(float(n_tick))
        parts.append(
            f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{pad_t + plot_h}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{xx:.1f}" y="{pad_t + plot_h + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{n_tick:,}</text>'
        )

    # 80% statistical power gate floor
    y_80 = sy(80.0)
    parts.append(
        f'<line x1="{pad_l}" y1="{y_80:.1f}" x2="{pad_l + plot_w}" y2="{y_80:.1f}" '
        f'stroke="var(--hold)" stroke-width="1.4" stroke-dasharray="5 3"/>'
    )
    parts.append(
        f'<text x="{pad_l + plot_w - 4}" y="{y_80 - 5:.1f}" text-anchor="end" '
        f'fill="var(--hold)" font-family="var(--font-label)" font-size="10" font-weight="700">'
        f'80% Release Power Floor</text>'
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

    # MDE polylines & legend
    closest_mde_key = min(mde_keys, key=lambda mk: abs(float(mk) - cur_mde))
    for idx, mk in enumerate(mde_keys):
        pts = curves[mk]
        is_nearest = mk == closest_mde_key
        base_stroke, dash, base_w = stroke_map[mk]
        stroke = "var(--rust)" if is_nearest else base_stroke
        sw = 2.8 if is_nearest else base_w
        dash_attr = f' stroke-dasharray="{dash}"' if (dash and not is_nearest) else ""
        poly_pts = " ".join(f"{sx(float(p['n'])):.1f},{sy(float(p['power_pct'])):.1f}" for p in pts)
        parts.append(
            f'<polyline fill="none" stroke="{stroke}" stroke-width="{sw:.1f}"{dash_attr} points="{poly_pts}"/>'
        )

        ly = pad_t + 18 + idx * 28
        lx = pad_l + plot_w + 14
        parts.append(
            f'<line x1="{lx}" y1="{ly}" x2="{lx + 18}" y2="{ly}" stroke="{stroke}" '
            f'stroke-width="{sw:.1f}"{dash_attr}/>'
        )
        parts.append(
            f'<text x="{lx + 24}" y="{ly + 4}" fill="{"var(--rust)" if is_nearest else "var(--ink)"}" '
            f'font-family="var(--font-label)" font-size="10.5" font-weight="{"700" if is_nearest else "500"}">'
            f'MDE {mk}%</text>'
        )

    # Active operating point marker
    cx = sx(float(cur_n))
    cy = sy(cur_power)
    parts.append(
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="10" fill="none" '
        f'stroke="var(--rust)" stroke-width="2" stroke-dasharray="3 2"/>'
    )
    parts.append(
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="5.5" fill="var(--rust)" '
        f'stroke="var(--paper)" stroke-width="1.5"/>'
    )
    lbl_anchor = "end" if cx > pad_l + plot_w - 135 else "start"
    lbl_dx = -12 if lbl_anchor == "end" else 12
    lbl_y = max(pad_t + 14, cy - 10)
    parts.append(
        f'<text x="{cx + lbl_dx:.1f}" y="{lbl_y:.1f}" text-anchor="{lbl_anchor}" '
        f'fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="700">'
        f'{cur_power:.1f}% (N={cur_n:,}, MDE={cur_mde:.1f}%)</text>'
    )

    # Titles
    parts.append(
        f'<text x="{pad_l + plot_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Evaluation Sample Size (N) at Two-Sided \u03b1 = {cur_alpha:.2f}</text>'
    )
    parts.append(
        f'<text x="16" y="{pad_t + plot_h / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 16 {pad_t + plot_h / 2:.1f})" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Statistical Power 1 \u2212 \u03b2 (%)</text>'
    )
    parts.append(
        f'<text x="{pad_l}" y="22" fill="var(--ink)" font-family="var(--font-label)" '
        f'font-size="11" font-weight="600">{_esc(sim["pipeline"]["short_label"])} &middot; '
        f'{_esc(sim["surface"]["short_label"])} &middot; Need N \u2265 {sim["power_stats"]["required_n_for_80_power"]:,} for 80%</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _render_kappa_escape_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware Cohen's Kappa vs Regression Escape Rate across 5 pipelines SVG."""
    w, h = 720, 270
    pad_l, pad_r, pad_t, pad_b = 62, 148, 38, 48
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    rows = sim["pipeline_comparison"]
    active_pid = sim["pipeline"]["id"]

    max_escape = max([12.0] + [float(r["regression_escape_rate_pct"]) * 1.18 for r in rows])

    def sx(kappa: float) -> float:
        clamped = max(0.0, min(1.0, kappa))
        return pad_l + clamped * plot_w

    def sy(esc: float) -> float:
        clamped = max(0.0, min(max_escape, esc))
        return pad_t + plot_h - (clamped / max_escape) * plot_h

    fill_map = {
        "vibe_check_manual": "var(--muted)",
        "single_llm_judge": "var(--hold)",
        "calibrated_pairwise_panel": "var(--mark-2)",
        "golden_rubric_plus_verifiers": "var(--mark-1)",
        "shadow_ab_sprt_autostop": "var(--rust-dark)",
    }

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="ef-svg-kappa-escape" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="Pipeline agreement Cohens kappa versus regression escape rate across 5 evaluation pipelines">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
    ]

    # Target zone highlight (kappa >= 0.60, escape <= 5%)
    tz_x = sx(0.60)
    tz_y = sy(min(5.0, max_escape))
    tz_w = pad_l + plot_w - tz_x
    tz_h = (pad_t + plot_h) - tz_y
    parts.append(
        f'<rect x="{tz_x:.1f}" y="{tz_y:.1f}" width="{tz_w:.1f}" height="{tz_h:.1f}" '
        f'fill="var(--peach-soft)" stroke="var(--line)" stroke-dasharray="3 3"/>'
    )
    parts.append(
        f'<text x="{pad_l + plot_w - 6:.1f}" y="{pad_t + plot_h - 8:.1f}" text-anchor="end" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="9.5" font-weight="700">'
        f'Target Zone (\u03ba \u2265 0.60, Escape \u2264 5%)</text>'
    )

    # Horizontal gridlines (escape %)
    for step in range(5):
        yv = max_escape * (step / 4.0)
        yy = sy(yv)
        parts.append(
            f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{pad_l + plot_w}" y2="{yy:.1f}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{pad_l - 8}" y="{yy + 3.5:.1f}" text-anchor="end" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{yv:.1f}%</text>'
        )

    # Vertical gridlines (kappa)
    for k_tick in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
        xx = sx(k_tick)
        parts.append(
            f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{pad_t + plot_h}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{xx:.1f}" y="{pad_t + plot_h + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{k_tick:.1f}</text>'
        )

    # Kappa >= 0.60 reference line
    x_k60 = sx(0.60)
    parts.append(
        f'<line x1="{x_k60:.1f}" y1="{pad_t}" x2="{x_k60:.1f}" y2="{pad_t + plot_h}" '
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

    # Plot each of the 5 pipelines + right-side legend
    for idx, r in enumerate(rows):
        pid = r["pipeline_id"]
        is_active = pid == active_pid
        kx = sx(float(r["cohens_kappa"]))
        ey = sy(float(r["regression_escape_rate_pct"]))
        fill = "var(--rust)" if is_active else fill_map[pid]

        if is_active:
            parts.append(
                f'<circle cx="{kx:.1f}" cy="{ey:.1f}" r="11" fill="none" '
                f'stroke="var(--rust)" stroke-width="2" stroke-dasharray="3 2"/>'
            )
        parts.append(
            f'<circle cx="{kx:.1f}" cy="{ey:.1f}" r="{"6.5" if is_active else "5.5"}" '
            f'fill="{fill}" stroke="var(--paper)" stroke-width="1.5"/>'
        )
        lbl_anchor = "end" if kx > pad_l + plot_w - 95 else "start"
        lbl_dx = -10 if lbl_anchor == "end" else 10
        lbl_dy = -8 if idx % 2 == 0 else 13
        lbl_y = max(pad_t + 12, min(pad_t + plot_h - 6, ey + lbl_dy))
        parts.append(
            f'<text x="{kx + lbl_dx:.1f}" y="{lbl_y:.1f}" text-anchor="{lbl_anchor}" '
            f'fill="{"var(--rust)" if is_active else "var(--ink)"}" font-family="var(--font-label)" '
            f'font-size="10" font-weight="{"700" if is_active else "600"}">'
            f'{_esc(r["pipeline_short"])} ({r["cohens_kappa"]:.2f}, {r["regression_escape_rate_pct"]:.1f}%)</text>'
        )

        # Legend entry on right margin
        ly = pad_t + 16 + idx * 28
        lx = pad_l + plot_w + 14
        parts.append(
            f'<circle cx="{lx + 6}" cy="{ly}" r="5" fill="{fill}" stroke="var(--paper)" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{lx + 18}" y="{ly + 4}" fill="{"var(--rust)" if is_active else "var(--ink)"}" '
            f'font-family="var(--font-label)" font-size="10.5" font-weight="{"700" if is_active else "500"}">'
            f'{_esc(r["pipeline_short"])}</text>'
        )

    # Titles
    parts.append(
        f'<text x="{pad_l + plot_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Human Agreement — Cohen\'s Kappa (\u03ba, Higher Is Better)</text>'
    )
    parts.append(
        f'<text x="16" y="{pad_t + plot_h / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 16 {pad_t + plot_h / 2:.1f})" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Regression Escape Rate (%, Lower Is Better)</text>'
    )
    parts.append(
        f'<text x="{pad_l}" y="22" fill="var(--ink)" font-family="var(--font-label)" '
        f'font-size="11" font-weight="600">{_esc(sim["bias"]["name"])} &middot; '
        f'Gold Anchor={sim["config"]["human_gold_anchor_pct"]:.0f}% &middot; N={sim["config"]["sample_size_n"]:,}</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _build_eval_flywheel_body_and_style(receipt: dict[str, Any] | None = None) -> tuple[str, str]:
    """Return (body_html, extra_style) for the Continuous Eval Flywheel Lab page."""
    receipt_data = receipt if receipt is not None else load_or_run_receipt()
    default_sim = receipt_data.get("default_simulation") or simulate_eval_flywheel(DEFAULT_CONFIG)
    benchmarks = receipt_data.get("benchmarks") or []
    invariants = receipt_data.get("invariants") or []
    inv_passed = int(receipt_data.get("invariants_passed", 0))
    inv_total = int(receipt_data.get("invariants_total", 8))
    receipt_sig = str(receipt_data.get("signature", "unverified"))

    payload_json_safe = json.dumps(
        {
            "pipelines": PIPELINE_CATALOG,
            "surfaces": SURFACE_CATALOG,
            "bias_scenarios": BIAS_CATALOG,
            "pipeline_order": list(PIPELINE_ORDER),
            "surface_order": list(SURFACE_ORDER),
            "bias_order": list(BIAS_ORDER),
            "default_config": DEFAULT_CONFIG,
        }
    ).replace("</", "<\\/")

    preset_defs = [
        ("calibrated_pairwise_panel", "code_copilot_pr", "verbosity_position_bias", 1500, 2.5, 10.0, 0.05, "Code PR Pairwise Panel"),
        ("single_llm_judge", "code_copilot_pr", "model_self_preference", 1500, 2.5, 5.0, 0.05, "Single Judge Self-Pref (Biased)"),
        ("golden_rubric_plus_verifiers", "sql_bi_analyst", "verbosity_position_bias", 1200, 2.5, 10.0, 0.05, "SQL Rubric + Verifiers"),
        ("shadow_ab_sprt_autostop", "support_rag_resolution", "silent_prompt_regression", 1800, 2.5, 12.0, 0.05, "Support Shadow SPRT"),
        ("calibrated_pairwise_panel", "clinical_triage_summary", "clean_baseline", 250, 2.0, 15.0, 0.05, "Clinical N=250 (Underpowered)"),
        ("vibe_check_manual", "support_rag_resolution", "silent_prompt_regression", 1200, 2.5, 5.0, 0.05, "Manual Vibe Check Baseline"),
    ]
    preset_buttons = "".join(
        f'<button type="button" class="ef-btn{" ef-btn--primary" if (pid == DEFAULT_CONFIG["pipeline_id"] and sid == DEFAULT_CONFIG["surface_id"] and bid == DEFAULT_CONFIG["bias_scenario"]) else ""}" '
        f'data-pipeline="{_esc(pid)}" data-surface="{_esc(sid)}" data-bias="{_esc(bid)}" '
        f'data-n="{nv}" data-mde="{mde:.1f}" data-anchor="{anc:.1f}" '
        f'data-alpha="{alp:.2f}">{_esc(lbl)}</button>'
        for pid, sid, bid, nv, mde, anc, alp, lbl in preset_defs
    )

    pipeline_options = "".join(
        f'<option value="{_esc(pid)}"{" selected" if pid == DEFAULT_CONFIG["pipeline_id"] else ""}>{_esc(PIPELINE_CATALOG[pid]["name"])}</option>'
        for pid in PIPELINE_ORDER
    )
    surface_options = "".join(
        f'<option value="{_esc(sid)}"{" selected" if sid == DEFAULT_CONFIG["surface_id"] else ""}>{_esc(SURFACE_CATALOG[sid]["name"])}</option>'
        for sid in SURFACE_ORDER
    )
    bias_options = "".join(
        f'<option value="{_esc(bid)}"{" selected" if bid == DEFAULT_CONFIG["bias_scenario"] else ""}>{_esc(BIAS_CATALOG[bid]["name"])}</option>'
        for bid in BIAS_ORDER
    )

    bench_rows = "".join(
        f"<tr>"
        f"<td><strong>{_esc(b['pipeline_name'])}</strong></td>"
        f"<td>{_esc(b['surface_name'])}</td>"
        f"<td><code>{_esc(b['bias_scenario'])}</code></td>"
        f"<td>N={b['sample_size_n']:,}, MDE={b['min_detectable_effect_pct']:.1f}%</td>"
        f"<td>{b['cohens_kappa']:.3f}</td>"
        f"<td><strong>{b['statistical_power_pct']:.1f}%</strong></td>"
        f"<td>{b['judge_bias_distortion_pp']:.2f} pp</td>"
        f"<td>{b['regression_escape_rate_pct']:.2f}%</td>"
        f"<td>${b['eval_cost_usd']:.0f}</td>"
        f"<td>{b['time_to_verdict_hours']:.1f}h</td>"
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

    initial_power_svg = _render_power_svg(default_sim)
    initial_kappa_svg = _render_kappa_escape_svg(default_sim)
    cal = default_sim["calibration"]
    pwr = default_sim["power_stats"]
    risk = default_sim["risk"]
    ops = default_sim["operations"]
    verd = default_sim["verdict"]
    banner_cls = "ef-banner ef-banner--ok" if verd["pass_all"] else "ef-banner ef-banner--warn"

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .ef-wrap, .ef-wrap * { box-sizing:border-box; }
    .ef-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .ef-presets { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
    .ef-btn { display:inline-block; padding:9px 13px; border-radius:var(--radius-mark); font:600 12px/1.15 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .ef-btn:hover { border-color:var(--rust); }
    .ef-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .ef-btn--primary:hover { opacity:0.92; }
    .ef-workbench { display:grid; grid-template-columns:minmax(0,0.95fr) minmax(0,1.25fr); gap:16px; align-items:start; }
    .ef-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .ef-panel h3 { margin:0 0 10px; font:600 15px/1.3 var(--font-display); color:var(--ink); }
    .ef-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .ef-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .ef-field--full { grid-column:1 / -1; }
    .ef-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .ef-label strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .ef-select { width:100%; max-width:100%; padding:7px 9px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); font:500 13px/1.25 var(--font-body); }
    .ef-range { width:100%; max-width:100%; accent-color:var(--rust); cursor:pointer; }
    .ef-banner { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--line); font-size:14px; line-height:1.45; color:var(--ink); margin-bottom:12px; }
    .ef-banner--ok { border-left:4px solid var(--rust); background:var(--peach-soft); }
    .ef-banner--warn { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .ef-metrics { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .ef-metric { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .ef-metric__k { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .ef-metric__v { font:700 15.5px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:3px; overflow-wrap:anywhere; }
    .ef-metric__sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .ef-charts { display:grid; grid-template-columns:1fr; gap:14px; margin-top:14px; }
    .ef-chart-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px; min-width:0; }
    .ef-chart-card h3 { margin:0 0 8px; font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .ef-ladder { display:grid; grid-template-columns:1fr; gap:8px; margin-top:10px; }
    .ef-rung { background:var(--paper); border:1px solid var(--line); border-left:3px solid var(--rust); border-radius:var(--radius-mark); padding:9px 12px; font-size:14px; line-height:1.45; }
    .ef-rung strong { color:var(--ink); }
    .ef-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:8px 0 0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    @media (max-width:860px) {
      .ef-workbench { grid-template-columns:1fr; }
    }
    @media (max-width:640px) {
      .ef-controls, .ef-metrics { grid-template-columns:1fr; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Release Gating &amp; Judge Calibration</span>
            <span class="ev-pill">5 Pipelines &middot; 4 Surfaces &middot; 4 Bias Scenarios</span>
          </div>
          <h1>Continuous Eval Flywheel, LLM-as-Judge Calibration &amp; Shadow-Traffic A/B Lab</h1>
          <p class="sd-hero__ans">Compare Manual Vibe Checks, Single LLM-as-Judge, Calibrated Pairwise Panels, Golden Rubrics with Deterministic Verifiers, and Shadow-Traffic A/B with SPRT Auto-Stop across Code PR, Support RAG, Clinical Triage, and SQL BI surfaces. Quantify Cohen's kappa, statistical power (1 &minus; &beta;), judge bias distortion, regression escape risk, release cost, and time-to-verdict.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#eval-flywheel-lab">Launch Simulator</a>
            <a class="sd-btn" href="index.html">Portfolio Home</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>5 Pipelines</strong><span>Vibe Check to Shadow SPRT</span></div>
          <div class="sd-stat"><strong id="ef-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{inv_passed}/{inv_total} Pass</strong><span>CI Statistical Invariants</span></div>
          <div class="sd-stat"><strong><code>{_esc(receipt_sig[:10])}</code></strong><span>Receipt SHA-256</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap ef-wrap" id="eval-flywheel-lab">
      <section class="sd-sec">
        <div class="sd-card" style="border-left:4px solid var(--rust);">
          <div class="ev-pills"><span class="ev-pill ev-pill--rust">Everyday Mental Model</span></div>
          <h3>Checking a Restaurant Kitchen With a Calibrated Thermometer Instead of One Hungry Taster</h3>
          <p>Shipping a new model or prompt based on 20 manual prompts is like judging a 500-seat restaurant by tasting two spoons of soup. A single uncalibrated LLM judge is faster, but it behaves like a taster who always gives higher marks to bigger bowls (verbosity bias), whichever plate arrives first (position bias), or dishes cooked in its own style (self-preference). A reliable eval flywheel pairs objective kitchen thermometers (unit tests, SQL execution, citation checks) with a blind tasting panel calibrated against head-chef gold labels, then mirrors live dinner orders in shadow mode until a sequential stopping rule proves the dish is safe to serve.</p>
          <p class="sd-strip" style="margin-top:6px;"><strong>Plain Rule:</strong> Never trust a green release bar unless three numbers hold at once: human agreement (&kappa; &ge; 0.60), judge bias distortion (&lt; 3.0 pp), and statistical power (1 &minus; &beta; &ge; 80%).</p>
        </div>

        <div class="sd-card" style="margin-top:14px;">
          <div class="ev-pills"><span class="ev-pill">5-Rung Why-Ladder</span></div>
          <h3>From Ad-Hoc Vibe Checks to Statistically Powered Release Gates</h3>
          <div class="ef-ladder">
            <div class="ef-rung"><strong>Rung 1 &mdash; Why do manual vibe checks miss real production regressions?</strong> Reading 30 familiar prompts has high variance and low sample size N, leaving statistical power below 30% so 2&ndash;3% quality drops slip straight into production.</div>
            <div class="ef-rung"><strong>Rung 2 &mdash; Why does a single pointwise LLM judge give false green lights?</strong> Pointwise 1&ndash;5 grading absorbs 6&ndash;11 percentage points of verbosity, position, and self-preference distortion, masking real accuracy losses behind longer phrasing.</div>
            <div class="ef-rung"><strong>Rung 3 &mdash; Why do paired A/B panels and deterministic verifiers raise power at the same N?</strong> Comparing candidate and baseline on the exact same prompts cancels item-level variance, while programmatic verifiers (tests, SQL execution, citation checks) remove subjective scoring noise.</div>
            <div class="ef-rung"><strong>Rung 4 &mdash; Why anchor automated judges to a 5&ndash;15% human gold slice?</strong> Expert-labeled gold anchors calibrate judge thresholds, raising Cohen's kappa monotonically and catching silent judge drift before it corrupts release decisions.</div>
            <div class="ef-rung"><strong>Rung 5 &mdash; Why add shadow-traffic A/B with SPRT auto-stop on top of offline suites?</strong> Offline benchmarks miss live distribution shifts; Sequential Probability Ratio Testing monitors mirrored production traffic continuously and halts bad releases roughly 40% faster while keeping false-ship risk bounded.</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Interactive Eval Flywheel, Judge Calibration &amp; Shadow A/B Workbench</h2>
        <p class="sd-lead" id="ef-mode-note">Detecting runtime mode...</p>

        <div class="ef-presets" role="group" aria-label="Eval flywheel presets">
          {preset_buttons}
        </div>

        <div class="ef-workbench">
          <div class="ef-panel">
            <h3>Pipeline, Surface, Bias &amp; Power Controls</h3>
            <div class="ef-controls">
              <label class="ef-field ef-field--full">
                <span class="ef-label">Eval &amp; Release Pipeline</span>
                <select id="ef-pipeline" class="ef-select">{pipeline_options}</select>
              </label>
              <label class="ef-field">
                <span class="ef-label">Product Surface</span>
                <select id="ef-surface" class="ef-select">{surface_options}</select>
              </label>
              <label class="ef-field">
                <span class="ef-label">Bias / Drift Scenario</span>
                <select id="ef-bias" class="ef-select">{bias_options}</select>
              </label>
              <label class="ef-field">
                <span class="ef-label">Sample Size N <strong id="ef-n-val">{DEFAULT_CONFIG['sample_size_n']:,}</strong></span>
                <input id="ef-n" class="ef-range" type="range" min="100" max="5000" step="50" value="{DEFAULT_CONFIG['sample_size_n']}"/>
              </label>
              <label class="ef-field">
                <span class="ef-label">Min Detectable Effect <strong id="ef-mde-val">{DEFAULT_CONFIG['min_detectable_effect_pct']:.1f}%</strong></span>
                <input id="ef-mde" class="ef-range" type="range" min="0.5" max="5.0" step="0.1" value="{DEFAULT_CONFIG['min_detectable_effect_pct']:.1f}"/>
              </label>
              <label class="ef-field">
                <span class="ef-label">Human Gold Anchor <strong id="ef-anchor-val">{DEFAULT_CONFIG['human_gold_anchor_pct']:.1f}%</strong></span>
                <input id="ef-anchor" class="ef-range" type="range" min="0.0" max="25.0" step="1.0" value="{DEFAULT_CONFIG['human_gold_anchor_pct']:.1f}"/>
              </label>
              <label class="ef-field">
                <span class="ef-label">Significance &alpha; <strong id="ef-alpha-val">{DEFAULT_CONFIG['significance_alpha']:.2f}</strong></span>
                <input id="ef-alpha" class="ef-range" type="range" min="0.01" max="0.10" step="0.01" value="{DEFAULT_CONFIG['significance_alpha']:.2f}"/>
              </label>
            </div>
          </div>

          <div class="ef-panel">
            <h3>Live Calibration, Statistical Power &amp; Release-Gate Verdict</h3>
            <div id="ef-banner" class="{banner_cls}">
              <strong>{_esc(verd['label'])}</strong> &mdash;
              {_esc(default_sim['pipeline']['name'])} on {_esc(default_sim['surface']['short_label'])} achieves
              {pwr['statistical_power_pct']:.1f}% power, &kappa;={cal['cohens_kappa']:.3f}, and {risk['regression_escape_rate_pct']:.2f}% escape risk.
            </div>

            <div class="ef-metrics">
              <div class="ef-metric">
                <div class="ef-metric__k">Statistical Power (1&minus;&beta;)</div>
                <div class="ef-metric__v" id="ef-m-power">{pwr['statistical_power_pct']:.1f}%</div>
                <div class="ef-metric__sub" id="ef-m-power-sub">z={pwr['z_statistic']:.2f} vs z_crit={pwr['z_critical']:.2f} (Need N&ge;{pwr['required_n_for_80_power']:,})</div>
              </div>
              <div class="ef-metric">
                <div class="ef-metric__k">Cohen's Kappa (&kappa;)</div>
                <div class="ef-metric__v" id="ef-m-kappa">{cal['cohens_kappa']:.3f}</div>
                <div class="ef-metric__sub" id="ef-m-kappa-sub">{cal['gold_anchor_samples']:,} human gold anchors</div>
              </div>
              <div class="ef-metric">
                <div class="ef-metric__k">Regression Escape Risk</div>
                <div class="ef-metric__v" id="ef-m-escape">{risk['regression_escape_rate_pct']:.2f}%</div>
                <div class="ef-metric__sub" id="ef-m-escape-sub">False-ship probability under drift</div>
              </div>
              <div class="ef-metric">
                <div class="ef-metric__k">Judge Bias Distortion</div>
                <div class="ef-metric__v" id="ef-m-bias">{cal['judge_bias_distortion_pp']:.2f} pp</div>
                <div class="ef-metric__sub" id="ef-m-bias-sub">Gate threshold &lt; 3.00 pp</div>
              </div>
              <div class="ef-metric">
                <div class="ef-metric__k">Eval Cost / Release</div>
                <div class="ef-metric__v" id="ef-m-cost">${ops['eval_cost_usd']:.2f}</div>
                <div class="ef-metric__sub" id="ef-m-cost-sub">Includes ${ops['gold_anchor_cost_usd']:.0f} gold labels</div>
              </div>
              <div class="ef-metric">
                <div class="ef-metric__k">Time-to-Verdict</div>
                <div class="ef-metric__v" id="ef-m-time">{ops['time_to_verdict_hours']:.2f} h</div>
                <div class="ef-metric__sub" id="ef-m-time-sub">{"SPRT early-stop active" if cal['uses_sprt'] else "Fixed-horizon evaluation"}</div>
              </div>
            </div>
          </div>
        </div>

        <div class="ef-charts">
          <div class="ef-chart-card">
            <h3>Statistical Power (1 &minus; &beta;) vs. Sample Size (N) Across MDE Thresholds</h3>
            <div id="ef-power-host">{initial_power_svg}</div>
          </div>
          <div class="ef-chart-card">
            <h3>Pipeline Agreement (Cohen's &kappa;) vs. Regression Escape Rate Across 5 Pipelines</h3>
            <div id="ef-kappa-host">{initial_kappa_svg}</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Reference Release-Gating Benchmark Matrix</h2>
        <p class="sd-lead">Verified evaluation profiles spanning calibrated pairwise panels, biased single LLM judges, deterministic SQL verifiers, SPRT shadow traffic, underpowered clinical sets, and manual vibe checks.</p>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>Pipeline</th>
                <th>Surface</th>
                <th>Bias Scenario</th>
                <th>Sample / MDE</th>
                <th>Kappa (&kappa;)</th>
                <th>Power</th>
                <th>Bias</th>
                <th>Escape</th>
                <th>Cost</th>
                <th>Time</th>
                <th>Verdict</th>
              </tr>
            </thead>
            <tbody>{bench_rows}</tbody>
          </table>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Signed CI Verification Receipt</h2>
        <p class="sd-lead">Canonical timestamp-free SHA-256 receipt verifying {inv_passed}/{inv_total} deterministic evaluation invariants: <code>{_esc(receipt_sig)}</code></p>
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
        <pre class="ef-pre">PYTHONPATH=src python3 -m ai_jobs.eval_flywheel_lab --write
PYTHONPATH=src python3 -m ai_jobs.eval_flywheel_lab --verify</pre>
      </section>
    </main>

    <script>
    (function() {{
      const PAYLOAD = {payload_json_safe};
      const PIPELINE_CATALOG = PAYLOAD.pipelines;
      const SURFACE_CATALOG = PAYLOAD.surfaces;
      const BIAS_CATALOG = PAYLOAD.bias_scenarios;
      const PIPELINE_ORDER = PAYLOAD.pipeline_order;
      const SURFACE_ORDER = PAYLOAD.surface_order;
      const BIAS_ORDER = PAYLOAD.bias_order;
      const DEFAULT_CONFIG = PAYLOAD.default_config;

      let liveMode = false;

      function round2(v) {{
        return Math.round(Number(v) * 100) / 100;
      }}

      function round4(v) {{
        return Math.round(Number(v) * 10000) / 10000;
      }}

      function erfStatic(x) {{
        const sign = x < 0 ? -1 : 1;
        const ax = Math.abs(x);
        const t = 1.0 / (1.0 + 0.3275911 * ax);
        const y = 1.0 - (((((1.061405429 * t - 1.453152027) * t + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t) * Math.exp(-ax * ax);
        return sign * y;
      }}

      function normCdfStatic(x) {{
        return 0.5 * (1.0 + erfStatic(x / Math.SQRT2));
      }}

      function normPpfStatic(p) {{
        const a = [
          -3.969683028665376e01,
          2.209460984245205e02,
          -2.759285104469687e02,
          1.383577518672690e02,
          -3.066479806614716e01,
          2.506628277459239e00,
        ];
        const b = [
          -5.447609879822406e01,
          1.615858368580409e02,
          -1.556989798598866e02,
          6.680131188771972e01,
          -1.328068155288572e01,
        ];
        const c = [
          -7.784894002430293e-03,
          -3.223964580411365e-01,
          -2.400758277161838e00,
          -2.549732539343734e00,
          4.374664141464968e00,
          2.938163982698783e00,
        ];
        const d = [
          7.784695709041462e-03,
          3.224671290700398e-01,
          2.445134137142996e00,
          3.754408661907416e00,
        ];
        const pLow = 0.02425;
        const pHigh = 1.0 - pLow;
        if (p < pLow) {{
          const q = Math.sqrt(-2.0 * Math.log(p));
          return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) /
            ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0);
        }}
        if (p <= pHigh) {{
          const q = p - 0.5;
          const r = q * q;
          return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q /
            (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1.0);
        }}
        const q = Math.sqrt(-2.0 * Math.log(1.0 - p));
        return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) /
          ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1.0);
      }}

      function evaluateSingleStatic(pipeline, surface, bias, sampleSizeN, mdePct, goldAnchorPct, alpha) {{
        const anchorMitigation = 1.0 - (0.018 * goldAnchorPct);
        const effectiveResistance = Math.min(
          0.95,
          Number(pipeline.bias_resistance) + Number(pipeline.verifier_bonus) * Number(surface.verifier_coverage)
        );
        const judgeBiasDistortionPp = Number(bias.raw_bias_pp) * (1.0 - effectiveResistance) * anchorMitigation;

        const verifierLift = Number(pipeline.verifier_bonus) * Number(surface.verifier_coverage);
        const ambiguityDrag = Number(surface.domain_ambiguity) * (1.0 - 0.55 * Number(pipeline.bias_resistance));
        const biasDrag = Number(bias.kappa_penalty) * (1.0 - Number(pipeline.bias_resistance));
        const anchorLift = Number(pipeline.kappa_anchor_gain) * goldAnchorPct;
        const rawKappa = Number(pipeline.base_kappa) + verifierLift - ambiguityDrag - biasDrag + anchorLift;
        const cohensKappa = Math.max(0.05, Math.min(0.98, rawKappa));

        const p0 = Number(surface.baseline_pass_rate);
        const delta = mdePct / 100.0;
        const effectiveDelta = delta * (0.55 + 0.45 * cohensKappa);
        const se = Math.sqrt((2.0 * p0 * (1.0 - p0) * Number(pipeline.variance_mult)) / Number(sampleSizeN));
        const zCrit = normPpfStatic(1.0 - (alpha / 2.0));
        const zStat = effectiveDelta / Math.max(se, 1e-9);
        const rawPower = normCdfStatic(zStat - zCrit) + normCdfStatic(-zStat - zCrit);
        const statisticalPowerPct = Math.max(0.0, Math.min(100.0, rawPower * 100.0));

        const zBeta80 = normPpfStatic(0.80);
        const reqNFloat = (2.0 * p0 * (1.0 - p0) * Number(pipeline.variance_mult) * Math.pow(zCrit + zBeta80, 2)) /
          Math.max(effectiveDelta * effectiveDelta, 1e-9);
        const requiredNFor80Power = Math.max(100, Math.ceil(reqNFloat));

        const type2Miss = 1.0 - (statisticalPowerPct / 100.0);
        const usesSprt = Boolean(pipeline.uses_sprt);
        const driftExposure = usesSprt ? 0.35 : 1.0;
        const baseHazard = Number(bias.regression_hazard_pp) * driftExposure;
        const escapeRaw = (
          baseHazard * (0.35 + 0.65 * type2Miss) +
          0.65 * judgeBiasDistortionPp +
          4.5 * (1.0 - cohensKappa) * type2Miss
        );
        const regressionEscapeRatePct = Math.max(0.2, Math.min(45.0, escapeRaw));

        const sprtMult = usesSprt ? Number(pipeline.sprt_speedup_factor) : 1.0;
        const goldSamples = Number(sampleSizeN) * (goldAnchorPct / 100.0);
        const pipelineSampleCost = Number(sampleSizeN) * sprtMult * Number(pipeline.cost_per_sample_usd);
        const goldAnchorCost = goldSamples * Number(surface.human_gold_cost_per_sample_usd);
        const evalCostUsd = Number(pipeline.fixed_overhead_usd) + pipelineSampleCost + goldAnchorCost;

        const trafficMult = usesSprt ? Number(surface.traffic_qps_mult) : 1.0;
        const execHours = (
          Number(pipeline.base_hours) +
          (Number(sampleSizeN) / 1000.0) * Number(pipeline.hours_per_1k_n) * trafficMult
        ) * sprtMult;
        const anchorHours = goldSamples / 120.0;
        const timeToVerdictHours = execHours + anchorHours;

        let verdictCode = "SHIP_READY";
        let verdictLabel = "SHIP_READY \u2014 Calibrated Judge, >=80% Power & Bounded Regression Risk";
        let passAll = true;
        if (judgeBiasDistortionPp >= 3.0 || cohensKappa < 0.60) {{
          verdictCode = "BIASED";
          verdictLabel = "BIASED \u2014 Judge Distortion or Low Human Agreement Blocks Release";
          passAll = false;
        }} else if (statisticalPowerPct < 80.0) {{
          verdictCode = "UNDERPOWERED";
          verdictLabel = "UNDERPOWERED \u2014 Statistical Power Below 80% Release Threshold";
          passAll = false;
        }}

        return {{
          pipeline_id: pipeline.id,
          pipeline_name: pipeline.name,
          pipeline_short: pipeline.short_label,
          surface_id: surface.id,
          surface_name: surface.name,
          surface_short: surface.short_label,
          bias_scenario: bias.id,
          bias_name: bias.name,
          bias_short: bias.short_label,
          uses_sprt: usesSprt,
          cohens_kappa: round4(cohensKappa),
          statistical_power_pct: round2(statisticalPowerPct),
          z_critical: round4(zCrit),
          z_statistic: round4(zStat),
          standard_error_pct: round4(se * 100.0),
          effective_mde_pct: round4(effectiveDelta * 100.0),
          required_n_for_80_power: requiredNFor80Power,
          regression_escape_rate_pct: round2(regressionEscapeRatePct),
          judge_bias_distortion_pp: round2(judgeBiasDistortionPp),
          eval_cost_usd: round2(evalCostUsd),
          gold_anchor_cost_usd: round2(goldAnchorCost),
          gold_anchor_samples: Math.round(goldSamples),
          time_to_verdict_hours: round2(timeToVerdictHours),
          verdict_code: verdictCode,
          verdict_label: verdictLabel,
          pass_all: passAll,
        }};
      }}

      function simulateEvalFlywheelStatic(rawCfg) {{
        const cfg = Object.assign({{}}, DEFAULT_CONFIG, rawCfg || {{}});
        const pipeline = PIPELINE_CATALOG[cfg.pipeline_id] || PIPELINE_CATALOG[DEFAULT_CONFIG.pipeline_id];
        const surface = SURFACE_CATALOG[cfg.surface_id] || SURFACE_CATALOG[DEFAULT_CONFIG.surface_id];
        const bias = BIAS_CATALOG[cfg.bias_scenario] || BIAS_CATALOG[DEFAULT_CONFIG.bias_scenario];
        const sampleSizeN = Number(cfg.sample_size_n);
        const mdePct = Number(cfg.min_detectable_effect_pct);
        const goldAnchorPct = Number(cfg.human_gold_anchor_pct);
        const alpha = Number(cfg.significance_alpha);

        const primary = evaluateSingleStatic(pipeline, surface, bias, sampleSizeN, mdePct, goldAnchorPct, alpha);
        const pipelineComparison = PIPELINE_ORDER.map((pid) =>
          evaluateSingleStatic(PIPELINE_CATALOG[pid], surface, bias, sampleSizeN, mdePct, goldAnchorPct, alpha)
        );
        const surfaceComparison = SURFACE_ORDER.map((sid) =>
          evaluateSingleStatic(pipeline, SURFACE_CATALOG[sid], bias, sampleSizeN, mdePct, goldAnchorPct, alpha)
        );
        const biasComparison = BIAS_ORDER.map((bid) =>
          evaluateSingleStatic(pipeline, surface, BIAS_CATALOG[bid], sampleSizeN, mdePct, goldAnchorPct, alpha)
        );

        const nGrid = [100, 300, 600, 1000, 1500, 2500, 3500, 5000];
        const mdeGrid = [1.0, 2.0, 3.0, 4.0];
        const powerCurves = {{}};
        mdeGrid.forEach((m) => {{
          const mKey = m.toFixed(1);
          powerCurves[mKey] = nGrid.map((nv) => {{
            const pt = evaluateSingleStatic(pipeline, surface, bias, nv, m, goldAnchorPct, alpha);
            return {{ n: nv, power_pct: pt.statistical_power_pct, escape_pct: pt.regression_escape_rate_pct }};
          }});
        }});

        return {{
          config: cfg,
          pipeline: pipeline,
          surface: surface,
          bias: bias,
          calibration: {{
            cohens_kappa: primary.cohens_kappa,
            judge_bias_distortion_pp: primary.judge_bias_distortion_pp,
            gold_anchor_samples: primary.gold_anchor_samples,
            uses_sprt: primary.uses_sprt,
          }},
          power_stats: {{
            statistical_power_pct: primary.statistical_power_pct,
            z_critical: primary.z_critical,
            z_statistic: primary.z_statistic,
            standard_error_pct: primary.standard_error_pct,
            effective_mde_pct: primary.effective_mde_pct,
            required_n_for_80_power: primary.required_n_for_80_power,
          }},
          risk: {{
            regression_escape_rate_pct: primary.regression_escape_rate_pct,
          }},
          operations: {{
            eval_cost_usd: primary.eval_cost_usd,
            gold_anchor_cost_usd: primary.gold_anchor_cost_usd,
            time_to_verdict_hours: primary.time_to_verdict_hours,
          }},
          verdict: {{
            code: primary.verdict_code,
            label: primary.verdict_label,
            pass_all: primary.pass_all,
          }},
          pipeline_comparison: pipelineComparison,
          surface_comparison: surfaceComparison,
          bias_comparison: biasComparison,
          power_curves: powerCurves,
          mode: "static_browser_simulator",
        }};
      }}

      function escHtml(s) {{
        return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
      }}

      function renderPowerSvg(sim) {{
        const w = 720, h = 290;
        const padL = 62, padR = 138, padT = 38, padB = 48;
        const plotW = w - padL - padR;
        const plotH = h - padT - padB;
        const curves = sim.power_curves;
        const curN = Number(sim.config.sample_size_n);
        const curMde = Number(sim.config.min_detectable_effect_pct);
        const curAlpha = Number(sim.config.significance_alpha);
        const curPower = Number(sim.power_stats.statistical_power_pct);

        const minN = 100.0, maxN = 5000.0;
        const sx = (nv) => padL + ((Math.max(minN, Math.min(maxN, nv)) - minN) / (maxN - minN)) * plotW;
        const sy = (pwr) => padT + plotH - (Math.max(0.0, Math.min(100.0, pwr)) / 100.0) * plotH;

        const mdeKeys = ["1.0", "2.0", "3.0", "4.0"];
        const strokeMap = {{
          "1.0": ["var(--muted)", "4 4", 1.7],
          "2.0": ["var(--mark-2)", "6 3", 2.0],
          "3.0": ["var(--mark-1)", "", 2.2],
          "4.0": ["var(--rust-dark)", "2 2", 2.0],
        }};

        const out = [
          `<svg class="sd-svg" id="ef-svg-power" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="Statistical power versus sample size N across minimum detectable effect thresholds">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`
        ];

        [0, 25, 50, 75, 100].forEach((yv) => {{
          const yy = sy(yv);
          out.push(`<line x1="${{padL}}" y1="${{yy.toFixed(1)}}" x2="${{padL + plotW}}" y2="${{yy.toFixed(1)}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{padL - 8}}" y="${{(yy + 3.5).toFixed(1)}}" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{yv}}%</text>`);
        }});
        [100, 1000, 2000, 3000, 4000, 5000].forEach((nt) => {{
          const xx = sx(nt);
          out.push(`<line x1="${{xx.toFixed(1)}}" y1="${{padT}}" x2="${{xx.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{xx.toFixed(1)}}" y="${{padT + plotH + 16}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{nt.toLocaleString()}}</text>`);
        }});

        const y80 = sy(80.0);
        out.push(`<line x1="${{padL}}" y1="${{y80.toFixed(1)}}" x2="${{padL + plotW}}" y2="${{y80.toFixed(1)}}" stroke="var(--hold)" stroke-width="1.4" stroke-dasharray="5 3"/>`);
        out.push(`<text x="${{padL + plotW - 4}}" y="${{(y80 - 5).toFixed(1)}}" text-anchor="end" fill="var(--hold)" font-family="var(--font-label)" font-size="10" font-weight="700">80% Release Power Floor</text>`);

        out.push(`<line x1="${{padL}}" y1="${{padT}}" x2="${{padL}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        out.push(`<line x1="${{padL}}" y1="${{padT + plotH}}" x2="${{padL + plotW}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);

        let closestMdeKey = mdeKeys[0];
        let bestDiff = Math.abs(Number(mdeKeys[0]) - curMde);
        mdeKeys.forEach((mk) => {{
          const d = Math.abs(Number(mk) - curMde);
          if (d < bestDiff) {{ bestDiff = d; closestMdeKey = mk; }}
        }});

        mdeKeys.forEach((mk, idx) => {{
          const pts = curves[mk];
          const isNearest = mk === closestMdeKey;
          const [baseStroke, dash, baseW] = strokeMap[mk];
          const stroke = isNearest ? "var(--rust)" : baseStroke;
          const sw = isNearest ? 2.8 : baseW;
          const dashAttr = (dash && !isNearest) ? ` stroke-dasharray="${{dash}}"` : "";
          const polyPts = pts.map((p) => `${{sx(Number(p.n)).toFixed(1)}},${{sy(Number(p.power_pct)).toFixed(1)}}`).join(" ");
          out.push(`<polyline fill="none" stroke="${{stroke}}" stroke-width="${{sw.toFixed(1)}}"${{dashAttr}} points="${{polyPts}}"/>`);
          const ly = padT + 18 + idx * 28;
          const lx = padL + plotW + 14;
          out.push(`<line x1="${{lx}}" y1="${{ly}}" x2="${{lx + 18}}" y2="${{ly}}" stroke="${{stroke}}" stroke-width="${{sw.toFixed(1)}}"${{dashAttr}}/>`);
          out.push(`<text x="${{lx + 24}}" y="${{ly + 4}}" fill="${{isNearest ? "var(--rust)" : "var(--ink)"}}" font-family="var(--font-label)" font-size="10.5" font-weight="${{isNearest ? "700" : "500"}}">MDE ${{mk}}%</text>`);
        }});

        const cx = sx(curN);
        const cy = sy(curPower);
        out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="10" fill="none" stroke="var(--rust)" stroke-width="2" stroke-dasharray="3 2"/>`);
        out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="5.5" fill="var(--rust)" stroke="var(--paper)" stroke-width="1.5"/>`);
        const lblAnchor = cx > padL + plotW - 135 ? "end" : "start";
        const lblDx = lblAnchor === "end" ? -12 : 12;
        const lblY = Math.max(padT + 14, cy - 10);
        out.push(`<text x="${{(cx + lblDx).toFixed(1)}}" y="${{lblY.toFixed(1)}}" text-anchor="${{lblAnchor}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="700">${{curPower.toFixed(1)}}% (N=${{curN.toLocaleString()}}, MDE=${{curMde.toFixed(1)}}%)</text>`);

        out.push(`<text x="${{(padL + plotW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Evaluation Sample Size (N) at Two-Sided \u03b1 = ${{curAlpha.toFixed(2)}}</text>`);
        out.push(`<text x="16" y="${{(padT + plotH / 2).toFixed(1)}}" text-anchor="middle" transform="rotate(-90 16 ${{(padT + plotH / 2).toFixed(1)}})" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Statistical Power 1 \u2212 \u03b2 (%)</text>`);
        out.push(`<text x="${{padL}}" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">${{escHtml(sim.pipeline.short_label)}} \u00b7 ${{escHtml(sim.surface.short_label)}} \u00b7 Need N \u2265 ${{Number(sim.power_stats.required_n_for_80_power).toLocaleString()}} for 80%</text>`);
        out.push("</svg>");
        return out.join("");
      }}

      function renderKappaEscapeSvg(sim) {{
        const w = 720, h = 270;
        const padL = 62, padR = 148, padT = 38, padB = 48;
        const plotW = w - padL - padR;
        const plotH = h - padT - padB;
        const rows = sim.pipeline_comparison;
        const activePid = sim.pipeline.id;

        const maxEscape = Math.max(12.0, ...rows.map((r) => Number(r.regression_escape_rate_pct) * 1.18));
        const sx = (k) => padL + Math.max(0.0, Math.min(1.0, k)) * plotW;
        const sy = (esc) => padT + plotH - (Math.max(0.0, Math.min(maxEscape, esc)) / maxEscape) * plotH;

        const fillMap = {{
          vibe_check_manual: "var(--muted)",
          single_llm_judge: "var(--hold)",
          calibrated_pairwise_panel: "var(--mark-2)",
          golden_rubric_plus_verifiers: "var(--mark-1)",
          shadow_ab_sprt_autostop: "var(--rust-dark)",
        }};

        const out = [
          `<svg class="sd-svg" id="ef-svg-kappa-escape" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="Pipeline agreement Cohens kappa versus regression escape rate across 5 evaluation pipelines">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`
        ];

        const tzX = sx(0.60);
        const tzY = sy(Math.min(5.0, maxEscape));
        const tzW = padL + plotW - tzX;
        const tzH = (padT + plotH) - tzY;
        out.push(`<rect x="${{tzX.toFixed(1)}}" y="${{tzY.toFixed(1)}}" width="${{tzW.toFixed(1)}}" height="${{tzH.toFixed(1)}}" fill="var(--peach-soft)" stroke="var(--line)" stroke-dasharray="3 3"/>`);
        out.push(`<text x="${{(padL + plotW - 6).toFixed(1)}}" y="${{(padT + plotH - 8).toFixed(1)}}" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="9.5" font-weight="700">Target Zone (\u03ba \u2265 0.60, Escape \u2264 5%)</text>`);

        for (let step = 0; step < 5; step++) {{
          const yv = maxEscape * (step / 4.0);
          const yy = sy(yv);
          out.push(`<line x1="${{padL}}" y1="${{yy.toFixed(1)}}" x2="${{padL + plotW}}" y2="${{yy.toFixed(1)}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{padL - 8}}" y="${{(yy + 3.5).toFixed(1)}}" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{yv.toFixed(1)}}%</text>`);
        }}
        [0.0, 0.2, 0.4, 0.6, 0.8, 1.0].forEach((kt) => {{
          const xx = sx(kt);
          out.push(`<line x1="${{xx.toFixed(1)}}" y1="${{padT}}" x2="${{xx.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{xx.toFixed(1)}}" y="${{padT + plotH + 16}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{kt.toFixed(1)}}</text>`);
        }});

        const xK60 = sx(0.60);
        out.push(`<line x1="${{xK60.toFixed(1)}}" y1="${{padT}}" x2="${{xK60.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--hold)" stroke-width="1.3" stroke-dasharray="5 3"/>`);
        out.push(`<line x1="${{padL}}" y1="${{padT}}" x2="${{padL}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        out.push(`<line x1="${{padL}}" y1="${{padT + plotH}}" x2="${{padL + plotW}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);

        rows.forEach((r, idx) => {{
          const pid = r.pipeline_id;
          const isActive = pid === activePid;
          const kx = sx(Number(r.cohens_kappa));
          const ey = sy(Number(r.regression_escape_rate_pct));
          const fill = isActive ? "var(--rust)" : fillMap[pid];
          if (isActive) {{
            out.push(`<circle cx="${{kx.toFixed(1)}}" cy="${{ey.toFixed(1)}}" r="11" fill="none" stroke="var(--rust)" stroke-width="2" stroke-dasharray="3 2"/>`);
          }}
          out.push(`<circle cx="${{kx.toFixed(1)}}" cy="${{ey.toFixed(1)}}" r="${{isActive ? "6.5" : "5.5"}}" fill="${{fill}}" stroke="var(--paper)" stroke-width="1.5"/>`);
          const lblAnchor = kx > padL + plotW - 95 ? "end" : "start";
          const lblDx = lblAnchor === "end" ? -10 : 10;
          const lblDy = idx % 2 === 0 ? -8 : 13;
          const lblY = Math.max(padT + 12, Math.min(padT + plotH - 6, ey + lblDy));
          out.push(`<text x="${{(kx + lblDx).toFixed(1)}}" y="${{lblY.toFixed(1)}}" text-anchor="${{lblAnchor}}" fill="${{isActive ? "var(--rust)" : "var(--ink)"}}" font-family="var(--font-label)" font-size="10" font-weight="${{isActive ? "700" : "600"}}">${{escHtml(r.pipeline_short)}} (${{Number(r.cohens_kappa).toFixed(2)}}, ${{Number(r.regression_escape_rate_pct).toFixed(1)}}%)</text>`);

          const ly = padT + 16 + idx * 28;
          const lx = padL + plotW + 14;
          out.push(`<circle cx="${{lx + 6}}" cy="${{ly}}" r="5" fill="${{fill}}" stroke="var(--paper)" stroke-width="1"/>`);
          out.push(`<text x="${{lx + 18}}" y="${{ly + 4}}" fill="${{isActive ? "var(--rust)" : "var(--ink)"}}" font-family="var(--font-label)" font-size="10.5" font-weight="${{isActive ? "700" : "500"}}">${{escHtml(r.pipeline_short)}}</text>`);
        }});

        out.push(`<text x="${{(padL + plotW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Human Agreement \u2014 Cohen's Kappa (\u03ba, Higher Is Better)</text>`);
        out.push(`<text x="16" y="${{(padT + plotH / 2).toFixed(1)}}" text-anchor="middle" transform="rotate(-90 16 ${{(padT + plotH / 2).toFixed(1)}})" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Regression Escape Rate (%, Lower Is Better)</text>`);
        out.push(`<text x="${{padL}}" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">${{escHtml(sim.bias.name)}} \u00b7 Gold Anchor=${{Number(sim.config.human_gold_anchor_pct).toFixed(0)}}% \u00b7 N=${{Number(sim.config.sample_size_n).toLocaleString()}}</text>`);
        out.push("</svg>");
        return out.join("");
      }}

      function readConfig() {{
        return {{
          pipeline_id: document.getElementById("ef-pipeline").value,
          surface_id: document.getElementById("ef-surface").value,
          bias_scenario: document.getElementById("ef-bias").value,
          sample_size_n: Number(document.getElementById("ef-n").value),
          min_detectable_effect_pct: Number(document.getElementById("ef-mde").value),
          human_gold_anchor_pct: Number(document.getElementById("ef-anchor").value),
          significance_alpha: Number(document.getElementById("ef-alpha").value),
        }};
      }}

      function syncLabels(cfg) {{
        document.getElementById("ef-n-val").textContent = cfg.sample_size_n.toLocaleString();
        document.getElementById("ef-mde-val").textContent = cfg.min_detectable_effect_pct.toFixed(1) + "%";
        document.getElementById("ef-anchor-val").textContent = cfg.human_gold_anchor_pct.toFixed(1) + "%";
        document.getElementById("ef-alpha-val").textContent = cfg.significance_alpha.toFixed(2);
      }}

      function applyResult(res) {{
        const cal = res.calibration;
        const pwr = res.power_stats;
        const risk = res.risk;
        const ops = res.operations;
        const verd = res.verdict;

        const banner = document.getElementById("ef-banner");
        banner.className = verd.pass_all ? "ef-banner ef-banner--ok" : "ef-banner ef-banner--warn";
        banner.innerHTML =
          `<strong>${{escHtml(verd.label)}}</strong> \u2014 ` +
          `${{escHtml(res.pipeline.name)}} on ${{escHtml(res.surface.short_label)}} achieves ` +
          `${{Number(pwr.statistical_power_pct).toFixed(1)}}% power, \u03ba=${{Number(cal.cohens_kappa).toFixed(3)}}, and ${{Number(risk.regression_escape_rate_pct).toFixed(2)}}% escape risk.`;

        document.getElementById("ef-m-power").textContent = Number(pwr.statistical_power_pct).toFixed(1) + "%";
        document.getElementById("ef-m-power-sub").textContent =
          `z=${{Number(pwr.z_statistic).toFixed(2)}} vs z_crit=${{Number(pwr.z_critical).toFixed(2)}} (Need N\u2265${{Number(pwr.required_n_for_80_power).toLocaleString()}})`;
        document.getElementById("ef-m-kappa").textContent = Number(cal.cohens_kappa).toFixed(3);
        document.getElementById("ef-m-kappa-sub").textContent =
          `${{Number(cal.gold_anchor_samples).toLocaleString()}} human gold anchors`;
        document.getElementById("ef-m-escape").textContent = Number(risk.regression_escape_rate_pct).toFixed(2) + "%";
        document.getElementById("ef-m-bias").textContent = Number(cal.judge_bias_distortion_pp).toFixed(2) + " pp";
        document.getElementById("ef-m-cost").textContent = "$" + Number(ops.eval_cost_usd).toFixed(2);
        document.getElementById("ef-m-cost-sub").textContent =
          `Includes $${{Number(ops.gold_anchor_cost_usd).toFixed(0)}} gold labels`;
        document.getElementById("ef-m-time").textContent = Number(ops.time_to_verdict_hours).toFixed(2) + " h";
        document.getElementById("ef-m-time-sub").textContent =
          cal.uses_sprt ? "SPRT early-stop active" : "Fixed-horizon evaluation";

        document.getElementById("ef-power-host").innerHTML = renderPowerSvg(res);
        document.getElementById("ef-kappa-host").innerHTML = renderKappaEscapeSvg(res);
      }}

      function runSimulation() {{
        const cfg = readConfig();
        syncLabels(cfg);
        if (liveMode) {{
          fetch("/api/eval-flywheel/simulate", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(cfg),
          }})
            .then((r) => (r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status))))
            .then((data) => applyResult(data))
            .catch(() => applyResult(simulateEvalFlywheelStatic(cfg)));
        }} else {{
          applyResult(simulateEvalFlywheelStatic(cfg));
        }}
      }}

      ["ef-pipeline", "ef-surface", "ef-bias", "ef-n", "ef-mde", "ef-anchor", "ef-alpha"].forEach((id) => {{
        const el = document.getElementById(id);
        if (el) {{
          el.addEventListener("input", runSimulation);
          el.addEventListener("change", runSimulation);
        }}
      }});

      document.querySelectorAll(".ef-presets .ef-btn").forEach((btn) => {{
        btn.addEventListener("click", () => {{
          document.querySelectorAll(".ef-presets .ef-btn").forEach((b) => b.classList.remove("ef-btn--primary"));
          btn.classList.add("ef-btn--primary");
          document.getElementById("ef-pipeline").value = btn.dataset.pipeline;
          document.getElementById("ef-surface").value = btn.dataset.surface;
          document.getElementById("ef-bias").value = btn.dataset.bias;
          document.getElementById("ef-n").value = btn.dataset.n;
          document.getElementById("ef-mde").value = btn.dataset.mde;
          document.getElementById("ef-anchor").value = btn.dataset.anchor;
          document.getElementById("ef-alpha").value = btn.dataset.alpha;
          runSimulation();
        }});
      }});

      fetch("runtime-mode.json")
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          const badge = document.getElementById("ef-mode-badge");
          const note = document.getElementById("ef-mode-note");
          if (badge) badge.textContent = liveMode ? "LIVE API" : "STATIC JS";
          if (note) {{
            note.textContent = liveMode
              ? "Connected to local Python backend (POST /api/eval-flywheel/simulate)."
              : "Running deterministic Python-parity simulator directly in your browser (zero server dependency).";
          }}
        }})
        .catch(() => {{
          liveMode = false;
          const badge = document.getElementById("ef-mode-badge");
          const note = document.getElementById("ef-mode-note");
          if (badge) badge.textContent = "STATIC JS";
          if (note) {{
            note.textContent = "Running deterministic Python-parity simulator directly in your browser (zero server dependency).";
          }}
        }});
    }})();
    </script>
    """
    return body, extra_style


def build_eval_flywheel_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the Continuous Eval Flywheel Lab page using build_site.page_shell."""
    body, extra_style = _build_eval_flywheel_body_and_style(receipt=receipt)
    return page_shell(
        "Continuous Eval Flywheel, LLM-as-Judge Calibration & Shadow-Traffic A/B Lab",
        "eval-flywheel-lab",
        body,
        extra_style=extra_style,
    )


def render_eval_flywheel_page(
    nav_fn: Callable[..., str],
    footer_fn: Callable[..., str],
    *,
    receipt: dict[str, Any] | None = None,
) -> str:
    """Render the complete self-contained Continuous Eval Flywheel Lab HTML page."""
    body, extra_style = _build_eval_flywheel_body_and_style(receipt=receipt)
    try:
        nav_html = nav_fn("eval-flywheel-lab")
    except TypeError:
        nav_html = nav_fn()
    footer_html = footer_fn()
    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8"/>\n'
        '  <meta name="viewport" content="width=device-width,initial-scale=1"/>\n'
        "  <title>Continuous Eval Flywheel, LLM-as-Judge Calibration &amp; Shadow-Traffic A/B Lab</title>\n"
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
