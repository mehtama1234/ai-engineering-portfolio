"""HTML generator for site/voice-lab.html (Real-Time Voice & Multimodal Turn-Taking Latency Lab)."""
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

from ai_jobs.voice_lab import (
    BARGE_IN_THRESHOLD_MS,
    CONVERSATIONAL_THRESHOLD_MS,
    DEFAULT_CONFIG,
    PROFILE_CATALOG,
    load_or_run_receipt,
    simulate_voice,
)

_STAGE_SPEC: tuple[tuple[str, str, str], ...] = (
    ("uplink_ms", "Uplink", "var(--mark-3)"),
    ("vad_ms", "VAD", "var(--mark-2)"),
    ("asr_ms", "ASR", "var(--mark-1)"),
    ("llm_ttft_ms", "LLM TTFT", "var(--rust)"),
    ("tts_ms", "TTS", "var(--peach)"),
    ("downlink_jitter_ms", "Downlink/Jitter", "var(--hold)"),
)


def _esc(v: Any) -> str:
    return html.escape(str(v if v is not None else ""), quote=True)


def _render_waterfall_svg(active_sim: dict[str, Any], benchmarks: list[dict[str, Any]]) -> str:
    """Render an initial server-side inline theme-aware stacked latency waterfall SVG."""
    w, h = 720, 320
    pl, pr, pt, pb = 156, 78, 46, 44
    pw, ph = w - pl - pr, h - pt - pb

    rows: list[dict[str, Any]] = [
        {
            "label": "Active Config",
            "stages_ms": active_sim["stages_ms"],
            "p50_m2e_ms": active_sim["latency"]["p50_m2e_ms"],
            "p95_m2e_ms": active_sim["latency"]["p95_m2e_ms"],
            "is_active": True,
        }
    ]
    for b in benchmarks:
        rows.append(
            {
                "label": b["name"],
                "stages_ms": b["stages_ms"],
                "p50_m2e_ms": b["p50_m2e_ms"],
                "p95_m2e_ms": b["p95_m2e_ms"],
                "is_active": False,
            }
        )

    max_p95 = max([1000.0] + [float(r["p95_m2e_ms"]) for r in rows])
    x_max = math.ceil(max_p95 / 200.0) * 200.0

    def sx(ms: float) -> float:
        clamped = max(0.0, min(x_max, ms))
        return pl + (clamped / x_max) * pw

    tick_step = 200.0 if x_max <= 1200.0 else 400.0
    x_ticks: list[float] = []
    t = 0.0
    while t <= x_max + 0.1:
        x_ticks.append(t)
        t += tick_step

    grid_x = "".join(
        f'<line x1="{sx(tv):.1f}" y1="{pt}" x2="{sx(tv):.1f}" y2="{pt + ph}" '
        f'stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>'
        f'<text x="{sx(tv):.1f}" y="{pt + ph + 16}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">{int(tv)}ms</text>'
        for tv in x_ticks
    )

    legend_parts: list[str] = []
    lx = pl
    for _key, label, color in _STAGE_SPEC:
        legend_parts.append(
            f'<rect x="{lx}" y="12" width="10" height="10" rx="2" fill="{color}"/>'
            f'<text x="{lx + 14}" y="21" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">{_esc(label)}</text>'
        )
        lx += 18 + len(label) * 6 + 10
    legend_svg = "".join(legend_parts)

    row_count = max(1, len(rows))
    row_slot = ph / row_count
    bar_h = min(22.0, row_slot * 0.56)

    bars_svg: list[str] = []
    for idx, row in enumerate(rows):
        cy = pt + idx * row_slot + row_slot / 2.0
        by = cy - bar_h / 2.0
        label_weight = "700" if row["is_active"] else "500"
        label_fill = "var(--rust)" if row["is_active"] else "var(--ink)"
        bars_svg.append(
            f'<text x="{pl - 8}" y="{cy + 4:.1f}" text-anchor="end" '
            f'fill="{label_fill}" font-family="var(--font-label)" font-size="11" font-weight="{label_weight}">'
            f'{_esc(row["label"])}</text>'
        )
        if row["is_active"]:
            bars_svg.append(
                f'<rect x="{pl}" y="{by - 3:.1f}" width="{pw}" height="{bar_h + 6:.1f}" '
                f'rx="3" fill="var(--peach-soft)" opacity="0.45"/>'
            )

        cursor_ms = 0.0
        stages = row["stages_ms"]
        for key, _label, color in _STAGE_SPEC:
            val = float(stages.get(key, 0.0))
            if val <= 0.0:
                continue
            x0 = sx(cursor_ms)
            x1 = sx(cursor_ms + val)
            seg_w = max(0.8, x1 - x0)
            bars_svg.append(
                f'<rect x="{x0:.1f}" y="{by:.1f}" width="{seg_w:.1f}" height="{bar_h:.1f}" '
                f'fill="{color}" stroke="var(--sand)" stroke-width="0.6"/>'
            )
            cursor_ms += val

        p50_x = sx(float(row["p50_m2e_ms"]))
        p95_x = sx(float(row["p95_m2e_ms"]))
        bars_svg.append(
            f'<line x1="{p50_x:.1f}" y1="{cy:.1f}" x2="{p95_x:.1f}" y2="{cy:.1f}" '
            f'stroke="var(--ink)" stroke-width="1.6"/>'
            f'<line x1="{p95_x:.1f}" y1="{cy - 5:.1f}" x2="{p95_x:.1f}" y2="{cy + 5:.1f}" '
            f'stroke="var(--ink)" stroke-width="1.8"/>'
            f'<text x="{min(w - 4, p95_x + 6):.1f}" y="{cy + 3.5:.1f}" text-anchor="start" '
            f'fill="var(--muted)" font-family="var(--font-label)" font-size="10">'
            f'{float(row["p50_m2e_ms"]):.0f}/{float(row["p95_m2e_ms"]):.0f}</text>'
        )

    thresh_x = sx(CONVERSATIONAL_THRESHOLD_MS)
    return (
        f'<svg class="sd-svg" id="vl-svg-waterfall" viewBox="0 0 {w} {h}" role="img" '
        f'aria-label="Stacked Mouth-to-Ear voice latency waterfall comparing active configuration and 5 reference profiles against the 500ms human conversational threshold">'
        f'<rect x="0" y="0" width="{w}" height="{h}" rx="6" fill="var(--sand)" stroke="var(--line)"/>'
        f"{legend_svg}{grid_x}"
        f'{"".join(bars_svg)}'
        f'<line x1="{thresh_x:.1f}" y1="{pt - 4}" x2="{thresh_x:.1f}" y2="{pt + ph}" '
        f'stroke="var(--hold)" stroke-width="2" stroke-dasharray="5 4"/>'
        f'<text x="{thresh_x:.1f}" y="{pt - 8}" text-anchor="middle" '
        f'fill="var(--hold)" font-family="var(--font-label)" font-size="10.5" font-weight="700">500ms SLA</text>'
        f'<line x1="{pl}" y1="{pt + ph}" x2="{pl + pw}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<line x1="{pl}" y1="{pt}" x2="{pl}" y2="{pt + ph}" stroke="var(--line-strong)" stroke-width="1.5"/>'
        f'<text x="{pl + pw / 2:.1f}" y="{h - 8}" text-anchor="middle" '
        f'fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">'
        f'Mouth-to-Ear Turn-Taking Latency (ms) &middot; Stacked p50 Bars + p95 Whisker</text>'
        f"</svg>"
    )


