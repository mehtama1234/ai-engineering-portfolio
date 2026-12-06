"""HTML generator for site/posttrain-lab.html (Post-Training, LoRA/QLoRA & DPO/GRPO Alignment Lab)."""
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

from ai_jobs.posttrain_lab import (
    DEFAULT_CONFIG,
    GIB,
    GPU_CATALOG,
    METHOD_CATALOG,
    MODEL_CATALOG,
    OPTIMIZER_CATALOG,
    load_or_run_receipt,
    simulate_posttrain,
)


def _esc(v: Any) -> str:
    return html.escape(str(v if v is not None else ""), quote=True)


def _fmt_params(count: int) -> str:
    if count >= 1_000_000_000:
        return f"{count / 1e9:.2f}B"
    if count >= 1_000_000:
        return f"{count / 1e6:.1f}M"
    return f"{count:,}"


def _render_kl_win_svg(sim: dict[str, Any]) -> str:
    """Render initial server-side inline theme-aware KL-Divergence vs. Win-Rate SVG."""
    w, h = 680, 340
    pl, pr, pt, pb = 62, 26, 36, 48
    pw, ph = w - pl - pr, h - pt - pb

    align = sim["alignment"]
    curve = sim["training_curve"]
    sweet = float(align["sweet_spot_kl_nats"])
    max_kl = max(sweet * 1.85, float(align["final_kl_nats"]) * 1.12, 8.0)

    def sx(kl: float) -> float:
        clamped = max(0.0, min(max_kl, kl))
        return pl + (clamped / max_kl) * pw

    def sy(score: float) -> float:
        clamped = max(0.30, min(1.00, score))
        return pt + ph - ((clamped - 0.30) / 0.70) * ph

    proxy_pts = " ".join(f"{sx(p['kl_nats']):.1f},{sy(p['proxy_reward']):.1f}" for p in curve)
    win_pts = " ".join(f"{sx(p['kl_nats']):.1f},{sy(p['true_win_rate']):.1f}" for p in curve)

    sweet_x = sx(sweet)
    hack_zone_w = max(0.0, (pl + pw) - sweet_x)

    peak_x = sx(float(align["peak_win_rate_kl_nats"]))
    peak_y = sy(float(align["peak_win_rate"]))
    end_x = sx(float(align["final_kl_nats"]))
    end_y = sy(float(align["final_win_rate"]))
    end_fill = "var(--hold)" if align["reward_hacking_detected"] else "var(--rust)"

    x_steps = 5
    grid_x = "".join(
        f'<line x1="{sx(max_kl * i / x_steps):.1f}" y1="{pt}" x2="{sx(max_kl * i / x_steps):.1f}" y2="{pt + ph}" '
        f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        f'<text x="{sx(max_kl * i / x_steps):.1f}" y="{pt + ph + 18}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11">{max_kl * i / x_steps:.1f}</text>'
        for i in range(x_steps + 1)
    )
    y_ticks = [0.35, 0.50, 0.65, 0.80, 0.95]
    grid_y = "".join(
        f'<line x1="{pl}" y1="{sy(t):.1f}" x2="{pl + pw}" y2="{sy(t):.1f}" '
        f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        f'<text x="{pl - 8}" y="{sy(t) + 4:.1f}" text-anchor="end" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11">{round(t * 100)}%</text>'
        for t in y_ticks
    )

    status_lbl = (
        f"Reward Hacking Drift (-{align['reward_hacking_gap'] * 100:.1f}pp)"
        if align["reward_hacking_detected"]
        else f"Aligned ({align['final_win_rate'] * 100:.1f}% Win-Rate)"
    )

    return (
        f'<svg class="sd-svg" id="pt-svg-kl-win" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="KL divergence versus true win-rate and proxy reward hacking drift curve">'
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
        f'<rect x="{sweet_x:.1f}" y="{pt}" width="{hack_zone_w:.1f}" height="{ph}" fill="var(--hold-wash)" opacity="0.72"/>'
        f"{grid_x}{grid_y}"
        f'<line x1="{sweet_x:.1f}" y1="{pt}" x2="{sweet_x:.1f}" y2="{pt + ph}" '
        f'stroke="var(--line-strong)" stroke-width="1.6" stroke-dasharray="5 4"/>'
        f'<text x="{min(pl + pw - 95, sweet_x + 6):.1f}" y="{pt + 14}" fill="var(--muted)" '
        f'font-family="var(--font-label)" font-size="10.5" font-weight="600">Sweet Spot ({sweet:.1f} nats)</text>'
        f'<polyline fill="none" stroke="var(--muted)" stroke-width="2.2" stroke-dasharray="6 4" points="{proxy_pts}"/>'
        f'<polyline fill="none" stroke="var(--rust)" stroke-width="3" points="{win_pts}"/>'
        f'<circle cx="{peak_x:.1f}" cy="{peak_y:.1f}" r="5.5" fill="var(--mark-1)" stroke="var(--paper)" stroke-width="2"/>'
        f'<circle cx="{end_x:.1f}" cy="{end_y:.1f}" r="6.5" fill="{end_fill}" stroke="var(--paper)" stroke-width="2"/>'
        f'<line x1="{pl}" y1="{pt + ph}" x2="{pl + pw}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<line x1="{pl}" y1="{pt}" x2="{pl}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<text x="{pl}" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="12" font-weight="600">'
        f'{_esc(sim["method_info"]["label"])} &middot; {_esc(status_lbl)}</text>'
        f'<text x="{pl + pw}" y="22" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="11">'
        f'Solid: True Win-Rate &middot; Dashed: Proxy Reward</text>'
        f'<text x="{pl + pw / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11.5" font-weight="600">'
        f'KL Divergence from Reference Policy (nats)</text>'
        f'<text x="18" y="{pt + ph / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 18 {pt + ph / 2:.1f})" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11.5" font-weight="600">'
        f'Win-Rate / Proxy Score</text>'
        f"</svg>"
    )


