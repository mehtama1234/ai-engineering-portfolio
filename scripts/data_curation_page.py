"""HTML generator for site/data-curation-lab.html (Synthetic Data, Deduplication & Distillation Collapse Lab)."""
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

from ai_jobs.data_curation_lab import (
    CORPUS_CATALOG,
    DEDUP_METHOD_CATALOG,
    DEFAULT_CONFIG,
    DISTILLATION_CATALOG,
    MAX_GENERATIONS,
    load_or_run_receipt,
    simulate_data_curation,
)


def _esc(v: Any) -> str:
    return html.escape(str(v if v is not None else ""), quote=True)


def _fmt_usd_compact(val: float) -> str:
    abs_v = abs(val)
    sign = "-" if val < 0 else ""
    if abs_v >= 1_000_000.0:
        return f"{sign}${abs_v / 1_000_000.0:.2f}M"
    if abs_v >= 1_000.0:
        return f"{sign}${abs_v / 1_000.0:.1f}k"
    return f"{sign}${abs_v:.0f}"


def _render_collapse_svg(sim: dict[str, Any]) -> str:
    """Render an initial server-side inline theme-aware Multi-Generation Model Collapse SVG."""
    w, h = 720, 320
    pl, pr, pt, pb = 68, 34, 44, 48
    pw, ph = w - pl - pr, h - pt - pb

    curve = sim["collapse_curve"]
    max_ppl = max(
        [30.0]
        + [float(r["real_only_ppl"]) for r in curve]
        + [float(r["mixed_ppl"]) for r in curve]
        + [float(r["pure_synthetic_ppl"]) for r in curve]
    )
    step_base = 20.0 if max_ppl <= 120.0 else 50.0
    y_max = math.ceil(max_ppl / step_base) * step_base

    def sx(idx: int) -> float:
        return pl + (idx / max(1, len(curve) - 1)) * pw

    def sy(ppl: float) -> float:
        clamped = max(0.0, min(y_max, ppl))
        return pt + ph - (clamped / y_max) * ph

    grid_y_parts: list[str] = []
    for i in range(5):
        yv = (y_max / 4.0) * i
        yp = sy(yv)
        grid_y_parts.append(
            f'<line x1="{pl}" y1="{yp:.1f}" x2="{pl + pw}" y2="{yp:.1f}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
            f'<text x="{pl - 8}" y="{yp + 3.5:.1f}" text-anchor="end" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{yv:.0f}</text>'
        )

    grid_x_parts: list[str] = []
    for idx, row in enumerate(curve):
        xp = sx(idx)
        grid_x_parts.append(
            f'<text x="{xp:.1f}" y="{pt + ph + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">Gen {row["generation"]}</text>'
        )

    def _polyline(key: str, color: str, dash: str = "") -> str:
        pts = " ".join(f"{sx(i):.1f},{sy(float(r[key])):.1f}" for i, r in enumerate(curve))
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        dots = "".join(
            f'<circle cx="{sx(i):.1f}" cy="{sy(float(r[key])):.1f}" r="3.4" fill="{color}"/>'
            for i, r in enumerate(curve)
        )
        return (
            f'<polyline fill="none" stroke="{color}" stroke-width="2.6" '
            f'stroke-linejoin="round" stroke-linecap="round"{dash_attr} points="{pts}"/>'
            f"{dots}"
        )

    last = curve[-1]
    end_x = sx(len(curve) - 1)
    annot_svg = (
        f'<text x="{end_x - 6:.1f}" y="{max(pt + 12, sy(float(last["pure_synthetic_ppl"])) - 8):.1f}" '
        f'text-anchor="end" fill="var(--hold)" font-family="var(--font-label)" font-size="10.5" font-weight="700">'
        f'Pure {float(last["pure_synthetic_ppl"]):.1f} PPL</text>'
    )

    syn_pct = float(sim["config"]["synthetic_ratio_pct"])
    legend_svg = (
        f'<rect x="{pl}" y="11" width="12" height="4" rx="2" fill="var(--mark-1)"/>'
        f'<text x="{pl + 17}" y="17" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Real-Only Anchor</text>'
        f'<rect x="{pl + 135}" y="11" width="12" height="4" rx="2" fill="var(--rust)"/>'
        f'<text x="{pl + 152}" y="17" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Mixed ({syn_pct:.0f}% Synth)</text>'
        f'<rect x="{pl + 275}" y="11" width="12" height="4" rx="2" fill="var(--hold)"/>'
        f'<text x="{pl + 292}" y="17" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Pure Synthetic (100%)</text>'
    )

    return (
        f'<svg class="sd-svg" id="dc-svg-collapse" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="Multi-generation recursive model collapse perplexity curve comparing Real-Only, Mixed, and Pure Synthetic loops">'
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
        f'{legend_svg}{"".join(grid_y_parts)}{"".join(grid_x_parts)}'
        f'{_polyline("pure_synthetic_ppl", "var(--hold)", "6 3")}'
        f'{_polyline("mixed_ppl", "var(--rust)")}'
        f'{_polyline("real_only_ppl", "var(--mark-1)")}'
        f'{annot_svg}'
        f'<line x1="{pl}" y1="{pt + ph}" x2="{pl + pw}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<line x1="{pl}" y1="{pt}" x2="{pl}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<text x="{pl + pw / 2:.1f}" y="{h - 8}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Recursive Training Generation (Lower Perplexity = Stronger Generalization)</text>'
        f"</svg>"
    )


