"""HTML generator for site/cluster-lab.html (3D Distributed Training & Cluster Goodput Simulator)."""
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

from ai_jobs.cluster_lab import (
    DEFAULT_CONFIG,
    GPU_CATALOG,
    MODEL_CATALOG,
    SCALE_POINTS,
    SHARDING_MODES,
    load_or_run_receipt,
    simulate_cluster,
)

_MFU_SEGMENTS: tuple[tuple[str, str, str], ...] = (
    ("effective_goodput_pct", "Effective Goodput", "var(--rust)"),
    ("reliability_loss_pct", "Rollback & Ckpt Loss", "var(--hold)"),
    ("pp_bubble_pct", "PP Bubble", "var(--peach)"),
    ("comm_overhead_pct", "TP/DP/EP Comm", "var(--mark-1)"),
    ("kernel_overhead_pct", "Kernel & HBM Loss", "var(--mark-3)"),
)


def _esc(v: Any) -> str:
    return html.escape(str(v if v is not None else ""), quote=True)


def _render_mfu_breakdown_svg(
    active_sim: dict[str, Any],
    benchmarks: list[dict[str, Any]],
) -> str:
    """Render server-side theme-aware stacked MFU & Goodput breakdown SVG."""
    w, h = 720, 326
    pl, pr, pt, pb = 176, 86, 48, 42
    pw, ph = w - pl - pr, h - pt - pb

    mb = active_sim["mfu_breakdown"]
    rel = active_sim["reliability"]
    active_rel_loss = max(0.0, float(mb["mfu_pct"]) - float(rel["effective_goodput_pct"]))

    rows: list[dict[str, Any]] = [
        {
            "label": "Active Config",
            "effective_goodput_pct": float(rel["effective_goodput_pct"]),
            "reliability_loss_pct": active_rel_loss,
            "pp_bubble_pct": float(mb["pp_bubble_pct"]),
            "comm_overhead_pct": float(mb["comm_overhead_pct"]),
            "kernel_overhead_pct": float(mb["kernel_overhead_pct"]),
            "mfu_pct": float(mb["mfu_pct"]),
            "is_active": True,
        }
    ]

    for b in benchmarks:
        mfu_v = float(b["mfu_pct"])
        eff_v = float(b["effective_goodput_pct"])
        rel_loss = max(0.0, mfu_v - eff_v)
        bc = float(b["bubble_and_comm_pct"])
        # Split benchmark bubble_and_comm proportionally for display using 25% bubble / 75% comm fallback
        # unless exact active breakdown is available
        pp_est = round(bc * 0.28, 2)
        comm_est = max(0.0, round(bc - pp_est, 2))
        kern_est = max(0.0, round(100.0 - mfu_v - bc, 2))
        short_model = b["model_name"].split(" (")[0]
        short_gpu = b["gpu_name"].split(" (")[0]
        rows.append(
            {
                "label": f"{short_model} / {short_gpu}",
                "effective_goodput_pct": eff_v,
                "reliability_loss_pct": rel_loss,
                "pp_bubble_pct": pp_est,
                "comm_overhead_pct": comm_est,
                "kernel_overhead_pct": kern_est,
                "mfu_pct": mfu_v,
                "is_active": False,
            }
        )

    def sx(pct: float) -> float:
        clamped = max(0.0, min(100.0, pct))
        return pl + (clamped / 100.0) * pw

    x_ticks = (0, 20, 40, 60, 80, 100)
    grid_x = "".join(
        f'<line x1="{sx(tv):.1f}" y1="{pt}" x2="{sx(tv):.1f}" y2="{pt + ph}" '
        f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        f'<text x="{sx(tv):.1f}" y="{pt + ph + 16}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{tv}%</text>'
        for tv in x_ticks
    )

    legend_parts: list[str] = []
    lx = 16
    for _key, label, color in _MFU_SEGMENTS:
        legend_parts.append(
            f'<rect x="{lx}" y="14" width="10" height="10" rx="2" fill="{color}"/>'
            f'<text x="{lx + 14}" y="23" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">{_esc(label)}</text>'
        )
        lx += 20 + len(label) * 6 + 12
    legend_svg = "".join(legend_parts)

    row_count = max(1, len(rows))
    row_slot = ph / row_count
    bar_h = min(20.0, row_slot * 0.58)

    bars_svg: list[str] = []
    for idx, row in enumerate(rows):
        cy = pt + idx * row_slot + row_slot / 2.0
        by = cy - bar_h / 2.0
        weight = "700" if row["is_active"] else "500"
        fill_lbl = "var(--rust)" if row["is_active"] else "var(--ink)"
        bars_svg.append(
            f'<text x="{pl - 8}" y="{cy + 4:.1f}" text-anchor="end" '
            f'fill="{fill_lbl}" font-family="var(--font-label)" font-size="10.5" font-weight="{weight}">'
            f'{_esc(row["label"])}</text>'
        )
        if row["is_active"]:
            bars_svg.append(
                f'<rect x="{pl}" y="{by - 3:.1f}" width="{pw}" height="{bar_h + 6:.1f}" '
                f'rx="3" fill="var(--peach-soft)" opacity="0.45"/>'
            )

        cursor = 0.0
        for key, _label, color in _MFU_SEGMENTS:
            val = float(row.get(key, 0.0))
            if val <= 0.0:
                continue
            x0 = sx(cursor)
            x1 = sx(cursor + val)
            seg_w = max(0.8, x1 - x0)
            bars_svg.append(
                f'<rect x="{x0:.1f}" y="{by:.1f}" width="{seg_w:.1f}" height="{bar_h:.1f}" '
                f'fill="{color}" stroke="var(--sand)" stroke-width="0.6"/>'
            )
            cursor += val

        bars_svg.append(
            f'<text x="{pl + pw + 8:.1f}" y="{cy + 3.5:.1f}" text-anchor="start" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10">'
            f'{row["effective_goodput_pct"]:.1f}% / {row["mfu_pct"]:.1f}%</text>'
        )

    return (
        f'<svg class="sd-svg" id="cl-svg-mfu" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="Stacked MFU and Effective Goodput breakdown across active configuration and 6 reference presets">'
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
        f"{legend_svg}{grid_x}"
        f'{"".join(bars_svg)}'
        f'<line x1="{pl}" y1="{pt + ph}" x2="{pl + pw}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<line x1="{pl}" y1="{pt}" x2="{pl}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<text x="{pl + pw / 2:.1f}" y="{h - 8}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Share of Peak Cluster FLOPs (%) &middot; Right label: Effective Goodput / Raw MFU</text>'
        f"</svg>"
    )