def build_voice_lab_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the self-contained Real-Time Voice & Multimodal Turn-Taking Latency Lab page."""
    receipt_data = receipt if receipt is not None else load_or_run_receipt()
    default_sim = receipt_data.get("default_simulation") or simulate_voice(DEFAULT_CONFIG)
    benchmarks = receipt_data.get("profile_benchmarks") or []
    inv_passed = int(receipt_data.get("invariants_passed", 0))
    inv_total = int(receipt_data.get("invariants_total", 8))
    receipt_sha = str(receipt_data.get("receipt_sha256", "unverified"))

    payload_json_safe = json.dumps(
        {
            "profiles": PROFILE_CATALOG,
            "default_config": DEFAULT_CONFIG,
            "benchmarks": benchmarks,
            "thresholds": {
                "conversational_m2e_ms": CONVERSATIONAL_THRESHOLD_MS,
                "barge_in_stop_ms": BARGE_IN_THRESHOLD_MS,
            },
        }
    ).replace("</", "<\\/")

    preset_buttons = "".join(
        f'<button type="button" class="vl-btn{" vl-btn--primary" if pid == DEFAULT_CONFIG["profile"] else ""}" '
        f'data-preset="{_esc(pid)}">{_esc(p["name"])}</button>'
        for pid, p in PROFILE_CATALOG.items()
    )

    bench_rows = "".join(
        f"<tr>"
        f"<td><strong>{_esc(b['name'])}</strong></td>"
        f"<td><code>{_esc(b['architecture'])}</code></td>"
        f"<td>{b['p50_m2e_ms']:.1f} ms</td>"
        f"<td>{b['p95_m2e_ms']:.1f} ms</td>"
        f"<td>{'PASS' if b['p50_within_500ms'] else 'BREACH'} / {'PASS' if b['p95_within_500ms'] else 'BREACH'}</td>"
        f"<td>{b['barge_in_stop_ms']:.1f} ms</td>"
        f"<td>${b['total_usd_per_hr']:.2f}/hr</td>"
        f"<td>${b['cost_per_1k_minutes_usd']:.2f}</td>"
        f"</tr>"
        for b in benchmarks
    )

    initial_waterfall_svg = _render_waterfall_svg(default_sim, benchmarks)
    lat = default_sim["latency"]
    bi = default_sim["barge_in"]
    econ = default_sim["economics"]

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .vl-wrap, .vl-wrap * { box-sizing:border-box; }
    .vl-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .vl-presets { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:14px; }
    .vl-btn { display:inline-block; padding:9px 13px; border-radius:var(--radius-mark); font:600 12px/1.15 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .vl-btn:hover { border-color:var(--rust); }
    .vl-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .vl-btn--primary:hover { opacity:0.92; }
    .vl-workbench { display:grid; grid-template-columns:minmax(0,0.95fr) minmax(0,1.25fr); gap:16px; align-items:start; }
    .vl-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .vl-panel h3 { margin:0 0 10px; font:600 15px/1.3 var(--font-display); color:var(--ink); }
    .vl-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .vl-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .vl-field--full { grid-column:1 / -1; }
    .vl-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .vl-label strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .vl-range { width:100%; max-width:100%; accent-color:var(--rust); cursor:pointer; }
    .vl-checkrow { display:flex; align-items:center; gap:8px; padding:7px 10px; border:1px solid var(--line); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); font-size:13.5px; cursor:pointer; min-width:0; }
    .vl-checkrow input { accent-color:var(--rust); flex:0 0 auto; }
    .vl-banner { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--line); font-size:14px; line-height:1.45; color:var(--ink); margin-bottom:12px; }
    .vl-banner--ok { border-left:4px solid var(--rust); background:var(--peach-soft); }
    .vl-banner--breach { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .vl-metrics { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .vl-metric { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .vl-metric__k { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .vl-metric__v { font:700 15.5px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:3px; overflow-wrap:anywhere; }
    .vl-metric__sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .vl-chart-card { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px; min-width:0; margin-top:14px; }
    .vl-chart-card h3 { margin:0 0 8px; font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .vl-stages-grid { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:8px; margin-top:10px; }
    .vl-stage-pill { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:7px 9px; font-size:12px; display:flex; justify-content:space-between; gap:6px; min-width:0; }
    .vl-stage-pill strong { font-family:ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); }
    .vl-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:8px 0 0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    @media (max-width:860px) {
      .vl-workbench { grid-template-columns:1fr; }
    }
    @media (max-width:640px) {
      .vl-controls, .vl-metrics, .vl-stages-grid { grid-template-columns:1fr; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Full-Duplex Voice Physics</span>
            <span class="ev-pill">{len(PROFILE_CATALOG)} Network &amp; Architecture Profiles</span>
          </div>
          <h1>Real-Time Voice &amp; Multimodal Turn-Taking Latency Lab</h1>
          <p class="sd-hero__ans">Simulate end-to-end Mouth-to-Ear voice latency across VAD endpointing, streaming ASR, LLM TTFT, sentence-chunked TTS, WebRTC jitter buffers, and barge-in cancellation against the 500ms human conversational threshold.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#voice-lab">Launch Simulator</a>
            <a class="sd-btn" href="design-studio.html">Design Studio</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>500 ms</strong><span>Human M2E Budget</span></div>
          <div class="sd-stat"><strong id="vl-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{inv_passed}/{inv_total} Pass</strong><span>CI Latency Invariants</span></div>
          <div class="sd-stat"><strong><code>{_esc(receipt_sha[:10])}</code></strong><span>Receipt SHA-256</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap vl-wrap" id="voice-lab">
      <section class="sd-sec">
        <h2>Interactive Voice Pipeline &amp; Barge-In Controls</h2>
        <p class="sd-lead" id="vl-mode-note">Detecting runtime mode...</p>

        <div class="vl-presets" role="group" aria-label="Voice network and architecture presets">
          {preset_buttons}
        </div>

        <div class="vl-workbench">
          <div class="vl-panel">
            <h3>Pipeline Stage &amp; Network Parameters</h3>
            <div class="vl-controls">
              <label class="vl-field">
                <span class="vl-label">VAD Endpointing <strong id="vl-vad-val">{int(DEFAULT_CONFIG['vad_endpoint_ms'])} ms</strong></span>
                <input id="vl-vad" class="vl-range" type="range" min="60" max="500" step="10" value="{int(DEFAULT_CONFIG['vad_endpoint_ms'])}"/>
              </label>
              <label class="vl-field">
                <span class="vl-label">ASR Finalization <strong id="vl-asr-val">{int(DEFAULT_CONFIG['asr_finalization_ms'])} ms</strong></span>
                <input id="vl-asr" class="vl-range" type="range" min="0" max="400" step="5" value="{int(DEFAULT_CONFIG['asr_finalization_ms'])}"/>
              </label>
              <label class="vl-field">
                <span class="vl-label">LLM TTFT <strong id="vl-llm-val">{int(DEFAULT_CONFIG['llm_ttft_ms'])} ms</strong></span>
                <input id="vl-llm" class="vl-range" type="range" min="40" max="800" step="5" value="{int(DEFAULT_CONFIG['llm_ttft_ms'])}"/>
              </label>
              <label class="vl-field">
                <span class="vl-label">TTS First Byte <strong id="vl-tts-val">{int(DEFAULT_CONFIG['tts_first_byte_ms'])} ms</strong></span>
                <input id="vl-tts" class="vl-range" type="range" min="10" max="400" step="5" value="{int(DEFAULT_CONFIG['tts_first_byte_ms'])}"/>
              </label>
              <label class="vl-field">
                <span class="vl-label">WebRTC Jitter Buf <strong id="vl-jitter-val">{int(DEFAULT_CONFIG['webrtc_jitter_buffer_ms'])} ms</strong></span>
                <input id="vl-jitter" class="vl-range" type="range" min="5" max="200" step="5" value="{int(DEFAULT_CONFIG['webrtc_jitter_buffer_ms'])}"/>
              </label>
              <label class="vl-field">
                <span class="vl-label">Network RTT <strong id="vl-rtt-val">{int(DEFAULT_CONFIG['network_rtt_ms'])} ms</strong></span>
                <input id="vl-rtt" class="vl-range" type="range" min="1" max="300" step="1" value="{int(DEFAULT_CONFIG['network_rtt_ms'])}"/>
              </label>
              <label class="vl-field">
                <span class="vl-label">Packet Loss <strong id="vl-loss-val">{DEFAULT_CONFIG['packet_loss_pct']:.1f}%</strong></span>
                <input id="vl-loss" class="vl-range" type="range" min="0" max="15" step="0.1" value="{DEFAULT_CONFIG['packet_loss_pct']:.1f}"/>
              </label>
              <label class="vl-field">
                <span class="vl-label">Turns / Hour <strong id="vl-turns-val">{int(DEFAULT_CONFIG['turns_per_hour'])}</strong></span>
                <input id="vl-turns" class="vl-range" type="range" min="10" max="240" step="10" value="{int(DEFAULT_CONFIG['turns_per_hour'])}"/>
              </label>
              <label class="vl-checkrow vl-field--full">
                <input id="vl-stream-asr" type="checkbox"{" checked" if DEFAULT_CONFIG["streaming_asr"] else ""}/>
                <span>Streaming ASR (disable to inspect +240ms batch-transcription penalty)</span>
              </label>
              <label class="vl-checkrow vl-field--full">
                <input id="vl-chunk-tts" type="checkbox"{" checked" if DEFAULT_CONFIG["sentence_chunked_tts"] else ""}/>
                <span>Sentence-Chunked Streaming TTS (disable to inspect +320ms full-utterance penalty)</span>
              </label>
              <label class="vl-checkrow vl-field--full">
                <input id="vl-barge-in" type="checkbox"{" checked" if DEFAULT_CONFIG["barge_in_enabled"] else ""}/>
                <span>Full-Duplex Barge-In Cancellation (200ms audio-stop budget)</span>
              </label>
            </div>
          </div>

          <div class="vl-panel">
            <h3>Turn-Taking Telemetry &amp; Unit Economics</h3>
            <div id="vl-status-banner" class="vl-banner {'vl-banner--ok' if lat['p50_within_500ms'] else 'vl-banner--breach'}">
              Active profile: {_esc(default_sim['profile']['name'])} &mdash; p50 M2E {lat['p50_m2e_ms']:.1f} ms, p95 {lat['p95_m2e_ms']:.1f} ms, barge-in stop {bi['stop_ms']:.1f} ms.
            </div>
            <div class="vl-metrics">
              <div class="vl-metric">
                <div class="vl-metric__k">p50 Mouth-to-Ear</div>
                <div class="vl-metric__v" id="vl-m-p50">{lat['p50_m2e_ms']:.1f} ms</div>
                <div class="vl-metric__sub" id="vl-m-p50-sub">{'PASS' if lat['p50_within_500ms'] else 'BREACH'} vs 500ms ({lat['headroom_p50_ms']:+.1f}ms)</div>
              </div>
              <div class="vl-metric">
                <div class="vl-metric__k">p95 Tail M2E</div>
                <div class="vl-metric__v" id="vl-m-p95">{lat['p95_m2e_ms']:.1f} ms</div>
                <div class="vl-metric__sub" id="vl-m-p95-sub">{'PASS' if lat['p95_within_500ms'] else 'BREACH'} vs 500ms ({lat['headroom_p95_ms']:+.1f}ms)</div>
              </div>
              <div class="vl-metric">
                <div class="vl-metric__k">Barge-In Stop</div>
                <div class="vl-metric__v" id="vl-m-barge">{bi['stop_ms']:.1f} ms</div>
                <div class="vl-metric__sub" id="vl-m-barge-sub">{'PASS' if bi['within_budget'] else 'BREACH'} vs 200ms budget</div>
              </div>
              <div class="vl-metric">
                <div class="vl-metric__k">Bottleneck Stage</div>
                <div class="vl-metric__v" id="vl-m-bottle">{_esc(lat['bottleneck_label'])}</div>
                <div class="vl-metric__sub" id="vl-m-arch">Mode: {_esc(default_sim['profile']['architecture'])}</div>
              </div>
              <div class="vl-metric">
                <div class="vl-metric__k">Voice Cost / Hour</div>
                <div class="vl-metric__v" id="vl-m-hr">${econ['total_usd_per_hr']:.2f}/hr</div>
                <div class="vl-metric__sub" id="vl-m-turn">${econ['cost_per_turn_usd']:.4f} per turn</div>
              </div>
              <div class="vl-metric">
                <div class="vl-metric__k">Cost / 1K Minutes</div>
                <div class="vl-metric__v" id="vl-m-1k">${econ['cost_per_1k_minutes_usd']:.2f}</div>
                <div class="vl-metric__sub" id="vl-m-econ-split">ASR ${econ['asr_usd_per_hr']:.2f} &middot; LLM ${econ['llm_usd_per_hr']:.2f} &middot; TTS ${econ['tts_usd_per_hr']:.2f}</div>
              </div>
            </div>

            <div class="vl-stages-grid" id="vl-stages-grid">
              <div class="vl-stage-pill"><span>Uplink</span><strong id="vl-s-uplink">{default_sim['stages_ms']['uplink_ms']:.1f} ms</strong></div>
              <div class="vl-stage-pill"><span>VAD</span><strong id="vl-s-vad">{default_sim['stages_ms']['vad_ms']:.1f} ms</strong></div>
              <div class="vl-stage-pill"><span>ASR</span><strong id="vl-s-asr">{default_sim['stages_ms']['asr_ms']:.1f} ms</strong></div>
              <div class="vl-stage-pill"><span>LLM TTFT</span><strong id="vl-s-llm">{default_sim['stages_ms']['llm_ttft_ms']:.1f} ms</strong></div>
              <div class="vl-stage-pill"><span>TTS</span><strong id="vl-s-tts">{default_sim['stages_ms']['tts_ms']:.1f} ms</strong></div>
              <div class="vl-stage-pill"><span>Downlink/Jitter</span><strong id="vl-s-down">{default_sim['stages_ms']['downlink_jitter_ms']:.1f} ms</strong></div>
            </div>
          </div>
        </div>

        <div class="vl-chart-card">
          <h3>Stacked Mouth-to-Ear Latency Waterfall (Active Config vs. 5 Reference Profiles)</h3>
          <div id="vl-chart-waterfall">{initial_waterfall_svg}</div>
        </div>
      </section>

      <section class="sd-sec">
        <h2>5-Profile Verified Turn-Taking Matrix</h2>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead>
              <tr>
                <th>Profile</th>
                <th>Architecture</th>
                <th>p50 M2E</th>
                <th>p95 M2E</th>
                <th>500ms SLA (p50/p95)</th>
                <th>Barge-In Stop</th>
                <th>$/Hour</th>
                <th>$/1K Min</th>
              </tr>
            </thead>
            <tbody>{bench_rows}</tbody>
          </table>
        </div>
      </section>

      <section class="sd-sec">
        <h2>Signed CI Verification Receipt</h2>
        <div class="sd-card">
          <p>All <code>{len(PROFILE_CATALOG)}</code> voice profiles and <code>{inv_passed}/{inv_total}</code> turn-taking, barge-in, and economics invariants are deterministically verified and sealed with SHA-256.</p>
          <p style="font-size:13px;color:var(--muted);margin-top:6px;">Receipt SHA-256: <code>{_esc(receipt_sha)}</code></p>
          <pre class="vl-pre">env PYTHONPATH=src python3 -m ai_jobs.voice_lab --verify-all
env PYTHONPATH=src python3 -m ai_jobs.voice_lab --verify-receipt experiments/results/voice_lab_receipt.json</pre>
        </div>
      </section>
    </main>

    <script>
    (function() {{
      const payload = {payload_json_safe};
      const PROFILE_CATALOG = payload.profiles;
      const DEFAULT_CONFIG = payload.default_config;
      const BENCHMARKS = payload.benchmarks;
      const CONVERSATIONAL_THRESHOLD_MS = payload.thresholds.conversational_m2e_ms;
      const BARGE_IN_THRESHOLD_MS = payload.thresholds.barge_in_stop_ms;
      const STAGE_LABELS = {{
        uplink_ms: "Uplink + Opus",
        vad_ms: "VAD Endpointing",
        asr_ms: "Streaming ASR",
        llm_ttft_ms: "LLM TTFT",
        tts_ms: "TTS First Byte",
        downlink_jitter_ms: "Downlink + Jitter",
      }};
      const STAGE_SPEC = [
        ["uplink_ms", "Uplink", "var(--mark-3)"],
        ["vad_ms", "VAD", "var(--mark-2)"],
        ["asr_ms", "ASR", "var(--mark-1)"],
        ["llm_ttft_ms", "LLM TTFT", "var(--rust)"],
        ["tts_ms", "TTS", "var(--peach)"],
        ["downlink_jitter_ms", "Downlink/Jitter", "var(--hold)"],
      ];

      let activeProfileId = DEFAULT_CONFIG.profile;
      let liveMode = false;

      fetch("runtime-mode.json")
        .then(function(r) {{ return r.ok ? r.json() : null; }})
        .then(function(d) {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          const badge = document.getElementById("vl-mode-badge");
          const note = document.getElementById("vl-mode-note");
          if (badge) badge.textContent = liveMode ? "LIVE API" : "STATIC JS";
          if (note) {{
            note.textContent = liveMode
              ? "Connected to local Python backend (/api/voice-lab/simulate) with deterministic fallback."
              : "Running in static browser simulator mode with verified Python physics parity (zero backend requests).";
          }}
        }})
        .catch(function() {{
          const badge = document.getElementById("vl-mode-badge");
          const note = document.getElementById("vl-mode-note");
          if (badge) badge.textContent = "STATIC JS";
          if (note) note.textContent = "Running in static browser simulator mode with verified Python physics parity.";
        }});

      function round2(v) {{
        return Math.round((Number(v) + Number.EPSILON) * 100) / 100;
      }}

      function round4(v) {{
        return Math.round((Number(v) + Number.EPSILON) * 10000) / 10000;
      }}

      function simulateVoiceStatic(rawCfg) {{
        const input = rawCfg || {{}};
        const profileId = input.profile || DEFAULT_CONFIG.profile;
        const profile = PROFILE_CATALOG[profileId];
        const cfg = Object.assign({{}}, DEFAULT_CONFIG, {{
          profile: profileId,
          vad_endpoint_ms: profile.vad_endpoint_ms,
          asr_finalization_ms: profile.asr_finalization_ms,
          llm_ttft_ms: profile.llm_ttft_ms,
          tts_first_byte_ms: profile.tts_first_byte_ms,
          webrtc_jitter_buffer_ms: profile.webrtc_jitter_buffer_ms,
          network_rtt_ms: profile.network_rtt_ms,
          packet_loss_pct: profile.packet_loss_pct,
        }}, input);

        const arch = profile.architecture;
        const opusFrameMs = 20.0;
        const uplinkMs = opusFrameMs + (cfg.network_rtt_ms / 2.0);
        const vadMs = Number(cfg.vad_endpoint_ms);
        const asrMs = arch === "native_audio"
          ? 0.0
          : Number(cfg.asr_finalization_ms) + (cfg.streaming_asr ? 0.0 : 240.0);
        const llmTtftMs = Number(cfg.llm_ttft_ms);
        const ttsMs = arch === "native_audio"
          ? 15.0
          : Number(cfg.tts_first_byte_ms) + (cfg.sentence_chunked_tts ? 0.0 : 320.0);
        const plcLossMs = Number(cfg.packet_loss_pct) * 18.0;
        const downlinkJitterMs = (cfg.network_rtt_ms / 2.0) + Number(cfg.webrtc_jitter_buffer_ms) + plcLossMs;

        const p50M2eMs = uplinkMs + vadMs + asrMs + llmTtftMs + ttsMs + downlinkJitterMs;

        const stagesRaw = {{
          uplink_ms: uplinkMs,
          vad_ms: vadMs,
          asr_ms: asrMs,
          llm_ttft_ms: llmTtftMs,
          tts_ms: ttsMs,
          downlink_jitter_ms: downlinkJitterMs,
        }};
        const stageKeys = ["uplink_ms", "vad_ms", "asr_ms", "llm_ttft_ms", "tts_ms", "downlink_jitter_ms"];
        let bottleneckStage = stageKeys[0];
        for (let i = 1; i < stageKeys.length; i++) {{
          if (stagesRaw[stageKeys[i]] > stagesRaw[bottleneckStage]) {{
            bottleneckStage = stageKeys[i];
          }}
        }}

        const sigVad = 0.10 * vadMs;
        const sigAsr = 0.16 * asrMs;
        const sigLlm = 0.24 * llmTtftMs;
        const sigTts = 0.15 * ttsMs;
        const sigNet = (profile.jitter_std_ms * 1.4) + (Number(cfg.packet_loss_pct) * 22.0);
        const rssSigma = Math.sqrt(
          sigVad * sigVad +
          sigAsr * sigAsr +
          sigLlm * sigLlm +
          sigTts * sigTts +
          sigNet * sigNet
        );
        const p95M2eMs = p50M2eMs + 1.645 * rssSigma + (Number(cfg.packet_loss_pct) * 16.0);

        const p50Within500 = p50M2eMs <= CONVERSATIONAL_THRESHOLD_MS;
        const p95Within500 = p95M2eMs <= CONVERSATIONAL_THRESHOLD_MS;
        const headroomP50 = CONVERSATIONAL_THRESHOLD_MS - p50M2eMs;
        const headroomP95 = CONVERSATIONAL_THRESHOLD_MS - p95M2eMs;

        let bargeInStopMs;
        if (cfg.barge_in_enabled) {{
          bargeInStopMs =
            opusFrameMs +
            (cfg.network_rtt_ms / 2.0) +
            profile.barge_in_vad_ms +
            profile.cancel_rpc_ms +
            15.0 +
            (Number(cfg.packet_loss_pct) * 8.0);
        }} else {{
          bargeInStopMs = 1400.0 + (cfg.network_rtt_ms / 2.0);
        }}
        const bargeInWithinBudget = bargeInStopMs <= BARGE_IN_THRESHOLD_MS;

        const turnScale = Number(cfg.turns_per_hour) / 60.0;
        let asrUsd, llmUsd, ttsUsd, transportUsd;
        if (arch === "native_audio") {{
          asrUsd = 0.0;
          llmUsd = 3.60 * turnScale;
          ttsUsd = 0.0;
          transportUsd = 0.05 + 0.015 * Number(cfg.packet_loss_pct);
        }} else if (arch === "edge_local") {{
          asrUsd = 0.04;
          llmUsd = 0.10 * turnScale;
          ttsUsd = 0.04 * turnScale;
          transportUsd = 0.0;
        }} else {{
          asrUsd = 0.26 * (1.0 + 0.02 * Number(cfg.packet_loss_pct));
          llmUsd = 0.36 * turnScale;
          ttsUsd = 0.28 * turnScale;
          transportUsd = 0.05 + 0.015 * Number(cfg.packet_loss_pct);
        }}
        const totalUsd = asrUsd + llmUsd + ttsUsd + transportUsd;
        const costPer1kMin = totalUsd * (1000.0 / 60.0);
        const costPerTurn = totalUsd / Number(cfg.turns_per_hour);

        return {{
          config: cfg,
          profile: profile,
          stages_ms: {{
            uplink_ms: round2(uplinkMs),
            vad_ms: round2(vadMs),
            asr_ms: round2(asrMs),
            llm_ttft_ms: round2(llmTtftMs),
            tts_ms: round2(ttsMs),
            downlink_jitter_ms: round2(downlinkJitterMs),
          }},
          latency: {{
            p50_m2e_ms: round2(p50M2eMs),
            p95_m2e_ms: round2(p95M2eMs),
            threshold_ms: CONVERSATIONAL_THRESHOLD_MS,
            p50_within_500ms: p50Within500,
            p95_within_500ms: p95Within500,
            headroom_p50_ms: round2(headroomP50),
            headroom_p95_ms: round2(headroomP95),
            bottleneck_stage: bottleneckStage,
            bottleneck_label: STAGE_LABELS[bottleneckStage],
          }},
          barge_in: {{
            enabled: Boolean(cfg.barge_in_enabled),
            stop_ms: round2(bargeInStopMs),
            threshold_ms: BARGE_IN_THRESHOLD_MS,
            within_budget: bargeInWithinBudget,
          }},
          economics: {{
            asr_usd_per_hr: round4(asrUsd),
            llm_usd_per_hr: round4(llmUsd),
            tts_usd_per_hr: round4(ttsUsd),
            transport_usd_per_hr: round4(transportUsd),
            total_usd_per_hr: round4(totalUsd),
            cost_per_1k_minutes_usd: round2(costPer1kMin),
            cost_per_turn_usd: round4(costPerTurn),
          }},
          mode: "static_browser_simulator",
        }};
      }}

      function escSvg(str) {{
        return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
      }}

      function renderWaterfallSvg(activeSim) {{
        const w = 720, h = 320;
        const pl = 156, pr = 78, pt = 46, pb = 44;
        const pw = w - pl - pr, ph = h - pt - pb;

        const rows = [{{
          label: "Active Config",
          stages_ms: activeSim.stages_ms,
          p50_m2e_ms: activeSim.latency.p50_m2e_ms,
          p95_m2e_ms: activeSim.latency.p95_m2e_ms,
          is_active: true,
        }}];
        BENCHMARKS.forEach(function(b) {{
          rows.push({{
            label: b.name,
            stages_ms: b.stages_ms,
            p50_m2e_ms: b.p50_m2e_ms,
            p95_m2e_ms: b.p95_m2e_ms,
            is_active: false,
          }});
        }});

        let maxP95 = 1000.0;
        rows.forEach(function(r) {{
          if (r.p95_m2e_ms > maxP95) maxP95 = r.p95_m2e_ms;
        }});
        const xMax = Math.ceil(maxP95 / 200.0) * 200.0;
        const sx = function(ms) {{
          const c = Math.max(0.0, Math.min(xMax, ms));
          return pl + (c / xMax) * pw;
        }};

        const tickStep = xMax <= 1200.0 ? 200.0 : 400.0;
        let gridX = "";
        for (let tv = 0; tv <= xMax + 0.1; tv += tickStep) {{
          const x = sx(tv).toFixed(1);
          gridX += '<line x1="' + x + '" y1="' + pt + '" x2="' + x + '" y2="' + (pt + ph) + '" stroke="var(--line)" stroke-width="1" stroke-dasharray="2 3"/>';
          gridX += '<text x="' + x + '" y="' + (pt + ph + 16) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="10.5">' + Math.round(tv) + 'ms</text>';
        }}

        let legend = "";
        let lx = pl;
        STAGE_SPEC.forEach(function(item) {{
          legend += '<rect x="' + lx + '" y="12" width="10" height="10" rx="2" fill="' + item[2] + '"/>';
          legend += '<text x="' + (lx + 14) + '" y="21" fill="var(--ink)" font-family="var(--font-label)" font-size="10.5">' + escSvg(item[1]) + '</text>';
          lx += 18 + item[1].length * 6 + 10;
        }});

        const rowSlot = ph / Math.max(1, rows.length);
        const barH = Math.min(22.0, rowSlot * 0.56);
        let bars = "";
        rows.forEach(function(row, idx) {{
          const cy = pt + idx * rowSlot + rowSlot / 2.0;
          const by = cy - barH / 2.0;
          const weight = row.is_active ? "700" : "500";
          const fill = row.is_active ? "var(--rust)" : "var(--ink)";
          bars += '<text x="' + (pl - 8) + '" y="' + (cy + 4).toFixed(1) + '" text-anchor="end" fill="' + fill + '" font-family="var(--font-label)" font-size="11" font-weight="' + weight + '">' + escSvg(row.label) + '</text>';
          if (row.is_active) {{
            bars += '<rect x="' + pl + '" y="' + (by - 3).toFixed(1) + '" width="' + pw + '" height="' + (barH + 6).toFixed(1) + '" rx="3" fill="var(--peach-soft)" opacity="0.45"/>';
          }}
          let cursor = 0.0;
          STAGE_SPEC.forEach(function(item) {{
            const val = Number(row.stages_ms[item[0]] || 0.0);
            if (val <= 0.0) return;
            const x0 = sx(cursor);
            const x1 = sx(cursor + val);
            const segW = Math.max(0.8, x1 - x0);
            bars += '<rect x="' + x0.toFixed(1) + '" y="' + by.toFixed(1) + '" width="' + segW.toFixed(1) + '" height="' + barH.toFixed(1) + '" fill="' + item[2] + '" stroke="var(--sand)" stroke-width="0.6"/>';
            cursor += val;
          }});
          const p50X = sx(row.p50_m2e_ms);
          const p95X = sx(row.p95_m2e_ms);
          bars += '<line x1="' + p50X.toFixed(1) + '" y1="' + cy.toFixed(1) + '" x2="' + p95X.toFixed(1) + '" y2="' + cy.toFixed(1) + '" stroke="var(--ink)" stroke-width="1.6"/>';
          bars += '<line x1="' + p95X.toFixed(1) + '" y1="' + (cy - 5).toFixed(1) + '" x2="' + p95X.toFixed(1) + '" y2="' + (cy + 5).toFixed(1) + '" stroke="var(--ink)" stroke-width="1.8"/>';
          bars += '<text x="' + Math.min(w - 4, p95X + 6).toFixed(1) + '" y="' + (cy + 3.5).toFixed(1) + '" text-anchor="start" fill="var(--muted)" font-family="var(--font-label)" font-size="10">' + Math.round(row.p50_m2e_ms) + '/' + Math.round(row.p95_m2e_ms) + '</text>';
        }});

        const threshX = sx(CONVERSATIONAL_THRESHOLD_MS).toFixed(1);
        return (
          '<svg class="sd-svg" id="vl-svg-waterfall" viewBox="0 0 ' + w + ' ' + h + '" role="img" aria-label="Stacked Mouth-to-Ear voice latency waterfall">' +
          '<rect x="0" y="0" width="' + w + '" height="' + h + '" rx="6" fill="var(--sand)" stroke="var(--line)"/>' +
          legend + gridX + bars +
          '<line x1="' + threshX + '" y1="' + (pt - 4) + '" x2="' + threshX + '" y2="' + (pt + ph) + '" stroke="var(--hold)" stroke-width="2" stroke-dasharray="5 4"/>' +
          '<text x="' + threshX + '" y="' + (pt - 8) + '" text-anchor="middle" fill="var(--hold)" font-family="var(--font-label)" font-size="10.5" font-weight="700">500ms SLA</text>' +
          '<line x1="' + pl + '" y1="' + (pt + ph) + '" x2="' + (pl + pw) + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>' +
          '<line x1="' + pl + '" y1="' + pt + '" x2="' + pl + '" y2="' + (pt + ph) + '" stroke="var(--line-strong)" stroke-width="1.5"/>' +
          '<text x="' + (pl + pw / 2).toFixed(1) + '" y="' + (h - 8) + '" text-anchor="middle" fill="var(--muted)" font-family="var(--font-label)" font-size="11" font-weight="600">Mouth-to-Ear Turn-Taking Latency (ms) &middot; Stacked p50 Bars + p95 Whisker</text>' +
          '</svg>'
        );
      }}

      function readConfig() {{
        return {{
          profile: activeProfileId,
          vad_endpoint_ms: parseFloat(document.getElementById("vl-vad").value),
          asr_finalization_ms: parseFloat(document.getElementById("vl-asr").value),
          llm_ttft_ms: parseFloat(document.getElementById("vl-llm").value),
          tts_first_byte_ms: parseFloat(document.getElementById("vl-tts").value),
          webrtc_jitter_buffer_ms: parseFloat(document.getElementById("vl-jitter").value),
          network_rtt_ms: parseFloat(document.getElementById("vl-rtt").value),
          packet_loss_pct: parseFloat(document.getElementById("vl-loss").value),
          turns_per_hour: parseInt(document.getElementById("vl-turns").value, 10),
          streaming_asr: document.getElementById("vl-stream-asr").checked,
          sentence_chunked_tts: document.getElementById("vl-chunk-tts").checked,
          barge_in_enabled: document.getElementById("vl-barge-in").checked,
        }};
      }}

      function syncLabels(cfg) {{
        document.getElementById("vl-vad-val").textContent = Math.round(cfg.vad_endpoint_ms) + " ms";
        document.getElementById("vl-asr-val").textContent = Math.round(cfg.asr_finalization_ms) + " ms";
        document.getElementById("vl-llm-val").textContent = Math.round(cfg.llm_ttft_ms) + " ms";
        document.getElementById("vl-tts-val").textContent = Math.round(cfg.tts_first_byte_ms) + " ms";
        document.getElementById("vl-jitter-val").textContent = Math.round(cfg.webrtc_jitter_buffer_ms) + " ms";
        document.getElementById("vl-rtt-val").textContent = Math.round(cfg.network_rtt_ms) + " ms";
        document.getElementById("vl-loss-val").textContent = Number(cfg.packet_loss_pct).toFixed(1) + "%";
        document.getElementById("vl-turns-val").textContent = String(cfg.turns_per_hour);
      }}

      function fmtSigned(val) {{
        return (val >= 0 ? "+" : "") + val.toFixed(1) + "ms";
      }}

      function applyResult(res) {{
        const lat = res.latency, bi = res.barge_in, econ = res.economics, st = res.stages_ms;
        const banner = document.getElementById("vl-status-banner");
        if (lat.p50_within_500ms && bi.within_budget) {{
          banner.className = "vl-banner vl-banner--ok";
          banner.textContent = res.profile.name + ": p50 M2E " + lat.p50_m2e_ms.toFixed(1) + " ms (PASS <= 500ms), p95 " + lat.p95_m2e_ms.toFixed(1) + " ms, barge-in stop " + bi.stop_ms.toFixed(1) + " ms. Bottleneck: " + lat.bottleneck_label + ".";
        }} else {{
          banner.className = "vl-banner vl-banner--breach";
          banner.textContent = "SLA BREACH on " + res.profile.name + ": p50 M2E " + lat.p50_m2e_ms.toFixed(1) + " ms, p95 " + lat.p95_m2e_ms.toFixed(1) + " ms, barge-in stop " + bi.stop_ms.toFixed(1) + " ms. Dominant stage: " + lat.bottleneck_label + ".";
        }}

        document.getElementById("vl-m-p50").textContent = lat.p50_m2e_ms.toFixed(1) + " ms";
        document.getElementById("vl-m-p50-sub").textContent = (lat.p50_within_500ms ? "PASS" : "BREACH") + " vs 500ms (" + fmtSigned(lat.headroom_p50_ms) + ")";
        document.getElementById("vl-m-p95").textContent = lat.p95_m2e_ms.toFixed(1) + " ms";
        document.getElementById("vl-m-p95-sub").textContent = (lat.p95_within_500ms ? "PASS" : "BREACH") + " vs 500ms (" + fmtSigned(lat.headroom_p95_ms) + ")";
        document.getElementById("vl-m-barge").textContent = bi.stop_ms.toFixed(1) + " ms";
        document.getElementById("vl-m-barge-sub").textContent = (bi.within_budget ? "PASS" : "BREACH") + " vs 200ms budget";
        document.getElementById("vl-m-bottle").textContent = lat.bottleneck_label;
        document.getElementById("vl-m-arch").textContent = "Mode: " + res.profile.architecture;
        document.getElementById("vl-m-hr").textContent = "$" + econ.total_usd_per_hr.toFixed(2) + "/hr";
        document.getElementById("vl-m-turn").textContent = "$" + econ.cost_per_turn_usd.toFixed(4) + " per turn";
        document.getElementById("vl-m-1k").textContent = "$" + econ.cost_per_1k_minutes_usd.toFixed(2);
        document.getElementById("vl-m-econ-split").textContent = "ASR $" + econ.asr_usd_per_hr.toFixed(2) + " \u00b7 LLM $" + econ.llm_usd_per_hr.toFixed(2) + " \u00b7 TTS $" + econ.tts_usd_per_hr.toFixed(2);

        document.getElementById("vl-s-uplink").textContent = st.uplink_ms.toFixed(1) + " ms";
        document.getElementById("vl-s-vad").textContent = st.vad_ms.toFixed(1) + " ms";
        document.getElementById("vl-s-asr").textContent = st.asr_ms.toFixed(1) + " ms";
        document.getElementById("vl-s-llm").textContent = st.llm_ttft_ms.toFixed(1) + " ms";
        document.getElementById("vl-s-tts").textContent = st.tts_ms.toFixed(1) + " ms";
        document.getElementById("vl-s-down").textContent = st.downlink_jitter_ms.toFixed(1) + " ms";

        document.getElementById("vl-chart-waterfall").innerHTML = renderWaterfallSvg(res);
      }}

      function runSimulation() {{
        const cfg = readConfig();
        syncLabels(cfg);
        if (liveMode) {{
          fetch("/api/voice-lab/simulate", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify(cfg),
          }})
            .then(function(r) {{ return r.ok ? r.json() : Promise.reject(new Error("HTTP " + r.status)); }})
            .then(function(res) {{ applyResult(res); }})
            .catch(function() {{ applyResult(simulateVoiceStatic(cfg)); }});
        }} else {{
          applyResult(simulateVoiceStatic(cfg));
        }}
      }}

      function applyPreset(profileId) {{
        const p = PROFILE_CATALOG[profileId];
        if (!p) return;
        activeProfileId = profileId;
        document.getElementById("vl-vad").value = String(p.vad_endpoint_ms);
        document.getElementById("vl-asr").value = String(p.asr_finalization_ms);
        document.getElementById("vl-llm").value = String(p.llm_ttft_ms);
        document.getElementById("vl-tts").value = String(p.tts_first_byte_ms);
        document.getElementById("vl-jitter").value = String(p.webrtc_jitter_buffer_ms);
        document.getElementById("vl-rtt").value = String(p.network_rtt_ms);
        document.getElementById("vl-loss").value = String(p.packet_loss_pct);
        document.getElementById("vl-turns").value = String(DEFAULT_CONFIG.turns_per_hour);
        document.getElementById("vl-stream-asr").checked = true;
        document.getElementById("vl-chunk-tts").checked = true;
        document.getElementById("vl-barge-in").checked = true;
        runSimulation();
      }}

      [
        "vl-vad", "vl-asr", "vl-llm", "vl-tts", "vl-jitter",
        "vl-rtt", "vl-loss", "vl-turns", "vl-stream-asr",
        "vl-chunk-tts", "vl-barge-in"
      ].forEach(function(id) {{
        const el = document.getElementById(id);
        if (el) {{
          el.addEventListener("input", runSimulation);
          el.addEventListener("change", runSimulation);
        }}
      }});

      document.querySelectorAll("[data-preset]").forEach(function(btn) {{
        btn.addEventListener("click", function() {{
          document.querySelectorAll("[data-preset]").forEach(function(b) {{ b.classList.remove("vl-btn--primary"); }});
          btn.classList.add("vl-btn--primary");
          applyPreset(btn.getAttribute("data-preset"));
        }});
      }});
    }})();
    </script>
    """

    return page_shell("Real-Time Voice Latency Lab", "voice-lab", body, extra_style=extra_style)