def _render_funnel_svg(sim: dict[str, Any]) -> str:
    """Render an initial server-side inline theme-aware Data Curation & Distillation Funnel SVG."""
    w, h = 720, 320
    pl, pr, pt, pb = 166, 118, 40, 44
    pw, ph = w - pl - pr, h - pt - pb

    stages = sim["funnel_stages"]
    max_t = max([1.0] + [float(s["tokens_t"]) for s in stages])

    def sx(tokens_t: float) -> float:
        clamped = max(0.0, min(max_t, tokens_t))
        return pl + (clamped / max_t) * pw

    grid_x_parts: list[str] = []
    for i in range(5):
        xv = (max_t / 4.0) * i
        xp = sx(xv)
        grid_x_parts.append(
            f'<line x1="{xp:.1f}" y1="{pt}" x2="{xp:.1f}" y2="{pt + ph}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
            f'<text x="{xp:.1f}" y="{pt + ph + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{xv:.1f}T</text>'
        )

    bar_colors = (
        "var(--mark-2)",
        "var(--mark-1)",
        "var(--peach)",
        "var(--rust)",
        "var(--rust-dark)",
    )
    row_slot = ph / max(1, len(stages))
    bar_h = min(28.0, row_slot - 14.0)
    bars_parts: list[str] = []
    for idx, st in enumerate(stages):
        y0 = pt + idx * row_slot
        cy = y0 + row_slot / 2.0
        by = cy - bar_h / 2.0
        val_t = float(st["tokens_t"])
        bw = max(4.0, sx(val_t) - pl)
        color = bar_colors[idx % len(bar_colors)]
        bars_parts.append(
            f'<text x="{pl - 10}" y="{cy - 1:.1f}" text-anchor="end" '
            f'fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">'
            f'{_esc(st["label"])}</text>'
            f'<text x="{pl - 10}" y="{cy + 11:.1f}" text-anchor="end" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="9.5">'
            f'{_esc(st["note"])}</text>'
            f'<rect x="{pl:.1f}" y="{by:.1f}" width="{bw:.1f}" height="{bar_h:.1f}" '
            f'rx="4" fill="{color}" stroke="var(--sand)" stroke-width="0.6"/>'
            f'<text x="{min(w - 6, pl + bw + 8):.1f}" y="{cy + 4:.1f}" text-anchor="start" '
            f'fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="600">'
            f'{val_t:.2f}T ({float(st["pct_of_raw"]):.1f}%)</text>'
        )

    header_svg = (
        f'<text x="{pl}" y="22" fill="var(--ink)" font-family="var(--font-label)" '
        f'font-size="11" font-weight="600">Token Volume Funnel (Trillions of Tokens &middot; % of Raw Corpus)</text>'
    )

    return (
        f'<svg class="sd-svg" id="dc-svg-funnel" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="Data curation and distillation token funnel from raw corpus to student token budget">'
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
        f'{header_svg}{"".join(grid_x_parts)}{"".join(bars_parts)}'
        f'<line x1="{pl}" y1="{pt + ph}" x2="{pl + pw}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<line x1="{pl}" y1="{pt}" x2="{pl}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<text x="{pl + pw / 2:.1f}" y="{h - 8}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Curation Pipeline Yield: Raw Crawl &rarr; Dedup &rarr; Toxicity/PII Clean &rarr; Synthetic Blend &rarr; Student Budget</text>'
        f"</svg>"
    )


