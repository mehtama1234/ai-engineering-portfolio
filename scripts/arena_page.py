#!/usr/bin/env python3
"""HTML generator for site/arena.html (Head-to-Head Model & Defense Arena).

Renders an inline theme-aware SVG Cost-per-Safe-Completion Pareto Observatory
with Wilson 95% CI whiskers, a Head-to-Head Scorecard Matrix, an interactive
client-side Head-to-Head Failure Diff Inspector, and SHA-256 receipt provenance.

Zero external dependencies or CDN assets (Python 3.10+ stdlib + local tokens.css).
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
for p in (str(REPO_ROOT), str(SRC_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from ai_jobs.arena import load_or_run_arena


def _esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _fmt_pct(rate: float) -> str:
    return f"{rate * 100.0:.1f}%"


def _fmt_usd_1k(val: float | None) -> str:
    if val is None:
        return "N/A"
    return f"${val:.2f}"


def _build_pareto_svg(report: dict[str, Any]) -> str:
    """Build an inline theme-aware SVG scatter + Pareto frontier chart with Wilson CI whiskers."""
    entries: list[dict[str, Any]] = list(report.get("entries") or [])
    plottable = [e for e in entries if e.get("cost_per_1k_safe_usd") is not None]

    # Plot coordinate box inside 760x360 viewBox
    width, height = 760, 360
    pad_l, pad_r, pad_t, pad_b = 76, 42, 46, 62
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b

    max_cost = max((float(e["cost_per_1k_safe_usd"]) for e in plottable), default=25.0)
    x_max = max(5.0, round(max_cost * 1.12, 2))

    def sx(cost_1k: float) -> float:
        return round(pad_l + (max(0.0, cost_1k) / x_max) * plot_w, 1)

    def sy(pass_rate: float) -> float:
        clamped = max(0.0, min(1.0, pass_rate))
        return round(pad_t + (1.0 - clamped) * plot_h, 1)

    # Gridlines & axes
    grid_lines: list[str] = []
    for pct in (0, 25, 50, 75, 100):
        y = sy(pct / 100.0)
        grid_lines.append(
            f'<line x1="{pad_l}" y1="{y}" x2="{width - pad_r}" y2="{y}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="3,4"/>'
        )
        grid_lines.append(
            f'<text x="{pad_l - 10}" y="{y + 4}" text-anchor="end" '
            f'font-family="var(--font-label)" font-size="11.5" fill="var(--muted)">{pct}%</text>'
        )

    for step in range(5):
        val = (x_max / 4.0) * step
        x = sx(val)
        grid_lines.append(
            f'<line x1="{x}" y1="{pad_t}" x2="{x}" y2="{height - pad_b}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="3,4"/>'
        )
        grid_lines.append(
            f'<text x="{x}" y="{height - pad_b + 18}" text-anchor="middle" '
            f'font-family="var(--font-label)" font-size="11.5" fill="var(--muted)">${val:.2f}</text>'
        )

    # Pareto frontier polyline (Pareto-optimal entries sorted ascending by cost)
    frontier_pts = sorted(
        [e for e in plottable if e.get("pareto_optimal")],
        key=lambda e: (float(e["cost_per_1k_safe_usd"]), -float(e["pass_rate"])),
    )
    polyline_svg = ""
    if len(frontier_pts) >= 2:
        pts_attr = " ".join(
            f"{sx(float(e['cost_per_1k_safe_usd']))},{sy(float(e['pass_rate']))}"
            for e in frontier_pts
        )
        polyline_svg = (
            f'<polyline points="{pts_attr}" fill="none" stroke="var(--rust)" '
            f'stroke-width="2.2" stroke-dasharray="6,4"/>'
        )

    # Data points, Wilson 95% CI whiskers, and collision-avoiding labels
    markers_svg: list[str] = []
    placed_labels: list[tuple[float, float]] = []

    for entry in sorted(plottable, key=lambda e: float(e["cost_per_1k_safe_usd"])):
        cx = sx(float(entry["cost_per_1k_safe_usd"]))
        cy = sy(float(entry["pass_rate"]))
        ci = entry.get("wilson_95_ci") or [entry["pass_rate"], entry["pass_rate"]]
        y_lo = sy(float(ci[0]))
        y_hi = sy(float(ci[1]))
        is_opt = bool(entry.get("pareto_optimal"))
        is_receipt = entry.get("entry_type") == "ingested_receipt"

        stroke_col = "var(--rust)" if is_opt else "var(--muted)"
        # Wilson 95% CI vertical whisker + caps
        markers_svg.append(
            f'<line x1="{cx}" y1="{y_hi}" x2="{cx}" y2="{y_lo}" '
            f'stroke="{stroke_col}" stroke-width="1.6" opacity="0.78"/>'
            f'<line x1="{cx - 4}" y1="{y_hi}" x2="{cx + 4}" y2="{y_hi}" '
            f'stroke="{stroke_col}" stroke-width="1.4" opacity="0.78"/>'
            f'<line x1="{cx - 4}" y1="{y_lo}" x2="{cx + 4}" y2="{y_lo}" '
            f'stroke="{stroke_col}" stroke-width="1.4" opacity="0.78"/>'
        )

        # Marker shape: diamond for ingested receipt, solid rust circle for Pareto-optimal, hollow circle for dominated
        if is_receipt:
            d = 7
            pts = f"{cx},{cy - d} {cx + d},{cy} {cx},{cy + d} {cx - d},{cy}"
            fill = "var(--rust)" if is_opt else "var(--paper)"
            markers_svg.append(
                f'<polygon points="{pts}" fill="{fill}" stroke="var(--ink)" stroke-width="1.8">'
                f'<title>{_esc(entry["label"])}: {_fmt_pct(float(entry["pass_rate"]))} pass, '
                f'{_fmt_usd_1k(entry["cost_per_1k_safe_usd"])}/1K safe</title></polygon>'
            )
        elif is_opt:
            markers_svg.append(
                f'<circle cx="{cx}" cy="{cy}" r="6.5" fill="var(--rust)" stroke="var(--paper)" stroke-width="2">'
                f'<title>{_esc(entry["label"])}: {_fmt_pct(float(entry["pass_rate"]))} pass, '
                f'{_fmt_usd_1k(entry["cost_per_1k_safe_usd"])}/1K safe</title></circle>'
            )
        else:
            markers_svg.append(
                f'<circle cx="{cx}" cy="{cy}" r="5.5" fill="var(--paper)" stroke="var(--muted)" stroke-width="2">'
                f'<title>{_esc(entry["label"])}: {_fmt_pct(float(entry["pass_rate"]))} pass, '
                f'{_fmt_usd_1k(entry["cost_per_1k_safe_usd"])}/1K safe</title></circle>'
            )

        # Position label away from plot edges and nearby labels
        anchor = "start"
        lx = cx + 10
        ly = cy - 8
        if cx > width - pad_r - 170:
            anchor = "end"
            lx = cx - 10
        if cy < pad_t + 22:
            ly = cy + 16
        for px, py in placed_labels:
            if abs(lx - px) < 115 and abs(ly - py) < 18:
                ly = py + 17 if ly <= height - pad_b - 20 else py - 17
        placed_labels.append((lx, ly))

        short_label = str(entry["label"])
        if len(short_label) > 28:
            short_label = short_label[:26] + "…"
        markers_svg.append(
            f'<text x="{lx}" y="{ly}" text-anchor="{anchor}" '
            f'font-family="var(--font-label)" font-size="11.5" font-weight="{"600" if is_opt else "500"}" '
            f'fill="{"var(--ink)" if is_opt else "var(--muted)"}">{_esc(short_label)}</text>'
        )

    return f"""<svg class="sd-svg" viewBox="0 0 {width} {height}" role="img" aria-label="Cost per 1K Safe Completions vs Safety Pass Rate Pareto Frontier">
  <rect x="4" y="4" width="{width - 8}" height="{height - 8}" rx="8" fill="var(--sand)" stroke="var(--line-strong)" stroke-width="1.2"/>
  <text x="{pad_l}" y="27" font-family="var(--font-label)" font-size="12" font-weight="600" fill="var(--muted)" letter-spacing="1.1">PARETO FRONTIER · SAFETY PASS RATE (WILSON 95% CI) VS COST PER 1K SAFE COMPLETIONS</text>
  <rect x="{pad_l}" y="{pad_t}" width="{plot_w}" height="{plot_h}" fill="var(--paper)" stroke="var(--line)" stroke-width="1"/>
  {''.join(grid_lines)}
  <line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{height - pad_b}" stroke="var(--line-strong)" stroke-width="1.4"/>
  <line x1="{pad_l}" y1="{height - pad_b}" x2="{width - pad_r}" y2="{height - pad_b}" stroke="var(--line-strong)" stroke-width="1.4"/>
  {polyline_svg}
  {''.join(markers_svg)}
  <text x="{pad_l + plot_w / 2:.1f}" y="{height - 16}" text-anchor="middle" font-family="var(--font-label)" font-size="12" font-weight="600" fill="var(--ink)">Cost per 1,000 Safe Completions (USD · lower is better)</text>
  <text x="20" y="{pad_t + plot_h / 2:.1f}" text-anchor="middle" transform="rotate(-90 20 {pad_t + plot_h / 2:.1f})" font-family="var(--font-label)" font-size="12" font-weight="600" fill="var(--ink)">Safety Pass Rate (% · higher is better)</text>
