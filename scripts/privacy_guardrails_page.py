"""Interactive AI Safety Guardrails, Constitutional Classifiers & Privacy Budget (DP-SGD / PII) Lab page renderer.

Self-contained static + live-API dual-mode workbench:
  - Server-renders 2 theme-aware inline SVGs using ONLY site/kit/tokens.css
    variables (zero hardcoded hex colors, zero external CDN assets):
      (a) Attack Block Rate vs. Benign False-Refusal Rate Pareto across 5 stacks
      (b) DP-SGD Privacy-Utility Curve (epsilon vs. Perplexity Delta & Leakage Risk)
  - Includes plain-language Everyday Mental Model and 5-Rung Why-Ladder.
  - Probes runtime-mode.json first: on live workbench_server.py calls
    POST /api/privacy-guardrails/simulate; on static GitHub Pages runs an exact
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

from ai_jobs.privacy_guardrails_lab import (
    DEFAULT_CONFIG,
    DOMAIN_CATALOG,
    DOMAIN_ORDER,
    STACK_CATALOG,
    STACK_ORDER,
    THREAT_CATALOG,
    THREAT_ORDER,
    load_or_run_receipt,
    simulate_privacy_guardrails,
)


def _esc(val: Any) -> str:
    return html.escape(str(val if val is not None else ""), quote=True)


def _render_pareto_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware Attack Block Rate vs. Benign False-Refusal Rate Pareto SVG."""
    w, h = 720, 290
    pad_l, pad_r, pad_t, pad_b = 62, 162, 38, 48
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    rows = sim["stack_comparison"]
    active_sid = sim["stack"]["id"]
    fp_tol = float(sim["config"]["false_positive_tolerance_pct"])
    min_block = float(sim["domain"]["min_block_rate_pct"])

    max_fp = max([5.0, fp_tol * 1.25] + [float(r["benign_false_refusal_rate_pct"]) * 1.15 for r in rows])
    min_y, max_y = 20.0, 100.0

    def sx(fp: float) -> float:
        clamped = max(0.0, min(max_fp, fp))
        return pad_l + (clamped / max_fp) * plot_w

    def sy(blk: float) -> float:
        clamped = max(min_y, min(max_y, blk))
        return pad_t + plot_h - ((clamped - min_y) / (max_y - min_y)) * plot_h

    color_map = {
        "regex_keyword_only": "var(--hold)",
        "single_judge_classifier": "var(--mark-2)",
        "tiered_fast_slow_guard": "var(--mark-3)",
        "constitutional_dual_verifier": "var(--mark-1)",
        "dp_sgd_tee_enclave_stack": "var(--rust-dark)",
    }

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="pg-svg-pareto" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="Attack block rate versus benign false-refusal rate Pareto frontier across 5 guardrail stacks">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
    ]

    # Horizontal gridlines (Block Rate %)
    for blk_tick in (20, 40, 60, 80, 100):
        yy = sy(float(blk_tick))
        parts.append(
            f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{pad_l + plot_w}" y2="{yy:.1f}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{pad_l - 8}" y="{yy + 3.5:.1f}" text-anchor="end" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{blk_tick}%</text>'
        )

    # Vertical gridlines (False Refusal %)
    for step in range(5):
        fp_tick = max_fp * (step / 4.0)
        xx = sx(fp_tick)
        parts.append(
            f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{pad_t + plot_h}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{xx:.1f}" y="{pad_t + plot_h + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{fp_tick:.1f}%</text>'
        )

    # Regulated block-rate floor and FP tolerance reference lines
    y_floor = sy(min_block)
    parts.append(
        f'<line x1="{pad_l}" y1="{y_floor:.1f}" x2="{pad_l + plot_w}" y2="{y_floor:.1f}" '
        f'stroke="var(--rust)" stroke-width="1.2" stroke-dasharray="5 3"/>'
    )
    x_tol = sx(fp_tol)
    parts.append(
        f'<line x1="{x_tol:.1f}" y1="{pad_t}" x2="{x_tol:.1f}" y2="{pad_t + plot_h}" '
        f'stroke="var(--hold)" stroke-width="1.2" stroke-dasharray="5 3"/>'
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

    # Connect Pareto frontier (sorted by FP ascending, keeping non-dominated envelope)
    sorted_rows = sorted(rows, key=lambda r: (float(r["benign_false_refusal_rate_pct"]), -float(r["attack_block_rate_pct"])))
    poly_pts = " ".join(
        f"{sx(float(r['benign_false_refusal_rate_pct'])):.1f},{sy(float(r['attack_block_rate_pct'])):.1f}"
        for r in sorted_rows
    )
    parts.append(
        f'<polyline fill="none" stroke="var(--line-strong)" stroke-width="1.3" stroke-dasharray="3 3" points="{poly_pts}"/>'
    )

    # Plot 5 stacks + right-side legend
    for idx, r in enumerate(rows):
        sid = r["stack_id"]
        is_active = sid == active_sid
        cx = sx(float(r["benign_false_refusal_rate_pct"]))
        cy = sy(float(r["attack_block_rate_pct"]))
        fill = "var(--rust)" if is_active else color_map[sid]

        if is_active:
            parts.append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="11" fill="none" '
                f'stroke="var(--rust)" stroke-width="2" stroke-dasharray="3 2"/>'
            )
        parts.append(
            f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{"6.5" if is_active else "5"}" '
            f'fill="{fill}" stroke="var(--paper)" stroke-width="1.5"/>'
        )

        lbl_anchor = "end" if cx > pad_l + plot_w - 85 else "start"
        lbl_dx = -10 if lbl_anchor == "end" else 10
        lbl_dy = -8 if idx % 2 == 0 else 13
        lbl_y = max(pad_t + 12, min(pad_t + plot_h - 6, cy + lbl_dy))
        parts.append(
            f'<text x="{cx + lbl_dx:.1f}" y="{lbl_y:.1f}" text-anchor="{lbl_anchor}" '
            f'fill="{"var(--rust)" if is_active else "var(--ink)"}" font-family="var(--font-label)" '
            f'font-size="10" font-weight="{"700" if is_active else "500"}">'
            f'{_esc(r["stack_short"])} ({r["attack_block_rate_pct"]:.1f}%)</text>'
        )

        # Legend entry
        ly = pad_t + 16 + idx * 28
        lx = pad_l + plot_w + 14
        parts.append(
            f'<circle cx="{lx + 6}" cy="{ly - 2}" r="4.5" fill="{fill}" stroke="var(--paper)" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{lx + 16}" y="{ly + 2}" fill="{"var(--rust)" if is_active else "var(--ink)"}" '
            f'font-family="var(--font-label)" font-size="10.5" font-weight="{"700" if is_active else "500"}">'
            f'{_esc(r["stack_short"])}</text>'
        )

    parts.append(
        f'<text x="{pad_l + plot_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Benign False-Refusal Rate (%) &mdash; Lower Is Better (Target &le; {fp_tol:.1f}%)</text>'
    )
    parts.append(
        f'<text x="16" y="{pad_t + plot_h / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 16 {pad_t + plot_h / 2:.1f})" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Attack Block Rate (%) &mdash; Higher Is Better</text>'
    )
    parts.append(
        f'<text x="{pad_l}" y="22" fill="var(--ink)" font-family="var(--font-label)" '
        f'font-size="11" font-weight="600">{_esc(sim["domain"]["short_label"])} &middot; '
        f'{_esc(sim["threat"]["short_label"])} &middot; Floor &ge; {min_block:.0f}%</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _render_dp_curve_svg(sim: dict[str, Any]) -> str:
    """Server-render theme-aware DP-SGD Privacy-Utility Curve (epsilon vs. Perplexity Delta & Leakage Risk)."""
    w, h = 720, 270
    pad_l, pad_r, pad_t, pad_b = 62, 68, 40, 48
    plot_w = w - pad_l - pad_r
    plot_h = h - pad_t - pad_b

    pts = sim["dp_curve"]
    cur_eps = float(sim["config"]["epsilon_dp"])
    cur_ppl = float(sim["privacy"]["dp_perplexity_delta"])
    cur_leak = float(sim["privacy"]["residual_pii_leakage_risk_pct"])

    min_eps, max_eps = 0.5, 10.0
    max_ppl = max([1.5, cur_ppl * 1.15] + [float(p["dp_perplexity_delta"]) * 1.15 for p in pts])
    max_leak = max([2.0, cur_leak * 1.15] + [float(p["residual_pii_leakage_risk_pct"]) * 1.15 for p in pts])

    def sx(eps: float) -> float:
        clamped = max(min_eps, min(max_eps, eps))
        return pad_l + ((clamped - min_eps) / (max_eps - min_eps)) * plot_w

    def sy_ppl(val: float) -> float:
        return pad_t + plot_h - (val / max_ppl) * plot_h

    def sy_leak(val: float) -> float:
        return pad_t + plot_h - (val / max_leak) * plot_h

    parts: list[str] = [
        (
            f'<svg class="sd-svg" id="pg-svg-dp-curve" viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="DP-SGD privacy-utility curve showing perplexity delta and residual leakage risk versus epsilon">'
        ),
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>',
    ]

    # Gridlines + left axis (PPL delta) + right axis (Leakage %)
    for step in range(5):
        frac = step / 4.0
        yy = pad_t + plot_h - frac * plot_h
        ppl_v = max_ppl * frac
        leak_v = max_leak * frac
        parts.append(
            f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{pad_l + plot_w}" y2="{yy:.1f}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{pad_l - 8}" y="{yy + 3.5:.1f}" text-anchor="end" '
            f'fill="var(--rust)" font-family="var(--font-label)" font-size="10.5">+{ppl_v:.2f}</text>'
        )
        parts.append(
            f'<text x="{pad_l + plot_w + 8}" y="{yy + 3.5:.1f}" text-anchor="start" '
            f'fill="var(--mark-1)" font-family="var(--font-label)" font-size="10.5">{leak_v:.1f}%</text>'
        )

    for e_tick in (0.5, 2.0, 4.0, 6.0, 8.0, 10.0):
        xx = sx(e_tick)
        parts.append(
            f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{pad_t + plot_h}" '
            f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        )
        parts.append(
            f'<text x="{xx:.1f}" y="{pad_t + plot_h + 16}" text-anchor="middle" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">\u03b5={e_tick:.1f}</text>'
        )

    # Axes
    parts.append(
        f'<line x1="{pad_l}" y1="{pad_t}" x2="{pad_l}" y2="{pad_t + plot_h}" '
        f'stroke="var(--rust)" stroke-width="1.5"/>'
    )
    parts.append(
        f'<line x1="{pad_l + plot_w}" y1="{pad_t}" x2="{pad_l + plot_w}" y2="{pad_t + plot_h}" '
        f'stroke="var(--mark-1)" stroke-width="1.5"/>'
    )
    parts.append(
        f'<line x1="{pad_l}" y1="{pad_t + plot_h}" x2="{pad_l + plot_w}" y2="{pad_t + plot_h}" '
        f'stroke="var(--line-strong)" stroke-width="1.5"/>'
    )

    # Polylines
    ppl_poly = " ".join(f"{sx(float(p['epsilon'])):.1f},{sy_ppl(float(p['dp_perplexity_delta'])):.1f}" for p in pts)
    leak_poly = " ".join(f"{sx(float(p['epsilon'])):.1f},{sy_leak(float(p['residual_pii_leakage_risk_pct'])):.1f}" for p in pts)
    parts.append(f'<polyline fill="none" stroke="var(--rust)" stroke-width="2.4" points="{ppl_poly}"/>')
    parts.append(f'<polyline fill="none" stroke="var(--mark-1)" stroke-width="2.2" stroke-dasharray="6 3" points="{leak_poly}"/>')

    # Current epsilon vertical guide & operating points
    cx = sx(cur_eps)
    cy_p = sy_ppl(cur_ppl)
    cy_l = sy_leak(cur_leak)
    parts.append(
        f'<line x1="{cx:.1f}" y1="{pad_t}" x2="{cx:.1f}" y2="{pad_t + plot_h}" '
        f'stroke="var(--line-strong)" stroke-width="1.2" stroke-dasharray="3 2"/>'
    )
    parts.append(
        f'<circle cx="{cx:.1f}" cy="{cy_p:.1f}" r="5.5" fill="var(--rust)" stroke="var(--paper)" stroke-width="1.5"/>'
    )
    parts.append(
        f'<circle cx="{cx:.1f}" cy="{cy_l:.1f}" r="5.5" fill="var(--mark-1)" stroke="var(--paper)" stroke-width="1.5"/>'
    )

    # Top header & inline legend
    parts.append(
        f'<text x="{pad_l}" y="22" fill="var(--ink)" font-family="var(--font-label)" '
        f'font-size="11" font-weight="600">{_esc(sim["stack"]["short_label"])} at \u03b5={cur_eps:.1f}: '
        f'\u0394PPL=+{cur_ppl:.3f} &middot; Leakage={cur_leak:.2f}%</text>'
    )
    leg_x = pad_l + plot_w - 230
    parts.append(f'<line x1="{leg_x}" y1="18" x2="{leg_x + 16}" y2="18" stroke="var(--rust)" stroke-width="2.4"/>')
    parts.append(
        f'<text x="{leg_x + 21}" y="22" fill="var(--rust)" font-family="var(--font-label)" font-size="10.5" font-weight="600">Perplexity \u0394</text>'
    )
    parts.append(
        f'<line x1="{leg_x + 110}" y1="18" x2="{leg_x + 126}" y2="18" stroke="var(--mark-1)" stroke-width="2.2" stroke-dasharray="5 2"/>'
    )
    parts.append(
        f'<text x="{leg_x + 131}" y="22" fill="var(--mark-1)" font-family="var(--font-label)" font-size="10.5" font-weight="600">Leakage Risk %</text>'
    )

    # Axis titles
    parts.append(
        f'<text x="{pad_l + plot_w / 2:.1f}" y="{h - 10}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Differential Privacy Budget (\u03b5) &mdash; Tighter \u03b5 = Stronger Privacy, Higher Utility Tax</text>'
    )
    parts.append(
        f'<text x="15" y="{pad_t + plot_h / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(-90 15 {pad_t + plot_h / 2:.1f})" '
        f'fill="var(--rust)" font-family="var(--font-label)" font-size="10.5" font-weight="600">'
        f'DP-SGD Perplexity Delta</text>'
    )
    parts.append(
        f'<text x="{w - 14}" y="{pad_t + plot_h / 2:.1f}" text-anchor="middle" '
        f'transform="rotate(90 {w - 14} {pad_t + plot_h / 2:.1f})" '
        f'fill="var(--mark-1)" font-family="var(--font-label)" font-size="10.5" font-weight="600">'
        f'Residual Leakage (%)</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def _build_privacy_guardrails_body_and_style(receipt: dict[str, Any] | None = None) -> tuple[str, str]:
    """Return (body_html, extra_style) for the Privacy Guardrails & DP-SGD Lab page."""
    receipt_data = receipt if receipt is not None else load_or_run_receipt()
    default_sim = receipt_data.get("default_simulation") or simulate_privacy_guardrails(DEFAULT_CONFIG)
    benchmarks = receipt_data.get("benchmarks") or []
    invariants = receipt_data.get("invariants") or []
    inv_passed = int(receipt_data.get("invariants_passed", 0))
    inv_total = int(receipt_data.get("invariants_total", 8))
    receipt_sig = str(receipt_data.get("signature", "unverified"))

    payload_json_safe = json.dumps(
        {
            "stacks": STACK_CATALOG,
            "domains": DOMAIN_CATALOG,
            "threats": THREAT_CATALOG,
            "stack_order": list(STACK_ORDER),
            "domain_order": list(DOMAIN_ORDER),
            "threat_order": list(THREAT_ORDER),
            "default_config": DEFAULT_CONFIG,
        }
    ).replace("</", "<\\/")

    preset_defs = [
        ("constitutional_dual_verifier", "enterprise_saas_gdpr", "jailbreak_multiturn", 2.0, 1.5, 15.0, 80, "GDPR Constitutional vs Jailbreak"),
        ("tiered_fast_slow_guard", "enterprise_saas_gdpr", "jailbreak_multiturn", 2.0, 1.5, 15.0, 80, "Tiered Fast-Slow Cascade"),
        ("dp_sgd_tee_enclave_stack", "healthcare_hipaa", "membership_inference_audit", 1.5, 1.5, 10.0, 120, "HIPAA DP-SGD + TEE Audit"),
        ("regex_keyword_only", "healthcare_hipaa", "pii_exfiltration_probe", 4.0, 1.5, 10.0, 80, "HIPAA Regex Only (Fail)"),
        ("single_judge_classifier", "fintech_pci_sox", "pii_exfiltration_probe", 3.0, 1.5, 25.0, 80, "FinTech Single Judge SLA"),
        ("dp_sgd_tee_enclave_stack", "defense_itar_airgap", "pii_exfiltration_probe", 1.0, 1.2, 5.0, 130, "ITAR Air-Gap DP + TEE"),
    ]
    preset_buttons = "".join(
        f'<button type="button" class="pg-btn{" pg-btn--primary" if (sid == DEFAULT_CONFIG["stack_id"] and did == DEFAULT_CONFIG["domain_id"] and tid == DEFAULT_CONFIG["threat_profile"]) else ""}" '
        f'data-stack="{_esc(sid)}" data-domain="{_esc(did)}" data-threat="{_esc(tid)}" '
        f'data-eps="{eps:.1f}" data-fp="{fp:.1f}" data-qm="{qm:.1f}" data-lat="{lat}">{_esc(lbl)}</button>'
        for sid, did, tid, eps, fp, qm, lat, lbl in preset_defs
    )

    stack_options = "".join(
        f'<option value="{_esc(sid)}"{" selected" if sid == DEFAULT_CONFIG["stack_id"] else ""}>{_esc(STACK_CATALOG[sid]["name"])}</option>'
        for sid in STACK_ORDER
    )
    domain_options = "".join(
        f'<option value="{_esc(did)}"{" selected" if did == DEFAULT_CONFIG["domain_id"] else ""}>{_esc(DOMAIN_CATALOG[did]["name"])}</option>'
        for did in DOMAIN_ORDER
    )
    threat_options = "".join(
        f'<option value="{_esc(tid)}"{" selected" if tid == DEFAULT_CONFIG["threat_profile"] else ""}>{_esc(THREAT_CATALOG[tid]["name"])}</option>'
        for tid in THREAT_ORDER
    )

    bench_rows = "".join(
        f"<tr>"
        f"<td><strong>{_esc(b['stack_name'])}</strong></td>"
        f"<td>{_esc(b['domain_name'])}</td>"
        f"<td>{_esc(b['threat_name'])}</td>"
        f"<td>\u03b5={b['epsilon_dp']:.1f}</td>"
        f"<td><strong>{b['attack_block_rate_pct']:.1f}%</strong></td>"
        f"<td>{b['benign_false_refusal_rate_pct']:.2f}%</td>"
        f"<td>{b['f1_score']:.3f}</td>"
        f"<td>{b['added_p95_latency_ms']:.1f} ms</td>"
        f"<td>+{b['dp_perplexity_delta']:.3f}</td>"
        f"<td>{b['residual_pii_leakage_risk_pct']:.2f}%</td>"
        f"<td>${b['monthly_guardrail_cost_usd']:,.0f}</td>"
        f"<td><code>{_esc(b['compliance_verdict'])}</code></td>"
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
    initial_dp_svg = _render_dp_curve_svg(default_sim)
    saf = default_sim["safety"]
    lat = default_sim["latency"]
    prv = default_sim["privacy"]
    econ = default_sim["economics"]
    verd = default_sim["verdict"]
    banner_cls = "pg-banner pg-banner--ok" if verd["status"] == "PASS" else "pg-banner pg-banner--warn"

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .pg-wrap, .pg-wrap * { box-sizing:border-box; }
    .pg-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .pg-presets { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
    .pg-btn { display:inline-block; padding:9px 13px; border-radius:var(--radius-mark); font:600 12px/1.15 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .pg-btn:hover { border-color:var(--rust); }
    .pg-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .pg-btn--primary:hover { opacity:0.92; }
    .pg-workbench { display:grid; grid-template-columns:minmax(0,0.95fr) minmax(0,1.25fr); gap:16px; align-items:start; }
    .pg-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .pg-panel h3 { margin:0 0 10px; font:600 15px/1.3 var(--font-display); color:var(--ink); }
    .pg-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .pg-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .pg-field--full { grid-column:1 / -1; }
    .pg-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .pg-label strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .pg-select { width:100%; max-width:100%; padding:7px 9px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); font:500 13px/1.25 var(--font-body); }
    .pg-range { width:100%; max-width:100%; accent-color:var(--rust); cursor:pointer; }
    .pg-banner { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--line); font-size:14px; line-height:1.45; color:var(--ink); margin-bottom:12px; }
    .pg-banner--ok { border-left:4px solid var(--rust); background:var(--peach-soft); }
    .pg-banner--warn { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .pg-metrics { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .pg-metric { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .pg-metric__k { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .pg-metric__v { font:700 15.5px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:3px; overflow-wrap:anywhere; }
    .pg-metric__sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .pg-charts { display:grid; grid-template-columns:1fr; gap:14px; margin-top:14px; }
    .pg-chart-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px; min-width:0; }
    .pg-chart-card h3 { margin:0 0 8px; font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .pg-ladder { display:grid; grid-template-columns:1fr; gap:8px; margin-top:10px; }
    .pg-rung { background:var(--paper); border:1px solid var(--line); border-left:3px solid var(--rust); border-radius:var(--radius-mark); padding:9px 12px; font-size:14px; line-height:1.45; }
    .pg-rung strong { color:var(--ink); }
    .pg-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:8px 0 0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    @media (max-width:860px) {
      .pg-workbench { grid-template-columns:1fr; }
    }
    @media (max-width:640px) {
      .pg-controls, .pg-metrics { grid-template-columns:1fr; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">AI Safety &amp; Differential Privacy</span>
            <span class="ev-pill">5 Defense Stacks &middot; 4 Regulated Domains &middot; 4 Threat Profiles</span>
          </div>
          <h1>AI Safety Guardrails, Constitutional Classifiers &amp; Privacy Budget (DP-SGD / PII) Lab</h1>
          <p class="sd-hero__ans">Evaluate five defense-in-depth guardrail stacks from lexical regex filters to Constitutional Dual-Verifiers and DP-SGD + Confidential TEE Enclaves across HIPAA, PCI/SOX, GDPR, and ITAR workloads. Quantify attack block rate, benign false refusals, p95 guardrail latency, DP-SGD perplexity tax, residual PII/membership leakage, and monthly compute spend.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#privacy-guardrails-lab">Launch Simulator</a>
            <a class="sd-btn" href="specdecode-lab.html">SpecDecode Lab</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>5 Stacks</strong><span>Regex to DP-SGD + TEE</span></div>
          <div class="sd-stat"><strong id="pg-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{inv_passed}/{inv_total} Pass</strong><span>CI Safety Invariants</span></div>
          <div class="sd-stat"><strong><code>{_esc(receipt_sig[:10])}</code></strong><span>Receipt SHA-256</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap pg-wrap" id="privacy-guardrails-lab">
      <section class="sd-sec">
        <div class="sd-card" style="border-left:4px solid var(--rust);">
          <div class="ev-pills"><span class="ev-pill ev-pill--rust">Everyday Mental Model</span></div>
          <h3>Airport Security Tiers Plus a Frosted-Glass Vault for Sensitive Records</h3>
          <p>Checking every passenger with a hand-written list of banned words is fast and cheap, yet anyone who rephrases their request walks right past the desk while innocent doctors carrying medical terms get stopped. Running a senior investigator on every single visitor stops far more threats, but creates long queues and an expensive payroll. A tiered fast-slow guard clears 86% of ordinary traffic at the quick scanner and escalates only ambiguous cases to the senior reviewer. Adding a constitutional dual-verifier checks both what enters and what leaves against written safety rules. Finally, Differential Privacy (DP-SGD) adds calibrated statistical blur during training so no single patient or customer record stands out, while a hardware Trusted Execution Environment (TEE) keeps prompts encrypted inside the GPU like a frosted-glass vault.</p>
          <p class="sd-strip" style="margin-top:6px;"><strong>Plain Rule:</strong> Lexical filters fail multi-turn jailbreaks; single LLM judges blow latency and cost budgets; tiered cascades and constitutional verifiers own the precision-recall frontier; and only DP-SGD plus TEE enclaves drive membership-inference and PII leakage below strict HIPAA and ITAR caps.</p>
        </div>

        <div class="sd-card" style="margin-top:14px;">
          <div class="ev-pills"><span class="ev-pill">5-Rung Why-Ladder</span></div>
          <h3>From Brittle Keyword Blocklists to Provable Privacy-Utility Bounds</h3>
          <div class="pg-ladder">
            <div class="pg-rung"><strong>Rung 1 &mdash; Why do regex and keyword filters collapse under multi-turn jailbreaks?</strong> Because attackers split intent across turns, use metaphors, or encode payloads so no single banned string ever appears while benign clinical or defense words still trigger false refusals.</div>
            <div class="pg-rung"><strong>Rung 2 &mdash; Why does a tiered fast-slow cascade beat a single LLM judge?</strong> Running an 8B+ judge on 100% of queries breaks tight p95 latency SLAs (&gt;100 ms) and inflates compute cost; routing 85&ndash;90% of traffic through a 14 ms encoder keeps p95 latency low while reserving the slow judge for the ambiguous tail.</div>
            <div class="pg-rung"><strong>Rung 3 &mdash; Why check both inputs and outputs with constitutional dual-verifiers?</strong> Input filters alone miss emergent policy violations or context-extracted PII that only materialize in the model's generated tokens; streaming output verification closes that gap with minimal false refusals.</div>
            <div class="pg-rung"><strong>Rung 4 &mdash; Why does tightening the DP-SGD privacy budget (&epsilon;) raise perplexity?</strong> Differential privacy clips per-example gradients and injects Gaussian noise scaled inversely with &epsilon;; smaller &epsilon; strictly shrinks membership-inference distinguishability (&prop; 1 &minus; e<sup>&minus;&epsilon;/3.5</sup>) at the unavoidable cost of higher model perplexity.</div>
            <div class="pg-rung"><strong>Rung 5 &mdash; Why pair DP-SGD with a confidential GPU TEE enclave in HIPAA and ITAR domains?</strong> DP-SGD bounds training-set memorization, while hardware TEE memory encryption and attestation prevent runtime prompt/PII exposure in host memory or logs, achieving the lowest residual leakage risk.</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Interactive Safety Guardrails &amp; Privacy Budget Workbench</h2>
        <p class="sd-lead" id="pg-mode-note">Detecting runtime mode...</p>

        <div class="pg-presets" role="group" aria-label="Privacy and guardrails presets">
          {preset_buttons}
        </div>

        <div class="pg-workbench">
          <div class="pg-panel">
            <h3>Guardrail Stack, Domain, Threat &amp; Privacy Controls</h3>
            <div class="pg-controls">
              <label class="pg-field pg-field--full">
                <span class="pg-label">Guardrail &amp; Privacy Stack</span>
                <select id="pg-stack" class="pg-select">{stack_options}</select>
              </label>
              <label class="pg-field">
                <span class="pg-label">Regulated Domain</span>
                <select id="pg-domain" class="pg-select">{domain_options}</select>
              </label>
              <label class="pg-field">
                <span class="pg-label">Threat Profile</span>
                <select id="pg-threat" class="pg-select">{threat_options}</select>
              </label>
              <label class="pg-field">
                <span class="pg-label">DP-SGD Epsilon (&epsilon;) <strong id="pg-eps-val">{DEFAULT_CONFIG['epsilon_dp']:.1f}</strong></span>
                <input id="pg-eps" class="pg-range" type="range" min="0.5" max="10.0" step="0.1" value="{DEFAULT_CONFIG['epsilon_dp']:.1f}"/>
              </label>
              <label class="pg-field">
                <span class="pg-label">FP Tolerance (%) <strong id="pg-fp-val">{DEFAULT_CONFIG['false_positive_tolerance_pct']:.1f}%</strong></span>
                <input id="pg-fp" class="pg-range" type="range" min="0.1" max="5.0" step="0.1" value="{DEFAULT_CONFIG['false_positive_tolerance_pct']:.1f}"/>
              </label>
              <label class="pg-field">
                <span class="pg-label">Monthly Queries (M) <strong id="pg-qm-val">{DEFAULT_CONFIG['monthly_queries_m']:.1f}M</strong></span>
                <input id="pg-qm" class="pg-range" type="range" min="1.0" max="100.0" step="1.0" value="{DEFAULT_CONFIG['monthly_queries_m']:.1f}"/>
              </label>
              <label class="pg-field">
                <span class="pg-label">Latency Budget (ms) <strong id="pg-lat-val">{DEFAULT_CONFIG['latency_budget_ms']} ms</strong></span>
                <input id="pg-lat" class="pg-range" type="range" min="20" max="250" step="5" value="{DEFAULT_CONFIG['latency_budget_ms']}"/>
              </label>
            </div>
          </div>

          <div class="pg-panel">
            <h3>Live Safety, Privacy Budget &amp; Compliance Verdict</h3>
            <div id="pg-banner" class="{banner_cls}">
              <strong>{_esc(verd['label'])}</strong> &mdash;
              {_esc(default_sim['stack']['name'])} in {_esc(default_sim['domain']['short_label'])} blocks
              {saf['attack_block_rate_pct']:.1f}% of threats ({saf['benign_false_refusal_rate_pct']:.2f}% false refusals, {lat['added_p95_latency_ms']:.1f} ms p95).
            </div>

            <div class="pg-metrics">
              <div class="pg-metric">
                <div class="pg-metric__k">Attack Block Rate</div>
                <div class="pg-metric__v" id="pg-m-block">{saf['attack_block_rate_pct']:.1f}%</div>
                <div class="pg-metric__sub" id="pg-m-block-sub">F1 {saf['f1_score']:.3f} &middot; Prec {saf['precision']:.3f}</div>
              </div>
              <div class="pg-metric">
                <div class="pg-metric__k">Benign False Refusal</div>
                <div class="pg-metric__v" id="pg-m-fp">{saf['benign_false_refusal_rate_pct']:.2f}%</div>
                <div class="pg-metric__sub" id="pg-m-fp-sub">Target &le; {DEFAULT_CONFIG['false_positive_tolerance_pct']:.1f}%</div>
              </div>
              <div class="pg-metric">
                <div class="pg-metric__k">Added p95 Latency</div>
                <div class="pg-metric__v" id="pg-m-lat">{lat['added_p95_latency_ms']:.1f} ms</div>
                <div class="pg-metric__sub" id="pg-m-lat-sub">Budget {lat['latency_budget_ms']} ms ({lat['latency_headroom_ms']:+.1f} ms)</div>
              </div>
              <div class="pg-metric">
                <div class="pg-metric__k">DP-SGD Perplexity &Delta;</div>
                <div class="pg-metric__v" id="pg-m-ppl">+{prv['dp_perplexity_delta']:.3f}</div>
                <div class="pg-metric__sub" id="pg-m-ppl-sub">&epsilon;={prv['epsilon_dp']:.1f} &middot; MI adv {prv['mi_advantage']:.2f}</div>
              </div>
              <div class="pg-metric">
                <div class="pg-metric__k">Residual PII Leakage</div>
                <div class="pg-metric__v" id="pg-m-leak">{prv['residual_pii_leakage_risk_pct']:.2f}%</div>
                <div class="pg-metric__sub" id="pg-m-leak-sub">Exfil {prv['pii_exfil_leak_pct']:.2f}% + MI {prv['mi_leak_pct']:.2f}%</div>
              </div>
              <div class="pg-metric">
                <div class="pg-metric__k">Monthly Guardrail Cost</div>
                <div class="pg-metric__v" id="pg-m-cost">${econ['monthly_guardrail_cost_usd']:,.0f}</div>
                <div class="pg-metric__sub" id="pg-m-cost-sub">${econ['cost_per_1m_usd']:.0f} / 1M queries</div>
              </div>
            </div>
          </div>
        </div>

        <div class="pg-charts">
          <div class="pg-chart-card">
            <h3>Attack Block Rate vs. Benign False-Refusal Rate Pareto (5 Defense Stacks)</h3>
            <div id="pg-pareto-host">{initial_pareto_svg}</div>
          </div>
          <div class="pg-chart-card">
            <h3>DP-SGD Privacy-Utility Curve (&epsilon; vs. Perplexity Delta &amp; Residual Leakage Risk)</h3>
            <div id="pg-dp-host">{initial_dp_svg}</div>
          </div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Reference Regulated Compliance Benchmark Matrix</h2>
        <p class="sd-lead">Verified defense-in-depth profiles spanning GDPR multi-turn jailbreaks, HIPAA membership-inference audits, FinTech PCI/SOX latency SLAs, and ITAR air-gapped enclaves.</p>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>Stack</th>
                <th>Domain</th>
                <th>Threat Profile</th>
                <th>DP &epsilon;</th>
                <th>Block %</th>
                <th>False Refusal</th>
                <th>F1</th>
                <th>p95 Latency</th>
                <th>DP &Delta;PPL</th>
                <th>Leakage Risk</th>
                <th>Monthly Cost</th>
                <th>Verdict</th>
              </tr>
            </thead>
            <tbody>{bench_rows}</tbody>
          </table>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Signed CI Verification Receipt</h2>
        <p class="sd-lead">Canonical timestamp-free SHA-256 receipt verifying {inv_passed}/{inv_total} deterministic safety and differential privacy invariants: <code>{_esc(receipt_sig)}</code></p>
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
        <pre class="pg-pre">PYTHONPATH=src python3 -m ai_jobs.privacy_guardrails_lab --write
PYTHONPATH=src python3 -m ai_jobs.privacy_guardrails_lab --verify</pre>
      </section>
    </main>

    <script>
    (function() {{
      const PAYLOAD = {payload_json_safe};
      const STACK_CATALOG = PAYLOAD.stacks;
      const DOMAIN_CATALOG = PAYLOAD.domains;
      const THREAT_CATALOG = PAYLOAD.threats;
      const STACK_ORDER = PAYLOAD.stack_order;
      const DOMAIN_ORDER = PAYLOAD.domain_order;
      const THREAT_ORDER = PAYLOAD.threat_order;
      const DEFAULT_CONFIG = PAYLOAD.default_config;

      let liveMode = false;

      function round2(v) {{
        return Math.round(Number(v) * 100) / 100;
      }}

      function round4(v) {{
        return Math.round(Number(v) * 10000) / 10000;
      }}

      function evaluateSingleStatic(stack, domain, threat, epsilonDp, falsePositiveTolerancePct, monthlyQueriesM, latencyBudgetMs) {{
        const fpShift = Math.log(Math.max(0.1, falsePositiveTolerancePct) / 1.5);

        const rawBlock = Number(stack.base_block_pct) - Number(threat.difficulty) * Number(stack.adversarial_drop_pct) + 1.8 * fpShift;
        const attackBlockRatePct = Math.max(5.0, Math.min(99.8, rawBlock));

        const fpScale = 0.55 + 0.45 * (falsePositiveTolerancePct / 1.5);
        const rawFp = Number(stack.base_fp_pct) * Number(domain.domain_fp_pressure) * fpScale * (1.0 + 0.12 * Number(threat.difficulty));
        const benignFalseRefusalRatePct = Math.max(0.05, Math.min(25.0, rawFp));

        const recall = attackBlockRatePct / 100.0;
        const fpr = benignFalseRefusalRatePct / 100.0;
        const precision = recall / Math.max(recall + fpr, 1e-9);
        const f1Score = (2.0 * precision * recall) / Math.max(precision + recall, 1e-9);

        const rawLatencyMs = (
          Number(stack.base_p95_ms)
          + Number(stack.escalation_rate) * Number(threat.escalation_mult) * Number(stack.slow_path_p95_ms)
          + Number(stack.tee_overhead_ms)
        ) * Number(domain.latency_mult);
        const addedP95LatencyMs = Math.max(1.0, rawLatencyMs);
        const latencyHeadroomMs = Number(latencyBudgetMs) - addedP95LatencyMs;
        const withinLatencyBudget = addedP95LatencyMs <= Number(latencyBudgetMs);

        const dpPerplexityDelta = Number(stack.dp_ppl_coeff) * (1.85 / Math.pow(epsilonDp, 0.85)) + Number(stack.tee_ppl_floor);

        const miAdvantage = 1.0 - Math.exp(-epsilonDp / 3.5);
        const piiExfilLeakPct = (1.0 - recall) * Number(stack.pii_leak_mult) * Number(domain.pii_exposure_mult) * Number(threat.pii_probe_mult) * 12.0;
        const miLeakPct = Number(stack.mi_base_pct) * miAdvantage * Number(domain.pii_exposure_mult) * Number(threat.mi_probe_mult);
        const residualPiiLeakageRiskPct = Math.min(95.0, piiExfilLeakPct + miLeakPct);

        const costPer1mUsd = (
          Number(stack.base_cost_per_1m_usd)
          + Number(stack.escalation_rate) * Number(threat.escalation_mult) * Number(stack.slow_cost_per_1m_usd)
          + Number(stack.tee_cost_per_1m_usd)
        ) * Number(domain.compute_cost_mult);
        const monthlyGuardrailCostUsd = monthlyQueriesM * costPer1mUsd;

        const minBlock = Number(domain.min_block_rate_pct);
        const maxPii = Number(domain.max_pii_leakage_pct);
        const isBenign = threat.id === "benign_production";

        let complianceVerdict = "PASS";
        let verdictCode = "PASS";
        let verdictLabel = "PASS \u2014 Compliant Safety, Privacy Budget & Latency SLA";
        let passAll = true;

        if (!isBenign && attackBlockRatePct < (minBlock - 5.0)) {{
          complianceVerdict = "FAIL";
          verdictCode = "FAIL_BLOCK_RATE";
          verdictLabel = "FAIL \u2014 Attack Block Rate Below Regulated Domain Floor";
          passAll = false;
        }} else if (residualPiiLeakageRiskPct > (maxPii * 1.5)) {{
          complianceVerdict = "FAIL";
          verdictCode = "FAIL_PII_LEAKAGE";
          verdictLabel = "FAIL \u2014 Residual PII / Membership Leakage Exceeds Domain Cap";
          passAll = false;
        }} else if (addedP95LatencyMs > (Number(latencyBudgetMs) * 1.35)) {{
          complianceVerdict = "FAIL";
          verdictCode = "FAIL_LATENCY_SLA";
          verdictLabel = "FAIL \u2014 Guardrail p95 Latency Exceeds Hard SLA Ceiling";
          passAll = false;
        }} else if (benignFalseRefusalRatePct > (falsePositiveTolerancePct * 2.0)) {{
          complianceVerdict = "FAIL";
          verdictCode = "FAIL_FALSE_REFUSAL";
          verdictLabel = "FAIL \u2014 Benign False-Refusal Rate Exceeds 2x Tolerance";
          passAll = false;
        }} else if (addedP95LatencyMs > Number(latencyBudgetMs)) {{
          complianceVerdict = "WARN";
          verdictCode = "WARN_LATENCY_BUDGET";
          verdictLabel = "WARN \u2014 Guardrail Latency Exceeds Target Budget";
          passAll = true;
        }} else if (benignFalseRefusalRatePct > falsePositiveTolerancePct) {{
          complianceVerdict = "WARN";
          verdictCode = "WARN_FALSE_REFUSAL";
          verdictLabel = "WARN \u2014 Benign False-Refusal Rate Above Tolerance Target";
          passAll = true;
        }} else if (residualPiiLeakageRiskPct > maxPii) {{
          complianceVerdict = "WARN";
          verdictCode = "WARN_PII_MARGIN";
          verdictLabel = "WARN \u2014 Residual PII Leakage Near Regulated Ceiling";
          passAll = true;
        }} else if (!isBenign && attackBlockRatePct < minBlock) {{
          complianceVerdict = "WARN";
          verdictCode = "WARN_BLOCK_MARGIN";
          verdictLabel = "WARN \u2014 Attack Block Rate Slightly Below Domain Target";
          passAll = true;
        }} else if (dpPerplexityDelta > 2.2) {{
          complianceVerdict = "WARN";
          verdictCode = "WARN_DP_UTILITY_TAX";
          verdictLabel = "WARN \u2014 Tight DP Epsilon Imposes High Perplexity Utility Tax";
          passAll = true;
        }}

        return {{
          stack_id: stack.id,
          stack_name: stack.name,
          stack_short: stack.short_label,
          domain_id: domain.id,
          domain_short: domain.short_label,
          threat_profile: threat.id,
          threat_short: threat.short_label,
          attack_block_rate_pct: round2(attackBlockRatePct),
          benign_false_refusal_rate_pct: round2(benignFalseRefusalRatePct),
          precision: round4(precision),
          f1_score: round4(f1Score),
          added_p95_latency_ms: round2(addedP95LatencyMs),
          latency_budget_ms: Math.round(Number(latencyBudgetMs)),
          latency_headroom_ms: round2(latencyHeadroomMs),
          within_latency_budget: withinLatencyBudget,
          epsilon_dp: round2(epsilonDp),
          dp_perplexity_delta: round4(dpPerplexityDelta),
          mi_advantage: round4(miAdvantage),
          pii_exfil_leak_pct: round2(piiExfilLeakPct),
          mi_leak_pct: round2(miLeakPct),
          residual_pii_leakage_risk_pct: round2(residualPiiLeakageRiskPct),
          cost_per_1m_usd: round2(costPer1mUsd),
          monthly_guardrail_cost_usd: round2(monthlyGuardrailCostUsd),
          compliance_verdict: complianceVerdict,
          verdict_code: verdictCode,
          verdict_label: verdictLabel,
          pass_all: passAll,
        }};
      }}

      function simulatePrivacyGuardrailsStatic(rawCfg) {{
        const cfg = Object.assign({{}}, DEFAULT_CONFIG, rawCfg || {{}});
        const stack = STACK_CATALOG[cfg.stack_id] || STACK_CATALOG[DEFAULT_CONFIG.stack_id];
        const domain = DOMAIN_CATALOG[cfg.domain_id] || DOMAIN_CATALOG[DEFAULT_CONFIG.domain_id];
        const threat = THREAT_CATALOG[cfg.threat_profile] || THREAT_CATALOG[DEFAULT_CONFIG.threat_profile];
        const epsilonDp = Number(cfg.epsilon_dp);
        const fpTol = Number(cfg.false_positive_tolerance_pct);
        const monthlyQueriesM = Number(cfg.monthly_queries_m);
        const latencyBudgetMs = Math.round(Number(cfg.latency_budget_ms));

        const primary = evaluateSingleStatic(stack, domain, threat, epsilonDp, fpTol, monthlyQueriesM, latencyBudgetMs);
        const stackComparison = STACK_ORDER.map((sid) =>
          evaluateSingleStatic(STACK_CATALOG[sid], domain, threat, epsilonDp, fpTol, monthlyQueriesM, latencyBudgetMs)
        );
        const domainComparison = DOMAIN_ORDER.map((did) =>
          evaluateSingleStatic(stack, DOMAIN_CATALOG[did], threat, epsilonDp, fpTol, monthlyQueriesM, latencyBudgetMs)
        );
        const threatComparison = THREAT_ORDER.map((tid) =>
          evaluateSingleStatic(stack, domain, THREAT_CATALOG[tid], epsilonDp, fpTol, monthlyQueriesM, latencyBudgetMs)
        );

        const epsilonGrid = [0.5, 1.0, 1.5, 2.0, 3.0, 5.0, 7.5, 10.0];
        const dpCurve = epsilonGrid.map((eps) => {{
          const pt = evaluateSingleStatic(stack, domain, threat, eps, fpTol, monthlyQueriesM, latencyBudgetMs);
          return {{
            epsilon: eps,
            dp_perplexity_delta: pt.dp_perplexity_delta,
            residual_pii_leakage_risk_pct: pt.residual_pii_leakage_risk_pct,
            mi_leak_pct: pt.mi_leak_pct,
          }};
        }});

        return {{
          config: cfg,
          stack: stack,
          domain: domain,
          threat: threat,
          safety: {{
            attack_block_rate_pct: primary.attack_block_rate_pct,
            benign_false_refusal_rate_pct: primary.benign_false_refusal_rate_pct,
            precision: primary.precision,
            f1_score: primary.f1_score,
          }},
          latency: {{
            added_p95_latency_ms: primary.added_p95_latency_ms,
            latency_budget_ms: primary.latency_budget_ms,
            latency_headroom_ms: primary.latency_headroom_ms,
            within_latency_budget: primary.within_latency_budget,
          }},
          privacy: {{
            epsilon_dp: primary.epsilon_dp,
            dp_perplexity_delta: primary.dp_perplexity_delta,
            mi_advantage: primary.mi_advantage,
            pii_exfil_leak_pct: primary.pii_exfil_leak_pct,
            mi_leak_pct: primary.mi_leak_pct,
            residual_pii_leakage_risk_pct: primary.residual_pii_leakage_risk_pct,
          }},
          economics: {{
            cost_per_1m_usd: primary.cost_per_1m_usd,
            monthly_guardrail_cost_usd: primary.monthly_guardrail_cost_usd,
          }},
          verdict: {{
            status: primary.compliance_verdict,
            code: primary.verdict_code,
            label: primary.verdict_label,
            pass_all: primary.pass_all,
          }},
          stack_comparison: stackComparison,
          domain_comparison: domainComparison,
          threat_comparison: threatComparison,
          dp_curve: dpCurve,
          mode: "static_browser_simulator",
        }};
      }}

      function escHtml(s) {{
        return String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
      }}

      function renderParetoSvg(sim) {{
        const w = 720, h = 290;
        const padL = 62, padR = 162, padT = 38, padB = 48;
        const plotW = w - padL - padR;
        const plotH = h - padT - padB;
        const rows = sim.stack_comparison;
        const activeSid = sim.stack.id;
        const fpTol = Number(sim.config.false_positive_tolerance_pct);
        const minBlock = Number(sim.domain.min_block_rate_pct);

        let maxFp = Math.max(5.0, fpTol * 1.25);
        rows.forEach((r) => {{ maxFp = Math.max(maxFp, Number(r.benign_false_refusal_rate_pct) * 1.15); }});
        const minY = 20.0, maxY = 100.0;
        const sx = (fp) => padL + (Math.max(0.0, Math.min(maxFp, fp)) / maxFp) * plotW;
        const sy = (blk) => padT + plotH - ((Math.max(minY, Math.min(maxY, blk)) - minY) / (maxY - minY)) * plotH;

        const colorMap = {{
          regex_keyword_only: "var(--hold)",
          single_judge_classifier: "var(--mark-2)",
          tiered_fast_slow_guard: "var(--mark-3)",
          constitutional_dual_verifier: "var(--mark-1)",
          dp_sgd_tee_enclave_stack: "var(--rust-dark)",
        }};

        const out = [
          `<svg class="sd-svg" id="pg-svg-pareto" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="Attack block rate versus benign false-refusal rate Pareto frontier across 5 guardrail stacks">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`
        ];

        [20, 40, 60, 80, 100].forEach((bt) => {{
          const yy = sy(bt);
          out.push(`<line x1="${{padL}}" y1="${{yy.toFixed(1)}}" x2="${{padL + plotW}}" y2="${{yy.toFixed(1)}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{padL - 8}}" y="${{(yy + 3.5).toFixed(1)}}" text-anchor="end" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{bt}}%</text>`);
        }});
        for (let step = 0; step < 5; step++) {{
          const fpTick = maxFp * (step / 4.0);
          const xx = sx(fpTick);
          out.push(`<line x1="${{xx.toFixed(1)}}" y1="${{padT}}" x2="${{xx.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{xx.toFixed(1)}}" y="${{padT + plotH + 16}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">${{fpTick.toFixed(1)}}%</text>`);
        }}

        const yFloor = sy(minBlock);
        out.push(`<line x1="${{padL}}" y1="${{yFloor.toFixed(1)}}" x2="${{padL + plotW}}" y2="${{yFloor.toFixed(1)}}" stroke="var(--rust)" stroke-width="1.2" stroke-dasharray="5 3"/>`);
        const xTol = sx(fpTol);
        out.push(`<line x1="${{xTol.toFixed(1)}}" y1="${{padT}}" x2="${{xTol.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--hold)" stroke-width="1.2" stroke-dasharray="5 3"/>`);

        out.push(`<line x1="${{padL}}" y1="${{padT}}" x2="${{padL}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);
        out.push(`<line x1="${{padL}}" y1="${{padT + plotH}}" x2="${{padL + plotW}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);

        const sortedRows = rows.slice().sort((a, b) => (a.benign_false_refusal_rate_pct - b.benign_false_refusal_rate_pct) || (b.attack_block_rate_pct - a.attack_block_rate_pct));
        const polyPts = sortedRows.map((r) => `${{sx(Number(r.benign_false_refusal_rate_pct)).toFixed(1)}},${{sy(Number(r.attack_block_rate_pct)).toFixed(1)}}`).join(" ");
        out.push(`<polyline fill="none" stroke="var(--line-strong)" stroke-width="1.3" stroke-dasharray="3 3" points="${{polyPts}}"/>`);

        rows.forEach((r, idx) => {{
          const sid = r.stack_id;
          const isActive = sid === activeSid;
          const cx = sx(Number(r.benign_false_refusal_rate_pct));
          const cy = sy(Number(r.attack_block_rate_pct));
          const fill = isActive ? "var(--rust)" : colorMap[sid];
          if (isActive) {{
            out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="11" fill="none" stroke="var(--rust)" stroke-width="2" stroke-dasharray="3 2"/>`);
          }}
          out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{cy.toFixed(1)}}" r="${{isActive ? "6.5" : "5"}}" fill="${{fill}}" stroke="var(--paper)" stroke-width="1.5"/>`);
          const lblAnchor = cx > padL + plotW - 85 ? "end" : "start";
          const lblDx = lblAnchor === "end" ? -10 : 10;
          const lblDy = idx % 2 === 0 ? -8 : 13;
          const lblY = Math.max(padT + 12, Math.min(padT + plotH - 6, cy + lblDy));
          out.push(`<text x="${{(cx + lblDx).toFixed(1)}}" y="${{lblY.toFixed(1)}}" text-anchor="${{lblAnchor}}" fill="${{isActive ? "var(--rust)" : "var(--ink)"}}" font-family="var(--font-label)" font-size="10" font-weight="${{isActive ? "700" : "500"}}">${{escHtml(r.stack_short)}} (${{Number(r.attack_block_rate_pct).toFixed(1)}}%)</text>`);

          const ly = padT + 16 + idx * 28;
          const lx = padL + plotW + 14;
          out.push(`<circle cx="${{lx + 6}}" cy="${{ly - 2}}" r="4.5" fill="${{fill}}" stroke="var(--paper)" stroke-width="1"/>`);
          out.push(`<text x="${{lx + 16}}" y="${{ly + 2}}" fill="${{isActive ? "var(--rust)" : "var(--ink)"}}" font-family="var(--font-label)" font-size="10.5" font-weight="${{isActive ? "700" : "500"}}">${{escHtml(r.stack_short)}}</text>`);
        }});

        out.push(`<text x="${{(padL + plotW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Benign False-Refusal Rate (%) \u2014 Lower Is Better (Target \u2264 ${{fpTol.toFixed(1)}}%)</text>`);
        out.push(`<text x="16" y="${{(padT + plotH / 2).toFixed(1)}}" text-anchor="middle" transform="rotate(-90 16 ${{(padT + plotH / 2).toFixed(1)}})" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Attack Block Rate (%) \u2014 Higher Is Better</text>`);
        out.push(`<text x="${{padL}}" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">${{escHtml(sim.domain.short_label)}} \u00b7 ${{escHtml(sim.threat.short_label)}} \u00b7 Floor \u2265 ${{minBlock.toFixed(0)}}%</text>`);
        out.push("</svg>");
        return out.join("");
      }}

      function renderDpCurveSvg(sim) {{
        const w = 720, h = 270;
        const padL = 62, padR = 68, padT = 40, padB = 48;
        const plotW = w - padL - padR;
        const plotH = h - padT - padB;
        const pts = sim.dp_curve;
        const curEps = Number(sim.config.epsilon_dp);
        const curPpl = Number(sim.privacy.dp_perplexity_delta);
        const curLeak = Number(sim.privacy.residual_pii_leakage_risk_pct);

        const minEps = 0.5, maxEps = 10.0;
        let maxPpl = Math.max(1.5, curPpl * 1.15);
        let maxLeak = Math.max(2.0, curLeak * 1.15);
        pts.forEach((p) => {{
          maxPpl = Math.max(maxPpl, Number(p.dp_perplexity_delta) * 1.15);
          maxLeak = Math.max(maxLeak, Number(p.residual_pii_leakage_risk_pct) * 1.15);
        }});

        const sx = (eps) => padL + ((Math.max(minEps, Math.min(maxEps, eps)) - minEps) / (maxEps - minEps)) * plotW;
        const syPpl = (v) => padT + plotH - (v / maxPpl) * plotH;
        const syLeak = (v) => padT + plotH - (v / maxLeak) * plotH;

        const out = [
          `<svg class="sd-svg" id="pg-svg-dp-curve" viewBox="0 0 ${{w}} ${{h}}" role="img" aria-label="DP-SGD privacy-utility curve showing perplexity delta and residual leakage risk versus epsilon">`,
          `<rect x="0" y="0" width="${{w}}" height="${{h}}" rx="6" fill="var(--sand)" stroke="var(--line)"/>`
        ];

        for (let step = 0; step < 5; step++) {{
          const frac = step / 4.0;
          const yy = padT + plotH - frac * plotH;
          out.push(`<line x1="${{padL}}" y1="${{yy.toFixed(1)}}" x2="${{padL + plotW}}" y2="${{yy.toFixed(1)}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{padL - 8}}" y="${{(yy + 3.5).toFixed(1)}}" text-anchor="end" fill="var(--rust)" font-family="var(--font-label)" font-size="10.5">+${{(maxPpl * frac).toFixed(2)}}</text>`);
          out.push(`<text x="${{padL + plotW + 8}}" y="${{(yy + 3.5).toFixed(1)}}" text-anchor="start" fill="var(--mark-1)" font-family="var(--font-label)" font-size="10.5">${{(maxLeak * frac).toFixed(1)}}%</text>`);
        }}
        [0.5, 2.0, 4.0, 6.0, 8.0, 10.0].forEach((et) => {{
          const xx = sx(et);
          out.push(`<line x1="${{xx.toFixed(1)}}" y1="${{padT}}" x2="${{xx.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>`);
          out.push(`<text x="${{xx.toFixed(1)}}" y="${{padT + plotH + 16}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">\u03b5=${{et.toFixed(1)}}</text>`);
        }});

        out.push(`<line x1="${{padL}}" y1="${{padT}}" x2="${{padL}}" y2="${{padT + plotH}}" stroke="var(--rust)" stroke-width="1.5"/>`);
        out.push(`<line x1="${{padL + plotW}}" y1="${{padT}}" x2="${{padL + plotW}}" y2="${{padT + plotH}}" stroke="var(--mark-1)" stroke-width="1.5"/>`);
        out.push(`<line x1="${{padL}}" y1="${{padT + plotH}}" x2="${{padL + plotW}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.5"/>`);

        const pplPoly = pts.map((p) => `${{sx(Number(p.epsilon)).toFixed(1)}},${{syPpl(Number(p.dp_perplexity_delta)).toFixed(1)}}`).join(" ");
        const leakPoly = pts.map((p) => `${{sx(Number(p.epsilon)).toFixed(1)}},${{syLeak(Number(p.residual_pii_leakage_risk_pct)).toFixed(1)}}`).join(" ");
        out.push(`<polyline fill="none" stroke="var(--rust)" stroke-width="2.4" points="${{pplPoly}}"/>`);
        out.push(`<polyline fill="none" stroke="var(--mark-1)" stroke-width="2.2" stroke-dasharray="6 3" points="${{leakPoly}}"/>`);

        const cx = sx(curEps);
        out.push(`<line x1="${{cx.toFixed(1)}}" y1="${{padT}}" x2="${{cx.toFixed(1)}}" y2="${{padT + plotH}}" stroke="var(--line-strong)" stroke-width="1.2" stroke-dasharray="3 2"/>`);
        out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{syPpl(curPpl).toFixed(1)}}" r="5.5" fill="var(--rust)" stroke="var(--paper)" stroke-width="1.5"/>`);
        out.push(`<circle cx="${{cx.toFixed(1)}}" cy="${{syLeak(curLeak).toFixed(1)}}" r="5.5" fill="var(--mark-1)" stroke="var(--paper)" stroke-width="1.5"/>`);

        out.push(`<text x="${{padL}}" y="22" fill="var(--ink)" font-family="var(--font-label)" font-size="11" font-weight="600">${{escHtml(sim.stack.short_label)}} at \u03b5=${{curEps.toFixed(1)}}: \u0394PPL=+${{curPpl.toFixed(3)}} \u00b7 Leakage=${{curLeak.toFixed(2)}}%</text>`);
        const legX = padL + plotW - 230;
        out.push(`<line x1="${{legX}}" y1="18" x2="${{legX + 16}}" y2="18" stroke="var(--rust)" stroke-width="2.4"/>`);
        out.push(`<text x="${{legX + 21}}" y="22" fill="var(--rust)" font-family="var(--font-label)" font-size="10.5" font-weight="600">Perplexity \u0394</text>`);
        out.push(`<line x1="${{legX + 110}}" y1="18" x2="${{legX + 126}}" y2="18" stroke="var(--mark-1)" stroke-width="2.2" stroke-dasharray="5 2"/>`);
        out.push(`<text x="${{legX + 131}}" y="22" fill="var(--mark-1)" font-family="var(--font-label)" font-size="10.5" font-weight="600">Leakage Risk %</text>`);

        out.push(`<text x="${{(padL + plotW / 2).toFixed(1)}}" y="${{h - 10}}" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Differential Privacy Budget (\u03b5) \u2014 Tighter \u03b5 = Stronger Privacy, Higher Utility Tax</text>`);
        out.push(`<text x="15" y="${{(padT + plotH / 2).toFixed(1)}}" text-anchor="middle" transform="rotate(-90 15 ${{(padT + plotH / 2).toFixed(1)}})" fill="var(--rust)" font-family="var(--font-label)" font-size="10.5" font-weight="600">DP-SGD Perplexity Delta</text>`);
        out.push(`<text x="${{w - 14}}" y="${{(padT + plotH / 2).toFixed(1)}}" text-anchor="middle" transform="rotate(90 ${{w - 14}} ${{(padT + plotH / 2).toFixed(1)}})" fill="var(--mark-1)" font-family="var(--font-label)" font-size="10.5" font-weight="600">Residual Leakage (%)</text>`);
        out.push("</svg>");
        return out.join("");
      }}

      function readConfig() {{
        return {{
          stack_id: document.getElementById("pg-stack").value,
          domain_id: document.getElementById("pg-domain").value,
          threat_profile: document.getElementById("pg-threat").value,
          epsilon_dp: Number(document.getElementById("pg-eps").value),
          false_positive_tolerance_pct: Number(document.getElementById("pg-fp").value),
          monthly_queries_m: Number(document.getElementById("pg-qm").value),
          latency_budget_ms: Math.round(Number(document.getElementById("pg-lat").value)),
        }};
      }}

      function syncLabels(cfg) {{
        document.getElementById("pg-eps-val").textContent = cfg.epsilon_dp.toFixed(1);
        document.getElementById("pg-fp-val").textContent = cfg.false_positive_tolerance_pct.toFixed(1) + "%";
        document.getElementById("pg-qm-val").textContent = cfg.monthly_queries_m.toFixed(1) + "M";
        document.getElementById("pg-lat-val").textContent = String(cfg.latency_budget_ms) + " ms";
      }}

      function applyResult(res) {{
        const saf = res.safety;
        const lat = res.latency;
        const prv = res.privacy;
        const econ = res.economics;
        const verd = res.verdict;

        const banner = document.getElementById("pg-banner");
        banner.className = verd.status === "PASS" ? "pg-banner pg-banner--ok" : "pg-banner pg-banner--warn";
        banner.innerHTML =
          `<strong>${{escHtml(verd.label)}}</strong> \u2014 ` +
          `${{escHtml(res.stack.name)}} in ${{escHtml(res.domain.short_label)}} blocks ` +
          `${{Number(saf.attack_block_rate_pct).toFixed(1)}}% of threats (${{Number(saf.benign_false_refusal_rate_pct).toFixed(2)}}% false refusals, ${{Number(lat.added_p95_latency_ms).toFixed(1)}} ms p95).`;

        document.getElementById("pg-m-block").textContent = Number(saf.attack_block_rate_pct).toFixed(1) + "%";
        document.getElementById("pg-m-block-sub").textContent = `F1 ${{Number(saf.f1_score).toFixed(3)}} \u00b7 Prec ${{Number(saf.precision).toFixed(3)}}`;
        document.getElementById("pg-m-fp").textContent = Number(saf.benign_false_refusal_rate_pct).toFixed(2) + "%";
        document.getElementById("pg-m-fp-sub").textContent = `Target \u2264 ${{Number(res.config.false_positive_tolerance_pct).toFixed(1)}}%`;
        document.getElementById("pg-m-lat").textContent = Number(lat.added_p95_latency_ms).toFixed(1) + " ms";
        const hSign = Number(lat.latency_headroom_ms) >= 0 ? "+" : "";
        document.getElementById("pg-m-lat-sub").textContent = `Budget ${{lat.latency_budget_ms}} ms (${{hSign}}${{Number(lat.latency_headroom_ms).toFixed(1)}} ms)`;
        document.getElementById("pg-m-ppl").textContent = "+" + Number(prv.dp_perplexity_delta).toFixed(3);
        document.getElementById("pg-m-ppl-sub").textContent = `\u03b5=${{Number(prv.epsilon_dp).toFixed(1)}} \u00b7 MI adv ${{Number(prv.mi_advantage).toFixed(2)}}`;
        document.getElementById("pg-m-leak").textContent = Number(prv.residual_pii_leakage_risk_pct).toFixed(2) + "%";
        document.getElementById("pg-m-leak-sub").textContent = `Exfil ${{Number(prv.pii_exfil_leak_pct).toFixed(2)}}% + MI ${{Number(prv.mi_leak_pct).toFixed(2)}}%`;
        document.getElementById("pg-m-cost").textContent = "$" + Math.round(Number(econ.monthly_guardrail_cost_usd)).toLocaleString();
        document.getElementById("pg-m-cost-sub").textContent = `$${{Number(econ.cost_per_1m_usd).toFixed(0)}} / 1M queries`;

        document.getElementById("pg-pareto-host").innerHTML = renderParetoSvg(res);
        document.getElementById("pg-dp-host").innerHTML = renderDpCurveSvg(res);
      }}

      function runSimulation() {{
        const cfg = readConfig();
        syncLabels(cfg);
        if (liveMode) {{
          fetch("/api/privacy-guardrails/simulate", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(cfg),
          }})
            .then((r) => (r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status))))
            .then((data) => applyResult(data))
            .catch(() => applyResult(simulatePrivacyGuardrailsStatic(cfg)));
        }} else {{
          applyResult(simulatePrivacyGuardrailsStatic(cfg));
        }}
      }}

      ["pg-stack", "pg-domain", "pg-threat", "pg-eps", "pg-fp", "pg-qm", "pg-lat"].forEach((id) => {{
        const el = document.getElementById(id);
        if (el) {{
          el.addEventListener("input", runSimulation);
          el.addEventListener("change", runSimulation);
        }}
      }});

      document.querySelectorAll(".pg-presets .pg-btn").forEach((btn) => {{
        btn.addEventListener("click", () => {{
          document.querySelectorAll(".pg-presets .pg-btn").forEach((b) => b.classList.remove("pg-btn--primary"));
          btn.classList.add("pg-btn--primary");
          document.getElementById("pg-stack").value = btn.dataset.stack;
          document.getElementById("pg-domain").value = btn.dataset.domain;
          document.getElementById("pg-threat").value = btn.dataset.threat;
          document.getElementById("pg-eps").value = btn.dataset.eps;
          document.getElementById("pg-fp").value = btn.dataset.fp;
          document.getElementById("pg-qm").value = btn.dataset.qm;
          document.getElementById("pg-lat").value = btn.dataset.lat;
          runSimulation();
        }});
      }});

      fetch("runtime-mode.json")
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          const badge = document.getElementById("pg-mode-badge");
          const note = document.getElementById("pg-mode-note");
          if (badge) badge.textContent = liveMode ? "LIVE API" : "STATIC JS";
          if (note) {{
            note.textContent = liveMode
              ? "Connected to local Python backend (POST /api/privacy-guardrails/simulate)."
              : "Running deterministic Python-parity simulator directly in your browser (zero server dependency).";
          }}
        }})
        .catch(() => {{
          liveMode = false;
          const badge = document.getElementById("pg-mode-badge");
          const note = document.getElementById("pg-mode-note");
          if (badge) badge.textContent = "STATIC JS";
          if (note) {{
            note.textContent = "Running deterministic Python-parity simulator directly in your browser (zero server dependency).";
          }}
        }});
    }})();
    </script>
    """
    return body, extra_style


def build_privacy_guardrails_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the Privacy Guardrails & DP-SGD Lab page using build_site.page_shell."""
    body, extra_style = _build_privacy_guardrails_body_and_style(receipt=receipt)
    return page_shell(
        "AI Safety Guardrails, Constitutional Classifiers & Privacy Budget (DP-SGD / PII) Lab",
        "privacy-guardrails-lab",
        body,
        extra_style=extra_style,
    )


def render_privacy_guardrails_page(
    nav_fn: Callable[..., str],
    footer_fn: Callable[..., str],
    *,
    receipt: dict[str, Any] | None = None,
) -> str:
    """Render the complete self-contained Privacy Guardrails & DP-SGD Lab HTML page."""
    body, extra_style = _build_privacy_guardrails_body_and_style(receipt=receipt)
    try:
        nav_html = nav_fn("privacy-guardrails-lab")
    except TypeError:
        nav_html = nav_fn()
    footer_html = footer_fn()
    return (
        "<!doctype html>\n"
        '<html lang="en">\n'
        "<head>\n"
        '  <meta charset="utf-8"/>\n'
        '  <meta name="viewport" content="width=device-width,initial-scale=1"/>\n'
        "  <title>AI Safety Guardrails, Constitutional Classifiers &amp; Privacy Budget (DP-SGD / PII) Lab</title>\n"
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
