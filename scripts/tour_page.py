#!/usr/bin/env python3
"""HTML generator for site/tour.html (Interactive 3-Minute Guided Tour).

Exports ``build_tour_html(page_shell, *, snapshot=None) -> str`` and ``TOUR_STEPS``.
Python 3.10+ stdlib only, zero external CDN assets, automatic light/dark theming
via local ``site/kit/tokens.css``.
"""
from __future__ import annotations

import html
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SNAPSHOT_PATH = REPO_ROOT / "experiments" / "results" / "command_center_snapshot.json"
OUTPUT_HTML_PATH = REPO_ROOT / "site" / "tour.html"

TOUR_STEPS: tuple[dict[str, Any], ...] = (
    {
        "step": 1,
        "id": "command-center",
        "duration_sec": 35,
        "window": "0:00 - 0:35",
        "eyebrow": "Step 1 · Telemetry & Attestation",
        "title": "Live Telemetry Command Center",
        "summary": (
            "Start with the unified 5-layer Sense-to-Silicon System Map. Every "
            "subsystem emits a deterministic, SHA-256 signed receipt rolled into a "
            "single Merkle root so you can audit platform health in seconds."
        ),
        "what_to_inspect": [
            "Inspect the 5-layer SVG architecture map and click any subsystem node to view its SHA-256 digest.",
            "Verify the Merkle root and per-layer receipt verification counts.",
            "Confirm zero-404 dual-mode behavior (live local API with static fallback).",
        ],
        "metric_badge": "18 Signed Receipts · Merkle-Rooted",
        "primary_link": {
            "href": "command-center.html",
            "label": "Open Command Center",
        },
        "secondary_links": [],
    },
    {
        "step": 2,
        "id": "control-plane-gameday",
        "duration_sec": 40,
        "window": "0:35 - 1:15",
        "eyebrow": "Step 2 · Runtime Resilience",
        "title": "6-Hop Control Plane & Chaos Game-Day",
        "summary": (
            "Trace a live request across all 6 production hops: prompt-injection "
            "guardrail, EWMA smart router, circuit breaker, MCP tool sandbox, "
            "locked-holdout eval gate, and hash-chained audit ledger. Then review "
            "10 deterministic fault-injection Chaos Game-Day scenarios."
        ),
        "what_to_inspect": [
            "Walk through each hop in the 6-hop AI Control Plane diagram and live telemetry.",
            "Review Chaos Game-Day scenarios covering provider brownouts, latency spikes, and injection attacks.",
            "Verify that circuit breakers and default-deny MCP policies hold under fault injection.",
        ],
        "metric_badge": "6 Production Hops · 10 Chaos Scenarios",
        "primary_link": {
            "href": "control-plane.html",
            "label": "Open Control Plane",
        },
        "secondary_links": [
            {
                "href": "control-plane.html#gameday-console",
                "label": "Open Chaos Game-Day",
            }
        ],
    },
    {
        "step": 3,
        "id": "war-room",
        "duration_sec": 35,
        "window": "1:15 - 1:50",
        "eyebrow": "Step 3 · Incident Response",
        "title": "P1 Incident War-Room",
        "summary": (
            "Step into 8 realistic Staff-level P1 production incidents spanning "
            "KV-cache OOM storms, silent retrieval regressions, prompt-injection "
            "exfiltration, and canary rollouts. Each drill pairs root-cause logs "
            "with verified remediation patches."
        ),
        "what_to_inspect": [
            "Open a P1 drill, read the symptom telemetry, and compare candidate root causes.",
            "Verify how each mitigation restores SLOs without introducing regressions.",
            "Check the signed war-room receipt confirming all 8 drills pass automated checks.",
        ],
        "metric_badge": "8 P1 Incident Drills · Verified Patches",
        "primary_link": {
            "href": "war-room.html",
            "label": "Open P1 War-Room",
        },
        "secondary_links": [],
    },
    {
        "step": 4,
        "id": "roofline-cluster",
        "duration_sec": 35,
        "window": "1:50 - 2:25",
        "eyebrow": "Step 4 · Silicon & Scale Physics",
        "title": "GPU Roofline & Cluster Physics",
        "summary": (
            "Quantify inference and training economics from hardware arithmetic "
            "intensity up to 4,096-GPU clusters. Compare prefill compute-bound vs. "
            "decode memory-bandwidth-bound regimes, then model 3D parallelism "
            "(DP/TP/PP/EP) and failure-recovery goodput."
        ),
        "what_to_inspect": [
            "Adjust batch size, quantization, and sequence length in the GPU Roofline Lab to see TTFT and TPOT shift.",
            "Switch to the 3D Cluster Lab to inspect MFU, pipeline bubbles, and effective goodput under hardware MTBF.",
            "Verify Python-to-JS parity between server simulation and browser interactive controls.",
        ],
        "metric_badge": "H100 / B200 Roofline · 64-4,096 GPUs",
        "primary_link": {
            "href": "roofline.html",
            "label": "Open GPU Roofline",
        },
        "secondary_links": [
            {
                "href": "cluster-lab.html",
                "label": "Open Cluster Lab",
            }
        ],
    },
    {
        "step": 5,
        "id": "passport-compliance",
        "duration_sec": 35,
        "window": "2:25 - 3:00",
        "eyebrow": "Step 5 · Cryptographic Proof & Governance",
        "title": "Cryptographic Skill Passport & Compliance Pack",
        "summary": (
            "Finish with independently verifiable proof. Inspect the Merkle-rooted "
            "Skill Passport linking every artifact hash, and review the automated "
            "NIST AI RMF, OWASP LLM Top 10, and EU AI Act compliance mapping."
        ),
        "what_to_inspect": [
            "Inspect the Merkle-rooted PROOF_PASSPORT evidence tree and artifact digests.",
            "Review control mappings across NIST AI RMF, OWASP LLM Top 10, and EU AI Act.",
            "Verify every claim is backed by reproducible local commands (./go and ai-portfolio doctor).",
        ],
        "metric_badge": "Merkle Proof · NIST / OWASP / EU AI Act",
        "primary_link": {
            "href": "passport.html",
            "label": "Open Skill Passport",
        },
        "secondary_links": [
            {
                "href": "compliance.html",
                "label": "Open Compliance Pack",
            }
        ],
    },
)


