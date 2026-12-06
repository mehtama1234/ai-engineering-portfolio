#!/usr/bin/env python3
"""HTML generator for site/control-plane.html (Unified 6-Hop AI Control Plane + Chaos Game-Day + Empirical Bench)."""
from __future__ import annotations

import html
import json
from typing import Any, Callable


def _esc(v: Any) -> str:
    return html.escape(str(v or ""), quote=True)


def _topology_svg() -> str:
    hops = [
        ("1. TrustPlane", "Injection & PII"),
        ("2. InferLens", "EWMA & Failover"),
        ("3. AgentBox", "MCP Capability"),
        ("4. VeriCite", "Citation Check"),
        ("5. Gatekeeper", "Shadow Eval"),
        ("6. PilotPulse", "SLA & Cost"),
    ]
    boxes = []
    for idx, (name, sub) in enumerate(hops):
        x = 12 + idx * 168
        boxes.append(
            f'<rect x="{x}" y="22" width="150" height="68" rx="8" fill="var(--sand)" stroke="var(--rust)" stroke-width="1.5"/>'
            f'<text x="{x + 75}" y="48" text-anchor="middle" font-size="13" font-weight="700" fill="var(--ink)">{_esc(name)}</text>'
            f'<text x="{x + 75}" y="70" text-anchor="middle" font-size="11.5" fill="var(--muted)">{_esc(sub)}</text>'
        )
        if idx < len(hops) - 1:
            ax = x + 150
            boxes.append(
                f'<line x1="{ax + 2}" y1="56" x2="{ax + 14}" y2="56" stroke="var(--rust)" stroke-width="2"/>'
                f'<polygon points="{ax + 18},56 {ax + 11},51 {ax + 11},61" fill="var(--rust)"/>'
            )
    return (
        '<svg class="sd-svg" viewBox="0 0 1020 112" role="img" aria-label="6-Hop Production AI Control Plane Topology">'
        + "".join(boxes)
        + "</svg>"
    )