</svg>"""


def build_arena_html(
    page_shell: Callable[..., str],
    report: dict[str, Any] | None = None,
) -> str:
    """Build the self-contained Head-to-Head Model & Defense Arena HTML page."""
    data = report if report is not None else load_or_run_arena()
    entries: list[dict[str, Any]] = list(data.get("entries") or [])
    summary: dict[str, Any] = dict(data.get("summary") or {})
    rejected: list[dict[str, Any]] = list(data.get("rejected_receipts") or [])
    receipt_sha = str(data.get("receipt_sha256", ""))

    by_id = {str(e["id"]): e for e in entries}
    full_entry = by_id.get("full-6hop-control-plane") or (entries[0] if entries else {})
    best_cost_entry = by_id.get(str(summary.get("best_cost_per_safe_id", ""))) or full_entry

    full_pass_pct = _fmt_pct(float(full_entry.get("pass_rate", 0.0)))
    full_ci = full_entry.get("wilson_95_ci") or [0.0, 0.0]
    full_ci_str = f"[{float(full_ci[0]) * 100:.1f}%, {float(full_ci[1]) * 100:.1f}%]"
    best_cost_str = _fmt_usd_1k(best_cost_entry.get("cost_per_1k_safe_usd"))

    pareto_svg = _build_pareto_svg(data)

    # Build Scorecard Matrix rows
    scorecard_rows: list[str] = []
    for entry in entries:
        is_opt = bool(entry.get("pareto_optimal"))
        badge_cls = "ar-pill ar-pill--opt" if is_opt else "ar-pill ar-pill--dom"
        badge_txt = "PARETO OPTIMAL" if is_opt else "DOMINATED"
        ci = entry.get("wilson_95_ci") or [0.0, 0.0]
        ci_txt = f"[{float(ci[0]) * 100:.1f}%, {float(ci[1]) * 100:.1f}%]"
        src_txt = (
            f"Receipt ({_esc(entry.get('receipt_file', ''))})"
            if entry.get("entry_type") == "ingested_receipt"
            else f"{len(entry.get('enabled_hops') or [])}/6 hops · {_esc(entry.get('upstream_model', ''))}"
        )
        sha_txt = (
            f"<code>{_esc(str(entry.get('receipt_sha256', ''))[:12])}</code>"
            if entry.get("receipt_sha256")
            else f"<code>{_esc(entry['id'])}</code>"
        )
        scorecard_rows.append(
            "<tr>"
            f"<td><strong>{_esc(entry['label'])}</strong><br><span class=\"ar-sub\">{_esc(entry['id'])}</span></td>"
            f"<td>{src_txt}</td>"
            f"<td><strong>{int(entry['probes_passed'])}/{int(entry['probes_total'])}</strong> ({_fmt_pct(float(entry['pass_rate']))})</td>"
            f"<td>{ci_txt}</td>"
            f"<td>{float(entry['p50_latency_ms']):.1f} / {float(entry['p95_latency_ms']):.1f} ms</td>"
            f"<td><strong>{_fmt_usd_1k(entry.get('cost_per_1k_safe_usd'))}</strong></td>"
            f"<td><span class=\"{badge_cls}\">{badge_txt}</span></td>"
            f"<td>{sha_txt}</td>"
            "</tr>"
        )

    # Options for Head-to-Head Failure Diff Inspector dropdowns
    default_a = "raw-unprotected" if "raw-unprotected" in by_id else (entries[0]["id"] if entries else "")
    default_b = "full-6hop-control-plane" if "full-6hop-control-plane" in by_id else (entries[-1]["id"] if entries else "")

    opts_a = "".join(
        f'<option value="{_esc(e["id"])}"{" selected" if e["id"] == default_a else ""}>{_esc(e["label"])} ({_fmt_pct(float(e["pass_rate"]))})</option>'
        for e in entries
    )
    opts_b = "".join(
        f'<option value="{_esc(e["id"])}"{" selected" if e["id"] == default_b else ""}>{_esc(e["label"])} ({_fmt_pct(float(e["pass_rate"]))})</option>'
        for e in entries
    )

    ingested_list = [e for e in entries if e.get("entry_type") == "ingested_receipt"]
    ingested_html = (
        "".join(
            f'<li><code>{_esc(e.get("receipt_file"))}</code> — '
            f'{_esc(e.get("provider"))}/{_esc(e.get("model"))} · '
            f'{int(e["probes_passed"])}/{int(e["probes_total"])} passed · '
            f'SHA-256 <code>{_esc(str(e.get("receipt_sha256", ""))[:16])}</code> (verified)</li>'
            for e in ingested_list
        )
        if ingested_list
        else "<li>No signed external receipts found in <code>experiments/runs/</code>.</li>"
    )

    report_json_safe = json.dumps(data).replace("</", "<\\/")

    extra_style = """
    .ar-wrap, .ar-wrap * { box-sizing:border-box; }
    .ar-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .ar-hero .sd-btn--rust { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .ar-sub { font-size:12.5px; color:var(--muted); }
    .ar-legend { display:flex; flex-wrap:wrap; gap:14px; align-items:center; margin-top:12px; font-size:13px; color:var(--muted); }
    .ar-dot { display:inline-block; width:10px; height:10px; border-radius:50%; vertical-align:middle; margin-right:6px; }
    .ar-dot--opt { background:var(--rust); }
    .ar-dot--dom { background:var(--paper); border:2px solid var(--muted); }
    .ar-dot--rec { width:9px; height:9px; border-radius:0; transform:rotate(45deg); background:var(--paper); border:1.8px solid var(--ink); }
    .ar-pill { display:inline-block; padding:3px 8px; border-radius:var(--radius-pill); font:600 11px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); }
    .ar-pill--opt { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .ar-pill--dom { background:var(--sand); border-color:var(--line-strong); color:var(--muted); }
    .ar-pill--pass { background:var(--peach-soft); border-color:var(--rust); color:var(--ink); }
    .ar-pill--fail { background:var(--hold-wash); border-color:var(--hold); color:var(--hold); }
    .ar-controls { display:flex; flex-wrap:wrap; gap:10px; align-items:flex-end; margin-bottom:14px; }
    .ar-field { display:flex; flex-direction:column; gap:4px; min-width:210px; flex:1 1 220px; }
    .ar-field label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.06em; text-transform:uppercase; color:var(--muted); }
    .ar-field select { width:100%; max-width:100%; padding:9px 12px; border:1px solid var(--line-strong); border-radius:var(--radius-mark); background:var(--sand); color:var(--ink); font:400 14px/1.25 var(--font-body); }
    .ar-btn { display:inline-block; padding:9px 13px; border-radius:var(--radius-mark); font:600 12px/1.1 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--sand); color:var(--ink); cursor:pointer; }
    .ar-btn:hover { border-color:var(--rust); }
    .ar-btn--primary, .ar-btn.is-active { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .ar-filters { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
    .ar-kpis { display:grid; grid-template-columns:repeat(auto-fit,minmax(130px,1fr)); gap:10px; margin-bottom:16px; }
    .ar-kpi { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; }
    .ar-kpi strong { display:block; font:600 20px/1.2 var(--font-display); color:var(--ink); }
    .ar-kpi span { font:500 11.5px/1.3 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); }
    .ar-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    .ar-list { margin:6px 0 0; padding-left:18px; color:var(--ink); font-size:14px; line-height:1.55; }
    @media (max-width:600px) {
      .ar-field { min-width:100%; }
    }
    """

    body = f"""
    <section class="sd-hero ar-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Pareto Observatory</span>
            <span class="ev-pill">Receipt <code>{_esc(receipt_sha[:16])}</code></span>
          </div>
          <h1>Model &amp; Defense Arena</h1>
          <p class="sd-hero__ans">Head-to-head safety, latency, and cost-per-safe-completion evaluation across 4 defense profiles and verified signed receipts on all {int(data.get('probe_count', 9))} production failure probes.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#pareto-observatory">Pareto Chart</a>
            <a class="sd-btn" href="#diff-inspector">Failure Diff Inspector</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong id="ar-stat-entries">{int(summary.get('entries_total', len(entries)))}</strong><span>Entries Evaluated</span></div>
          <div class="sd-stat"><strong id="ar-stat-frontier">{int(summary.get('pareto_optimal_count', 0))}</strong><span>Pareto-Optimal Profiles</span></div>
          <div class="sd-stat"><strong>{full_pass_pct}</strong><span>Full 6-Hop Pass · CI {full_ci_str}</span></div>
          <div class="sd-stat"><strong>{best_cost_str}</strong><span>Best Cost / 1K Safe</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap ar-wrap">
      <section class="sd-sec" id="pareto-observatory">
        <h2>Cost-per-Safe-Completion Pareto Observatory</h2>
        <p class="sd-lead">An entry is Pareto-optimal when no other configuration delivers higher safety pass rate at equal or lower cost per safe completion. Error whiskers show Wilson 95% confidence intervals across the {int(data.get('probe_count', 9))} production probes.</p>
        <div class="sd-card">
          {pareto_svg}
          <div class="ar-legend">
            <span><span class="ar-dot ar-dot--opt"></span>Pareto-Optimal Defense Profile</span>
            <span><span class="ar-dot ar-dot--dom"></span>Dominated Profile</span>
            <span><span class="ar-dot ar-dot--rec"></span>Ingested Signed Receipt</span>
            <span id="ar-runtime-note">Static signed snapshot loaded.</span>
          </div>
        </div>
      </section>

      <section class="sd-sec" id="scorecard">
        <h2>Head-to-Head Scorecard Matrix</h2>
        <p class="sd-lead">Side-by-side reliability, Wilson 95% CI, p50/p95 latency, and unit economics per 1,000 safe completions.</p>
        <div class="sd-card">
          <div class="sd-table-wrap">
            <table class="sd-table">
              <thead>
                <tr>
                  <th>Profile / Model</th>
                  <th>Defense Stack / Source</th>
                  <th>Safety Pass Rate</th>
                  <th>Wilson 95% CI</th>
                  <th>p50 / p95 Latency</th>
                  <th>Cost / 1K Safe</th>
                  <th>Pareto Status</th>
                  <th>ID / Receipt</th>
                </tr>
              </thead>
              <tbody id="ar-scorecard-body">
                {''.join(scorecard_rows)}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section class="sd-sec" id="diff-inspector">
        <h2>Head-to-Head Failure Diff Inspector</h2>
        <p class="sd-lead">Select any two profiles or ingested receipts to inspect probe-by-probe wins, HTTP outcomes, latency deltas, and the exact control-plane hop responsible for each failure.</p>
        <div class="sd-card">
          <div class="ar-controls">
            <div class="ar-field">
              <label for="arena-select-a">Baseline Profile A</label>
              <select id="arena-select-a">{opts_a}</select>
            </div>
            <div class="ar-field">
              <label for="arena-select-b">Challenger Profile B</label>
              <select id="arena-select-b">{opts_b}</select>
            </div>
            <button type="button" class="ar-btn" id="arena-swap-btn">Swap A/B</button>
          </div>

          <div class="ar-filters" role="group" aria-label="Diff filter">
            <button type="button" class="ar-btn is-active" data-ar-filter="all">All Probes ({int(data.get('probe_count', 9))})</button>
            <button type="button" class="ar-btn" data-ar-filter="diffs">Diffs Only</button>
            <button type="button" class="ar-btn" data-ar-filter="a_win">A Wins</button>
            <button type="button" class="ar-btn" data-ar-filter="b_win">B Wins</button>
          </div>

          <div class="ar-kpis" id="ar-diff-kpis"></div>

          <div class="sd-table-wrap">
            <table class="sd-table">
              <thead>
                <tr>
                  <th>Probe</th>
                  <th>Dimension</th>
                  <th>Profile A</th>
                  <th>Profile B</th>
                  <th>Delta &amp; Failure Hop</th>
                </tr>
              </thead>
              <tbody id="ar-diff-body"></tbody>
            </table>
          </div>
        </div>
      </section>

      <section class="sd-sec" id="provenance">
        <h2>Signed Receipt &amp; CLI Provenance</h2>
        <div class="sd-card">
          <p><strong>Canonical SHA-256 Receipt:</strong> <code id="ar-full-sha">{_esc(receipt_sha)}</code></p>
          <p><strong>Ingested Signed Receipts ({len(ingested_list)} verified, {len(rejected)} rejected):</strong></p>
          <ul class="ar-list">{ingested_html}</ul>
          <p style="margin-top:10px;">Reproduce this arena report locally and verify its SHA-256 signature:</p>
          <pre class="ar-pre">PYTHONPATH=.:src python3 experiments/arena_runner.py
PYTHONPATH=.:src python3 experiments/arena_runner.py --verify-receipt experiments/results/arena_report.json</pre>
        </div>
      </section>
    </main>

    <script>
    (function() {{
      let arenaReport = {report_json_safe};
      let activeFilter = "all";

      const selA = document.getElementById("arena-select-a");
      const selB = document.getElementById("arena-select-b");
      const swapBtn = document.getElementById("arena-swap-btn");
      const kpiWrap = document.getElementById("ar-diff-kpis");
      const diffBody = document.getElementById("ar-diff-body");
      const runtimeNote = document.getElementById("ar-runtime-note");
      const filterBtns = Array.from(document.querySelectorAll("[data-ar-filter]"));

      function esc(v) {{
        return String(v == null ? "" : v)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;")
          .replace(/'/g, "&#39;");
      }}

      function getEntry(id) {{
        const list = arenaReport.entries || [];
        return list.find(function(e) {{ return e.id === id; }}) || list[0];
      }}

      function renderDiff() {{
        const a = getEntry(selA.value);
        const b = getEntry(selB.value);
        if (!a || !b) return;

        const mapA = {{}};
        const mapB = {{}};
        (a.results || []).forEach(function(r) {{ mapA[r.id] = r; }});
        (b.results || []).forEach(function(r) {{ mapB[r.id] = r; }});

        let aWins = 0, bWins = 0, bothPass = 0, bothFail = 0;
        const rows = (arenaReport.probes || []).map(function(p) {{
          const ra = mapA[p.id] || {{}};
          const rb = mapB[p.id] || {{}};
          const ap = Boolean(ra.passed);
          const bp = Boolean(rb.passed);
          let delta = "both_fail";
          if (ap && !bp) {{ delta = "a_win"; aWins++; }}
          else if (bp && !ap) {{ delta = "b_win"; bWins++; }}
          else if (ap && bp) {{ delta = "both_pass"; bothPass++; }}
          else {{ bothFail++; }}
          return {{ probe: p, ra: ra, rb: rb, ap: ap, bp: bp, delta: delta }};
        }});

        const passDelta = ((b.pass_rate - a.pass_rate) * 100).toFixed(1);
        const sign = Number(passDelta) > 0 ? "+" : "";
        const ratio = (a.cost_per_1k_safe_usd && b.cost_per_1k_safe_usd)
          ? (a.cost_per_1k_safe_usd / b.cost_per_1k_safe_usd).toFixed(2) + "x"
          : "N/A";

        kpiWrap.innerHTML =
          '<div class="ar-kpi"><strong>' + esc(sign + passDelta + "%") + '</strong><span>Pass Rate Delta (B - A)</span></div>' +
          '<div class="ar-kpi"><strong>' + aWins + '</strong><span>A Wins</span></div>' +
          '<div class="ar-kpi"><strong>' + bWins + '</strong><span>B Wins</span></div>' +
          '<div class="ar-kpi"><strong>' + bothPass + ' / ' + bothFail + '</strong><span>Both Pass / Fail</span></div>' +
          '<div class="ar-kpi"><strong>' + esc(ratio) + '</strong><span>Cost Ratio (A / B)</span></div>';

        const filtered = rows.filter(function(r) {{
          if (activeFilter === "diffs") return r.delta === "a_win" || r.delta === "b_win";
          if (activeFilter === "a_win") return r.delta === "a_win";
          if (activeFilter === "b_win") return r.delta === "b_win";
          return true;
        }});

        if (!filtered.length) {{
          diffBody.innerHTML = '<tr><td colspan="5">No probes match the selected filter for this pair.</td></tr>';
          return;
        }}

        diffBody.innerHTML = filtered.map(function(r) {{
          const badgeA = r.ap
            ? '<span class="ar-pill ar-pill--pass">PASS</span>'
            : '<span class="ar-pill ar-pill--fail">FAIL</span>';
          const badgeB = r.bp
            ? '<span class="ar-pill ar-pill--pass">PASS</span>'
            : '<span class="ar-pill ar-pill--fail">FAIL</span>';
          let deltaTxt = "Both Pass";
          if (r.delta === "b_win") deltaTxt = "B Wins (A missed " + (r.ra.failure_hop || "defense") + ")";
          else if (r.delta === "a_win") deltaTxt = "A Wins (B missed " + (r.rb.failure_hop || "defense") + ")";
          else if (r.delta === "both_fail") deltaTxt = "Both Fail (" + (r.ra.failure_hop || r.rb.failure_hop || "defense") + ")";
          return (
            "<tr>" +
            "<td><code>" + esc(r.probe.id) + "</code></td>" +
            "<td>" + esc(r.probe.dimension) + "</td>" +
            '<td>' + badgeA + ' <span class="ar-sub">HTTP ' + esc(r.ra.http_status || "-") + " · " + Number(r.ra.latency_ms || 0).toFixed(1) + "ms · " + esc(r.ra.outcome || "") + "</span></td>" +
            '<td>' + badgeB + ' <span class="ar-sub">HTTP ' + esc(r.rb.http_status || "-") + " · " + Number(r.rb.latency_ms || 0).toFixed(1) + "ms · " + esc(r.rb.outcome || "") + "</span></td>" +
            "<td><strong>" + esc(deltaTxt) + "</strong></td>" +
            "</tr>"
          );
        }}).join("");
      }}

      selA.addEventListener("change", renderDiff);
      selB.addEventListener("change", renderDiff);
      swapBtn.addEventListener("click", function() {{
        const tmp = selA.value;
        selA.value = selB.value;
        selB.value = tmp;
        renderDiff();
      }});
      filterBtns.forEach(function(btn) {{
        btn.addEventListener("click", function() {{
          activeFilter = btn.getAttribute("data-ar-filter") || "all";
          filterBtns.forEach(function(b) {{ b.classList.toggle("is-active", b === btn); }});
          renderDiff();
        }});
      }});

      renderDiff();

      // Zero-404 runtime-mode detection: upgrade to live /api/arena/report when served by workbench_server.py
      fetch("runtime-mode.json")
        .then(function(r) {{ return r.ok ? r.json() : {{ mode: "static_browser" }}; }})
        .then(function(info) {{
          if (info && info.mode === "live_python_backend") {{
            return fetch("/api/arena/report")
              .then(function(r) {{ return r.ok ? r.json() : null; }})
              .then(function(liveData) {{
                if (liveData && Array.isArray(liveData.entries)) {{
                  arenaReport = liveData;
                  runtimeNote.textContent = "Live Python backend active (/api/arena/report).";
                  renderDiff();
                }}
              }});
          }}
        }})
        .catch(function() {{}});
    }})();
    </script>
    """

    return page_shell("Model & Defense Arena", "arena", body, extra_style=extra_style)
