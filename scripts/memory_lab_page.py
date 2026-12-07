"""HTML generator for site/memory-lab.html (Long-Horizon Agent Memory & Context-Compaction Lab)."""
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

from ai_jobs.memory_lab import (
    ARCHITECTURE_CATALOG,
    DEFAULT_CONFIG,
    MAX_DRIFT_TARGET,
    MIN_CACHE_HIT_TARGET,
    MIN_MID_RECALL_TARGET,
    SEMANTIC_TOKENS_PER_FACT,
    SYSTEM_PROMPT_TOKENS,
    load_or_run_receipt,
    simulate_memory,
)

_ARCH_STYLE: dict[str, tuple[str, str, str]] = {
    "hierarchical_compaction": ("Hierarchical", "var(--rust)", ""),
    "rolling_summary": ("Rolling Summary", "var(--mark-1)", "6 3"),
    "sliding_window": ("Sliding Window", "var(--mark-2)", "3 3"),
    "raw_append": ("Raw Append", "var(--hold)", "8 4"),
}


def _esc(v: Any) -> str:
    return html.escape(str(v if v is not None else ""), quote=True)


def _render_recall_curve_svg(sim: dict[str, Any]) -> str:
    """Render an inline theme-aware U-shaped Needle Recall (Early/Mid/Late) SVG chart."""
    w, h = 720, 310
    pl, pr, pt, pb = 62, 26, 48, 46
    pw, ph = w - pl - pr, h - pt - pb

    active_id = str(sim["architecture"]["id"])
    comparison = sim.get("comparison") or []

    def sx(pct: float) -> float:
        return pl + ((pct - 10.0) / 80.0) * pw

    def sy(recall: float) -> float:
        clamped = max(0.0, min(1.0, float(recall)))
        return pt + (1.0 - clamped) * ph

    y_ticks = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)
    grid_y = "".join(
        f'<line x1="{pl}" y1="{sy(yv):.1f}" x2="{pl + pw}" y2="{sy(yv):.1f}" '
        f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        f'<text x="{pl - 8}" y="{sy(yv) + 3.5:.1f}" text-anchor="end" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{int(yv * 100)}%</text>'
        for yv in y_ticks
    )

    x_labels = (
        (10, "Early (10%)"),
        (30, "Early-Mid (30%)"),
        (50, "Mid (50%)"),
        (70, "Mid-Late (70%)"),
        (90, "Late (90%)"),
    )
    grid_x = "".join(
        f'<line x1="{sx(pct):.1f}" y1="{pt}" x2="{sx(pct):.1f}" y2="{pt + ph}" '
        f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        f'<text x="{sx(pct):.1f}" y="{pt + ph + 18}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{_esc(lbl)}</text>'
        for pct, lbl in x_labels
    )

    legend_parts: list[str] = []
    lx = pl
    for arch_id, (short_lbl, color, dash) in _ARCH_STYLE.items():
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        stroke_w = "3" if arch_id == active_id else "2"
        legend_parts.append(
            f'<line x1="{lx}" y1="18" x2="{lx + 18}" y2="18" stroke="{color}" stroke-width="{stroke_w}"{dash_attr}/>'
            f'<text x="{lx + 24}" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">{_esc(short_lbl)}</text>'
        )
        lx += 34 + len(short_lbl) * 6 + 14
    legend_svg = "".join(legend_parts)

    target_y = sy(MIN_MID_RECALL_TARGET)
    target_line = (
        f'<line x1="{pl}" y1="{target_y:.1f}" x2="{pl + pw}" y2="{target_y:.1f}" '
        f'stroke="var(--rust)" stroke-width="1.5" stroke-dasharray="5 4" opacity="0.75"/>'
        f'<text x="{pl + pw - 4}" y="{target_y - 5:.1f}" text-anchor="end" '
        f'fill="var(--rust)" font-family="var(--font-label)" font-size="10" font-weight="700">'
        f'80% Mid-Recall Target</text>'
    )

    lines_svg: list[str] = []
    for row in comparison:
        aid = str(row["architecture"])
        _lbl, color, dash = _ARCH_STYLE.get(aid, (aid, "var(--ink)", ""))
        pts = row.get("curve_points") or []
        if not pts:
            continue
        is_active = aid == active_id
        sw = "3.2" if is_active else "2.0"
        opacity = "1.0" if is_active else "0.78"
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        poly = " ".join(f"{sx(float(p['position_pct'])):.1f},{sy(float(p['recall'])):.1f}" for p in pts)
        lines_svg.append(
            f'<polyline fill="none" stroke="{color}" stroke-width="{sw}" opacity="{opacity}"{dash_attr} points="{poly}"/>'
        )
        r = "4.4" if is_active else "3.0"
        for p in pts:
            cx = sx(float(p["position_pct"]))
            cy = sy(float(p["recall"]))
            lines_svg.append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="{color}" stroke="var(--sand)" stroke-width="1.2"/>'
            )

    return (
        f'<svg class="sd-svg" id="ml-svg-recall" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="Lost-in-the-Middle U-shaped needle recall curve across Early, Mid, and Late turns for all 4 memory architectures">'
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
        f"{legend_svg}{grid_y}{grid_x}{target_line}"
        f'{"".join(lines_svg)}'
        f'<line x1="{pl}" y1="{pt + ph}" x2="{pl + pw}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<line x1="{pl}" y1="{pt}" x2="{pl}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<text x="{pl + pw / 2:.1f}" y="{h - 8}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f"Planted Fact Position Across Horizon (Early &rarr; Mid &rarr; Late)</text>"
        f"</svg>"
    )


