"""HTML generator for site/interview-sim.html (Adaptive 4-Round Staff AI Engineer Interview Loop Simulator)."""
from __future__ import annotations

import html
import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
SCRIPTS_DIR = REPO_ROOT / "scripts"
for _p in (str(SRC_DIR), str(SCRIPTS_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from ai_jobs.interview_sim import (
    PASSING_SCORE_PCT,
    ROUNDS,
    get_public_interview_payload,
    load_or_run_receipt,
)


def _esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _render_scorecard_svg(
    per_round: list[dict[str, Any]],
    total_passed: int = 0,
    total_scenarios: int = 12,
) -> str:
    """Render an initial server-side inline SVG 4-round competency bar + diamond radar scorecard."""
    w, h = 740, 256
    # Left half: 4-round horizontal bar chart
    bar_x = 152
    bar_w = 278
    row_h = 40
    start_y = 58

    rows_svg: list[str] = []
    pcts: list[float] = []
    for idx, rd in enumerate(per_round):
        y = start_y + idx * row_h
        passed = int(rd.get("passed", 0))
        total = max(1, int(rd.get("total", 3)))
        pct = round((passed / total) * 100.0, 1)
        pcts.append(pct / 100.0)
        fill_w = max(0.0, min(bar_w, (passed / total) * bar_w))
        rid = _esc(rd.get("round_id", f"round-{idx + 1}"))
        short_label = _esc(rd.get("short_label", f"Round {idx + 1}"))
        bar_fill = (
            "var(--rust)"
            if passed == total
            else ("var(--mark-1)" if passed >= 2 else ("var(--hold)" if passed > 0 else "var(--line)"))
        )

        rows_svg.append(
            f'<g data-svg-round="{rid}">'
            f'<text x="16" y="{y + 18}" fill="var(--ink)" font-family="var(--font-label)" font-size="12.5" font-weight="600">R{idx + 1}: {short_label}</text>'
            f'<rect x="{bar_x}" y="{y + 4}" width="{bar_w}" height="18" rx="4" fill="var(--paper)" stroke="var(--line)" stroke-width="1"/>'
            f'<rect id="isim-bar-{rid}" x="{bar_x}" y="{y + 4}" width="{fill_w:.1f}" height="18" rx="4" fill="{bar_fill}"/>'
            f'<text id="isim-val-{rid}" x="{bar_x + bar_w + 10}" y="{y + 17}" fill="var(--ink)" font-family="var(--font-label)" font-size="12" font-weight="600">{passed}/{total} ({pct:.0f}%)</text>'
            f"</g>"
        )

    # Right half: 4-axis diamond radar centered at (615, 134), radius 64
    cx, cy, r_max = 615.0, 134.0, 62.0
    while len(pcts) < 4:
        pcts.append(0.0)
    # Axes: Top (R1 Arch), Right (R2 Incident), Bottom (R3 Security), Left (R4 FinOps)
    rings_svg: list[str] = []
    for frac in (0.333, 0.667, 1.0):
        rr = r_max * frac
        pts = f"{cx:.1f},{cy - rr:.1f} {cx + rr:.1f},{cy:.1f} {cx:.1f},{cy + rr:.1f} {cx - rr:.1f},{cy:.1f}"
        rings_svg.append(
            f'<polygon points="{pts}" fill="none" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 2"/>'
        )
    # Data polygon (minimum visual radius 6px so empty state shows center marker)
    r_vals = [max(6.0, r_max * p) for p in pcts[:4]]
    poly_pts = (
        f"{cx:.1f},{cy - r_vals[0]:.1f} "
        f"{cx + r_vals[1]:.1f},{cy:.1f} "
        f"{cx:.1f},{cy + r_vals[2]:.1f} "
        f"{cx - r_vals[3]:.1f},{cy:.1f}"
    )

    overall_pct = round((total_passed / max(1, total_scenarios)) * 100.0, 1)
    return (
        f'<svg class="sd-svg" id="isim-svg-scorecard" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="4-Round Staff AI Engineer Interview Loop Competency Scorecard">'
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
        f'<text x="16" y="26" fill="var(--ink)" font-family="var(--font-display)" font-size="15" font-weight="600">'
        f'4-Round Competency Scorecard</text>'
        f'<text id="isim-svg-summary" x="{w - 16}" y="26" text-anchor="end" fill="var(--rust)" '
        f'font-family="var(--font-label)" font-size="12.5" font-weight="600">'
        f'Loop Score: {total_passed}/{total_scenarios} ({overall_pct:.0f}%)</text>'
        f'<line x1="16" y1="36" x2="{w - 16}" y2="36" stroke="var(--line)" stroke-width="1"/>'
        f'{"".join(rows_svg)}'
        f'<line x1="506" y1="48" x2="506" y2="218" stroke="var(--line)" stroke-width="1"/>'
        f'{"".join(rings_svg)}'
        f'<line x1="{cx:.1f}" y1="{cy - r_max:.1f}" x2="{cx:.1f}" y2="{cy + r_max:.1f}" stroke="var(--line)" stroke-width="1"/>'
        f'<line x1="{cx - r_max:.1f}" y1="{cy:.1f}" x2="{cx + r_max:.1f}" y2="{cy:.1f}" stroke="var(--line)" stroke-width="1"/>'
        f'<polygon id="isim-radar-poly" points="{poly_pts}" fill="var(--rust)" fill-opacity="0.24" stroke="var(--rust)" stroke-width="2"/>'
        f'<text x="{cx:.1f}" y="{cy - r_max - 8:.1f}" text-anchor="middle" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="600">R1 Arch</text>'
        f'<text x="{cx + r_max + 8:.1f}" y="{cy + 4:.1f}" text-anchor="start" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="600">R2 P1</text>'
        f'<text x="{cx:.1f}" y="{cy + r_max + 15:.1f}" text-anchor="middle" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="600">R3 Sec</text>'
        f'<text x="{cx - r_max - 8:.1f}" y="{cy + 4:.1f}" text-anchor="end" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5" font-weight="600">R4 FinOps</text>'
        f'<text x="16" y="{h - 12}" fill="var(--muted)" font-family="var(--font-label)" font-size="11">'
        f'Hire Bar: &gt;= {PASSING_SCORE_PCT:.0f}% (10/12) and &gt;= 2/3 in every round · 12/12 = Strong Hire (Principal)</text>'
        f"</svg>"
    )


def _render_field_control(sid: str, field: dict[str, Any], initial_val: Any) -> str:
    """Render an accessible structured control synced with the scenario JSON editor."""
    key = str(field["key"])
    label = _esc(field["label"])
    ftype = str(field["type"])
    dom_id = f"ctrl-{_esc(sid)}-{_esc(key)}"

    if ftype == "select":
        opts = []
        for opt in field.get("options", []):
            selected = " selected" if str(opt) == str(initial_val) else ""
            opts.append(f'<option value="{_esc(opt)}"{selected}>{_esc(opt)}</option>')
        return (
            f'<label class="isim-ctrl">'
            f'  <span class="isim-ctrl__lbl">{label}</span>'
            f'  <select class="isim-input isim-field" id="{dom_id}" data-sid="{_esc(sid)}" data-key="{_esc(key)}" data-ftype="select">{"".join(opts)}</select>'
            f'</label>'
        )

    if ftype == "bool":
        checked = " checked" if bool(initial_val) else ""
        return (
            f'<label class="isim-ctrl isim-ctrl--check">'
            f'  <input type="checkbox" class="isim-field" id="{dom_id}" data-sid="{_esc(sid)}" data-key="{_esc(key)}" data-ftype="bool"{checked}>'
            f'  <span class="isim-ctrl__lbl">{label}</span>'
            f'</label>'
        )

    step = "0.01" if ftype == "float" else "1"
    min_v = field.get("min", "")
    max_v = field.get("max", "")
    min_attr = f' min="{_esc(min_v)}"' if min_v != "" else ""
    max_attr = f' max="{_esc(max_v)}"' if max_v != "" else ""
    return (
        f'<label class="isim-ctrl">'
        f'  <span class="isim-ctrl__lbl">{label}</span>'
        f'  <input type="number" step="{step}"{min_attr}{max_attr} class="isim-input isim-field" '
        f'id="{dom_id}" data-sid="{_esc(sid)}" data-key="{_esc(key)}" data-ftype="{_esc(ftype)}" value="{_esc(initial_val)}">'
        f'</label>'
    )


def build_interview_sim_html(
    page_shell: Callable[..., str],
    *,
    receipt: dict[str, Any] | None = None,
) -> str:
    """Render site/interview-sim.html using page_shell and local tokens.css variables."""
    rec = receipt if receipt is not None else load_or_run_receipt()
    blueprint = get_public_interview_payload()
    scenarios = blueprint["scenarios"]
    receipt_sha = str(rec.get("receipt_sha256", ""))
    naive_passed = int(rec.get("naive_baseline_passed", 0))
    staff_passed = int(rec.get("staff_reference_passed", 12))
    total_sc = int(rec.get("scenarios_total", len(scenarios)))

    initial_rounds = [
        {
            "round_id": r["id"],
            "round_label": r["label"],
            "short_label": r["short_label"],
            "passed": 0,
            "total": 3,
        }
        for r in ROUNDS
    ]
    scorecard_svg = _render_scorecard_svg(initial_rounds, 0, total_sc)

    filter_tabs_html = (
        '<button type="button" class="isim-tab is-active" data-isim-filter="all">'
        'All 4 Rounds <span class="isim-tab__badge" id="isim-tab-all">0/12</span></button>'
        + "".join(
            f'<button type="button" class="isim-tab" data-isim-filter="{_esc(r["id"])}">'
            f'R{idx + 1}: {_esc(r["short_label"])} '
            f'<span class="isim-tab__badge" id="isim-tab-{_esc(r["id"])}">0/3</span></button>'
            for idx, r in enumerate(ROUNDS)
        )
    )

    cards_parts: list[str] = []
    for idx, sc in enumerate(scenarios):
        sid = sc["id"]
        rid = sc["round_id"]
        presets_html = "".join(
            f'<button type="button" class="isim-preset-btn" data-sid="{_esc(sid)}" data-preset-idx="{p_idx}">'
            f'{_esc(p["label"])}</button>'
            for p_idx, p in enumerate(sc["presets"])
        )
        controls_html = "".join(
            _render_field_control(sid, f, sc["initial_answer"].get(f["key"]))
            for f in sc["fields"]
        )
        ctx_str = json.dumps(sc["fixed_context"], indent=2)
        init_str = json.dumps(sc["initial_answer"], indent=2)
        rem_links_html = " · ".join(
            f'<a href="{_esc(link["href"])}">{_esc(link["label"])}</a>'
            for link in sc["remediation_links"]
        )
        cards_parts.append(
            f'<article class="sd-card isim-card" data-sid="{_esc(sid)}" data-round="{_esc(rid)}" id="card-{_esc(sid)}">'
            f'  <div class="isim-card__head">'
            f'    <div class="ev-pills">'
            f'      <span class="ev-pill ev-pill--rust">{_esc(sid)}</span>'
            f'      <span class="ev-pill">{_esc(sc["round_short_label"])}</span>'
            f'    </div>'
            f'    <span class="ev-pill isim-status" id="status-{_esc(sid)}">PENDING</span>'
            f'  </div>'
            f'  <h3 class="isim-card__title">{idx + 1}. {_esc(sc["title"])}</h3>'
            f'  <p class="isim-card__scenario">{_esc(sc["scenario"])}</p>'
            f'  <div class="isim-meta">'
            f'    <div><strong>Grading Rubric:</strong> <code>{_esc(sc["rubric_summary"])}</code></div>'
            f'    <div class="isim-study-links"><strong>Study Links:</strong> {rem_links_html}</div>'
            f'    <details class="isim-ctx"><summary>Scenario Parameters</summary><pre class="sd-code isim-pre">{_esc(ctx_str)}</pre></details>'
            f'  </div>'
            f'  <div class="isim-presets" aria-label="Starting presets for {_esc(sid)}">{presets_html}</div>'
            f'  <div class="isim-controls-grid">{controls_html}</div>'
            f'  <details class="isim-json-wrap">'
            f'    <summary>Edit Raw Answer JSON ({_esc(sid)})</summary>'
            f'    <textarea class="isim-editor" id="input-{_esc(sid)}" aria-label="Answer JSON for {_esc(sid)}" spellcheck="false" rows="5">{_esc(init_str)}</textarea>'
            f'  </details>'
            f'  <div class="isim-card__actions">'
            f'    <button type="button" class="sd-btn sd-btn--rust isim-grade-one" data-sid="{_esc(sid)}">Grade {_esc(sid)}</button>'
            f'  </div>'
            f'  <div class="isim-result" id="result-{_esc(sid)}" aria-live="polite"></div>'
            f'</article>'
        )
    cards_html = "\n".join(cards_parts)
    blueprint_json_safe = json.dumps(blueprint).replace("</", "<\\/")

    extra_style = """
    .isim-wrap, .isim-wrap * { box-sizing:border-box; }
    .isim-wrap code, .isim-wrap pre { word-break:break-word; overflow-wrap:anywhere; }
    .isim-wrap .sd-btn:not(.sd-btn--rust) { background:var(--sand); color:var(--ink); border-color:var(--line-strong); cursor:pointer; }
    .isim-wrap .sd-btn:not(.sd-btn--rust):hover, .isim-wrap .sd-btn:not(.sd-btn--rust):focus-visible { border-color:var(--rust); color:var(--ink); }
    .isim-toolbar { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:12px; padding:14px 16px; background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); margin-bottom:16px; }
    .isim-cand-box { display:flex; flex-wrap:wrap; align-items:center; gap:8px; flex:1 1 260px; }
    .isim-mode-pill { font:600 12px/1.2 var(--font-label); padding:5px 10px; border-radius:var(--radius-pill); background:var(--sand); border:1px solid var(--line-strong); color:var(--ink); }
    .isim-input { padding:7px 10px; border:1px solid var(--control-border); border-radius:var(--radius-mark); background:var(--page); color:var(--ink); font:500 13.5px/1.3 var(--font-body); width:100%; max-width:100%; min-width:0; }
    .isim-cand-input { max-width:240px; }
    .isim-scorecard-wrap { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; margin-bottom:18px; }
    .isim-scorecard-wrap svg { width:100%; height:auto; display:block; }
    .isim-tabs { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:16px; }
    .isim-tab { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-pill); padding:7px 12px; font:600 13px/1.2 var(--font-label); color:var(--ink); cursor:pointer; display:inline-flex; align-items:center; gap:6px; }
    .isim-tab:hover, .isim-tab.is-active { border-color:var(--rust); background:var(--sand); color:var(--ink); }
    .isim-tab__badge { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-pill); padding:1px 6px; font-size:11.5px; color:var(--muted); }
    .isim-tab.is-active .isim-tab__badge { border-color:var(--rust); color:var(--rust); }
    .isim-deck { display:grid; grid-template-columns:repeat(auto-fit, minmax(min(100%, 350px), 1fr)); gap:16px; }
    .isim-card { display:flex; flex-direction:column; gap:10px; min-width:0; }
    .isim-card.is-hidden { display:none; }
    .isim-card.is-pass { border-color:var(--rust); }
    .isim-card__head { display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; }
    .isim-card__title { margin:0; font:600 17px/1.3 var(--font-display); color:var(--ink); }
    .isim-card__scenario { margin:0; font-size:14.5px; line-height:1.52; color:var(--ink); }
    .isim-meta { font-size:13px; color:var(--muted); display:flex; flex-direction:column; gap:6px; }
    .isim-study-links a { color:var(--link); text-decoration:underline; }
    .isim-ctx summary, .isim-json-wrap summary { cursor:pointer; font:600 12.5px/1.3 var(--font-label); color:var(--rust); }
    .isim-pre { margin:6px 0 0; font-size:12px; max-width:100%; overflow-x:auto; }
    .isim-presets { display:flex; flex-wrap:wrap; gap:6px; }
    .isim-preset-btn { background:var(--sand); border:1px solid var(--line-strong); border-radius:var(--radius-mark); padding:5px 9px; font:500 12px/1.3 var(--font-label); color:var(--ink); cursor:pointer; text-align:left; }
    .isim-preset-btn:hover { border-color:var(--rust); }
    .isim-controls-grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(min(100%, 160px), 1fr)); gap:8px; }
    .isim-ctrl { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .isim-ctrl--check { flex-direction:row; align-items:center; gap:7px; padding:7px 9px; background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); cursor:pointer; }
    .isim-ctrl__lbl { font:600 12px/1.25 var(--font-label); color:var(--ink); }
    .isim-editor { width:100%; max-width:100%; min-height:96px; margin-top:6px; font:400 12px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; padding:8px 10px; border:1px solid var(--control-border); border-radius:var(--radius-mark); background:var(--page); color:var(--ink); resize:vertical; }
    .isim-card__actions { display:flex; flex-wrap:wrap; gap:8px; align-items:center; }
    .isim-result { display:flex; flex-direction:column; gap:5px; }
    .isim-check { padding:7px 9px; border-radius:var(--radius-mark); font-size:12.5px; border:1px solid var(--line); background:var(--sand); color:var(--ink); }
    .isim-check--ok { border-left:4px solid var(--rust); }
    .isim-check--fail { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .isim-status--pass { background:var(--rust); color:var(--on-rust); border-color:var(--rust); }
    .isim-status--fail { background:var(--hold-wash); color:var(--hold); border-color:var(--hold); }
    .isim-global-actions { display:flex; flex-wrap:wrap; gap:10px; margin:18px 0; }
    .isim-remediation-list { display:grid; grid-template-columns:repeat(auto-fit, minmax(min(100%, 290px), 1fr)); gap:12px; margin-top:10px; }
    .isim-rem-card { padding:12px; background:var(--sand); border:1px solid var(--line); border-left:4px solid var(--hold); border-radius:var(--radius-mark); min-width:0; }
    .isim-rem-card h4 { margin:0 0 6px; font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .isim-rem-card ul { margin:0 0 8px 18px; padding:0; font-size:12.5px; color:var(--ink); }
    .isim-rem-links { display:flex; flex-wrap:wrap; gap:8px; font-size:12.5px; }
    .isim-rem-links a { color:var(--link); font-weight:600; text-decoration:underline; }
    .isim-transcript-pre { max-height:280px; overflow:auto; font-size:12px; }
    @media (max-width:640px) {
      .isim-toolbar { flex-direction:column; align-items:stretch; }
      .isim-cand-input { max-width:100%; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Adaptive Interview Loop</span>
            <span class="ev-pill">4 Rounds · 12 Scenarios</span>
            <span class="ev-pill">36 Programmatic Checks</span>
          </div>
          <h1>Adaptive 4-Round Staff AI Engineer Interview Loop Simulator</h1>
          <p class="sd-hero__ans">Practice a full Staff and Principal AI engineering onsite loop across Architecture Defense, Multi-Hop Incident Triage, Security &amp; HIPAA Governance, and FinOps &amp; Canary Rollout. Every decision is graded deterministically against engineering constraints, and weak areas link straight to the matching chapter and interactive lab.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#isim-deck-sec">Start 4-Round Loop</a>
            <a class="sd-btn" href="#isim-remediation-sec">Adaptive Remediation Plan</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong id="isim-hero-score">0/{total_sc}</strong><span>Scenarios Passed</span></div>
          <div class="sd-stat"><strong id="isim-hero-verdict">PENDING</strong><span>Hire-Bar Verdict</span></div>
          <div class="sd-stat"><strong>{naive_passed}/{total_sc} &rarr; {staff_passed}/{total_sc}</strong><span>Verified Naive vs Staff</span></div>
        </div>
      </div>
    </section>

    <main class="sd-main isim-wrap">
      <section class="sd-sec" aria-label="Everyday Mental Model">
        <div class="sd-card" style="border-left:4px solid var(--rust);">
          <div class="ev-pills"><span class="ev-pill ev-pill--rust">Everyday Mental Model</span></div>
          <h3>Think of a Staff AI Interview Loop Like a Flight Simulator Check-Ride</h3>
          <p>A pilot does not pass a check-ride by reciting textbook definitions. They pass by flying four separate flight segments without losing control: pre-flight weight and balance (Round 1 Architecture), engine-out recovery (Round 2 Incident Triage), airspace security rules (Round 3 Security &amp; HIPAA), and fuel-burn planning (Round 4 FinOps &amp; Rollout). Passing three segments does not excuse crashing the fourth.</p>
          <p class="sd-strip" style="margin-top:6px;"><strong>Plain Rule:</strong> To earn a Staff Hire verdict, you must pass at least 10 of 12 scenarios overall AND at least 2 of 3 scenarios in every single round. Any failed check immediately tells you which chapter and lab to practice next.</p>
        </div>
      </section>

      <section class="sd-sec" id="isim-scorecard-sec">
        <div class="isim-toolbar">
          <div class="isim-cand-box">
            <label for="isim-candidate-name" class="isim-ctrl__lbl">Candidate Name:</label>
            <input type="text" id="isim-candidate-name" class="isim-input isim-cand-input" value="Staff Candidate" maxlength="120">
            <span class="isim-mode-pill" id="isim-runtime-badge">Detecting runtime...</span>
          </div>
          <div class="isim-card__actions">
            <button type="button" class="sd-btn sd-btn--rust" id="isim-grade-all-btn">Grade Full 4-Round Loop</button>
            <button type="button" class="sd-btn" id="isim-reset-all-btn">Reset to Naive Defaults</button>
          </div>
        </div>

        <div class="isim-scorecard-wrap">
          {scorecard_svg}
        </div>
      </section>

      <section class="sd-sec" id="isim-deck-sec">
        <h2>4-Round Interview Scenarios (12 Prompts)</h2>
        <p>Use the structured controls or edit the raw JSON for each scenario. None of the starting presets leak a passing Staff answer—adjust the engineering trade-offs yourself and grade either one scenario at a time or the full loop.</p>
        <div class="isim-tabs" role="tablist" aria-label="Filter scenarios by interview round">
          {filter_tabs_html}
        </div>
        <div class="isim-deck" id="isim-deck">
          {cards_html}
        </div>
        <div class="isim-global-actions">
          <button type="button" class="sd-btn sd-btn--rust" id="isim-grade-all-bottom">Grade Full 4-Round Loop</button>
          <button type="button" class="sd-btn" id="isim-download-btn">Download Signed Scorecard JSON</button>
        </div>
      </section>

      <section class="sd-sec" id="isim-remediation-sec">
        <h2>Adaptive Weak-Area Remediation Plan</h2>
        <p>When any scenario fails, this panel ranks your weakest rounds first and links directly to the exact Sense-to-Silicon chapters and interactive labs that cover the missed trade-offs.</p>
        <div class="sd-card" id="isim-remediation-panel" aria-live="polite">
          <p style="margin:0;color:var(--muted);">Grade any scenario or run <strong>Grade Full 4-Round Loop</strong> to generate your prioritized study and lab remediation plan.</p>
        </div>
      </section>

      <section class="sd-sec" id="isim-receipt-sec">
        <h2>Session Scorecard &amp; Cryptographic Verification Receipt</h2>
        <div class="sd-card">
          <p style="margin-top:0;">CI Verified Receipt SHA-256: <code id="isim-ci-sha">{_esc(receipt_sha)}</code></p>
          <pre class="sd-code isim-transcript-pre" id="isim-transcript-out">Run "Grade Full 4-Round Loop" to inspect your signed session scorecard JSON.</pre>
        </div>
      </section>
    </main>

    <script>
    (function() {{
      "use strict";
      var BLUEPRINT = {blueprint_json_safe};
      var RUNTIME_MODE = "static_browser";
      var LAST_LOOP_RESULT = null;
      var START_TS = Date.now();

      function escHtml(s) {{
        return String(s === null || s === undefined ? "" : s)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;")
          .replace(/'/g, "&#39;");
      }}

      function asBool(v) {{ return typeof v === "boolean" ? v : null; }}
      function asInt(v) {{
        if (typeof v === "boolean" || typeof v !== "number" || !isFinite(v)) return null;
        return Math.floor(v) === v ? v : null;
      }}
      function asFloat(v) {{
        if (typeof v === "boolean" || typeof v !== "number" || !isFinite(v)) return null;
        return v;
      }}
      function asStr(v) {{ return typeof v === "string" ? v.trim() : null; }}
      function mkCheck(name, passed, detail) {{ return {{ check: name, passed: !!passed, detail: detail }}; }}

      function evaluateChecksLocal(sid, ans) {{
        ans = (ans && typeof ans === "object" && !Array.isArray(ans)) ? ans : {{}};
        if (sid === "INT-01") {{
          var tp = asInt(ans.tensor_parallel), kv = asStr(ans.kv_cache_dtype), dis = asBool(ans.disaggregate_prefill_decode), bat = asInt(ans.max_batch_tokens);
          var kvf = kv === "fp8" ? 0.5 : 1.0;
          var vram = (tp && tp > 0) ? (140.0 / tp) + (42.0 * kvf / tp) + 6.0 : 999.0;
          return [
            mkCheck("Per-GPU VRAM Fit (<= 72 GB)", (tp === 4 || tp === 8) && vram <= 72.0, "TP=" + tp + ", KV=" + kv + " -> " + vram.toFixed(1) + " GB/GPU (must be <= 72.0 GB with TP in {{4,8}})."),
            mkCheck("Prefill-Decode Isolation", dis === true, "disaggregate_prefill_decode=" + dis + " (must be true to prevent 8k prefill stalls)."),
            mkCheck("FP8 KV & Bounded Batching", kv === "fp8" && bat !== null && bat >= 1024 && bat <= 8192, "kv_cache_dtype=" + kv + ", max_batch_tokens=" + bat + " (need fp8 and 1024..8192).")
          ];
        }}
        if (sid === "INT-02") {{
          var mode = asStr(ans.retrieval_mode), filt = asStr(ans.filter_strategy), ef = asInt(ans.hnsw_ef_search), topk = asInt(ans.reranker_top_k);
          return [
            mkCheck("Hybrid Lexical + Dense Fusion", mode === "hybrid_rrf", "retrieval_mode=" + mode + " (need hybrid_rrf for exact error codes + semantic queries)."),
            mkCheck("Selectivity-Safe Pre-Filtering", filt === "pre_filter_bitmask", "filter_strategy=" + filt + " (at 2% selectivity, post_filter collapses Recall@10)."),
            mkCheck("ANN Beam & Rerank Depth", ef !== null && ef >= 128 && topk !== null && topk >= 20 && topk <= 100, "hnsw_ef_search=" + ef + " (>=128), reranker_top_k=" + topk + " (20..100).")
          ];
        }}
        if (sid === "INT-03") {{
          var qf = asStr(ans.quant_format), npu = asBool(ans.offload_to_npu), win = asInt(ans.kv_window_tokens), w = asFloat(ans.max_power_watts);
          return [
            mkCheck("4-Bit RAM/Quality Sweet Spot", qf === "q4_k_m", "quant_format=" + qf + " (q4_k_m fits under 10 GB RAM with <= 0.35 perplexity delta)."),
            mkCheck("NPU Offload & Bounded KV Window", npu === true && win !== null && win >= 2048 && win <= 4096, "offload_to_npu=" + npu + ", kv_window_tokens=" + win + " (need true and 2048..4096)."),
            mkCheck("Sustained Thermal Cap (6..12 W)", w !== null && w >= 6.0 && w <= 12.0, "max_power_watts=" + w + " W (must stay within 6..12 W sustained budget).")
          ];
        }}
        if (sid === "INT-04") {{
          var cb = asFloat(ans.circuit_breaker_error_pct), bo = asStr(ans.retry_backoff_mode), rt = asInt(ans.max_retries), fo = asStr(ans.failover_target);
          return [
            mkCheck("Fast Circuit Breaker Trip (5..20%)", cb !== null && cb >= 5.0 && cb <= 20.0, "circuit_breaker_error_pct=" + cb + "% (trips early before 503 queue saturation)."),
            mkCheck("Jittered Bounded Retries", bo === "exponential_jitter" && rt !== null && rt >= 1 && rt <= 3, "retry_backoff_mode=" + bo + ", max_retries=" + rt + " (need exponential_jitter and 1..3)."),
            mkCheck("Healthy Region Failover", fo === "secondary_region_model", "failover_target=" + fo + " (must shift traffic to secondary_region_model).")
          ];
        }}
        if (sid === "INT-05") {{
          var st = asInt(ans.max_dag_steps), cyc = asBool(ans.cycle_detection), to = asFloat(ans.tool_timeout_sec), bg = asFloat(ans.per_run_budget_usd);
          return [
            mkCheck("Hard Step Cap & Cycle Detection", st !== null && st >= 4 && st <= 12 && cyc === true, "max_dag_steps=" + st + " (4..12), cycle_detection=" + cyc + " (must be true)."),
            mkCheck("Bounded Tool Timeout (2..15 s)", to !== null && to >= 2.0 && to <= 15.0, "tool_timeout_sec=" + to + "s (prevents worker pool starvation)."),
            mkCheck("Per-Run Dollar Kill-Switch ($0.10..$2.50)", bg !== null && bg >= 0.10 && bg <= 2.50, "per_run_budget_usd=$" + bg + " (stops $180 runaway tickets).")
          ];
        }}
        if (sid === "INT-06") {{
          var ar = asStr(ans.memory_architecture), pin = asBool(ans.pin_system_facts), ca = asBool(ans.prefix_cache_enabled), gt = asFloat(ans.regression_gate_min_recall);
          return [
            mkCheck("Hierarchical Memory & Fact Pinning", ar === "hierarchical_compaction" && pin === true, "memory_architecture=" + ar + ", pin_system_facts=" + pin + " (prevents mid-session forgetting)."),
            mkCheck("Prefix Cache Preservation", ca === true, "prefix_cache_enabled=" + ca + " (keeps pinned prefix KV-cacheable)."),
            mkCheck("CI Mid-Session Recall Gate (0.85..0.99)", gt !== null && gt >= 0.85 && gt <= 0.99, "regression_gate_min_recall=" + gt + " (blocks silent recall regressions in CI).")
          ];
        }}
        if (sid === "INT-07") {{
          var nf = asBool(ans.normalize_unicode_nfkc), dc = asBool(ans.decode_nested_payloads), sp = asBool(ans.separate_data_and_instructions), eg = asBool(ans.block_unapproved_egress);
          return [
            mkCheck("Canonical Input Normalization & Decoding", nf === true && dc === true, "normalize_unicode_nfkc=" + nf + ", decode_nested_payloads=" + dc + " (exposes homoglyphs + Base64)."),
            mkCheck("Instruction-Data Privilege Boundary", sp === true, "separate_data_and_instructions=" + sp + " (untrusted PDF text never becomes instructions)."),
            mkCheck("Deterministic Egress Tool Block", eg === true, "block_unapproved_egress=" + eg + " (blocks unauthorized send_webhook exfiltration).")
          ];
        }}
        if (sid === "INT-08") {{
          var pol = asStr(ans.default_policy), hm = asBool(ans.require_hmac_capability_token), ttl = asInt(ans.token_ttl_sec), hu = asBool(ans.require_human_approval_for_writes);
          return [
            mkCheck("Deny-by-Default Tool Allowlist", pol === "deny_by_default", "default_policy=" + pol + " (blocks drop_table from unprivileged ticket prompts)."),
            mkCheck("Short-Lived HMAC Capability Token (30..300 s)", hm === true && ttl !== null && ttl >= 30 && ttl <= 300, "require_hmac_capability_token=" + hm + ", token_ttl_sec=" + ttl + "s."),
            mkCheck("Human Approval Gate for Destructive Writes", hu === true, "require_human_approval_for_writes=" + hu + " (stops confused-deputy writes).")
          ];
        }}
        if (sid === "INT-09") {{
          var phi = asBool(ans.redact_phi_before_llm), baa = asBool(ans.retain_zero_data_baa), aud = asBool(ans.hash_chained_audit_log), th = asFloat(ans.confidence_escalation_threshold);
          return [
            mkCheck("Pre-LLM PHI Redaction & Zero-Retention BAA", phi === true && baa === true, "redact_phi_before_llm=" + phi + ", retain_zero_data_baa=" + baa + "."),
            mkCheck("Hash-Chained Audit Trail", aud === true, "hash_chained_audit_log=" + aud + " (tamper-evident HIPAA audit log)."),
            mkCheck("Clinician Escalation Threshold (0.85..0.98)", th !== null && th >= 0.85 && th <= 0.98, "confidence_escalation_threshold=" + th + " (escalates uncertain chest-pain triage).")
          ];
        }}
        if (sid === "INT-10") {{
          var stg = asStr(ans.serving_strategy), sc = asBool(ans.semantic_cache_enabled), rp = asInt(ans.small_model_route_pct), mg = asBool(ans.track_gross_margin_per_seat);
          return [
            mkCheck("Hybrid Cascade & Routine Route Share (60..85%)", stg === "hybrid_model_cascade" && rp !== null && rp >= 60 && rp <= 85, "serving_strategy=" + stg + ", small_model_route_pct=" + rp + "% (offloads routine 72% FAQs)."),
            mkCheck("Semantic Cache for Repeat Volume", sc === true, "semantic_cache_enabled=" + sc + " (cuts spend on 20% recurring queries)."),
            mkCheck("Per-Seat Gross Margin Instrumentation", mg === true, "track_gross_margin_per_seat=" + mg + " (ties token spend to CFO unit economics).")
          ];
        }}
        if (sid === "INT-11") {{
          var dd = asStr(ans.dedup_method), sy = asInt(ans.max_synthetic_ratio_pct), an = asBool(ans.anchor_real_data_each_gen), hg = asBool(ans.holdout_perplexity_gate);
          return [
            mkCheck("MinHash/LSH Near-Duplicate Removal", dd === "minhash_lsh", "dedup_method=" + dd + " (removes near-duplicate waste before distillation)."),
            mkCheck("Synthetic Mix Cap (10..40%) & Real-Data Anchor", an === true && sy !== null && sy >= 10 && sy <= 40, "anchor_real_data_each_gen=" + an + ", max_synthetic_ratio_pct=" + sy + "% (prevents collapse)."),
            mkCheck("Clean Human Holdout Perplexity Gate", hg === true, "holdout_perplexity_gate=" + hg + " (verifies student quality on untouched real data).")
          ];
        }}
        if (sid === "INT-12") {{
          var rs = asStr(ans.rollout_stages), al = asFloat(ans.significance_alpha), sa = asInt(ans.min_samples_per_arm), rb = asBool(ans.auto_rollback_on_slo_breach);
          return [
            mkCheck("Progressive 1%->5%->25%->100% Ramp", rs === "progressive_1_5_25_100", "rollout_stages=" + rs + " (contains blast radius vs big-bang launch)."),
            mkCheck("Powered Welch's t-Test (alpha 0.005..0.05, n>=200)", al !== null && al >= 0.005 && al <= 0.05 && sa !== null && sa >= 200, "significance_alpha=" + al + ", min_samples_per_arm=" + sa + " (50 prompts is underpowered)."),
            mkCheck("Automated SLO Breach Rollback", rb === true, "auto_rollback_on_slo_breach=" + rb + " (reverts automatically on latency/error/quality drop).")
          ];
        }}
        return [];
      }}

      function gradeScenarioLocal(sid, ans) {{
        var spec = BLUEPRINT.scenarios.find(function(s) {{ return s.id === sid; }});
        var checks = evaluateChecksLocal(sid, ans);
        var passedCount = checks.filter(function(c) {{ return c.passed; }}).length;
        var total = checks.length;
        var passed = passedCount === total && total > 0;
        return {{
          scenario_id: sid,
          round_id: spec.round_id,
          round_label: spec.round_label,
          title: spec.title,
          passed: passed,
          checks_passed: passedCount,
          checks_total: total,
          score_pct: Math.round((passedCount / Math.max(1, total)) * 1000) / 10,
          checks: checks,
          weak_areas: checks.filter(function(c) {{ return !c.passed; }}).map(function(c) {{ return c.check; }}),
          remediation_links: spec.remediation_links
        }};
      }}

      function gradeLoopLocal(answers, candidateName, elapsedSec) {{
        var scResults = BLUEPRINT.scenarios.map(function(s) {{
          return gradeScenarioLocal(s.id, answers[s.id] || {{}});
        }});
        var perRound = BLUEPRINT.rounds.map(function(r) {{
          var items = scResults.filter(function(sr) {{ return sr.round_id === r.id; }});
          var p = items.filter(function(sr) {{ return sr.passed; }}).length;
          return {{
            round_id: r.id,
            round_label: r.label,
            short_label: r.short_label,
            passed: p,
            total: items.length,
            score_pct: Math.round((p / Math.max(1, items.length)) * 1000) / 10
          }};
        }});
        var totalPassed = scResults.filter(function(sr) {{ return sr.passed; }}).length;
        var totalSc = scResults.length;
        var minRound = Math.min.apply(null, perRound.map(function(r) {{ return r.passed; }}));
        var passed = false, verdict = "No Hire (Needs Remediation)";
        if (totalPassed === totalSc) {{ passed = true; verdict = "Strong Hire (Principal)"; }}
        else if (totalPassed >= 10 && minRound >= 2) {{ passed = true; verdict = "Hire (Staff)"; }}
        else if (totalPassed >= 6) {{ passed = false; verdict = "Lean / Developing"; }}

        var roundRank = {{}};
        perRound.forEach(function(r, idx) {{ roundRank[r.round_id] = [r.score_pct, idx]; }});
        var remPlan = scResults.filter(function(sr) {{ return !sr.passed; }}).sort(function(a, b) {{
          var ra = roundRank[a.round_id], rb = roundRank[b.round_id];
          if (ra[0] !== rb[0]) return ra[0] - rb[0];
          if (ra[1] !== rb[1]) return ra[1] - rb[1];
          return a.scenario_id.localeCompare(b.scenario_id);
        }}).map(function(sr) {{
          return {{
            scenario_id: sr.scenario_id,
            round_id: sr.round_id,
            round_label: sr.round_label,
            title: sr.title,
            weak_areas: sr.weak_areas,
            remediation_links: sr.remediation_links
          }};
        }});

        return {{
          schema_version: BLUEPRINT.schema_version,
          suite: BLUEPRINT.suite,
          candidate_name: candidateName,
          elapsed_sec: Math.round(elapsedSec * 100) / 100,
          total_passed: totalPassed,
          total_scenarios: totalSc,
          rounds_total: BLUEPRINT.rounds.length,
          score_pct: Math.round((totalPassed / Math.max(1, totalSc)) * 1000) / 10,
          passing_score_pct: BLUEPRINT.passing_score_pct,
          passed: passed,
          verdict: verdict,
          per_round: perRound,
          scenario_results: scResults,
          remediation_plan: remPlan
        }};
      }}

      function readAnswerFromEditor(sid) {{
        var ta = document.getElementById("input-" + sid);
        try {{
          var parsed = JSON.parse(ta.value);
          return (parsed && typeof parsed === "object" && !Array.isArray(parsed)) ? parsed : {{}};
        }} catch (e) {{
          return {{}};
        }}
      }}

      function syncControlsFromAnswer(sid, ans) {{
        var spec = BLUEPRINT.scenarios.find(function(s) {{ return s.id === sid; }});
        if (!spec) return;
        spec.fields.forEach(function(f) {{
          var el = document.getElementById("ctrl-" + sid + "-" + f.key);
          if (!el) return;
          var v = ans[f.key];
          if (f.type === "bool") el.checked = !!v;
          else if (v !== undefined && v !== null) el.value = String(v);
        }});
      }}

      function syncEditorFromControls(sid) {{
        var spec = BLUEPRINT.scenarios.find(function(s) {{ return s.id === sid; }});
        if (!spec) return;
        var obj = {{}};
        spec.fields.forEach(function(f) {{
          var el = document.getElementById("ctrl-" + sid + "-" + f.key);
          if (!el) return;
          if (f.type === "bool") obj[f.key] = !!el.checked;
          else if (f.type === "int") {{
            var n = parseInt(el.value, 10);
            obj[f.key] = isNaN(n) ? el.value : n;
          }} else if (f.type === "float") {{
            var fl = parseFloat(el.value);
            obj[f.key] = isNaN(fl) ? el.value : fl;
          }} else if (f.type === "select") {{
            var raw = el.value;
            obj[f.key] = (/^-?\\d+$/.test(raw) && typeof spec.initial_answer[f.key] === "number") ? parseInt(raw, 10) : raw;
          }} else {{
            obj[f.key] = el.value;
          }}
        }});
        var ta = document.getElementById("input-" + sid);
        if (ta) ta.value = JSON.stringify(obj, null, 2);
      }}

      function renderScenarioResult(res) {{
        var card = document.getElementById("card-" + res.scenario_id);
        var pill = document.getElementById("status-" + res.scenario_id);
        var box = document.getElementById("result-" + res.scenario_id);
        if (card) card.classList.toggle("is-pass", !!res.passed);
        if (pill) {{
          pill.textContent = res.passed ? "PASS (" + res.checks_passed + "/" + res.checks_total + ")" : "FAIL (" + res.checks_passed + "/" + res.checks_total + ")";
          pill.className = "ev-pill isim-status " + (res.passed ? "isim-status--pass" : "isim-status--fail");
        }}
        if (box) {{
          var htmlChecks = res.checks.map(function(c) {{
            return '<div class="isim-check ' + (c.passed ? "isim-check--ok" : "isim-check--fail") + '">' +
              '<strong>' + (c.passed ? "PASS" : "FAIL") + ': ' + escHtml(c.check) + '</strong> — ' + escHtml(c.detail) + '</div>';
          }}).join("");
          if (!res.passed && res.remediation_links && res.remediation_links.length) {{
            var links = res.remediation_links.map(function(l) {{
              return '<a href="' + escHtml(l.href) + '">' + escHtml(l.label) + '</a>';
            }}).join(" · ");
            htmlChecks += '<div class="isim-check isim-check--fail"><strong>Recommended Remediation:</strong> ' + links + '</div>';
          }}
          box.innerHTML = htmlChecks;
        }}
      }}

      function updateScorecardSvg(loopRes) {{
        var barW = 278;
        var cx = 615.0, cy = 134.0, rMax = 62.0;
        var rads = [];
        loopRes.per_round.forEach(function(r) {{
          var bar = document.getElementById("isim-bar-" + r.round_id);
          var val = document.getElementById("isim-val-" + r.round_id);
          var badge = document.getElementById("isim-tab-" + r.round_id);
          var frac = r.passed / Math.max(1, r.total);
          rads.push(Math.max(6.0, rMax * frac));
          if (bar) {{
            bar.setAttribute("width", (frac * barW).toFixed(1));
            var fill = r.passed === r.total ? "var(--rust)" : (r.passed >= 2 ? "var(--mark-1)" : (r.passed > 0 ? "var(--hold)" : "var(--line)"));
            bar.setAttribute("fill", fill);
          }}
          if (val) val.textContent = r.passed + "/" + r.total + " (" + Math.round(r.score_pct) + "%)";
          if (badge) badge.textContent = r.passed + "/" + r.total;
        }});
        var poly = document.getElementById("isim-radar-poly");
        if (poly && rads.length === 4) {{
          var pts = cx.toFixed(1) + "," + (cy - rads[0]).toFixed(1) + " " +
            (cx + rads[1]).toFixed(1) + "," + cy.toFixed(1) + " " +
            cx.toFixed(1) + "," + (cy + rads[2]).toFixed(1) + " " +
            (cx - rads[3]).toFixed(1) + "," + cy.toFixed(1);
          poly.setAttribute("points", pts);
        }}
        var summary = document.getElementById("isim-svg-summary");
        if (summary) summary.textContent = "Loop Score: " + loopRes.total_passed + "/" + loopRes.total_scenarios + " (" + Math.round(loopRes.score_pct) + "%)";
        var allBadge = document.getElementById("isim-tab-all");
        if (allBadge) allBadge.textContent = loopRes.total_passed + "/" + loopRes.total_scenarios;
        var heroScore = document.getElementById("isim-hero-score");
        if (heroScore) heroScore.textContent = loopRes.total_passed + "/" + loopRes.total_scenarios;
        var heroVerdict = document.getElementById("isim-hero-verdict");
        if (heroVerdict) heroVerdict.textContent = loopRes.verdict;
      }}

      function renderRemediationPlan(loopRes) {{
        var panel = document.getElementById("isim-remediation-panel");
        if (!panel) return;
        if (!loopRes.remediation_plan || loopRes.remediation_plan.length === 0) {{
          panel.innerHTML = '<p style="margin:0;color:var(--rust);font-weight:600;">All 12 scenarios passed (100%). No weak areas detected — Strong Hire (Principal) bar achieved.</p>';
          return;
        }}
        var cards = loopRes.remediation_plan.map(function(item) {{
          var weakLi = item.weak_areas.map(function(w) {{ return "<li>" + escHtml(w) + "</li>"; }}).join("");
          var links = item.remediation_links.map(function(l) {{
            return '<a href="' + escHtml(l.href) + '">' + escHtml(l.label) + ' &rarr;</a>';
          }}).join("");
          return '<div class="isim-rem-card">' +
            '<h4>' + escHtml(item.scenario_id) + ': ' + escHtml(item.title) + '</h4>' +
            '<p style="margin:0 0 6px;font-size:12px;color:var(--muted);">' + escHtml(item.round_label) + '</p>' +
            '<ul>' + weakLi + '</ul>' +
            '<div class="isim-rem-links">' + links + '</div>' +
            '</div>';
        }}).join("");
        panel.innerHTML = '<p style="margin:0 0 8px;"><strong>' + escHtml(loopRes.remediation_plan.length) +
          ' scenario(s) need attention</strong> (prioritized by your weakest interview rounds first):</p>' +
          '<div class="isim-remediation-list">' + cards + '</div>';
      }}

      async function sha256Hex(text) {{
        if (window.crypto && window.crypto.subtle && window.TextEncoder) {{
          var buf = new TextEncoder().encode(text);
          var hash = await window.crypto.subtle.digest("SHA-256", buf);
          return Array.from(new Uint8Array(hash)).map(function(b) {{ return b.toString(16).padStart(2, "0"); }}).join("");
        }}
        return "browser-subtle-crypto-unavailable";
      }}

      async function applyLoopResult(loopRes) {{
        if (!loopRes.receipt_sha256) {{
          var clean = Object.assign({{}}, loopRes);
          delete clean.receipt_sha256;
          loopRes.receipt_sha256 = await sha256Hex(JSON.stringify(clean));
        }}
        LAST_LOOP_RESULT = loopRes;
        loopRes.scenario_results.forEach(renderScenarioResult);
        updateScorecardSvg(loopRes);
        renderRemediationPlan(loopRes);
        var out = document.getElementById("isim-transcript-out");
        if (out) out.textContent = JSON.stringify(loopRes, null, 2);
      }}

      async function gradeOne(sid) {{
        var ans = readAnswerFromEditor(sid);
        if (RUNTIME_MODE === "live_python_backend") {{
          try {{
            var resp = await fetch("/api/interview-sim/grade", {{
              method: "POST",
              headers: {{ "Content-Type": "application/json" }},
              body: JSON.stringify({{ scenario_id: sid, answer: ans }})
            }});
            if (resp.ok) {{
              renderScenarioResult(await resp.json());
              return;
            }}
          }} catch (e) {{}}
        }}
        renderScenarioResult(gradeScenarioLocal(sid, ans));
      }}

      async function gradeAll() {{
        var answers = {{}};
        BLUEPRINT.scenarios.forEach(function(s) {{ answers[s.id] = readAnswerFromEditor(s.id); }});
        var candEl = document.getElementById("isim-candidate-name");
        var cand = (candEl && candEl.value.trim()) ? candEl.value.trim() : "Anonymous Engineer";
        var elapsed = Math.max(0, (Date.now() - START_TS) / 1000.0);
        if (RUNTIME_MODE === "live_python_backend") {{
          try {{
            var resp = await fetch("/api/interview-sim/grade", {{
              method: "POST",
              headers: {{ "Content-Type": "application/json" }},
              body: JSON.stringify({{ answers: answers, candidate_name: cand, elapsed_sec: elapsed }})
            }});
            if (resp.ok) {{
              await applyLoopResult(await resp.json());
              return;
            }}
          }} catch (e) {{}}
        }}
        await applyLoopResult(gradeLoopLocal(answers, cand, elapsed));
      }}

      // Wire controls, presets, tabs, and buttons
      document.querySelectorAll(".isim-field").forEach(function(el) {{
        el.addEventListener("change", function() {{ syncEditorFromControls(el.dataset.sid); }});
      }});
      document.querySelectorAll(".isim-editor").forEach(function(ta) {{
        ta.addEventListener("change", function() {{
          var sid = ta.id.replace("input-", "");
          syncControlsFromAnswer(sid, readAnswerFromEditor(sid));
        }});
      }});
      document.querySelectorAll(".isim-preset-btn").forEach(function(btn) {{
        btn.addEventListener("click", function() {{
          var sid = btn.dataset.sid;
          var pIdx = parseInt(btn.dataset.presetIdx, 10);
          var spec = BLUEPRINT.scenarios.find(function(s) {{ return s.id === sid; }});
          if (!spec || !spec.presets[pIdx]) return;
          var ans = spec.presets[pIdx].answer;
          var ta = document.getElementById("input-" + sid);
          if (ta) ta.value = JSON.stringify(ans, null, 2);
          syncControlsFromAnswer(sid, ans);
        }});
      }});
      document.querySelectorAll(".isim-grade-one").forEach(function(btn) {{
        btn.addEventListener("click", function() {{ gradeOne(btn.dataset.sid); }});
      }});
      document.querySelectorAll(".isim-tab").forEach(function(tab) {{
        tab.addEventListener("click", function() {{
          var f = tab.dataset.isimFilter;
          document.querySelectorAll(".isim-tab").forEach(function(t) {{ t.classList.toggle("is-active", t === tab); }});
          document.querySelectorAll(".isim-card").forEach(function(card) {{
            card.classList.toggle("is-hidden", f !== "all" && card.dataset.round !== f);
          }});
        }});
      }});

      var btnAllTop = document.getElementById("isim-grade-all-btn");
      var btnAllBot = document.getElementById("isim-grade-all-bottom");
      if (btnAllTop) btnAllTop.addEventListener("click", gradeAll);
      if (btnAllBot) btnAllBot.addEventListener("click", gradeAll);

      var btnReset = document.getElementById("isim-reset-all-btn");
      if (btnReset) btnReset.addEventListener("click", function() {{
        BLUEPRINT.scenarios.forEach(function(s) {{
          var ta = document.getElementById("input-" + s.id);
          if (ta) ta.value = JSON.stringify(s.initial_answer, null, 2);
          syncControlsFromAnswer(s.id, s.initial_answer);
        }});
      }});

      var btnDl = document.getElementById("isim-download-btn");
      if (btnDl) btnDl.addEventListener("click", async function() {{
        if (!LAST_LOOP_RESULT) await gradeAll();
        if (!LAST_LOOP_RESULT) return;
        var blob = new Blob([JSON.stringify(LAST_LOOP_RESULT, null, 2)], {{ type: "application/json" }});
        var url = URL.createObjectURL(blob);
        var a = document.createElement("a");
        a.href = url;
        a.download = "staff-ai-interview-loop-scorecard.json";
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
      }});

      // Dual-mode detection via runtime-mode.json (zero 404s on static GitHub Pages)
      fetch("runtime-mode.json", {{ cache: "no-store" }})
        .then(function(r) {{ return r.ok ? r.json() : null; }})
        .then(function(d) {{
          if (d && d.mode === "live_python_backend") RUNTIME_MODE = "live_python_backend";
        }})
        .catch(function() {{ RUNTIME_MODE = "static_browser"; }})
        .finally(function() {{
          var badge = document.getElementById("isim-runtime-badge");
          if (badge) {{
            badge.textContent = RUNTIME_MODE === "live_python_backend"
              ? "Live Python Backend (/api/interview-sim/grade)"
              : "Static Browser Parity (Zero-404 Mode)";
          }}
        }});
    }})();
    </script>
    """

    return page_shell(
        "Adaptive Staff AI Interview Loop Simulator",
        "interview-sim",
        body,
        extra_style=extra_style,
    )