def _render_goodput_scale_svg(active_sim: dict[str, Any]) -> str:
    """Render server-side theme-aware Goodput-vs-Scale (64..4,096 GPUs) SVG curve."""
    w, h = 720, 290
    pl, pr, pt, pb = 62, 34, 44, 48
    pw, ph = w - pl - pr, h - pt - pb

    curve = active_sim["scaling_curve"]
    active_gpus = int(active_sim["parallelism"]["num_gpus"])

    y_min, y_max = 0.0, 70.0
    max_val = max([float(pt_item["mfu_pct"]) for pt_item in curve] + [60.0])
    if max_val > 65.0:
        y_max = 80.0

    def sx(idx: int) -> float:
        denom = max(1, len(curve) - 1)
        return pl + (idx / denom) * pw

    def sy(pct: float) -> float:
        clamped = max(y_min, min(y_max, pct))
        return pt + ph - ((clamped - y_min) / (y_max - y_min)) * ph

    y_ticks = [0, 20, 40, 60] + ([80] if y_max >= 80.0 else [])
    grid_y = "".join(
        f'<line x1="{pl}" y1="{sy(yv):.1f}" x2="{pl + pw}" y2="{sy(yv):.1f}" '
        f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        f'<text x="{pl - 8}" y="{sy(yv) + 4:.1f}" text-anchor="end" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{yv}%</text>'
        for yv in y_ticks
    )

    grid_x_parts: list[str] = []
    mfu_pts: list[str] = []
    gp_pts: list[str] = []
    markers: list[str] = []

    for idx, pt_item in enumerate(curve):
        px = sx(idx)
        py_mfu = sy(float(pt_item["mfu_pct"]))
        py_gp = sy(float(pt_item["effective_goodput_pct"]))
        mfu_pts.append(f"{px:.1f},{py_mfu:.1f}")
        gp_pts.append(f"{px:.1f},{py_gp:.1f}")

        grid_x_parts.append(
            f'<line x1="{px:.1f}" y1="{pt}" x2="{px:.1f}" y2="{pt + ph}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
            f'<text x="{px:.1f}" y="{pt + ph + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{pt_item["num_gpus"]}</text>'
        )

        is_sel = int(pt_item["num_gpus"]) == active_gpus
        if is_sel:
            markers.append(
                f'<line x1="{px:.1f}" y1="{pt}" x2="{px:.1f}" y2="{pt + ph}" '
                f'stroke="var(--hold)" stroke-width="1.6" stroke-dasharray="4 3"/>'
            )
        markers.append(
            f'<circle cx="{px:.1f}" cy="{py_mfu:.1f}" r="{4.5 if is_sel else 3.2}" '
            f'fill="var(--mark-1)" stroke="var(--sand)" stroke-width="1.2"/>'
        )
        markers.append(
            f'<circle cx="{px:.1f}" cy="{py_gp:.1f}" r="{5.5 if is_sel else 3.8}" '
            f'fill="var(--rust)" stroke="var(--sand)" stroke-width="1.4"/>'
        )
        if idx in (0, len(curve) - 1) or is_sel:
            markers.append(
                f'<text x="{px:.1f}" y="{py_gp + 16:.1f}" text-anchor="middle" '
                f'fill="var(--rust)" font-family="var(--font-label)" font-size="10" font-weight="700">'
                f'{float(pt_item["effective_goodput_pct"]):.1f}%</text>'
            )

    legend_svg = (
        f'<line x1="{pl}" y1="20" x2="{pl + 20}" y2="20" stroke="var(--mark-1)" stroke-width="2" stroke-dasharray="5 3"/>'
        f'<text x="{pl + 26}" y="24" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Raw MFU (%)</text>'
        f'<line x1="{pl + 132}" y1="20" x2="{pl + 152}" y2="20" stroke="var(--rust)" stroke-width="2.5"/>'
        f'<text x="{pl + 158}" y="24" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Effective Goodput (%) incl. Failures &amp; Ckpt</text>'
        f'<line x1="{pl + 412}" y1="20" x2="{pl + 432}" y2="20" stroke="var(--hold)" stroke-width="1.6" stroke-dasharray="4 3"/>'
        f'<text x="{pl + 438}" y="24" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Selected Scale ({active_gpus} GPUs)</text>'
    )

    return (
        f'<svg class="sd-svg" id="cl-svg-scale" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="Raw MFU versus Effective Goodput scaling curve from 64 to 4,096 GPUs">'
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
        f"{legend_svg}{grid_y}{''.join(grid_x_parts)}"
        f'<polyline fill="none" stroke="var(--mark-1)" stroke-width="2" stroke-dasharray="5 3" points="{" ".join(mfu_pts)}"/>'
        f'<polyline fill="none" stroke="var(--rust)" stroke-width="2.6" points="{" ".join(gp_pts)}"/>'
        f"{''.join(markers)}"
        f'<line x1="{pl}" y1="{pt + ph}" x2="{pl + pw}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<line x1="{pl}" y1="{pt}" x2="{pl}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<text x="{pl + pw / 2:.1f}" y="{h - 8}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Cluster Size (GPUs, log2 scale: 64 to 4,096)</text>'
        f"</svg>"
    )


