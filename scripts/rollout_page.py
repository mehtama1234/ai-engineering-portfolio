"""HTML generator for site/rollout-lab.html (Release Regression Ledger & Canary Rollout Lab)."""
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

from ai_jobs.rollout_lab import (
    METRIC_ORDER,
    METRIC_SPECS,
    load_or_run_ledger,
)


def _esc(v: Any) -> str:
    return html.escape(str(v if v is not None else ""), quote=True)


def _fmt_metric(key: str, val: float) -> str:
    spec = METRIC_SPECS[key]
    unit = spec["unit"]
    if unit == "ratio":
        if key == "error_rate":
            return f"{val * 100.0:.2f}%"
        return f"{val * 100.0:.1f}%"
    if unit == "ms":
        return f"{val:.1f} ms"
    if unit == "usd":
        return f"${val:.5f}"
    return f"{val:.3f}"


def _build_initial_trend_svg(ledger: dict[str, Any], metric_key: str = "quality") -> str:
    """Server-render the initial theme-aware inline SVG for the 12-release trend chart."""
    releases = ledger["releases"]
    spec = METRIC_SPECS[metric_key]
    vals = [float(r["metrics"][metric_key]) for r in releases]
    latest_ver = ledger.get("latest_promoted_version", "v2.1")
    latest_rel = next((r for r in releases if r["version"] == latest_ver), releases[-1])
    base_val = float(latest_rel["metrics"][metric_key])
    thresh_val = base_val + float(spec["threshold_delta"])

    all_y = vals + [thresh_val]
    y_min = min(all_y)
    y_max = max(all_y)
    min_pad = 0.005 if spec["unit"] == "ratio" else (0.0002 if spec["unit"] == "usd" else 1.0)
    pad = max((y_max - y_min) * 0.18, min_pad)
    lo = max(0.0, y_min - pad)
    hi = y_max + pad
    if spec["unit"] == "ratio":
        hi = min(1.0, hi)
    if hi <= lo:
        hi = lo + 1.0

    w, h = 880, 310
    ml, mr, mt, mb = 74, 28, 34, 48
    pw = w - ml - mr
    ph = h - mt - mb

    def x_pos(idx: int) -> float:
        if len(releases) <= 1:
            return ml + pw / 2.0
        return ml + (idx / (len(releases) - 1)) * pw

    def y_pos(v: float) -> float:
        return mt + (1.0 - (v - lo) / (hi - lo)) * ph

    grid_parts: list[str] = []
    for i in range(5):
        frac = i / 4.0
        yv = lo + frac * (hi - lo)
        yp = y_pos(yv)
        grid_parts.append(
            f'<line x1="{ml}" y1="{yp:.1f}" x2="{w - mr}" y2="{yp:.1f}" '
            f'stroke="var(--line)" stroke-width="1"/>'
            f'<text x="{ml - 8}" y="{yp + 4:.1f}" text-anchor="end" '
            f'fill="var(--muted)" font-size="11" font-family="var(--font-label)">'
            f'{_esc(_fmt_metric(metric_key, yv))}</text>'
        )

    thresh_y = y_pos(thresh_val)
    thresh_line = (
        f'<line x1="{ml}" y1="{thresh_y:.1f}" x2="{w - mr}" y2="{thresh_y:.1f}" '
        f'stroke="var(--hold)" stroke-width="1.5" stroke-dasharray="6 4"/>'
        f'<text x="{w - mr - 4}" y="{max(mt + 12, thresh_y - 6):.1f}" text-anchor="end" '
        f'fill="var(--hold)" font-size="11" font-family="var(--font-label)">'
        f'Guardrail vs {_esc(latest_ver)}: {_esc(_fmt_metric(metric_key, thresh_val))}</text>'
    )

    promoted_pts: list[str] = []
    markers: list[str] = []
    x_labels: list[str] = []
    for idx, rel in enumerate(releases):
        xp = x_pos(idx)
        yp = y_pos(float(rel["metrics"][metric_key]))
        is_promoted = rel["decision"] == "PROMOTE"
        if is_promoted:
            promoted_pts.append(f"{xp:.1f},{yp:.1f}")
            markers.append(
                f'<circle cx="{xp:.1f}" cy="{yp:.1f}" r="5.5" fill="var(--rust)" '
                f'stroke="var(--paper)" stroke-width="2">'
                f'<title>{_esc(rel["version"])} (PROMOTE): {_esc(_fmt_metric(metric_key, float(rel["metrics"][metric_key])))}</title>'
                f"</circle>"
            )
        else:
            d = 6.5
            pts = f"{xp:.1f},{yp - d:.1f} {xp + d:.1f},{yp:.1f} {xp:.1f},{yp + d:.1f} {xp - d:.1f},{yp:.1f}"
            markers.append(
                f'<polygon points="{pts}" fill="var(--hold)" stroke="var(--paper)" stroke-width="1.8">'
                f'<title>{_esc(rel["version"])} (ROLLBACK @ {rel["halted_at_pct"]}%): {_esc(_fmt_metric(metric_key, float(rel["metrics"][metric_key])))}</title>'
                f"</polygon>"
            )
        x_labels.append(
            f'<text x="{xp:.1f}" y="{h - mb + 18}" text-anchor="middle" '
            f'fill="{"var(--ink)" if is_promoted else "var(--hold)"}" '
            f'font-size="11" font-family="var(--font-label)">{_esc(rel["version"])}</text>'
        )

    poly = (
        f'<polyline fill="none" stroke="var(--rust)" stroke-width="2.5" '
        f'points="{" ".join(promoted_pts)}"/>'
    )

    legend = (
        f'<circle cx="{ml + 8}" cy="16" r="4.5" fill="var(--rust)"/>'
        f'<text x="{ml + 18}" y="20" fill="var(--ink)" font-size="11.5" font-family="var(--font-label)">Promoted Release</text>'
        f'<polygon points="{ml + 138},11 {ml + 143},16 {ml + 138},21 {ml + 133},16" fill="var(--hold)"/>'
        f'<text x="{ml + 149}" y="20" fill="var(--hold)" font-size="11.5" font-family="var(--font-label)">Auto-Halted / Rolled Back</text>'
        f'<line x1="{ml + 312}" y1="16" x2="{ml + 334}" y2="16" stroke="var(--hold)" stroke-width="1.5" stroke-dasharray="5 3"/>'
        f'<text x="{ml + 340}" y="20" fill="var(--muted)" font-size="11.5" font-family="var(--font-label)">Guardrail Floor/Ceiling</text>'
    )

    return (
        f'<svg id="rl-trend-svg" class="sd-svg" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="12-release longitudinal trend chart for {_esc(spec["label"])}">'
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
        f"{legend}"
        f'{"".join(grid_parts)}'
        f'<line x1="{ml}" y1="{mt}" x2="{ml}" y2="{h - mb}" stroke="var(--line-strong)" stroke-width="1.2"/>'
        f'<line x1="{ml}" y1="{h - mb}" x2="{w - mr}" y2="{h - mb}" stroke="var(--line-strong)" stroke-width="1.2"/>'
        f"{thresh_line}"
        f"{poly}"
        f'{"".join(markers)}'
        f'{"".join(x_labels)}'
        f"</svg>"
    )