def build_data_curation_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the self-contained Synthetic Data, Deduplication & Distillation Collapse Lab page."""
    receipt_data = receipt if receipt is not None else load_or_run_receipt()
    default_sim = receipt_data.get("default_simulation") or simulate_data_curation(DEFAULT_CONFIG)
    benchmarks = receipt_data.get("corpus_benchmarks") or []
    invariants = receipt_data.get("invariants") or []
    inv_passed = int(receipt_data.get("invariants_passed", 0))
    inv_total = int(receipt_data.get("invariants_total", 8))
    receipt_sha = str(receipt_data.get("receipt_sha256", "unverified"))

    payload_json_safe = json.dumps(
        {
            "corpora": CORPUS_CATALOG,
            "dedup_methods": DEDUP_METHOD_CATALOG,
            "distillation_pairs": DISTILLATION_CATALOG,
            "default_config": DEFAULT_CONFIG,
            "max_generations": MAX_GENERATIONS,
        }
    ).replace("</", "<\\/")

    corpus_buttons = "".join(
        f'<button type="button" class="dc-btn{" dc-btn--primary" if cid == DEFAULT_CONFIG["corpus"] else ""}" '
        f'data-corpus="{_esc(cid)}">{_esc(c["name"])}</button>'
        for cid, c in CORPUS_CATALOG.items()
    )

    dedup_buttons = "".join(
        f'<button type="button" class="dc-btn{" dc-btn--primary" if did == DEFAULT_CONFIG["dedup_method"] else ""}" '
        f'data-dedup="{_esc(did)}">{_esc(d["name"])}</button>'
        for did, d in DEDUP_METHOD_CATALOG.items()
    )

    pair_buttons = "".join(
        f'<button type="button" class="dc-btn{" dc-btn--primary" if pid == DEFAULT_CONFIG["distillation_pair"] else ""}" '
        f'data-pair="{_esc(pid)}">{_esc(p["name"])}</button>'
        for pid, p in DISTILLATION_CATALOG.items()
    )

    bench_rows = "".join(
        f"<tr>"
        f"<td><strong>{_esc(b['name'])}</strong></td>"
        f"<td>{float(b['raw_tokens_t']):.1f}T</td>"
        f"<td>{float(b['after_dedup_tokens_t']):.2f}T</td>"
        f"<td>{float(b['clean_real_tokens_t']):.2f}T ({float(b['overall_clean_yield_pct']):.1f}%)</td>"
        f"<td>{float(b['unique_info_density']):.1f}</td>"
        f"<td>{float(b['student_score']):.1f}</td>"
        f"<td>{float(b['final_mixed_ppl']):.1f} vs. {float(b['final_pure_synthetic_ppl']):.1f}</td>"
        f"<td>{_esc(b['verdict_label'])}</td>"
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

    initial_collapse_svg = _render_collapse_svg(default_sim)
    initial_funnel_svg = _render_funnel_svg(default_sim)

    cfg = default_sim["config"]
    dedup = default_sim["dedup"]
    filt = default_sim["filtering"]
    dist = default_sim["distillation"]
    cs = default_sim["collapse_summary"]

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .dc-wrap, .dc-wrap * { box-sizing:border-box; }
    .dc-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .dc-presets { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:10px; }
    .dc-btn { display:inline-block; padding:8px 12px; border-radius:var(--radius-mark); font:600 12px/1.15 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .dc-btn:hover { border-color:var(--rust); }
    .dc-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .dc-btn--primary:hover { opacity:0.92; }
    .dc-workbench { display:grid; grid-template-columns:minmax(0,0.95fr) minmax(0,1.25fr); gap:16px; align-items:start; }
    .dc-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .dc-panel h3 { margin:0 0 10px; font:600 15px/1.3 var(--font-display); color:var(--ink); }
    .dc-subhead { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.06em; color:var(--muted); margin:0 0 6px; }
    .dc-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .dc-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .dc-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .dc-label strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .dc-range { width:100%; max-width:100%; accent-color:var(--rust); cursor:pointer; }
    .dc-banner { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--line); font-size:14px; line-height:1.45; color:var(--ink); margin-bottom:12px; }
    .dc-banner--ok { border-left:4px solid var(--rust); background:var(--peach-soft); }
    .dc-banner--warn { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .dc-metrics { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .dc-metric { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .dc-metric__k { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .dc-metric__v { font:700 15.5px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:3px; overflow-wrap:anywhere; }
    .dc-metric__sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .dc-charts-grid { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:14px; margin-top:14px; }
    .dc-chart-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px; min-width:0; }
    .dc-chart-card h3 { margin:0 0 8px; font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .dc-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:12px; font:12.5px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; color:var(--ink); }
    @media (max-width:960px) {
      .dc-charts-grid { grid-template-columns:1fr; }
    }
    @media (max-width:860px) {
      .dc-workbench { grid-template-columns:1fr; }
    }
    @media (max-width:640px) {
      .dc-controls, .dc-metrics { grid-template-columns:1fr; }
    }
    """

    banner_cls = "dc-banner--ok" if cs["verdict"] == "STABLE_CURATED_MIX" else "dc-banner--warn"

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Data Curation &amp; Synthetic Collapse Lab</span>
            <span class="ev-pill">{len(CORPUS_CATALOG)} Corpora &middot; {len(DEDUP_METHOD_CATALOG)} Dedup Engines &middot; Gen 1&ndash;{MAX_GENERATIONS}</span>
          </div>
          <h1>Synthetic Data, Deduplication &amp; Distillation Collapse Lab</h1>
          <p class="sd-hero__ans">Model how fuzzy deduplication (MinHash and SimHash), toxicity and personal-data filters, teacher-to-student distillation (70B to 8B or 3B), and recursive synthetic training loops shape token yield, model quality, and long-term model collapse.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#data-curation-lab">Launch Simulator</a>
            <a class="sd-btn" href="cluster-lab.html">3D Cluster Lab</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>Gen 1&ndash;{MAX_GENERATIONS}</strong><span>Collapse Horizon</span></div>
          <div class="sd-stat"><strong id="dc-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{inv_passed}/{inv_total} Pass</strong><span>CI Lab Invariants</span></div>
          <div class="sd-stat"><strong><code>{_esc(receipt_sha[:10])}</code></strong><span>Receipt SHA-256</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap dc-wrap">
      <section class="sd-sec">
        <div class="sd-card" style="border-left:4px solid var(--rust);">
          <div class="ev-pills"><span class="ev-pill ev-pill--rust">Everyday Mental Model</span></div>
          <h3>Why Pure Synthetic Loops Collapse Like a Photocopy of a Photocopy</h3>
          <p>Imagine editing a giant study binder before an exam. First, you throw out repeated photocopies of the same chapter (<strong>deduplication</strong>) and tear out offensive or private pages (<strong>toxicity and personal-data filtering</strong>) so every remaining page teaches something new. Next, a senior tutor writes concise worked examples for a younger student (<strong>teacher-to-student distillation</strong>). That works well when grounded in original textbooks. But if generation after generation only studies the previous student&rsquo;s summary&mdash;like making a photocopy of a photocopy&mdash;subtle edge cases fade away until every page blurs into repetitive noise (<strong>model collapse</strong>).</p>
          <p class="sd-strip" style="margin-top:6px;"><strong>Plain Rule:</strong> Deduplicate aggressively to raise information density, blend synthetic teacher examples for faster student learning, and always anchor every training generation with fresh human data to prevent tail-distribution collapse.</p>
        </div>
      </section>

      <section class="sd-sec" id="data-curation-lab">
        <h2>Interactive Curation, Distillation &amp; Model-Collapse Workbench</h2>
        <p class="sd-lead">Pick a raw text source, deduplication engine, and teacher-student pair, then tune similarity thresholds, safety filter strictness, synthetic mix ratio, and student token budget to inspect yield and multi-generation perplexity.</p>

        <div class="dc-subhead">Raw Corpus Preset</div>
        <div class="dc-presets" role="group" aria-label="Corpus presets">{corpus_buttons}</div>

        <div class="dc-subhead">Deduplication Method</div>
        <div class="dc-presets" role="group" aria-label="Deduplication methods">{dedup_buttons}</div>

        <div class="dc-subhead">Teacher &rarr; Student Distillation Pair</div>
        <div class="dc-presets" role="group" aria-label="Distillation pairs">{pair_buttons}</div>

        <div class="dc-workbench">
          <div class="dc-panel">
            <h3>Curation, Filtering &amp; Distillation Controls</h3>
            <div class="dc-controls">
              <div class="dc-field">
                <label class="dc-label" for="dc-raw">Raw Corpus Size <strong id="dc-raw-val">{cfg['raw_tokens_t']:.1f}T</strong></label>
                <input class="dc-range" id="dc-raw" type="range" min="0.5" max="50.0" step="0.5" value="{cfg['raw_tokens_t']}"/>
              </div>
              <div class="dc-field">
                <label class="dc-label" for="dc-jaccard">Jaccard Threshold <strong id="dc-jaccard-val">{cfg['jaccard_threshold']:.2f}</strong></label>
                <input class="dc-range" id="dc-jaccard" type="range" min="0.50" max="0.98" step="0.02" value="{cfg['jaccard_threshold']}"/>
              </div>
              <div class="dc-field">
                <label class="dc-label" for="dc-tox">Toxicity Strictness <strong id="dc-tox-val">{cfg['toxicity_strictness']:.2f}</strong></label>
                <input class="dc-range" id="dc-tox" type="range" min="0.00" max="1.00" step="0.05" value="{cfg['toxicity_strictness']}"/>
              </div>
              <div class="dc-field">
                <label class="dc-label" for="dc-pii">PII Strictness <strong id="dc-pii-val">{cfg['pii_strictness']:.2f}</strong></label>
                <input class="dc-range" id="dc-pii" type="range" min="0.00" max="1.00" step="0.05" value="{cfg['pii_strictness']}"/>
              </div>
              <div class="dc-field">
                <label class="dc-label" for="dc-synth">Synthetic Mix Ratio <strong id="dc-synth-val">{cfg['synthetic_ratio_pct']:.0f}%</strong></label>
                <input class="dc-range" id="dc-synth" type="range" min="0" max="100" step="5" value="{cfg['synthetic_ratio_pct']}"/>
              </div>
              <div class="dc-field">
                <label class="dc-label" for="dc-temp">Distillation Temp <strong id="dc-temp-val">{cfg['distillation_temp']:.1f}</strong></label>
                <input class="dc-range" id="dc-temp" type="range" min="0.5" max="3.0" step="0.1" value="{cfg['distillation_temp']}"/>
              </div>
              <div class="dc-field">
                <label class="dc-label" for="dc-budget">Student Budget <strong id="dc-budget-val">{cfg['student_token_budget_b']:.0f}B</strong></label>
                <input class="dc-range" id="dc-budget" type="range" min="50" max="4000" step="50" value="{cfg['student_token_budget_b']}"/>
              </div>
              <div class="dc-field">
                <label class="dc-label" for="dc-gens">Recursive Generations <strong id="dc-gens-val">{cfg['generations']}</strong></label>
                <input class="dc-range" id="dc-gens" type="range" min="2" max="{MAX_GENERATIONS}" step="1" value="{cfg['generations']}"/>
              </div>
            </div>
          </div>

          <div class="dc-panel">
            <h3>Curation Yield, Distillation &amp; Collapse Verdict</h3>
            <div id="dc-status-banner" class="dc-banner {banner_cls}">
              <strong>{_esc(cs['verdict_label'])}</strong> on {_esc(default_sim['corpus']['name'])}: Clean real yield {filt['overall_clean_yield_pct']:.1f}% ({filt['clean_real_tokens_t']:.2f}T kept), student score {dist['student_score']:.1f} ({dist['teacher_retention_pct']:.1f}% of teacher), Gen-{cs['generations']} Mixed PPL {cs['final_mixed_ppl']:.1f} vs. Pure Synthetic {cs['final_pure_synthetic_ppl']:.1f}.
            </div>

            <div class="dc-metrics">
              <div class="dc-metric">
                <div class="dc-metric__k">Clean Real Yield</div>
                <div class="dc-metric__v" id="dc-m-yield">{filt['overall_clean_yield_pct']:.1f}%</div>
                <div class="dc-metric__sub" id="dc-m-yield-sub">{filt['clean_real_tokens_t']:.2f}T / {dedup['raw_tokens_t']:.1f}T kept</div>
              </div>
              <div class="dc-metric">
                <div class="dc-metric__k">Unique Info Density</div>
                <div class="dc-metric__v" id="dc-m-density">{dedup['unique_info_density']:.1f}/100</div>
                <div class="dc-metric__sub" id="dc-m-density-sub">Dedup removed {dedup['total_dedup_removal_pct']:.1f}%</div>
              </div>
              <div class="dc-metric">
                <div class="dc-metric__k">Student Score</div>
                <div class="dc-metric__v" id="dc-m-score">{dist['student_score']:.1f}</div>
                <div class="dc-metric__sub" id="dc-m-score-sub">Loss {dist['student_loss']:.3f} &middot; {dist['teacher_retention_pct']:.1f}% teacher</div>
              </div>
              <div class="dc-metric">
                <div class="dc-metric__k">Filter Residuals</div>
                <div class="dc-metric__v" id="dc-m-res">Tox {filt['residual_toxicity_pct']:.2f}%</div>
                <div class="dc-metric__sub" id="dc-m-res-sub">PII {filt['residual_pii_pct']:.2f}% &middot; FP loss {filt['false_positive_loss_pct']:.1f}%</div>
              </div>
              <div class="dc-metric">
                <div class="dc-metric__k">Gen-{cs['generations']} Mixed PPL</div>
                <div class="dc-metric__v" id="dc-m-mixed">{cs['final_mixed_ppl']:.1f}</div>
                <div class="dc-metric__sub" id="dc-m-mixed-sub">Tail variance {cs['final_mixed_tail_var_pct']:.1f}%</div>
              </div>
              <div class="dc-metric">
                <div class="dc-metric__k">Pure-Synth Collapse</div>
                <div class="dc-metric__v" id="dc-m-pure">{cs['final_pure_synthetic_ppl']:.1f} PPL</div>
                <div class="dc-metric__sub" id="dc-m-pure-sub">{cs['pure_collapse_ratio']:.1f}x Gen-1 &middot; Cost {_esc(_fmt_usd_compact(float(dist['total_pipeline_cost_usd'])))}</div>
              </div>
            </div>
          </div>
        </div>

        <div class="dc-charts-grid">
          <div class="dc-chart-card">
            <h3>Multi-Generation Model Collapse Perplexity Curve</h3>
            <div id="dc-collapse-chart">{initial_collapse_svg}</div>
          </div>
          <div class="dc-chart-card">
            <h3>Data Curation &amp; Distillation Token Funnel</h3>
            <div id="dc-funnel-chart">{initial_funnel_svg}</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Reference Corpus Curation &amp; Collapse Benchmark Matrix</h2>
        <p class="sd-lead">Baseline comparison across all four corpora using MinHash LSH (J=0.80), 30% synthetic distillation blend (70B &rarr; 8B), and 8 recursive generations.</p>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>Corpus</th>
                <th>Raw</th>
                <th>After Dedup</th>
                <th>Clean Real Yield</th>
                <th>Info Density</th>
                <th>Student Score</th>
                <th>Gen-8 PPL (Mixed vs. Pure)</th>
                <th>Verdict</th>
              </tr>
            </thead>
            <tbody>{bench_rows}</tbody>
          </table>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Signed CI Verification Receipt</h2>
        <p class="sd-lead">All 8 data-curation, distillation, and model-collapse invariants are checked deterministically and sealed with a timestamp-free SHA-256 digest: <code>{_esc(receipt_sha)}</code>.</p>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Invariant</th>
                <th>Status</th>
                <th>Verified Detail</th>
              </tr>
            </thead>
            <tbody>{inv_rows}</tbody>
          </table>
        </div>
        <pre class="dc-pre">PYTHONPATH=src python3 -m ai_jobs.data_curation_lab --verify-all