def _render_loss_vram_svg(sim: dict[str, Any]) -> str:
    """Render initial server-side inline theme-aware Training Loss & Per-GPU VRAM Breakdown SVG."""
    w, h = 680, 340
    pl, pr, pt = 62, 26, 34
    pw = w - pl - pr
    loss_h = 152

    curve = sim["training_curve"]
    mem = sim["memory"]
    cfg = sim["config"]
    max_loss = max(2.2, max(float(p["loss"]) for p in curve) * 1.1)

    def sx(pct: float) -> float:
        return pl + (max(0.0, min(100.0, pct)) / 100.0) * pw

    def sy(loss_val: float) -> float:
        return pt + loss_h - (max(0.0, min(max_loss, loss_val)) / max_loss) * loss_h

    loss_pts = " ".join(f"{sx(p['progress_pct']):.1f},{sy(p['loss']):.1f}" for p in curve)
    area_pts = f"{sx(0):.1f},{pt + loss_h:.1f} {loss_pts} {sx(100):.1f},{pt + loss_h:.1f}"

    grid_x = "".join(
        f'<line x1="{sx(p):.1f}" y1="{pt}" x2="{sx(p):.1f}" y2="{pt + loss_h}" '
        f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        f'<text x="{sx(p):.1f}" y="{pt + loss_h + 15}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{p}%</text>'
        for p in (0, 25, 50, 75, 100)
    )
    grid_y = "".join(
        f'<line x1="{pl}" y1="{sy(max_loss * i / 3):.1f}" x2="{pl + pw}" y2="{sy(max_loss * i / 3):.1f}" '
        f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        f'<text x="{pl - 8}" y="{sy(max_loss * i / 3) + 4:.1f}" text-anchor="end" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{max_loss * i / 3:.2f}</text>'
        for i in range(4)
    )

    # Bottom stacked horizontal bar: Per-GPU VRAM Breakdown vs GPU Limit
    bar_y = 246
    bar_h = 30
    num_gpus = max(1, int(cfg["num_gpus"]))
    shard_div = 1.0 if num_gpus == 1 else num_gpus * 0.94
    base_gpu = float(mem["base_weights_gb"]) / shard_div
    adapt_grad_gpu = (float(mem["adapter_weights_gb"]) + float(mem["gradients_gb"])) / shard_div
    opt_gpu = float(mem["optimizer_gb"]) / shard_div
    act_gpu = float(mem["activations_gb"])
    ovh_gpu = float(mem["overhead_gb"])
    gpu_cap = float(mem["gpu_vram_gb"])
    total_bar = max(gpu_cap * 1.15, float(mem["vram_per_gpu_gb"]) * 1.08, 1.0)

    segments = [
        ("Base Weights", base_gpu, "var(--rust)"),
        ("Adapters+Grads", adapt_grad_gpu, "var(--mark-1)"),
        ("Optimizer", opt_gpu, "var(--mark-2)"),
        ("Activations", act_gpu, "var(--mark-3)"),
        ("Overhead", ovh_gpu, "var(--muted)"),
    ]
    rects = []
    cursor_x = float(pl)
    for _, seg_gb, fill in segments:
        seg_w = max(0.0, (seg_gb / total_bar) * pw)
        if seg_w > 0.3:
            rects.append(
                f'<rect x="{cursor_x:.1f}" y="{bar_y}" width="{seg_w:.1f}" height="{bar_h}" fill="{fill}"/>'
            )
        cursor_x += seg_w

    cap_x = pl + (gpu_cap / total_bar) * pw
    legend_items = []
    lx = pl
    for name, seg_gb, fill in segments:
        legend_items.append(
            f'<rect x="{lx}" y="{bar_y + 42}" width="9" height="9" rx="2" fill="{fill}"/>'
            f'<text x="{lx + 13}" y="{bar_y + 50}" fill="var(--muted)" font-family="var(--font-label)" font-size="10">'
            f'{name} {seg_gb:.1f}G</text>'
        )
        lx += 118

    return (
        f'<svg class="sd-svg" id="pt-svg-loss-vram" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="Training loss convergence curve and per-GPU VRAM breakdown against hardware limit">'
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
        f"{grid_x}{grid_y}"
        f'<polygon points="{area_pts}" fill="var(--rust)" opacity="0.16"/>'
        f'<polyline fill="none" stroke="var(--rust)" stroke-width="2.8" points="{loss_pts}"/>'
        f'<line x1="{pl}" y1="{pt + loss_h}" x2="{pl + pw}" y2="{pt + loss_h}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<line x1="{pl}" y1="{pt}" x2="{pl}" y2="{pt + loss_h}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<text x="{pl}" y="21" fill="var(--ink)" font-family="var(--font-label)" font-size="12" font-weight="600">'
        f'Training Loss Convergence (Final: {sim["alignment"]["final_loss"]:.3f})</text>'
        f'<text x="18" y="{pt + loss_h / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 18 {pt + loss_h / 2:.1f})" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Loss</text>'
        f'<text x="{pl}" y="{bar_y - 10}" fill="var(--ink)" font-family="var(--font-label)" font-size="11.5" font-weight="600">'
        f'Per-GPU VRAM Breakdown: {mem["vram_per_gpu_gb"]:.1f} GB / {gpu_cap:.0f} GB Limit '
        f'({"OOM" if mem["oom"] else "FITS"})</text>'
        f'<rect x="{pl}" y="{bar_y}" width="{pw}" height="{bar_h}" rx="4" fill="var(--paper)" stroke="var(--line)"/>'
        f'{"".join(rects)}'
        f'<line x1="{cap_x:.1f}" y1="{bar_y - 6}" x2="{cap_x:.1f}" y2="{bar_y + bar_h + 6}" '
        f'stroke="var(--hold)" stroke-width="2.2" stroke-dasharray="4 3"/>'
        f'<text x="{min(pl + pw - 2, cap_x + 4):.1f}" y="{bar_y - 10}" fill="var(--hold)" '
        f'font-family="var(--font-label)" font-size="10.5" font-weight="600">{gpu_cap:.0f}G Cap</text>'
        f'{"".join(legend_items)}'
        f"</svg>"
    )