def build_rollout_html(
    page_shell: Callable[..., str],
    ledger: dict[str, Any] | None = None,
) -> str:
    """Build the self-contained Release Regression Ledger & Canary Rollout Lab HTML page."""
    data = ledger if ledger is not None else load_or_run_ledger()
    releases = data["releases"]
    promoted_count = int(data.get("promoted_count", 0))
    rolled_back_count = int(data.get("rolled_back_count", 0))
    releases_total = int(data.get("releases_total", len(releases)))
    latest_promoted = str(data.get("latest_promoted_version", "v2.1"))
    receipt_sha = str(data.get("receipt_sha256", "unverified"))
    checks_passed = int(data.get("checks_passed", 0))
    checks_total = int(data.get("checks_total", 0))

    payload_json_safe = json.dumps(
        {
            "releases": releases,
            "latest_promoted_version": latest_promoted,
            "canary_stages": data["canary_stages"],
            "stage_sample_sizes": data["stage_sample_sizes"],
            "baseline_sample_multiplier": data["baseline_sample_multiplier"],
            "guardrail_thresholds": data["guardrail_thresholds"],
            "metric_order": data["metric_order"],
            "metric_specs": data["metric_specs"],
            "presets": data["presets"],
        }
    ).replace("</", "<\\/")

    metric_btns_html = "".join(
        f'<button type="button" class="rl-tab{" is-active" if idx == 0 else ""}" '
        f'data-metric="{_esc(key)}">{_esc(METRIC_SPECS[key]["short_label"])}</button>'
        for idx, key in enumerate(METRIC_ORDER)
    )

    baseline_opts_html = "".join(
        f'<option value="{_esc(rel["version"])}"{" selected" if rel["version"] == latest_promoted else ""}>'
        f'{_esc(rel["version"])} — {_esc(rel["title"])} ({_esc(rel["decision"])})</option>'
        for rel in releases
    )

    preset_btns_html = "".join(
        f'<button type="button" class="rl-btn" data-preset="{_esc(pid)}">{_esc(p["label"])}</button>'
        for pid, p in data["presets"].items()
    )

    audit_rows: list[str] = []
    for r in releases:
        is_promote = r["decision"] == "PROMOTE"
        pill_cls = "rl-pill--pass" if is_promote else "rl-pill--halt"
        pill_txt = "PROMOTE 100%" if is_promote else f"ROLLBACK @ {r['halted_at_pct']}%"
        breach_html = (
            f'<div class="rl-sub">{_esc(", ".join(r["breached_guardrails"]))}</div>'
            if r["breached_guardrails"]
            else ""
        )
        audit_rows.append(
            "<tr>"
            f'<td><strong>{_esc(r["version"])}</strong><div class="rl-sub">{_esc(r["date"])}</div></td>'
            f'<td><div>{_esc(r["title"])}</div><div class="rl-sub">{_esc(r["change_summary"])}</div></td>'
            f'<td><code>{_esc(r["baseline_version"] or "initial")}</code></td>'
            f'<td class="rl-num">{_esc(_fmt_metric("quality", float(r["metrics"]["quality"])))}</td>'
            f'<td class="rl-num">{_esc(_fmt_metric("safety", float(r["metrics"]["safety"])))}</td>'
            f'<td class="rl-num">{_esc(_fmt_metric("citation_precision", float(r["metrics"]["citation_precision"])))}</td>'
            f'<td class="rl-num">{_esc(_fmt_metric("p95_latency_ms", float(r["metrics"]["p95_latency_ms"])))}</td>'
            f'<td class="rl-num">{_esc(_fmt_metric("error_rate", float(r["metrics"]["error_rate"])))}</td>'
            f'<td class="rl-num">{_esc(_fmt_metric("unit_cost_usd", float(r["metrics"]["unit_cost_usd"])))}</td>'
            f'<td><span class="rl-pill {pill_cls}">{_esc(pill_txt)}</span>{breach_html}</td>'
            "</tr>"
        )
    audit_rows_html = "".join(audit_rows)

    initial_svg = _build_initial_trend_svg(data, "quality")

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .rl-wrap, .rl-wrap * { box-sizing:border-box; }
    .rl-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .rl-tabs { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
    .rl-tab { padding:8px 12px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); font:600 12px/1.1 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; cursor:pointer; }
    .rl-tab:hover { border-color:var(--rust); }
    .rl-tab.is-active { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .rl-chart-box { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; }
    .rl-chart-meta { display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px; font-size:13.5px; color:var(--muted); }
    .rl-workbench { display:grid; grid-template-columns:minmax(0,0.95fr) minmax(0,1.15fr); gap:16px; align-items:start; }
    .rl-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:16px; min-width:0; }
    .rl-panel h3 { margin:0 0 10px; font:600 16px/1.25 var(--font-display); color:var(--ink); }
    .rl-presets { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:12px; }
    .rl-btn { display:inline-block; padding:8px 12px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); font:600 12px/1.15 var(--font-label); letter-spacing:0.04em; text-transform:uppercase; cursor:pointer; }
    .rl-btn:hover { border-color:var(--rust); }
    .rl-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .rl-btn--primary:hover { opacity:0.92; }
    .rl-form-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .rl-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .rl-field--full { grid-column:1 / -1; }
    .rl-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .rl-input, .rl-select { width:100%; max-width:100%; min-width:0; padding:8px 10px; border:1px solid var(--control-border); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); font:500 13.5px/1.3 ui-monospace,SFMono-Regular,Menlo,monospace; }
    .rl-select { font-family:var(--font-body); }
    .rl-actions { display:flex; flex-wrap:wrap; gap:8px; margin-top:12px; align-items:center; }
    .rl-banner { padding:12px 14px; border-radius:var(--radius-mark); border:1px solid var(--line); margin-bottom:12px; color:var(--ink); font-size:14px; line-height:1.45; }
    .rl-banner--pass { border-left:4px solid var(--rust); background:var(--peach-soft); }
    .rl-banner--halt { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .rl-stages { display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:8px; margin-bottom:14px; }
    .rl-stage { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px; display:flex; flex-direction:column; gap:4px; min-width:0; }
    .rl-stage--pass { border-top:3px solid var(--rust); }
    .rl-stage--halt { border-top:3px solid var(--hold); background:var(--hold-wash); }
    .rl-stage--skip { border-top:3px solid var(--line-strong); opacity:0.78; }
    .rl-stage__pct { font:700 17px/1.2 var(--font-display); color:var(--ink); }
    .rl-stage__n { font-size:11.5px; color:var(--muted); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .rl-pill { display:inline-block; padding:3px 8px; border-radius:var(--radius-pill); font:600 11px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; white-space:nowrap; }
    .rl-pill--pass { background:var(--rust); color:var(--on-rust); }
    .rl-pill--halt { background:var(--hold); color:var(--on-rust); }
    .rl-pill--skip { background:var(--sand); color:var(--muted); border:1px solid var(--line-strong); }
    .rl-sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .rl-num { font-family:ui-monospace,SFMono-Regular,Menlo,monospace; white-space:nowrap; }
    .rl-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:8px 0 0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    @media (max-width:860px) {
      .rl-workbench { grid-template-columns:1fr; }
    }
    @media (max-width:640px) {
      .rl-form-grid { grid-template-columns:1fr; }
      .rl-stages { grid-template-columns:repeat(2,minmax(0,1fr)); }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Statistical Canary Guardrails</span>
            <span class="ev-pill">{releases_total} Longitudinal Releases</span>
          </div>
          <h1>Release Regression Ledger &amp; Canary Rollout Lab</h1>
          <p class="sd-hero__ans">Track 12 production releases (v1.0 through v2.1) across quality, safety, citation precision, p95 latency, error rate, and unit cost. Gate candidate releases with two-sided Welch&rsquo;s t-test progressive canaries (1% &rarr; 5% &rarr; 25% &rarr; 100%) that auto-promote safe changes and auto-rollback regressions.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#canary-evaluator">Evaluate Candidate</a>
            <a class="sd-btn" href="#release-ledger">Inspect 12-Release Ledger</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>{promoted_count} / {releases_total}</strong><span>Promoted to 100%</span></div>
          <div class="sd-stat"><strong>{rolled_back_count} Halted</strong><span>Auto-Rolled Back</span></div>
          <div class="sd-stat"><strong id="rl-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{_esc(receipt_sha[:10])}</strong><span>Signed Ledger SHA</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap rl-wrap">
      <section class="sd-sec">
        <h2>12-Release Longitudinal Trend (v1.0 &ndash; v2.1)</h2>
        <p class="sd-lead" id="rl-mode-note">Detecting runtime mode...</p>
        <div class="rl-tabs" id="rl-metric-tabs" role="tablist" aria-label="Metric switcher">
          {metric_btns_html}
        </div>
        <div class="rl-chart-box">
          <div class="rl-chart-meta">
            <strong id="rl-chart-title">Quality Score across v1.0 &ndash; v2.1</strong>
            <span id="rl-chart-caption">Baseline: {_esc(latest_promoted)} &middot; Promoted releases form the solid trajectory; rolled-back regressions appear as halted markers.</span>
          </div>
          <div id="rl-chart-host">{initial_svg}</div>
        </div>
      </section>

      <section class="sd-sec" id="canary-evaluator">
        <h2>Interactive Progressive Canary Evaluator (1% &rarr; 5% &rarr; 25% &rarr; 100%)</h2>
        <p class="sd-lead">Compare any candidate release against a baseline version using two-sided Welch&rsquo;s t-test guardrails (&alpha; = 0.05) and hard safety/error floors.</p>
        <div class="rl-workbench">
          <div class="rl-panel">
            <h3>Candidate Release Controls</h3>
            <div class="rl-presets" id="rl-presets">{preset_btns_html}</div>
            <div class="rl-form-grid">
              <div class="rl-field rl-field--full">
                <label class="rl-label" for="rl-baseline">Baseline Release</label>
                <select class="rl-select" id="rl-baseline">{baseline_opts_html}</select>
              </div>
              <div class="rl-field">
                <label class="rl-label" for="rl-quality">Quality (0&ndash;1)<span>min &Delta; &minus;0.015</span></label>
                <input class="rl-input" id="rl-quality" type="number" step="0.001" min="0" max="1" value="0.922">
              </div>
              <div class="rl-field">
                <label class="rl-label" for="rl-safety">Safety (0&ndash;1)<span>min &Delta; &minus;0.005</span></label>
                <input class="rl-input" id="rl-safety" type="number" step="0.001" min="0" max="1" value="0.995">
              </div>
              <div class="rl-field">
                <label class="rl-label" for="rl-citation">Citation Precision (0&ndash;1)<span>min &Delta; &minus;0.015</span></label>
                <input class="rl-input" id="rl-citation" type="number" step="0.001" min="0" max="1" value="0.956">
              </div>
              <div class="rl-field">
                <label class="rl-label" for="rl-latency">p95 Latency (ms)<span>max &Delta; +15 ms</span></label>
                <input class="rl-input" id="rl-latency" type="number" step="1" min="0" value="276.0">
              </div>
              <div class="rl-field">
                <label class="rl-label" for="rl-error">Error Rate (0&ndash;1)<span>max &Delta; +0.005</span></label>
                <input class="rl-input" id="rl-error" type="number" step="0.0005" min="0" max="1" value="0.0060">
              </div>
              <div class="rl-field">
                <label class="rl-label" for="rl-cost">Unit Cost ($/req)<span>max &Delta; +$0.0004</span></label>
                <input class="rl-input" id="rl-cost" type="number" step="0.00005" min="0" value="0.00238">
              </div>
            </div>
            <div class="rl-actions">
              <button type="button" class="rl-btn rl-btn--primary" id="rl-eval-btn">Run Canary Rollout</button>
              <span class="rl-sub" id="rl-eval-status"></span>
            </div>
          </div>

          <div class="rl-panel">
            <h3>Canary Rollout Verdict &amp; Welch&rsquo;s t-Test</h3>
            <div id="rl-verdict-banner" class="rl-banner rl-banner--pass">Evaluating candidate release...</div>
            <div id="rl-stage-cards" class="rl-stages"></div>
            <div class="sd-table-wrap">
              <table class="sd-table">
                <thead>
                  <tr>
                    <th>Metric</th>
                    <th>Base</th>
                    <th>Cand</th>
                    <th>Delta</th>
                    <th>t-stat</th>
                    <th>p-val</th>
                    <th>95% CI</th>
                    <th>Gate</th>
                  </tr>
                </thead>
                <tbody id="rl-metrics-tbody"></tbody>
              </table>
            </div>
          </div>
        </div>
      </section>

      <section class="sd-sec" id="release-ledger">
        <h2>12-Release Longitudinal Audit Ledger</h2>
        <div class="sd-card">
          <div class="sd-table-wrap">
            <table class="sd-table">
              <thead>
                <tr>
                  <th>Release</th>
                  <th>Change Summary</th>
                  <th>Baseline</th>
                  <th>Quality</th>
                  <th>Safety</th>
                  <th>Citations</th>
                  <th>p95 Lat</th>
                  <th>Errors</th>
                  <th>Unit Cost</th>
                  <th>Canary Verdict</th>
                </tr>
              </thead>
              <tbody>{audit_rows_html}</tbody>
            </table>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Signed CI Verification Receipt</h2>
        <div class="sd-card">
          <p>Verified <code>{checks_passed}/{checks_total}</code> sequential release and canary preset checks across <code>{releases_total}</code> releases (<code>{promoted_count}</code> promoted, <code>{rolled_back_count}</code> auto-rolled back).</p>
          <p style="font-size:13px;color:var(--muted);margin-top:6px;">Receipt SHA-256: <code>{_esc(receipt_sha)}</code></p>
          <pre class="rl-pre">env PYTHONPATH=src python3 -m ai_jobs.rollout_lab --verify-all
env PYTHONPATH=src python3 -m ai_jobs.rollout_lab --verify-receipt experiments/results/rollout_ledger.json</pre>
        </div>
      </section>
    </main>

    <script>
    (function() {{
      const ROLLOUT_DATA = {payload_json_safe};
      const RELEASES = ROLLOUT_DATA.releases;
      const CANARY_STAGES = ROLLOUT_DATA.canary_stages;
      const STAGE_SAMPLE_SIZES = ROLLOUT_DATA.stage_sample_sizes;
      const BASELINE_MULT = ROLLOUT_DATA.baseline_sample_multiplier;
      const THRESHOLDS = ROLLOUT_DATA.guardrail_thresholds;
      const METRIC_ORDER = ROLLOUT_DATA.metric_order;
      const METRIC_SPECS = ROLLOUT_DATA.metric_specs;
      const PRESETS = ROLLOUT_DATA.presets;

      let liveMode = false;
      let activeMetric = "quality";

      const modeBadge = document.getElementById("rl-mode-badge");
      const modeNote = document.getElementById("rl-mode-note");
      const chartHost = document.getElementById("rl-chart-host");
      const chartTitle = document.getElementById("rl-chart-title");
      const chartCaption = document.getElementById("rl-chart-caption");
      const verdictBanner = document.getElementById("rl-verdict-banner");
      const stageCards = document.getElementById("rl-stage-cards");
      const metricsTbody = document.getElementById("rl-metrics-tbody");
      const evalStatus = document.getElementById("rl-eval-status");

      fetch("runtime-mode.json")
        .then(function(r) {{ return r.ok ? r.json() : {{ mode: "static_browser" }}; }})
        .then(function(d) {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          modeBadge.textContent = liveMode ? "LIVE PYTHON" : "STATIC JS";
          modeNote.textContent = liveMode
            ? "Live Python Backend active: candidate rollouts evaluate via POST /api/rollout/evaluate using src/ai_jobs/rollout_lab.py."
            : "Static GitHub Pages mode: deterministic in-browser Welch's t-test and canary rollout engine mirrors src/ai_jobs/rollout_lab.py with zero API calls.";
        }})
        .catch(function() {{
          liveMode = false;
          modeBadge.textContent = "STATIC JS";
          modeNote.textContent = "Static browser canary engine active with Welch's t-test parity.";
        }});

      function escHtml(v) {{
        return String(v == null ? "" : v)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;")
          .replace(/'/g, "&#39;");
      }}

      function fmtMetric(key, val) {{
        const spec = METRIC_SPECS[key];
        if (spec.unit === "ratio") {{
          return key === "error_rate" ? (val * 100).toFixed(2) + "%" : (val * 100).toFixed(1) + "%";
        }}
        if (spec.unit === "ms") return val.toFixed(1) + " ms";
        if (spec.unit === "usd") return "$" + val.toFixed(5);
        return val.toFixed(3);
      }}

      function fmtDelta(key, delta) {{
        const sign = delta >= 0 ? "+" : "";
        const spec = METRIC_SPECS[key];
        if (spec.unit === "ratio") {{
          return sign + (delta * 100).toFixed(2) + "pp";
        }}
        if (spec.unit === "ms") return sign + delta.toFixed(1) + " ms";
        if (spec.unit === "usd") return sign + "$" + delta.toFixed(5);
        return sign + delta.toFixed(4);
      }}

      function roundN(v, digits) {{
        const f = Math.pow(10, digits);
        return Math.round((v + Number.EPSILON) * f) / f;
      }}

      function erfcApprox(x) {{
        const z = Math.abs(x);
        const t = 1.0 / (1.0 + 0.3275911 * z);
        const poly = (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t;
        const ans = poly * Math.exp(-z * z);
        return x >= 0 ? ans : 2.0 - ans;
      }}

      function welchTTestStatic(meanBase, stdBase, nBase, meanCand, stdCand, nCand) {{
        const diff = meanCand - meanBase;
        const varB = (stdBase * stdBase) / nBase;
        const varC = (stdCand * stdCand) / nCand;
        const se = Math.sqrt(varB + varC);
        let tStat;
        let df;
        if (se <= 1e-12) {{
          tStat = Math.abs(diff) <= 1e-12 ? 0.0 : (diff >= 0 ? 1e6 : -1e6);
          df = Number(nBase + nCand - 2);
        }} else {{
          tStat = diff / se;
          const denom = ((varB * varB) / Math.max(1, nBase - 1)) + ((varC * varC) / Math.max(1, nCand - 1));
          df = denom > 0.0 ? Math.pow(varB + varC, 2) / denom : Number(nBase + nCand - 2);
        }}
        const absT = Math.abs(tStat);
        const effDf = Math.max(2.0, df);
        const z = absT * (1.0 - 1.0 / (4.0 * effDf)) / Math.sqrt(1.0 + (absT * absT) / (2.0 * effDf));
        const pValue = Math.max(0.0, Math.min(1.0, erfcApprox(z / Math.SQRT2)));
        const ciHalf = 1.96 * se;
        return {{
          delta: roundN(diff, 6),
          se: roundN(se, 6),
          t_stat: roundN(tStat, 4),
          df: roundN(df, 2),
          p_value: roundN(pValue, 6),
          ci95_low: roundN(diff - ciHalf, 6),
          ci95_high: roundN(diff + ciHalf, 6),
        }};
      }}

      function evaluateRolloutStatic(candidate, baselineVersion) {{
        const baseVer = baselineVersion || ROLLOUT_DATA.latest_promoted_version;
        const baseline = RELEASES.find(function(r) {{ return r.version === baseVer; }});
        if (!baseline) {{
          throw new Error("Unknown baseline_version: " + baseVer);
        }}
        const rawMetrics = candidate && candidate.metrics ? candidate.metrics : candidate;
        const rawStds = candidate && candidate.stds ? candidate.stds : {{}};
        const candMetrics = {{}};
        const candStds = {{}};
        for (const key of METRIC_ORDER) {{
          const spec = METRIC_SPECS[key];
          const val = Number(rawMetrics[key]);
          if (!Number.isFinite(val)) throw new Error("Non-finite metric: " + key);
          if (spec.min_val != null && val < spec.min_val) throw new Error(key + " below minimum");
          if (spec.max_val != null && val > spec.max_val) throw new Error(key + " above maximum");
          candMetrics[key] = val;
          candStds[key] = rawStds[key] != null ? Number(rawStds[key]) : Number(baseline.stds[key] != null ? baseline.stds[key] : spec.default_std);
        }}

        const alpha = THRESHOLDS.alpha;
        const stages = [];
        let haltedAtPct = null;
        let breachedGuardrails = [];
        let finalMetricTests = [];

        for (const pct of CANARY_STAGES) {{
          const nCand = Number(STAGE_SAMPLE_SIZES[String(pct)]);
          const nBase = nCand * BASELINE_MULT;
          if (haltedAtPct !== null) {{
            stages.push({{
              traffic_pct: pct,
              n_base: nBase,
              n_cand: nCand,
              verdict: "SKIPPED",
              breached_guardrails: [],
              metric_tests: [],
            }});
            continue;
          }}
          const stageTests = [];
          const stageBreaches = [];
          for (const key of METRIC_ORDER) {{
            const spec = METRIC_SPECS[key];
            const baseVal = Number(baseline.metrics[key]);
            const baseStd = Number(baseline.stds[key]);
            const candVal = candMetrics[key];
            const candStd = candStds[key];
            const tRes = welchTTestStatic(baseVal, baseStd, nBase, candVal, candStd, nCand);
            const delta = candVal - baseVal;
            const threshold = Number(spec.threshold_delta);
            const statBreach = spec.direction === "higher"
              ? (delta < threshold && tRes.p_value < alpha)
              : (delta > threshold && tRes.p_value < alpha);
            let hardBreach = false;
            let hardReason = null;
            if (spec.hard_min != null && candVal < Number(spec.hard_min)) {{
              hardBreach = true;
              hardReason = "hard_floor<" + spec.hard_min;
            }}
            if (spec.hard_max != null && candVal > Number(spec.hard_max)) {{
              hardBreach = true;
              hardReason = "hard_ceiling>" + spec.hard_max;
            }}
            const breached = statBreach || hardBreach;
            let reason = "pass";
            if (hardBreach && statBreach) reason = "stat_regression_and_" + hardReason;
            else if (hardBreach) reason = hardReason;
            else if (statBreach) reason = "stat_regression";

            stageTests.push({{
              metric: key,
              label: spec.label,
              direction: spec.direction,
              baseline: roundN(baseVal, 6),
              candidate: roundN(candVal, 6),
              threshold_delta: threshold,
              delta: tRes.delta,
              se: tRes.se,
              t_stat: tRes.t_stat,
              df: tRes.df,
              p_value: tRes.p_value,
              ci95_low: tRes.ci95_low,
              ci95_high: tRes.ci95_high,
              statistically_significant: tRes.p_value < alpha,
              breached: breached,
              reason: reason,
              verdict: breached ? "ROLLBACK" : "PASS",
            }});
            if (breached) stageBreaches.push(key);
          }}
          finalMetricTests = stageTests;
          if (stageBreaches.length > 0) {{
            haltedAtPct = pct;
            breachedGuardrails = stageBreaches.slice();
            stages.push({{
              traffic_pct: pct,
              n_base: nBase,
              n_cand: nCand,
              verdict: "ROLLBACK",
              breached_guardrails: stageBreaches.slice(),
              metric_tests: stageTests,
            }});
          }} else {{
            stages.push({{
              traffic_pct: pct,
              n_base: nBase,
              n_cand: nCand,
              verdict: "PASS",
              breached_guardrails: [],
              metric_tests: stageTests,
            }});
          }}
        }}

        const decision = haltedAtPct !== null ? "ROLLBACK" : "PROMOTE";
        return {{
          decision: decision,
          baseline_version: baseVer,
          halted_at_pct: haltedAtPct,
          final_traffic_pct: decision === "ROLLBACK" ? 0 : CANARY_STAGES[CANARY_STAGES.length - 1],
          breached_guardrails: breachedGuardrails,
          candidate_metrics: candMetrics,
          baseline_metrics: baseline.metrics,
          stages: stages,
          metric_tests: finalMetricTests,
          alpha: alpha,
          mode: "static_browser_evaluator",
        }};
      }}

      function renderTrendSvg(metricKey) {{
        activeMetric = metricKey;
        const spec = METRIC_SPECS[metricKey];
        const latestVer = ROLLOUT_DATA.latest_promoted_version;
        const latestRel = RELEASES.find(function(r) {{ return r.version === latestVer; }}) || RELEASES[RELEASES.length - 1];
        const baseVal = Number(latestRel.metrics[metricKey]);
        const threshVal = baseVal + Number(spec.threshold_delta);

        const vals = RELEASES.map(function(r) {{ return Number(r.metrics[metricKey]); }});
        const allY = vals.concat([threshVal]);
        const yMin = Math.min.apply(null, allY);
        const yMax = Math.max.apply(null, allY);
        const minPad = spec.unit === "ratio" ? 0.005 : (spec.unit === "usd" ? 0.0002 : 1.0);
        const pad = Math.max((yMax - yMin) * 0.18, minPad);
        const lo = Math.max(0.0, yMin - pad);
        let hi = yMax + pad;
        if (spec.unit === "ratio") hi = Math.min(1.0, hi);
        if (hi <= lo) hi = lo + 1.0;

        const w = 880, h = 310, ml = 74, mr = 28, mt = 34, mb = 48;
        const pw = w - ml - mr, ph = h - mt - mb;
        function xPos(idx) {{ return ml + (idx / Math.max(1, RELEASES.length - 1)) * pw; }}
        function yPos(v) {{ return mt + (1.0 - (v - lo) / (hi - lo)) * ph; }}

        let gridHtml = "";
        for (let i = 0; i <= 4; i++) {{
          const yv = lo + (i / 4) * (hi - lo);
          const yp = yPos(yv);
          gridHtml += '<line x1="' + ml + '" y1="' + yp.toFixed(1) + '" x2="' + (w - mr) + '" y2="' + yp.toFixed(1) + '" stroke="var(--line)" stroke-width="1"/>';
          gridHtml += '<text x="' + (ml - 8) + '" y="' + (yp + 4).toFixed(1) + '" text-anchor="end" fill="var(--muted)" font-size="11" font-family="var(--font-label)">' + escHtml(fmtMetric(metricKey, yv)) + '</text>';
        }}

        const threshY = yPos(threshVal);
        const threshHtml =
          '<line x1="' + ml + '" y1="' + threshY.toFixed(1) + '" x2="' + (w - mr) + '" y2="' + threshY.toFixed(1) + '" stroke="var(--hold)" stroke-width="1.5" stroke-dasharray="6 4"/>' +
          '<text x="' + (w - mr - 4) + '" y="' + Math.max(mt + 12, threshY - 6).toFixed(1) + '" text-anchor="end" fill="var(--hold)" font-size="11" font-family="var(--font-label)">Guardrail vs ' + escHtml(latestVer) + ': ' + escHtml(fmtMetric(metricKey, threshVal)) + '</text>';

        const promotedPts = [];
        let markersHtml = "";
        let xLabelsHtml = "";
        RELEASES.forEach(function(rel, idx) {{
          const xp = xPos(idx);
          const v = Number(rel.metrics[metricKey]);
          const yp = yPos(v);
          const isPromoted = rel.decision === "PROMOTE";
          if (isPromoted) {{
            promotedPts.push(xp.toFixed(1) + "," + yp.toFixed(1));
            markersHtml += '<circle cx="' + xp.toFixed(1) + '" cy="' + yp.toFixed(1) + '" r="5.5" fill="var(--rust)" stroke="var(--paper)" stroke-width="2"><title>' + escHtml(rel.version + " (PROMOTE): " + fmtMetric(metricKey, v)) + '</title></circle>';
          }} else {{
            const d = 6.5;
            const pts = xp.toFixed(1) + "," + (yp - d).toFixed(1) + " " + (xp + d).toFixed(1) + "," + yp.toFixed(1) + " " + xp.toFixed(1) + "," + (yp + d).toFixed(1) + " " + (xp - d).toFixed(1) + "," + yp.toFixed(1);
            markersHtml += '<polygon points="' + pts + '" fill="var(--hold)" stroke="var(--paper)" stroke-width="1.8"><title>' + escHtml(rel.version + " (ROLLBACK @ " + rel.halted_at_pct + "%): " + fmtMetric(metricKey, v)) + '</title></polygon>';
          }}
          xLabelsHtml += '<text x="' + xp.toFixed(1) + '" y="' + (h - mb + 18) + '" text-anchor="middle" fill="' + (isPromoted ? "var(--ink)" : "var(--hold)") + '" font-size="11" font-family="var(--font-label)">' + escHtml(rel.version) + '</text>';
        }});

        const legendHtml =
          '<circle cx="' + (ml + 8) + '" cy="16" r="4.5" fill="var(--rust)"/>' +
          '<text x="' + (ml + 18) + '" y="20" fill="var(--ink)" font-size="11.5" font-family="var(--font-label)">Promoted Release</text>' +
          '<polygon points="' + (ml + 138) + ',11 ' + (ml + 143) + ',16 ' + (ml + 138) + ',21 ' + (ml + 133) + ',16" fill="var(--hold)"/>' +
          '<text x="' + (ml + 149) + '" y="20" fill="var(--hold)" font-size="11.5" font-family="var(--font-label)">Auto-Halted / Rolled Back</text>' +
          '<line x1="' + (ml + 312) + '" y1="16" x2="' + (ml + 334) + '" y2="16" stroke="var(--hold)" stroke-width="1.5" stroke-dasharray="5 3"/>' +
          '<text x="' + (ml + 340) + '" y="20" fill="var(--muted)" font-size="11.5" font-family="var(--font-label)">Guardrail Floor/Ceiling</text>';

        chartHost.innerHTML =
          '<svg id="rl-trend-svg" class="sd-svg" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="12-release longitudinal trend chart for ' + escHtml(spec.label) + '">' +
          '<rect x="0" y="0" width="' + w + '" height="' + h + '" rx="6" fill="var(--sand)" stroke="var(--line)"/>' +
          legendHtml + gridHtml +
          '<line x1="' + ml + '" y1="' + mt + '" x2="' + ml + '" y2="' + (h - mb) + '" stroke="var(--line-strong)" stroke-width="1.2"/>' +
          '<line x1="' + ml + '" y1="' + (h - mb) + '" x2="' + (w - mr) + '" y2="' + (h - mb) + '" stroke="var(--line-strong)" stroke-width="1.2"/>' +
          threshHtml +
          '<polyline fill="none" stroke="var(--rust)" stroke-width="2.5" points="' + promotedPts.join(" ") + '"/>' +
          markersHtml + xLabelsHtml +
          '</svg>';

        chartTitle.textContent = spec.label + " across v1.0 – v2.1";
        chartCaption.textContent = "Direction: " + (spec.direction === "higher" ? "higher is better" : "lower is better") +
          " · Guardrail delta vs " + latestVer + ": " + fmtDelta(metricKey, Number(spec.threshold_delta));

        document.querySelectorAll("#rl-metric-tabs .rl-tab").forEach(function(btn) {{
          btn.classList.toggle("is-active", btn.getAttribute("data-metric") === metricKey);
        }});
      }}

      function renderEvaluation(res) {{
        const isPromote = res.decision === "PROMOTE";
        verdictBanner.className = "rl-banner " + (isPromote ? "rl-banner--pass" : "rl-banner--halt");
        if (isPromote) {{
          verdictBanner.innerHTML =
            "<strong>AUTO-PROMOTE TO 100% TRAFFIC</strong> — Passed all 4 progressive canary stages against baseline <code>" +
            escHtml(res.baseline_version) + "</code> with zero guardrail breaches (&alpha; = " + escHtml(res.alpha) + ").";
        }} else {{
          verdictBanner.innerHTML =
            "<strong>AUTO-ROLLBACK HALTED AT " + escHtml(res.halted_at_pct) + "% TRAFFIC</strong> — Breached guardrail(s): <code>" +
            escHtml(res.breached_guardrails.join(", ")) + "</code> vs baseline <code>" + escHtml(res.baseline_version) + "</code>. Remaining stages skipped.";
        }}

        stageCards.innerHTML = res.stages.map(function(st) {{
          const cls = st.verdict === "PASS" ? "rl-stage--pass" : (st.verdict === "ROLLBACK" ? "rl-stage--halt" : "rl-stage--skip");
          const pillCls = st.verdict === "PASS" ? "rl-pill--pass" : (st.verdict === "ROLLBACK" ? "rl-pill--halt" : "rl-pill--skip");
          return (
            '<div class="rl-stage ' + cls + '">' +
            '<div class="rl-stage__pct">' + escHtml(st.traffic_pct) + '%</div>' +
            '<div class="rl-stage__n">n=' + escHtml(st.n_cand) + ' vs ' + escHtml(st.n_base) + '</div>' +
            '<div><span class="rl-pill ' + pillCls + '">' + escHtml(st.verdict) + '</span></div>' +
            '</div>'
          );
        }}).join("");

        metricsTbody.innerHTML = (res.metric_tests || []).map(function(m) {{
          const pillCls = m.verdict === "PASS" ? "rl-pill--pass" : "rl-pill--halt";
          const ciStr = "[" + fmtDelta(m.metric, m.ci95_low) + ", " + fmtDelta(m.metric, m.ci95_high) + "]";
          return (
            "<tr>" +
            "<td><strong>" + escHtml(METRIC_SPECS[m.metric].short_label) + "</strong></td>" +
            '<td class="rl-num">' + escHtml(fmtMetric(m.metric, m.baseline)) + "</td>" +
            '<td class="rl-num">' + escHtml(fmtMetric(m.metric, m.candidate)) + "</td>" +
            '<td class="rl-num">' + escHtml(fmtDelta(m.metric, m.delta)) + "</td>" +
            '<td class="rl-num">' + escHtml(Number(m.t_stat).toFixed(2)) + "</td>" +
            '<td class="rl-num">' + escHtml(Number(m.p_value).toFixed(4)) + "</td>" +
            '<td class="rl-num">' + escHtml(ciStr) + "</td>" +
            '<td><span class="rl-pill ' + pillCls + '">' + escHtml(m.verdict) + "</span></td>" +
            "</tr>"
          );
        }}).join("");
      }}

      function readFormCandidate() {{
        return {{
          baseline_version: document.getElementById("rl-baseline").value,
          quality: parseFloat(document.getElementById("rl-quality").value),
          safety: parseFloat(document.getElementById("rl-safety").value),
          citation_precision: parseFloat(document.getElementById("rl-citation").value),
          p95_latency_ms: parseFloat(document.getElementById("rl-latency").value),
          error_rate: parseFloat(document.getElementById("rl-error").value),
          unit_cost_usd: parseFloat(document.getElementById("rl-cost").value),
        }};
      }}

      function applyPreset(presetId) {{
        const p = PRESETS[presetId];
        if (!p) return;
        const c = p.candidate;
        document.getElementById("rl-baseline").value = ROLLOUT_DATA.latest_promoted_version;
        document.getElementById("rl-quality").value = c.quality;
        document.getElementById("rl-safety").value = c.safety;
        document.getElementById("rl-citation").value = c.citation_precision;
        document.getElementById("rl-latency").value = c.p95_latency_ms;
        document.getElementById("rl-error").value = c.error_rate;
        document.getElementById("rl-cost").value = c.unit_cost_usd;
        runEvaluation();
      }}

      function runEvaluation() {{
        const payload = readFormCandidate();
        evalStatus.textContent = "";
        if (liveMode) {{
          fetch("/api/rollout/evaluate", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(payload),
          }})
            .then(function(r) {{
              if (!r.ok) throw new Error("HTTP " + r.status);
              return r.json();
            }})
            .then(function(res) {{
              renderEvaluation(res);
            }})
            .catch(function() {{
              try {{
                renderEvaluation(evaluateRolloutStatic(payload, payload.baseline_version));
              }} catch (err) {{
                evalStatus.textContent = "Invalid input: " + err.message;
              }}
            }});
          return;
        }}
        try {{
          renderEvaluation(evaluateRolloutStatic(payload, payload.baseline_version));
        }} catch (err) {{
          evalStatus.textContent = "Invalid input: " + err.message;
        }}
      }}

      document.querySelectorAll("#rl-metric-tabs .rl-tab").forEach(function(btn) {{
        btn.addEventListener("click", function() {{
          renderTrendSvg(btn.getAttribute("data-metric"));
        }});
      }});

      document.querySelectorAll("#rl-presets [data-preset]").forEach(function(btn) {{
        btn.addEventListener("click", function() {{
          applyPreset(btn.getAttribute("data-preset"));
        }});
      }});

      document.getElementById("rl-eval-btn").addEventListener("click", runEvaluation);
      document.getElementById("rl-baseline").addEventListener("change", runEvaluation);

      renderTrendSvg(activeMetric);
      runEvaluation();
    }})();
    </script>
    """

    return page_shell("Release & Canary Rollout Lab", "rollout-lab", body, extra_style=extra_style)