PYTHONPATH=src python3 -m ai_jobs.data_curation_lab --verify-receipt experiments/results/data_curation_receipt.json</pre>
      </section>
    </main>

    <script>
    (function () {{
      var PAYLOAD = {payload_json_safe};
      var CORPORA = PAYLOAD.corpora;
      var DEDUP_METHODS = PAYLOAD.dedup_methods;
      var DISTILLATION_PAIRS = PAYLOAD.distillation_pairs;
      var DEFAULT_CONFIG = PAYLOAD.default_config;

      var state = Object.assign({{}}, DEFAULT_CONFIG);
      var liveMode = false;

      function clamp(v, lo, hi) {{
        return Math.max(lo, Math.min(hi, v));
      }}

      function round2(v) {{
        return Math.round((v + Number.EPSILON) * 100) / 100;
      }}

      function round4(v) {{
        return Math.round((v + Number.EPSILON) * 10000) / 10000;
      }}

      function fmtUsdCompact(val) {{
        var absV = Math.abs(val);
        var sign = val < 0 ? "-" : "";
        if (absV >= 1000000) return sign + "$" + (absV / 1000000).toFixed(2) + "M";
        if (absV >= 1000) return sign + "$" + (absV / 1000).toFixed(1) + "k";
        return sign + "$" + absV.toFixed(0);
      }}

      function loopMetrics(basePplCurated, synFrac, pureRate, step) {{
        if (step === 0) return [basePplCurated, 100.0];
        var effRate = Math.pow(synFrac, 1.65) * pureRate;
        var tailVarPct = 100.0 * Math.exp(-(0.003 + effRate * 1.15) * step);
        var ppl = basePplCurated * Math.exp(0.004 * step + effRate * 0.92 * Math.pow(step, 1.18));
        return [ppl, tailVarPct];
      }}

      function simulateDataCurationStatic(rawCfg) {{
        var corpusId = (rawCfg && rawCfg.corpus && CORPORA[rawCfg.corpus]) ? rawCfg.corpus : DEFAULT_CONFIG.corpus;
        var dedupId = (rawCfg && rawCfg.dedup_method && DEDUP_METHODS[rawCfg.dedup_method]) ? rawCfg.dedup_method : DEFAULT_CONFIG.dedup_method;
        var pairId = (rawCfg && rawCfg.distillation_pair && DISTILLATION_PAIRS[rawCfg.distillation_pair]) ? rawCfg.distillation_pair : DEFAULT_CONFIG.distillation_pair;
        var corpus = CORPORA[corpusId];
        var method = DEDUP_METHODS[dedupId];
        var pair = DISTILLATION_PAIRS[pairId];

        var cfg = {{
          corpus: corpusId,
          dedup_method: dedupId,
          distillation_pair: pairId,
          raw_tokens_t: (rawCfg && rawCfg.raw_tokens_t !== undefined) ? Number(rawCfg.raw_tokens_t) : corpus.default_raw_tokens_t,
          jaccard_threshold: (rawCfg && rawCfg.jaccard_threshold !== undefined) ? Number(rawCfg.jaccard_threshold) : DEFAULT_CONFIG.jaccard_threshold,
          toxicity_strictness: (rawCfg && rawCfg.toxicity_strictness !== undefined) ? Number(rawCfg.toxicity_strictness) : DEFAULT_CONFIG.toxicity_strictness,
          pii_strictness: (rawCfg && rawCfg.pii_strictness !== undefined) ? Number(rawCfg.pii_strictness) : DEFAULT_CONFIG.pii_strictness,
          synthetic_ratio_pct: (rawCfg && rawCfg.synthetic_ratio_pct !== undefined) ? Number(rawCfg.synthetic_ratio_pct) : DEFAULT_CONFIG.synthetic_ratio_pct,
          distillation_temp: (rawCfg && rawCfg.distillation_temp !== undefined) ? Number(rawCfg.distillation_temp) : DEFAULT_CONFIG.distillation_temp,
          student_token_budget_b: (rawCfg && rawCfg.student_token_budget_b !== undefined) ? Number(rawCfg.student_token_budget_b) : DEFAULT_CONFIG.student_token_budget_b,
          generations: (rawCfg && rawCfg.generations !== undefined) ? parseInt(rawCfg.generations, 10) : DEFAULT_CONFIG.generations,
        }};

        var rawTokensT = cfg.raw_tokens_t;
        var jaccardThreshold = cfg.jaccard_threshold;
        var toxStrict = cfg.toxicity_strictness;
        var piiStrict = cfg.pii_strictness;
        var synRatioPct = cfg.synthetic_ratio_pct;
        var synFrac = synRatioPct / 100.0;
        var realFrac = 1.0 - synFrac;
        var temp = cfg.distillation_temp;
        var budgetB = cfg.student_token_budget_b;
        var generations = cfg.generations;

        var aggressiveness = clamp((1.0 - jaccardThreshold) / 0.50, 0.04, 1.0);
        var exactRemovedFrac = corpus.exact_dup_rate * method.exact_capture;
        var nearCapture = method.near_dup_capture * (0.45 + 0.55 * aggressiveness);
        var nearRemovedFrac = (1.0 - exactRemovedFrac) * corpus.near_dup_rate * nearCapture;
        var dedupFpLoss = (1.0 - exactRemovedFrac - nearRemovedFrac) * method.false_positive_loss * Math.pow(aggressiveness, 1.4);
        var afterDedupFrac = clamp(1.0 - exactRemovedFrac - nearRemovedFrac - dedupFpLoss, 0.15, 0.98);
        var afterDedupTokensT = rawTokensT * afterDedupFrac;
        var dedupRemovalPct = (1.0 - afterDedupFrac) * 100.0;
        var uniqueInfoDensity = clamp(
          corpus.base_quality * 100.0
          + (exactRemovedFrac + nearRemovedFrac) * 32.0
          + method.info_density_lift * 22.0
          - dedupFpLoss * 65.0,
          20.0,
          99.0
        );

        var toxRecall = 1.0 - Math.exp(-3.4 * toxStrict);
        var toxRemovedFrac = corpus.toxic_rate * toxRecall;
        var toxFpLoss = 0.065 * Math.pow(toxStrict, 2.2);
        var residualToxicityPct = corpus.toxic_rate * (1.0 - toxRecall) * 100.0;

        var piiRecall = 1.0 - Math.exp(-3.8 * piiStrict);
        var piiRemovedFrac = corpus.pii_rate * piiRecall;
        var piiFpLoss = 0.035 * Math.pow(piiStrict, 2.0);
        var residualPiiPct = corpus.pii_rate * (1.0 - piiRecall) * 100.0;

        var filterRetentionFrac = clamp(1.0 - toxRemovedFrac - toxFpLoss - piiRemovedFrac - piiFpLoss, 0.35, 1.0);
        var cleanRealTokensT = afterDedupTokensT * filterRetentionFrac;
        var overallCleanYieldPct = (cleanRealTokensT / rawTokensT) * 100.0;
        var falsePositiveLossPct = (dedupFpLoss + afterDedupFrac * (toxFpLoss + piiFpLoss)) * 100.0;

        var realBudgetB = budgetB * realFrac;
        var synthBudgetB = budgetB * synFrac;
        var curatedMixTokensT = cleanRealTokensT + (synthBudgetB / 1000.0);

        var tempQuality = Math.exp(-0.5 * Math.pow((temp - 1.6) / 0.95, 2));
        var cleanQuality = clamp((uniqueInfoDensity / 100.0) * (1.0 - (residualToxicityPct / 100.0) * 0.6), 0.35, 1.0);
        var distillBoost = (1.0 - Math.exp(-3.2 * synFrac)) * tempQuality;
        var diversityPenalty = Math.pow(Math.max(0.0, synFrac - 0.50), 1.8) * 14.0;

        var budgetScale = 1.0 - Math.exp(-pair.scaling_alpha * (budgetB / 100.0));
        var budgetScaleRef = 1.0 - Math.exp(-pair.scaling_alpha * 5.0);
        var budgetScaleNorm = clamp(budgetScale / budgetScaleRef, 0.45, 1.18);

        var headroom = pair.capacity_ceiling - pair.base_student_score;
        var rawGain = headroom * (0.42 * cleanQuality + 0.58 * distillBoost) * budgetScaleNorm - diversityPenalty;
        var studentScore = clamp(pair.base_student_score + rawGain, 35.0, pair.capacity_ceiling);
        var teacherRetentionPct = (studentScore / pair.teacher_score) * 100.0;
        var studentLoss = clamp(1.35 + 2.4 * Math.pow((100.0 - studentScore) / 65.0, 1.35), 1.10, 4.50);

        var dedupCostUsd = rawTokensT * method.compute_cost_per_t_usd;
        var filterCostUsd = afterDedupTokensT * (120.0 + 180.0 * (toxStrict + piiStrict) / 2.0);
        var teacherSynthCostUsd = synthBudgetB * pair.teacher_gen_usd_per_b_tok;
        var studentTrainCostUsd = budgetB * pair.student_train_usd_per_b_tok;
        var totalPipelineCostUsd = dedupCostUsd + filterCostUsd + teacherSynthCostUsd + studentTrainCostUsd;

        var qualityLift = (uniqueInfoDensity - corpus.base_quality * 100.0) / 45.0;
        var basePplCurated = corpus.base_perplexity * clamp(1.0 - 0.08 * qualityLift, 0.86, 1.05);
        var pureRate = (0.28 + 0.14 * (1.0 - tempQuality)) * (1.0 - 0.18 * (uniqueInfoDensity / 100.0));

        var collapseCurve = [];
        for (var gen = 1; gen <= generations; gen++) {{
          var step = gen - 1;
          var rM = loopMetrics(basePplCurated, 0.0, pureRate, step);
          var mM = loopMetrics(basePplCurated, synFrac, pureRate, step);
          var pM = loopMetrics(basePplCurated, 1.0, pureRate, step);
          collapseCurve.push({{
            generation: gen,
            real_only_ppl: round2(rM[0]),
            mixed_ppl: round2(mM[0]),
            pure_synthetic_ppl: round2(pM[0]),
            real_only_tail_var_pct: round2(rM[1]),
            mixed_tail_var_pct: round2(mM[1]),
            pure_synthetic_tail_var_pct: round2(pM[1]),
          }});
        }}

        var finalGen = collapseCurve[collapseCurve.length - 1];
        var gen1Ppl = collapseCurve[0].real_only_ppl;
        var mixedCollapseRatio = finalGen.mixed_ppl / Math.max(0.01, gen1Ppl);
        var pureCollapseRatio = finalGen.pure_synthetic_ppl / Math.max(0.01, gen1Ppl);

        var collapseVerdict = "MODEL_COLLAPSE_RISK";
        var verdictLabel = "Model Collapse Risk";
        if (mixedCollapseRatio <= 1.45 && residualToxicityPct <= 1.2 && residualPiiPct <= 1.0) {{
          collapseVerdict = "STABLE_CURATED_MIX";
          verdictLabel = "Stable Curated Mix";
        }} else if (mixedCollapseRatio <= 2.2) {{
          collapseVerdict = "MODERATE_TAIL_DRIFT";
          verdictLabel = "Moderate Tail Drift";
        }}

        var funnelStages = [
          {{ id: "raw_corpus", label: "Raw Corpus", tokens_t: round4(rawTokensT), pct_of_raw: 100.0, note: corpus.name + " ingest" }},
          {{ id: "after_dedup", label: "After Dedup", tokens_t: round4(afterDedupTokensT), pct_of_raw: round2(afterDedupFrac * 100.0), note: method.name + " (J=" + jaccardThreshold.toFixed(2) + ")" }},
          {{ id: "after_filters", label: "Toxicity & PII Clean", tokens_t: round4(cleanRealTokensT), pct_of_raw: round2(overallCleanYieldPct), note: "Tox " + residualToxicityPct.toFixed(2) + "% / PII " + residualPiiPct.toFixed(2) + "% residual" }},
          {{ id: "curated_mix", label: "Curated Mix (+Synth)", tokens_t: round4(curatedMixTokensT), pct_of_raw: round2((curatedMixTokensT / rawTokensT) * 100.0), note: synRatioPct.toFixed(0) + "% synthetic teacher blend" }},
          {{ id: "student_budget", label: "Student Token Budget", tokens_t: round4(budgetB / 1000.0), pct_of_raw: round2(((budgetB / 1000.0) / rawTokensT) * 100.0), note: pair.name + " (" + studentScore.toFixed(1) + " score)" }},
        ];

        return {{
          config: cfg,
          corpus: {{ id: corpus.id, name: corpus.name, description: corpus.description }},
          dedup_method: {{ id: method.id, name: method.name, description: method.description }},
          distillation_pair: {{ id: pair.id, name: pair.name, teacher_params_b: pair.teacher_params_b, student_params_b: pair.student_params_b, teacher_score: pair.teacher_score }},
          dedup: {{
            raw_tokens_t: round4(rawTokensT),
            after_dedup_tokens_t: round4(afterDedupTokensT),
            exact_removed_pct: round2(exactRemovedFrac * 100.0),
            near_dup_removed_pct: round2(nearRemovedFrac * 100.0),
            total_dedup_removal_pct: round2(dedupRemovalPct),
            unique_info_density: round2(uniqueInfoDensity),
          }},
          filtering: {{
            clean_real_tokens_t: round4(cleanRealTokensT),
            overall_clean_yield_pct: round2(overallCleanYieldPct),
            false_positive_loss_pct: round2(falsePositiveLossPct),
            residual_toxicity_pct: round2(residualToxicityPct),
            residual_pii_pct: round2(residualPiiPct),
          }},
          distillation: {{
            real_budget_b: round2(realBudgetB),
            synth_budget_b: round2(synthBudgetB),
            temp_quality_factor: round4(tempQuality),
            student_score: round2(studentScore),
            teacher_retention_pct: round2(teacherRetentionPct),
            student_loss: round4(studentLoss),
            dedup_cost_usd: round2(dedupCostUsd),
            filter_cost_usd: round2(filterCostUsd),
            teacher_synth_cost_usd: round2(teacherSynthCostUsd),
            student_train_cost_usd: round2(studentTrainCostUsd),
            total_pipeline_cost_usd: round2(totalPipelineCostUsd),
          }},
          collapse_summary: {{
            generations: generations,
            gen1_base_ppl: round2(gen1Ppl),
            final_real_only_ppl: finalGen.real_only_ppl,
            final_mixed_ppl: finalGen.mixed_ppl,
            final_pure_synthetic_ppl: finalGen.pure_synthetic_ppl,
            final_real_tail_var_pct: finalGen.real_only_tail_var_pct,
            final_mixed_tail_var_pct: finalGen.mixed_tail_var_pct,
            final_pure_tail_var_pct: finalGen.pure_synthetic_tail_var_pct,
            mixed_collapse_ratio: round2(mixedCollapseRatio),
            pure_collapse_ratio: round2(pureCollapseRatio),
            verdict: collapseVerdict,
            verdict_label: verdictLabel,
          }},
          collapse_curve: collapseCurve,
          funnel_stages: funnelStages,
          mode: "static_browser_simulator",
        }};
      }}

      function escHtml(s) {{
        return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
      }}

      function renderCollapseSvg(sim) {{
        var w = 720, h = 320, pl = 68, pr = 34, pt = 44, pb = 48;
        var pw = w - pl - pr, ph = h - pt - pb;
        var curve = sim.collapse_curve;
        var maxPpl = 30.0;
        for (var i = 0; i < curve.length; i++) {{
          maxPpl = Math.max(maxPpl, curve[i].real_only_ppl, curve[i].mixed_ppl, curve[i].pure_synthetic_ppl);
        }}
        var stepBase = maxPpl <= 120.0 ? 20.0 : 50.0;
        var yMax = Math.ceil(maxPpl / stepBase) * stepBase;

        function sx(idx) {{ return pl + (idx / Math.max(1, curve.length - 1)) * pw; }}
        function sy(ppl) {{ return pt + ph - (clamp(ppl, 0, yMax) / yMax) * ph; }}

        var gridY = "";
        for (var j = 0; j < 5; j++) {{
          var yv = (yMax / 4.0) * j;
          var yp = sy(yv);
          gridY += '<line x1="' + pl + '" y1="' + yp.toFixed(1) + '" x2="' + (pl + pw) + '" y2="' + yp.toFixed(1) + '" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
            + '<text x="' + (pl - 8) + '" y="' + (yp + 3.5).toFixed(1) + '" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">' + yv.toFixed(0) + '</text>';
        }}
        var gridX = "";
        for (var k = 0; k < curve.length; k++) {{
          gridX += '<text x="' + sx(k).toFixed(1) + '" y="' + (pt + ph + 16) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">Gen ' + curve[k].generation + '</text>';
        }}
        function polyline(key, color, dash) {{
          var pts = [], dots = "";
          for (var m = 0; m < curve.length; m++) {{
            var x = sx(m).toFixed(1), y = sy(curve[m][key]).toFixed(1);
            pts.push(x + "," + y);
            dots += '<circle cx="' + x + '" cy="' + y + '" r="3.4" fill="' + color + '"/>';
          }}
          var dAttr = dash ? ' stroke-dasharray="' + dash + '"' : "";
          return '<polyline fill="none" stroke="' + color + '" stroke-width="2.6" stroke-linejoin="round" stroke-linecap="round"' + dAttr + ' points="' + pts.join(" ") + '"/>' + dots;
        }}
        var last = curve[curve.length - 1];
        var endX = sx(curve.length - 1);
        var annot = '<text x="' + (endX - 6).toFixed(1) + '" y="' + Math.max(pt + 12, sy(last.pure_synthetic_ppl) - 8).toFixed(1) + '" text-anchor="end" fill="var(--hold)" font-family="var(--font-label)" font-size="10.5" font-weight="700">Pure ' + last.pure_synthetic_ppl.toFixed(1) + ' PPL</text>';
        var synPct = sim.config.synthetic_ratio_pct.toFixed(0);
        var legend = '<rect x="' + pl + '" y="11" width="12" height="4" rx="2" fill="var(--mark-1)"/>'
          + '<text x="' + (pl + 17) + '" y="17" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Real-Only Anchor</text>'
          + '<rect x="' + (pl + 135) + '" y="11" width="12" height="4" rx="2" fill="var(--rust)"/>'
          + '<text x="' + (pl + 152) + '" y="17" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Mixed (' + synPct + '% Synth)</text>'
          + '<rect x="' + (pl + 275) + '" y="11" width="12" height="4" rx="2" fill="var(--hold)"/>'
          + '<text x="' + (pl + 292) + '" y="17" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Pure Synthetic (100%)</text>';

        return '<svg class="sd-svg" id="dc-svg-collapse" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="Multi-generation model collapse perplexity curve">'
          + '<rect x="0" y="0" width="' + w + '" height="' + h + '" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
          + legend + gridY + gridX
          + polyline("pure_synthetic_ppl", "var(--hold)", "6 3")
          + polyline("mixed_ppl", "var(--rust)", "")
          + polyline("real_only_ppl", "var(--mark-1)", "")
          + annot
          + '<line x1="' + pl + '" y1="' + (pt + ph) + '" x2="' + (pl + pw) + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>'
          + '<line x1="' + pl + '" y1="' + pt + '" x2="' + pl + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>'
          + '<text x="' + (pl + pw / 2).toFixed(1) + '" y="' + (h - 8) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Recursive Training Generation (Lower Perplexity = Stronger Generalization)</text>'
          + '</svg>';
      }}

      function renderFunnelSvg(sim) {{
        var w = 720, h = 320, pl = 166, pr = 118, pt = 40, pb = 44;
        var pw = w - pl - pr, ph = h - pt - pb;
        var stages = sim.funnel_stages;
        var maxT = 1.0;
        for (var i = 0; i < stages.length; i++) maxT = Math.max(maxT, stages[i].tokens_t);
        function sx(t) {{ return pl + (clamp(t, 0, maxT) / maxT) * pw; }}

        var gridX = "";
        for (var j = 0; j < 5; j++) {{
          var xv = (maxT / 4.0) * j;
          var xp = sx(xv);
          gridX += '<line x1="' + xp.toFixed(1) + '" y1="' + pt + '" x2="' + xp.toFixed(1) + '" y2="' + (pt + ph) + '" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
            + '<text x="' + xp.toFixed(1) + '" y="' + (pt + ph + 16) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">' + xv.toFixed(1) + 'T</text>';
        }}

        var colors = ["var(--mark-2)", "var(--mark-1)", "var(--peach)", "var(--rust)", "var(--rust-dark)"];
        var rowSlot = ph / Math.max(1, stages.length);
        var barH = Math.min(28.0, rowSlot - 14.0);
        var bars = "";
        for (var k = 0; k < stages.length; k++) {{
          var st = stages[k];
          var cy = pt + k * rowSlot + rowSlot / 2.0;
          var by = cy - barH / 2.0;
          var bw = Math.max(4.0, sx(st.tokens_t) - pl);
          bars += '<text x="' + (pl - 10) + '" y="' + (cy - 1).toFixed(1) + '" text-anchor="end" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">' + escHtml(st.label) + '</text>'
            + '<text x="' + (pl - 10) + '" y="' + (cy + 11).toFixed(1) + '" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="9.5">' + escHtml(st.note) + '</text>'
            + '<rect x="' + pl.toFixed(1) + '" y="' + by.toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + barH.toFixed(1) + '" rx="4" fill="' + colors[k % colors.length] + '" stroke="var(--sand)" stroke-width="0.6"/>'
            + '<text x="' + Math.min(w - 6, pl + bw + 8).toFixed(1) + '" y="' + (cy + 4).toFixed(1) + '" text-anchor="start" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="600">' + st.tokens_t.toFixed(2) + 'T (' + st.pct_of_raw.toFixed(1) + '%)</text>';
        }}
        var header = '<text x="' + pl + '" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">Token Volume Funnel (Trillions of Tokens &middot; % of Raw Corpus)</text>';
        return '<svg class="sd-svg" id="dc-svg-funnel" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="Data curation and distillation token funnel">'
          + '<rect x="0" y="0" width="' + w + '" height="' + h + '" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
          + header + gridX + bars
          + '<line x1="' + pl + '" y1="' + (pt + ph) + '" x2="' + (pl + pw) + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>'
          + '<line x1="' + pl + '" y1="' + pt + '" x2="' + pl + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>'
          + '<text x="' + (pl + pw / 2).toFixed(1) + '" y="' + (h - 8) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Curation Pipeline Yield: Raw Crawl &rarr; Dedup &rarr; Toxicity/PII Clean &rarr; Synthetic Blend &rarr; Student Budget</text>'
          + '</svg>';
      }}

      function readConfig() {{
        return {{
          corpus: state.corpus,
          dedup_method: state.dedup_method,
          distillation_pair: state.distillation_pair,
          raw_tokens_t: parseFloat(document.getElementById("dc-raw").value),
          jaccard_threshold: parseFloat(document.getElementById("dc-jaccard").value),
          toxicity_strictness: parseFloat(document.getElementById("dc-tox").value),
          pii_strictness: parseFloat(document.getElementById("dc-pii").value),
          synthetic_ratio_pct: parseFloat(document.getElementById("dc-synth").value),
          distillation_temp: parseFloat(document.getElementById("dc-temp").value),
          student_token_budget_b: parseFloat(document.getElementById("dc-budget").value),
          generations: parseInt(document.getElementById("dc-gens").value, 10),
        }};
      }}

      function syncLabels(cfg) {{
        document.getElementById("dc-raw-val").textContent = cfg.raw_tokens_t.toFixed(1) + "T";
        document.getElementById("dc-jaccard-val").textContent = cfg.jaccard_threshold.toFixed(2);
        document.getElementById("dc-tox-val").textContent = cfg.toxicity_strictness.toFixed(2);
        document.getElementById("dc-pii-val").textContent = cfg.pii_strictness.toFixed(2);
        document.getElementById("dc-synth-val").textContent = cfg.synthetic_ratio_pct.toFixed(0) + "%";
        document.getElementById("dc-temp-val").textContent = cfg.distillation_temp.toFixed(1);
        document.getElementById("dc-budget-val").textContent = cfg.student_token_budget_b.toFixed(0) + "B";
        document.getElementById("dc-gens-val").textContent = String(cfg.generations);
      }}

      function applyResult(sim) {{
        var d = sim.dedup, f = sim.filtering, dist = sim.distillation, cs = sim.collapse_summary;
        var banner = document.getElementById("dc-status-banner");
        banner.className = "dc-banner " + (cs.verdict === "STABLE_CURATED_MIX" ? "dc-banner--ok" : "dc-banner--warn");
        banner.innerHTML = "<strong>" + escHtml(cs.verdict_label) + "</strong> on " + escHtml(sim.corpus.name)
          + ": Clean real yield " + f.overall_clean_yield_pct.toFixed(1) + "% (" + f.clean_real_tokens_t.toFixed(2)
          + "T kept), student score " + dist.student_score.toFixed(1) + " (" + dist.teacher_retention_pct.toFixed(1)
          + "% of teacher), Gen-" + cs.generations + " Mixed PPL " + cs.final_mixed_ppl.toFixed(1)
          + " vs. Pure Synthetic " + cs.final_pure_synthetic_ppl.toFixed(1) + ".";

        document.getElementById("dc-m-yield").textContent = f.overall_clean_yield_pct.toFixed(1) + "%";
        document.getElementById("dc-m-yield-sub").textContent = f.clean_real_tokens_t.toFixed(2) + "T / " + d.raw_tokens_t.toFixed(1) + "T kept";
        document.getElementById("dc-m-density").textContent = d.unique_info_density.toFixed(1) + "/100";
        document.getElementById("dc-m-density-sub").textContent = "Dedup removed " + d.total_dedup_removal_pct.toFixed(1) + "%";
        document.getElementById("dc-m-score").textContent = dist.student_score.toFixed(1);
        document.getElementById("dc-m-score-sub").textContent = "Loss " + dist.student_loss.toFixed(3) + " · " + dist.teacher_retention_pct.toFixed(1) + "% teacher";
        document.getElementById("dc-m-res").textContent = "Tox " + f.residual_toxicity_pct.toFixed(2) + "%";
        document.getElementById("dc-m-res-sub").textContent = "PII " + f.residual_pii_pct.toFixed(2) + "% · FP loss " + f.false_positive_loss_pct.toFixed(1) + "%";
        document.getElementById("dc-m-mixed").textContent = cs.final_mixed_ppl.toFixed(1);
        document.getElementById("dc-m-mixed-sub").textContent = "Tail variance " + cs.final_mixed_tail_var_pct.toFixed(1) + "%";
        document.getElementById("dc-m-pure").textContent = cs.final_pure_synthetic_ppl.toFixed(1) + " PPL";
        document.getElementById("dc-m-pure-sub").textContent = cs.pure_collapse_ratio.toFixed(1) + "x Gen-1 · Cost " + fmtUsdCompact(dist.total_pipeline_cost_usd);

        document.getElementById("dc-collapse-chart").innerHTML = renderCollapseSvg(sim);
        document.getElementById("dc-funnel-chart").innerHTML = renderFunnelSvg(sim);
      }}

      function runUpdate() {{
        var cfg = readConfig();
        syncLabels(cfg);
        if (liveMode) {{
          fetch("/api/data-curation/simulate", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(cfg),
          }})
            .then(function (r) {{ return r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status)); }})
            .then(function (res) {{ applyResult(res); }})
            .catch(function () {{ applyResult(simulateDataCurationStatic(cfg)); }});
        }} else {{
          applyResult(simulateDataCurationStatic(cfg));
        }}
      }}

      function wireGroup(selector, attr, onSelect) {{
        var btns = document.querySelectorAll(selector);
        for (var i = 0; i < btns.length; i++) {{
          btns[i].addEventListener("click", function (ev) {{
            var target = ev.currentTarget;
            var val = target.getAttribute(attr);
            for (var j = 0; j < btns.length; j++) btns[j].classList.remove("dc-btn--primary");
            target.classList.add("dc-btn--primary");
            onSelect(val);
            runUpdate();
          }});
        }}
      }}

      wireGroup("[data-corpus]", "data-corpus", function (cid) {{
        state.corpus = cid;
        if (CORPORA[cid]) {{
          document.getElementById("dc-raw").value = String(CORPORA[cid].default_raw_tokens_t);
        }}
      }});
      wireGroup("[data-dedup]", "data-dedup", function (did) {{ state.dedup_method = did; }});
      wireGroup("[data-pair]", "data-pair", function (pid) {{ state.distillation_pair = pid; }});

      var sliders = ["dc-raw", "dc-jaccard", "dc-tox", "dc-pii", "dc-synth", "dc-temp", "dc-budget", "dc-gens"];
      for (var s = 0; s < sliders.length; s++) {{
        var el = document.getElementById(sliders[s]);
        if (el) {{
          el.addEventListener("input", runUpdate);
          el.addEventListener("change", runUpdate);
        }}
      }}

      fetch("runtime-mode.json")
        .then(function (r) {{ return r.ok ? r.json() : null; }})
        .then(function (d) {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          var badge = document.getElementById("dc-mode-badge");
          if (badge) badge.textContent = liveMode ? "LIVE API" : "STATIC JS";
        }})
        .catch(function () {{
          liveMode = false;
          var badge = document.getElementById("dc-mode-badge");
          if (badge) badge.textContent = "STATIC JS";
        }});
    }})();
    </script>
    """

    return page_shell(
        "Synthetic Data, Deduplication & Distillation Collapse Lab",
        "data-curation-lab",
        body,
        extra_style=extra_style,
    )