def build_posttrain_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the self-contained Post-Training, LoRA/QLoRA & DPO/GRPO Alignment Lab page."""
    receipt_data = receipt if receipt is not None else load_or_run_receipt()
    default_sim = receipt_data.get("default_simulation") or simulate_posttrain(DEFAULT_CONFIG)
    benchmarks = receipt_data.get("method_benchmarks") or []
    inv_passed = int(receipt_data.get("invariants_passed", 0))
    inv_total = int(receipt_data.get("invariants_total", 8))
    receipt_sha = str(receipt_data.get("receipt_sha256", "unverified"))

    payload_json_safe = json.dumps(
        {
            "models": MODEL_CATALOG,
            "methods": METHOD_CATALOG,
            "optimizers": OPTIMIZER_CATALOG,
            "gpus": GPU_CATALOG,
            "default_config": DEFAULT_CONFIG,
            "gib": GIB,
        }
    ).replace("</", "<\\/")

    model_options = "".join(
        f'<option value="{_esc(k)}"{" selected" if k == DEFAULT_CONFIG["model"] else ""}>'
        f'{_esc(v["name"])} ({v["params_b"]:.0f}B)</option>'
        for k, v in MODEL_CATALOG.items()
    )
    method_options = "".join(
        f'<option value="{_esc(k)}"{" selected" if k == DEFAULT_CONFIG["method"] else ""}>'
        f'{_esc(v["label"])}</option>'
        for k, v in METHOD_CATALOG.items()
    )
    opt_options = "".join(
        f'<option value="{_esc(k)}"{" selected" if k == DEFAULT_CONFIG["optimizer"] else ""}>'
        f'{_esc(v["label"])}</option>'
        for k, v in OPTIMIZER_CATALOG.items()
    )
    gpu_options = "".join(
        f'<option value="{_esc(k)}"{" selected" if k == DEFAULT_CONFIG["gpu"] else ""}>'
        f'{_esc(v["name"])} (${v["hourly_usd"]:.2f}/hr)</option>'
        for k, v in GPU_CATALOG.items()
    )

    bench_rows = "".join(
        f"<tr>"
        f"<td><strong>{_esc(b['label'])}</strong></td>"
        f"<td>{_esc(b['model_name'])}</td>"
        f"<td>{_fmt_params(int(b['trainable_params']))} ({b['trainable_pct']:.2f}%)</td>"
        f"<td>{int(b['num_gpus'])}&times; <code>{_esc(b['gpu'])}</code></td>"
        f"<td>{b['vram_per_gpu_gb']:.1f} / {b['gpu_vram_gb']:.0f} GB</td>"
        f"<td>{b['final_kl_nats']:.2f} nats</td>"
        f"<td>{b['final_win_rate'] * 100:.1f}%</td>"
        f"<td>${b['total_cost_usd']:,.2f} ({b['gpu_hours']:.1f} GPUh)</td>"
        f"</tr>"
        for b in benchmarks
    )

    initial_kl_svg = _render_kl_win_svg(default_sim)
    initial_loss_svg = _render_loss_vram_svg(default_sim)

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .pt-wrap, .pt-wrap * { box-sizing:border-box; }
    .pt-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .pt-presets { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
    .pt-btn { display:inline-block; padding:9px 13px; border-radius:var(--radius-mark); font:600 12px/1.15 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .pt-btn:hover { border-color:var(--rust); }
    .pt-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .pt-btn--primary:hover { opacity:0.92; }
    .pt-workbench { display:grid; grid-template-columns:minmax(0,0.95fr) minmax(0,1.25fr); gap:16px; align-items:start; }
    .pt-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .pt-panel h3 { margin:0 0 10px; font:600 15px/1.3 var(--font-display); color:var(--ink); }
    .pt-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .pt-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .pt-field--full { grid-column:1 / -1; }
    .pt-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .pt-label strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .pt-select { width:100%; max-width:100%; min-width:0; padding:8px 10px; border:1px solid var(--control-border); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); font:500 13.5px/1.3 var(--font-body); }
    .pt-range { width:100%; max-width:100%; accent-color:var(--rust); cursor:pointer; }
    .pt-checkrow { display:flex; align-items:center; gap:8px; padding:7px 10px; border:1px solid var(--line); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); font-size:13.5px; cursor:pointer; min-width:0; }
    .pt-checkrow input { accent-color:var(--rust); flex:0 0 auto; }
    .pt-banner { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--line); font-size:14px; line-height:1.45; color:var(--ink); margin-bottom:12px; }
    .pt-banner--ok { border-left:4px solid var(--rust); background:var(--peach-soft); }
    .pt-banner--alert { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .pt-metrics { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .pt-metric { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .pt-metric__k { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .pt-metric__v { font:700 15.5px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:3px; overflow-wrap:anywhere; }
    .pt-metric__sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .pt-charts { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:14px; margin-top:14px; }
    .pt-chart-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px; min-width:0; }
    .pt-chart-card h3 { margin:0 0 8px; font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .pt-vram-track { width:100%; height:10px; border-radius:999px; background:var(--paper); border:1px solid var(--line); overflow:hidden; margin:6px 0 12px; }
    .pt-vram-fill { height:100%; background:var(--rust); transition:width 0.15s ease; }
    .pt-vram-fill.is-oom { background:var(--hold); }
    .pt-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:8px 0 0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    @media (max-width:920px) {
      .pt-workbench, .pt-charts { grid-template-columns:1fr; }
    }
    @media (max-width:640px) {
      .pt-controls, .pt-metrics { grid-template-columns:1fr; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Post-Training &amp; Alignment</span>
            <span class="ev-pill">{len(MODEL_CATALOG)} Scales &middot; {len(METHOD_CATALOG)} Methods</span>
          </div>
          <h1>Post-Training, LoRA/QLoRA &amp; DPO/GRPO Alignment Lab</h1>
          <p class="sd-hero__ans">Model exact trainable parameter counts, FP32 vs. 8-bit paged AdamW optimizer VRAM, activation checkpointing savings, KL-divergence reward-hacking drift, and GPU-hour training budgets across 7B, 32B, and 70B models.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#posttrain-lab">Launch Simulator</a>
            <a class="sd-btn" href="roofline.html">GPU Roofline Lab</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>{len(METHOD_CATALOG)} Methods</strong><span>SFT / LoRA / QLoRA / DPO / GRPO</span></div>
          <div class="sd-stat"><strong id="pt-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{inv_passed}/{inv_total} Pass</strong><span>CI Alignment Invariants</span></div>
          <div class="sd-stat"><strong><code>{_esc(receipt_sha[:10])}</code></strong><span>Receipt SHA-256</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap pt-wrap" id="posttrain-lab">
      <section class="sd-sec">
        <h2>Interactive Fine-Tuning &amp; RL Alignment Controls</h2>
        <p class="sd-lead" id="pt-mode-note">Detecting runtime mode...</p>

        <div class="pt-presets">
          <button type="button" class="pt-btn pt-btn--primary" data-preset="qlora_32b_h100">32B QLoRA (2x H100)</button>
          <button type="button" class="pt-btn" data-preset="grpo_7b_aligned">7B GRPO Aligned</button>
          <button type="button" class="pt-btn" data-preset="grpo_reward_hack">7B GRPO Reward Hacking</button>
          <button type="button" class="pt-btn" data-preset="sft_70b_oom">70B Full SFT (OOM)</button>
        </div>

        <div class="pt-workbench">
          <div class="pt-panel">
            <h3>Model, Adapter &amp; Alignment Hyperparameters</h3>
            <div class="pt-controls">
              <label class="pt-field">
                <span class="pt-label">Base Model</span>
                <select id="pt-model" class="pt-select">{model_options}</select>
              </label>
              <label class="pt-field">
                <span class="pt-label">Post-Training Method</span>
                <select id="pt-method" class="pt-select">{method_options}</select>
              </label>
              <label class="pt-field">
                <span class="pt-label">Optimizer State</span>
                <select id="pt-opt" class="pt-select">{opt_options}</select>
              </label>
              <label class="pt-field">
                <span class="pt-label">GPU Accelerator</span>
                <select id="pt-gpu" class="pt-select">{gpu_options}</select>
              </label>
              <label class="pt-field">
                <span class="pt-label">Target Modules</span>
                <select id="pt-targets" class="pt-select">
                  <option value="all_linear"{" selected" if DEFAULT_CONFIG["target_modules"] == "all_linear" else ""}>All Linear (Attn + MLP)</option>
                  <option value="attn_only"{" selected" if DEFAULT_CONFIG["target_modules"] == "attn_only" else ""}>Attention Projections Only</option>
                </select>
              </label>
              <label class="pt-field">
                <span class="pt-label">GPU Count <strong id="pt-gpus-val">{DEFAULT_CONFIG['num_gpus']}</strong></span>
                <input id="pt-gpus" class="pt-range" type="range" min="1" max="32" step="1" value="{DEFAULT_CONFIG['num_gpus']}"/>
              </label>
              <label class="pt-field">
                <span class="pt-label">LoRA Rank (r) <strong id="pt-rank-val">{DEFAULT_CONFIG['lora_rank']}</strong></span>
                <input id="pt-rank" class="pt-range" type="range" min="4" max="256" step="4" value="{DEFAULT_CONFIG['lora_rank']}"/>
              </label>
              <label class="pt-field">
                <span class="pt-label">Sequence Length <strong id="pt-seq-val">{DEFAULT_CONFIG['seq_len']}</strong></span>
                <input id="pt-seq" class="pt-range" type="range" min="512" max="16384" step="512" value="{DEFAULT_CONFIG['seq_len']}"/>
              </label>
              <label class="pt-field">
                <span class="pt-label">Micro-Batch Size <strong id="pt-mbs-val">{DEFAULT_CONFIG['micro_batch_size']}</strong></span>
                <input id="pt-mbs" class="pt-range" type="range" min="1" max="32" step="1" value="{DEFAULT_CONFIG['micro_batch_size']}"/>
              </label>
              <label class="pt-field">
                <span class="pt-label">Dataset Tokens (M) <strong id="pt-tok-val">{int(DEFAULT_CONFIG['dataset_tokens_m'])}M</strong></span>
                <input id="pt-tok" class="pt-range" type="range" min="5" max="200" step="5" value="{int(DEFAULT_CONFIG['dataset_tokens_m'])}"/>
              </label>
              <label class="pt-field">
                <span class="pt-label">Epochs <strong id="pt-epochs-val">{DEFAULT_CONFIG['epochs']:.1f}</strong></span>
                <input id="pt-epochs" class="pt-range" type="range" min="0.5" max="6.0" step="0.5" value="{DEFAULT_CONFIG['epochs']}"/>
              </label>
              <label class="pt-field">
                <span class="pt-label">Learning Rate (1e-5) <strong id="pt-lr-val">{DEFAULT_CONFIG['learning_rate_1e5']:.1f}e-5</strong></span>
                <input id="pt-lr" class="pt-range" type="range" min="1.0" max="25.0" step="0.5" value="{DEFAULT_CONFIG['learning_rate_1e5']}"/>
              </label>
              <label class="pt-field">
                <span class="pt-label">KL Penalty (&beta;) <strong id="pt-beta-val">{DEFAULT_CONFIG['kl_beta']:.3f}</strong></span>
                <input id="pt-beta" class="pt-range" type="range" min="0.005" max="0.25" step="0.005" value="{DEFAULT_CONFIG['kl_beta']}"/>
              </label>
              <label class="pt-field">
                <span class="pt-label">GRPO Group Size (G) <strong id="pt-grpo-val">{DEFAULT_CONFIG['grpo_group_size']}</strong></span>
                <input id="pt-grpo" class="pt-range" type="range" min="2" max="16" step="2" value="{DEFAULT_CONFIG['grpo_group_size']}"/>
              </label>
              <label class="pt-checkrow pt-field--full">
                <input id="pt-ckpt" type="checkbox"{" checked" if DEFAULT_CONFIG["activation_checkpointing"] else ""}/>
                <span>Activation Checkpointing (cuts activation VRAM &gt;8x at 1.28x recompute cost)</span>
              </label>
            </div>
          </div>

          <div class="pt-panel">
            <h3>Memory Ceiling, Alignment Drift &amp; Budget</h3>
            <div id="pt-status-banner" class="pt-banner pt-banner--ok">
              Ready: inspecting deterministic post-training VRAM, KL-drift, and GPU-hour economics.
            </div>
            <div class="pt-label" style="margin-bottom:2px;">
              <span>Per-GPU VRAM Footprint</span>
              <strong id="pt-vram-label">{default_sim['memory']['vram_per_gpu_gb']:.1f} / {default_sim['memory']['gpu_vram_gb']:.0f} GB ({default_sim['memory']['vram_utilization_pct']:.1f}%)</strong>
            </div>
            <div class="pt-vram-track">
              <div id="pt-vram-fill" class="pt-vram-fill" style="width:{min(100.0, default_sim['memory']['vram_utilization_pct']):.1f}%;"></div>
            </div>
            <div class="pt-metrics">
              <div class="pt-metric">
                <div class="pt-metric__k">Trainable Params</div>
                <div class="pt-metric__v" id="pt-m-params">{_fmt_params(default_sim['parameters']['trainable_params'])}</div>
                <div class="pt-metric__sub" id="pt-m-pct">{default_sim['parameters']['trainable_pct']:.3f}% of {default_sim['model_info']['params_b']:.0f}B</div>
              </div>
              <div class="pt-metric">
                <div class="pt-metric__k">Optimizer + Act VRAM</div>
                <div class="pt-metric__v" id="pt-m-opt">{default_sim['memory']['optimizer_gb']:.2f} / {default_sim['memory']['activations_gb']:.2f} GB</div>
                <div class="pt-metric__sub" id="pt-m-ckpt">Ckpt saves {default_sim['memory']['ckpt_savings_gb']:.1f} GB</div>
              </div>
              <div class="pt-metric">
                <div class="pt-metric__k">Min GPUs Required</div>
                <div class="pt-metric__v" id="pt-m-mingpus">{default_sim['memory']['min_gpus_required']}</div>
                <div class="pt-metric__sub" id="pt-m-headroom">Headroom: {default_sim['memory']['vram_headroom_gb']:.1f} GB</div>
              </div>
              <div class="pt-metric">
                <div class="pt-metric__k">Final KL Drift</div>
                <div class="pt-metric__v" id="pt-m-kl">{default_sim['alignment']['final_kl_nats']:.2f} nats</div>
                <div class="pt-metric__sub" id="pt-m-sweet">Sweet spot: {default_sim['alignment']['sweet_spot_kl_nats']:.1f} nats</div>
              </div>
              <div class="pt-metric">
                <div class="pt-metric__k">True Win-Rate</div>
                <div class="pt-metric__v" id="pt-m-win">{default_sim['alignment']['final_win_rate'] * 100:.1f}%</div>
                <div class="pt-metric__sub" id="pt-m-proxy">Proxy: {default_sim['alignment']['final_proxy_reward'] * 100:.1f}% &middot; Peak: {default_sim['alignment']['peak_win_rate'] * 100:.1f}%</div>
              </div>
              <div class="pt-metric">
                <div class="pt-metric__k">Training Budget</div>
                <div class="pt-metric__v" id="pt-m-cost">${default_sim['economics']['total_cost_usd']:,.2f}</div>
                <div class="pt-metric__sub" id="pt-m-hrs">{default_sim['economics']['gpu_hours']:.1f} GPUh ({default_sim['economics']['wall_hours']:.2f}h wall)</div>
              </div>
            </div>
          </div>
        </div>

        <div class="pt-charts">
          <div class="pt-chart-card">
            <h3>KL-Divergence vs. Win-Rate &amp; Reward-Hacking Drift</h3>
            <div id="pt-chart-kl">{initial_kl_svg}</div>
          </div>
          <div class="pt-chart-card">
            <h3>Training Loss Convergence &amp; Per-GPU VRAM Breakdown</h3>
            <div id="pt-chart-loss">{initial_loss_svg}</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>5-Method Verified Post-Training Baseline Matrix</h2>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>Method</th>
                <th>Base Model</th>
                <th>Trainable Params</th>
                <th>Cluster</th>
                <th>VRAM / GPU</th>
                <th>Final KL</th>
                <th>Win-Rate</th>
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
          <p>All <code>{len(METHOD_CATALOG)}</code> post-training methods across <code>{len(MODEL_CATALOG)}</code> model scales and <code>{inv_passed}/{inv_total}</code> memory/alignment invariants are deterministically verified and sealed with SHA-256.</p>
          <p style="font-size:13px;color:var(--muted);margin-top:6px;">Receipt SHA-256: <code>{_esc(receipt_sha)}</code></p>
          <pre class="pt-pre">env PYTHONPATH=src python3 -m ai_jobs.posttrain_lab --verify-all
env PYTHONPATH=src python3 -m ai_jobs.posttrain_lab --verify-receipt experiments/results/posttrain_receipt.json</pre>
        </div>
      </section>
    </main>

    <script>
    (function() {{
      const payload = {payload_json_safe};
      const MODEL_CATALOG = payload.models;
      const METHOD_CATALOG = payload.methods;
      const OPTIMIZER_CATALOG = payload.optimizers;
      const GPU_CATALOG = payload.gpus;
      const DEFAULT_CONFIG = payload.default_config;
      const GIB = payload.gib;

      let liveMode = false;
      const modeBadge = document.getElementById("pt-mode-badge");
      const modeNote = document.getElementById("pt-mode-note");

      fetch("runtime-mode.json")
        .then(function(r) {{ return r.ok ? r.json() : {{ mode: "static_browser" }}; }})
        .then(function(d) {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          modeBadge.textContent = liveMode ? "LIVE PYTHON" : "STATIC JS";
          modeNote.textContent = liveMode
            ? "Live Python Backend active: configurations simulate via POST /api/posttrain/simulate using src/ai_jobs/posttrain_lab.py."
            : "Static GitHub Pages mode: deterministic in-browser physics mirrors src/ai_jobs/posttrain_lab.py with zero API calls.";
        }})
        .catch(function() {{
          liveMode = false;
          modeBadge.textContent = "STATIC JS";
          modeNote.textContent = "Static browser simulator active with exact Python alignment physics parity.";
        }});

      function escHtml(v) {{
        return String(v == null ? "" : v)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;")
          .replace(/'/g, "&#39;");
      }}

      function fmtParams(count) {{
        if (count >= 1e9) return (count / 1e9).toFixed(2) + "B";
        if (count >= 1e6) return (count / 1e6).toFixed(1) + "M";
        return String(count);
      }}

      function round2(v) {{
        return Math.round((v + Number.EPSILON) * 100) / 100;
      }}

      function round4(v) {{
        return Math.round((v + Number.EPSILON) * 10000) / 10000;
      }}

      function simulatePosttrainStatic(rawCfg) {{
        const merged = Object.assign({{}}, DEFAULT_CONFIG, rawCfg || {{}});
        const modelKey = String(merged.model);
        const methodKey = String(merged.method);
        const optKey = String(merged.optimizer);
        const gpuKey = String(merged.gpu);
        const targetModules = String(merged.target_modules);

        const model = MODEL_CATALOG[modelKey];
        const method = METHOD_CATALOG[methodKey];
        const opt = OPTIMIZER_CATALOG[optKey];
        const gpu = GPU_CATALOG[gpuKey];

        const numGpus = Math.max(1, Math.min(64, parseInt(merged.num_gpus, 10)));
        const loraRank = Math.max(4, Math.min(256, parseInt(merged.lora_rank, 10)));
        const seqLen = Math.max(256, Math.min(32768, parseInt(merged.seq_len, 10)));
        const microBatchSize = Math.max(1, Math.min(64, parseInt(merged.micro_batch_size, 10)));
        const activationCheckpointing = Boolean(merged.activation_checkpointing);
        const datasetTokensM = Math.max(0.01, Math.min(2000.0, Number(merged.dataset_tokens_m)));
        const epochs = Math.max(0.5, Math.min(8.0, Number(merged.epochs)));
        const learningRate1e5 = Math.max(0.5, Math.min(50.0, Number(merged.learning_rate_1e5)));
        const klBeta = Math.max(0.005, Math.min(0.50, Number(merged.kl_beta)));
        const grpoGroupSize = Math.max(2, Math.min(32, parseInt(merged.grpo_group_size, 10)));

        const totalParams = Math.round(model.params_b * 1e9);
        const d = model.hidden_dim;
        const dKv = model.kv_heads * model.head_dim;
        const dFf = model.intermediate_dim;
        const numLayers = model.layers;

        let trainableParams;
        if (!method.adapter_based) {{
          trainableParams = totalParams;
        }} else if (targetModules === "attn_only") {{
          trainableParams = numLayers * loraRank * (6 * d + 2 * dKv);
        }} else {{
          trainableParams = numLayers * loraRank * (9 * d + 2 * dKv + 3 * dFf);
        }}
        const trainablePct = (trainableParams / totalParams) * 100.0;
        const frozenParams = totalParams - trainableParams;

        const baseWeightsGb = (totalParams * method.base_weight_bytes) / GIB;
        const adapterWeightsGb = !method.adapter_based ? 0.0 : (trainableParams * 2.0) / GIB;
        const gradientsGb = (trainableParams * 2.0) / GIB;
        const optimizerGb = (trainableParams * opt.bytes_per_param) / GIB;
        const effectiveSeqMult = methodKey === "grpo" ? (1.0 + 0.35 * grpoGroupSize) : Number(method.seq_mult);

        const actBytes = activationCheckpointing
          ? microBatchSize * seqLen * d * (2.0 * numLayers + 34.0) * effectiveSeqMult
          : microBatchSize * seqLen * d * (34.0 * numLayers) * effectiveSeqMult;
        const activationsGb = actBytes / GIB;
        const activationsNoCkptGb = (microBatchSize * seqLen * d * (34.0 * numLayers) * effectiveSeqMult) / GIB;
        const ckptSavingsGb = activationsNoCkptGb - activationsGb;

        const overheadGb = 1.8 + 0.04 * (baseWeightsGb + adapterWeightsGb);
        const totalStateGb = baseWeightsGb + adapterWeightsGb + gradientsGb + optimizerGb;
        const shardEff = numGpus === 1 ? 1.0 : 0.94;
        const shardedStateGbPerGpu = totalStateGb / (numGpus * shardEff);
        const vramPerGpuGb = shardedStateGbPerGpu + activationsGb + overheadGb;
        const gpuVramGb = Number(gpu.vram_gb);
        const vramHeadroomGb = gpuVramGb - vramPerGpuGb;
        const vramUtilizationPct = (vramPerGpuGb / gpuVramGb) * 100.0;
        const oom = vramPerGpuGb > gpuVramGb;

        const availableForState = gpuVramGb - activationsGb - overheadGb;
        let minGpusRequired = null;
        if (availableForState > 0.0) {{
          if (totalStateGb <= availableForState) {{
            minGpusRequired = 1;
          }} else {{
            minGpusRequired = Math.max(2, Math.ceil(totalStateGb / (0.94 * availableForState)));
          }}
        }}

        const optScale = epochs * Math.pow(learningRate1e5 / 5.0, 0.45);
        const klRegFactor = Math.pow(0.04 / klBeta, method.kl_beta_exp);
        const rankCapacity = !method.adapter_based ? 1.0 : Math.min(1.08, 0.86 + 0.055 * Math.log2(loraRank));
        const sweet = Number(method.sweet_spot_kl);

        const trainingCurve = [];
        let peakWinRateRaw = -1.0;
        let peakWinRateKlRaw = 0.0;
        let finalKlRaw = 0.0;
        let finalLossRaw = 0.0;
        let finalProxyRaw = 0.0;
        let finalWinRaw = 0.0;

        for (let stepIdx = 0; stepIdx <= 12; stepIdx++) {{
          const u = stepIdx / 12.0;
          const klNats = method.kl_drift_rate * optScale * klRegFactor * Math.pow(u, 1.35) * 4.5;
          const loss = method.loss_floor + (method.loss_start - method.loss_floor) * Math.exp(-2.6 * u * Math.pow(optScale, 0.5));
          const proxyReward = Math.min(0.99, 0.50 + method.proxy_gain * (1.0 - Math.exp(-0.55 * klNats)) + 0.015 * Math.sqrt(klNats));
          const gain = method.base_win_rate_gain * rankCapacity * (1.0 - Math.exp(-klNats / (0.42 * sweet)));
          const hackPen = method.overopt_penalty_rate * Math.pow(Math.max(0.0, klNats - sweet), 1.45);
          const trueWinRate = Math.max(0.35, Math.min(0.95, 0.50 + gain - hackPen));

          if (trueWinRate > peakWinRateRaw) {{
            peakWinRateRaw = trueWinRate;
            peakWinRateKlRaw = klNats;
          }}
          if (stepIdx === 12) {{
            finalKlRaw = klNats;
            finalLossRaw = loss;
            finalProxyRaw = proxyReward;
            finalWinRaw = trueWinRate;
          }}
          trainingCurve.push({{
            step_idx: stepIdx,
            progress_pct: round2(u * 100.0),
            loss: round4(loss),
            kl_nats: round2(klNats),
            proxy_reward: round4(proxyReward),
            true_win_rate: round4(trueWinRate),
          }});
        }}

        const rewardHackingGapRaw = Math.max(0.0, peakWinRateRaw - finalWinRaw);
        const rewardHackingDetected = (finalKlRaw > sweet * 1.35) && (rewardHackingGapRaw >= 0.015);

        const totalTokens = datasetTokensM * 1e6 * epochs * effectiveSeqMult;
        const ckptComputeMult = activationCheckpointing ? 1.28 : 1.0;
        const totalFlops = method.flops_per_param_token * totalParams * totalTokens * method.step_overhead_mult * ckptComputeMult;
        const scaleEff = numGpus === 1 ? 1.0 : Math.max(0.55, 1.0 - 0.04 * Math.log2(numGpus));
        const clusterTflops = gpu.bf16_tflops * numGpus * method.mfu * scaleEff;
        const wallHours = totalFlops / (clusterTflops * 1e12 * 3600.0);
        const gpuHours = wallHours * numGpus;
        const totalCostUsd = gpuHours * gpu.hourly_usd;
        const costPer1mTokensUsd = totalCostUsd / Math.max(0.001, datasetTokensM * epochs);

        return {{
          config: {{
            model: modelKey,
            method: methodKey,
            optimizer: optKey,
            gpu: gpuKey,
            num_gpus: numGpus,
            lora_rank: loraRank,
            target_modules: targetModules,
            seq_len: seqLen,
            micro_batch_size: microBatchSize,
            activation_checkpointing: activationCheckpointing,
            dataset_tokens_m: round2(datasetTokensM),
            epochs: round2(epochs),
            learning_rate_1e5: round2(learningRate1e5),
            kl_beta: round4(klBeta),
            grpo_group_size: grpoGroupSize,
          }},
          model_info: {{
            id: model.id,
            name: model.name,
            params_b: model.params_b,
            layers: numLayers,
            hidden_dim: d,
          }},
          method_info: {{
            id: method.id,
            label: method.label,
            adapter_based: Boolean(method.adapter_based),
          }},
          parameters: {{
            total_params: totalParams,
            trainable_params: trainableParams,
            frozen_params: frozenParams,
            trainable_pct: round4(trainablePct),
          }},
          memory: {{
            base_weights_gb: round2(baseWeightsGb),
            adapter_weights_gb: round2(adapterWeightsGb),
            gradients_gb: round2(gradientsGb),
            optimizer_gb: round2(optimizerGb),
            activations_gb: round2(activationsGb),
            activations_no_ckpt_gb: round2(activationsNoCkptGb),
            ckpt_savings_gb: round2(ckptSavingsGb),
            overhead_gb: round2(overheadGb),
            sharded_state_gb_per_gpu: round2(shardedStateGbPerGpu),
            vram_per_gpu_gb: round2(vramPerGpuGb),
            gpu_vram_gb: round2(gpuVramGb),
            vram_headroom_gb: round2(vramHeadroomGb),
            vram_utilization_pct: round2(vramUtilizationPct),
            oom: oom,
            min_gpus_required: minGpusRequired,
          }},
          alignment: {{
            final_loss: round4(finalLossRaw),
            final_kl_nats: round2(finalKlRaw),
            sweet_spot_kl_nats: round2(sweet),
            final_win_rate: round4(finalWinRaw),
            final_proxy_reward: round4(finalProxyRaw),
            peak_win_rate: round4(peakWinRateRaw),
            peak_win_rate_kl_nats: round2(peakWinRateKlRaw),
            reward_hacking_gap: round4(rewardHackingGapRaw),
            reward_hacking_detected: rewardHackingDetected,
          }},
          economics: {{
            wall_hours: round2(wallHours),
            gpu_hours: round2(gpuHours),
            total_cost_usd: round2(totalCostUsd),
            cost_per_1m_tokens_usd: round2(costPer1mTokensUsd),
            cluster_tflops: round2(clusterTflops),
          }},
          training_curve: trainingCurve,
          mode: "static_browser_simulator",
        }};
      }}

      function renderKlWinSvg(sim) {{
        const w = 680, h = 340, pl = 62, pr = 26, pt = 36, pb = 48;
        const pw = w - pl - pr, ph = h - pt - pb;
        const align = sim.alignment, curve = sim.training_curve;
        const sweet = Number(align.sweet_spot_kl_nats);
        const maxKl = Math.max(sweet * 1.85, Number(align.final_kl_nats) * 1.12, 8.0);
        const sx = function(kl) {{ return pl + (Math.max(0, Math.min(maxKl, kl)) / maxKl) * pw; }};
        const sy = function(sc) {{ return pt + ph - ((Math.max(0.30, Math.min(1.00, sc)) - 0.30) / 0.70) * ph; }};

        const proxyPts = curve.map(function(p) {{ return sx(p.kl_nats).toFixed(1) + "," + sy(p.proxy_reward).toFixed(1); }}).join(" ");
        const winPts = curve.map(function(p) {{ return sx(p.kl_nats).toFixed(1) + "," + sy(p.true_win_rate).toFixed(1); }}).join(" ");
        const sweetX = sx(sweet);
        const hackZoneW = Math.max(0, (pl + pw) - sweetX);
        const peakX = sx(align.peak_win_rate_kl_nats), peakY = sy(align.peak_win_rate);
        const endX = sx(align.final_kl_nats), endY = sy(align.final_win_rate);
        const endFill = align.reward_hacking_detected ? "var(--hold)" : "var(--rust)";

        let grid = "";
        for (let i = 0; i <= 5; i++) {{
          const kl = maxKl * i / 5;
          const x = sx(kl).toFixed(1);
          grid += '<line x1="' + x + '" y1="' + pt + '" x2="' + x + '" y2="' + (pt + ph) + '" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>';
          grid += '<text x="' + x + '" y="' + (pt + ph + 18) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11">' + kl.toFixed(1) + '</text>';
        }}
        [0.35, 0.50, 0.65, 0.80, 0.95].forEach(function(t) {{
          const y = sy(t).toFixed(1);
          grid += '<line x1="' + pl + '" y1="' + y + '" x2="' + (pl + pw) + '" y2="' + y + '" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>';
          grid += '<text x="' + (pl - 8) + '" y="' + (Number(y) + 4).toFixed(1) + '" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="11">' + Math.round(t * 100) + '%</text>';
        }});
        const statusLbl = align.reward_hacking_detected
          ? "Reward Hacking Drift (-" + (align.reward_hacking_gap * 100).toFixed(1) + "pp)"
          : "Aligned (" + (align.final_win_rate * 100).toFixed(1) + "% Win-Rate)";
        return (
          '<svg class="sd-svg" id="pt-svg-kl-win" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="KL divergence versus true win-rate and proxy reward hacking drift curve">' +
          '<rect x="0" y="0" width="' + w + '" height="' + h + '" rx="6" fill="var(--sand)" stroke="var(--line)"/>' +
          '<rect x="' + sweetX.toFixed(1) + '" y="' + pt + '" width="' + hackZoneW.toFixed(1) + '" height="' + ph + '" fill="var(--hold-wash)" opacity="0.72"/>' +
          grid +
          '<line x1="' + sweetX.toFixed(1) + '" y1="' + pt + '" x2="' + sweetX.toFixed(1) + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.6" stroke-dasharray="5 4"/>' +
          '<text x="' + Math.min(pl + pw - 95, sweetX + 6).toFixed(1) + '" y="' + (pt + 14) + '" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5" font-weight="600">Sweet Spot (' + sweet.toFixed(1) + ' nats)</text>' +
          '<polyline fill="none" stroke="var(--muted)" stroke-width="2.2" stroke-dasharray="6 4" points="' + proxyPts + '"/>' +
          '<polyline fill="none" stroke="var(--rust)" stroke-width="3" points="' + winPts + '"/>' +
          '<circle cx="' + peakX.toFixed(1) + '" cy="' + peakY.toFixed(1) + '" r="5.5" fill="var(--mark-1)" stroke="var(--paper)" stroke-width="2"/>' +
          '<circle cx="' + endX.toFixed(1) + '" cy="' + endY.toFixed(1) + '" r="6.5" fill="' + endFill + '" stroke="var(--paper)" stroke-width="2"/>' +
          '<line x1="' + pl + '" y1="' + (pt + ph) + '" x2="' + (pl + pw) + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>' +
          '<line x1="' + pl + '" y1="' + pt + '" x2="' + pl + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>' +
          '<text x="' + pl + '" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="12" font-weight="600">' + escHtml(sim.method_info.label) + ' &middot; ' + escHtml(statusLbl) + '</text>' +
          '<text x="' + (pl + pw) + '" y="22" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="11">Solid: True Win-Rate &middot; Dashed: Proxy Reward</text>' +
          '<text x="' + (pl + pw / 2).toFixed(1) + '" y="' + (h - 10) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11.5" font-weight="600">KL Divergence from Reference Policy (nats)</text>' +
          '<text x="18" y="' + (pt + ph / 2).toFixed(1) + '" text-anchor="middle" transform="rotate(-90 18 ' + (pt + ph / 2).toFixed(1) + ')" fill="var(--muted)" font-family="var(--font-label)" font-size="11.5" font-weight="600">Win-Rate / Proxy Score</text>' +
          '</svg>'
        );
      }}

      function renderLossVramSvg(sim) {{
        const w = 680, h = 340, pl = 62, pr = 26, pt = 34, lossH = 152;
        const pw = w - pl - pr;
        const curve = sim.training_curve, mem = sim.memory, cfg = sim.config;
        const maxLoss = Math.max(2.2, Math.max.apply(null, curve.map(function(p) {{ return p.loss; }})) * 1.1);
        const sx = function(pct) {{ return pl + (Math.max(0, Math.min(100, pct)) / 100.0) * pw; }};
        const sy = function(lv) {{ return pt + lossH - (Math.max(0, Math.min(maxLoss, lv)) / maxLoss) * lossH; }};
        const lossPts = curve.map(function(p) {{ return sx(p.progress_pct).toFixed(1) + "," + sy(p.loss).toFixed(1); }}).join(" ");
        const areaPts = sx(0).toFixed(1) + "," + (pt + lossH).toFixed(1) + " " + lossPts + " " + sx(100).toFixed(1) + "," + (pt + lossH).toFixed(1);

        let grid = "";
        [0, 25, 50, 75, 100].forEach(function(p) {{
          const x = sx(p).toFixed(1);
          grid += '<line x1="' + x + '" y1="' + pt + '" x2="' + x + '" y2="' + (pt + lossH) + '" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>';
          grid += '<text x="' + x + '" y="' + (pt + lossH + 15) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">' + p + '%</text>';
        }});
        for (let i = 0; i <= 3; i++) {{
          const val = maxLoss * i / 3;
          const y = sy(val).toFixed(1);
          grid += '<line x1="' + pl + '" y1="' + y + '" x2="' + (pl + pw) + '" y2="' + y + '" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>';
          grid += '<text x="' + (pl - 8) + '" y="' + (Number(y) + 4).toFixed(1) + '" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">' + val.toFixed(2) + '</text>';
        }}

        const barY = 246, barH = 30;
        const numGpus = Math.max(1, cfg.num_gpus);
        const shardDiv = numGpus === 1 ? 1.0 : numGpus * 0.94;
        const segments = [
          ["Base Weights", mem.base_weights_gb / shardDiv, "var(--rust)"],
          ["Adapters+Grads", (mem.adapter_weights_gb + mem.gradients_gb) / shardDiv, "var(--mark-1)"],
          ["Optimizer", mem.optimizer_gb / shardDiv, "var(--mark-2)"],
          ["Activations", mem.activations_gb, "var(--mark-3)"],
          ["Overhead", mem.overhead_gb, "var(--muted)"],
        ];
        const gpuCap = mem.gpu_vram_gb;
        const totalBar = Math.max(gpuCap * 1.15, mem.vram_per_gpu_gb * 1.08, 1.0);
        let rects = "", cursorX = pl, legend = "", lx = pl;
        segments.forEach(function(seg) {{
          const segW = Math.max(0, (seg[1] / totalBar) * pw);
          if (segW > 0.3) {{
            rects += '<rect x="' + cursorX.toFixed(1) + '" y="' + barY + '" width="' + segW.toFixed(1) + '" height="' + barH + '" fill="' + seg[2] + '"/>';
          }}
          cursorX += segW;
          legend += '<rect x="' + lx + '" y="' + (barY + 42) + '" width="9" height="9" rx="2" fill="' + seg[2] + '"/>';
          legend += '<text x="' + (lx + 13) + '" y="' + (barY + 50) + '" fill="var(--muted)" font-family="var(--font-label)" font-size="10">' + seg[0] + ' ' + seg[1].toFixed(1) + 'G</text>';
          lx += 118;
        }});
        const capX = pl + (gpuCap / totalBar) * pw;
        return (
          '<svg class="sd-svg" id="pt-svg-loss-vram" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="Training loss convergence curve and per-GPU VRAM breakdown">' +
          '<rect x="0" y="0" width="' + w + '" height="' + h + '" rx="6" fill="var(--sand)" stroke="var(--line)"/>' +
          grid +
          '<polygon points="' + areaPts + '" fill="var(--rust)" opacity="0.16"/>' +
          '<polyline fill="none" stroke="var(--rust)" stroke-width="2.8" points="' + lossPts + '"/>' +
          '<line x1="' + pl + '" y1="' + (pt + lossH) + '" x2="' + (pl + pw) + '" y2="' + (pt + lossH) + '" stroke="var(--line-strong)" stroke-width="1.5"/>' +
          '<line x1="' + pl + '" y1="' + pt + '" x2="' + pl + '" y2="' + (pt + lossH) + '" stroke="var(--line-strong)" stroke-width="1.5"/>' +
          '<text x="' + pl + '" y="21" fill="var(--ink)" font-family="var(--font-label)" font-size="12" font-weight="600">Training Loss Convergence (Final: ' + sim.alignment.final_loss.toFixed(3) + ')</text>' +
          '<text x="18" y="' + (pt + lossH / 2).toFixed(1) + '" text-anchor="middle" transform="rotate(-90 18 ' + (pt + lossH / 2).toFixed(1) + ')" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Loss</text>' +
          '<text x="' + pl + '" y="' + (barY - 10) + '" fill="var(--ink)" font-family="var(--font-label)" font-size="11.5" font-weight="600">Per-GPU VRAM Breakdown: ' + mem.vram_per_gpu_gb.toFixed(1) + ' GB / ' + gpuCap.toFixed(0) + ' GB Limit (' + (mem.oom ? "OOM" : "FITS") + ')</text>' +
          '<rect x="' + pl + '" y="' + barY + '" width="' + pw + '" height="' + barH + '" rx="4" fill="var(--paper)" stroke="var(--line)"/>' +
          rects +
          '<line x1="' + capX.toFixed(1) + '" y1="' + (barY - 6) + '" x2="' + capX.toFixed(1) + '" y2="' + (barY + barH + 6) + '" stroke="var(--hold)" stroke-width="2.2" stroke-dasharray="4 3"/>' +
          '<text x="' + Math.min(pl + pw - 2, capX + 4).toFixed(1) + '" y="' + (barY - 10) + '" fill="var(--hold)" font-family="var(--font-label)" font-size="10.5" font-weight="600">' + gpuCap.toFixed(0) + 'G Cap</text>' +
          legend +
          '</svg>'
        );
      }}

      function readConfig() {{
        return {{
          model: document.getElementById("pt-model").value,
          method: document.getElementById("pt-method").value,
          optimizer: document.getElementById("pt-opt").value,
          gpu: document.getElementById("pt-gpu").value,
          target_modules: document.getElementById("pt-targets").value,
          num_gpus: parseInt(document.getElementById("pt-gpus").value, 10),
          lora_rank: parseInt(document.getElementById("pt-rank").value, 10),
          seq_len: parseInt(document.getElementById("pt-seq").value, 10),
          micro_batch_size: parseInt(document.getElementById("pt-mbs").value, 10),
          dataset_tokens_m: parseFloat(document.getElementById("pt-tok").value),
          epochs: parseFloat(document.getElementById("pt-epochs").value),
          learning_rate_1e5: parseFloat(document.getElementById("pt-lr").value),
          kl_beta: parseFloat(document.getElementById("pt-beta").value),
          grpo_group_size: parseInt(document.getElementById("pt-grpo").value, 10),
          activation_checkpointing: document.getElementById("pt-ckpt").checked,
        }};
      }}

      function syncLabels(cfg) {{
        document.getElementById("pt-gpus-val").textContent = String(cfg.num_gpus);
        document.getElementById("pt-rank-val").textContent = String(cfg.lora_rank);
        document.getElementById("pt-seq-val").textContent = String(cfg.seq_len);
        document.getElementById("pt-mbs-val").textContent = String(cfg.micro_batch_size);
        document.getElementById("pt-tok-val").textContent = Math.round(cfg.dataset_tokens_m) + "M";
        document.getElementById("pt-epochs-val").textContent = cfg.epochs.toFixed(1);
        document.getElementById("pt-lr-val").textContent = cfg.learning_rate_1e5.toFixed(1) + "e-5";
        document.getElementById("pt-beta-val").textContent = cfg.kl_beta.toFixed(3);
        document.getElementById("pt-grpo-val").textContent = String(cfg.grpo_group_size);
      }}

      function applyResult(res) {{
        const mem = res.memory, align = res.alignment, econ = res.economics, params = res.parameters;
        const banner = document.getElementById("pt-status-banner");
        if (mem.oom) {{
          banner.className = "pt-banner pt-banner--alert";
          banner.textContent = "OOM DETECTED: " + mem.vram_per_gpu_gb.toFixed(1) + " GB/GPU exceeds " + mem.gpu_vram_gb.toFixed(0) + " GB VRAM limit. Switch to QLoRA or 8-bit Paged AdamW, enable checkpointing, or scale to " + (mem.min_gpus_required == null ? "larger GPUs" : mem.min_gpus_required + "+ GPUs") + ".";
        }} else if (align.reward_hacking_detected) {{
          banner.className = "pt-banner pt-banner--alert";
          banner.textContent = "REWARD HACKING DETECTED: KL drifted to " + align.final_kl_nats.toFixed(2) + " nats (sweet spot " + align.sweet_spot_kl_nats.toFixed(1) + "). Proxy reward climbed to " + (align.final_proxy_reward * 100).toFixed(1) + "% while true win-rate fell " + (align.reward_hacking_gap * 100).toFixed(1) + "pp from peak (" + (align.peak_win_rate * 100).toFixed(1) + "% -> " + (align.final_win_rate * 100).toFixed(1) + "%). Raise KL beta or stop earlier.";
        }} else {{
          banner.className = "pt-banner pt-banner--ok";
          banner.textContent = "HEALTHY RUN: " + mem.vram_headroom_gb.toFixed(1) + " GB VRAM headroom/GPU; KL " + align.final_kl_nats.toFixed(2) + " nats yields " + (align.final_win_rate * 100).toFixed(1) + "% true win-rate at $" + econ.total_cost_usd.toFixed(2) + " total cost.";
        }}

        document.getElementById("pt-vram-label").textContent = mem.vram_per_gpu_gb.toFixed(1) + " / " + mem.gpu_vram_gb.toFixed(0) + " GB (" + mem.vram_utilization_pct.toFixed(1) + "%)";
        const fill = document.getElementById("pt-vram-fill");
        fill.style.width = Math.min(100, mem.vram_utilization_pct).toFixed(1) + "%";
        fill.className = mem.oom ? "pt-vram-fill is-oom" : "pt-vram-fill";

        document.getElementById("pt-m-params").textContent = fmtParams(params.trainable_params);
        document.getElementById("pt-m-pct").textContent = params.trainable_pct.toFixed(3) + "% of " + res.model_info.params_b.toFixed(0) + "B";
        document.getElementById("pt-m-opt").textContent = mem.optimizer_gb.toFixed(2) + " / " + mem.activations_gb.toFixed(2) + " GB";
        document.getElementById("pt-m-ckpt").textContent = "Ckpt saves " + mem.ckpt_savings_gb.toFixed(1) + " GB";
        document.getElementById("pt-m-mingpus").textContent = mem.min_gpus_required == null ? "N/A" : String(mem.min_gpus_required);
        document.getElementById("pt-m-headroom").textContent = "Headroom: " + mem.vram_headroom_gb.toFixed(1) + " GB";
        document.getElementById("pt-m-kl").textContent = align.final_kl_nats.toFixed(2) + " nats";
        document.getElementById("pt-m-sweet").textContent = "Sweet spot: " + align.sweet_spot_kl_nats.toFixed(1) + " nats";
        document.getElementById("pt-m-win").textContent = (align.final_win_rate * 100).toFixed(1) + "%";
        document.getElementById("pt-m-proxy").textContent = "Proxy: " + (align.final_proxy_reward * 100).toFixed(1) + "% \u00b7 Peak: " + (align.peak_win_rate * 100).toFixed(1) + "%";
        document.getElementById("pt-m-cost").textContent = "$" + econ.total_cost_usd.toFixed(2);
        document.getElementById("pt-m-hrs").textContent = econ.gpu_hours.toFixed(1) + " GPUh (" + econ.wall_hours.toFixed(2) + "h wall)";

        document.getElementById("pt-chart-kl").innerHTML = renderKlWinSvg(res);
        document.getElementById("pt-chart-loss").innerHTML = renderLossVramSvg(res);
      }}

      function runSimulation() {{
        const cfg = readConfig();
        syncLabels(cfg);
        if (liveMode) {{
          fetch("/api/posttrain/simulate", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(cfg),
          }})
            .then(function(r) {{ return r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status)); }})
            .then(function(res) {{ applyResult(res); }})
            .catch(function() {{ applyResult(simulatePosttrainStatic(cfg)); }});
        }} else {{
          applyResult(simulatePosttrainStatic(cfg));
        }}
      }}

      const PRESETS = {{
        qlora_32b_h100: {{ model: "base_32b", method: "qlora", optimizer: "paged_adamw_8bit", gpu: "h100_80gb", target_modules: "all_linear", num_gpus: 2, lora_rank: 16, seq_len: 2048, micro_batch_size: 4, dataset_tokens_m: 20, epochs: 2.0, learning_rate_1e5: 5.0, kl_beta: 0.04, grpo_group_size: 8, activation_checkpointing: true }},
        grpo_7b_aligned: {{ model: "base_7b", method: "grpo", optimizer: "paged_adamw_8bit", gpu: "h100_80gb", target_modules: "all_linear", num_gpus: 2, lora_rank: 32, seq_len: 2048, micro_batch_size: 4, dataset_tokens_m: 15, epochs: 2.0, learning_rate_1e5: 5.0, kl_beta: 0.05, grpo_group_size: 8, activation_checkpointing: true }},
        grpo_reward_hack: {{ model: "base_7b", method: "grpo", optimizer: "paged_adamw_8bit", gpu: "h100_80gb", target_modules: "all_linear", num_gpus: 2, lora_rank: 32, seq_len: 2048, micro_batch_size: 4, dataset_tokens_m: 25, epochs: 5.0, learning_rate_1e5: 8.0, kl_beta: 0.005, grpo_group_size: 12, activation_checkpointing: true }},
        sft_70b_oom: {{ model: "base_70b", method: "sft", optimizer: "adamw_fp32", gpu: "h100_80gb", target_modules: "all_linear", num_gpus: 1, lora_rank: 16, seq_len: 2048, micro_batch_size: 4, dataset_tokens_m: 20, epochs: 2.0, learning_rate_1e5: 5.0, kl_beta: 0.04, grpo_group_size: 8, activation_checkpointing: true }},
      }};

      function applyPreset(name) {{
        const p = PRESETS[name];
        if (!p) return;
        document.getElementById("pt-model").value = p.model;
        document.getElementById("pt-method").value = p.method;
        document.getElementById("pt-opt").value = p.optimizer;
        document.getElementById("pt-gpu").value = p.gpu;
        document.getElementById("pt-targets").value = p.target_modules;
        document.getElementById("pt-gpus").value = String(p.num_gpus);
        document.getElementById("pt-rank").value = String(p.lora_rank);
        document.getElementById("pt-seq").value = String(p.seq_len);
        document.getElementById("pt-mbs").value = String(p.micro_batch_size);
        document.getElementById("pt-tok").value = String(p.dataset_tokens_m);
        document.getElementById("pt-epochs").value = String(p.epochs);
        document.getElementById("pt-lr").value = String(p.learning_rate_1e5);
        document.getElementById("pt-beta").value = String(p.kl_beta);
        document.getElementById("pt-grpo").value = String(p.grpo_group_size);
        document.getElementById("pt-ckpt").checked = Boolean(p.activation_checkpointing);
        runSimulation();
      }}

      ["pt-model", "pt-method", "pt-opt", "pt-gpu", "pt-targets", "pt-gpus", "pt-rank", "pt-seq", "pt-mbs", "pt-tok", "pt-epochs", "pt-lr", "pt-beta", "pt-grpo", "pt-ckpt"].forEach(function(id) {{
        const el = document.getElementById(id);
        if (el) {{
          el.addEventListener("input", runSimulation);
          el.addEventListener("change", runSimulation);
        }}
      }});

      document.querySelectorAll("[data-preset]").forEach(function(btn) {{
        btn.addEventListener("click", function() {{
          document.querySelectorAll("[data-preset]").forEach(function(b) {{ b.classList.remove("pt-btn--primary"); }});
          btn.classList.add("pt-btn--primary");
          applyPreset(btn.getAttribute("data-preset"));
        }});
      }});
    }})();
    </script>
    """

    return page_shell("Post-Training & Alignment Lab", "posttrain-lab", body, extra_style=extra_style)
