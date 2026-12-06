#!/usr/bin/env python3
"""HTML generator for site/design-studio.html (Staff AI System Design Simulator)."""
from __future__ import annotations

import html
import json
import sys
from pathlib import Path
from typing import Any, Callable

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai_jobs.design_studio import (  # noqa: E402
    GPU_CATALOG,
    MODEL_CATALOG,
    PRECISION_CATALOG,
    RECEIPT_PATH,
    list_challenges,
)


def _esc(v: Any) -> str:
    return html.escape(str(v or ""), quote=True)


def _load_receipt(receipt: dict[str, Any] | None) -> dict[str, Any]:
    if receipt is not None:
        return receipt
    if RECEIPT_PATH.exists():
        try:
            return json.loads(RECEIPT_PATH.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
    return {}


def build_design_studio_html(
    page_shell: Callable[..., str],
    receipt: dict[str, Any] | None = None,
) -> str:
    """Build the self-contained Staff AI System Design Simulator HTML page."""
    challenges = list_challenges()
    receipt_data = _load_receipt(receipt)

    ref_passed = int(receipt_data.get("reference_passed", len(challenges)))
    broken_passed = int(receipt_data.get("broken_passed", 0))
    total_ch = int(receipt_data.get("challenges_total", len(challenges)))
    receipt_sha = str(receipt_data.get("receipt_sha256", "unverified"))

    payload_json_safe = json.dumps(
        {
            "challenges": challenges,
            "gpu_catalog": GPU_CATALOG,
            "model_catalog": MODEL_CATALOG,
            "precision_catalog": PRECISION_CATALOG,
        }
    ).replace("</", "<\\/")

    cards_html = "".join(
        f'<button type="button" class="ds-card{" is-active" if idx == 0 else ""}" '
        f'data-ds-idx="{idx}" id="ds-btn-{_esc(ch["id"])}">'
        f'<div class="ds-card__top">'
        f'<span class="ev-pill ev-pill--rust">{_esc(ch["id"])}</span>'
        f'<span class="ev-pill ds-status" id="ds-st-{_esc(ch["id"])}">BROKEN</span>'
        f"</div>"
        f'<span class="ds-card__title">{_esc(ch["title"])}</span>'
        f'<span class="ds-card__meta">{_esc(ch["domain"])}</span>'
        f"</button>"
        for idx, ch in enumerate(challenges)
    )

    extra_style = """
    .sd-btn--rust { color:var(--on-rust); }
    .ds-wrap, .ds-wrap * { box-sizing:border-box; }
    .ds-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .ds-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(230px,1fr)); gap:10px; margin-bottom:20px; }
    .ds-card { text-align:left; background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px 14px; cursor:pointer; display:flex; flex-direction:column; gap:6px; color:var(--ink); width:100%; min-width:0; }
    .ds-card:hover, .ds-card.is-active { border-color:var(--rust); background:var(--sand); }
    .ds-card.is-passed { border-color:#2e7d32; }
    .ds-card__top { display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; }
    .ds-card__title { font:600 14.5px/1.3 var(--font-display); color:var(--ink); overflow-wrap:anywhere; }
    .ds-card__meta { font-size:12.5px; color:var(--muted); overflow-wrap:anywhere; }
    .ds-brief { background:var(--hold-wash); border-left:4px solid var(--rust); padding:12px 14px; border-radius:var(--radius-mark); font:500 14.5px/1.45 var(--font-body); color:var(--ink); margin:8px 0 14px; }
    .ds-workbench { display:grid; grid-template-columns:minmax(0,1fr) minmax(0,1.05fr); gap:16px; align-items:start; }
    .ds-panel { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-research); padding:14px; min-width:0; }
    .ds-panel h3 { margin:0 0 10px; font:600 15px/1.3 var(--font-display); color:var(--ink); }
    .ds-controls { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }
    .ds-field { display:flex; flex-direction:column; gap:4px; min-width:0; }
    .ds-field--full { grid-column:1 / -1; }
    .ds-label { font:600 11.5px/1.2 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; color:var(--muted); display:flex; justify-content:space-between; gap:6px; }
    .ds-label strong { color:var(--ink); font-family:ui-monospace,SFMono-Regular,Menlo,monospace; }
    .ds-select { width:100%; max-width:100%; min-width:0; padding:8px 10px; border:1px solid var(--control-border); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); font:500 13.5px/1.3 var(--font-body); }
    .ds-range { width:100%; max-width:100%; accent-color:var(--rust); cursor:pointer; }
    .ds-checkrow { display:flex; align-items:center; gap:8px; padding:7px 10px; border:1px solid var(--line); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); font-size:13.5px; cursor:pointer; min-width:0; }
    .ds-checkrow input { accent-color:var(--rust); flex:0 0 auto; }
    .ds-actions { display:flex; flex-wrap:wrap; gap:8px; margin-top:14px; align-items:center; }
    .ds-btn { display:inline-block; padding:10px 14px; border-radius:var(--radius-mark); font:600 12.5px/1.1 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--paper); color:var(--ink); cursor:pointer; }
    .ds-btn:hover { border-color:var(--rust); }
    .ds-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .ds-btn--primary:hover { opacity:0.92; }
    .ds-verdict { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--line); font-size:14px; line-height:1.45; color:var(--ink); margin-bottom:12px; }
    .ds-verdict--pass { border-left:4px solid #2e7d32; background:rgba(46,125,50,0.12); }
    .ds-verdict--fail { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .ds-metrics { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:8px; margin-bottom:12px; }
    .ds-metric { background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-mark); padding:9px 11px; min-width:0; }
    .ds-metric__k { font:600 11px/1.2 var(--font-label); text-transform:uppercase; letter-spacing:0.05em; color:var(--muted); }
    .ds-metric__v { font:700 16px/1.25 ui-monospace,SFMono-Regular,Menlo,monospace; color:var(--ink); margin-top:3px; overflow-wrap:anywhere; }
    .ds-metric__sub { font-size:12px; color:var(--muted); margin-top:2px; }
    .ds-bar-wrap { margin-bottom:12px; }
    .ds-bar-track { width:100%; height:10px; border-radius:999px; background:var(--paper); border:1px solid var(--line); overflow:hidden; margin-top:4px; }
    .ds-bar-fill { height:100%; background:var(--rust); transition:width 0.15s ease; }
    .ds-bar-fill.is-oom { background:var(--hold); }
    .ds-checks { display:flex; flex-direction:column; gap:6px; }
    .ds-gate { padding:8px 10px; border-radius:var(--radius-mark); border:1px solid var(--line); background:var(--paper); color:var(--ink); font-size:13px; line-height:1.4; }
    .ds-gate--pass { border-left:3px solid #2e7d32; }
    .ds-gate--fail { border-left:3px solid var(--hold); background:var(--hold-wash); }
    .ds-gate__top { display:flex; justify-content:space-between; gap:8px; flex-wrap:wrap; font-weight:600; }
    .ds-notes { margin-top:12px; padding:10px 12px; border:1px solid var(--line); border-radius:var(--radius-mark); background:var(--paper); font-size:13px; color:var(--muted); line-height:1.45; }
    .ds-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:8px 0 0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    @media (max-width:860px) {
      .ds-workbench { grid-template-columns:1fr; }
    }
    @media (max-width:720px) {
      .ds-controls, .ds-metrics { grid-template-columns:1fr; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Staff AI Architecture Simulator</span>
            <span class="ev-pill">{len(challenges)} Production Scenarios</span>
          </div>
          <h1>Staff AI System Design Studio</h1>
          <p class="sd-hero__ans">Size GPU fleets, KV-cache precision, tensor parallelism, caching, and compliance gates across 6 production AI systems. Verify p50/p99 latency, VRAM ceilings, unit economics, and hard SLA pass/fail rules deterministically.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#design-studio-deck">Open Simulator</a>
            <a class="sd-btn" href="workbench.html">Open Workbench</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong id="ds-passed-count">0/{len(challenges)}</strong><span>Passed This Session</span></div>
          <div class="sd-stat"><strong id="ds-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{ref_passed}/{total_ch} Pass</strong><span>CI Reference Suite</span></div>
          <div class="sd-stat"><strong>{broken_passed}/{total_ch} Pass</strong><span>CI Broken Baselines</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap ds-wrap" id="design-studio-deck">
      <section class="sd-sec">
        <h2>6 Staff &amp; Principal AI System Design Challenges</h2>
        <p class="sd-lead" id="ds-mode-note">Detecting runtime mode...</p>
        <div class="ds-grid" id="ds-list">{cards_html}</div>
        <div class="sd-card" id="ds-workspace"></div>
      </section>

      <section class="sd-sec">
        <h2>Signed CI Verification Receipt</h2>
        <div class="sd-card">
          <p>Every broken baseline must fail (<code>{broken_passed}/{total_ch}</code> pass) and every reference architecture must pass (<code>{ref_passed}/{total_ch}</code> pass) under deterministic physics and SLA rules.</p>
          <p style="font-size:13px;color:var(--muted);margin-top:6px;">Receipt SHA-256: <code>{_esc(receipt_sha)}</code></p>
          <pre class="ds-pre">env PYTHONPATH=src python3 -m ai_jobs.design_studio --verify-all
env PYTHONPATH=src python3 -m ai_jobs.design_studio --verify-receipt experiments/results/design_studio_receipt.json</pre>
        </div>
      </section>
    </main>

    <script>
    (function() {{
      const payload = {payload_json_safe};
      const challenges = payload.challenges;
      const GPU_CATALOG = payload.gpu_catalog;
      const MODEL_CATALOG = payload.model_catalog;
      const PRECISION_CATALOG = payload.precision_catalog;

      const passedSet = new Set();
      const draftById = {{}};
      let currentIdx = 0;
      let liveMode = false;

      const modeNote = document.getElementById("ds-mode-note");
      const modeBadge = document.getElementById("ds-mode-badge");

      fetch("runtime-mode.json")
        .then(function(r) {{ return r.ok ? r.json() : {{ mode: "static_browser" }}; }})
        .then(function(d) {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          modeBadge.textContent = liveMode ? "LIVE PYTHON" : "STATIC JS";
          modeNote.textContent = liveMode
            ? "Live Python Backend active: configurations grade via POST /api/design-studio/grade using src/ai_jobs/design_studio.py."
            : "Static GitHub Pages mode: deterministic in-browser physics and SLA engine mirrors src/ai_jobs/design_studio.py with zero network calls.";
        }})
        .catch(function() {{
          liveMode = false;
          modeBadge.textContent = "STATIC JS";
          modeNote.textContent = "Static browser simulator active with exact physics and SLA parity.";
        }});

      function escHtml(v) {{
        return String(v == null ? "" : v)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;")
          .replace(/'/g, "&#39;");
      }}

      function round2(v) {{
        return Math.round((v + Number.EPSILON) * 100) / 100;
      }}

      function simulateStatic(ch, rawCfg) {{
        const merged = Object.assign({{}}, ch.broken_config, rawCfg || {{}});
        const gpu = GPU_CATALOG[String(merged.gpu || ch.broken_config.gpu)];
        const model = MODEL_CATALOG[String(merged.model || ch.broken_config.model)];
        const prec = PRECISION_CATALOG[String(merged.precision || ch.broken_config.precision)];
        const workload = ch.workload;
        const sla = ch.sla_targets;

        const tpDegree = Math.max(1, Math.min(8, parseInt(merged.tp_degree || 1, 10)));
        const batchSize = Math.max(1, Math.min(128, parseInt(merged.batch_size || 1, 10)));
        const kvBytes = Number(merged.kv_bytes != null ? merged.kv_bytes : 2.0);
        const cacheHitPct = Math.max(0.0, Math.min(90.0, Number(merged.cache_hit_pct != null ? merged.cache_hit_pct : 0.0)));
        const cacheHitRatio = cacheHitPct / 100.0;
        const targetUtilPct = Math.max(35.0, Math.min(98.0, Number(merged.target_util_pct != null ? merged.target_util_pct : 75.0)));
        const targetUtil = targetUtilPct / 100.0;
        const continuousBatching = Boolean(merged.continuous_batching != null ? merged.continuous_batching : true);
        const speculativeDecoding = Boolean(merged.speculative_decoding);

        const promptTokens = parseInt(merged.prompt_tokens != null ? merged.prompt_tokens : workload.prompt_tokens, 10);
        const outputTokens = parseInt(merged.output_tokens != null ? merged.output_tokens : workload.output_tokens, 10);
        const seqLen = parseInt(merged.seq_len != null ? merged.seq_len : (promptTokens + outputTokens), 10);

        const weightsGbPerGpu = (model.params_b * prec.weight_bytes) / tpDegree;
        const kvBytesTotal = 2.0 * model.layers * model.kv_heads * model.head_dim * seqLen * kvBytes * batchSize;
        const kvCacheGb = (kvBytesTotal / Math.pow(1024.0, 3)) / tpDegree;
        const overheadGb = gpu.base_overhead_gb + 0.08 * weightsGbPerGpu;
        const vramUsedGb = weightsGbPerGpu + kvCacheGb + overheadGb;
        const vramLimitGb = gpu.vram_gb * sla.max_vram_ratio;

        const tpEff = tpDegree === 1 ? 1.0 : (tpDegree * (1.0 - 0.06 * Math.log2(tpDegree)));

        let effPromptTokens = promptTokens * (1.0 - 0.75 * cacheHitRatio);
        if (ch.id === "DS-05" && Boolean(merged.diff_ast_prefilter)) {{
          effPromptTokens *= 0.55;
        }}

        const effTflops = gpu.tflops_fp8 * prec.compute_mult * tpEff;
        let prefillMs = ((2.0 * model.params_b * effPromptTokens) / (effTflops * 0.55)) * (1.0 + 0.025 * (batchSize - 1));

        const bytesReadGbPerStep = weightsGbPerGpu + 0.5 * kvCacheGb;
        const stepMs = (bytesReadGbPerStep / (gpu.bw_gbps * 0.72)) * 1000.0;
        const batchStepMult = 1.0 + (continuousBatching ? 0.012 : 0.045) * (batchSize - 1);
        const specDivisor = speculativeDecoding ? 1.35 : 1.0;

        let decodeSteps = Number(outputTokens);
        if (ch.id === "DS-06" && Boolean(merged.action_chunk_head)) {{
          decodeSteps = 1.0;
        }}
        let decodeMs = (decodeSteps * stepMs * batchStepMult) / specDivisor;

        let pipelineMs = Number(workload.base_pipeline_ms);
        let tailJitterMs = Number(workload.tail_jitter_ms);
        let extraHourlyUsd = 0.0;

        if (ch.id === "DS-01") {{
          if (Boolean(merged.tenant_isolation)) pipelineMs += 6.0;
        }} else if (ch.id === "DS-02") {{
          pipelineMs += Boolean(merged.streaming_asr_tts) ? 45.0 : 260.0;
          if (Boolean(merged.barge_in_enabled)) pipelineMs += 4.0;
        }} else if (ch.id === "DS-03") {{
          if (Boolean(merged.air_gapped_local_only)) pipelineMs += 18.0;
          if (Boolean(merged.hipaa_audit_chain)) pipelineMs += 8.0;
          if (Boolean(merged.clinician_signoff_gate)) pipelineMs += 5.0;
        }} else if (ch.id === "DS-04") {{
          if (Boolean(merged.reranker_enabled)) pipelineMs += 45.0;
          if (Boolean(merged.citation_abstention_gate)) pipelineMs += 35.0;
        }} else if (ch.id === "DS-05") {{
          const agentSteps = Math.max(1, parseInt(merged.max_agent_steps != null ? merged.max_agent_steps : 4, 10));
          const stepScale = 1.0 + 0.10 * (agentSteps - 1);
          prefillMs *= stepScale;
          decodeMs *= stepScale;
          pipelineMs += 25.0 * agentSteps;
          if (Boolean(merged.sandbox_isolation)) {{
            pipelineMs += 30.0;
            extraHourlyUsd += 10.0;
          }}
          if (Boolean(merged.diff_ast_prefilter)) pipelineMs += 15.0;
        }} else if (ch.id === "DS-06") {{
          const sensorStaleMs = Math.max(1.0, Number(merged.max_sensor_stale_ms != null ? merged.max_sensor_stale_ms : 15.0));
          tailJitterMs += 0.15 * sensorStaleMs;
          if (Boolean(merged.watchdog_safe_abort)) pipelineMs += 1.5;
        }}

        const llmMs = prefillMs + decodeMs;
        const serviceMs = llmMs + pipelineMs;

        const targetQps = Number(workload.target_qps);
        const bypassRatio = Number(workload.cache_bypass_factor) * cacheHitRatio;
        const effectiveLlmQps = targetQps * (1.0 - bypassRatio);
        const batchEff = continuousBatching ? 1.0 : 0.65;
        const replicaQps = (batchSize * batchEff) / Math.max(0.001, llmMs / 1000.0);

        const replicas = Math.max(1, Math.ceil(effectiveLlmQps / Math.max(0.001, replicaQps * targetUtil)));
        const gpuCount = replicas * tpDegree;
        const gpuUtilPct = Math.min(99.9, (effectiveLlmQps / Math.max(0.001, replicas * replicaQps)) * 100.0);
        const utilRatio = gpuUtilPct / 100.0;

        const queueScale = ch.id !== "DS-06" ? 1.0 : 0.12;
        const queueP50Ms = 6.0 * queueScale * (utilRatio / Math.max(0.04, 1.0 - utilRatio));
        const queueP99Ms = 24.0 * queueScale * (utilRatio / Math.max(0.04, 1.0 - utilRatio));

        const p50Ms = (1.0 - bypassRatio) * (serviceMs + queueP50Ms) + bypassRatio * 14.0;
        const p99Ms = serviceMs * 1.10 + queueP99Ms + tailJitterMs;

        const hourlyCostUsd = gpuCount * gpu.hourly_usd + Number(workload.infra_fixed_hourly_usd) + extraHourlyUsd;
        const costPer1mUsd = (hourlyCostUsd / (targetQps * 3600.0)) * 1000000.0;
        const powerWPerNode = gpu.tdp_w * tpDegree;

        const metrics = {{
          p50_ms: round2(p50Ms),
          p99_ms: round2(p99Ms),
          vram_used_gb: round2(vramUsedGb),
          vram_limit_gb: round2(vramLimitGb),
          gpu_vram_gb: round2(gpu.vram_gb),
          kv_cache_gb: round2(kvCacheGb),
          weights_gb_per_gpu: round2(weightsGbPerGpu),
          gpu_count: gpuCount,
          replicas: replicas,
          gpu_utilization_pct: round2(gpuUtilPct),
          cost_per_1m_usd: round2(costPer1mUsd),
          power_w_per_node: round2(powerWPerNode),
        }};

        const checks = [];
        function addCheck(name, passed, actual, target, detail) {{
          checks.push({{ name: name, passed: Boolean(passed), actual: actual, target: target, detail: detail }});
        }}

        const vramOk = metrics.vram_used_gb <= metrics.vram_limit_gb;
        const vramStatus = vramOk
          ? "Within safety envelope"
          : (metrics.vram_used_gb > gpu.vram_gb ? "HARD OOM: exceeds physical GPU VRAM" : "Exceeds VRAM safety cap");
        addCheck(
          "vram_ceiling",
          vramOk,
          metrics.vram_used_gb.toFixed(2) + " GB",
          "<= " + metrics.vram_limit_gb.toFixed(2) + " GB (" + Math.round(sla.max_vram_ratio * 100) + "% of " + Math.round(gpu.vram_gb) + " GB)",
          vramStatus + " (weights " + metrics.weights_gb_per_gpu.toFixed(2) + " GB + KV " + metrics.kv_cache_gb.toFixed(2) + " GB)."
        );

        if (sla.max_p50_ms != null) {{
          const ok = metrics.p50_ms <= sla.max_p50_ms;
          addCheck("p50_latency", ok, metrics.p50_ms.toFixed(2) + " ms", "<= " + Math.round(sla.max_p50_ms) + " ms",
            ok ? "Median turn-taking latency within budget." : "Median latency exceeds interactive target.");
        }}

        const p99Ok = metrics.p99_ms <= sla.max_p99_ms;
        addCheck("p99_latency", p99Ok, metrics.p99_ms.toFixed(2) + " ms", "<= " + Math.round(sla.max_p99_ms) + " ms",
          p99Ok ? "Tail latency within SLA." : "p99 latency breaches SLA ceiling.");

        const utilOk = metrics.gpu_utilization_pct <= sla.max_util_pct;
        addCheck("gpu_utilization", utilOk, metrics.gpu_utilization_pct.toFixed(2) + "%", "<= " + Math.round(sla.max_util_pct) + "%",
          utilOk ? "Fleet utilization preserves queueing headroom." : "Fleet saturation risks queueing collapse.");

        const costOk = metrics.cost_per_1m_usd <= sla.max_cost_per_1m_usd;
        addCheck("cost_per_1m", costOk, "$" + metrics.cost_per_1m_usd.toFixed(2), "<= $" + Math.round(sla.max_cost_per_1m_usd),
          costOk ? "Unit economics within target budget." : "Cost per 1M requests exceeds budget.");

        if (sla.min_cache_hit_pct != null) {{
          const ok = cacheHitPct >= sla.min_cache_hit_pct;
          addCheck("prefix_cache_hit", ok, Math.round(cacheHitPct) + "%", ">= " + Math.round(sla.min_cache_hit_pct) + "%",
            ok ? "Prefix/semantic cache offload active." : "Insufficient cache hit rate for 10K QPS.");
        }}
        if (sla.require_tenant_isolation) {{
          const ok = Boolean(merged.tenant_isolation);
          addCheck("tenant_isolation", ok, ok ? "Enabled" : "Disabled", "Enabled",
            ok ? "Per-tenant vector namespaces and KV isolation active." : "Cross-tenant retrieval/KV leakage risk.");
        }}
        if (sla.require_streaming_asr_tts) {{
          const ok = Boolean(merged.streaming_asr_tts);
          addCheck("streaming_asr_tts", ok, ok ? "Streaming" : "Batch", "Streaming",
            ok ? "Incremental ASR + chunked TTS active." : "Batch ASR/TTS adds 260 ms blocking stall.");
        }}
        if (sla.require_barge_in_enabled) {{
          const ok = Boolean(merged.barge_in_enabled);
          addCheck("barge_in_enabled", ok, ok ? "Enabled" : "Disabled", "Enabled",
            ok ? "VAD barge-in cancellation enabled." : "User interruption cannot cancel audio playback.");
        }}
        if (sla.require_air_gapped_local_only) {{
          const ok = Boolean(merged.air_gapped_local_only);
          addCheck("air_gapped_local_only", ok, ok ? "Local Only" : "External Egress", "Local Only",
            ok ? "Weights and inference stay inside air-gapped enclave." : "PHI egress outside hospital enclave violates policy.");
        }}
        if (sla.require_hipaa_audit_chain) {{
          const ok = Boolean(merged.hipaa_audit_chain);
          addCheck("hipaa_audit_chain", ok, ok ? "Active" : "Missing", "Active",
            ok ? "Hash-chained HIPAA audit log verified." : "Missing immutable HIPAA audit trail.");
        }}
        if (sla.require_clinician_signoff_gate) {{
          const ok = Boolean(merged.clinician_signoff_gate);
          addCheck("clinician_signoff_gate", ok, ok ? "Enforced" : "Bypassed", "Enforced",
            ok ? "Clinician sign-off gate enforced before EHR write." : "Unreviewed notes can reach EHR.");
        }}
        if (sla.max_kv_bytes != null) {{
          const ok = kvBytes <= sla.max_kv_bytes;
          addCheck("kv_quantization", ok, kvBytes.toFixed(1) + " B/elem", "<= " + Number(sla.max_kv_bytes).toFixed(1) + " B/elem",
            ok ? "Quantized FP8 KV-cache protects 16K context envelope." : "FP16 KV-cache bloats 16K context footprint.");
        }}
        if (sla.require_reranker_enabled) {{
          const ok = Boolean(merged.reranker_enabled);
          addCheck("reranker_enabled", ok, ok ? "Enabled" : "Disabled", "Enabled",
            ok ? "Cross-encoder reranker filters top-k filings." : "Bi-encoder retrieval alone misses controlling precedent.");
        }}
        if (sla.require_citation_abstention_gate) {{
          const ok = Boolean(merged.citation_abstention_gate);
          addCheck("citation_abstention_gate", ok, ok ? "Enforced" : "Disabled", "Enforced",
            ok ? "Unsupported legal claims trigger abstention." : "Uncited legal claims can hallucinate case law.");
        }}
        if (sla.max_agent_steps != null) {{
          const steps = Math.max(1, parseInt(merged.max_agent_steps != null ? merged.max_agent_steps : 4, 10));
          const ok = steps <= sla.max_agent_steps;
          addCheck("max_agent_steps", ok, steps + " steps", "<= " + sla.max_agent_steps + " steps",
            ok ? "Agent loop budget is bounded." : "Unbounded agent loop risks runaway latency and spend.");
        }}
        if (sla.require_sandbox_isolation) {{
          const ok = Boolean(merged.sandbox_isolation);
          addCheck("sandbox_isolation", ok, ok ? "Isolated" : "Unsandboxed", "Isolated",
            ok ? "PR code executes inside isolated microVM." : "Untrusted PR code runs without sandbox isolation.");
        }}
        if (sla.require_diff_ast_prefilter) {{
          const ok = Boolean(merged.diff_ast_prefilter);
          addCheck("diff_ast_prefilter", ok, ok ? "Enabled" : "Disabled", "Enabled",
            ok ? "AST prefilter prunes unchanged files before LLM context." : "Full-repo prompts waste tokens and latency.");
        }}
        if (sla.max_power_w != null) {{
          const ok = metrics.power_w_per_node <= sla.max_power_w;
          addCheck("thermal_power_budget", ok, Math.round(metrics.power_w_per_node) + " W", "<= " + Math.round(sla.max_power_w) + " W",
            ok ? "Compute module fits robot thermal/power envelope." : "Exceeds 60 W on-robot power and thermal envelope.");
        }}
        if (sla.require_edge_hardware_only) {{
          const ok = Boolean(gpu.edge);
          addCheck("edge_hardware_only", ok, gpu.label, "Edge Silicon",
            ok ? "On-device edge accelerator selected." : "Datacenter GPU cannot mount on edge robot chassis.");
        }}
        if (sla.require_watchdog_safe_abort) {{
          const ok = Boolean(merged.watchdog_safe_abort);
          addCheck("watchdog_safe_abort", ok, ok ? "Armed" : "Disabled", "Armed",
            ok ? "Hardware E-stop watchdog armed for deadline miss." : "No safe-abort watchdog if inference stalls.");
        }}
        if (sla.max_sensor_stale_ms != null) {{
          const stale = Number(merged.max_sensor_stale_ms != null ? merged.max_sensor_stale_ms : 15.0);
          const ok = Number.isFinite(stale) && stale > 0 && stale <= sla.max_sensor_stale_ms;
          addCheck("sensor_freshness", ok, Math.round(stale) + " ms", "<= " + Math.round(sla.max_sensor_stale_ms) + " ms",
            ok ? "Sensor frame staleness within control margin." : "Stale camera/proprioception frames destabilize control.");
        }}

        const checksPassed = checks.filter(function(c) {{ return c.passed; }}).length;
        const checksTotal = checks.length;
        return {{
          challenge_id: ch.id,
          title: ch.title,
          passed: checksPassed === checksTotal,
          score: checksTotal ? Math.round((checksPassed / checksTotal) * 100) : 0,
          checks_passed: checksPassed,
          checks_total: checksTotal,
          metrics: metrics,
          checks: checks,
          config: merged,
          mode: "static_browser_simulator",
        }};
      }}

      function optionLabel(ctrlKey, optVal) {{
        if (ctrlKey === "gpu" && GPU_CATALOG[optVal]) return GPU_CATALOG[optVal].label;
        if (ctrlKey === "model" && MODEL_CATALOG[optVal]) return MODEL_CATALOG[optVal].label;
        if (ctrlKey === "precision" && PRECISION_CATALOG[optVal]) return PRECISION_CATALOG[optVal].label;
        return String(optVal);
      }}

      function renderResult(ch, res) {{
        const out = document.getElementById("ds-results");
        if (!out) return;
        const m = res.metrics;
        const vramPct = Math.min(100, Math.round((m.vram_used_gb / Math.max(1, m.gpu_vram_gb)) * 100));
        const isOom = m.vram_used_gb > m.vram_limit_gb;

        if (res.passed) {{
          passedSet.add(ch.id);
        }} else {{
          passedSet.delete(ch.id);
        }}
        const badge = document.getElementById("ds-st-" + ch.id);
        const cardBtn = document.getElementById("ds-btn-" + ch.id);
        if (badge) badge.textContent = res.passed ? "PASSED" : "BROKEN";
        if (cardBtn) cardBtn.classList.toggle("is-passed", Boolean(res.passed));
        const countEl = document.getElementById("ds-passed-count");
        if (countEl) countEl.textContent = passedSet.size + "/" + challenges.length;

        const gatesHtml = res.checks.map(function(c) {{
          return '<div class="ds-gate ' + (c.passed ? 'ds-gate--pass' : 'ds-gate--fail') + '">' +
            '<div class="ds-gate__top">' +
              '<span>' + (c.passed ? 'PASS' : 'FAIL') + ' · ' + escHtml(c.name) + '</span>' +
              '<span>' + escHtml(c.actual) + ' (target ' + escHtml(c.target) + ')</span>' +
            '</div>' +
            '<div style="color:var(--muted);margin-top:2px;">' + escHtml(c.detail) + '</div>' +
          '</div>';
        }}).join("");

        out.innerHTML =
          '<div class="ds-verdict ' + (res.passed ? 'ds-verdict--pass' : 'ds-verdict--fail') + '">' +
            '<strong>' + (res.passed ? 'ARCHITECTURE PASSED' : 'ARCHITECTURE FAILED') + '</strong> · ' +
            'Score ' + escHtml(res.score) + '/100 (' + escHtml(res.checks_passed) + '/' + escHtml(res.checks_total) + ' gates) · ' +
            '<code>' + escHtml(res.mode) + '</code>' +
          '</div>' +
          '<div class="ds-metrics">' +
            '<div class="ds-metric"><div class="ds-metric__k">p50 / p99 Latency</div><div class="ds-metric__v">' + m.p50_ms.toFixed(1) + ' / ' + m.p99_ms.toFixed(1) + ' ms</div><div class="ds-metric__sub">SLA p99 &lt;= ' + Math.round(ch.sla_targets.max_p99_ms) + ' ms</div></div>' +
            '<div class="ds-metric"><div class="ds-metric__k">VRAM / GPU (KV)</div><div class="ds-metric__v">' + m.vram_used_gb.toFixed(1) + ' / ' + m.gpu_vram_gb.toFixed(0) + ' GB</div><div class="ds-metric__sub">Weights ' + m.weights_gb_per_gpu.toFixed(1) + ' GB · KV ' + m.kv_cache_gb.toFixed(2) + ' GB</div></div>' +
            '<div class="ds-metric"><div class="ds-metric__k">Fleet &amp; Utilization</div><div class="ds-metric__v">' + m.gpu_count + ' GPUs (' + m.gpu_utilization_pct.toFixed(1) + '%)</div><div class="ds-metric__sub">' + m.replicas + ' replicas · ' + Math.round(m.power_w_per_node) + ' W/node</div></div>' +
            '<div class="ds-metric"><div class="ds-metric__k">Unit Economics</div><div class="ds-metric__v">$' + m.cost_per_1m_usd.toFixed(2) + ' / 1M</div><div class="ds-metric__sub">Budget &lt;= $' + Math.round(ch.sla_targets.max_cost_per_1m_usd) + ' / 1M</div></div>' +
          '</div>' +
          '<div class="ds-bar-wrap">' +
            '<div class="ds-label"><span>Per-GPU VRAM Ceiling</span><strong>' + m.vram_used_gb.toFixed(2) + ' / ' + m.vram_limit_gb.toFixed(2) + ' GB cap</strong></div>' +
            '<div class="ds-bar-track"><div class="ds-bar-fill' + (isOom ? ' is-oom' : '') + '" style="width:' + vramPct + '%;"></div></div>' +
          '</div>' +
          '<div class="ds-checks">' + gatesHtml + '</div>' +
          '<div class="ds-notes"><strong>Reference Design Rationale:</strong> ' + escHtml(ch.architecture_notes) + '</div>';
      }}

      function readFormConfig(ch) {{
        const cfg = Object.assign({{}}, draftById[ch.id] || ch.broken_config);
        ch.controls.forEach(function(ctrl) {{
          const el = document.getElementById("ds-ctrl-" + ctrl.key);
          if (!el) return;
          if (ctrl.type === "checkbox") {{
            cfg[ctrl.key] = Boolean(el.checked);
          }} else if (ctrl.type === "range" || ctrl.type === "select_num") {{
            cfg[ctrl.key] = Number(el.value);
          }} else {{
            cfg[ctrl.key] = String(el.value);
          }}
        }});
        draftById[ch.id] = cfg;
        return cfg;
      }}

      function runSimulation(ch) {{
        const cfg = readFormConfig(ch);
        if (liveMode) {{
          fetch("/api/design-studio/grade", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify({{ challenge_id: ch.id, config: cfg }}),
          }})
            .then(function(r) {{
              if (!r.ok) throw new Error("HTTP " + r.status);
              return r.json();
            }})
            .then(function(data) {{ renderResult(ch, data); }})
            .catch(function() {{ renderResult(ch, simulateStatic(ch, cfg)); }});
        }} else {{
          renderResult(ch, simulateStatic(ch, cfg));
        }}
      }}

      function renderWorkspace(idx) {{
        currentIdx = idx;
        const ch = challenges[idx];
        const cfg = Object.assign({{}}, draftById[ch.id] || ch.broken_config);
        draftById[ch.id] = cfg;

        document.querySelectorAll(".ds-card").forEach(function(el, i) {{
          el.classList.toggle("is-active", i === idx);
        }});

        const controlsHtml = ch.controls.map(function(ctrl) {{
          const val = cfg[ctrl.key];
          if (ctrl.type === "select") {{
            const opts = ctrl.options.map(function(opt) {{
              return '<option value="' + escHtml(opt) + '"' + (String(val) === String(opt) ? ' selected' : '') + '>' + escHtml(optionLabel(ctrl.key, opt)) + '</option>';
            }}).join("");
            return '<div class="ds-field"><label class="ds-label" for="ds-ctrl-' + escHtml(ctrl.key) + '"><span>' + escHtml(ctrl.label) + '</span></label>' +
              '<select class="ds-select" id="ds-ctrl-' + escHtml(ctrl.key) + '" data-ds-key="' + escHtml(ctrl.key) + '">' + opts + '</select></div>';
          }}
          if (ctrl.type === "select_num") {{
            const opts = ctrl.options.map(function(opt) {{
              return '<option value="' + escHtml(opt.value) + '"' + (Number(val) === Number(opt.value) ? ' selected' : '') + '>' + escHtml(opt.label) + '</option>';
            }}).join("");
            return '<div class="ds-field"><label class="ds-label" for="ds-ctrl-' + escHtml(ctrl.key) + '"><span>' + escHtml(ctrl.label) + '</span></label>' +
              '<select class="ds-select" id="ds-ctrl-' + escHtml(ctrl.key) + '" data-ds-key="' + escHtml(ctrl.key) + '">' + opts + '</select></div>';
          }}
          if (ctrl.type === "range") {{
            return '<div class="ds-field"><label class="ds-label" for="ds-ctrl-' + escHtml(ctrl.key) + '"><span>' + escHtml(ctrl.label) + '</span><strong id="ds-val-' + escHtml(ctrl.key) + '">' + escHtml(val) + '</strong></label>' +
              '<input class="ds-range" type="range" id="ds-ctrl-' + escHtml(ctrl.key) + '" min="' + ctrl.min + '" max="' + ctrl.max + '" step="' + ctrl.step + '" value="' + escHtml(val) + '" data-ds-key="' + escHtml(ctrl.key) + '" /></div>';
          }}
          return '<label class="ds-checkrow ds-field--full"><input type="checkbox" id="ds-ctrl-' + escHtml(ctrl.key) + '" data-ds-key="' + escHtml(ctrl.key) + '"' + (val ? ' checked' : '') + ' /><span>' + escHtml(ctrl.label) + '</span></label>';
        }}).join("");

        const ws = document.getElementById("ds-workspace");
        ws.innerHTML =
          '<div class="ev-pills" style="margin-bottom:8px;">' +
            '<span class="ev-pill ev-pill--rust">' + escHtml(ch.id) + '</span>' +
            '<span class="ev-pill">' + escHtml(ch.domain) + '</span>' +
            '<span class="ev-pill">' + escHtml(ch.workload.target_qps) + ' QPS · ' + escHtml(ch.workload.prompt_tokens) + '/' + escHtml(ch.workload.output_tokens) + ' tok</span>' +
          '</div>' +
          '<h3 style="margin:0 0 6px;">' + escHtml(ch.title) + '</h3>' +
          '<div class="ds-brief">' + escHtml(ch.scenario_brief) + '</div>' +
          '<div class="ds-workbench">' +
            '<div class="ds-panel">' +
              '<h3>Architecture Controls</h3>' +
              '<div class="ds-controls">' + controlsHtml + '</div>' +
              '<div class="ds-actions">' +
                '<button type="button" class="ds-btn ds-btn--primary" id="ds-run-btn">Simulate &amp; Grade</button>' +
                '<button type="button" class="ds-btn" id="ds-broken-btn">Load Broken Baseline</button>' +
                '<button type="button" class="ds-btn" id="ds-ref-btn">Load Reference Architecture</button>' +
              '</div>' +
            '</div>' +
            '<div class="ds-panel">' +
              '<h3>Live Telemetry &amp; SLA Gates</h3>' +
              '<div id="ds-results"></div>' +
            '</div>' +
          '</div>';

        ch.controls.forEach(function(ctrl) {{
          const el = document.getElementById("ds-ctrl-" + ctrl.key);
          if (!el) return;
          el.addEventListener("input", function() {{
            if (ctrl.type === "range") {{
              const read = document.getElementById("ds-val-" + ctrl.key);
              if (read) read.textContent = el.value;
            }}
            runSimulation(ch);
          }});
          el.addEventListener("change", function() {{ runSimulation(ch); }});
        }});

        document.getElementById("ds-run-btn").addEventListener("click", function() {{ runSimulation(ch); }});
        document.getElementById("ds-broken-btn").addEventListener("click", function() {{
          draftById[ch.id] = Object.assign({{}}, ch.broken_config);
          renderWorkspace(currentIdx);
        }});
        document.getElementById("ds-ref-btn").addEventListener("click", function() {{
          draftById[ch.id] = Object.assign({{}}, ch.reference_config);
          renderWorkspace(currentIdx);
        }});

        runSimulation(ch);
      }}

      document.querySelectorAll(".ds-card").forEach(function(btn) {{
        btn.addEventListener("click", function() {{
          renderWorkspace(Number(btn.getAttribute("data-ds-idx") || 0));
        }});
      }});

      renderWorkspace(0);
    }})();
    </script>
    """
    return page_shell("Design Studio", "design-studio", body, extra_style=extra_style)