def build_cluster_lab_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the self-contained 3D Distributed Training & Cluster Goodput Simulator page."""
    receipt_data = receipt if receipt is not None else load_or_run_receipt()
    default_sim = receipt_data.get("default_simulation") or simulate_cluster(DEFAULT_CONFIG)
    benchmarks = receipt_data.get("preset_benchmarks") or []
    inv_passed = int(receipt_data.get("invariants_passed", 0))
    inv_total = int(receipt_data.get("invariants_total", 8))
    receipt_sha = str(receipt_data.get("receipt_sha256", "unverified"))

    payload_json_safe = json.dumps(
        {
            "models": MODEL_CATALOG,
            "gpus": GPU_CATALOG,
            "sharding_modes": SHARDING_MODES,
            "scale_points": list(SCALE_POINTS),
            "default_config": DEFAULT_CONFIG,
            "benchmarks": benchmarks,
        }
    ).replace("</", "<\\/")

    preset_defs = [
        ("dense_70b", "h100_sxm", "70B Dense / H100"),
        ("dense_70b", "b200", "70B Dense / B200"),
        ("dense_405b", "h100_sxm", "405B Dense / H100"),
        ("dense_405b", "b200", "405B Dense / B200"),
        ("moe_671b_37b", "h100_sxm", "671B MoE / H100"),
        ("moe_671b_37b", "b200", "671B MoE / B200"),
    ]
    preset_buttons = "".join(
        f'<button type="button" class="cl-btn{" cl-btn--primary" if (m == DEFAULT_CONFIG["model"] and g == DEFAULT_CONFIG["gpu"]) else ""}" '
        f'data-model="{_esc(m)}" data-gpu="{_esc(g)}">{_esc(lbl)}</button>'
        for m, g, lbl in preset_defs
    )

    model_options = "".join(
        f'<option value="{_esc(mid)}"{" selected" if mid == DEFAULT_CONFIG["model"] else ""}>{_esc(m["name"])}</option>'
        for mid, m in MODEL_CATALOG.items()
    )
    gpu_options = "".join(
        f'<option value="{_esc(gid)}"{" selected" if gid == DEFAULT_CONFIG["gpu"] else ""}>{_esc(g["name"])}</option>'
        for gid, g in GPU_CATALOG.items()
    )
    sharding_options = "".join(
        f'<option value="{_esc(sid)}"{" selected" if sid == DEFAULT_CONFIG["sharding"] else ""}>{_esc(s["name"])}</option>'
        for sid, s in SHARDING_MODES.items()
    )
    scale_options = "".join(
        f'<option value="{n}"{" selected" if n == DEFAULT_CONFIG["num_gpus"] else ""}>{n:,} GPUs</option>'
        for n in SCALE_POINTS
    )
    tp_options = "".join(
        f'<option value="{v}"{" selected" if v == DEFAULT_CONFIG["tp"] else ""}>TP={v}</option>'
        for v in (1, 2, 4, 8)
    )
    pp_options = "".join(
        f'<option value="{v}"{" selected" if v == DEFAULT_CONFIG["pp"] else ""}>PP={v}</option>'
        for v in (1, 2, 4, 8, 16)
    )
    ep_options = "".join(
        f'<option value="{v}"{" selected" if v == DEFAULT_CONFIG["ep"] else ""}>EP={v}</option>'
        for v in (1, 2, 4, 8, 16, 32)
    )

    bench_rows = "".join(
        f"<tr>"
        f"<td><strong>{_esc(b['model_name'])}</strong></td>"
        f"<td>{_esc(b['gpu_name'])}</td>"
        f"<td><code>{_esc(b['parallelism_label'])}</code></td>"
        f"<td>{b['mfu_pct']:.2f}%</td>"
        f"<td>{b['bubble_and_comm_pct']:.2f}%</td>"
        f"<td><strong>{b['effective_goodput_pct']:.2f}%</strong></td>"
        f"<td>{b['cluster_mtbf_hours']:.2f} h</td>"
        f"<td>{b['training_days']:.1f} d</td>"
        f"<td>${b['total_cost_usd_m']:.2f}M</td>"
        f"</tr>"
        for b in benchmarks
    )

    initial_mfu_svg = _render_mfu_breakdown_svg(default_sim, benchmarks)
    initial_scale_svg = _render_goodput_scale_svg(default_sim)
    par = default_sim["parallelism"]
    mb = default_sim["mfu_breakdown"]
    rel = default_sim["reliability"]
    econ = default_sim["economics"]

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .cl-wrap, .cl-wrap * { box-sizing:border-box; }
    .cl-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .cl-presets { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
    .cl-btn { display:inline-block; padding:9px 13px; border-radius:var(--radius-mark); font:600 12px/1.15 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .cl-btn:hover { border-color:var(--rust); }
    .cl-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .cl-btn--primary:hover { opacity:0.92; }
    .cl-workbench { display:grid; grid-template-columns:minmax(0,0.95fr) minmax(0,1.25fr); gap:16px; align-items:start; }
    .cl-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .cl-panel h3 { margin:0 0 10px; font:600 15px/1.3 var(--font-display); color:var(--ink); }
    .cl-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .cl-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .cl-field--full { grid-column:1 / -1; }
    .cl-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .cl-label strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .cl-select { width:100%; max-width:100%; padding:7px 9px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); font:500 13px/1.25 var(--font-body); }
    .cl-range { width:100%; max-width:100%; accent-color:var(--rust); cursor:pointer; }
    .cl-banner { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--line); font-size:14px; line-height:1.45; color:var(--ink); margin-bottom:12px; }
    .cl-banner--ok { border-left:4px solid var(--rust); background:var(--peach-soft); }
    .cl-banner--warn { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .cl-metrics { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .cl-metric { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .cl-metric__k { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .cl-metric__v { font:700 15.5px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:3px; overflow-wrap:anywhere; }
    .cl-metric__sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .cl-stages-grid { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-top:10px; }
    .cl-stage-pill { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:7px 9px; font-size:12px; display:flex; justify-content:space-between; gap:6px; min-width:0; }
    .cl-stage-pill strong { font-family:ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); }
    .cl-charts { display:grid; grid-template-columns:1fr; gap:14px; margin-top:14px; }
    .cl-chart-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px; min-width:0; }
    .cl-chart-card h3 { margin:0 0 8px; font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .cl-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:8px 0 0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    @media (max-width:860px) {
      .cl-workbench { grid-template-columns:1fr; }
    }
    @media (max-width:640px) {
      .cl-controls, .cl-metrics, .cl-stages-grid { grid-template-columns:1fr; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">3D Parallelism &amp; Cluster Reliability</span>
            <span class="ev-pill">64..4,096 GPUs &middot; H100 SXM &amp; B200</span>
          </div>
          <h1>3D Distributed Training &amp; Cluster Goodput Simulator</h1>
          <p class="sd-hero__ans">Model DP/TP/PP/EP and FSDP/ZeRO-3 communication, 1F1B pipeline bubbles, NVLink vs. InfiniBand bandwidth, and Young-Daly failure rollback to quantify true Effective Goodput and multi-million-dollar run cost across 70B/405B dense and 671B MoE clusters.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#cluster-lab">Launch Simulator</a>
            <a class="sd-btn" href="roofline.html">Serving Roofline</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>64..4,096</strong><span>GPU Scale Sweep</span></div>
          <div class="sd-stat"><strong id="cl-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{inv_passed}/{inv_total} Pass</strong><span>CI Physics Invariants</span></div>
          <div class="sd-stat"><strong><code>{_esc(receipt_sha[:10])}</code></strong><span>Receipt SHA-256</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap cl-wrap" id="cluster-lab">
      <section class="sd-sec">
        <h2>Interactive 3D Parallelism &amp; Failure-Recovery Controls</h2>
        <p class="sd-lead" id="cl-mode-note">Detecting runtime mode...</p>

        <div class="cl-presets" role="group" aria-label="Model and GPU cluster presets">
          {preset_buttons}
        </div>

        <div class="cl-workbench">
          <div class="cl-panel">
            <h3>Topology, Interconnect &amp; Reliability Knobs</h3>
            <div class="cl-controls">
              <label class="cl-field">
                <span class="cl-label">Model Architecture</span>
                <select id="cl-model" class="cl-select">{model_options}</select>
              </label>
              <label class="cl-field">
                <span class="cl-label">Accelerator</span>
                <select id="cl-gpu" class="cl-select">{gpu_options}</select>
              </label>
              <label class="cl-field">
                <span class="cl-label">Cluster Scale</span>
                <select id="cl-gpus" class="cl-select">{scale_options}</select>
              </label>
              <label class="cl-field">
                <span class="cl-label">Sharding Mode</span>
                <select id="cl-sharding" class="cl-select">{sharding_options}</select>
              </label>
              <label class="cl-field">
                <span class="cl-label">Tensor Parallel (TP)</span>
                <select id="cl-tp" class="cl-select">{tp_options}</select>
              </label>
              <label class="cl-field">
                <span class="cl-label">Pipeline Parallel (PP)</span>
                <select id="cl-pp" class="cl-select">{pp_options}</select>
              </label>
              <label class="cl-field">
                <span class="cl-label">Expert Parallel (EP)</span>
                <select id="cl-ep" class="cl-select">{ep_options}</select>
              </label>
              <label class="cl-field">
                <span class="cl-label">Global Batch <strong id="cl-batch-val">{DEFAULT_CONFIG['global_batch_tokens_m']:.0f}M tok</strong></span>
                <input id="cl-batch" class="cl-range" type="range" min="2" max="64" step="2" value="{DEFAULT_CONFIG['global_batch_tokens_m']:.0f}"/>
              </label>
              <label class="cl-field">
                <span class="cl-label">NVLink BW <strong id="cl-nvlink-val">{DEFAULT_CONFIG['nvlink_bw_gb_s']:.0f} GB/s</strong></span>
                <input id="cl-nvlink" class="cl-range" type="range" min="200" max="2400" step="50" value="{DEFAULT_CONFIG['nvlink_bw_gb_s']:.0f}"/>
              </label>
              <label class="cl-field">
                <span class="cl-label">InfiniBand BW <strong id="cl-ib-val">{DEFAULT_CONFIG['ib_bw_gb_s']:.0f} GB/s</strong></span>
                <input id="cl-ib" class="cl-range" type="range" min="12.5" max="200" step="2.5" value="{DEFAULT_CONFIG['ib_bw_gb_s']:.1f}"/>
              </label>
              <label class="cl-field">
                <span class="cl-label">Checkpoint Interval <strong id="cl-ckpt-val">{DEFAULT_CONFIG['checkpoint_interval_min']:.0f} min</strong></span>
                <input id="cl-ckpt" class="cl-range" type="range" min="10" max="240" step="5" value="{DEFAULT_CONFIG['checkpoint_interval_min']:.0f}"/>
              </label>
              <label class="cl-field">
                <span class="cl-label">Single-GPU MTBF <strong id="cl-mtbf-val">{int(DEFAULT_CONFIG['gpu_mtbf_hours']):,} h</strong></span>
                <input id="cl-mtbf" class="cl-range" type="range" min="2000" max="60000" step="1000" value="{int(DEFAULT_CONFIG['gpu_mtbf_hours'])}"/>
              </label>
              <label class="cl-field">
                <span class="cl-label">Recovery Time <strong id="cl-rec-val">{DEFAULT_CONFIG['recovery_time_min']:.0f} min</strong></span>
                <input id="cl-rec" class="cl-range" type="range" min="2" max="45" step="1" value="{DEFAULT_CONFIG['recovery_time_min']:.0f}"/>
              </label>
              <label class="cl-field">
                <span class="cl-label">Training Horizon <strong id="cl-tok-val">{DEFAULT_CONFIG['training_tokens_t']:.1f}T tok</strong></span>
                <input id="cl-tok" class="cl-range" type="range" min="1" max="30" step="0.5" value="{DEFAULT_CONFIG['training_tokens_t']:.1f}"/>
              </label>
            </div>
          </div>

          <div class="cl-panel">
            <h3>Cluster Goodput, Reliability &amp; Run Economics</h3>
            <div id="cl-status-banner" class="cl-banner cl-banner--ok">
              {_esc(default_sim['model']['name'])} on {par['num_gpus']:,}x {_esc(default_sim['gpu']['name'])} (DP={par['dp']}/TP={par['tp']}/PP={par['pp']}/EP={par['ep']}): MFU {mb['mfu_pct']:.2f}%, Effective Goodput {rel['effective_goodput_pct']:.2f}%, Run Cost ${econ['total_cost_usd_m']:.2f}M.
            </div>
            <div class="cl-metrics">
              <div class="cl-metric">
                <div class="cl-metric__k">Raw MFU</div>
                <div class="cl-metric__v" id="cl-m-mfu">{mb['mfu_pct']:.2f}%</div>
                <div class="cl-metric__sub" id="cl-m-step">Step {mb['step_time_s']:.2f}s (ideal {mb['ideal_compute_s']:.2f}s)</div>
              </div>
              <div class="cl-metric">
                <div class="cl-metric__k">Effective Goodput</div>
                <div class="cl-metric__v" id="cl-m-goodput">{rel['effective_goodput_pct']:.2f}%</div>
                <div class="cl-metric__sub" id="cl-m-geff">Availability {rel['goodput_efficiency_pct']:.2f}%</div>
              </div>
              <div class="cl-metric">
                <div class="cl-metric__k">Bubble + Comm</div>
                <div class="cl-metric__v" id="cl-m-bc">{mb['bubble_and_comm_pct']:.2f}%</div>
                <div class="cl-metric__sub" id="cl-m-bc-sub">PP {mb['pp_bubble_pct']:.2f}% &middot; Comm {mb['comm_overhead_pct']:.2f}%</div>
              </div>
              <div class="cl-metric">
                <div class="cl-metric__k">Cluster MTBF</div>
                <div class="cl-metric__v" id="cl-m-mtbf">{rel['cluster_mtbf_hours']:.2f} h</div>
                <div class="cl-metric__sub" id="cl-m-daly">Daly opt ckpt: {rel['daly_optimal_ckpt_min']:.1f} min</div>
              </div>
              <div class="cl-metric">
                <div class="cl-metric__k">Training Duration</div>
                <div class="cl-metric__v" id="cl-m-days">{econ['training_days']:.1f} days</div>
                <div class="cl-metric__sub" id="cl-m-tps">{econ['effective_tokens_per_sec']:,.0f} eff tok/s</div>
              </div>
              <div class="cl-metric">
                <div class="cl-metric__k">Total Run Cost</div>
                <div class="cl-metric__v" id="cl-m-cost">${econ['total_cost_usd_m']:.2f}M</div>
                <div class="cl-metric__sub" id="cl-m-cost-t">${econ['cost_per_trillion_tokens_usd_m']:.2f}M / 1T tok</div>
              </div>
            </div>

            <div class="cl-stages-grid">
              <div class="cl-stage-pill"><span>DP / Microbatches</span><strong id="cl-s-dp">{par['dp']} / {par['num_microbatches']}</strong></div>
              <div class="cl-stage-pill"><span>TP NVLink Loss</span><strong id="cl-s-tp">{mb['tp_comm_pct']:.2f}%</strong></div>
              <div class="cl-stage-pill"><span>DP/FSDP IB Loss</span><strong id="cl-s-dpc">{mb['dp_comm_pct']:.2f}%</strong></div>
              <div class="cl-stage-pill"><span>Failure Rollback</span><strong id="cl-s-rb">{rel['failure_rollback_pct']:.2f}%</strong></div>
              <div class="cl-stage-pill"><span>Recovery Downtime</span><strong id="cl-s-rec">{rel['recovery_downtime_pct']:.2f}%</strong></div>
              <div class="cl-stage-pill"><span>Expected Failures</span><strong id="cl-s-fail">{rel['expected_failures_per_run']:.1f}</strong></div>
            </div>
          </div>
        </div>

        <div class="cl-charts">
          <div class="cl-chart-card">
            <h3>MFU &amp; Effective Goodput Breakdown (Active Config vs. 6 Verified Presets)</h3>
            <div id="cl-chart-mfu">{initial_mfu_svg}</div>
          </div>
          <div class="cl-chart-card">
            <h3>Goodput-vs-Scale Curve (64 to 4,096 GPUs &mdash; Raw MFU vs. Reliability-Adjusted Goodput)</h3>
            <div id="cl-chart-scale">{initial_scale_svg}</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>6-Preset Verified 1,024-GPU Training Matrix</h2>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>Model</th>
                <th>GPU</th>
                <th>Parallelism</th>
                <th>Raw MFU</th>
                <th>Bubble + Comm</th>
                <th>Effective Goodput</th>
                <th>Cluster MTBF</th>
                <th>Run Days</th>
                <th>Run Cost</th>
              </tr>
            </thead>
            <tbody>{bench_rows}</tbody>
          </table>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Signed CI Verification Receipt</h2>
        <div class="sd-card">
          <p>All <code>{len(benchmarks)}</code> model &times; GPU presets and <code>{inv_passed}/{inv_total}</code> 3D parallelism, bandwidth, MTBF, and scaling invariants are deterministically verified and sealed with SHA-256.</p>
          <p style="font-size:13px;color:var(--muted);margin-top:6px;">Receipt SHA-256: <code>{_esc(receipt_sha)}</code></p>
          <pre class="cl-pre">env PYTHONPATH=src python3 -m ai_jobs.cluster_lab --verify-all
env PYTHONPATH=src python3 -m ai_jobs.cluster_lab --verify-receipt experiments/results/cluster_lab_receipt.json</pre>
        </div>
      </section>
    </main>

    <script>
    (function() {{
      const payload = {payload_json_safe};
      const MODEL_CATALOG = payload.models;
      const GPU_CATALOG = payload.gpus;
      const SHARDING_MODES = payload.sharding_modes;
      const SCALE_POINTS = payload.scale_points;
      const DEFAULT_CONFIG = payload.default_config;
      const BENCHMARKS = payload.benchmarks;
      const MFU_SEGMENTS = [
        ["effective_goodput_pct", "Effective Goodput", "var(--rust)"],
        ["reliability_loss_pct", "Rollback & Ckpt Loss", "var(--hold)"],
        ["pp_bubble_pct", "PP Bubble", "var(--peach)"],
        ["comm_overhead_pct", "TP/DP/EP Comm", "var(--mark-1)"],
        ["kernel_overhead_pct", "Kernel & HBM Loss", "var(--mark-3)"],
      ];

      let liveMode = false;

      fetch("runtime-mode.json")
        .then(function(r) {{ return r.ok ? r.json() : null; }})
        .then(function(d) {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          const badge = document.getElementById("cl-mode-badge");
          const note = document.getElementById("cl-mode-note");
          if (badge) badge.textContent = liveMode ? "LIVE API" : "STATIC JS";
          if (note) {{
            note.textContent = liveMode
              ? "Connected to local Python backend (/api/cluster-lab/simulate) with deterministic fallback."
              : "Running in static browser simulator mode with verified Python physics parity (zero backend requests).";
          }}
        }})
        .catch(function() {{
          const badge = document.getElementById("cl-mode-badge");
          const note = document.getElementById("cl-mode-note");
          if (badge) badge.textContent = "STATIC JS";
          if (note) note.textContent = "Running in static browser simulator mode with verified Python physics parity.";
        }});

      function round2(v) {{
        return Math.round(Number(v) * 100) / 100;
      }}

      function round4(v) {{
        return Math.round(Number(v) * 10000) / 10000;
      }}

      function largestDivisorAtMost(dividend, limit) {{
        let best = 1;
        const cap = Math.min(dividend, limit);
        for (let d = 1; d <= cap; d++) {{
          if (dividend % d === 0) best = d;
        }}
        return best;
      }}

      function simulatePointStatic(model, gpu, sharding, numGpus, tp, pp, ep, globalBatchM, nvlinkBw, ibBw, ckptMin, gpuMtbfH, recMin, trainTokT) {{
        const dp = Math.floor(numGpus / (tp * pp));
        const seqLen = Number(model.seq_len);
        const numLayers = Number(model.num_layers);
        const hiddenSize = Number(model.hidden_size);
        const activeParamsB = Number(model.active_params_b);
        const totalParamsB = Number(model.total_params_b);
        const kernelEff = Number(model.kernel_efficiency);
        const gpusPerNode = Number(gpu.gpus_per_node);

        const flopsPerToken = 6.0 * activeParamsB * 1e9 + 12.0 * numLayers * hiddenSize * seqLen;
        const batchTokens = globalBatchM * 1e6;
        const stepFlops = flopsPerToken * batchTokens;
        const clusterPeakFlopsS = numGpus * Number(gpu.peak_bf16_tflops) * 1e12;

        const tIdealS = stepFlops / clusterPeakFlopsS;
        const tComputeS = tIdealS / kernelEff;
        const tKernelLossS = tComputeS - tIdealS;

        const tokensPerDp = batchTokens / dp;
        const numMicrobatches = Math.max(1, Math.round(tokensPerDp / seqLen));
        const tPpBubbleS = pp === 1 ? 0.0 : tComputeS * ((pp - 1.0) / numMicrobatches);
        const ppCommBytes = pp === 1 ? 0.0 : 2.0 * tokensPerDp * hiddenSize * 2.0;
        const tPpCommS = 0.35 * (ppCommBytes / (ibBw * 1e9));

        const layersPerStage = numLayers / pp;
        const tpBytes = tp === 1 ? 0.0 : layersPerStage * 8.0 * ((tp - 1.0) / tp) * tokensPerDp * hiddenSize * 2.0;
        const tTpCommS = 0.45 * (tpBytes / (nvlinkBw * 0.78 * 1e9));

        let tEpCommS = 0.0;
        if (model.architecture === "moe" && ep > 1) {{
          const epBytes = layersPerStage * 4.0 * Number(model.top_k) * ((ep - 1.0) / ep) * tokensPerDp * hiddenSize * 2.0;
          const epBwGbS = (tp * ep <= gpusPerNode) ? (nvlinkBw * 0.70) : (ibBw * 0.80);
          tEpCommS = 0.60 * (epBytes / (epBwGbS * 1e9));
        }}

        const stageParams = (totalParamsB * 1e9) / (tp * pp);
        const dpBytes = dp <= 1 ? 0.0 : Number(sharding.dp_comm_factor) * ((dp - 1.0) / dp) * stageParams * 2.0;
        const dpSyncS = dp <= 1 ? 0.0 : 0.004 * Math.log2(dp) * (1.0 + 0.00018 * numGpus);
        const tDpCommS = Number(sharding.dp_exposed_fraction) * (dpBytes / (ibBw * 0.82 * 1e9)) + dpSyncS;

        const tCommS = tTpCommS + tPpCommS + tEpCommS + tDpCommS;
        const tStepS = tComputeS + tPpBubbleS + tCommS;

        const mfuPct = 100.0 * (tIdealS / tStepS);
        const kernelOverheadPct = 100.0 * (tKernelLossS / tStepS);
        const ppBubblePct = 100.0 * (tPpBubbleS / tStepS);
        const tpCommPct = 100.0 * (tTpCommS / tStepS);
        const dpCommPct = 100.0 * (tDpCommS / tStepS);
        const epPpCommPct = 100.0 * ((tEpCommS + tPpCommS) / tStepS);
        const commOverheadPct = 100.0 * (tCommS / tStepS);
        const bubbleAndCommPct = 100.0 * ((tPpBubbleS + tCommS) / tStepS);

        const clusterMtbfHours = gpuMtbfH / numGpus;
        const ckptGb = totalParamsB * Number(model.checkpoint_gb_per_param_b);
        const storageBwGbS = Math.min(800.0, (numGpus / gpusPerNode) * 12.0);
        const ckptWriteMin = Math.max(0.3, (ckptGb / storageBwGbS * 0.35) / 60.0);

        const ckptOverheadRatio = ckptWriteMin / ckptMin;
        const rollbackRatio = (0.5 * ckptMin) / (clusterMtbfHours * 60.0);
        const recoveryRatio = recMin / (clusterMtbfHours * 60.0);
        const denom = 1.0 + ckptOverheadRatio + rollbackRatio + recoveryRatio;

        const goodputEfficiencyPct = 100.0 / denom;
        const checkpointOverheadPct = 100.0 * (ckptOverheadRatio / denom);
        const failureRollbackPct = 100.0 * (rollbackRatio / denom);
        const recoveryDowntimePct = 100.0 * (recoveryRatio / denom);

        const effectiveGoodputPct = mfuPct * (goodputEfficiencyPct / 100.0);
        const dalyOptimalCkptMin = Math.sqrt(2.0 * ckptWriteMin * clusterMtbfHours * 60.0);

        const rawTokensPerSec = batchTokens / tStepS;
        const effectiveTokensPerSec = rawTokensPerSec * (goodputEfficiencyPct / 100.0);

        const totalWallSeconds = (trainTokT * 1e12) / effectiveTokensPerSec;
        const trainingDays = totalWallSeconds / 86400.0;
        const totalGpuHours = (totalWallSeconds / 3600.0) * numGpus;
        const totalCostUsdM = (totalGpuHours * Number(gpu.gpu_hourly_usd)) / 1e6;
        const costPerTrillionTokensUsdM = totalCostUsdM / trainTokT;
        const expectedFailuresPerRun = (totalWallSeconds / 3600.0) / clusterMtbfHours;

        return {{
          dp: dp,
          tp: tp,
          pp: pp,
          ep: ep,
          num_gpus: numGpus,
          num_microbatches: numMicrobatches,
          step_time_s: round4(tStepS),
          ideal_compute_s: round4(tIdealS),
          mfu_pct: round2(mfuPct),
          kernel_overhead_pct: round2(kernelOverheadPct),
          pp_bubble_pct: round2(ppBubblePct),
          tp_comm_pct: round2(tpCommPct),
          dp_comm_pct: round2(dpCommPct),
          ep_pp_comm_pct: round2(epPpCommPct),
          comm_overhead_pct: round2(commOverheadPct),
          bubble_and_comm_pct: round2(bubbleAndCommPct),
          cluster_mtbf_hours: round2(clusterMtbfHours),
          ckpt_size_gb: round2(ckptGb),
          ckpt_write_min: round2(ckptWriteMin),
          daly_optimal_ckpt_min: round2(dalyOptimalCkptMin),
          goodput_efficiency_pct: round2(goodputEfficiencyPct),
          checkpoint_overhead_pct: round2(checkpointOverheadPct),
          failure_rollback_pct: round2(failureRollbackPct),
          recovery_downtime_pct: round2(recoveryDowntimePct),
          effective_goodput_pct: round2(effectiveGoodputPct),
          raw_tokens_per_sec: round2(rawTokensPerSec),
          effective_tokens_per_sec: round2(effectiveTokensPerSec),
          training_days: round2(trainingDays),
          total_gpu_hours: round2(totalGpuHours),
          total_cost_usd_m: round4(totalCostUsdM),
          cost_per_trillion_tokens_usd_m: round4(costPerTrillionTokensUsdM),
          expected_failures_per_run: round2(expectedFailuresPerRun),
        }};
      }}

      function simulateClusterStatic(rawCfg) {{
        const c = rawCfg || {{}};
        const modelId = c.model || DEFAULT_CONFIG.model;
        const gpuId = c.gpu || DEFAULT_CONFIG.gpu;
        const shardingId = c.sharding || DEFAULT_CONFIG.sharding;
        const model = MODEL_CATALOG[modelId] || MODEL_CATALOG[DEFAULT_CONFIG.model];
        const gpu = GPU_CATALOG[gpuId] || GPU_CATALOG[DEFAULT_CONFIG.gpu];
        const sharding = SHARDING_MODES[shardingId] || SHARDING_MODES[DEFAULT_CONFIG.sharding];

        const numGpus = Number(c.num_gpus !== undefined ? c.num_gpus : DEFAULT_CONFIG.num_gpus);
        const tp = Number(c.tp !== undefined ? c.tp : model.default_tp);
        const pp = Number(c.pp !== undefined ? c.pp : model.default_pp);
        const ep = Number(c.ep !== undefined ? c.ep : model.default_ep);
        const globalBatchM = Number(c.global_batch_tokens_m !== undefined ? c.global_batch_tokens_m : DEFAULT_CONFIG.global_batch_tokens_m);
        const nvlinkBw = Number(c.nvlink_bw_gb_s !== undefined ? c.nvlink_bw_gb_s : gpu.default_nvlink_bw_gb_s);
        const ibBw = Number(c.ib_bw_gb_s !== undefined ? c.ib_bw_gb_s : gpu.default_ib_bw_gb_s);
        const ckptMin = Number(c.checkpoint_interval_min !== undefined ? c.checkpoint_interval_min : DEFAULT_CONFIG.checkpoint_interval_min);
        const gpuMtbfH = Number(c.gpu_mtbf_hours !== undefined ? c.gpu_mtbf_hours : gpu.default_gpu_mtbf_hours);
        const recMin = Number(c.recovery_time_min !== undefined ? c.recovery_time_min : DEFAULT_CONFIG.recovery_time_min);
        const trainTokT = Number(c.training_tokens_t !== undefined ? c.training_tokens_t : model.default_training_tokens_t);

        const pt = simulatePointStatic(model, gpu, sharding, numGpus, tp, pp, ep, globalBatchM, nvlinkBw, ibBw, ckptMin, gpuMtbfH, recMin, trainTokT);

        const scalingCurve = SCALE_POINTS.map(function(nGpus) {{
          const sTp = largestDivisorAtMost(nGpus, tp);
          const sPp = largestDivisorAtMost(Math.floor(nGpus / sTp), pp);
          const sDp = Math.floor(nGpus / (sTp * sPp));
          const sEp = model.architecture === "dense" ? 1 : largestDivisorAtMost(sDp, ep);
          const sp = simulatePointStatic(model, gpu, sharding, nGpus, sTp, sPp, sEp, globalBatchM, nvlinkBw, ibBw, ckptMin, gpuMtbfH, recMin, trainTokT);
          return {{
            num_gpus: nGpus,
            dp: sp.dp,
            tp: sp.tp,
            pp: sp.pp,
            ep: sp.ep,
            mfu_pct: sp.mfu_pct,
            goodput_efficiency_pct: sp.goodput_efficiency_pct,
            effective_goodput_pct: sp.effective_goodput_pct,
            cluster_mtbf_hours: sp.cluster_mtbf_hours,
            effective_tokens_per_sec: sp.effective_tokens_per_sec,
            training_days: sp.training_days,
            total_cost_usd_m: sp.total_cost_usd_m,
          }};
        }});

        const candidates = [
          ["kernel_overhead_pct", "Kernel & HBM Overhead", pt.kernel_overhead_pct],
          ["pp_bubble_pct", "Pipeline Bubble (1F1B)", pt.pp_bubble_pct],
          ["tp_comm_pct", "Tensor Parallel NVLink", pt.tp_comm_pct],
          ["dp_comm_pct", "Data Parallel / FSDP IB", pt.dp_comm_pct],
          ["ep_pp_comm_pct", "Expert All-to-All & PP P2P", pt.ep_pp_comm_pct],
        ];
        let bestCand = candidates[0];
        for (let i = 1; i < candidates.length; i++) {{
          if (candidates[i][2] > bestCand[2]) bestCand = candidates[i];
        }}

        return {{
          config: {{
            model: model.id,
            gpu: gpu.id,
            num_gpus: numGpus,
            tp: tp,
            pp: pp,
            ep: ep,
            sharding: sharding.id,
            global_batch_tokens_m: globalBatchM,
            nvlink_bw_gb_s: nvlinkBw,
            ib_bw_gb_s: ibBw,
            checkpoint_interval_min: ckptMin,
            gpu_mtbf_hours: gpuMtbfH,
            recovery_time_min: recMin,
            training_tokens_t: trainTokT,
          }},
          model: {{
            id: model.id,
            name: model.name,
            architecture: model.architecture,
            total_params_b: model.total_params_b,
            active_params_b: model.active_params_b,
          }},
          gpu: {{
            id: gpu.id,
            name: gpu.name,
            peak_bf16_tflops: gpu.peak_bf16_tflops,
            gpu_hourly_usd: gpu.gpu_hourly_usd,
          }},
          parallelism: {{
            num_gpus: pt.num_gpus,
            dp: pt.dp,
            tp: pt.tp,
            pp: pt.pp,
            ep: pt.ep,
            sharding: sharding.id,
            sharding_name: sharding.name,
            num_microbatches: pt.num_microbatches,
          }},
          mfu_breakdown: {{
            mfu_pct: pt.mfu_pct,
            kernel_overhead_pct: pt.kernel_overhead_pct,
            pp_bubble_pct: pt.pp_bubble_pct,
            tp_comm_pct: pt.tp_comm_pct,
            dp_comm_pct: pt.dp_comm_pct,
            ep_pp_comm_pct: pt.ep_pp_comm_pct,
            comm_overhead_pct: pt.comm_overhead_pct,
            bubble_and_comm_pct: pt.bubble_and_comm_pct,
            step_time_s: pt.step_time_s,
            ideal_compute_s: pt.ideal_compute_s,
            dominant_loss_key: bestCand[0],
            dominant_loss_label: bestCand[1],
          }},
          reliability: {{
            cluster_mtbf_hours: pt.cluster_mtbf_hours,
            ckpt_size_gb: pt.ckpt_size_gb,
            ckpt_write_min: pt.ckpt_write_min,
            daly_optimal_ckpt_min: pt.daly_optimal_ckpt_min,
            goodput_efficiency_pct: pt.goodput_efficiency_pct,
            checkpoint_overhead_pct: pt.checkpoint_overhead_pct,
            failure_rollback_pct: pt.failure_rollback_pct,
            recovery_downtime_pct: pt.recovery_downtime_pct,
            effective_goodput_pct: pt.effective_goodput_pct,
            expected_failures_per_run: pt.expected_failures_per_run,
          }},
          economics: {{
            raw_tokens_per_sec: pt.raw_tokens_per_sec,
            effective_tokens_per_sec: pt.effective_tokens_per_sec,
            training_days: pt.training_days,
            total_gpu_hours: pt.total_gpu_hours,
            total_cost_usd_m: pt.total_cost_usd_m,
            cost_per_trillion_tokens_usd_m: pt.cost_per_trillion_tokens_usd_m,
          }},
          scaling_curve: scalingCurve,
          mode: "static_browser_simulator",
        }};
      }}

      function escXml(s) {{
        return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
      }}

      function renderMfuSvg(res) {{
        const w = 720, h = 326, pl = 176, pr = 86, pt = 48, pb = 42;
        const pw = w - pl - pr, ph = h - pt - pb;
        const mb = res.mfu_breakdown, rel = res.reliability;
        const rows = [{{
          label: "Active Config",
          effective_goodput_pct: Number(rel.effective_goodput_pct),
          reliability_loss_pct: Math.max(0, Number(mb.mfu_pct) - Number(rel.effective_goodput_pct)),
          pp_bubble_pct: Number(mb.pp_bubble_pct),
          comm_overhead_pct: Number(mb.comm_overhead_pct),
          kernel_overhead_pct: Number(mb.kernel_overhead_pct),
          mfu_pct: Number(mb.mfu_pct),
          is_active: true,
        }}];
        BENCHMARKS.forEach(function(b) {{
          const mfuV = Number(b.mfu_pct), effV = Number(b.effective_goodput_pct), bc = Number(b.bubble_and_comm_pct);
          const ppEst = round2(bc * 0.28);
          const commEst = Math.max(0, round2(bc - ppEst));
          const kernEst = Math.max(0, round2(100 - mfuV - bc));
          rows.push({{
            label: b.model_name.split(" (")[0] + " / " + b.gpu_name.split(" (")[0],
            effective_goodput_pct: effV,
            reliability_loss_pct: Math.max(0, mfuV - effV),
            pp_bubble_pct: ppEst,
            comm_overhead_pct: commEst,
            kernel_overhead_pct: kernEst,
            mfu_pct: mfuV,
            is_active: false,
          }});
        }});
        function sx(pct) {{ return pl + (Math.max(0, Math.min(100, pct)) / 100) * pw; }}
        let gridX = "";
        [0, 20, 40, 60, 80, 100].forEach(function(tv) {{
          const x = sx(tv).toFixed(1);
          gridX += '<line x1="' + x + '" y1="' + pt + '" x2="' + x + '" y2="' + (pt + ph) + '" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>';
          gridX += '<text x="' + x + '" y="' + (pt + ph + 16) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">' + tv + '%</text>';
        }});
        let legend = "", lx = 16;
        MFU_SEGMENTS.forEach(function(seg) {{
          legend += '<rect x="' + lx + '" y="14" width="10" height="10" rx="2" fill="' + seg[2] + '"/>';
          legend += '<text x="' + (lx + 14) + '" y="23" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">' + escXml(seg[1]) + '</text>';
          lx += 20 + seg[1].length * 6 + 12;
        }});
        const rowSlot = ph / Math.max(1, rows.length);
        const barH = Math.min(20, rowSlot * 0.58);
        let bars = "";
        rows.forEach(function(row, idx) {{
          const cy = pt + idx * rowSlot + rowSlot / 2;
          const by = cy - barH / 2;
          bars += '<text x="' + (pl - 8) + '" y="' + (cy + 4).toFixed(1) + '" text-anchor="end" fill="' + (row.is_active ? "var(--rust)" : "var(--ink)") + '" font-family="var(--font-label)" font-size="10.5" font-weight="' + (row.is_active ? "700" : "500") + '">' + escXml(row.label) + '</text>';
          if (row.is_active) {{
            bars += '<rect x="' + pl + '" y="' + (by - 3).toFixed(1) + '" width="' + pw + '" height="' + (barH + 6).toFixed(1) + '" rx="3" fill="var(--peach-soft)" opacity="0.45"/>';
          }}
          let cursor = 0;
          MFU_SEGMENTS.forEach(function(seg) {{
            const val = Number(row[seg[0]] || 0);
            if (val <= 0) return;
            const x0 = sx(cursor), x1 = sx(cursor + val);
            bars += '<rect x="' + x0.toFixed(1) + '" y="' + by.toFixed(1) + '" width="' + Math.max(0.8, x1 - x0).toFixed(1) + '" height="' + barH.toFixed(1) + '" fill="' + seg[2] + '" stroke="var(--sand)" stroke-width="0.6"/>';
            cursor += val;
          }});
          bars += '<text x="' + (pl + pw + 8).toFixed(1) + '" y="' + (cy + 3.5).toFixed(1) + '" text-anchor="start" fill="var(--muted)" font-family="var(--font-label)" font-size="10">' + row.effective_goodput_pct.toFixed(1) + '% / ' + row.mfu_pct.toFixed(1) + '%</text>';
        }});
        return '<svg class="sd-svg" id="cl-svg-mfu" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="Stacked MFU and Effective Goodput breakdown across active configuration and 6 reference presets">'
          + '<rect x="0" y="0" width="' + w + '" height="' + h + '" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
          + legend + gridX + bars
          + '<line x1="' + pl + '" y1="' + (pt + ph) + '" x2="' + (pl + pw) + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>'
          + '<line x1="' + pl + '" y1="' + pt + '" x2="' + pl + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>'
          + '<text x="' + (pl + pw / 2).toFixed(1) + '" y="' + (h - 8) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Share of Peak Cluster FLOPs (%) &#183; Right label: Effective Goodput / Raw MFU</text>'
          + '</svg>';
      }}

      function renderScaleSvg(res) {{
        const w = 720, h = 290, pl = 62, pr = 34, pt = 44, pb = 48;
        const pw = w - pl - pr, ph = h - pt - pb;
        const curve = res.scaling_curve || [];
        const activeGpus = Number(res.parallelism.num_gpus);
        let maxVal = 60;
        curve.forEach(function(ptItem) {{ if (Number(ptItem.mfu_pct) > maxVal) maxVal = Number(ptItem.mfu_pct); }});
        const yMax = maxVal > 65 ? 80 : 70;
        function sx(idx) {{ return pl + (idx / Math.max(1, curve.length - 1)) * pw; }}
        function sy(pct) {{ return pt + ph - (Math.max(0, Math.min(yMax, pct)) / yMax) * ph; }}
        const yTicks = yMax >= 80 ? [0, 20, 40, 60, 80] : [0, 20, 40, 60];
        let gridY = "";
        yTicks.forEach(function(yv) {{
          const y = sy(yv).toFixed(1);
          gridY += '<line x1="' + pl + '" y1="' + y + '" x2="' + (pl + pw) + '" y2="' + y + '" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>';
          gridY += '<text x="' + (pl - 8) + '" y="' + (Number(y) + 4).toFixed(1) + '" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">' + yv + '%</text>';
        }});
        let gridX = "", markers = "";
        const mfuPts = [], gpPts = [];
        curve.forEach(function(ptItem, idx) {{
          const px = sx(idx), pyMfu = sy(Number(ptItem.mfu_pct)), pyGp = sy(Number(ptItem.effective_goodput_pct));
          mfuPts.push(px.toFixed(1) + "," + pyMfu.toFixed(1));
          gpPts.push(px.toFixed(1) + "," + pyGp.toFixed(1));
          gridX += '<line x1="' + px.toFixed(1) + '" y1="' + pt + '" x2="' + px.toFixed(1) + '" y2="' + (pt + ph) + '" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>';
          gridX += '<text x="' + px.toFixed(1) + '" y="' + (pt + ph + 16) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">' + ptItem.num_gpus + '</text>';
          const isSel = Number(ptItem.num_gpus) === activeGpus;
          if (isSel) {{
            markers += '<line x1="' + px.toFixed(1) + '" y1="' + pt + '" x2="' + px.toFixed(1) + '" y2="' + (pt + ph) + '" stroke="var(--hold)" stroke-width="1.6" stroke-dasharray="4 3"/>';
          }}
          markers += '<circle cx="' + px.toFixed(1) + '" cy="' + pyMfu.toFixed(1) + '" r="' + (isSel ? 4.5 : 3.2) + '" fill="var(--mark-1)" stroke="var(--sand)" stroke-width="1.2"/>';
          markers += '<circle cx="' + px.toFixed(1) + '" cy="' + pyGp.toFixed(1) + '" r="' + (isSel ? 5.5 : 3.8) + '" fill="var(--rust)" stroke="var(--sand)" stroke-width="1.4"/>';
          if (idx === 0 || idx === curve.length - 1 || isSel) {{
            markers += '<text x="' + px.toFixed(1) + '" y="' + (pyGp + 16).toFixed(1) + '" text-anchor="middle" fill="var(--rust)" font-family="var(--font-label)" font-size="10" font-weight="700">' + Number(ptItem.effective_goodput_pct).toFixed(1) + '%</text>';
          }}
        }});
        const legend = '<line x1="' + pl + '" y1="20" x2="' + (pl + 20) + '" y2="20" stroke="var(--mark-1)" stroke-width="2" stroke-dasharray="5 3"/>'
          + '<text x="' + (pl + 26) + '" y="24" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Raw MFU (%)</text>'
          + '<line x1="' + (pl + 132) + '" y1="20" x2="' + (pl + 152) + '" y2="20" stroke="var(--rust)" stroke-width="2.5"/>'
          + '<text x="' + (pl + 158) + '" y="24" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Effective Goodput (%) incl. Failures &amp; Ckpt</text>'
          + '<line x1="' + (pl + 412) + '" y1="20" x2="' + (pl + 432) + '" y2="20" stroke="var(--hold)" stroke-width="1.6" stroke-dasharray="4 3"/>'
          + '<text x="' + (pl + 438) + '" y="24" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">Selected Scale (' + activeGpus + ' GPUs)</text>';
        return '<svg class="sd-svg" id="cl-svg-scale" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="Raw MFU versus Effective Goodput scaling curve from 64 to 4,096 GPUs">'
          + '<rect x="0" y="0" width="' + w + '" height="' + h + '" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
          + legend + gridY + gridX
          + '<polyline fill="none" stroke="var(--mark-1)" stroke-width="2" stroke-dasharray="5 3" points="' + mfuPts.join(" ") + '"/>'
          + '<polyline fill="none" stroke="var(--rust)" stroke-width="2.6" points="' + gpPts.join(" ") + '"/>'
          + markers
          + '<line x1="' + pl + '" y1="' + (pt + ph) + '" x2="' + (pl + pw) + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>'
          + '<line x1="' + pl + '" y1="' + pt + '" x2="' + pl + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>'
          + '<text x="' + (pl + pw / 2).toFixed(1) + '" y="' + (h - 8) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Cluster Size (GPUs, log2 scale: 64 to 4,096)</text>'
          + '</svg>';
      }}

      function sanitizeParallelism() {{
        const model = MODEL_CATALOG[document.getElementById("cl-model").value] || MODEL_CATALOG[DEFAULT_CONFIG.model];
        const numGpus = parseInt(document.getElementById("cl-gpus").value, 10);
        let tp = parseInt(document.getElementById("cl-tp").value, 10);
        let pp = parseInt(document.getElementById("cl-pp").value, 10);
        let ep = parseInt(document.getElementById("cl-ep").value, 10);

        tp = largestDivisorAtMost(numGpus, tp);
        pp = largestDivisorAtMost(Math.floor(numGpus / tp), pp);
        const dp = Math.floor(numGpus / (tp * pp));
        ep = model.architecture === "dense" ? 1 : largestDivisorAtMost(dp, ep);

        document.getElementById("cl-tp").value = String(tp);
        document.getElementById("cl-pp").value = String(pp);
        document.getElementById("cl-ep").value = String(ep);
        document.getElementById("cl-ep").disabled = (model.architecture === "dense");
      }}

      function readConfig() {{
        sanitizeParallelism();
        return {{
          model: document.getElementById("cl-model").value,
          gpu: document.getElementById("cl-gpu").value,
          num_gpus: parseInt(document.getElementById("cl-gpus").value, 10),
          sharding: document.getElementById("cl-sharding").value,
          tp: parseInt(document.getElementById("cl-tp").value, 10),
          pp: parseInt(document.getElementById("cl-pp").value, 10),
          ep: parseInt(document.getElementById("cl-ep").value, 10),
          global_batch_tokens_m: parseFloat(document.getElementById("cl-batch").value),
          nvlink_bw_gb_s: parseFloat(document.getElementById("cl-nvlink").value),
          ib_bw_gb_s: parseFloat(document.getElementById("cl-ib").value),
          checkpoint_interval_min: parseFloat(document.getElementById("cl-ckpt").value),
          gpu_mtbf_hours: parseFloat(document.getElementById("cl-mtbf").value),
          recovery_time_min: parseFloat(document.getElementById("cl-rec").value),
          training_tokens_t: parseFloat(document.getElementById("cl-tok").value),
        }};
      }}

      function syncLabels(cfg) {{
        document.getElementById("cl-batch-val").textContent = cfg.global_batch_tokens_m.toFixed(0) + "M tok";
        document.getElementById("cl-nvlink-val").textContent = cfg.nvlink_bw_gb_s.toFixed(0) + " GB/s";
        document.getElementById("cl-ib-val").textContent = cfg.ib_bw_gb_s.toFixed(1) + " GB/s";
        document.getElementById("cl-ckpt-val").textContent = cfg.checkpoint_interval_min.toFixed(0) + " min";
        document.getElementById("cl-mtbf-val").textContent = Math.round(cfg.gpu_mtbf_hours).toLocaleString() + " h";
        document.getElementById("cl-rec-val").textContent = cfg.recovery_time_min.toFixed(0) + " min";
        document.getElementById("cl-tok-val").textContent = cfg.training_tokens_t.toFixed(1) + "T tok";
      }}

      function applyResult(res) {{
        const par = res.parallelism, mb = res.mfu_breakdown, rel = res.reliability, econ = res.economics;
        const banner = document.getElementById("cl-status-banner");
        const healthy = rel.effective_goodput_pct >= 35.0;
        banner.className = "cl-banner " + (healthy ? "cl-banner--ok" : "cl-banner--warn");
        banner.textContent = res.model.name + " on " + par.num_gpus.toLocaleString() + "x " + res.gpu.name
          + " (DP=" + par.dp + "/TP=" + par.tp + "/PP=" + par.pp + "/EP=" + par.ep + "): MFU "
          + mb.mfu_pct.toFixed(2) + "%, Effective Goodput " + rel.effective_goodput_pct.toFixed(2)
          + "%, Run Cost $" + econ.total_cost_usd_m.toFixed(2) + "M.";

        document.getElementById("cl-m-mfu").textContent = mb.mfu_pct.toFixed(2) + "%";
        document.getElementById("cl-m-step").textContent = "Step " + mb.step_time_s.toFixed(2) + "s (ideal " + mb.ideal_compute_s.toFixed(2) + "s)";
        document.getElementById("cl-m-goodput").textContent = rel.effective_goodput_pct.toFixed(2) + "%";
        document.getElementById("cl-m-geff").textContent = "Availability " + rel.goodput_efficiency_pct.toFixed(2) + "%";
        document.getElementById("cl-m-bc").textContent = mb.bubble_and_comm_pct.toFixed(2) + "%";
        document.getElementById("cl-m-bc-sub").textContent = "PP " + mb.pp_bubble_pct.toFixed(2) + "% \u00b7 Comm " + mb.comm_overhead_pct.toFixed(2) + "%";
        document.getElementById("cl-m-mtbf").textContent = rel.cluster_mtbf_hours.toFixed(2) + " h";
        document.getElementById("cl-m-daly").textContent = "Daly opt ckpt: " + rel.daly_optimal_ckpt_min.toFixed(1) + " min";
        document.getElementById("cl-m-days").textContent = econ.training_days.toFixed(1) + " days";
        document.getElementById("cl-m-tps").textContent = Math.round(econ.effective_tokens_per_sec).toLocaleString() + " eff tok/s";
        document.getElementById("cl-m-cost").textContent = "$" + econ.total_cost_usd_m.toFixed(2) + "M";
        document.getElementById("cl-m-cost-t").textContent = "$" + econ.cost_per_trillion_tokens_usd_m.toFixed(2) + "M / 1T tok";

        document.getElementById("cl-s-dp").textContent = par.dp + " / " + par.num_microbatches;
        document.getElementById("cl-s-tp").textContent = mb.tp_comm_pct.toFixed(2) + "%";
        document.getElementById("cl-s-dpc").textContent = mb.dp_comm_pct.toFixed(2) + "%";
        document.getElementById("cl-s-rb").textContent = rel.failure_rollback_pct.toFixed(2) + "%";
        document.getElementById("cl-s-rec").textContent = rel.recovery_downtime_pct.toFixed(2) + "%";
        document.getElementById("cl-s-fail").textContent = rel.expected_failures_per_run.toFixed(1);

        document.getElementById("cl-chart-mfu").innerHTML = renderMfuSvg(res);
        document.getElementById("cl-chart-scale").innerHTML = renderScaleSvg(res);
      }}

      function runSimulation() {{
        const cfg = readConfig();
        syncLabels(cfg);
        if (liveMode) {{
          fetch("/api/cluster-lab/simulate", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(cfg),
          }})
            .then(function(r) {{ return r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status)); }})
            .then(function(res) {{ applyResult(res); }})
            .catch(function() {{ applyResult(simulateClusterStatic(cfg)); }});
        }} else {{
          applyResult(simulateClusterStatic(cfg));
        }}
      }}

      function applyPreset(modelId, gpuId) {{
        const m = MODEL_CATALOG[modelId];
        const g = GPU_CATALOG[gpuId];
        if (!m || !g) return;
        document.getElementById("cl-model").value = modelId;
        document.getElementById("cl-gpu").value = gpuId;
        document.getElementById("cl-gpus").value = String(DEFAULT_CONFIG.num_gpus);
        document.getElementById("cl-tp").value = String(m.default_tp);
        document.getElementById("cl-pp").value = String(m.default_pp);
        document.getElementById("cl-ep").value = String(m.default_ep);
        document.getElementById("cl-nvlink").value = String(g.default_nvlink_bw_gb_s);
        document.getElementById("cl-ib").value = String(g.default_ib_bw_gb_s);
        document.getElementById("cl-mtbf").value = String(g.default_gpu_mtbf_hours);
        document.getElementById("cl-tok").value = String(m.default_training_tokens_t);
        runSimulation();
      }}

      [
        "cl-model", "cl-gpu", "cl-gpus", "cl-sharding", "cl-tp", "cl-pp", "cl-ep",
        "cl-batch", "cl-nvlink", "cl-ib", "cl-ckpt", "cl-mtbf", "cl-rec", "cl-tok"
      ].forEach(function(id) {{
        const el = document.getElementById(id);
        if (el) {{
          el.addEventListener("input", runSimulation);
          el.addEventListener("change", runSimulation);
        }}
      }});

      document.querySelectorAll("[data-model][data-gpu]").forEach(function(btn) {{
        btn.addEventListener("click", function() {{
          document.querySelectorAll("[data-model][data-gpu]").forEach(function(b) {{ b.classList.remove("cl-btn--primary"); }});
          btn.classList.add("cl-btn--primary");
          applyPreset(btn.getAttribute("data-model"), btn.getAttribute("data-gpu"));
        }});
      }});

      sanitizeParallelism();
    }})();
    </script>
    """

    return page_shell("3D Distributed Training & Cluster Goodput Lab", "cluster-lab", body, extra_style=extra_style)