def _render_cost_svg(sim: dict[str, Any]) -> str:
    """Render an inline theme-aware Cumulative 50-Turn Token Cost SVG chart."""
    w, h = 720, 310
    pl, pr, pt, pb = 66, 86, 48, 46
    pw, ph = w - pl - pr, h - pt - pb

    active_id = str(sim["architecture"]["id"])
    total_turns = int(sim["config"]["total_turns"])
    comparison = sim.get("comparison") or []

    max_cost = 0.25
    for row in comparison:
        series = row.get("cumulative_cost_series") or []
        if series:
            max_cost = max(max_cost, float(series[-1]))
    y_max = math.ceil(max_cost * 5.0) / 5.0
    if y_max <= 0.0:
        y_max = 1.0

    def sx(turn: int) -> float:
        if total_turns <= 1:
            return pl
        return pl + ((turn - 1) / (total_turns - 1)) * pw

    def sy(cost: float) -> float:
        clamped = max(0.0, min(y_max, float(cost)))
        return pt + (1.0 - clamped / y_max) * ph

    grid_y = "".join(
        f'<line x1="{pl}" y1="{sy(y_max * frac):.1f}" x2="{pl + pw}" y2="{sy(y_max * frac):.1f}" '
        f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        f'<text x="{pl - 8}" y="{sy(y_max * frac) + 3.5:.1f}" text-anchor="end" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${y_max * frac:.2f}</text>'
        for frac in (0.0, 0.25, 0.5, 0.75, 1.0)
    )

    step = max(1, total_turns // 5)
    x_ticks = sorted({1, total_turns, *range(step, total_turns, step)})
    grid_x = "".join(
        f'<line x1="{sx(tv):.1f}" y1="{pt}" x2="{sx(tv):.1f}" y2="{pt + ph}" '
        f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        f'<text x="{sx(tv):.1f}" y="{pt + ph + 18}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">T{tv}</text>'
        for tv in x_ticks
    )

    legend_parts: list[str] = []
    lx = pl
    for arch_id, (short_lbl, color, dash) in _ARCH_STYLE.items():
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        stroke_w = "3" if arch_id == active_id else "2"
        legend_parts.append(
            f'<line x1="{lx}" y1="18" x2="{lx + 18}" y2="18" stroke="{color}" stroke-width="{stroke_w}"{dash_attr}/>'
            f'<text x="{lx + 24}" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">{_esc(short_lbl)}</text>'
        )
        lx += 34 + len(short_lbl) * 6 + 14
    legend_svg = "".join(legend_parts)

    lines_svg: list[str] = []
    end_labels: list[tuple[float, str, str, bool]] = []
    for row in comparison:
        aid = str(row["architecture"])
        _lbl, color, dash = _ARCH_STYLE.get(aid, (aid, "var(--ink)", ""))
        series = row.get("cumulative_cost_series") or []
        if not series:
            continue
        is_active = aid == active_id
        sw = "3.2" if is_active else "2.0"
        opacity = "1.0" if is_active else "0.78"
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        poly = " ".join(f"{sx(idx + 1):.1f},{sy(float(val)):.1f}" for idx, val in enumerate(series))
        lines_svg.append(
            f'<polyline fill="none" stroke="{color}" stroke-width="{sw}" opacity="{opacity}"{dash_attr} points="{poly}"/>'
        )
        last_val = float(series[-1])
        end_labels.append((sy(last_val), f"${last_val:.2f}", color, is_active))

    # Separate overlapping right-edge dollar labels cleanly
    end_labels.sort(key=lambda item: item[0])
    placed_y: list[float] = []
    for raw_y, text, color, is_active in end_labels:
        ly = raw_y
        if placed_y and ly - placed_y[-1] < 13.0:
            ly = placed_y[-1] + 13.0
        ly = min(pt + ph, max(pt + 6.0, ly))
        placed_y.append(ly)
        fw = "700" if is_active else "500"
        lines_svg.append(
            f'<text x="{pl + pw + 7:.1f}" y="{ly + 3.5:.1f}" text-anchor="start" '
            f'fill="{color}" font-family="var(--font-label)" font-size="10.5" font-weight="{fw}">{_esc(text)}</text>'
        )

    return (
        f'<svg class="sd-svg" id="ml-svg-cost" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="Cumulative token cost trajectory across {total_turns} turns comparing all 4 agent memory architectures">'
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
        f"{legend_svg}{grid_y}{grid_x}"
        f'{"".join(lines_svg)}'
        f'<line x1="{pl}" y1="{pt + ph}" x2="{pl + pw}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<line x1="{pl}" y1="{pt}" x2="{pl}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<text x="{pl + pw / 2:.1f}" y="{h - 8}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f"Cumulative {total_turns}-Turn Token Spend (USD, Including Compaction &amp; Prefix Cache Discount)</text>"
        f"</svg>"
    )


def build_memory_lab_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the self-contained Long-Horizon Agent Memory & Context-Compaction Lab page."""
    receipt_data = receipt if receipt is not None else load_or_run_receipt()
    default_sim = receipt_data.get("default_simulation") or simulate_memory(DEFAULT_CONFIG)
    benchmarks = receipt_data.get("architecture_benchmarks") or []
    invariants = receipt_data.get("invariants") or []
    inv_passed = int(receipt_data.get("invariants_passed", 0))
    inv_total = int(receipt_data.get("invariants_total", 8))
    receipt_sha = str(receipt_data.get("receipt_sha256", "unverified"))

    payload_json_safe = json.dumps(
        {
            "architectures": ARCHITECTURE_CATALOG,
            "default_config": DEFAULT_CONFIG,
            "targets": {
                "min_mid_recall": MIN_MID_RECALL_TARGET,
                "max_context_drift": MAX_DRIFT_TARGET,
                "min_cache_hit_rate": MIN_CACHE_HIT_TARGET,
            },
            "constants": {
                "system_prompt_tokens": SYSTEM_PROMPT_TOKENS,
                "semantic_tokens_per_fact": SEMANTIC_TOKENS_PER_FACT,
            },
        }
    ).replace("</", "<\\/")

    preset_buttons = "".join(
        f'<button type="button" class="ml-btn{" ml-btn--primary" if aid == DEFAULT_CONFIG["architecture"] else ""}" '
        f'data-arch="{_esc(aid)}">{_esc(meta["name"])}</button>'
        for aid, meta in ARCHITECTURE_CATALOG.items()
    )

    bench_rows = "".join(
        f"<tr>"
        f"<td><strong>{_esc(b['name'])}</strong></td>"
        f"<td><code>{_esc(b['tier_model'])}</code></td>"
        f"<td>{b['early_recall'] * 100:.1f}%</td>"
        f"<td><strong>{b['mid_recall'] * 100:.1f}%</strong></td>"
        f"<td>{b['late_recall'] * 100:.1f}%</td>"
        f"<td>{b['context_drift'] * 100:.1f}%</td>"
        f"<td>{b['prefix_cache_hit_rate'] * 100:.1f}%</td>"
        f"<td>${b['total_cost_usd']:.4f}</td>"
        f"<td>{b['recall_per_dollar']:.2f}</td>"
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

    initial_recall_svg = _render_recall_curve_svg(default_sim)
    initial_cost_svg = _render_cost_svg(default_sim)
    rec = default_sim["recall"]
    health = default_sim["memory_health"]
    cost = default_sim["cost"]
    cfg = default_sim["config"]

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .ml-wrap, .ml-wrap * { box-sizing:border-box; }
    .ml-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .ml-presets { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
    .ml-btn { display:inline-block; padding:9px 13px; border-radius:var(--radius-mark); font:600 12px/1.15 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .ml-btn:hover { border-color:var(--rust); }
    .ml-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .ml-btn--primary:hover { opacity:0.92; }
    .ml-workbench { display:grid; grid-template-columns:minmax(0,0.92fr) minmax(0,1.28fr); gap:16px; align-items:start; }
    .ml-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .ml-panel h3 { margin:0 0 10px; font:600 15px/1.3 var(--font-display); color:var(--ink); }
    .ml-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .ml-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .ml-field--full { grid-column:1 / -1; }
    .ml-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .ml-label strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .ml-range { width:100%; max-width:100%; accent-color:var(--rust); cursor:pointer; }
    .ml-checkrow { display:flex; align-items:center; gap:8px; padding:7px 10px; border:1px solid var(--line); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); font-size:13.5px; cursor:pointer; min-width:0; }
    .ml-checkrow input { accent-color:var(--rust); flex:0 0 auto; }
    .ml-banner { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--line); font-size:14px; line-height:1.45; color:var(--ink); margin-bottom:12px; }
    .ml-banner--ok { border-left:4px solid var(--rust); background:var(--peach-soft); }
    .ml-banner--warn { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .ml-metrics { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .ml-metric { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .ml-metric__k { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .ml-metric__v { font:700 15.5px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:3px; overflow-wrap:anywhere; }
    .ml-metric__sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .ml-charts-grid { display:grid; grid-template-columns:1fr; gap:14px; margin-top:12px; }
    .ml-chart-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px; min-width:0; }
    .ml-chart-card h3 { margin:0 0 8px; font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .ml-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:8px 0 0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    @media (max-width:860px) {
      .ml-workbench { grid-template-columns:1fr; }
    }
    @media (max-width:640px) {
      .ml-controls, .ml-metrics { grid-template-columns:1fr; }
    }
    """

    banner_cls = "ml-banner--ok" if rec["meets_mid_target"] and health["drift_within_target"] else "ml-banner--warn"
    banner_status = (
        "PASS — Mid-session needle recall and context drift meet long-horizon targets."
        if rec["meets_mid_target"] and health["drift_within_target"]
        else "DEGRADED — Mid-session recall or context drift breaches long-horizon targets."
    )

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <span class="ev-pill ev-pill--rust">Track 2 &middot; Long-Horizon Agent Memory Lab</span>
          <h1>Agent Memory &amp; Context-Compaction Lab</h1>
          <p class="sd-lead">
            Deterministic 50-turn multi-session benchmark comparing Raw Append, Sliding Window,
            Rolling Summary, and Hierarchical Episodic+Semantic Compaction across Lost-in-the-Middle
            needle recall, context drift, KV prefix cache hit rate, and cumulative token spend.
          </p>
          <div class="ev-pills">
            <span class="ev-pill">Invariants: {inv_passed}/{inv_total} Verified</span>
            <span class="ev-pill" id="ml-mode-pill">Mode: Static Browser Simulator</span>
            <span class="ev-pill">Receipt: {receipt_sha[:12]}</span>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat">
            <strong>{rec['mid'] * 100:.1f}%</strong>
            <span>Hierarchical Mid Recall</span>
          </div>
          <div class="sd-stat">
            <strong>{health['context_drift'] * 100:.1f}%</strong>
            <span>Context Drift</span>
          </div>
          <div class="sd-stat">
            <strong>{health['prefix_cache_hit_rate'] * 100:.1f}%</strong>
            <span>KV Prefix Cache Hit</span>
          </div>
          <div class="sd-stat">
            <strong>${cost['total_cost_usd']:.2f}</strong>
            <span>50-Turn Token Spend</span>
          </div>
        </div>
      </div>
    </section>

    <div class="sd-wrap ml-wrap">
      <section class="sd-sec">
        <h2>Interactive 50-Turn Memory Workbench</h2>
        <p class="sd-lead">
          Select an architecture and tune horizon turns, context cap, compaction cadence, semantic pinning,
          and KV prefix caching. Both SVG charts update for all 4 architectures simultaneously.
        </p>

        <div class="ml-presets" id="ml-presets">
          {preset_buttons}
          <button type="button" class="ml-btn" id="ml-reset-btn">Reset Defaults</button>
        </div>

        <div class="ml-workbench">
          <div class="ml-panel">
            <h3>Horizon &amp; Compaction Parameters</h3>
            <div class="ml-controls">
              <div class="ml-field">
                <label class="ml-label" for="ml-total-turns">Horizon Turns <strong id="ml-val-total-turns">{cfg['total_turns']}</strong></label>
                <input class="ml-range" id="ml-total-turns" type="range" min="12" max="100" step="2" value="{cfg['total_turns']}"/>
              </div>
              <div class="ml-field">
                <label class="ml-label" for="ml-sessions">Sessions <strong id="ml-val-sessions">{cfg['sessions']}</strong></label>
                <input class="ml-range" id="ml-sessions" type="range" min="1" max="10" step="1" value="{cfg['sessions']}"/>
              </div>
              <div class="ml-field">
                <label class="ml-label" for="ml-tokens-turn">Tokens / Turn <strong id="ml-val-tokens-turn">{cfg['tokens_per_turn']}</strong></label>
                <input class="ml-range" id="ml-tokens-turn" type="range" min="100" max="1500" step="50" value="{cfg['tokens_per_turn']}"/>
              </div>
              <div class="ml-field">
                <label class="ml-label" for="ml-max-ctx">Context Cap <strong id="ml-val-max-ctx">{cfg['max_context_tokens']}</strong></label>
                <input class="ml-range" id="ml-max-ctx" type="range" min="4000" max="64000" step="2000" value="{cfg['max_context_tokens']}"/>
              </div>
              <div class="ml-field">
                <label class="ml-label" for="ml-window-turns">Window Turns <strong id="ml-val-window-turns">{cfg['window_turns']}</strong></label>
                <input class="ml-range" id="ml-window-turns" type="range" min="4" max="36" step="2" value="{cfg['window_turns']}"/>
              </div>
              <div class="ml-field">
                <label class="ml-label" for="ml-compaction">Compact Every <strong id="ml-val-compaction">{cfg['compaction_interval']}</strong></label>
                <input class="ml-range" id="ml-compaction" type="range" min="4" max="24" step="2" value="{cfg['compaction_interval']}"/>
              </div>
              <div class="ml-field">
                <label class="ml-label" for="ml-facts">Planted Facts <strong id="ml-val-facts">{cfg['planted_facts']}</strong></label>
                <input class="ml-range" id="ml-facts" type="range" min="3" max="30" step="3" value="{cfg['planted_facts']}"/>
              </div>
              <div class="ml-field">
                <label class="ml-label" for="ml-cache-disc">Cache Discount <strong id="ml-val-cache-disc">{int(cfg['cached_input_discount'] * 100)}%</strong></label>
                <input class="ml-range" id="ml-cache-disc" type="range" min="0" max="95" step="5" value="{int(cfg['cached_input_discount'] * 100)}"/>
              </div>
              <div class="ml-field ml-field--full">
                <label class="ml-checkrow">
                  <input type="checkbox" id="ml-semantic-pin" {"checked" if cfg['semantic_pinning'] else ""}/>
                  <span>Enable Semantic Fact Pinning (append-only entity ledger)</span>
                </label>
              </div>
              <div class="ml-field ml-field--full">
                <label class="ml-checkrow">
                  <input type="checkbox" id="ml-prefix-cache" {"checked" if cfg['prefix_cache_enabled'] else ""}/>
                  <span>Enable KV Prefix Caching (discount stable prefix tokens)</span>
                </label>
              </div>
            </div>

            <p id="ml-arch-desc" style="margin:12px 0 0; font-size:13.5px; color:var(--muted); line-height:1.5;">
              {_esc(default_sim['architecture']['description'])}
            </p>
          </div>

          <div class="ml-panel">
            <h3>Telemetry &amp; Target Verdict</h3>
            <div class="ml-banner {banner_cls}" id="ml-banner">
              <strong>{_esc(default_sim['architecture']['name'])}:</strong> {_esc(banner_status)}
            </div>

            <div class="ml-metrics">
              <div class="ml-metric">
                <div class="ml-metric__k">Early / Mid / Late</div>
                <div class="ml-metric__v" id="ml-m-eml">{rec['early']*100:.0f}% / {rec['mid']*100:.0f}% / {rec['late']*100:.0f}%</div>
                <div class="ml-metric__sub" id="ml-m-overall">Overall {rec['overall']*100:.1f}%</div>
              </div>
              <div class="ml-metric">
                <div class="ml-metric__k">Context Drift</div>
                <div class="ml-metric__v" id="ml-m-drift">{health['context_drift']*100:.1f}%</div>
                <div class="ml-metric__sub">Target &le; {int(MAX_DRIFT_TARGET*100)}%</div>
              </div>
              <div class="ml-metric">
                <div class="ml-metric__k">KV Cache Hit Rate</div>
                <div class="ml-metric__v" id="ml-m-cache">{health['prefix_cache_hit_rate']*100:.1f}%</div>
                <div class="ml-metric__sub" id="ml-m-savings">Saved ${cost['cache_savings_usd']:.3f}</div>
              </div>
              <div class="ml-metric">
                <div class="ml-metric__k">Total Horizon Cost</div>
                <div class="ml-metric__v" id="ml-m-cost">${cost['total_cost_usd']:.4f}</div>
                <div class="ml-metric__sub" id="ml-m-per-turn">${cost['cost_per_turn_usd']:.4f} / turn</div>
              </div>
              <div class="ml-metric">
                <div class="ml-metric__k">Recall / Dollar</div>
                <div class="ml-metric__v" id="ml-m-rpd">{cost['recall_per_dollar']:.2f}</div>
                <div class="ml-metric__sub">Higher is better</div>
              </div>
              <div class="ml-metric">
                <div class="ml-metric__k">Peak Prompt Size</div>
                <div class="ml-metric__v" id="ml-m-peak">{health['peak_prompt_tokens']:,} tok</div>
                <div class="ml-metric__sub" id="ml-m-overflow">Overflows: {health['context_overflow_turns']} turns</div>
              </div>
            </div>

            <div class="ml-charts-grid">
              <div class="ml-chart-card">
                <h3>U-Shaped Needle Recall Curve (Early &rarr; Mid &rarr; Late)</h3>
                <div id="ml-chart-recall">{initial_recall_svg}</div>
              </div>
              <div class="ml-chart-card">
                <h3>Cumulative Multi-Turn Token Cost Trajectory</h3>
                <div id="ml-chart-cost">{initial_cost_svg}</div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>50-Turn Architecture Benchmark Matrix</h2>
        <p class="sd-lead">
          Canonical baseline comparison at 50 turns, 5 sessions, 16,000-token context cap, and 12 planted facts.
        </p>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>Architecture</th>
                <th>Tier Model</th>
                <th>Early Recall</th>
                <th>Mid Recall</th>
                <th>Late Recall</th>
                <th>Context Drift</th>
                <th>KV Cache Hit</th>
                <th>50-Turn Cost</th>
                <th>Recall / $</th>
              </tr>
            </thead>
            <tbody>{bench_rows}</tbody>
          </table>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Signed Verification Receipt ({inv_passed}/{inv_total} Invariants)</h2>
        <p class="sd-lead">
          Canonical timestamp-free SHA-256 digest: <code>{_esc(receipt_sha)}</code>
        </p>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Invariant</th>
                <th>Status</th>
                <th>Verified Evidence</th>
              </tr>
            </thead>
            <tbody>{inv_rows}</tbody>
          </table>
        </div>
        <pre class="ml-pre">env PYTHONPATH=src python3 -m ai_jobs.memory_lab --verify-all
env PYTHONPATH=src python3 -m ai_jobs.memory_lab --verify-receipt experiments/results/memory_lab_receipt.json</pre>
      </section>
    </div>

    <script>
    (function() {{
      const PAYLOAD = {payload_json_safe};
      const ARCHITECTURE_CATALOG = PAYLOAD.architectures;
      const DEFAULT_CONFIG = PAYLOAD.default_config;
      const TARGETS = PAYLOAD.targets;
      const SYSTEM_PROMPT_TOKENS = PAYLOAD.constants.system_prompt_tokens;
      const SEMANTIC_TOKENS_PER_FACT = PAYLOAD.constants.semantic_tokens_per_fact;

      const ARCH_STYLE = {{
        hierarchical_compaction: ["Hierarchical", "var(--rust)", ""],
        rolling_summary: ["Rolling Summary", "var(--mark-1)", "6 3"],
        sliding_window: ["Sliding Window", "var(--mark-2)", "3 3"],
        raw_append: ["Raw Append", "var(--hold)", "8 4"],
      }};

      function clamp(v, lo, hi) {{
        return Math.max(lo, Math.min(hi, v));
      }}

      function round2(v) {{
        return Math.round(Number(v) * 100) / 100;
      }}

      function round4(v) {{
        return Math.round(Number(v) * 10000) / 10000;
      }}

      function plantedFactPositions(totalTurns, plantedFacts) {{
        const earlyEnd = Math.max(1, Math.floor(totalTurns / 3));
        const midEnd = Math.max(earlyEnd + 1, Math.floor((2 * totalTurns) / 3));
        const earlyN = Math.floor(plantedFacts / 3);
        const midN = Math.floor(plantedFacts / 3);
        const lateN = plantedFacts - earlyN - midN;
        const specs = [
          ["early", 1, earlyEnd, earlyN],
          ["mid", earlyEnd + 1, midEnd, midN],
          ["late", midEnd + 1, totalTurns, lateN],
        ];
        const facts = [];
        for (const [bucket, startT, endT, count] of specs) {{
          const span = Math.max(0, endT - startT);
          for (let idx = 0; idx < count; idx += 1) {{
            const frac = (idx + 0.5) / Math.max(1, count);
            let turn = startT + Math.floor(frac * (span + 1));
            turn = Math.max(startT, Math.min(endT, turn));
            facts.push([bucket, turn]);
          }}
        }}
        return facts;
      }}

      function factRecallAtTurn(archId, plantTurn, cfg, finalPromptTokens) {{
        const totalTurns = cfg.total_turns;
        const tokensPerTurn = cfg.tokens_per_turn;
        const maxCtx = cfg.max_context_tokens;
        const windowTurns = cfg.window_turns;
        const compactionInterval = cfg.compaction_interval;
        const semanticPinning = cfg.semantic_pinning;

        if (archId === "raw_append") {{
          const fitTurns = Math.max(1, Math.floor((maxCtx - SYSTEM_PROMPT_TOKENS) / tokensPerTurn));
          const evictedBefore = Math.max(0, totalTurns - fitTurns);
          if (plantTurn <= evictedBefore) return 0.05;
          const surviving = Math.max(1, totalTurns - evictedBefore);
          const relPos = (plantTurn - evictedBefore) / surviving;
          const midDip = 4.0 * relPos * (1.0 - relPos);
          const fillRatio = Math.min(1.0, finalPromptTokens / maxCtx);
          const contextLoad = Math.min(1.0, finalPromptTokens / 16000.0);
          return clamp(0.96 - (0.36 * contextLoad + 0.14 * fillRatio) * midDip - 0.05 * contextLoad, 0.08, 0.98);
        }}

        if (archId === "sliding_window") {{
          const cutoff = totalTurns - windowTurns;
          if (plantTurn <= cutoff) return 0.04;
          const relPos = (plantTurn - cutoff) / Math.max(1, windowTurns);
          const midDip = 4.0 * relPos * (1.0 - relPos);
          return clamp(0.96 - 0.08 * midDip, 0.84, 0.98);
        }}

        if (archId === "rolling_summary") {{
          const cycles = Math.max(0, Math.floor((totalTurns - plantTurn) / compactionInterval));
          if (cycles === 0) return 0.93;
          return clamp(0.90 * Math.pow(0.78, cycles), 0.18, 0.93);
        }}

        const cycles = Math.max(0, Math.floor((totalTurns - plantTurn) / compactionInterval));
        const contextLoad = Math.min(1.0, finalPromptTokens / maxCtx);
        if (semanticPinning) {{
          return clamp(0.97 - 0.015 * cycles - 0.04 * contextLoad, 0.78, 0.98);
        }}
        return clamp(0.92 * Math.pow(0.86, cycles) - 0.03 * contextLoad, 0.32, 0.94);
      }}

      function simulateSingleArch(archId, cfg) {{
        const totalTurns = cfg.total_turns;
        const sessions = cfg.sessions;
        const tokensPerTurn = cfg.tokens_per_turn;
        const maxCtx = cfg.max_context_tokens;
        const windowTurns = cfg.window_turns;
        const compactionInterval = cfg.compaction_interval;
        const plantedFacts = cfg.planted_facts;
        const inPrice = cfg.input_price_per_1m_usd;
        const cacheDiscount = cfg.cached_input_discount;
        const outPrice = cfg.output_price_per_1m_usd;
        const outPerTurn = cfg.output_tokens_per_turn;
        const semanticPinning = cfg.semantic_pinning;
        const prefixCacheEnabled = cfg.prefix_cache_enabled;

        const cachedInPrice = inPrice * (1.0 - cacheDiscount);

        let prevPrompt = 0;
        let summaryTokens = 0;
        let semanticTokens = 0;
        let episodicTokens = 0;
        let prevStablePrefix = SYSTEM_PROMPT_TOKENS;

        let peakPrompt = 0;
        let overflowTurns = 0;
        let compactionEvents = 0;

        let totalInputTokens = 0;
        let totalCachedTokens = 0;
        let totalOutputTokens = 0;
        let compactionOverheadTokens = 0;
        let cumulativeCost = 0.0;
        let cumulativeTokens = 0;
        let uncachedBaselineCost = 0.0;

        const turnSeries = [];
        const factsPerTurnRate = plantedFacts / totalTurns;

        for (let t = 1; t <= totalTurns; t += 1) {{
          let compactedThisTurn = false;
          let compIn = 0;
          let compOut = 0;
          let promptTokens = 0;
          let cachedTokens = 0;

          if (archId === "raw_append") {{
            const rawPrompt = SYSTEM_PROMPT_TOKENS + t * tokensPerTurn;
            const overflow = rawPrompt > maxCtx;
            if (overflow) overflowTurns += 1;
            promptTokens = Math.min(maxCtx, rawPrompt);
            if (prefixCacheEnabled && t > 1) {{
              cachedTokens = overflow ? SYSTEM_PROMPT_TOKENS : Math.min(prevPrompt, promptTokens);
            }}
          }} else if (archId === "sliding_window") {{
            const kept = Math.min(t, windowTurns);
            const rawPrompt = SYSTEM_PROMPT_TOKENS + kept * tokensPerTurn;
            if (rawPrompt > maxCtx) overflowTurns += 1;
            promptTokens = Math.min(maxCtx, rawPrompt);
            if (prefixCacheEnabled && t > 1) {{
              if (t <= windowTurns && rawPrompt <= maxCtx) {{
                cachedTokens = Math.min(prevPrompt, promptTokens);
              }} else {{
                cachedTokens = SYSTEM_PROMPT_TOKENS;
              }}
            }}
          }} else if (archId === "rolling_summary") {{
            if (t > 1 && (t - 1) % compactionInterval === 0) {{
              compactedThisTurn = true;
              compactionEvents += 1;
              const summaryCap = Math.max(400, Math.floor(maxCtx * 0.25));
              const addedSummary = Math.floor(compactionInterval * tokensPerTurn * 0.18);
              summaryTokens = Math.min(summaryCap, summaryTokens + addedSummary);
              compIn = prevPrompt;
              compOut = Math.floor(summaryTokens * 0.65);
            }}
            const recent = ((t - 1) % compactionInterval) + 1;
            const rawPrompt = SYSTEM_PROMPT_TOKENS + summaryTokens + recent * tokensPerTurn;
            if (rawPrompt > maxCtx) overflowTurns += 1;
            promptTokens = Math.min(maxCtx, rawPrompt);
            if (prefixCacheEnabled && t > 1) {{
              if (compactedThisTurn || rawPrompt > maxCtx) {{
                cachedTokens = SYSTEM_PROMPT_TOKENS;
              }} else {{
                cachedTokens = Math.min(prevPrompt, promptTokens);
              }}
            }}
          }} else {{
            if (semanticPinning) {{
              const factsSoFar = Math.min(plantedFacts, Math.ceil(t * factsPerTurnRate));
              const targetSem = factsSoFar * SEMANTIC_TOKENS_PER_FACT;
              if (targetSem > semanticTokens) semanticTokens = targetSem;
            }}
            if (t > 1 && (t - 1) % compactionInterval === 0) {{
              compactedThisTurn = true;
              compactionEvents += 1;
              const episodicCap = Math.max(600, Math.floor(maxCtx * 0.30));
              const chunkTokens = Math.floor(compactionInterval * tokensPerTurn * 0.14);
              episodicTokens = Math.min(episodicCap, episodicTokens + chunkTokens);
              compIn = compactionInterval * tokensPerTurn + 200;
              compOut = chunkTokens + (semanticPinning ? 40 : 0);
            }}
            const recent = Math.min(windowTurns, ((t - 1) % compactionInterval) + 1);
            const stablePrefix = SYSTEM_PROMPT_TOKENS + semanticTokens + episodicTokens;
            const rawPrompt = stablePrefix + recent * tokensPerTurn;
            if (rawPrompt > maxCtx) overflowTurns += 1;
            promptTokens = Math.min(maxCtx, rawPrompt);

            if (prefixCacheEnabled && t > 1) {{
              if (rawPrompt > maxCtx) {{
                cachedTokens = Math.min(SYSTEM_PROMPT_TOKENS + semanticTokens, promptTokens);
              }} else if (compactedThisTurn) {{
                cachedTokens = Math.min(prevStablePrefix, promptTokens);
              }} else {{
                cachedTokens = Math.min(prevPrompt, promptTokens);
              }}
            }}
            prevStablePrefix = stablePrefix;
          }}

          cachedTokens = Math.max(0, Math.min(promptTokens, cachedTokens));
          const uncachedTokens = promptTokens - cachedTokens;

          const turnInCost =
            (uncachedTokens / 1000000.0) * inPrice +
            (cachedTokens / 1000000.0) * cachedInPrice +
            (compIn / 1000000.0) * inPrice;
          const turnOutCost = ((outPerTurn + compOut) / 1000000.0) * outPrice;
          const turnCost = turnInCost + turnOutCost;

          uncachedBaselineCost +=
            ((promptTokens + compIn) / 1000000.0) * inPrice +
            ((outPerTurn + compOut) / 1000000.0) * outPrice;

          cumulativeCost += turnCost;
          totalInputTokens += promptTokens + compIn;
          totalCachedTokens += cachedTokens;
          totalOutputTokens += outPerTurn + compOut;
          compactionOverheadTokens += compIn + compOut;
          cumulativeTokens += promptTokens + compIn + outPerTurn + compOut;
          peakPrompt = Math.max(peakPrompt, promptTokens);
          prevPrompt = promptTokens;

          turnSeries.push({{
            turn: t,
            prompt_tokens: promptTokens,
            cached_tokens: cachedTokens,
            cumulative_cost_usd: round4(cumulativeCost),
            cumulative_tokens: cumulativeTokens,
          }});
        }}

        const finalPromptTokens = prevPrompt;
        const facts = plantedFactPositions(totalTurns, plantedFacts);
        const bucketScores = {{ early: [], mid: [], late: [] }};
        for (const [bucket, plantT] of facts) {{
          bucketScores[bucket].push(factRecallAtTurn(archId, plantT, cfg, finalPromptTokens));
        }}

        const avg = (arr) => arr.reduce((a, b) => a + b, 0) / Math.max(1, arr.length);
        const earlyRecall = avg(bucketScores.early);
        const midRecall = avg(bucketScores.mid);
        const lateRecall = avg(bucketScores.late);
        const allScores = bucketScores.early.concat(bucketScores.mid, bucketScores.late);
        const overallRecall = avg(allScores);

        const curveSpecs = [
          [10, "Early"],
          [30, "Early-Mid"],
          [50, "Mid"],
          [70, "Mid-Late"],
          [90, "Late"],
        ];
        const curvePoints = curveSpecs.map(([pct, label]) => {{
          const sampleTurn = Math.max(1, Math.min(totalTurns, Math.round((pct / 100.0) * totalTurns)));
          return {{
            position_pct: pct,
            bucket: label,
            recall: round4(factRecallAtTurn(archId, sampleTurn, cfg, finalPromptTokens)),
          }};
        }});

        const sessionFactor = (sessions - 1) * 0.008;
        let contextDrift = 0.0;
        if (archId === "raw_append") {{
          const overflowFrac = overflowTurns / totalTurns;
          contextDrift = clamp((1.0 - overallRecall) * 0.65 + overflowFrac * 0.22 + sessionFactor, 0.02, 0.95);
        }} else if (archId === "sliding_window") {{
          contextDrift = clamp((1.0 - overallRecall) * 0.88 + sessionFactor * 1.4, 0.05, 0.95);
        }} else if (archId === "rolling_summary") {{
          contextDrift = clamp((1.0 - overallRecall) * 0.68 + compactionEvents * 0.024 + sessionFactor, 0.04, 0.92);
        }} else if (semanticPinning) {{
          contextDrift = clamp((1.0 - overallRecall) * 0.55 + sessionFactor * 0.45, 0.02, 0.45);
        }} else {{
          contextDrift = clamp((1.0 - overallRecall) * 0.68 + compactionEvents * 0.015 + sessionFactor, 0.04, 0.75);
        }}

        const promptTokenSum = turnSeries.reduce((acc, pt) => acc + pt.prompt_tokens, 0);
        const prefixCacheHitRate = totalCachedTokens / Math.max(1, promptTokenSum);
        const cacheSavingsUsd = Math.max(0.0, uncachedBaselineCost - cumulativeCost);
        const recallPerDollar = overallRecall / Math.max(0.0001, cumulativeCost);

        return {{
          architecture: Object.assign({{}}, ARCHITECTURE_CATALOG[archId]),
          recall: {{
            early: round4(earlyRecall),
            mid: round4(midRecall),
            late: round4(lateRecall),
            overall: round4(overallRecall),
            meets_mid_target: midRecall >= TARGETS.min_mid_recall,
            curve_points: curvePoints,
          }},
          memory_health: {{
            context_drift: round4(contextDrift),
            drift_within_target: contextDrift <= TARGETS.max_context_drift,
            prefix_cache_hit_rate: round4(prefixCacheHitRate),
            cache_within_target: prefixCacheHitRate >= TARGETS.min_cache_hit_rate,
            peak_prompt_tokens: peakPrompt,
            final_prompt_tokens: finalPromptTokens,
            context_overflow_turns: overflowTurns,
            compaction_events: compactionEvents,
          }},
          cost: {{
            total_input_tokens: totalInputTokens,
            total_cached_tokens: totalCachedTokens,
            total_output_tokens: totalOutputTokens,
            compaction_overhead_tokens: compactionOverheadTokens,
            total_cost_usd: round4(cumulativeCost),
            cost_per_turn_usd: round4(cumulativeCost / totalTurns),
            cache_savings_usd: round4(cacheSavingsUsd),
            recall_per_dollar: round2(recallPerDollar),
          }},
          turn_series: turnSeries,
        }};
      }}

      function simulateMemoryStatic(rawCfg) {{
        const cfg = Object.assign({{}}, DEFAULT_CONFIG, rawCfg || {{}});
        const selectedId = cfg.architecture;
        const allRuns = {{}};
        const comparison = [];
        for (const archId of Object.keys(ARCHITECTURE_CATALOG)) {{
          const run = simulateSingleArch(archId, cfg);
          allRuns[archId] = run;
          comparison.push({{
            architecture: archId,
            name: run.architecture.name,
            early_recall: run.recall.early,
            mid_recall: run.recall.mid,
            late_recall: run.recall.late,
            overall_recall: run.recall.overall,
            curve_points: run.recall.curve_points,
            context_drift: run.memory_health.context_drift,
            prefix_cache_hit_rate: run.memory_health.prefix_cache_hit_rate,
            total_cost_usd: run.cost.total_cost_usd,
            recall_per_dollar: run.cost.recall_per_dollar,
            final_prompt_tokens: run.memory_health.final_prompt_tokens,
            cumulative_cost_series: run.turn_series.map((pt) => pt.cumulative_cost_usd),
          }});
        }}
        const active = allRuns[selectedId];
        return {{
          architecture: active.architecture,
          config: cfg,
          recall: active.recall,
          memory_health: active.memory_health,
          cost: active.cost,
          turn_series: active.turn_series,
          comparison: comparison,
          targets: TARGETS,
          mode: "static_browser_simulator",
        }};
      }}

      function renderRecallSvg(sim) {{
        const w = 720, h = 310, pl = 62, pr = 26, pt = 48, pb = 46;
        const pw = w - pl - pr, ph = h - pt - pb;
        const activeId = sim.architecture.id;
        const sx = (pct) => pl + ((pct - 10.0) / 80.0) * pw;
        const sy = (rec) => pt + (1.0 - clamp(Number(rec), 0.0, 1.0)) * ph;

        let gridY = "";
        for (const yv of [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]) {{
          gridY += `<line x1="${{pl}}" y1="${{sy(yv).toFixed(1)}}" x2="${{pl + pw}}" y2="${{sy(yv).toFixed(1)}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`;
          gridY += `<text x="${{pl - 8}}" y="${{(sy(yv) + 3.5).toFixed(1)}}" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{Math.round(yv * 100)}}%</text>`;
        }}

        let gridX = "";
        for (const [pct, lbl] of [[10, "Early (10%)"], [30, "Early-Mid (30%)"], [50, "Mid (50%)"], [70, "Mid-Late (70%)"], [90, "Late (90%)"]]) {{
          gridX += `<line x1="${{sx(pct).toFixed(1)}}" y1="${{pt}}" x2="${{sx(pct).toFixed(1)}}" y2="${{pt + ph}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`;
          gridX += `<text x="${{sx(pct).toFixed(1)}}" y="${{pt + ph + 18}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{lbl}}</text>`;
        }}

        let legend = "";
        let lx = pl;
        for (const [aid, spec] of Object.entries(ARCH_STYLE)) {{
          const [shortLbl, color, dash] = spec;
          const dashAttr = dash ? ` stroke-dasharray="${{dash}}"` : "";
          const sw = aid === activeId ? "3" : "2";
          legend += `<line x1="${{lx}}" y1="18" x2="${{lx + 18}}" y2="18" stroke="${{color}}" stroke-width="${{sw}}"${{dashAttr}}/>`;
          legend += `<text x="${{lx + 24}}" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">${{shortLbl}}</text>`;
          lx += 34 + shortLbl.length * 6 + 14;
        }}

        const targetY = sy(TARGETS.min_mid_recall);
        const targetLine = `<line x1="${{pl}}" y1="${{targetY.toFixed(1)}}" x2="${{pl + pw}}" y2="${{targetY.toFixed(1)}}" stroke="var(--rust)" stroke-width="1.5" stroke-dasharray="5 4" opacity="0.75"/>` +
          `<text x="${{pl + pw - 4}}" y="${{(targetY - 5).toFixed(1)}}" text-anchor="end" fill="var(--rust)" font-family="var(--font-label)" font-size="10" font-weight="700">80% Mid-Recall Target</text>`;

        let lines = "";
        for (const row of sim.comparison) {{
          const spec = ARCH_STYLE[row.architecture] || [row.architecture, "var(--ink)", ""];
          const color = spec[1], dash = spec[2];
          const isActive = row.architecture === activeId;
          const sw = isActive ? "3.2" : "2.0";
          const op = isActive ? "1.0" : "0.78";
          const dashAttr = dash ? ` stroke-dasharray="${{dash}}"` : "";
          const poly = row.curve_points.map((p) => `${{sx(p.position_pct).toFixed(1)}},${{sy(p.recall).toFixed(1)}}`).join(" ");
          lines += `<polyline fill="none" stroke="${{color}}" stroke-width="${{sw}}" opacity="${{op}}"${{dashAttr}} points="${{poly}}"/>`;
          const r = isActive ? "4.4" : "3.0";
          for (const p of row.curve_points) {{
            lines += `<circle cx="${{sx(p.position_pct).toFixed(1)}}" cy="${{sy(p.recall).toFixed(1)}}" r="${{r}}" fill="${{color}}" stroke="var(--sand)" stroke-width="1.2"/>`;
          }}
        }}

        return `<svg class="sd-svg" id="ml-svg-recall" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="Lost-in-the-Middle U-shaped needle recall curve">` +
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>` +
          `${{legend}}${{gridY}}${{gridX}}${{targetLine}}${{lines}}` +
          `<line x1="${{pl}}" y1="${{pt + ph}}" x2="${{pl + pw}}" y2="${{pt + ph}}" stroke="var(--line-strong)" stroke-width="1.5"/>` +
          `<line x1="${{pl}}" y1="${{pt}}" x2="${{pl}}" y2="${{pt + ph}}" stroke="var(--line-strong)" stroke-width="1.5"/>` +
          `<text x="${{(pl + pw / 2).toFixed(1)}}" y="${{h - 8}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Planted Fact Position Across Horizon (Early &rarr; Mid &rarr; Late)</text></svg>`;
      }}

      function renderCostSvg(sim) {{
        const w = 720, h = 310, pl = 66, pr = 86, pt = 48, pb = 46;
        const pw = w - pl - pr, ph = h - pt - pb;
        const activeId = sim.architecture.id;
        const totalTurns = sim.config.total_turns;

        let maxCost = 0.25;
        for (const row of sim.comparison) {{
          const s = row.cumulative_cost_series || [];
          if (s.length) maxCost = Math.max(maxCost, Number(s[s.length - 1]));
        }}
        const yMax = Math.max(0.2, Math.ceil(maxCost * 5.0) / 5.0);

        const sx = (t) => (totalTurns <= 1 ? pl : pl + ((t - 1) / (totalTurns - 1)) * pw);
        const sy = (c) => pt + (1.0 - clamp(Number(c), 0.0, yMax) / yMax) * ph;

        let gridY = "";
        for (const frac of [0.0, 0.25, 0.5, 0.75, 1.0]) {{
          const yv = yMax * frac;
          gridY += `<line x1="${{pl}}" y1="${{sy(yv).toFixed(1)}}" x2="${{pl + pw}}" y2="${{sy(yv).toFixed(1)}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`;
          gridY += `<text x="${{pl - 8}}" y="${{(sy(yv) + 3.5).toFixed(1)}}" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">$${{yv.toFixed(2)}}</text>`;
        }}

        const step = Math.max(1, Math.floor(totalTurns / 5));
        const tickSet = new Set([1, totalTurns]);
        for (let t = step; t < totalTurns; t += step) tickSet.add(t);
        const xTicks = Array.from(tickSet).sort((a, b) => a - b);
        let gridX = "";
        for (const tv of xTicks) {{
          gridX += `<line x1="${{sx(tv).toFixed(1)}}" y1="${{pt}}" x2="${{sx(tv).toFixed(1)}}" y2="${{pt + ph}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`;
          gridX += `<text x="${{sx(tv).toFixed(1)}}" y="${{pt + ph + 18}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">T${{tv}}</text>`;
        }}

        let legend = "";
        let lx = pl;
        for (const [aid, spec] of Object.entries(ARCH_STYLE)) {{
          const [shortLbl, color, dash] = spec;
          const dashAttr = dash ? ` stroke-dasharray="${{dash}}"` : "";
          const sw = aid === activeId ? "3" : "2";
          legend += `<line x1="${{lx}}" y1="18" x2="${{lx + 18}}" y2="18" stroke="${{color}}" stroke-width="${{sw}}"${{dashAttr}}/>`;
          legend += `<text x="${{lx + 24}}" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">${{shortLbl}}</text>`;
          lx += 34 + shortLbl.length * 6 + 14;
        }}

        let lines = "";
        const endLabels = [];
        for (const row of sim.comparison) {{
          const spec = ARCH_STYLE[row.architecture] || [row.architecture, "var(--ink)", ""];
          const color = spec[1], dash = spec[2];
          const isActive = row.architecture === activeId;
          const sw = isActive ? "3.2" : "2.0";
          const op = isActive ? "1.0" : "0.78";
          const dashAttr = dash ? ` stroke-dasharray="${{dash}}"` : "";
          const s = row.cumulative_cost_series || [];
          const poly = s.map((v, idx) => `${{sx(idx + 1).toFixed(1)}},${{sy(v).toFixed(1)}}`).join(" ");
          lines += `<polyline fill="none" stroke="${{color}}" stroke-width="${{sw}}" opacity="${{op}}"${{dashAttr}} points="${{poly}}"/>`;
          if (s.length) {{
            const last = Number(s[s.length - 1]);
            endLabels.push([sy(last), `$${{last.toFixed(2)}}`, color, isActive]);
          }}
        }}

        endLabels.sort((a, b) => a[0] - b[0]);
        const placed = [];
        for (const [rawY, txt, color, isActive] of endLabels) {{
          let ly = rawY;
          if (placed.length && ly - placed[placed.length - 1] < 13.0) ly = placed[placed.length - 1] + 13.0;
          ly = Math.min(pt + ph, Math.max(pt + 6.0, ly));
          placed.push(ly);
          const fw = isActive ? "700" : "500";
          lines += `<text x="${{(pl + pw + 7).toFixed(1)}}" y="${{(ly + 3.5).toFixed(1)}}" text-anchor="start" fill="${{color}}" font-family="var(--font-label)" font-size="10.5" font-weight="${{fw}}">${{txt}}</text>`;
        }}

        return `<svg class="sd-svg" id="ml-svg-cost" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="Cumulative token cost trajectory across turns">` +
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>` +
          `${{legend}}${{gridY}}${{gridX}}${{lines}}` +
          `<line x1="${{pl}}" y1="${{pt + ph}}" x2="${{pl + pw}}" y2="${{pt + ph}}" stroke="var(--line-strong)" stroke-width="1.5"/>` +
          `<line x1="${{pl}}" y1="${{pt}}" x2="${{pl}}" y2="${{pt + ph}}" stroke="var(--line-strong)" stroke-width="1.5"/>` +
          `<text x="${{(pl + pw / 2).toFixed(1)}}" y="${{h - 8}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Cumulative ${{totalTurns}}-Turn Token Spend (USD, Including Compaction &amp; Prefix Cache Discount)</text></svg>`;
      }}

      let currentArch = DEFAULT_CONFIG.architecture;
      let liveMode = false;

      const elTurns = document.getElementById("ml-total-turns");
      const elSessions = document.getElementById("ml-sessions");
      const elTokTurn = document.getElementById("ml-tokens-turn");
      const elMaxCtx = document.getElementById("ml-max-ctx");
      const elWinTurns = document.getElementById("ml-window-turns");
      const elCompact = document.getElementById("ml-compaction");
      const elFacts = document.getElementById("ml-facts");
      const elCacheDisc = document.getElementById("ml-cache-disc");
      const elSemPin = document.getElementById("ml-semantic-pin");
      const elPrefCache = document.getElementById("ml-prefix-cache");

      function readConfig() {{
        return {{
          architecture: currentArch,
          total_turns: parseInt(elTurns.value, 10),
          sessions: parseInt(elSessions.value, 10),
          tokens_per_turn: parseInt(elTokTurn.value, 10),
          max_context_tokens: parseInt(elMaxCtx.value, 10),
          window_turns: parseInt(elWinTurns.value, 10),
          compaction_interval: parseInt(elCompact.value, 10),
          planted_facts: parseInt(elFacts.value, 10),
          input_price_per_1m_usd: DEFAULT_CONFIG.input_price_per_1m_usd,
          cached_input_discount: parseInt(elCacheDisc.value, 10) / 100.0,
          output_price_per_1m_usd: DEFAULT_CONFIG.output_price_per_1m_usd,
          output_tokens_per_turn: DEFAULT_CONFIG.output_tokens_per_turn,
          semantic_pinning: Boolean(elSemPin.checked),
          prefix_cache_enabled: Boolean(elPrefCache.checked),
        }};
      }}

      function syncLabels(cfg) {{
        document.getElementById("ml-val-total-turns").textContent = String(cfg.total_turns);
        document.getElementById("ml-val-sessions").textContent = String(cfg.sessions);
        document.getElementById("ml-val-tokens-turn").textContent = String(cfg.tokens_per_turn);
        document.getElementById("ml-val-max-ctx").textContent = String(cfg.max_context_tokens);
        document.getElementById("ml-val-window-turns").textContent = String(cfg.window_turns);
        document.getElementById("ml-val-compaction").textContent = String(cfg.compaction_interval);
        document.getElementById("ml-val-facts").textContent = String(cfg.planted_facts);
        document.getElementById("ml-val-cache-disc").textContent = Math.round(cfg.cached_input_discount * 100) + "%";
      }}

      function renderResult(sim) {{
        const rec = sim.recall;
        const h = sim.memory_health;
        const c = sim.cost;
        const ok = rec.meets_mid_target && h.drift_within_target;
        const banner = document.getElementById("ml-banner");
        banner.className = "ml-banner " + (ok ? "ml-banner--ok" : "ml-banner--warn");
        banner.innerHTML = "";
        const st = document.createElement("strong");
        st.textContent = sim.architecture.name + ": ";
        banner.appendChild(st);
        banner.appendChild(document.createTextNode(
          ok
            ? "PASS — Mid-session needle recall and context drift meet long-horizon targets."
            : "DEGRADED — Mid-session recall or context drift breaches long-horizon targets."
        ));

        document.getElementById("ml-arch-desc").textContent = sim.architecture.description;
        document.getElementById("ml-m-eml").textContent =
          `${{(rec.early * 100).toFixed(0)}}% / ${{(rec.mid * 100).toFixed(0)}}% / ${{(rec.late * 100).toFixed(0)}}%`;
        document.getElementById("ml-m-overall").textContent = `Overall ${{(rec.overall * 100).toFixed(1)}}%`;
        document.getElementById("ml-m-drift").textContent = `${{(h.context_drift * 100).toFixed(1)}}%`;
        document.getElementById("ml-m-cache").textContent = `${{(h.prefix_cache_hit_rate * 100).toFixed(1)}}%`;
        document.getElementById("ml-m-savings").textContent = `Saved $${{c.cache_savings_usd.toFixed(3)}}`;
        document.getElementById("ml-m-cost").textContent = `$${{c.total_cost_usd.toFixed(4)}}`;
        document.getElementById("ml-m-per-turn").textContent = `$${{c.cost_per_turn_usd.toFixed(4)}} / turn`;
        document.getElementById("ml-m-rpd").textContent = c.recall_per_dollar.toFixed(2);
        document.getElementById("ml-m-peak").textContent = `${{h.peak_prompt_tokens.toLocaleString()}} tok`;
        document.getElementById("ml-m-overflow").textContent = `Overflows: ${{h.context_overflow_turns}} turns`;

        document.getElementById("ml-chart-recall").innerHTML = renderRecallSvg(sim);
        document.getElementById("ml-chart-cost").innerHTML = renderCostSvg(sim);
      }}

      async function runUpdate() {{
        const cfg = readConfig();
        syncLabels(cfg);
        if (liveMode) {{
          try {{
            const resp = await fetch("/api/memory-lab/simulate", {{
              method: "POST",
              headers: {{ "Content-Type": "application/json" }},
              body: JSON.stringify(cfg),
            }});
            if (resp.ok) {{
              const data = await resp.json();
              renderResult(data);
              return;
            }}
          }} catch (_err) {{
            // Fall back to static JS simulator below
          }}
        }}
        renderResult(simulateMemoryStatic(cfg));
      }}

      document.querySelectorAll("#ml-presets [data-arch]").forEach((btn) => {{
        btn.addEventListener("click", () => {{
          currentArch = btn.getAttribute("data-arch");
          document.querySelectorAll("#ml-presets [data-arch]").forEach((b) => {{
            b.classList.toggle("ml-btn--primary", b === btn);
          }});
          runUpdate();
        }});
      }});

      document.getElementById("ml-reset-btn").addEventListener("click", () => {{
        currentArch = DEFAULT_CONFIG.architecture;
        elTurns.value = String(DEFAULT_CONFIG.total_turns);
        elSessions.value = String(DEFAULT_CONFIG.sessions);
        elTokTurn.value = String(DEFAULT_CONFIG.tokens_per_turn);
        elMaxCtx.value = String(DEFAULT_CONFIG.max_context_tokens);
        elWinTurns.value = String(DEFAULT_CONFIG.window_turns);
        elCompact.value = String(DEFAULT_CONFIG.compaction_interval);
        elFacts.value = String(DEFAULT_CONFIG.planted_facts);
        elCacheDisc.value = String(Math.round(DEFAULT_CONFIG.cached_input_discount * 100));
        elSemPin.checked = Boolean(DEFAULT_CONFIG.semantic_pinning);
        elPrefCache.checked = Boolean(DEFAULT_CONFIG.prefix_cache_enabled);
        document.querySelectorAll("#ml-presets [data-arch]").forEach((b) => {{
          b.classList.toggle("ml-btn--primary", b.getAttribute("data-arch") === currentArch);
        }});
        runUpdate();
      }});

      [elTurns, elSessions, elTokTurn, elMaxCtx, elWinTurns, elCompact, elFacts, elCacheDisc, elSemPin, elPrefCache].forEach((el) => {{
        el.addEventListener("input", runUpdate);
        el.addEventListener("change", runUpdate);
      }});

      fetch("runtime-mode.json")
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          const pill = document.getElementById("ml-mode-pill");
          if (pill) {{
            pill.textContent = liveMode ? "Mode: Live Python Backend" : "Mode: Static Browser Simulator";
          }}
        }})
        .catch(() => {{
          liveMode = false;
        }});
    }})();
    </script>
    """

    return page_shell(
        "Long-Horizon Agent Memory & Context-Compaction Lab",
        "memory-lab",
        body,
        extra_style=extra_style,
    )