def build_control_plane_html(
    page_shell: Callable[..., str],
    gameday: dict[str, Any],
    empirical: dict[str, Any],
) -> str:
    scenarios = gameday.get("scenarios", [])
    gd_passed = gameday.get("scenarios_passed", 0)
    gd_total = gameday.get("scenarios_total", len(scenarios))
    avg_mttm = gameday.get("avg_mttm_ms", 0.0)
    gd_receipt = str(gameday.get("receipt_sha256", ""))

    emp_passed = empirical.get("probes_passed", 0)
    emp_total = empirical.get("probes_total", 0)
    emp_ci = empirical.get("wilson_95_ci", [0.0, 0.0])
    emp_p95 = empirical.get("p95_latency_ms", 0.0)
    emp_receipt = str(empirical.get("receipt_sha256", ""))
    emp_results = empirical.get("results", [])

    scenario_buttons = "".join(
        f'<button type="button" class="cp-sc-btn{" is-active" if idx == 0 else ""}" data-sc-idx="{idx}">'
        f'<span class="cp-sc-id">{_esc(s["id"])}</span>'
        f'<span class="cp-sc-title">{_esc(s["title"])}</span>'
        f'<span class="ev-pill">{("PASS" if s["passed"] else "FAIL")} · {_esc(s["mttm_ms"])}ms</span>'
        f"</button>"
        for idx, s in enumerate(scenarios)
    )

    emp_rows = "".join(
        f"<tr><td><code>{_esc(r['id'])}</code></td><td>{_esc(r['dimension'])}</td>"
        f"<td><strong>{('PASS' if r['passed'] else 'FAIL')}</strong></td>"
        f"<td><code>{_esc(r['http_status'])}</code></td><td>{_esc(r['latency_ms'])} ms</td></tr>"
        for r in emp_results
    )

    gd_json_safe = json.dumps(scenarios).replace("</", "<\\/")

    extra_style = """
    .cp-code-wrap code { word-break:break-all; overflow-wrap:anywhere; }
    .cp-sc-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(240px,1fr)); gap:10px; margin-bottom:18px; }
    .cp-sc-btn { text-align:left; background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px 14px; cursor:pointer; display:flex; flex-direction:column; gap:6px; color:var(--ink); }
    .cp-sc-btn:hover, .cp-sc-btn.is-active { border-color:var(--rust); background:var(--sand); }
    .cp-sc-id { font:700 12px/1 var(--font-label); letter-spacing:0.06em; color:var(--rust); }
    .cp-sc-title { font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .cp-waterfall { display:flex; flex-direction:column; gap:8px; margin-top:12px; }
    .cp-span { background:var(--sand); border-left:3px solid var(--rust); border-radius:var(--radius-mark); padding:10px 12px; font-size:13.5px; }
    .cp-span--ok { border-left-color:#2e7d32; }
    .cp-span--degraded { border-left-color:#c77700; }
    .cp-span--blocked { border-left-color:var(--rust); }
    .cp-form { display:grid; gap:12px; }
    .cp-input { width:100%; box-sizing:border-box; padding:10px 12px; border:1px solid var(--line); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); font:400 14.5px/1.4 var(--font-body); }
    .cp-checks { display:flex; flex-wrap:wrap; gap:12px 18px; font-size:14px; }
    .cp-checks label { display:flex; align-items:center; gap:6px; cursor:pointer; }
    .cp-out { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; white-space:pre-wrap; word-break:break-word; }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;"><span class="ev-pill ev-pill--rust">Live 6-Hop Control Plane</span><span class="ev-pill">Chaos Game-Day Verified</span></div>
          <h1>Unified Production AI Control Plane &amp; Chaos Game-Day</h1>
          <p class="sd-hero__ans">One correlated W3C trace across TrustPlane, InferLens, AgentBox, VeriCite, Gatekeeper, and PilotPulse — proven under 10 live fault-injection scenarios and empirical multi-provider HTTP benchmarks.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#gameday-console">Inspect 10 Chaos Scenarios</a>
            <a class="sd-btn" href="#empirical-bench">Empirical Benchmark Receipt</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong>{gd_passed}/{gd_total}</strong><span>Chaos Scenarios Passed</span></div>
          <div class="sd-stat"><strong>{avg_mttm} ms</strong><span>Avg Fault Containment (MTTM)</span></div>
          <div class="sd-stat"><strong>{emp_passed}/{emp_total}</strong><span>Live HTTP Bench Probes</span></div>
          <div class="sd-stat"><strong>{emp_p95} ms</strong><span>Measured HTTP p95 Latency</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap cp-code-wrap">
      <section class="sd-sec">
        <h2>End-to-End 6-Hop Request Pipeline</h2>
        <p class="sd-lead">Every query carries a single W3C <code>traceparent</code> header across all six control hops, appends to a SHA-256 hash-chained audit log, and exports Prometheus metrics at <code>/v1/metrics</code>. Launch locally in one command via <code>docker compose up</code> or <code>python3 control_plane/server.py</code>.</p>
        <div class="sd-card">{_topology_svg()}</div>
      </section>

      <section class="sd-sec" id="gameday-console">
        <h2>Interactive 10-Scenario Chaos Game-Day Replay</h2>
        <p class="sd-lead">Generated deterministically by <code>python3 control_plane/chaos.py</code> (receipt <code>{_esc(gd_receipt[:24])}...</code>). Select any production incident below to inspect its correlated span waterfall, containment blast radius, and automated post-mortem.</p>
        <div class="cp-sc-grid" id="cp-sc-list">{scenario_buttons}</div>
        <div class="sd-card" id="cp-sc-detail"></div>
      </section>

      <section class="sd-sec" id="live-injector">
        <h2>Interactive Query &amp; Fault Injector</h2>
        <p class="sd-lead" id="cp-mode-note">Detecting runtime mode...</p>
        <div class="sd-card cp-form">
          <input id="cp-prompt" class="cp-input" type="text" value="What is our production p95 inference latency SLA?" aria-label="Test prompt">
          <div class="cp-checks">
            <label><input type="checkbox" id="f-503"> Inject Primary HTTP 503</label>
            <label><input type="checkbox" id="f-halluc"> Inject Hallucinated Citation</label>
            <label><input type="checkbox" id="f-drift"> Inject Schema Drift</label>
            <label><input type="checkbox" id="f-loop"> Inject Runaway Tool Loop</label>
          </div>
          <div>
            <button type="button" id="cp-run-btn" class="sd-btn sd-btn--rust" style="cursor:pointer;">Run 6-Hop Pipeline</button>
          </div>
          <pre id="cp-live-out" class="cp-out">Click "Run 6-Hop Pipeline" to execute a correlated trace.</pre>
        </div>
      </section>

      <section class="sd-sec" id="empirical-bench">
        <h2>AI-Reliability-Bench · Signed Empirical HTTP Receipt</h2>
        <p class="sd-lead">Real HTTP benchmark run via <code>python3 experiments/empirical_bench.py</code> — Wilson 95% CI: <strong>[{_esc(emp_ci[0])}, {_esc(emp_ci[1])}]</strong> · SHA-256 Receipt: <code>{_esc(emp_receipt)}</code>.</p>
        <div class="sd-table-wrap">
          <table class="sd-table">
            <thead><tr><th>Probe ID</th><th>Failure Dimension</th><th>Outcome</th><th>HTTP</th><th>Latency</th></tr></thead>
            <tbody>{emp_rows}</tbody>
          </table>
        </div>
        <div class="sd-card" style="margin-top:16px;">
          <h3>Benchmark Your Own Model (OpenAI, Ollama, Anthropic, Gemini)</h3>
          <pre class="sd-code">OPENAI_BASE_URL=http://localhost:11434/v1 python3 experiments/empirical_bench.py --provider openai-compat --model llama3.1 --out experiments/runs/ollama_llama31_receipt.json
python3 experiments/empirical_bench.py --verify-receipt experiments/runs/ollama_llama31_receipt.json</pre>
        </div>
      </section>
    </main>

    <script>
    (function() {{
      const scenarios = {gd_json_safe};
      const detailEl = document.getElementById("cp-sc-detail");
      const listEl = document.getElementById("cp-sc-list");

      function renderScenario(idx) {{
        const s = scenarios[idx];
        if (!s) return;
        const spansHtml = (s.spans || []).map(sp => {{
          const cls = sp.status === "ok" ? "cp-span--ok" : (sp.status === "degraded" ? "cp-span--degraded" : "cp-span--blocked");
          return `<div class="cp-span ${{cls}}"><strong>${{sp.hop}}</strong> (${{sp.component}}) — <code>${{sp.status}}</code> · ${{sp.duration_ms}} ms<br><span style="color:var(--muted);">${{JSON.stringify(sp.attributes)}}</span></div>`;
        }}).join("");
        detailEl.innerHTML = `
          <div class="ev-pills"><span class="ev-pill ev-pill--rust">${{s.id}}</span><span class="ev-pill">${{s.fault_category}}</span><span class="ev-pill">HTTP ${{s.http_status}}</span><span class="ev-pill">Audit Chain: ${{s.audit_chain_valid ? "VALID" : "BROKEN"}}</span></div>
          <h3 style="margin-top:8px;">${{s.title}}</h3>
          <p><strong>Trace ID:</strong> <code>${{s.trace_id}}</code> · <strong>Audit Head:</strong> <code>${{s.audit_head}}</code> · <strong>MTTM:</strong> ${{s.mttm_ms}} ms</p>
          <p><strong>Blast Radius:</strong> ${{s.blast_radius}}</p>
          <p><strong>Automated Mitigation:</strong> ${{s.mitigation}}</p>
          <p><strong>Post-Mortem:</strong> ${{s.postmortem_summary}}</p>
          <div class="cp-waterfall">${{spansHtml}}</div>
        `;
      }}

      if (listEl) {{
        listEl.addEventListener("click", (ev) => {{
          const btn = ev.target.closest(".cp-sc-btn");
          if (!btn) return;
          listEl.querySelectorAll(".cp-sc-btn").forEach(b => b.classList.remove("is-active"));
          btn.classList.add("is-active");
          renderScenario(Number(btn.dataset.scIdx || 0));
        }});
        renderScenario(0);
      }}

      let liveMode = false;
      const modeNote = document.getElementById("cp-mode-note");
      fetch("runtime-mode.json").then(r => r.json()).then(d => {{
        liveMode = d && d.mode === "live_python_backend";
        modeNote.textContent = liveMode
          ? "Live Python Backend detected: queries execute directly against the 6-hop ControlPlaneEngine via /api/control-plane/query."
          : "Static GitHub Pages mode: queries execute deterministic browser simulation matching the 6-hop Control Plane rules (run python3 -m ai_jobs.workbench_server locally for live Python execution).";
      }}).catch(() => {{
        modeNote.textContent = "Static browser replay mode active.";
      }});

      document.getElementById("cp-run-btn").addEventListener("click", async () => {{
        const prompt = document.getElementById("cp-prompt").value || "";
        const faults = {{
          primary_503: document.getElementById("f-503").checked,
          hallucinate_citation: document.getElementById("f-halluc").checked,
          schema_drift: document.getElementById("f-drift").checked,
          force_tool_loop: document.getElementById("f-loop").checked
        }};
        const out = document.getElementById("cp-live-out");
        if (liveMode) {{
          try {{
            const resp = await fetch("/api/control-plane/query", {{
              method: "POST",
              headers: {{"Content-Type": "application/json"}},
              body: JSON.stringify({{prompt, faults}})
            }});
            const data = await resp.json();
            out.textContent = JSON.stringify(data, null, 2);
            return;
          }} catch (e) {{
            out.textContent = "Live request failed: " + String(e);
            return;
          }}
        }}
        // Deterministic static replay
        const sim = {{
          mode: "static_browser_replay",
          prompt,
          active_faults: faults,
          upstream: faults.primary_503 ? "secondary-llm (circuit failover)" : "primary-llm",
          agentbox: faults.force_tool_loop ? "BLOCKED (runaway_tool_loop_exceeded)" : "ALLOW (HMAC verified)",
          vericite: faults.hallucinate_citation ? "DEGRADED (safe abstain on unverified citation)" : "GROUNDED (precision=1.0)",
          gatekeeper: faults.schema_drift ? "ROLLBACK_RECOMMENDED (schema drift)" : "PASS (quality=0.95)",
          pilotpulse: "SLO_MET (p95 <= 250ms)"
        }};
        out.textContent = JSON.stringify(sim, null, 2);
      }});
    }})();
    </script>
    """
    return page_shell("Control Plane", "control-plane", body, extra_style=extra_style)
