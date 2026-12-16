"""Interactive Test-Time Compute Scaling, Verification Trees & Reasoning Budget Lab page renderer.

Self-contained static + live-API dual-mode workbench:
  - Server-renders 2 theme-aware inline SVGs using ONLY site/kit/tokens.css
    variables (zero hardcoded hex colors, zero external CDN assets):
      (a) Scaled Accuracy (%) vs. Samples N (1..64) across 5 strategies showing
          weak-ORM reward-hacking saturation vs. executable unit-test oracle
      (b) Cost per Solved Problem ($) vs. Scaled Accuracy (%) Pareto frontier
          with 10x-larger 1-shot iso-FLOP reference marker
  - Includes plain-language Everyday Mental Model and 5-Rung Why-Ladder.
  - Probes runtime-mode.json first: on live workbench_server.py calls
    POST /api/testtime-scaling/simulate; on static GitHub Pages runs an exact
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

from ai_jobs.testtime_scaling_lab import (
    BENCHMARK_CATALOG,
    BENCHMARK_ORDER,
    DEFAULT_CONFIG,
    STRATEGY_CATALOG,
    STRATEGY_ORDER,
    VERIFIER_CATALOG,
    VERIFIER_ORDER,
    load_or_run_receipt,
    simulate_testtime_scaling,
)


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def _fmt_tokens(tok: int) -> str:
    if tok >= 1_000_000:
        return f"{tok / 1_000_000:.2f}M"
    if tok >= 1000:
        return f"{tok / 1000:.1f}k"
    return f"{tok:,}"


def _render_scaling_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware Scaled Accuracy (%) vs. Samples N (1..64) SVG."""
    w, h = 720, 300
    pad_l, pad_r, pad_t, pad_b = 58, 166, 38, 48
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    curves = sim["sample_curves"]
    refs = sim["reference_curves"]
    active_sid = sim["strategy"]["id"]
    cur_n = int(sim["config"]["samples_n"])
    cur_acc = float(sim["accuracy_metrics"]["scaled_accuracy_pct"])

    min_log_x = 0.0  # log2(1)
    max_log_x = 6.0  # log2(64)

    def sx(n_val: float) -> float:
        clamped = max(1.0, min(64.0, n_val))
        return pad_l + ((math.log2(clamped) - min_log_x) / (max_log_x - min_log_x)) * plot_w

    def sy(acc_pct: float) -> float:
        clamped = max(0.0, min(100.0, acc_pct))
        return pad_t + plot_h - (clamped / 100.0) * plot_h

    stroke_map = {
        "greedy_single_pass": ("var(--mark-3)", "4 3", 1.8),
        "best_of_n_orm": ("var(--mark-2)", "", 2.0),
        "majority_vote_sc": ("var(--rust-dark)", "6 3", 2.0),
        "prm_beam_tree_search": ("var(--mark-1)", "", 2.2),
        "adaptive_budget_forcing_r1": ("var(--espresso-rule)", "2 2", 2.0),
    }

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="tt-svg-scaling" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="Scaled solve accuracy versus parallel samples N from 1 to 64 across 5 strategies with weak-ORM saturation and executable oracle bounds">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
    ]

    # Horizontal gridlines (0..100%)
    for yv in (0, 20, 40, 60, 80, 100):
        yy = sy(float(yv))
        parts.append(
            f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{pad_l + plot_w}" y2="{yy:.1f}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{pad_l - 8}" y="{yy + 3.5:.1f}" text-anchor="end" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10">{yv}%</text>'
        )

    # Vertical gridlines (N = 1, 2, 4, 8, 16, 32, 64)
    for n_tick in (1, 2, 4, 8, 16, 32, 64):
        xx = sx(float(n_tick))
        parts.append(
            f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{pad_t + plot_h}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{xx:.1f}" y="{pad_t + plot_h + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">N={n_tick}</text>'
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

    # Reference overlays: Executable Oracle ceiling vs Weak ORM 7B saturation
    oracle_pts = " ".join(
        f"{sx(float(p['samples_n'])):.1f},{sy(float(p['scaled_accuracy_pct'])):.1f}"
        for p in refs["executable_oracle_bon"]
    )
    weak_pts = " ".join(
        f"{sx(float(p['samples_n'])):.1f},{sy(float(p['scaled_accuracy_pct'])):.1f}"
        for p in refs["weak_orm_7b_bon"]
    )
    parts.append(
        f'<polyline fill="none" stroke="var(--ink)" stroke-width="1.4" stroke-dasharray="1 3" points="{oracle_pts}"/>'
    )
    parts.append(
        f'<polyline fill="none" stroke="var(--hold)" stroke-width="1.8" stroke-dasharray="5 3" points="{weak_pts}"/>'
    )

    # 5 Strategy polylines & legend
    for idx, sid in enumerate(STRATEGY_ORDER):
        pts = curves[sid]
        is_active = sid == active_sid
        base_stroke, dash, base_w = stroke_map[sid]
        stroke = "var(--rust)" if is_active else base_stroke
        sw = 3.0 if is_active else base_w
        dash_attr = f' stroke-dasharray="{dash}"' if (dash and not is_active) else ""
        poly_pts = " ".join(
            f"{sx(float(p['samples_n'])):.1f},{sy(float(p['scaled_accuracy_pct'])):.1f}" for p in pts
        )
        parts.append(
            f'<polyline fill="none" stroke="{stroke}" stroke-width="{sw:.1f}"{dash_attr} points="{poly_pts}"/>'
        )

        ly = pad_t + 14 + idx * 24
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

    # Legend entries for Weak ORM & Oracle references
    lx = pad_l + plot_w + 14
    ly_weak = pad_t + 14 + len(STRATEGY_ORDER) * 24 + 8
    parts.append(
        f'<line x1="{lx}" y1="{ly_weak}" x2="{lx + 18}" y2="{ly_weak}" stroke="var(--hold)" '
        f'stroke-width="1.8" stroke-dasharray="5 3"/>'
    )
    parts.append(
        f'<text x="{lx + 24}" y="{ly_weak + 4}" fill="var(--hold)" font-family="var(--font-label)" '
        f'font-size="10" font-weight="600">Weak ORM Ref</text>'
    )
    ly_orc = ly_weak + 20
    parts.append(
        f'<line x1="{lx}" y1="{ly_orc}" x2="{lx + 18}" y2="{ly_orc}" stroke="var(--ink)" '
        f'stroke-width="1.4" stroke-dasharray="1 3"/>'
    )
    parts.append(
        f'<text x="{lx + 24}" y="{ly_orc + 4}" fill="var(--muted)" font-family="var(--font-label)" '
        f'font-size="10" font-weight="600">Oracle Ceiling</text>'
    )

    # Active operating point marker
    cx = sx(float(cur_n))
    cy = sy(cur_acc)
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
        f'{cur_acc:.1f}% @ N={cur_n}</text>'
    )

    # Axis titles & subtitle
    parts.append(
        f'<text x="{pad_l + plot_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Parallel Samples / Tree Branches N (Log2 Scale: Weak-ORM Saturation vs. Executable Oracle)</text>'
    )
    parts.append(
        f'<text x="15" y="{pad_t + plot_h / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 15 {pad_t + plot_h / 2:.1f})" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Scaled Solve Accuracy (%)</text>'
    )
    parts.append(
        f'<text x="{pad_l}" y="22" fill="var(--ink)" font-family="var(--font-label)" '
        f'font-size="11" font-weight="600">{_esc(sim["benchmark"]["short_label"])} &middot; '
        f'{_esc(sim["verifier"]["short_label"])} &middot; Budget={sim["config"]["thinking_budget_tokens"]:,} tok</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _render_pareto_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware Cost per Solved Problem ($) vs. Scaled Accuracy (%) Pareto SVG."""
    w, h = 720, 290
    pad_l, pad_r, pad_t, pad_b = 64, 166, 38, 48
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    curves = sim["sample_curves"]
    active_sid = sim["strategy"]["id"]
    cur_cost = float(sim["compute_economics"]["cost_per_solved_problem_usd"])
    cur_acc = float(sim["accuracy_metrics"]["scaled_accuracy_pct"])
    large_cost = float(sim["compute_economics"]["large_10x_cost_per_solved_usd"])
    large_acc = float(sim["compute_economics"]["large_10x_1shot_acc_pct"])

    min_log_x = -2.5  # ~$0.003
    max_log_x = 0.7   # ~$5.00

    def sx(cost_usd: float) -> float:
        lv = max(min_log_x, min(max_log_x, math.log10(max(cost_usd, 0.003))))
        return pad_l + ((lv - min_log_x) / (max_log_x - min_log_x)) * plot_w

    def sy(acc_pct: float) -> float:
        clamped = max(0.0, min(100.0, acc_pct))
        return pad_t + plot_h - (clamped / 100.0) * plot_h

    stroke_map = {
        "greedy_single_pass": ("var(--mark-3)", "4 3", 1.8),
        "best_of_n_orm": ("var(--mark-2)", "", 2.0),
        "majority_vote_sc": ("var(--rust-dark)", "6 3", 2.0),
        "prm_beam_tree_search": ("var(--mark-1)", "", 2.2),
        "adaptive_budget_forcing_r1": ("var(--espresso-rule)", "2 2", 2.0),
    }

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="tt-svg-pareto" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="Cost per solved problem versus scaled solve accuracy Pareto frontier across 5 strategies">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
    ]

    # Horizontal gridlines (0..100%)
    for yv in (0, 20, 40, 60, 80, 100):
        yy = sy(float(yv))
        parts.append(
            f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{pad_l + plot_w}" y2="{yy:.1f}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{pad_l - 8}" y="{yy + 3.5:.1f}" text-anchor="end" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10">{yv}%</text>'
        )

    # Log10 vertical gridlines ($0.01..$5.00)
    for xv, xlbl in ((0.005, "$0.005"), (0.01, "$0.01"), (0.05, "$0.05"), (0.10, "$0.10"), (0.50, "$0.50"), (1.50, "$1.50"), (5.00, "$5.00")):
        xx = sx(xv)
        parts.append(
            f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{pad_t + plot_h}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{xx:.1f}" y="{pad_t + plot_h + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10">{xlbl}</text>'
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

    # Pareto trajectories across N=1..64
    for idx, sid in enumerate(STRATEGY_ORDER):
        pts = curves[sid]
        is_active = sid == active_sid
        base_stroke, dash, base_w = stroke_map[sid]
        stroke = "var(--rust)" if is_active else base_stroke
        sw = 3.0 if is_active else base_w
        dash_attr = f' stroke-dasharray="{dash}"' if (dash and not is_active) else ""
        poly_pts = " ".join(
            f"{sx(float(p['cost_per_solved_problem_usd'])):.1f},{sy(float(p['scaled_accuracy_pct'])):.1f}"
            for p in pts
        )
        parts.append(
            f'<polyline fill="none" stroke="{stroke}" stroke-width="{sw:.1f}"{dash_attr} points="{poly_pts}"/>'
        )
        for p in pts:
            px = sx(float(p["cost_per_solved_problem_usd"]))
            py = sy(float(p["scaled_accuracy_pct"]))
            parts.append(
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="{3.2 if is_active else 2.4}" fill="{stroke}"/>'
            )

        ly = pad_t + 14 + idx * 24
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

    # 10x-Larger 1-Shot Reference Diamond
    rx = sx(large_cost)
    ry = sy(large_acc)
    parts.append(
        f'<polygon points="{rx:.1f},{ry - 6.5:.1f} {rx + 6.5:.1f},{ry:.1f} {rx:.1f},{ry + 6.5:.1f} {rx - 6.5:.1f},{ry:.1f}" '
        f'fill="var(--hold)" stroke="var(--paper)" stroke-width="1.3"/>'
    )
    lx = pad_l + plot_w + 14
    ly_10x = pad_t + 14 + len(STRATEGY_ORDER) * 24 + 12
    parts.append(
        f'<polygon points="{lx + 9:.1f},{ly_10x - 5:.1f} {lx + 14:.1f},{ly_10x:.1f} {lx + 9:.1f},{ly_10x + 5:.1f} {lx + 4:.1f},{ly_10x:.1f}" '
        f'fill="var(--hold)"/>'
    )
    parts.append(
        f'<text x="{lx + 24}" y="{ly_10x + 4}" fill="var(--hold)" font-family="var(--font-label)" '
        f'font-size="10" font-weight="600">10x 1-Shot Ref</text>'
    )

    # Active operating point
    cx = sx(cur_cost)
    cy = sy(cur_acc)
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
        f'${cur_cost:.3f} / solved &middot; {cur_acc:.1f}%</text>'
    )

    parts.append(
        f'<text x="{pad_l + plot_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Cost per Solved Problem (USD, Log10 Scale &mdash; Upper-Left Is Pareto Optimal)</text>'
    )
    parts.append(
        f'<text x="15" y="{pad_t + plot_h / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 15 {pad_t + plot_h / 2:.1f})" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Scaled Solve Accuracy (%)</text>'
    )
    parts.append(
        f'<text x="{pad_l}" y="22" fill="var(--ink)" font-family="var(--font-label)" '
        f'font-size="11" font-weight="600">Pareto Frontier &middot; Token Price ${sim["config"]["cost_per_1m_tokens_usd"]:.2f}/1M &middot; 10x 1-Shot: {large_acc:.1f}% @ ${large_cost:.3f}</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _build_testtime_scaling_body_and_style(receipt: dict[str, Any] | None = None) -> tuple[str, str]:
    """Return (body_html, extra_style) for the Test-Time Compute Scaling Lab page."""
    receipt_data = receipt if receipt is not None else load_or_run_receipt()
    default_sim = receipt_data.get("default_simulation") or simulate_testtime_scaling(DEFAULT_CONFIG)
    benchmarks = receipt_data.get("benchmarks") or []
    invariants = receipt_data.get("invariants") or []
    inv_passed = int(receipt_data.get("invariants_passed", 0))
    inv_total = int(receipt_data.get("invariants_total", 8))
    receipt_sig = str(receipt_data.get("signature", "unverified"))

    payload_json_safe = json.dumps(
        {
            "strategies": STRATEGY_CATALOG,
            "benchmarks": BENCHMARK_CATALOG,
            "verifiers": VERIFIER_CATALOG,
            "strategy_order": list(STRATEGY_ORDER),
            "benchmark_order": list(BENCHMARK_ORDER),
            "verifier_order": list(VERIFIER_ORDER),
            "default_config": DEFAULT_CONFIG,
        }
    ).replace("</", "<\\/")

    preset_defs = [
        ("prm_beam_tree_search", "math_olympiad_aime", "calibrated_prm_32b", 4096, 16, 32.0, 3.0, "AIME PRM Tree N=16"),
        ("best_of_n_orm", "math_olympiad_aime", "weak_orm_7b", 4096, 64, 32.0, 3.0, "Weak ORM Reward Hack N=64"),
        ("best_of_n_orm", "swe_repo_patch", "executable_unit_test_oracle", 4096, 16, 28.0, 3.0, "SWE Unit-Test Oracle N=16"),
        ("prm_beam_tree_search", "formal_proof_lean", "executable_unit_test_oracle", 8192, 32, 22.0, 3.0, "Lean 4 Kernel Tree N=32"),
        ("adaptive_budget_forcing_r1", "math_olympiad_aime", "calibrated_prm_32b", 16384, 8, 32.0, 3.0, "R1 Budget Forcing 16k"),
        ("majority_vote_sc", "arc_grid_synthesis", "no_verifier", 4096, 16, 30.0, 2.5, "ARC Majority Vote (No RM)"),
    ]
    preset_buttons = "".join(
        f'<button type="button" class="tt-btn{" tt-btn--primary" if (sid == DEFAULT_CONFIG["strategy_id"] and bid == DEFAULT_CONFIG["benchmark_id"] and vid == DEFAULT_CONFIG["verifier_tier"] and n_val == DEFAULT_CONFIG["samples_n"]) else ""}" '
        f'data-strategy="{_esc(sid)}" data-benchmark="{_esc(bid)}" data-verifier="{_esc(vid)}" '
        f'data-budget="{budget}" data-samples="{n_val}" data-pass1="{pass1}" '
        f'data-cost="{cost_m}">{_esc(lbl)}</button>'
        for sid, bid, vid, budget, n_val, pass1, cost_m, lbl in preset_defs
    )

    strategy_options = "".join(
        f'<option value="{_esc(sid)}"{" selected" if sid == DEFAULT_CONFIG["strategy_id"] else ""}>{_esc(STRATEGY_CATALOG[sid]["name"])}</option>'
        for sid in STRATEGY_ORDER
    )
    benchmark_options = "".join(
        f'<option value="{_esc(bid)}"{" selected" if bid == DEFAULT_CONFIG["benchmark_id"] else ""}>{_esc(BENCHMARK_CATALOG[bid]["name"])}</option>'
        for bid in BENCHMARK_ORDER
    )
    verifier_options = "".join(
        f'<option value="{_esc(vid)}"{" selected" if vid == DEFAULT_CONFIG["verifier_tier"] else ""}>{_esc(VERIFIER_CATALOG[vid]["name"])}</option>'
        for vid in VERIFIER_ORDER
    )

    bench_rows = "".join(
        f"<tr>"
        f"<td><strong>{_esc(b['strategy_name'])}</strong></td>"
        f"<td>{_esc(b['benchmark_name'])}</td>"
        f"<td>{_esc(b['verifier_name'])}</td>"
        f"<td>{b['samples_n']} / {_fmt_tokens(int(b['thinking_budget_tokens']))}</td>"
        f"<td><strong>{b['scaled_accuracy_pct']:.1f}%</strong> (+{b['accuracy_gain_over_greedy_pp']:.1f} pp)</td>"
        f"<td>{b['saturation_gap_pp']:.1f} pp</td>"
        f"<td>{_fmt_tokens(int(b['total_reasoning_tokens']))}</td>"
        f"<td>{b['wall_clock_latency_sec']:.1f} s</td>"
        f"<td><strong>${b['cost_per_solved_problem_usd']:.4f}</strong></td>"
        f"<td>{'YES' if b['iso_flop_small_beats_10x'] else 'NO'}</td>"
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

    initial_scaling_svg = _render_scaling_svg(default_sim)
    initial_pareto_svg = _render_pareto_svg(default_sim)
    acc = default_sim["accuracy_metrics"]
    econ = default_sim["compute_economics"]
    verd = default_sim["verdict"]
    banner_cls = "tt-banner tt-banner--ok" if verd["status"] == "PASS" else "tt-banner tt-banner--warn"

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .tt-wrap, .tt-wrap * { box-sizing:border-box; }
    .tt-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .tt-presets { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
    .tt-btn { display:inline-block; padding:9px 13px; border-radius:var(--radius-mark); font:600 12px/1.15 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .tt-btn:hover { border-color:var(--rust); }
    .tt-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .tt-btn--primary:hover { opacity:0.92; }
    .tt-workbench { display:grid; grid-template-columns:minmax(0,0.95fr) minmax(0,1.25fr); gap:16px; align-items:start; }
    .tt-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .tt-panel h3 { margin:0 0 10px; font:600 15px/1.3 var(--font-display); color:var(--ink); }
    .tt-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .tt-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .tt-field--wide { grid-column:1 / -1; }
    .tt-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .tt-label strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .tt-select { width:100%; max-width:100%; padding:7px 9px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); font:500 13px/1.25 var(--font-body); }
    .tt-range { width:100%; max-width:100%; accent-color:var(--rust); cursor:pointer; }
    .tt-banner { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--line); font-size:14px; line-height:1.45; color:var(--ink); margin-bottom:12px; }
    .tt-banner--ok { border-left:4px solid var(--rust); background:var(--peach-soft); }
    .tt-banner--warn { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .tt-metrics { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .tt-metric { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .tt-metric__k { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .tt-metric__v { font:700 15.5px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:3px; overflow-wrap:anywhere; }
    .tt-metric__sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .tt-charts { display:grid; grid-template-columns:1fr; gap:14px; margin-top:14px; }
    .tt-chart-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px; min-width:0; }
    .tt-chart-card h3 { margin:0 0 8px; font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .tt-ladder { display:grid; grid-template-columns:1fr; gap:8px; margin-top:10px; }
    .tt-rung { background:var(--paper); border:1px solid var(--line); border-left:3px solid var(--rust); border-radius:var(--radius-mark); padding:9px 12px; font-size:14px; line-height:1.45; }
    .tt-rung strong { color:var(--ink); }
    .tt-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:8px 0 0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    @media (max-width:860px) {
      .tt-workbench { grid-template-columns:1fr; }
    }
    @media (max-width:640px) {
      .tt-controls, .tt-metrics { grid-template-columns:1fr; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Inference-Time Scaling &amp; Verification Economics</span>
            <span class="ev-pill">5 Strategies &middot; 4 Benchmarks &middot; 4 Verifier Tiers</span>
          </div>
          <h1>Test-Time Compute Scaling, Verification Trees &amp; Reasoning Budget Lab</h1>
          <p class="sd-hero__ans">Compare Greedy 1-Shot, Best-of-N ORM, Self-Consistency Majority Vote, PRM Beam Tree Search, and Adaptive Budget Forcing (R1) across Math Olympiad (AIME), SWE-bench Repo Patches, Lean 4 Formal Proofs, and ARC-AGI Grid Synthesis. Measure verifier reward-hacking saturation, cost per solved problem, and when a small model plus search beats a 10x-larger 1-shot model.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#testtime-scaling-lab">Launch Simulator</a>
            <a class="sd-btn" href="kernel-fusion-lab.html">Kernel Fusion Lab</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>5 Strategies</strong><span>Greedy to PRM &amp; R1</span></div>
          <div class="sd-stat"><strong id="tt-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{inv_passed}/{inv_total} Pass</strong><span>CI Scaling Invariants</span></div>
          <div class="sd-stat"><strong><code>{_esc(receipt_sig[:10])}</code></strong><span>Receipt SHA-256</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap tt-wrap" id="testtime-scaling-lab">
      <section class="sd-sec">
        <div class="sd-card" style="border-left:4px solid var(--rust);">
          <div class="ev-pills"><span class="ev-pill ev-pill--rust">Everyday Mental Model</span></div>
          <h3>Checking a Padlock With a Spare Key Ring vs. Guessing Blindly in the Dark</h3>
          <p>Imagine trying to open a tricky padlock. A 10x-bigger person hitting it once with a hammer (a 10x-larger 1-shot model) still fails half the time. A smaller person who tries 16 keys (parallel sampling) wins almost every time <em>only if they can hear the click when a key works</em> (a strong verifier). If they wear thick earplugs (no verifier), trying 16 keys wastes effort because they still pick randomly. If they rely on a shaky listener who mistakes loud scrapes for clicks (a weak 7B Outcome Reward Model), trying 64 keys actually backfires because the listener picks the flashiest wrong key (Goodhart reward hacking). Giving the model a real mechanical lock-check (an executable unit-test sandbox or Lean proof kernel) turns extra compute directly into solved problems at a fraction of the 10x-model bill.</p>
          <p class="sd-strip" style="margin-top:6px;"><strong>Plain Rule:</strong> Test-time search only converts compute into accuracy as fast as your verifier separates right answers from plausible-looking wrong ones.</p>
        </div>

        <div class="sd-card" style="margin-top:14px;">
          <div class="ev-pills"><span class="ev-pill">5-Rung Why-Ladder</span></div>
          <h3>From Naive Best-of-N to Calibrated Verification Trees &amp; Iso-FLOP Crossover</h3>
          <div class="tt-ladder">
            <div class="tt-rung"><strong>Rung 1 &mdash; Why does sampling N=16 without a verifier fail for Best-of-N?</strong> Generating 16 chains raises the chance that <em>some</em> chain is right (pass@16), but without a scorer or majority vote you pick uniformly at random and stay stuck at pass@1 while paying 16x tokens.</div>
            <div class="tt-rung"><strong>Rung 2 &mdash; Why does a weak 7B ORM saturate and dip at N=64?</strong> As sample count grows, extreme-value search exploits blind spots in an uncalibrated reward model (Goodhart's Law), opening a 40+ pp saturation gap below the true oracle ceiling.</div>
            <div class="tt-rung"><strong>Rung 3 &mdash; Why does PRM Beam Tree Search beat flat Best-of-N?</strong> Scoring intermediate reasoning steps lets the search prune broken algebra or dead proof branches early, spending compute only on valid partial paths and cutting reward-hacking drift.</div>
            <div class="tt-rung"><strong>Rung 4 &mdash; Why does Adaptive Budget Forcing (R1 / s1) scale with thinking tokens?</strong> Extending sequential self-verification loops raises single-chain pass@1 before parallel branching even starts, and adaptive early exit stops sampling once confidence converges.</div>
            <div class="tt-rung"><strong>Rung 5 &mdash; When does a small model plus search beat a 10x-larger 1-shot model?</strong> Whenever a calibrated PRM or executable test oracle exists, 4&ndash;16 samples on a cheaper model surpass the 10x model's 1-shot accuracy at a lower dollar cost per solved problem.</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Interactive Test-Time Compute &amp; Verifier Workbench</h2>
        <p class="sd-lead" id="tt-mode-note">Detecting runtime mode...</p>

        <div class="tt-presets" role="group" aria-label="Test-time scaling presets">
          {preset_buttons}
        </div>

        <div class="tt-workbench">
          <div class="tt-panel">
            <h3>Strategy, Benchmark, Verifier &amp; Budget Controls</h3>
            <div class="tt-controls">
              <label class="tt-field tt-field--wide">
                <span class="tt-label">Compute Strategy</span>
                <select id="tt-strategy" class="tt-select">{strategy_options}</select>
              </label>
              <label class="tt-field">
                <span class="tt-label">Reasoning Benchmark</span>
                <select id="tt-benchmark" class="tt-select">{benchmark_options}</select>
              </label>
              <label class="tt-field">
                <span class="tt-label">Verifier Tier</span>
                <select id="tt-verifier" class="tt-select">{verifier_options}</select>
              </label>
              <label class="tt-field">
                <span class="tt-label">Thinking Budget <strong id="tt-budget-val">{DEFAULT_CONFIG['thinking_budget_tokens']:,} tok</strong></span>
                <input id="tt-budget" class="tt-range" type="range" min="512" max="32768" step="512" value="{DEFAULT_CONFIG['thinking_budget_tokens']}"/>
              </label>
              <label class="tt-field">
                <span class="tt-label">Parallel Samples N <strong id="tt-samples-val">{DEFAULT_CONFIG['samples_n']}</strong></span>
                <input id="tt-samples" class="tt-range" type="range" min="1" max="64" step="1" value="{DEFAULT_CONFIG['samples_n']}"/>
              </label>
              <label class="tt-field">
                <span class="tt-label">Base Pass@1 <strong id="tt-pass1-val">{DEFAULT_CONFIG['base_pass1_pct']:.1f}%</strong></span>
                <input id="tt-pass1" class="tt-range" type="range" min="5" max="75" step="1" value="{int(DEFAULT_CONFIG['base_pass1_pct'])}"/>
              </label>
              <label class="tt-field">
                <span class="tt-label">Token Price / 1M <strong id="tt-cost-val">${DEFAULT_CONFIG['cost_per_1m_tokens_usd']:.2f}</strong></span>
                <input id="tt-cost" class="tt-range" type="range" min="0.5" max="15.0" step="0.5" value="{DEFAULT_CONFIG['cost_per_1m_tokens_usd']}"/>
              </label>
            </div>
          </div>

          <div class="tt-panel">
            <h3>Live Scaling Accuracy, Saturation Gap &amp; Unit-Economics Verdict</h3>
            <div id="tt-banner" class="{banner_cls}">
              <strong>{_esc(verd['label'])}</strong> &mdash;
              {_esc(default_sim['strategy']['name'])} on {_esc(default_sim['benchmark']['short_label'])} with {_esc(default_sim['verifier']['short_label'])} reaches
              {acc['scaled_accuracy_pct']:.1f}% (+{acc['accuracy_gain_over_greedy_pp']:.1f} pp over greedy) at ${econ['cost_per_solved_problem_usd']:.4f} / solved problem.
            </div>

            <div class="tt-metrics">
              <div class="tt-metric">
                <div class="tt-metric__k">Scaled Solve Accuracy</div>
                <div class="tt-metric__v" id="tt-m-acc">{acc['scaled_accuracy_pct']:.1f}%</div>
                <div class="tt-metric__sub" id="tt-m-acc-sub">+{acc['accuracy_gain_over_greedy_pp']:.1f} pp vs greedy ({acc['greedy_baseline_acc_pct']:.1f}%)</div>
              </div>
              <div class="tt-metric">
                <div class="tt-metric__k">Reward-Hack Saturation Gap</div>
                <div class="tt-metric__v" id="tt-m-gap">{acc['saturation_gap_pp']:.1f} pp</div>
                <div class="tt-metric__sub" id="tt-m-gap-sub">Oracle ceiling {acc['oracle_ceiling_pct']:.1f}%</div>
              </div>
              <div class="tt-metric">
                <div class="tt-metric__k">Cost / Solved Problem</div>
                <div class="tt-metric__v" id="tt-m-cost">${econ['cost_per_solved_problem_usd']:.4f}</div>
                <div class="tt-metric__sub" id="tt-m-cost-sub">Raw ${econ['cost_per_problem_usd']:.4f} / problem</div>
              </div>
              <div class="tt-metric">
                <div class="tt-metric__k">Total Reasoning Tokens</div>
                <div class="tt-metric__v" id="tt-m-tok">{_fmt_tokens(int(econ['total_reasoning_tokens']))}</div>
                <div class="tt-metric__sub" id="tt-m-tok-sub">Eff N={econ['effective_n_spent']:.1f} samples</div>
              </div>
              <div class="tt-metric">
                <div class="tt-metric__k">Wall-Clock Latency</div>
                <div class="tt-metric__v" id="tt-m-lat">{econ['wall_clock_latency_sec']:.1f} s</div>
                <div class="tt-metric__sub" id="tt-m-lat-sub">Batched decode + verifier</div>
              </div>
              <div class="tt-metric">
                <div class="tt-metric__k">Iso-FLOP vs. 10x 1-Shot</div>
                <div class="tt-metric__v" id="tt-m-iso">{'SMALL+SEARCH WINS' if econ['iso_flop_small_beats_10x'] else '10X 1-SHOT WINS'}</div>
                <div class="tt-metric__sub" id="tt-m-iso-sub">10x ref: {econ['large_10x_1shot_acc_pct']:.1f}% @ ${econ['large_10x_cost_per_solved_usd']:.4f}</div>
              </div>
            </div>
          </div>
        </div>

        <div class="tt-charts">
          <div class="tt-chart-card">
            <h3>Scaled Solve Accuracy (%) vs. Samples N (1&ndash;64): Weak-ORM Saturation vs. Executable Oracle</h3>
            <div id="tt-scaling-host">{initial_scaling_svg}</div>
          </div>
          <div class="tt-chart-card">
            <h3>Cost per Solved Problem ($) vs. Scaled Solve Accuracy (%) Pareto Frontier</h3>
            <div id="tt-pareto-host">{initial_pareto_svg}</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Reference Test-Time Compute Benchmark Matrix</h2>
        <p class="sd-lead">Verified scaling profiles comparing PRM tree search, weak-ORM reward hacking, executable unit-test and Lean 4 oracles, R1 budget forcing, and unverified majority voting.</p>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>Strategy</th>
                <th>Benchmark</th>
                <th>Verifier</th>
                <th>N / Budget</th>
                <th>Scaled Acc (Gain)</th>
                <th>Sat Gap</th>
                <th>Tokens</th>
                <th>Latency</th>
                <th>Cost / Solved</th>
                <th>Beats 10x?</th>
                <th>Verdict</th>
              </tr>
            </thead>
            <tbody>{bench_rows}</tbody>
          </table>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Signed CI Verification Receipt</h2>
        <p class="sd-lead">Canonical timestamp-free SHA-256 receipt verifying {inv_passed}/{inv_total} deterministic test-time compute invariants: <code>{_esc(receipt_sig)}</code></p>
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
        <pre class="tt-pre">PYTHONPATH=src python3 -m ai_jobs.testtime_scaling_lab --write
PYTHONPATH=src python3 -m ai_jobs.testtime_scaling_lab --verify</pre>
      </section>
    </main>

    <script>
    (function() {{
      const PAYLOAD = {payload_json_safe};
      const STRATEGY_CATALOG = PAYLOAD.strategies;
      const BENCHMARK_CATALOG = PAYLOAD.benchmarks;
      const VERIFIER_CATALOG = PAYLOAD.verifiers;
      const STRATEGY_ORDER = PAYLOAD.strategy_order;
      const BENCHMARK_ORDER = PAYLOAD.benchmark_order;
      const VERIFIER_ORDER = PAYLOAD.verifier_order;
      const DEFAULT_CONFIG = PAYLOAD.default_config;

      const DECODE_TOK_PER_SEC = 85.0;
      const PREFILL_TOK_PER_SEC = 4000.0;
      const BATCH_PARALLELISM = 8.0;

      let liveMode = false;

      function round2(v) {{
        return Math.round(Number(v) * 100) / 100;
      }}

      function round4(v) {{
        return Math.round(Number(v) * 10000) / 10000;
      }}

      function chainPass1Static(strategy, bench, thinkingBudgetTokens, basePass1Pct) {{
        const p0 = Number(basePass1Pct) / 100.0;
        const bNorm = Math.log2(Number(thinkingBudgetTokens) / 512.0) / 6.0;
        const budgetGain = Number(strategy.budget_sensitivity) * (1.0 - Math.exp(-2.4 * bNorm));
        const pChain = p0 + (0.96 - p0) * budgetGain * Number(bench.difficulty_factor);
        return Math.max(0.01, Math.min(0.985, pChain));
      }}

      function evaluateSingleStatic(strategy, bench, verifier, thinkingBudgetTokens, samplesN, basePass1Pct, costPer1mTokensUsd) {{
        const greedySpec = STRATEGY_CATALOG.greedy_single_pass;
        const greedyP = chainPass1Static(greedySpec, bench, thinkingBudgetTokens, basePass1Pct);
        const greedyAccPct = greedyP * 100.0;

        const pChain = chainPass1Static(strategy, bench, thinkingBudgetTokens, basePass1Pct);
        const nReq = Number(samplesN);
        const q = Number(verifier.selection_precision);
        const h = Number(verifier.reward_hack_rate);
        const logRatio = samplesN > 1 ? Math.log(nReq) / Math.log(64.0) : 0.0;

        let effectiveNSpent = 1.0;
        let pOracle = pChain;
        let pScaled = pChain;

        if (strategy.uses_samples) {{
          const nInd = 1.0 + Math.pow(nReq - 1.0, 0.82);
          if (strategy.uses_tree_pruning) {{
            const treeBoost = verifier.step_level ? Number(bench.step_branching_gain) : (q > 0.0 ? 1.02 : 0.90);
            const nTree = 1.0 + Math.pow(nReq - 1.0, 0.78) * treeBoost;
            pOracle = Math.min(0.992, 1.0 - Math.pow(1.0 - pChain, nTree));
            let effSel = 0.06;
            if (q > 0.0) {{
              const stepBonus = verifier.step_level ? 0.03 : 0.0;
              const hackDamp = verifier.step_level ? 0.0 : 0.65;
              effSel = Math.max(0.0, Math.min(0.995, (q + stepBonus) - hackDamp * h * Math.pow(logRatio, 1.15)));
            }}
            pScaled = pChain + (pOracle - pChain) * effSel;
            effectiveNSpent = nReq;
          }} else if (strategy.uses_majority_vote) {{
            pOracle = Math.min(0.985, 1.0 - Math.pow(1.0 - pChain, nInd));
            const scBase = 0.60 * Number(bench.consensus_coherence) * (1.0 - 0.14 / Math.sqrt(nReq));
            let effSel = scBase;
            if (q > 0.0) {{
              const verSel = Math.max(0.0, q - 0.55 * h * Math.pow(logRatio, 1.15));
              effSel = Math.max(scBase, scBase + 0.55 * (verSel - scBase));
            }}
            pScaled = pChain + (pOracle - pChain) * effSel;
            effectiveNSpent = nReq;
          }} else if (strategy.uses_budget_forcing) {{
            pOracle = Math.min(0.985, 1.0 - Math.pow(1.0 - pChain, nInd));
            const internalFloor = 0.42;
            let effSel = internalFloor;
            if (q > 0.0) {{
              const verSel = Math.max(0.0, q - 0.45 * h * Math.pow(logRatio, 1.15));
              effSel = Math.max(internalFloor, verSel);
            }}
            pScaled = pChain + (pOracle - pChain) * effSel;
            effectiveNSpent = 1.0 + (nReq - 1.0) * (0.55 + 0.45 / Math.sqrt(nReq));
          }} else {{
            pOracle = Math.min(0.985, 1.0 - Math.pow(1.0 - pChain, nInd));
            const effSel = q <= 0.0 ? 0.0 : Math.max(0.0, q - h * Math.pow(logRatio, 1.15));
            pScaled = pChain + (pOracle - pChain) * effSel;
            effectiveNSpent = nReq;
          }}
        }}

        const scaledAccuracyPct = Math.max(0.0, Math.min(98.5, pScaled * 100.0));
        const oracleCeilingPct = Math.max(0.0, Math.min(98.5, pOracle * 100.0));
        const accuracyGainOverGreedyPp = scaledAccuracyPct - greedyAccPct;
        const saturationGapPp = Math.max(0.0, oracleCeilingPct - scaledAccuracyPct);

        const thinkingTokensPerSample =
          Number(bench.base_output_tokens) + Number(strategy.thinking_budget_mult) * Number(thinkingBudgetTokens);
        const promptTotalTokens = Number(bench.prompt_tokens) * (1.0 + 0.25 * (effectiveNSpent - 1.0));
        const genTotalTokens = effectiveNSpent * thinkingTokensPerSample;
        const verifierOverheadTokens = strategy.uses_samples
          ? genTotalTokens * Number(verifier.verifier_cost_overhead)
          : 0.0;
        const totalReasoningTokens = Math.round(promptTotalTokens + genTotalTokens + verifierOverheadTokens);

        const prefillSec = Number(bench.prompt_tokens) / PREFILL_TOK_PER_SEC;
        const batchSlowdown = 1.0 + 0.18 * Math.log2(Math.max(1.0, effectiveNSpent));
        const serialWaves = Math.max(1.0, effectiveNSpent / BATCH_PARALLELISM);
        const decodeSec =
          (thinkingTokensPerSample / DECODE_TOK_PER_SEC) *
          batchSlowdown *
          (1.0 + 0.35 * (serialWaves - 1.0));
        const verifierSec = strategy.uses_samples
          ? (effectiveNSpent * Number(verifier.verifier_latency_ms_per_sample)) / 1000.0
          : 0.0;
        const wallClockLatencySec = prefillSec + decodeSec + verifierSec;

        const costPerProblemUsd = (totalReasoningTokens / 1000000.0) * Number(costPer1mTokensUsd);
        const costPerSolvedProblemUsd = costPerProblemUsd / Math.max(scaledAccuracyPct / 100.0, 0.01);

        const greedyTokens1x =
          Number(bench.prompt_tokens) +
          Number(bench.base_output_tokens) +
          Number(greedySpec.thinking_budget_mult) * Number(thinkingBudgetTokens);
        const large10xIsoFlopTokens = 10.0 * greedyTokens1x;
        const large10x1shotAccPct = Math.min(96.0, Number(basePass1Pct) + Number(bench.large_10x_1shot_gain_pp));
        const large10xCostPerProblemUsd = (large10xIsoFlopTokens / 1000000.0) * Number(costPer1mTokensUsd);
        const large10xCostPerSolvedUsd = large10xCostPerProblemUsd / Math.max(large10x1shotAccPct / 100.0, 0.01);
        const isoFlopBudgetRatio = totalReasoningTokens / Math.max(large10xIsoFlopTokens, 1.0);
        const isoFlopSmallBeats10x =
          scaledAccuracyPct > large10x1shotAccPct && costPerSolvedProblemUsd < large10xCostPerSolvedUsd;

        let verdictStatus = "PASS";
        let verdictCode = "PASS";
        let verdictLabel = "PASS \u2014 High-Leverage Test-Time Compute Scaling Within Budget";
        let passAll = true;
        if (strategy.uses_verifier && !strategy.uses_budget_forcing && q <= 0.0 && samplesN >= 4) {{
          verdictStatus = "FAIL";
          verdictCode = "FAIL_UNVERIFIED_SEARCH_WASTE";
          verdictLabel = "FAIL \u2014 Unverified Search Waste (Sampling N>=4 Without a Verifier or Majority Vote)";
          passAll = false;
        }} else if (costPerSolvedProblemUsd > 1.50 || scaledAccuracyPct < 20.0) {{
          verdictStatus = "FAIL";
          verdictCode = "FAIL_COST_OR_ACCURACY_FLOOR";
          verdictLabel = "FAIL \u2014 Cost per Solved Problem Exceeds $1.50 or Accuracy Below 20% Floor";
          passAll = false;
        }} else if (saturationGapPp >= 15.0) {{
          verdictStatus = "WARN";
          verdictCode = "WARN_REWARD_HACKING_SATURATION";
          verdictLabel = "WARN \u2014 Verifier Reward-Hacking Saturation Gap >= 15 pp (Upgrade Verifier or Cap N)";
          passAll = true;
        }} else if (!strategy.uses_samples) {{
          verdictStatus = "WARN";
          verdictCode = "WARN_GREEDY_BASELINE_ONLY";
          verdictLabel = "WARN \u2014 Greedy 1-Shot Baseline (No Test-Time Compute Scaling Applied)";
          passAll = true;
        }}

        return {{
          strategy_id: strategy.id,
          strategy_name: strategy.name,
          strategy_short: strategy.short_label,
          benchmark_id: bench.id,
          benchmark_short: bench.short_label,
          verifier_tier: verifier.id,
          verifier_short: verifier.short_label,
          effective_n_spent: round2(effectiveNSpent),
          greedy_baseline_acc_pct: round2(greedyAccPct),
          oracle_ceiling_pct: round2(oracleCeilingPct),
          scaled_accuracy_pct: round2(scaledAccuracyPct),
          accuracy_gain_over_greedy_pp: round2(accuracyGainOverGreedyPp),
          saturation_gap_pp: round2(saturationGapPp),
          total_reasoning_tokens: totalReasoningTokens,
          wall_clock_latency_sec: round2(wallClockLatencySec),
          cost_per_problem_usd: round4(costPerProblemUsd),
          cost_per_solved_problem_usd: round4(costPerSolvedProblemUsd),
          large_10x_1shot_acc_pct: round2(large10x1shotAccPct),
          large_10x_cost_per_solved_usd: round4(large10xCostPerSolvedUsd),
          iso_flop_budget_ratio: round2(isoFlopBudgetRatio),
          iso_flop_small_beats_10x: isoFlopSmallBeats10x,
          verdict_status: verdictStatus,
          verdict_code: verdictCode,
          verdict_label: verdictLabel,
          pass_all: passAll,
        }};
      }}

      function simulateTestTimeScalingStatic(rawCfg) {{
        const cfg = Object.assign({{}}, DEFAULT_CONFIG, rawCfg || {{}});
        const strategy = STRATEGY_CATALOG[cfg.strategy_id] || STRATEGY_CATALOG[DEFAULT_CONFIG.strategy_id];
        const bench = BENCHMARK_CATALOG[cfg.benchmark_id] || BENCHMARK_CATALOG[DEFAULT_CONFIG.benchmark_id];
        const verifier = VERIFIER_CATALOG[cfg.verifier_tier] || VERIFIER_CATALOG[DEFAULT_CONFIG.verifier_tier];
        const thinkingBudgetTokens = Number(cfg.thinking_budget_tokens);
        const samplesN = Number(cfg.samples_n);
        const basePass1Pct = Number(cfg.base_pass1_pct);
        const costPer1mTokensUsd = Number(cfg.cost_per_1m_tokens_usd);

        const primary = evaluateSingleStatic(strategy, bench, verifier, thinkingBudgetTokens, samplesN, basePass1Pct, costPer1mTokensUsd);
        const strategyComparison = STRATEGY_ORDER.map((sid) =>
          evaluateSingleStatic(STRATEGY_CATALOG[sid], bench, verifier, thinkingBudgetTokens, samplesN, basePass1Pct, costPer1mTokensUsd)
        );
        const verifierComparison = VERIFIER_ORDER.map((vid) =>
          evaluateSingleStatic(strategy, bench, VERIFIER_CATALOG[vid], thinkingBudgetTokens, samplesN, basePass1Pct, costPer1mTokensUsd)
        );

        const nGrid = [1, 2, 4, 8, 16, 32, 64];
        const sampleCurves = {{}};
        STRATEGY_ORDER.forEach((sid) => {{
          sampleCurves[sid] = nGrid.map((nVal) => {{
            const pt = evaluateSingleStatic(STRATEGY_CATALOG[sid], bench, verifier, thinkingBudgetTokens, nVal, basePass1Pct, costPer1mTokensUsd);
            return {{
              samples_n: nVal,
              scaled_accuracy_pct: pt.scaled_accuracy_pct,
              cost_per_solved_problem_usd: pt.cost_per_solved_problem_usd,
              saturation_gap_pp: pt.saturation_gap_pp,
            }};
          }});
        }});

        const referenceCurves = {{}};
        [
          ["weak_orm_7b_bon", "weak_orm_7b"],
          ["executable_oracle_bon", "executable_unit_test_oracle"],
        ].forEach(([refKey, refVid]) => {{
          referenceCurves[refKey] = nGrid.map((nVal) => {{
            const pt = evaluateSingleStatic(STRATEGY_CATALOG.best_of_n_orm, bench, VERIFIER_CATALOG[refVid], thinkingBudgetTokens, nVal, basePass1Pct, costPer1mTokensUsd);
            return {{
              samples_n: nVal,
              scaled_accuracy_pct: pt.scaled_accuracy_pct,
              cost_per_solved_problem_usd: pt.cost_per_solved_problem_usd,
            }};
          }});
        }});

        return {{
          config: cfg,
          strategy: strategy,
          benchmark: bench,
          verifier: verifier,
          accuracy_metrics: {{
            greedy_baseline_acc_pct: primary.greedy_baseline_acc_pct,
            oracle_ceiling_pct: primary.oracle_ceiling_pct,
            scaled_accuracy_pct: primary.scaled_accuracy_pct,
            accuracy_gain_over_greedy_pp: primary.accuracy_gain_over_greedy_pp,
            saturation_gap_pp: primary.saturation_gap_pp,
          }},
          compute_economics: {{
            effective_n_spent: primary.effective_n_spent,
            total_reasoning_tokens: primary.total_reasoning_tokens,
            wall_clock_latency_sec: primary.wall_clock_latency_sec,
            cost_per_problem_usd: primary.cost_per_problem_usd,
            cost_per_solved_problem_usd: primary.cost_per_solved_problem_usd,
            large_10x_1shot_acc_pct: primary.large_10x_1shot_acc_pct,
            large_10x_cost_per_solved_usd: primary.large_10x_cost_per_solved_usd,
            iso_flop_budget_ratio: primary.iso_flop_budget_ratio,
            iso_flop_small_beats_10x: primary.iso_flop_small_beats_10x,
          }},
          verdict: {{
            status: primary.verdict_status,
            code: primary.verdict_code,
            label: primary.verdict_label,
            pass_all: primary.pass_all,
          }},
          strategy_comparison: strategyComparison,
          verifier_comparison: verifierComparison,
          sample_curves: sampleCurves,
          reference_curves: referenceCurves,
          mode: "static_browser_simulator",
        }};
      }}

      function escHtml(s) {{
        return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
      }}

      function fmtTokens(t) {{
        const n = Number(t);
        if (n >= 1000000) return (n / 1000000).toFixed(2) + "M";
        if (n >= 1000) return (n / 1000).toFixed(1) + "k";
        return n.toLocaleString();
      }}

      function renderScalingSvg(sim) {{
        const w = 720, h = 300;
        const padL = 58, padR = 166, padT = 38, padB = 48;
        const plotW = w - padL - padR;
        const plotH = h - padT - padB;
        const curves = sim.sample_curves;
        const refs = sim.reference_curves;
        const activeSid = sim.strategy.id;
        const curN = Number(sim.config.samples_n);
        const curAcc = Number(sim.accuracy_metrics.scaled_accuracy_pct);

        const sx = (nv) => padL + (Math.log2(Math.max(1.0, Math.min(64.0, nv))) / 6.0) * plotW;
        const sy = (ap) => padT + plotH - (Math.max(0.0, Math.min(100.0, ap)) / 100.0) * plotH;

        const strokeMap = {{
          greedy_single_pass: ["var(--mark-3)", "4 3", 1.8],
          best_of_n_orm: ["var(--mark-2)", "", 2.0],
          majority_vote_sc: ["var(--rust-dark)", "6 3", 2.0],
          prm_beam_tree_search: ["var(--mark-1)", "", 2.2],
          adaptive_budget_forcing_r1: ["var(--espresso-rule)", "2 2", 2.0],
        }};

        const out = [
          `<svg class="sd-svg" id="tt-svg-scaling" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="Scaled solve accuracy versus parallel samples N from 1 to 64 across 5 strategies with weak-ORM saturation and executable oracle bounds">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`
        ];

        [0, 20, 40, 60, 80, 100].forEach((yv) => {{
          const yy = sy(yv);
          out.push(`<line x1="${{padL}}" y1="${{yy.toFixed(1)}}" x2="${{padL + plotW}}" y2="${{yy.toFixed(1)}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{padL - 8}}" y="${{(yy + 3.5).toFixed(1)}}" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="10">${{yv}}%</text>`);
        }});

        [1, 2, 4, 8, 16, 32, 64].forEach((nt) => {{
          const xx = sx(nt);
          out.push(`<line x1="${{xx.toFixed(1)}}" y1="${{padT}}" x2="${{xx.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{xx.toFixed(1)}}" y="${{padT + plotH + 16}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">N=${{nt}}</text>`);
        }});

        out.push(`<line x1="${{padL}}" y1="${{padT}}" x2="${{padL}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        out.push(`<line x1="${{padL}}" y1="${{padT + plotH}}" x2="${{padL + plotW}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);

        const oraclePts = refs.executable_oracle_bon.map((p) => `${{sx(p.samples_n).toFixed(1)}},${{sy(p.scaled_accuracy_pct).toFixed(1)}}`).join(" ");
        const weakPts = refs.weak_orm_7b_bon.map((p) => `${{sx(p.samples_n).toFixed(1)}},${{sy(p.scaled_accuracy_pct).toFixed(1)}}`).join(" ");
        out.push(`<polyline fill="none" stroke="var(--ink)" stroke-width="1.4" stroke-dasharray="1 3" points="${{oraclePts}}"/>`);
        out.push(`<polyline fill="none" stroke="var(--hold)" stroke-width="1.8" stroke-dasharray="5 3" points="${{weakPts}}"/>`);

        STRATEGY_ORDER.forEach((sid, idx) => {{
          const pts = curves[sid];
          const isActive = sid === activeSid;
          const [baseStroke, dash, baseW] = strokeMap[sid];
          const stroke = isActive ? "var(--rust)" : baseStroke;
          const sw = isActive ? 3.0 : baseW;
          const dashAttr = (dash && !isActive) ? ` stroke-dasharray="${{dash}}"` : "";
          const polyPts = pts.map((p) => `${{sx(p.samples_n).toFixed(1)}},${{sy(p.scaled_accuracy_pct).toFixed(1)}}`).join(" ");
          out.push(`<polyline fill="none" stroke="${{stroke}}" stroke-width="${{sw.toFixed(1)}}"${{dashAttr}} points="${{polyPts}}"/>`);

          const ly = padT + 14 + idx * 24;
          const lx = padL + plotW + 14;
          out.push(`<line x1="${{lx}}" y1="${{ly}}" x2="${{lx + 18}}" y2="${{ly}}" stroke="${{stroke}}" stroke-width="${{sw.toFixed(1)}}"${{dashAttr}}/>`);
          out.push(`<text x="${{lx + 24}}" y="${{ly + 4}}" fill="${{isActive ? "var(--rust)" : "var(--ink)"}}" font-family="var(--font-label)" font-size="10.5" font-weight="${{isActive ? "700" : "500"}}">${{escHtml(STRATEGY_CATALOG[sid].short_label)}}</text>`);
        }});

        const lx = padL + plotW + 14;
        const lyWeak = padT + 14 + STRATEGY_ORDER.length * 24 + 8;
        out.push(`<line x1="${{lx}}" y1="${{lyWeak}}" x2="${{lx + 18}}" y2="${{lyWeak}}" stroke="var(--hold)" stroke-width="1.8" stroke-dasharray="5 3"/>`);
        out.push(`<text x="${{lx + 24}}" y="${{lyWeak + 4}}" fill="var(--hold)" font-family="var(--font-label)" font-size="10" font-weight="600">Weak ORM Ref</text>`);
        const lyOrc = lyWeak + 20;
        out.push(`<line x1="${{lx}}" y1="${{lyOrc}}" x2="${{lx + 18}}" y2="${{lyOrc}}" stroke="var(--ink)" stroke-width="1.4" stroke-dasharray="1 3"/>`);
        out.push(`<text x="${{lx + 24}}" y="${{lyOrc + 4}}" fill="var(--muted)" font-family="var(--font-label)" font-size="10" font-weight="600">Oracle Ceiling</text>`);

        const cx = sx(curN);
        const cy = sy(curAcc);
        out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="10" fill="none" stroke="var(--rust)" stroke-width="2" stroke-dasharray="3 2"/>`);
        out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="5.5" fill="var(--rust)" stroke="var(--paper)" stroke-width="1.5"/>`);
        const lblAnchor = cx > padL + plotW - 115 ? "end" : "start";
        const lblDx = lblAnchor === "end" ? -12 : 12;
        const lblY = Math.max(padT + 14, cy - 10);
        out.push(`<text x="${{(cx + lblDx).toFixed(1)}}" y="${{lblY.toFixed(1)}}" text-anchor="${{lblAnchor}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="700">${{curAcc.toFixed(1)}}% @ N=${{curN}}</text>`);

        out.push(`<text x="${{(padL + plotW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Parallel Samples / Tree Branches N (Log2 Scale: Weak-ORM Saturation vs. Executable Oracle)</text>`);
        out.push(`<text x="15" y="${{(padT + plotH / 2).toFixed(1)}}" text-anchor="middle" transform="rotate(-90 15 ${{(padT + plotH / 2).toFixed(1)}})" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Scaled Solve Accuracy (%)</text>`);
        out.push(`<text x="${{padL}}" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">${{escHtml(sim.benchmark.short_label)}} \u00b7 ${{escHtml(sim.verifier.short_label)}} \u00b7 Budget=${{Number(sim.config.thinking_budget_tokens).toLocaleString()}} tok</text>`);
        out.push("</svg>");
        return out.join("");
      }}

      function renderParetoSvg(sim) {{
        const w = 720, h = 290;
        const padL = 64, padR = 166, padT = 38, padB = 48;
        const plotW = w - padL - padR;
        const plotH = h - padT - padB;
        const curves = sim.sample_curves;
        const activeSid = sim.strategy.id;
        const curCost = Number(sim.compute_economics.cost_per_solved_problem_usd);
        const curAcc = Number(sim.accuracy_metrics.scaled_accuracy_pct);
        const largeCost = Number(sim.compute_economics.large_10x_cost_per_solved_usd);
        const largeAcc = Number(sim.compute_economics.large_10x_1shot_acc_pct);

        const minLogX = -2.5, maxLogX = 0.7;
        const sx = (c) => {{
          const lv = Math.max(minLogX, Math.min(maxLogX, Math.log10(Math.max(c, 0.003))));
          return padL + ((lv - minLogX) / (maxLogX - minLogX)) * plotW;
        }};
        const sy = (ap) => padT + plotH - (Math.max(0.0, Math.min(100.0, ap)) / 100.0) * plotH;

        const strokeMap = {{
          greedy_single_pass: ["var(--mark-3)", "4 3", 1.8],
          best_of_n_orm: ["var(--mark-2)", "", 2.0],
          majority_vote_sc: ["var(--rust-dark)", "6 3", 2.0],
          prm_beam_tree_search: ["var(--mark-1)", "", 2.2],
          adaptive_budget_forcing_r1: ["var(--espresso-rule)", "2 2", 2.0],
        }};

        const out = [
          `<svg class="sd-svg" id="tt-svg-pareto" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="Cost per solved problem versus scaled solve accuracy Pareto frontier across 5 strategies">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`
        ];

        [0, 20, 40, 60, 80, 100].forEach((yv) => {{
          const yy = sy(yv);
          out.push(`<line x1="${{padL}}" y1="${{yy.toFixed(1)}}" x2="${{padL + plotW}}" y2="${{yy.toFixed(1)}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{padL - 8}}" y="${{(yy + 3.5).toFixed(1)}}" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="10">${{yv}}%</text>`);
        }});

        [[0.005, "$0.005"], [0.01, "$0.01"], [0.05, "$0.05"], [0.10, "$0.10"], [0.50, "$0.50"], [1.50, "$1.50"], [5.00, "$5.00"]].forEach(([xv, xlbl]) => {{
          const xx = sx(xv);
          out.push(`<line x1="${{xx.toFixed(1)}}" y1="${{padT}}" x2="${{xx.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{xx.toFixed(1)}}" y="${{padT + plotH + 16}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10">${{xlbl}}</text>`);
        }});

        out.push(`<line x1="${{padL}}" y1="${{padT}}" x2="${{padL}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        out.push(`<line x1="${{padL}}" y1="${{padT + plotH}}" x2="${{padL + plotW}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);

        STRATEGY_ORDER.forEach((sid, idx) => {{
          const pts = curves[sid];
          const isActive = sid === activeSid;
          const [baseStroke, dash, baseW] = strokeMap[sid];
          const stroke = isActive ? "var(--rust)" : baseStroke;
          const sw = isActive ? 3.0 : baseW;
          const dashAttr = (dash && !isActive) ? ` stroke-dasharray="${{dash}}"` : "";
          const polyPts = pts.map((p) => `${{sx(p.cost_per_solved_problem_usd).toFixed(1)}},${{sy(p.scaled_accuracy_pct).toFixed(1)}}`).join(" ");
          out.push(`<polyline fill="none" stroke="${{stroke}}" stroke-width="${{sw.toFixed(1)}}"${{dashAttr}} points="${{polyPts}}"/>`);
          pts.forEach((p) => {{
            out.push(`<circle cx="${{sx(p.cost_per_solved_problem_usd).toFixed(1)}}" cy="${{sy(p.scaled_accuracy_pct).toFixed(1)}}" r="${{isActive ? 3.2 : 2.4}}" fill="${{stroke}}"/>`);
          }});
          const ly = padT + 14 + idx * 24;
          const lx = padL + plotW + 14;
          out.push(`<line x1="${{lx}}" y1="${{ly}}" x2="${{lx + 18}}" y2="${{ly}}" stroke="${{stroke}}" stroke-width="${{sw.toFixed(1)}}"${{dashAttr}}/>`);
          out.push(`<text x="${{lx + 24}}" y="${{ly + 4}}" fill="${{isActive ? "var(--rust)" : "var(--ink)"}}" font-family="var(--font-label)" font-size="10.5" font-weight="${{isActive ? "700" : "500"}}">${{escHtml(STRATEGY_CATALOG[sid].short_label)}}</text>`);
        }});

        const rx = sx(largeCost), ry = sy(largeAcc);
        out.push(`<polygon points="${{rx.toFixed(1)}},${{(ry - 6.5).toFixed(1)}} ${{(rx + 6.5).toFixed(1)}},${{ry.toFixed(1)}} ${{rx.toFixed(1)}},${{(ry + 6.5).toFixed(1)}} ${{(rx - 6.5).toFixed(1)}},${{ry.toFixed(1)}}" fill="var(--hold)" stroke="var(--paper)" stroke-width="1.3"/>`);
        const lx = padL + plotW + 14;
        const ly10x = padT + 14 + STRATEGY_ORDER.length * 24 + 12;
        out.push(`<polygon points="${{(lx + 9).toFixed(1)}},${{(ly10x - 5).toFixed(1)}} ${{(lx + 14).toFixed(1)}},${{ly10x.toFixed(1)}} ${{(lx + 9).toFixed(1)}},${{(ly10x + 5).toFixed(1)}} ${{(lx + 4).toFixed(1)}},${{ly10x.toFixed(1)}}" fill="var(--hold)"/>`);
        out.push(`<text x="${{lx + 24}}" y="${{ly10x + 4}}" fill="var(--hold)" font-family="var(--font-label)" font-size="10" font-weight="600">10x 1-Shot Ref</text>`);

        const cx = sx(curCost), cy = sy(curAcc);
        out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="10" fill="none" stroke="var(--rust)" stroke-width="2" stroke-dasharray="3 2"/>`);
        out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="5.5" fill="var(--rust)" stroke="var(--paper)" stroke-width="1.5"/>`);
        const lblAnchor = cx > padL + plotW - 135 ? "end" : "start";
        const lblDx = lblAnchor === "end" ? -12 : 12;
        const lblY = Math.max(padT + 14, cy - 10);
        out.push(`<text x="${{(cx + lblDx).toFixed(1)}}" y="${{lblY.toFixed(1)}}" text-anchor="${{lblAnchor}}" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="700">$${{curCost.toFixed(3)}} / solved \u00b7 ${{curAcc.toFixed(1)}}%</text>`);

        out.push(`<text x="${{(padL + plotW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Cost per Solved Problem (USD, Log10 Scale \u2014 Upper-Left Is Pareto Optimal)</text>`);
        out.push(`<text x="15" y="${{(padT + plotH / 2).toFixed(1)}}" text-anchor="middle" transform="rotate(-90 15 ${{(padT + plotH / 2).toFixed(1)}})" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Scaled Solve Accuracy (%)</text>`);
        out.push(`<text x="${{padL}}" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">Pareto Frontier \u00b7 Token Price $${{Number(sim.config.cost_per_1m_tokens_usd).toFixed(2)}}/1M \u00b7 10x 1-Shot: ${{largeAcc.toFixed(1)}}% @ $${{largeCost.toFixed(3)}}</text>`);
        out.push("</svg>");
        return out.join("");
      }}

      function readConfig() {{
        return {{
          strategy_id: document.getElementById("tt-strategy").value,
          benchmark_id: document.getElementById("tt-benchmark").value,
          verifier_tier: document.getElementById("tt-verifier").value,
          thinking_budget_tokens: Number(document.getElementById("tt-budget").value),
          samples_n: Number(document.getElementById("tt-samples").value),
          base_pass1_pct: Number(document.getElementById("tt-pass1").value),
          cost_per_1m_tokens_usd: Number(document.getElementById("tt-cost").value),
        }};
      }}

      function syncLabels(cfg) {{
        document.getElementById("tt-budget-val").textContent = cfg.thinking_budget_tokens.toLocaleString() + " tok";
        document.getElementById("tt-samples-val").textContent = String(cfg.samples_n);
        document.getElementById("tt-pass1-val").textContent = cfg.base_pass1_pct.toFixed(1) + "%";
        document.getElementById("tt-cost-val").textContent = "$" + cfg.cost_per_1m_tokens_usd.toFixed(2);
      }}

      function applyResult(res) {{
        const acc = res.accuracy_metrics;
        const econ = res.compute_economics;
        const verd = res.verdict;

        const banner = document.getElementById("tt-banner");
        banner.className = verd.status === "PASS" ? "tt-banner tt-banner--ok" : "tt-banner tt-banner--warn";
        banner.innerHTML =
          `<strong>${{escHtml(verd.label)}}</strong> \u2014 ` +
          `${{escHtml(res.strategy.name)}} on ${{escHtml(res.benchmark.short_label)}} with ${{escHtml(res.verifier.short_label)}} reaches ` +
          `${{Number(acc.scaled_accuracy_pct).toFixed(1)}}% (+${{Number(acc.accuracy_gain_over_greedy_pp).toFixed(1)}} pp over greedy) at $${{Number(econ.cost_per_solved_problem_usd).toFixed(4)}} / solved problem.`;

        document.getElementById("tt-m-acc").textContent = Number(acc.scaled_accuracy_pct).toFixed(1) + "%";
        document.getElementById("tt-m-acc-sub").textContent = `+${{Number(acc.accuracy_gain_over_greedy_pp).toFixed(1)}} pp vs greedy (${{Number(acc.greedy_baseline_acc_pct).toFixed(1)}}%)`;
        document.getElementById("tt-m-gap").textContent = Number(acc.saturation_gap_pp).toFixed(1) + " pp";
        document.getElementById("tt-m-gap-sub").textContent = `Oracle ceiling ${{Number(acc.oracle_ceiling_pct).toFixed(1)}}%`;
        document.getElementById("tt-m-cost").textContent = "$" + Number(econ.cost_per_solved_problem_usd).toFixed(4);
        document.getElementById("tt-m-cost-sub").textContent = `Raw $${{Number(econ.cost_per_problem_usd).toFixed(4)}} / problem`;
        document.getElementById("tt-m-tok").textContent = fmtTokens(econ.total_reasoning_tokens);
        document.getElementById("tt-m-tok-sub").textContent = `Eff N=${{Number(econ.effective_n_spent).toFixed(1)}} samples`;
        document.getElementById("tt-m-lat").textContent = Number(econ.wall_clock_latency_sec).toFixed(1) + " s";
        document.getElementById("tt-m-lat-sub").textContent = "Batched decode + verifier";
        document.getElementById("tt-m-iso").textContent = econ.iso_flop_small_beats_10x ? "SMALL+SEARCH WINS" : "10X 1-SHOT WINS";
        document.getElementById("tt-m-iso-sub").textContent = `10x ref: ${{Number(econ.large_10x_1shot_acc_pct).toFixed(1)}}% @ $${{Number(econ.large_10x_cost_per_solved_usd).toFixed(4)}}`;

        document.getElementById("tt-scaling-host").innerHTML = renderScalingSvg(res);
        document.getElementById("tt-pareto-host").innerHTML = renderParetoSvg(res);
      }}

      function runSimulation() {{
        const cfg = readConfig();
        syncLabels(cfg);
        if (liveMode) {{
          fetch("/api/testtime-scaling/simulate", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(cfg),
          }})
            .then((r) => (r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status))))
            .then((data) => applyResult(data))
            .catch(() => applyResult(simulateTestTimeScalingStatic(cfg)));
        }} else {{
          applyResult(simulateTestTimeScalingStatic(cfg));
        }}
      }}

      ["tt-strategy", "tt-benchmark", "tt-verifier", "tt-budget", "tt-samples", "tt-pass1", "tt-cost"].forEach((id) => {{
        const el = document.getElementById(id);
        if (el) {{
          el.addEventListener("input", runSimulation);
          el.addEventListener("change", runSimulation);
        }}
      }});

      document.querySelectorAll(".tt-presets .tt-btn").forEach((btn) => {{
        btn.addEventListener("click", () => {{
          document.querySelectorAll(".tt-presets .tt-btn").forEach((b) => b.classList.remove("tt-btn--primary"));
          btn.classList.add("tt-btn--primary");
          document.getElementById("tt-strategy").value = btn.dataset.strategy;
          document.getElementById("tt-benchmark").value = btn.dataset.benchmark;
          document.getElementById("tt-verifier").value = btn.dataset.verifier;
          document.getElementById("tt-budget").value = btn.dataset.budget;
          document.getElementById("tt-samples").value = btn.dataset.samples;
          document.getElementById("tt-pass1").value = btn.dataset.pass1;
          document.getElementById("tt-cost").value = btn.dataset.cost;
          runSimulation();
        }});
      }});

      fetch("runtime-mode.json")
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          const badge = document.getElementById("tt-mode-badge");
          const note = document.getElementById("tt-mode-note");
          if (badge) badge.textContent = liveMode ? "LIVE API" : "STATIC JS";
          if (note) {{
            note.textContent = liveMode
              ? "Connected to local Python backend (POST /api/testtime-scaling/simulate)."
              : "Running deterministic Python-parity simulator directly in your browser (zero server dependency).";
          }}
        }})
        .catch(() => {{
          liveMode = false;
          const badge = document.getElementById("tt-mode-badge");
          const note = document.getElementById("tt-mode-note");
          if (badge) badge.textContent = "STATIC JS";
          if (note) {{
            note.textContent = "Running deterministic Python-parity simulator directly in your browser (zero server dependency).";
          }}
        }});
    }})();
    </script>
    """
    return body, extra_style


def build_testtime_scaling_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the Test-Time Compute Scaling Lab page using build_site.page_shell."""
    body, extra_style = _build_testtime_scaling_body_and_style(receipt=receipt)
    return page_shell(
        "Test-Time Compute Scaling, Verification Trees & Reasoning Budget Lab",
        "testtime-scaling-lab",
        body,
        extra_style=extra_style,
    )


def render_testtime_scaling_page(
    nav_fn: Callable[..., str],
    footer_fn: Callable[..., str],
    *,
    receipt: dict[str, Any] | None = None,
) -> str:
    """Render the complete self-contained Test-Time Compute Scaling Lab HTML page."""
    body, extra_style = _build_testtime_scaling_body_and_style(receipt=receipt)
    try:
        nav_html = nav_fn("testtime-scaling-lab")
    except TypeError:
        nav_html = nav_fn()
    footer_html = footer_fn()
    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8"/>\n'
        '  <meta name="viewport" content="width=device-width,initial-scale=1"/>\n'
        "  <title>Test-Time Compute Scaling, Verification Trees &amp; Reasoning Budget Lab</title>\n"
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
