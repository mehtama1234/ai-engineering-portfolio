"""Self-contained Vector DB & ANN Index Internals Lab page generator.

Renders site/ann-index-lab.html via scripts/build_site.py:page_shell with:
- Everyday Mental Model callout in plain language
- 2 server-rendered + live JS-updated inline theme-aware SVGs:
    1) Recall@10 vs. QPS Pareto Frontier (Flat, HNSW, IVF-PQ, DiskANN/Vamana)
    2) Metadata Pre-Filtering vs. Post-Filtering Selectivity Collapse Curve (1%..100%)
- Interactive controls & presets across 1M..100M 1536-d vectors
- Dual-mode runtime: fetch("runtime-mode.json") -> POST /api/ann-index/simulate
  with zero-404 Python-parity static JS fallback
- Zero external CDN assets, zero hardcoded hex colors, zero banned cliches.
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
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

from ai_jobs.ann_index_lab import (
    DEFAULT_CONFIG,
    FILTER_MODE_CATALOG,
    INDEX_FAMILY_CATALOG,
    RAW_BYTES_PER_VECTOR,
    SCALE_POINTS_M,
    SELECTIVITY_SWEEP_PCT,
    VALID_SUBQUANTIZERS,
    VECTOR_DIM,
    load_or_run_receipt,
    simulate_ann_index,
)


def _esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _render_pareto_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware Recall@10 vs. QPS (log10) Pareto Frontier SVG."""
    w, h = 720, 300
    pl, pr, pt, pb = 62, 24, 34, 48
    pw = w - pl - pr
    ph = h - pt - pb

    points = sim.get("pareto_frontier") or []
    qps_vals = [max(float(p["qps"]), 1.0) for p in points] + [max(float(sim["metrics"]["qps"]), 1.0)]
    min_log = math.floor(math.log10(max(1.0, min(qps_vals))))
    max_log = max(min_log + 2, math.ceil(math.log10(max(100.0, max(qps_vals)))))

    def sx(qps: float) -> float:
        lv = math.log10(max(1.0, qps))
        frac = (lv - min_log) / max(float(max_log - min_log), 1.0)
        return pl + max(0.0, min(1.0, frac)) * pw

    def sy(rec: float) -> float:
        frac = max(0.0, min(100.0, rec)) / 100.0
        return pt + ph - frac * ph

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="ann-svg-pareto" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="Recall at 10 versus QPS Pareto frontier across Flat, HNSW, IVF-PQ, and DiskANN">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
    ]

    # Horizontal gridlines (Recall 0..100%)
    for rtick in (0, 25, 50, 75, 100):
        yy = sy(float(rtick))
        parts.append(
            f'<line x1="{pl}" y1="{yy:.1f}" x2="{w - pr}" y2="{yy:.1f}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{pl - 8}" y="{yy + 4:.1f}" text-anchor="end" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{rtick}%</text>'
        )

    # Vertical gridlines (log10 QPS ticks)
    for exp in range(int(min_log), int(max_log) + 1):
        val = 10 ** exp
        xx = sx(float(val))
        parts.append(
            f'<line x1="{xx:.1f}" y1="{pt}" x2="{xx:.1f}" y2="{pt + ph}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        lbl = f"{val:,}" if val < 10000 else f"{val // 1000}k"
        parts.append(
            f'<text x="{xx:.1f}" y="{pt + ph + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{lbl}</text>'
        )

    # Axes
    parts.append(
        f'<line x1="{pl}" y1="{pt}" x2="{pl}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
    )
    parts.append(
        f'<line x1="{pl}" y1="{pt + ph}" x2="{w - pr}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
    )

    series_meta = [
        ("hnsw", "HNSW (ef sweep)", "var(--rust)", ""),
        ("ivf_pq", "IVF-PQ (nprobe sweep)", "var(--mark-1)", "6 3"),
        ("diskann", "DiskANN (beam sweep)", "var(--mark-2)", "2 2"),
    ]

    for fam_id, _label, color, dash in series_meta:
        fam_pts = [p for p in points if p["index_family"] == fam_id]
        if not fam_pts:
            continue
        poly = " ".join(f"{sx(float(p['qps'])):.1f},{sy(float(p['recall_at_10_pct'])):.1f}" for p in fam_pts)
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(
            f'<polyline fill="none" stroke="{color}" stroke-width="2.4"{dash_attr} points="{poly}"/>'
        )
        for p in fam_pts:
            cx, cy = sx(float(p["qps"])), sy(float(p["recall_at_10_pct"]))
            parts.append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="3.6" fill="{color}" stroke="var(--paper)" stroke-width="1.2">'
                f'<title>{_esc(p["family_label"])} {_esc(p["knob_label"])}: '
                f'{p["recall_at_10_pct"]:.1f}% Recall@10, {p["qps"]:.0f} QPS</title></circle>'
            )

    # Flat exact point
    for p in points:
        if p["index_family"] == "flat":
            fx, fy = sx(float(p["qps"])), sy(float(p["recall_at_10_pct"]))
            parts.append(
                f'<rect x="{fx - 5:.1f}" y="{fy - 5:.1f}" width="10" height="10" '
                f'fill="var(--hold)" stroke="var(--paper)" stroke-width="1.5">'
                f'<title>Flat Brute-Force: {p["recall_at_10_pct"]:.1f}% Recall@10, {p["qps"]:.1f} QPS</title></rect>'
            )

    # Current active operating point
    cur_x = sx(float(sim["metrics"]["qps"]))
    cur_y = sy(float(sim["metrics"]["recall_at_10_pct"]))
    parts.append(
        f'<circle cx="{cur_x:.1f}" cy="{cur_y:.1f}" r="8" fill="none" stroke="var(--rust)" stroke-width="2.2"/>'
    )
    parts.append(
        f'<circle cx="{cur_x:.1f}" cy="{cur_y:.1f}" r="3.5" fill="var(--rust)"/>'
    )

    # Legend (top strip)
    legend_items = [
        ("HNSW", "var(--rust)", ""),
        ("IVF-PQ", "var(--mark-1)", "6 3"),
        ("DiskANN", "var(--mark-2)", "2 2"),
        ("Flat (Exact)", "var(--hold)", ""),
    ]
    lx = pl + 6
    for lbl, col, dash in legend_items:
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(
            f'<line x1="{lx}" y1="17" x2="{lx + 18}" y2="17" stroke="{col}" stroke-width="2.6"{dash_attr}/>'
        )
        parts.append(
            f'<text x="{lx + 24}" y="21" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">{_esc(lbl)}</text>'
        )
        lx += 118

    # Axis titles
    parts.append(
        f'<text x="{pl + pw / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Throughput (Queries Per Second, log10 scale)</text>'
    )
    parts.append(
        f'<text x="16" y="{pt + ph / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 16 {pt + ph / 2:.1f})" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Recall@10 (%)</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _render_selectivity_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware Pre-Filter vs. Post-Filter Selectivity Collapse SVG."""
    w, h = 720, 285
    pl, pr, pt, pb = 62, 24, 34, 48
    pw = w - pl - pr
    ph = h - pt - pb

    curve = sim.get("selectivity_curve") or []
    active_sel = float(sim["config"]["filter_selectivity_pct"])

    def sx(sel_pct: float) -> float:
        frac = max(0.0, min(100.0, sel_pct)) / 100.0
        return pl + frac * pw

    def sy(rec: float) -> float:
        frac = max(0.0, min(100.0, rec)) / 100.0
        return pt + ph - frac * ph

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="ann-svg-selectivity" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="Metadata pre-filtering versus post-filtering selectivity collapse curve from 1 to 100 percent">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
    ]

    # Gridlines
    for rtick in (0, 25, 50, 75, 100):
        yy = sy(float(rtick))
        parts.append(
            f'<line x1="{pl}" y1="{yy:.1f}" x2="{w - pr}" y2="{yy:.1f}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{pl - 8}" y="{yy + 4:.1f}" text-anchor="end" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{rtick}%</text>'
        )

    for stick in (1, 10, 25, 50, 75, 100):
        xx = sx(float(stick))
        parts.append(
            f'<line x1="{xx:.1f}" y1="{pt}" x2="{xx:.1f}" y2="{pt + ph}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{xx:.1f}" y="{pt + ph + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{stick}%</text>'
        )

    # Axes
    parts.append(
        f'<line x1="{pl}" y1="{pt}" x2="{pl}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
    )
    parts.append(
        f'<line x1="{pl}" y1="{pt + ph}" x2="{w - pr}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
    )

    if curve:
        pre_pts = " ".join(
            f"{sx(float(p['selectivity_pct'])):.1f},{sy(float(p['pre_filter_recall_pct'])):.1f}"
            for p in curve
        )
        post_pts = " ".join(
            f"{sx(float(p['selectivity_pct'])):.1f},{sy(float(p['post_filter_recall_pct'])):.1f}"
            for p in curve
        )
        parts.append(
            f'<polyline fill="none" stroke="var(--rust)" stroke-width="2.6" points="{pre_pts}"/>'
        )
        parts.append(
            f'<polyline fill="none" stroke="var(--hold)" stroke-width="2.6" stroke-dasharray="6 4" points="{post_pts}"/>'
        )
        for p in curve:
            xx = sx(float(p["selectivity_pct"]))
            y_pre = sy(float(p["pre_filter_recall_pct"]))
            y_post = sy(float(p["post_filter_recall_pct"]))
            parts.append(
                f'<circle cx="{xx:.1f}" cy="{y_pre:.1f}" r="3.4" fill="var(--rust)" stroke="var(--paper)" stroke-width="1.1">'
                f'<title>{p["selectivity_pct"]:.0f}% selectivity — Pre-Filter: {p["pre_filter_recall_pct"]:.1f}% Recall@10</title></circle>'
            )
            parts.append(
                f'<circle cx="{xx:.1f}" cy="{y_post:.1f}" r="3.4" fill="var(--hold)" stroke="var(--paper)" stroke-width="1.1">'
                f'<title>{p["selectivity_pct"]:.0f}% selectivity — Post-Filter: {p["post_filter_recall_pct"]:.1f}% Recall@10</title></circle>'
            )

    # Active selectivity marker
    ax = sx(active_sel)
    parts.append(
        f'<line x1="{ax:.1f}" y1="{pt}" x2="{ax:.1f}" y2="{pt + ph}" '
        f'stroke="var(--mark-1)" stroke-width="1.4" stroke-dasharray="3 3"/>'
    )

    # Legend
    parts.append(f'<line x1="{pl + 6}" y1="17" x2="{pl + 26}" y2="17" stroke="var(--rust)" stroke-width="2.6"/>')
    parts.append(
        f'<text x="{pl + 32}" y="21" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">'
        f'Pre-Filtering (Bitmap-Guided)</text>'
    )
    parts.append(
        f'<line x1="{pl + 230}" y1="17" x2="{pl + 250}" y2="17" stroke="var(--hold)" stroke-width="2.6" stroke-dasharray="6 4"/>'
    )
    parts.append(
        f'<text x="{pl + 256}" y="21" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">'
        f'Naive Post-Filtering (Selectivity Collapse)</text>'
    )

    # Axis titles
    parts.append(
        f'<text x="{pl + pw / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Metadata Filter Selectivity (% of Vectors Matching Filter: 1% to 100%)</text>'
    )
    parts.append(
        f'<text x="16" y="{pt + ph / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 16 {pt + ph / 2:.1f})" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Recall@10 (%)</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def build_ann_index_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the self-contained Vector DB & ANN Index Internals Lab page."""
    receipt_data = receipt if receipt is not None else load_or_run_receipt()
    default_sim = receipt_data.get("default_simulation") or simulate_ann_index(DEFAULT_CONFIG)
    benchmarks = receipt_data.get("family_benchmarks") or []
    invariants = receipt_data.get("invariants") or []
    inv_passed = int(receipt_data.get("invariants_passed", 0))
    inv_total = int(receipt_data.get("invariants_total", 8))
    receipt_sha = str(receipt_data.get("receipt_sha256", "unverified"))

    payload_json_safe = json.dumps(
        {
            "index_families": INDEX_FAMILY_CATALOG,
            "filter_modes": FILTER_MODE_CATALOG,
            "vector_dim": VECTOR_DIM,
            "raw_bytes_per_vector": RAW_BYTES_PER_VECTOR,
            "scale_points_m": list(SCALE_POINTS_M),
            "selectivity_sweep_pct": list(SELECTIVITY_SWEEP_PCT),
            "valid_subquantizers": list(VALID_SUBQUANTIZERS),
            "default_config": DEFAULT_CONFIG,
        }
    ).replace("</", "<\\/")

    preset_defs = [
        ("hnsw_10m", "HNSW 10M (Balanced)", {"index_family": "hnsw", "num_vectors_m": 10.0, "hnsw_m": 32, "ef_search": 128, "filter_mode": "pre_filter", "filter_selectivity_pct": 10.0}),
        ("ivf_pq_10m", "IVF-PQ 10M (50x RAM Cut)", {"index_family": "ivf_pq", "num_vectors_m": 10.0, "ivf_nlist": 4096, "ivf_nprobe": 64, "pq_subquantizers": 96, "filter_mode": "pre_filter", "filter_selectivity_pct": 100.0}),
        ("diskann_100m", "DiskANN 100M (NVMe SSD)", {"index_family": "diskann", "num_vectors_m": 100.0, "vamana_r": 64, "diskann_beam_width": 64, "pq_subquantizers": 96, "filter_mode": "pre_filter", "filter_selectivity_pct": 100.0}),
        ("flat_10m", "Flat 10M (Exact Scan)", {"index_family": "flat", "num_vectors_m": 10.0, "filter_mode": "pre_filter", "filter_selectivity_pct": 100.0}),
        ("post_collapse", "Post-Filter Collapse (1%)", {"index_family": "hnsw", "num_vectors_m": 10.0, "hnsw_m": 32, "ef_search": 128, "filter_mode": "post_filter", "filter_selectivity_pct": 1.0}),
        ("pre_rescue", "Pre-Filter Rescue (1%)", {"index_family": "hnsw", "num_vectors_m": 10.0, "hnsw_m": 32, "ef_search": 128, "filter_mode": "pre_filter", "filter_selectivity_pct": 1.0}),
    ]
    preset_buttons = "".join(
        f'<button type="button" class="ann-btn{" ann-btn--primary" if pid == "hnsw_10m" else ""}" '
        f'data-preset="{_esc(pid)}">{_esc(lbl)}</button>'
        for pid, lbl, _cfg in preset_defs
    )
    presets_json_safe = json.dumps({pid: cfg for pid, _lbl, cfg in preset_defs}).replace("</", "<\\/")

    family_options = "".join(
        f'<option value="{_esc(fid)}"{" selected" if fid == DEFAULT_CONFIG["index_family"] else ""}>{_esc(f["name"])}</option>'
        for fid, f in INDEX_FAMILY_CATALOG.items()
    )
    filter_options = "".join(
        f'<option value="{_esc(mid)}"{" selected" if mid == DEFAULT_CONFIG["filter_mode"] else ""}>{_esc(m["name"])}</option>'
        for mid, m in FILTER_MODE_CATALOG.items()
    )
    nlist_options = "".join(
        f'<option value="{v}"{" selected" if v == DEFAULT_CONFIG["ivf_nlist"] else ""}>{v:,} lists</option>'
        for v in (256, 1024, 4096, 16384, 65536)
    )
    pq_options = "".join(
        f'<option value="{v}"{" selected" if v == DEFAULT_CONFIG["pq_subquantizers"] else ""}>m = {v} ({v} B/vec)</option>'
        for v in (16, 32, 48, 64, 96, 128, 192, 256, 384)
    )

    bench_rows = "".join(
        f"<tr>"
        f"<td><strong>{_esc(b['name'])}</strong></td>"
        f"<td>{b['recall_at_10_pct']:.1f}%</td>"
        f"<td>{b['qps']:,.0f}</td>"
        f"<td>{b['p95_latency_ms']:.2f} ms</td>"
        f"<td><strong>{b['ram_footprint_gb']:.2f} GB</strong></td>"
        f"<td>{b['ssd_footprint_gb']:.2f} GB</td>"
        f"<td>{b['ram_compression_ratio']:.1f}x</td>"
        f"<td>{b['build_time_minutes']:.1f} min ({b['build_time_hours']:.2f} h)</td>"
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

    initial_pareto_svg = _render_pareto_svg(default_sim)
    initial_sel_svg = _render_selectivity_svg(default_sim)
    m = default_sim["metrics"]
    v = default_sim["verdict"]
    banner_cls = "ann-banner--warn" if v["status"] == "warn" else "ann-banner--ok"

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .ann-wrap, .ann-wrap * { box-sizing:border-box; }
    .ann-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .ann-presets { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
    .ann-btn { display:inline-block; padding:9px 13px; border-radius:var(--radius-mark); font:600 12px/1.15 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .ann-btn:hover { border-color:var(--rust); }
    .ann-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .ann-btn--primary:hover { opacity:0.92; }
    .ann-workbench { display:grid; grid-template-columns:minmax(0,0.95fr) minmax(0,1.25fr); gap:16px; align-items:start; }
    .ann-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .ann-panel h3 { margin:0 0 10px; font:600 15px/1.3 var(--font-display); color:var(--ink); }
    .ann-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .ann-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .ann-field--full { grid-column:1 / -1; }
    .ann-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .ann-label strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .ann-select { width:100%; max-width:100%; padding:7px 9px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); font:500 13px/1.25 var(--font-body); }
    .ann-range { width:100%; max-width:100%; accent-color:var(--rust); cursor:pointer; }
    .ann-banner { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--line); font-size:14px; line-height:1.45; color:var(--ink); margin-bottom:12px; }
    .ann-banner--ok { border-left:4px solid var(--rust); background:var(--peach-soft); }
    .ann-banner--warn { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .ann-metrics { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .ann-metric { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .ann-metric__k { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .ann-metric__v { font:700 15.5px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:3px; overflow-wrap:anywhere; }
    .ann-metric__sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .ann-charts { display:grid; grid-template-columns:1fr; gap:14px; margin-top:14px; }
    .ann-chart-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px; min-width:0; }
    .ann-chart-card h3 { margin:0 0 8px; font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .ann-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:8px 0 0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    @media (max-width:860px) {
      .ann-workbench { grid-template-columns:1fr; }
    }
    @media (max-width:640px) {
      .ann-controls, .ann-metrics { grid-template-columns:1fr; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Vector DB &amp; ANN Index Internals</span>
            <span class="ev-pill">1M..100M Vectors &middot; 1536-d FP32</span>
          </div>
          <h1>Vector DB &amp; ANN Index Internals Lab</h1>
          <p class="sd-hero__ans">Compare Flat Brute-Force, HNSW, IVF-PQ, and DiskANN/Vamana across 1M to 100M 1536-dimensional embeddings. Measure Recall@10, QPS, p95 latency, RAM vs. NVMe SSD footprint, build time, and why naive post-filtering collapses at low metadata selectivity.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#ann-index-lab">Launch Simulator</a>
            <a class="sd-btn" href="rag-lab.html">Hybrid RAG Lab</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>1M..100M</strong><span>1536-d Vector Scale</span></div>
          <div class="sd-stat"><strong id="ann-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{inv_passed}/{inv_total} Pass</strong><span>CI Physics Invariants</span></div>
          <div class="sd-stat"><strong><code>{_esc(receipt_sha[:10])}</code></strong><span>Receipt SHA-256</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap ann-wrap" id="ann-index-lab">
      <section class="sd-sec">
        <div class="sd-card" style="border-left:4px solid var(--rust);">
          <div class="ev-pills"><span class="ev-pill ev-pill--rust">Everyday Mental Model</span></div>
          <h3>Searching 10 Million Books Without Reading Every Shelf</h3>
          <p>Imagine finding the 10 books most similar to a question inside a 10-million-book library. <strong>Flat Brute-Force</strong> walks every aisle and checks every spine: 100% accurate, but far too slow for live traffic. <strong>HNSW</strong> builds a fast expressway map of cross-linked bookmarks in RAM: sub-10 ms searches with 95%+ accuracy, yet it needs a huge desk (67 GB RAM for 10M vectors). <strong>IVF-PQ</strong> sorts books into numbered rooms (<code>nlist</code>) and summarizes each book onto a tiny 96-byte index card, shrinking RAM by 50x+ at the cost of some fine detail. <strong>DiskANN / Vamana</strong> keeps those tiny index cards in RAM to navigate while pulling full books from fast NVMe SSD drawers only for the final shortlist, serving 100M vectors on a single server.</p>
          <p class="sd-strip" style="margin-top:6px;"><strong>Plain Rule:</strong> Never use naive post-filtering when a metadata filter matches under 10% of rows. Fetching the top 40 books first and then keeping only the 1% matching a tenant ID leaves almost zero survivors; check the tenant bitmap <em>during</em> graph traversal (pre-filtering) instead.</p>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Interactive ANN Index &amp; Metadata Filtering Workbench</h2>
        <p class="sd-lead" id="ann-mode-note">Detecting runtime mode...</p>

        <div class="ann-presets" role="group" aria-label="ANN index presets">
          {preset_buttons}
        </div>

        <div class="ann-workbench">
          <div class="ann-panel">
            <h3>Index Family, Scale &amp; Filtering Knobs</h3>
            <div class="ann-controls">
              <label class="ann-field ann-field--full">
                <span class="ann-label">ANN Index Family</span>
                <select id="ann-family" class="ann-select">{family_options}</select>
              </label>
              <label class="ann-field ann-field--full">
                <span class="ann-label">Metadata Filtering Strategy</span>
                <select id="ann-filter-mode" class="ann-select">{filter_options}</select>
              </label>
              <label class="ann-field ann-field--full">
                <span class="ann-label">Corpus Size (1536-d Vectors) <strong id="ann-val-scale">{DEFAULT_CONFIG["num_vectors_m"]:.0f}M</strong></span>
                <input id="ann-scale" class="ann-range" type="range" min="1" max="100" step="1" value="{int(DEFAULT_CONFIG['num_vectors_m'])}" />
              </label>
              <label class="ann-field ann-field--full">
                <span class="ann-label">Filter Selectivity (% Rows Matching) <strong id="ann-val-sel">{DEFAULT_CONFIG["filter_selectivity_pct"]:.0f}%</strong></span>
                <input id="ann-sel" class="ann-range" type="range" min="1" max="100" step="1" value="{int(DEFAULT_CONFIG['filter_selectivity_pct'])}" />
              </label>
              <label class="ann-field">
                <span class="ann-label">HNSW M (Edges) <strong id="ann-val-m">{DEFAULT_CONFIG["hnsw_m"]}</strong></span>
                <input id="ann-hnsw-m" class="ann-range" type="range" min="8" max="64" step="4" value="{DEFAULT_CONFIG['hnsw_m']}" />
              </label>
              <label class="ann-field">
                <span class="ann-label">HNSW ef_search <strong id="ann-val-ef">{DEFAULT_CONFIG["ef_search"]}</strong></span>
                <input id="ann-ef" class="ann-range" type="range" min="16" max="512" step="16" value="{DEFAULT_CONFIG['ef_search']}" />
              </label>
              <label class="ann-field">
                <span class="ann-label">IVF nlist (Cells)</span>
                <select id="ann-nlist" class="ann-select">{nlist_options}</select>
              </label>
              <label class="ann-field">
                <span class="ann-label">IVF nprobe <strong id="ann-val-nprobe">{DEFAULT_CONFIG["ivf_nprobe"]}</strong></span>
                <input id="ann-nprobe" class="ann-range" type="range" min="1" max="256" step="1" value="{DEFAULT_CONFIG['ivf_nprobe']}" />
              </label>
              <label class="ann-field">
                <span class="ann-label">PQ Subquantizers (m)</span>
                <select id="ann-pq-m" class="ann-select">{pq_options}</select>
              </label>
              <label class="ann-field">
                <span class="ann-label">DiskANN Degree R <strong id="ann-val-r">{DEFAULT_CONFIG["vamana_r"]}</strong></span>
                <input id="ann-vamana-r" class="ann-range" type="range" min="32" max="128" step="16" value="{DEFAULT_CONFIG['vamana_r']}" />
              </label>
              <label class="ann-field ann-field--full">
                <span class="ann-label">DiskANN Beam Width <strong id="ann-val-beam">{DEFAULT_CONFIG["diskann_beam_width"]}</strong></span>
                <input id="ann-beam" class="ann-range" type="range" min="16" max="256" step="16" value="{DEFAULT_CONFIG['diskann_beam_width']}" />
              </label>
            </div>
          </div>

          <div class="ann-panel">
            <h3>Live Operating Point &amp; Trade-Offs</h3>
            <div id="ann-banner" class="ann-banner {banner_cls}">{_esc(v["summary"])}</div>
            <div class="ann-metrics">
              <div class="ann-metric">
                <div class="ann-metric__k">Recall@10</div>
                <div class="ann-metric__v" id="ann-out-recall">{m["recall_at_10_pct"]:.1f}%</div>
                <div class="ann-metric__sub" id="ann-out-recall-sub">Base {m["base_recall_at_10_pct"]:.1f}% (-{m["recall_collapse_pct"]:.1f} pp)</div>
              </div>
              <div class="ann-metric">
                <div class="ann-metric__k">Throughput (QPS)</div>
                <div class="ann-metric__v" id="ann-out-qps">{m["qps"]:,.0f}</div>
                <div class="ann-metric__sub" id="ann-out-qps-sub">p50: {m["p50_latency_ms"]:.2f} ms</div>
              </div>
              <div class="ann-metric">
                <div class="ann-metric__k">p95 Latency</div>
                <div class="ann-metric__v" id="ann-out-p95">{m["p95_latency_ms"]:.2f} ms</div>
                <div class="ann-metric__sub" id="ann-out-nvme-sub">NVMe reads: {m["nvme_reads_per_query"]:.1f}/q</div>
              </div>
              <div class="ann-metric">
                <div class="ann-metric__k">RAM Footprint</div>
                <div class="ann-metric__v" id="ann-out-ram">{m["ram_footprint_gb"]:.2f} GB</div>
                <div class="ann-metric__sub" id="ann-out-comp-sub">{m["ram_compression_ratio"]:.1f}x vs raw FP32</div>
              </div>
              <div class="ann-metric">
                <div class="ann-metric__k">SSD Footprint</div>
                <div class="ann-metric__v" id="ann-out-ssd">{m["ssd_footprint_gb"]:.2f} GB</div>
                <div class="ann-metric__sub" id="ann-out-raw-sub">Raw FP32: {m["raw_dataset_gb"]:.1f} GB</div>
              </div>
              <div class="ann-metric">
                <div class="ann-metric__k">Index Build Time</div>
                <div class="ann-metric__v" id="ann-out-build">{m["build_time_minutes"]:.1f} min</div>
                <div class="ann-metric__sub" id="ann-out-build-sub">{m["build_time_hours"]:.2f} hours</div>
              </div>
            </div>

            <div class="ann-charts">
              <div class="ann-chart-card">
                <h3>Recall@10 vs. QPS Pareto Frontier (All 4 Index Families)</h3>
                <div id="ann-chart-pareto">{initial_pareto_svg}</div>
              </div>
              <div class="ann-chart-card">
                <h3>Metadata Pre-Filtering vs. Post-Filtering Selectivity Collapse (1%..100%)</h3>
                <div id="ann-chart-selectivity">{initial_sel_svg}</div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Reference Benchmark Matrix (10M 1536-d Vectors, Unfiltered)</h2>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>Index Family</th>
                <th>Recall@10</th>
                <th>QPS</th>
                <th>p95 Latency</th>
                <th>RAM (GB)</th>
                <th>SSD (GB)</th>
                <th>RAM Ratio</th>
                <th>Build Time</th>
              </tr>
            </thead>
            <tbody>{bench_rows}</tbody>
          </table>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Signed CI Verification Receipt</h2>
        <p class="sd-lead">Deterministic SHA-256 verification across all 4 ANN index families and 8 systems invariants. Digest: <code>{_esc(receipt_sha)}</code></p>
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
        <pre class="ann-pre">PYTHONPATH=src python3 -m ai_jobs.ann_index_lab --verify-all
PYTHONPATH=src python3 -m ai_jobs.ann_index_lab --verify-receipt experiments/results/ann_index_receipt.json</pre>
      </section>
    </main>

    <script>
    (function() {{
      const PAYLOAD = {payload_json_safe};
      const PRESETS = {presets_json_safe};
      const INDEX_FAMILY_CATALOG = PAYLOAD.index_families;
      const FILTER_MODE_CATALOG = PAYLOAD.filter_modes;
      const VECTOR_DIM = PAYLOAD.vector_dim;
      const RAW_BYTES_PER_VECTOR = PAYLOAD.raw_bytes_per_vector;
      const SELECTIVITY_SWEEP_PCT = PAYLOAD.selectivity_sweep_pct;
      const DEFAULT_CONFIG = PAYLOAD.default_config;

      let liveMode = false;

      function round2(v) {{
        return Math.round(Number(v) * 100) / 100;
      }}

      function round4(v) {{
        return Math.round(Number(v) * 10000) / 10000;
      }}

      function computeCoreMetrics(cfg) {{
        const fam = cfg.index_family;
        const numM = cfg.num_vectors_m;
        const nVecs = numM * 1000000.0;
        const rawGb = (nVecs * RAW_BYTES_PER_VECTOR) / 1000000000.0;
        const scaleLog = Math.log10(numM + 1.0);
        const log2N = Math.log2(nVecs);

        const hnswM = cfg.hnsw_m;
        const efSearch = cfg.ef_search;
        const ivfNlist = cfg.ivf_nlist;
        const ivfNprobe = cfg.ivf_nprobe;
        const pqM = cfg.pq_subquantizers;
        const vamanaR = cfg.vamana_r;
        const beamWidth = cfg.diskann_beam_width;
        const filterMode = cfg.filter_mode;
        const selPct = cfg.filter_selectivity_pct;
        const sel = selPct / 100.0;
        const topK = cfg.top_k;

        let ramGb = 0.0;
        let ssdGb = 0.0;
        let baseRecall = 0.0;
        let p50Ms = 0.0;
        let p95Ms = 0.0;
        let qps = 0.0;
        let buildTimeMin = 0.0;
        let compressionRatio = 1.0;
        let nvmeReads = 0.0;

        if (fam === "flat") {{
          ramGb = rawGb * 1.02;
          ssdGb = rawGb * 1.05;
          baseRecall = 1.0;
          const scanFrac = filterMode === "pre_filter" ? (0.03 + 0.97 * sel) : 1.0;
          p50Ms = (rawGb / 120.0) * 1000.0 * scanFrac + 0.40;
          p95Ms = p50Ms * 1.18;
          qps = (4.0 * 1000.0) / p50Ms;
          buildTimeMin = numM * 0.18;
          compressionRatio = 1.0;
        }} else if (fam === "hnsw") {{
          const graphBytes = (2.25 * hnswM * 4.0) + 16.0;
          ramGb = ((nVecs * (RAW_BYTES_PER_VECTOR + graphBytes)) / 1000000000.0) * 1.04;
          ssdGb = ramGb * 1.02;

          const effEf = efSearch / (1.0 + 0.18 * scaleLog);
          const mBoost = 1.0 - Math.exp(-hnswM / 14.0);
          baseRecall = Math.min(
            0.999,
            0.52 + 0.479 * (1.0 - Math.exp(-effEf / 38.0)) * (0.72 + 0.28 * mBoost)
          );

          const evals = efSearch * (1.2 + 0.42 * log2N) * (0.65 + 0.35 * (hnswM / 32.0));
          const baseP50 = evals * 0.0018 + 0.35;
          const filterLatMult = filterMode === "pre_filter"
            ? (1.0 + 0.95 * (Math.pow(1.0 / Math.max(sel, 0.01), 0.35) - 1.0))
            : 1.06;
          p50Ms = baseP50 * filterLatMult;
          p95Ms = p50Ms * 1.45;
          qps = (24.0 * 1000.0) / p50Ms;
          buildTimeMin = numM * (1.0 + 0.28 * scaleLog) * (hnswM / 32.0) * 6.5;
          compressionRatio = rawGb / ramGb;
        }} else if (fam === "ivf_pq") {{
          ramGb = ((nVecs * (pqM + 8.0) + (ivfNlist + 256.0) * RAW_BYTES_PER_VECTOR) / 1000000000.0) * 1.08;
          ssdGb = ramGb * 1.10 + rawGb * 0.15;

          const probeRatio = ivfNprobe / ivfNlist;
          const partitionRecall = 1.0 - Math.exp(
            -4.8 * Math.pow(probeRatio, 0.42) * Math.pow(ivfNlist, 0.12) / (1.0 + 0.08 * scaleLog)
          );
          const pqFidelity = 0.62 + 0.35 * (1.0 - Math.exp(-pqM / 48.0));
          baseRecall = Math.min(0.965, partitionRecall * pqFidelity);

          const coarseMs = ivfNlist * 0.00018;
          const scannedVecs = nVecs * probeRatio;
          const fineMs = scannedVecs * (pqM / 96.0) * 0.000008;
          if (filterMode === "pre_filter") {{
            p50Ms = 0.25 + coarseMs + fineMs * (0.35 + 0.65 * sel) + 0.15 * (1.0 - sel);
          }} else {{
            p50Ms = 0.25 + coarseMs + fineMs * 1.04;
          }}
          p95Ms = p50Ms * 1.28;
          qps = (28.0 * 1000.0) / p50Ms;
          buildTimeMin = numM * (2.1 + 0.00025 * ivfNlist) * (0.75 + 0.25 * (pqM / 96.0));
          compressionRatio = rawGb / ramGb;
        }} else {{
          ramGb = ((nVecs * (pqM + 12.0)) / 1000000000.0) * 1.12;
          ssdGb = ((nVecs * (RAW_BYTES_PER_VECTOR + vamanaR * 4.0 + 32.0)) / 1000000000.0) * 1.08;

          const effBeam = beamWidth / (1.0 + 0.16 * scaleLog);
          const rBoost = 1.0 - Math.exp(-vamanaR / 28.0);
          const pqNav = 0.88 + 0.12 * (1.0 - Math.exp(-pqM / 48.0));
          baseRecall = Math.min(
            0.995,
            0.55 + 0.445 * (1.0 - Math.exp(-effBeam / 24.0)) * (0.76 + 0.24 * rBoost) * pqNav
          );

          nvmeReads = Math.max(
            4.0,
            (beamWidth * 0.35 + 6.0 * scaleLog) * (0.88 + 0.12 * (vamanaR / 64.0))
          );
          const ioMs = (nvmeReads / 4.0) * 0.16 * 3.0;
          const pqNavMs = beamWidth * 0.012;
          const baseP50 = 0.45 + ioMs + pqNavMs;
          let filterLatMult = 1.05;
          if (filterMode === "pre_filter") {{
            filterLatMult = 1.0 + 0.70 * (Math.pow(1.0 / Math.max(sel, 0.01), 0.30) - 1.0);
            nvmeReads = nvmeReads * (1.0 + 0.45 * (Math.pow(1.0 / Math.max(sel, 0.01), 0.25) - 1.0));
          }}
          p50Ms = baseP50 * filterLatMult;
          p95Ms = p50Ms * 1.55;
          qps = Math.min(600000.0 / Math.max(nvmeReads, 1.0), (18.0 * 1000.0) / p50Ms);
          buildTimeMin = numM * (1.0 + 0.20 * scaleLog) * (vamanaR / 64.0) * 4.4;
          compressionRatio = rawGb / ramGb;
        }}

        const kFetch = Math.max(topK * 4, 40);
        let filterRecallFactor = 1.0;
        if (filterMode === "post_filter") {{
          const ratio = (kFetch * sel) / topK;
          const denom = 1.0 - Math.exp(-1.25 * (kFetch / topK));
          filterRecallFactor = Math.min(1.0, (1.0 - Math.exp(-1.25 * ratio)) / denom);
        }} else {{
          filterRecallFactor = fam === "flat" ? 1.0 : (1.0 - 0.055 * Math.pow(1.0 - sel, 2.4));
        }}

        const effectiveRecall = Math.min(1.0, baseRecall * filterRecallFactor);
        const recallCollapsePct = Math.max(0.0, (baseRecall - effectiveRecall) * 100.0);
        const expectedPostSurvivors = kFetch * sel;

        return {{
          raw_dataset_gb: round2(rawGb),
          base_recall_at_10_pct: round2(baseRecall * 100.0),
          recall_at_10_pct: round2(effectiveRecall * 100.0),
          recall_collapse_pct: round2(recallCollapsePct),
          filter_recall_factor: round4(filterRecallFactor),
          expected_post_survivors: round2(expectedPostSurvivors),
          qps: round2(qps),
          p50_latency_ms: round2(p50Ms),
          p95_latency_ms: round2(p95Ms),
          ram_footprint_gb: round2(ramGb),
          ssd_footprint_gb: round2(ssdGb),
          ram_compression_ratio: round2(compressionRatio),
          nvme_reads_per_query: round2(nvmeReads),
          build_time_minutes: round2(buildTimeMin),
          build_time_hours: round2(buildTimeMin / 60.0),
        }};
      }}

      function simulateAnnIndexStatic(rawCfg) {{
        const cfg = Object.assign({{}}, DEFAULT_CONFIG, rawCfg || {{}});
        if (cfg.ivf_nprobe > cfg.ivf_nlist) cfg.ivf_nprobe = cfg.ivf_nlist;
        const metrics = computeCoreMetrics(cfg);

        const pareto = [];
        const fm = computeCoreMetrics(Object.assign({{}}, cfg, {{ index_family: "flat" }}));
        pareto.push({{
          index_family: "flat",
          family_label: "Flat",
          knob_label: "Exact Scan",
          recall_at_10_pct: fm.recall_at_10_pct,
          qps: fm.qps,
          p95_latency_ms: fm.p95_latency_ms,
          ram_footprint_gb: fm.ram_footprint_gb,
        }});
        for (const ef of [16, 32, 64, 128, 256, 512]) {{
          const hm = computeCoreMetrics(Object.assign({{}}, cfg, {{ index_family: "hnsw", ef_search: ef }}));
          pareto.push({{
            index_family: "hnsw",
            family_label: "HNSW",
            knob_label: "ef=" + ef,
            recall_at_10_pct: hm.recall_at_10_pct,
            qps: hm.qps,
            p95_latency_ms: hm.p95_latency_ms,
            ram_footprint_gb: hm.ram_footprint_gb,
          }});
        }}
        for (const npVal of [4, 16, 64, 128, 256]) {{
          const effNp = Math.min(npVal, cfg.ivf_nlist);
          const im = computeCoreMetrics(Object.assign({{}}, cfg, {{ index_family: "ivf_pq", ivf_nprobe: effNp }}));
          pareto.push({{
            index_family: "ivf_pq",
            family_label: "IVF-PQ",
            knob_label: "nprobe=" + effNp,
            recall_at_10_pct: im.recall_at_10_pct,
            qps: im.qps,
            p95_latency_ms: im.p95_latency_ms,
            ram_footprint_gb: im.ram_footprint_gb,
          }});
        }}
        for (const bw of [16, 32, 64, 128, 256]) {{
          const dm = computeCoreMetrics(Object.assign({{}}, cfg, {{ index_family: "diskann", diskann_beam_width: bw }}));
          pareto.push({{
            index_family: "diskann",
            family_label: "DiskANN",
            knob_label: "beam=" + bw,
            recall_at_10_pct: dm.recall_at_10_pct,
            qps: dm.qps,
            p95_latency_ms: dm.p95_latency_ms,
            ram_footprint_gb: dm.ram_footprint_gb,
          }});
        }}

        const selCurve = SELECTIVITY_SWEEP_PCT.map(selPct => {{
          const pre = computeCoreMetrics(Object.assign({{}}, cfg, {{ filter_mode: "pre_filter", filter_selectivity_pct: selPct }}));
          const post = computeCoreMetrics(Object.assign({{}}, cfg, {{ filter_mode: "post_filter", filter_selectivity_pct: selPct }}));
          return {{
            selectivity_pct: round2(selPct),
            pre_filter_recall_pct: pre.recall_at_10_pct,
            post_filter_recall_pct: post.recall_at_10_pct,
            recall_gap_pct: round2(pre.recall_at_10_pct - post.recall_at_10_pct),
            pre_filter_p95_ms: pre.p95_latency_ms,
            post_filter_p95_ms: post.p95_latency_ms,
          }};
        }});

        let verdict;
        if (cfg.filter_mode === "post_filter" && metrics.recall_collapse_pct >= 20.0) {{
          verdict = {{
            status: "warn",
            bottleneck: "selectivity_collapse",
            summary: `Post-filtering selectivity collapse: at ${{cfg.filter_selectivity_pct.toFixed(0)}}% selectivity, only ~${{metrics.expected_post_survivors.toFixed(1)}} of 40 fetched candidates survive the filter, dropping Recall@10 to ${{metrics.recall_at_10_pct.toFixed(1)}}%. Switch to Pre-Filtering (bitmap-guided traversal).`,
          }};
        }} else if (metrics.ram_footprint_gb > 256.0) {{
          verdict = {{
            status: "warn",
            bottleneck: "ram_ceiling",
            summary: `Heavy DRAM footprint (${{metrics.ram_footprint_gb.toFixed(1)}} GB RAM for ${{cfg.num_vectors_m.toFixed(0)}}M 1536-d vectors). Consider DiskANN/Vamana (SSD-backed) or IVF-PQ compression to cut RAM by 10x-50x.`,
          }};
        }} else if (metrics.p95_latency_ms > 100.0) {{
          verdict = {{
            status: "warn",
            bottleneck: "latency_budget",
            summary: `p95 search latency (${{metrics.p95_latency_ms.toFixed(1)}} ms) exceeds interactive 100 ms SLO at ${{cfg.num_vectors_m.toFixed(0)}}M vectors. Move from linear scan to HNSW, IVF-PQ, or DiskANN/Vamana.`,
          }};
        }} else {{
          verdict = {{
            status: "ok",
            bottleneck: "balanced",
            summary: `Healthy ANN operating point: ${{metrics.recall_at_10_pct.toFixed(1)}}% Recall@10 at ${{metrics.qps.toFixed(0)}} QPS (${{metrics.p95_latency_ms.toFixed(2)}} ms p95) using ${{metrics.ram_footprint_gb.toFixed(2)}} GB RAM and ${{metrics.ssd_footprint_gb.toFixed(2)}} GB SSD.`,
          }};
        }}

        return {{
          config: cfg,
          index_family: INDEX_FAMILY_CATALOG[cfg.index_family],
          filter_mode: FILTER_MODE_CATALOG[cfg.filter_mode],
          vector_dim: VECTOR_DIM,
          metrics: metrics,
          verdict: verdict,
          pareto_frontier: pareto,
          selectivity_curve: selCurve,
          mode: "static_browser_simulator",
        }};
      }}

      function renderParetoSvg(sim) {{
        const w = 720, h = 300, pl = 62, pr = 24, pt = 34, pb = 48;
        const pw = w - pl - pr, ph = h - pt - pb;
        const pts = sim.pareto_frontier || [];
        const qVals = pts.map(p => Math.max(p.qps, 1)).concat([Math.max(sim.metrics.qps, 1)]);
        const minLog = Math.floor(Math.log10(Math.max(1, Math.min(...qVals))));
        const maxLog = Math.max(minLog + 2, Math.ceil(Math.log10(Math.max(100, Math.max(...qVals)))));
        const sx = q => pl + Math.max(0, Math.min(1, (Math.log10(Math.max(1, q)) - minLog) / Math.max(maxLog - minLog, 1))) * pw;
        const sy = r => pt + ph - (Math.max(0, Math.min(100, r)) / 100) * ph;

        const out = [
          `<svg class="sd-svg" id="ann-svg-pareto" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="Recall at 10 versus QPS Pareto frontier">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`
        ];
        for (const rt of [0, 25, 50, 75, 100]) {{
          const yy = sy(rt);
          out.push(`<line x1="${{pl}}" y1="${{yy.toFixed(1)}}" x2="${{w - pr}}" y2="${{yy.toFixed(1)}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{pl - 8}}" y="${{(yy + 4).toFixed(1)}}" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{rt}}%</text>`);
        }}
        for (let exp = minLog; exp <= maxLog; exp++) {{
          const val = Math.pow(10, exp);
          const xx = sx(val);
          out.push(`<line x1="${{xx.toFixed(1)}}" y1="${{pt}}" x2="${{xx.toFixed(1)}}" y2="${{pt + ph}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          const lbl = val < 10000 ? val.toLocaleString() : (Math.round(val / 1000) + "k");
          out.push(`<text x="${{xx.toFixed(1)}}" y="${{pt + ph + 16}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{lbl}}</text>`);
        }}
        out.push(`<line x1="${{pl}}" y1="${{pt}}" x2="${{pl}}" y2="${{pt + ph}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        out.push(`<line x1="${{pl}}" y1="${{pt + ph}}" x2="${{w - pr}}" y2="${{pt + ph}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);

        for (const [fid, col, dash] of [["hnsw", "var(--rust)", ""], ["ivf_pq", "var(--mark-1)", "6 3"], ["diskann", "var(--mark-2)", "2 2"]]) {{
          const fp = pts.filter(p => p.index_family === fid);
          if (!fp.length) continue;
          const poly = fp.map(p => `${{sx(p.qps).toFixed(1)}},${{sy(p.recall_at_10_pct).toFixed(1)}}`).join(" ");
          const da = dash ? ` stroke-dasharray="${{dash}}"` : "";
          out.push(`<polyline fill="none" stroke="${{col}}" stroke-width="2.4"${{da}} points="${{poly}}"/>`);
          for (const p of fp) {{
            out.push(`<circle cx="${{sx(p.qps).toFixed(1)}}" cy="${{sy(p.recall_at_10_pct).toFixed(1)}}" r="3.6" fill="${{col}}" stroke="var(--paper)" stroke-width="1.2"/>`);
          }}
        }}
        for (const p of pts.filter(x => x.index_family === "flat")) {{
          const fx = sx(p.qps), fy = sy(p.recall_at_10_pct);
          out.push(`<rect x="${{(fx - 5).toFixed(1)}}" y="${{(fy - 5).toFixed(1)}}" width="10" height="10" fill="var(--hold)" stroke="var(--paper)" stroke-width="1.5"/>`);
        }}
        const cx = sx(sim.metrics.qps), cy = sy(sim.metrics.recall_at_10_pct);
        out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="8" fill="none" stroke="var(--rust)" stroke-width="2.2"/>`);
        out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="3.5" fill="var(--rust)"/>`);

        let lx = pl + 6;
        for (const [lbl, col, dash] of [["HNSW", "var(--rust)", ""], ["IVF-PQ", "var(--mark-1)", "6 3"], ["DiskANN", "var(--mark-2)", "2 2"], ["Flat (Exact)", "var(--hold)", ""]]) {{
          const da = dash ? ` stroke-dasharray="${{dash}}"` : "";
          out.push(`<line x1="${{lx}}" y1="17" x2="${{lx + 18}}" y2="17" stroke="${{col}}" stroke-width="2.6"${{da}}/>`);
          out.push(`<text x="${{lx + 24}}" y="21" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">${{lbl}}</text>`);
          lx += 118;
        }}
        out.push(`<text x="${{(pl + pw / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Throughput (Queries Per Second, log10 scale)</text>`);
        out.push(`<text x="16" y="${{(pt + ph / 2).toFixed(1)}}" text-anchor="middle" transform="rotate(-90 16 ${{(pt + ph / 2).toFixed(1)}})" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Recall@10 (%)</text>`);
        out.push(`</svg>`);
        return out.join("");
      }}

      function renderSelectivitySvg(sim) {{
        const w = 720, h = 285, pl = 62, pr = 24, pt = 34, pb = 48;
        const pw = w - pl - pr, ph = h - pt - pb;
        const curve = sim.selectivity_curve || [];
        const sx = s => pl + (Math.max(0, Math.min(100, s)) / 100) * pw;
        const sy = r => pt + ph - (Math.max(0, Math.min(100, r)) / 100) * ph;

        const out = [
          `<svg class="sd-svg" id="ann-svg-selectivity" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="Metadata pre-filtering versus post-filtering selectivity collapse curve">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`
        ];
        for (const rt of [0, 25, 50, 75, 100]) {{
          const yy = sy(rt);
          out.push(`<line x1="${{pl}}" y1="${{yy.toFixed(1)}}" x2="${{w - pr}}" y2="${{yy.toFixed(1)}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{pl - 8}}" y="${{(yy + 4).toFixed(1)}}" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{rt}}%</text>`);
        }}
        for (const st of [1, 10, 25, 50, 75, 100]) {{
          const xx = sx(st);
          out.push(`<line x1="${{xx.toFixed(1)}}" y1="${{pt}}" x2="${{xx.toFixed(1)}}" y2="${{pt + ph}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{xx.toFixed(1)}}" y="${{pt + ph + 16}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{st}}%</text>`);
        }}
        out.push(`<line x1="${{pl}}" y1="${{pt}}" x2="${{pl}}" y2="${{pt + ph}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        out.push(`<line x1="${{pl}}" y1="${{pt + ph}}" x2="${{w - pr}}" y2="${{pt + ph}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);

        if (curve.length) {{
          const prePts = curve.map(p => `${{sx(p.selectivity_pct).toFixed(1)}},${{sy(p.pre_filter_recall_pct).toFixed(1)}}`).join(" ");
          const postPts = curve.map(p => `${{sx(p.selectivity_pct).toFixed(1)}},${{sy(p.post_filter_recall_pct).toFixed(1)}}`).join(" ");
          out.push(`<polyline fill="none" stroke="var(--rust)" stroke-width="2.6" points="${{prePts}}"/>`);
          out.push(`<polyline fill="none" stroke="var(--hold)" stroke-width="2.6" stroke-dasharray="6 4" points="${{postPts}}"/>`);
          for (const p of curve) {{
            const xx = sx(p.selectivity_pct);
            out.push(`<circle cx="${{xx.toFixed(1)}}" cy="${{sy(p.pre_filter_recall_pct).toFixed(1)}}" r="3.4" fill="var(--rust)" stroke="var(--paper)" stroke-width="1.1"/>`);
            out.push(`<circle cx="${{xx.toFixed(1)}}" cy="${{sy(p.post_filter_recall_pct).toFixed(1)}}" r="3.4" fill="var(--hold)" stroke="var(--paper)" stroke-width="1.1"/>`);
          }}
        }}
        const ax = sx(sim.config.filter_selectivity_pct);
        out.push(`<line x1="${{ax.toFixed(1)}}" y1="${{pt}}" x2="${{ax.toFixed(1)}}" y2="${{pt + ph}}" stroke="var(--mark-1)" stroke-width="1.4" stroke-dasharray="3 3"/>`);
        out.push(`<line x1="${{pl + 6}}" y1="17" x2="${{pl + 26}}" y2="17" stroke="var(--rust)" stroke-width="2.6"/>`);
        out.push(`<text x="${{pl + 32}}" y="21" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Pre-Filtering (Bitmap-Guided)</text>`);
        out.push(`<line x1="${{pl + 230}}" y1="17" x2="${{pl + 250}}" y2="17" stroke="var(--hold)" stroke-width="2.6" stroke-dasharray="6 4"/>`);
        out.push(`<text x="${{pl + 256}}" y="21" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Naive Post-Filtering (Selectivity Collapse)</text>`);
        out.push(`<text x="${{(pl + pw / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Metadata Filter Selectivity (% of Vectors Matching Filter: 1% to 100%)</text>`);
        out.push(`<text x="16" y="${{(pt + ph / 2).toFixed(1)}}" text-anchor="middle" transform="rotate(-90 16 ${{(pt + ph / 2).toFixed(1)}})" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Recall@10 (%)</text>`);
        out.push(`</svg>`);
        return out.join("");
      }}

      function readConfig() {{
        const nlist = parseInt(document.getElementById("ann-nlist").value, 10);
        let nprobe = parseInt(document.getElementById("ann-nprobe").value, 10);
        if (nprobe > nlist) {{
          nprobe = nlist;
          document.getElementById("ann-nprobe").value = String(nprobe);
        }}
        return {{
          index_family: document.getElementById("ann-family").value,
          filter_mode: document.getElementById("ann-filter-mode").value,
          num_vectors_m: parseFloat(document.getElementById("ann-scale").value),
          filter_selectivity_pct: parseFloat(document.getElementById("ann-sel").value),
          hnsw_m: parseInt(document.getElementById("ann-hnsw-m").value, 10),
          ef_search: parseInt(document.getElementById("ann-ef").value, 10),
          ivf_nlist: nlist,
          ivf_nprobe: nprobe,
          pq_subquantizers: parseInt(document.getElementById("ann-pq-m").value, 10),
          vamana_r: parseInt(document.getElementById("ann-vamana-r").value, 10),
          diskann_beam_width: parseInt(document.getElementById("ann-beam").value, 10),
          top_k: 10,
        }};
      }}

      function syncLabels(cfg) {{
        document.getElementById("ann-val-scale").textContent = `${{cfg.num_vectors_m.toFixed(0)}}M`;
        document.getElementById("ann-val-sel").textContent = `${{cfg.filter_selectivity_pct.toFixed(0)}}%`;
        document.getElementById("ann-val-m").textContent = String(cfg.hnsw_m);
        document.getElementById("ann-val-ef").textContent = String(cfg.ef_search);
        document.getElementById("ann-val-nprobe").textContent = String(cfg.ivf_nprobe);
        document.getElementById("ann-val-r").textContent = String(cfg.vamana_r);
        document.getElementById("ann-val-beam").textContent = String(cfg.diskann_beam_width);
      }}

      function applyResult(res) {{
        const m = res.metrics;
        const v = res.verdict;
        const banner = document.getElementById("ann-banner");
        banner.className = "ann-banner " + (v.status === "warn" ? "ann-banner--warn" : "ann-banner--ok");
        banner.textContent = v.summary;

        document.getElementById("ann-out-recall").textContent = `${{m.recall_at_10_pct.toFixed(1)}}%`;
        document.getElementById("ann-out-recall-sub").textContent = `Base ${{m.base_recall_at_10_pct.toFixed(1)}}% (-${{m.recall_collapse_pct.toFixed(1)}} pp)`;
        document.getElementById("ann-out-qps").textContent = Math.round(m.qps).toLocaleString();
        document.getElementById("ann-out-qps-sub").textContent = `p50: ${{m.p50_latency_ms.toFixed(2)}} ms`;
        document.getElementById("ann-out-p95").textContent = `${{m.p95_latency_ms.toFixed(2)}} ms`;
        document.getElementById("ann-out-nvme-sub").textContent = `NVMe reads: ${{m.nvme_reads_per_query.toFixed(1)}}/q`;
        document.getElementById("ann-out-ram").textContent = `${{m.ram_footprint_gb.toFixed(2)}} GB`;
        document.getElementById("ann-out-comp-sub").textContent = `${{m.ram_compression_ratio.toFixed(1)}}x vs raw FP32`;
        document.getElementById("ann-out-ssd").textContent = `${{m.ssd_footprint_gb.toFixed(2)}} GB`;
        document.getElementById("ann-out-raw-sub").textContent = `Raw FP32: ${{m.raw_dataset_gb.toFixed(1)}} GB`;
        document.getElementById("ann-out-build").textContent = `${{m.build_time_minutes.toFixed(1)}} min`;
        document.getElementById("ann-out-build-sub").textContent = `${{m.build_time_hours.toFixed(2)}} hours`;

        document.getElementById("ann-chart-pareto").innerHTML = renderParetoSvg(res);
        document.getElementById("ann-chart-selectivity").innerHTML = renderSelectivitySvg(res);
      }}

      function runSimulation() {{
        const cfg = readConfig();
        syncLabels(cfg);
        if (liveMode) {{
          fetch("/api/ann-index/simulate", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(cfg),
          }})
            .then(r => (r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status))))
            .then(applyResult)
            .catch(() => applyResult(simulateAnnIndexStatic(cfg)));
        }} else {{
          applyResult(simulateAnnIndexStatic(cfg));
        }}
      }}

      function applyPreset(presetId) {{
        const preset = PRESETS[presetId];
        if (!preset) return;
        const merged = Object.assign({{}}, DEFAULT_CONFIG, preset);
        document.getElementById("ann-family").value = merged.index_family;
        document.getElementById("ann-filter-mode").value = merged.filter_mode;
        document.getElementById("ann-scale").value = String(Math.round(merged.num_vectors_m));
        document.getElementById("ann-sel").value = String(Math.round(merged.filter_selectivity_pct));
        document.getElementById("ann-hnsw-m").value = String(merged.hnsw_m);
        document.getElementById("ann-ef").value = String(merged.ef_search);
        document.getElementById("ann-nlist").value = String(merged.ivf_nlist);
        document.getElementById("ann-nprobe").value = String(merged.ivf_nprobe);
        document.getElementById("ann-pq-m").value = String(merged.pq_subquantizers);
        document.getElementById("ann-vamana-r").value = String(merged.vamana_r);
        document.getElementById("ann-beam").value = String(merged.diskann_beam_width);

        document.querySelectorAll(".ann-btn[data-preset]").forEach(btn => {{
          btn.classList.toggle("ann-btn--primary", btn.getAttribute("data-preset") === presetId);
        }});
        runSimulation();
      }}

      ["ann-family", "ann-filter-mode", "ann-scale", "ann-sel", "ann-hnsw-m", "ann-ef", "ann-nlist", "ann-nprobe", "ann-pq-m", "ann-vamana-r", "ann-beam"].forEach(id => {{
        const el = document.getElementById(id);
        if (el) {{
          el.addEventListener("input", runSimulation);
          el.addEventListener("change", runSimulation);
        }}
      }});

      document.querySelectorAll(".ann-btn[data-preset]").forEach(btn => {{
        btn.addEventListener("click", () => applyPreset(btn.getAttribute("data-preset")));
      }});

      fetch("runtime-mode.json")
        .then(r => (r.ok ? r.json() : null))
        .then(d => {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          const badge = document.getElementById("ann-mode-badge");
          const note = document.getElementById("ann-mode-note");
          if (badge) badge.textContent = liveMode ? "LIVE API" : "STATIC JS";
          if (note) {{
            note.textContent = liveMode
              ? "Connected to local Python backend (/api/ann-index/simulate) with deterministic parity."
              : "Running locally in your browser with Python-parity physics (zero server required).";
          }}
        }})
        .catch(() => {{
          liveMode = false;
          const badge = document.getElementById("ann-mode-badge");
          const note = document.getElementById("ann-mode-note");
          if (badge) badge.textContent = "STATIC JS";
          if (note) note.textContent = "Running locally in your browser with Python-parity physics (zero server required).";
        }});
    }})();
    </script>
    """

    return page_shell("Vector DB & ANN Index Internals Lab", "ann-index-lab", body, extra_style=extra_style)