def _esc(value: Any) -> str:
    return html.escape(str(value if value is not None else ""), quote=True)


def _load_snapshot_summary(snapshot: dict[str, Any] | None) -> tuple[int, int, str]:
    """Return ``(receipts_verified, receipts_total, merkle_prefix)`` safely."""
    data = snapshot
    if data is None and SNAPSHOT_PATH.is_file():
        try:
            data = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            data = None
    if isinstance(data, dict):
        payload = data.get("payload") or {}
        summary = payload.get("summary") or {}
        verified = int(summary.get("receipts_verified", 0))
        total = int(summary.get("receipts_total", 18))
        merkle = str(
            data.get("merkle_root")
            or (data.get("attestation") or {}).get("merkle_root")
            or ""
        )
        return verified, total, (merkle[:12] if merkle else "unverified")
    return 0, 18, "unverified"


def build_tour_html(
    page_shell: Callable[..., str],
    *,
    snapshot: dict[str, Any] | None = None,
) -> str:
    """Render ``site/tour.html`` — Interactive 5-Step 3-Minute Guided Tour."""
    receipts_verified, receipts_total, merkle_prefix = _load_snapshot_summary(snapshot)
    total_steps = len(TOUR_STEPS)

    steps_payload_json = json.dumps(list(TOUR_STEPS), ensure_ascii=True).replace("</", "<\\/")

    pill_buttons_html: list[str] = []
    step_cards_html: list[str] = []

    for idx, step in enumerate(TOUR_STEPS):
        step_num = int(step["step"])
        is_first = idx == 0
        pill_buttons_html.append(
            f'<button type="button" class="tour-pill{" is-current" if is_first else ""}" '
            f'data-step-jump="{idx}" aria-label="Jump to Step {step_num}: {_esc(step["title"])}">'
            f'<span class="tour-pill__num">{step_num}</span>'
            f'<span class="tour-pill__label">{_esc(step["title"])}</span>'
            f'<span class="tour-pill__check" aria-hidden="true"></span>'
            f"</button>"
        )

        checklist_items = "".join(
            f"<li>{_esc(item)}</li>" for item in step["what_to_inspect"]
        )
        links_html = [
            f'<a class="tour-link tour-link--primary" href="{_esc(step["primary_link"]["href"])}">'
            f'{_esc(step["primary_link"]["label"])} &rarr;</a>'
        ]
        for sec in step["secondary_links"]:
            links_html.append(
                f'<a class="tour-link" href="{_esc(sec["href"])}">'
                f'{_esc(sec["label"])} &rarr;</a>'
            )

        step_cards_html.append(
            f'<article class="tour-card{" is-active" if is_first else ""}" '
            f'id="tour-step-{step_num}" data-step-index="{idx}" data-step-id="{_esc(step["id"])}">'
            f'  <div class="tour-card__top">'
            f'    <div class="tour-card__meta">'
            f'      <span class="tour-eyebrow">{_esc(step["eyebrow"])}</span>'
            f'      <span class="tour-window">{_esc(step["window"])}</span>'
            f'    </div>'
            f'    <span class="tour-badge">{_esc(step["metric_badge"])}</span>'
            f'  </div>'
            f'  <h2 class="tour-card__title">'
            f'    <span class="tour-card__num">{step_num}</span>'
            f'    <span>{_esc(step["title"])}</span>'
            f'  </h2>'
            f'  <p class="tour-card__summary">{_esc(step["summary"])}</p>'
            f'  <div class="tour-card__inspect">'
            f'    <h3>What to inspect in ~{int(step["duration_sec"])} seconds</h3>'
            f'    <ul>{checklist_items}</ul>'
            f'  </div>'
            f'  <div class="tour-card__actions">'
            f'    <div class="tour-card__links">{"".join(links_html)}</div>'
            f'    <button type="button" class="tour-toggle-btn" data-toggle-step="{idx}" aria-pressed="false">'
            f'      Mark Step {step_num} Complete'
            f'    </button>'
            f'  </div>'
            f"</article>"
        )

    extra_style = """
    .tour-hero { background:var(--espresso); color:var(--on-espresso); padding:36px 20px 32px; }
    .tour-hero__in { max-width:1160px; margin:0 auto; display:grid; grid-template-columns:minmax(0,1.4fr) minmax(0,0.8fr); gap:24px; align-items:center; }
    .tour-hero__eyebrow { font:600 12px/1.2 var(--font-label); letter-spacing:0.08em; text-transform:uppercase; color:var(--on-espresso-muted); margin:0 0 8px; }
    .tour-hero h1 { margin:0 0 10px; font:500 clamp(26px,3.8vw,40px)/1.12 var(--font-display); color:var(--on-espresso); }
    .tour-hero__lead { margin:0; font:400 17px/1.55 var(--font-body); color:var(--on-espresso-muted); max-width:64ch; }
    .tour-hero__stats { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .tour-stat { background:rgba(255,255,255,0.06); border:1px solid rgba(255,255,255,0.18); border-radius:var(--radius-research); padding:12px 14px; min-width:0; }
    .tour-stat strong { display:block; font:600 22px/1.15 var(--font-display); color:var(--on-espresso); overflow-wrap:anywhere; }
    .tour-stat span { display:block; margin-top:4px; font:500 11.5px/1.3 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--on-espresso-muted); }

    .tour-tracker { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:20px; margin:24px 0 20px; display:flex; flex-direction:column; gap:14px; }
    .tour-tracker__head { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:12px; }
    .tour-tracker__status { display:flex; flex-wrap:wrap; align-items:baseline; gap:10px; }
    .tour-counter { font:600 20px/1.2 var(--font-display); color:var(--ink); }
    .tour-eta { font:500 13px/1.2 var(--font-label); letter-spacing:0.04em; text-transform:uppercase; color:var(--muted); }
    .tour-tracker__controls { display:flex; flex-wrap:wrap; gap:8px; align-items:center; }

    .tour-bar-track { width:100%; height:12px; background:var(--sand); border:1px solid var(--line); border-radius:999px; overflow:hidden; }
    .tour-bar-fill { height:100%; width:0%; background:var(--rust); border-radius:999px; transition:width 0.22s ease; }

    .tour-pills { display:grid; grid-template-columns:repeat(5,minmax(0,1fr)); gap:8px; }
    .tour-pill { display:flex; align-items:center; gap:8px; padding:9px 10px; background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); color:var(--ink); cursor:pointer; text-align:left; font:500 12.5px/1.25 var(--font-label); min-width:0; }
    .tour-pill:hover, .tour-pill:focus-visible { border-color:var(--rust); outline:none; }
    .tour-pill.is-current { background:var(--paper); border-color:var(--rust); box-shadow:inset 0 0 0 1px var(--rust); }
    .tour-pill.is-done { background:var(--peach-soft); border-color:var(--rust); color:var(--ink); }
    .tour-pill__num { flex:0 0 auto; width:22px; height:22px; border-radius:50%; background:var(--paper); border:1px solid var(--line-strong); color:var(--ink); display:inline-flex; align-items:center; justify-content:center; font:600 12px/1 var(--font-label); }
    .tour-pill.is-done .tour-pill__num { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .tour-pill__label { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; min-width:0; }
    .tour-pill__check { margin-left:auto; font:700 12px/1 var(--font-label); color:var(--rust-dark); }

    .tour-ctrl-btn { padding:8px 14px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--sand); color:var(--ink); font:600 12.5px/1.1 var(--font-label); letter-spacing:0.04em; text-transform:uppercase; cursor:pointer; }
    .tour-ctrl-btn:hover:not(:disabled), .tour-ctrl-btn:focus-visible:not(:disabled) { border-color:var(--rust); background:var(--peach-soft); outline:none; }
    .tour-ctrl-btn:disabled { opacity:0.5; cursor:not-allowed; }
    .tour-ctrl-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .tour-ctrl-btn--primary:hover:not(:disabled), .tour-ctrl-btn--primary:focus-visible:not(:disabled) { background:var(--rust-dark); border-color:var(--rust-dark); color:var(--on-rust); }

    .tour-complete-banner { background:var(--peach-soft); border:2px solid var(--rust); border-radius:var(--radius-research); padding:20px 22px; margin:0 0 22px; display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:16px; }
    .tour-complete-banner[hidden] { display:none; }
    .tour-complete-banner h2 { margin:0 0 6px; font:600 22px/1.2 var(--font-display); color:var(--ink); }
    .tour-complete-banner p { margin:0; font:400 15.5px/1.5 var(--font-body); color:var(--ink); max-width:62ch; }
    .tour-complete-banner__links { display:flex; flex-wrap:wrap; gap:10px; }

    .tour-steps { display:flex; flex-direction:column; gap:16px; }
    .tour-card { background:var(--paper); border:1px solid var(--line); border-left:4px solid var(--line-strong); border-radius:var(--radius-research); padding:20px 22px; display:flex; flex-direction:column; gap:12px; min-width:0; }
    .tour-card.is-active { border-color:var(--rust); border-left-width:5px; }
    .tour-card.is-done { border-left-color:var(--rust); }
    .tour-card__top { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:8px; }
    .tour-card__meta { display:flex; flex-wrap:wrap; align-items:center; gap:10px; }
    .tour-eyebrow { font:600 12px/1.2 var(--font-label); letter-spacing:0.06em; text-transform:uppercase; color:var(--rust-dark); }
    .tour-window { font:500 12px/1.2 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--muted); background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:2px 7px; }
    .tour-badge { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.04em; text-transform:uppercase; color:var(--ink); background:var(--sand); border:1px solid var(--line); border-radius:999px; padding:4px 10px; }
    .tour-card__title { margin:0; display:flex; align-items:center; gap:10px; font:500 23px/1.2 var(--font-display); color:var(--ink); }
    .tour-card__num { flex:0 0 auto; width:30px; height:30px; border-radius:50%; background:var(--sand); border:1px solid var(--line-strong); color:var(--ink); display:inline-flex; align-items:center; justify-content:center; font:600 14px/1 var(--font-label); }
    .tour-card.is-done .tour-card__num { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .tour-card__summary { margin:0; font:400 16px/1.55 var(--font-body); color:var(--ink); max-width:74ch; }
    .tour-card__inspect { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:12px 16px; }
    .tour-card__inspect h3 { margin:0 0 8px; font:600 12.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); }
    .tour-card__inspect ul { margin:0; padding-left:18px; display:flex; flex-direction:column; gap:5px; font:400 14.5px/1.45 var(--font-body); color:var(--ink); }
    .tour-card__actions { display:flex; flex-wrap:wrap; align-items:center; justify-content:space-between; gap:12px; padding-top:4px; }
    .tour-card__links { display:flex; flex-wrap:wrap; gap:8px; }
    .tour-link { display:inline-block; padding:9px 14px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--sand); color:var(--ink); text-decoration:none; font:600 12.5px/1.1 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; }
    .tour-link:hover, .tour-link:focus-visible { border-color:var(--rust); background:var(--peach-soft); outline:none; }
    .tour-link--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .tour-link--primary:hover, .tour-link--primary:focus-visible { background:var(--rust-dark); border-color:var(--rust-dark); color:var(--on-rust); }

    .tour-toggle-btn { padding:9px 14px; border-radius:var(--radius-mark); border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); font:600 12.5px/1.1 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; cursor:pointer; }
    .tour-toggle-btn:hover, .tour-toggle-btn:focus-visible { border-color:var(--rust); background:var(--peach-soft); outline:none; }
    .tour-toggle-btn.is-done { background:var(--peach-soft); border-color:var(--rust); color:var(--rust-dark); }

    @media (max-width: 900px) {
      .tour-hero__in { grid-template-columns:1fr; }
      .tour-pills { grid-template-columns:repeat(2,minmax(0,1fr)); }
    }
    @media (max-width: 560px) {
      .tour-hero { padding:26px 16px 24px; }
      .tour-pills { grid-template-columns:1fr; }
      .tour-card { padding:16px; }
      .tour-card__title { font-size:20px; }
      .tour-card__actions { flex-direction:column; align-items:stretch; }
      .tour-toggle-btn { width:100%; text-align:center; }
    }
    """

    body = f"""
<section class="tour-hero">
  <div class="tour-hero__in">
    <div>
      <p class="tour-hero__eyebrow">Interactive 3-Minute Walkthrough · Sense to Silicon</p>
      <h1>3-Minute Guided Tour</h1>
      <p class="tour-hero__lead">
        Inspect the entire AI engineering platform in five focused stops: live cryptographic
        telemetry, a 6-hop runtime control plane, P1 incident response, GPU roofline &amp;
        cluster physics, and verifiable compliance proofs.
      </p>
    </div>
    <div class="tour-hero__stats" aria-label="Tour summary metrics">
      <div class="tour-stat">
        <strong>5 Steps</strong>
        <span>3 Minutes Total</span>
      </div>
      <div class="tour-stat">
        <strong>{receipts_verified}/{receipts_total}</strong>
        <span>Signed Receipts Verified</span>
      </div>
      <div class="tour-stat">
        <strong>Zero CDN</strong>
        <span>Local Assets &amp; Tokens</span>
      </div>
      <div class="tour-stat">
        <strong>{_esc(merkle_prefix)}</strong>
        <span>Merkle Root Prefix</span>
      </div>
    </div>
  </div>
</section>

<div class="sd-wrap">
  <section class="tour-tracker" aria-label="Guided tour progress tracker">
    <div class="tour-tracker__head">
      <div class="tour-tracker__status">
        <span id="tour-counter" class="tour-counter">0 / {total_steps} completed</span>
        <span id="tour-eta" class="tour-eta">3:00 remaining</span>
      </div>
      <div class="tour-tracker__controls">
        <button type="button" id="tour-prev-btn" class="tour-ctrl-btn" disabled>Previous Step</button>
        <button type="button" id="tour-next-btn" class="tour-ctrl-btn tour-ctrl-btn--primary">Next Step</button>
        <button type="button" id="tour-reset-btn" class="tour-ctrl-btn">Reset Tour</button>
      </div>
    </div>
    <div
      id="tour-progressbar"
      class="tour-bar-track"
      role="progressbar"
      aria-label="Guided tour completion progress"
      aria-valuemin="0"
      aria-valuemax="{total_steps}"
      aria-valuenow="0"
    >
      <div id="tour-bar-fill" class="tour-bar-fill" style="width:0%"></div>
    </div>
    <div class="tour-pills" role="navigation" aria-label="Tour step quick jump">
      {"".join(pill_buttons_html)}
    </div>
  </section>

  <section id="tour-complete-banner" class="tour-complete-banner" hidden aria-live="polite">
    <div>
      <h2>Tour Complete (5 / 5 Verified)</h2>
      <p>
        You have walked through telemetry attestation, runtime resilience, P1 incident
        patching, silicon &amp; cluster physics, and cryptographic compliance. Next, test
        your skills on the Staff Certification Exam or inspect the OpenAPI 3.1 Explorer.
      </p>
    </div>
    <div class="tour-complete-banner__links">
      <a class="tour-link tour-link--primary" href="certification.html">Take Certification Exam &rarr;</a>
      <a class="tour-link" href="api-docs.html">Explore OpenAPI 3.1 &rarr;</a>
      <a class="tour-link" href="index.html">Back to Home &rarr;</a>
    </div>
  </section>

  <section class="tour-steps" aria-label="Guided tour steps">
    {"".join(step_cards_html)}
  </section>
</div>

<script id="tour-steps-data" type="application/json">{steps_payload_json}</script>
<script>
(function () {{
  "use strict";
  var STORAGE_KEY = "ai_portfolio_tour_v1";
  var dataEl = document.getElementById("tour-steps-data");
  var STEPS = [];
  try {{
    STEPS = dataEl ? JSON.parse(dataEl.textContent || "[]") : [];
  }} catch (_err) {{
    STEPS = [];
  }}
  var TOTAL = STEPS.length || 5;

  var state = {{
    current: 0,
    completed: {{}}
  }};

  function loadState() {{
    try {{
      var raw = window.localStorage.getItem(STORAGE_KEY);
      if (!raw) return;
      var parsed = JSON.parse(raw);
      if (parsed && typeof parsed === "object") {{
        if (typeof parsed.current === "number" && parsed.current >= 0 && parsed.current < TOTAL) {{
          state.current = parsed.current;
        }}
        if (parsed.completed && typeof parsed.completed === "object") {{
          state.completed = parsed.completed;
        }}
      }}
    }} catch (_err) {{
      // Safe fallback to in-memory state when localStorage is unavailable.
    }}
  }}

  function saveState() {{
    try {{
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    }} catch (_err) {{
      // Ignore storage quota or private-mode errors.
    }}
  }}

  function formatSeconds(sec) {{
    var s = Math.max(0, Math.round(sec));
    var m = Math.floor(s / 60);
    var rem = s % 60;
    return m + ":" + (rem < 10 ? "0" + rem : String(rem));
  }}

  function render(shouldScroll) {{
    var doneCount = 0;
    var remainingSec = 0;
    for (var i = 0; i < TOTAL; i++) {{
      if (state.completed[String(i)]) {{
        doneCount += 1;
      }} else {{
        remainingSec += (STEPS[i] && STEPS[i].duration_sec) ? STEPS[i].duration_sec : 36;
      }}
    }}

    var pct = Math.round((doneCount / TOTAL) * 100);
    var counterEl = document.getElementById("tour-counter");
    var etaEl = document.getElementById("tour-eta");
    var barEl = document.getElementById("tour-progressbar");
    var fillEl = document.getElementById("tour-bar-fill");
    var prevBtn = document.getElementById("tour-prev-btn");
    var nextBtn = document.getElementById("tour-next-btn");
    var bannerEl = document.getElementById("tour-complete-banner");

    if (counterEl) counterEl.textContent = doneCount + " / " + TOTAL + " completed";
    if (etaEl) {{
      etaEl.textContent = doneCount === TOTAL
        ? "All steps completed"
        : formatSeconds(remainingSec) + " remaining";
    }}
    if (barEl) barEl.setAttribute("aria-valuenow", String(doneCount));
    if (fillEl) fillEl.style.width = pct + "%";
    if (prevBtn) prevBtn.disabled = state.current <= 0;
    if (nextBtn) nextBtn.disabled = state.current >= TOTAL - 1;
    if (bannerEl) bannerEl.hidden = doneCount < TOTAL;

    var pills = document.querySelectorAll("[data-step-jump]");
    for (var p = 0; p < pills.length; p++) {{
      var pIdx = Number(pills[p].getAttribute("data-step-jump"));
      var pDone = Boolean(state.completed[String(pIdx)]);
      pills[p].classList.toggle("is-current", pIdx === state.current);
      pills[p].classList.toggle("is-done", pDone);
      var chk = pills[p].querySelector(".tour-pill__check");
      if (chk) chk.textContent = pDone ? "✓" : "";
    }}

    var cards = document.querySelectorAll(".tour-card[data-step-index]");
    for (var c = 0; c < cards.length; c++) {{
      var cIdx = Number(cards[c].getAttribute("data-step-index"));
      var cDone = Boolean(state.completed[String(cIdx)]);
      cards[c].classList.toggle("is-active", cIdx === state.current);
      cards[c].classList.toggle("is-done", cDone);
      var btn = cards[c].querySelector("[data-toggle-step]");
      if (btn) {{
        btn.classList.toggle("is-done", cDone);
        btn.setAttribute("aria-pressed", cDone ? "true" : "false");
        btn.textContent = cDone
          ? "Completed (Undo Step " + (cIdx + 1) + ")"
          : "Mark Step " + (cIdx + 1) + " Complete";
      }}
    }}

    if (shouldScroll) {{
      var activeCard = document.getElementById("tour-step-" + (state.current + 1));
      if (activeCard && typeof activeCard.scrollIntoView === "function") {{
        activeCard.scrollIntoView({{ behavior: "smooth", block: "nearest" }});
      }}
    }}
  }}

  function setStep(idx, shouldScroll) {{
    if (idx < 0 || idx >= TOTAL) return;
    state.current = idx;
    saveState();
    render(Boolean(shouldScroll));
  }}

  function toggleComplete(idx) {{
    var key = String(idx);
    if (state.completed[key]) {{
      delete state.completed[key];
    }} else {{
      state.completed[key] = true;
      if (idx === state.current && idx < TOTAL - 1) {{
        state.current = idx + 1;
      }}
    }}
    saveState();
    render(false);
  }}

  function resetTour() {{
    state.current = 0;
    state.completed = {{}};
    saveState();
    render(false);
  }}

  loadState();
  render(false);

  var prevBtn = document.getElementById("tour-prev-btn");
  var nextBtn = document.getElementById("tour-next-btn");
  var resetBtn = document.getElementById("tour-reset-btn");
  if (prevBtn) prevBtn.addEventListener("click", function () {{ setStep(state.current - 1, true); }});
  if (nextBtn) nextBtn.addEventListener("click", function () {{ setStep(state.current + 1, true); }});
  if (resetBtn) resetBtn.addEventListener("click", resetTour);

  var jumpBtns = document.querySelectorAll("[data-step-jump]");
  for (var j = 0; j < jumpBtns.length; j++) {{
    (function (btn) {{
      btn.addEventListener("click", function () {{
        setStep(Number(btn.getAttribute("data-step-jump")), true);
      }});
    }})(jumpBtns[j]);
  }}

  var toggleBtns = document.querySelectorAll("[data-toggle-step]");
  for (var t = 0; t < toggleBtns.length; t++) {{
    (function (btn) {{
      btn.addEventListener("click", function () {{
        toggleComplete(Number(btn.getAttribute("data-toggle-step")));
      }});
    }})(toggleBtns[t]);
  }}
}})();
</script>
"""
    return page_shell("3-Minute Guided Tour", "tour", body, extra_style=extra_style)
