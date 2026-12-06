#!/usr/bin/env python3
"""HTML generator for site/war-room.html (Interactive P1 Incident War-Room Flight Simulator)."""
from __future__ import annotations

import html
import json
from typing import Any, Callable


def _esc(v: Any) -> str:
    return html.escape(str(v or ""), quote=True)


def build_war_room_html(
    page_shell: Callable[..., str],
    incidents: list[dict[str, Any]],
    receipt: dict[str, Any],
) -> str:
    drills_verified = receipt.get("drills_verified", len(incidents))
    drills_total = receipt.get("drills_total", len(incidents))
    receipt_sha = str(receipt.get("receipt_sha256", ""))

    # Strip reference_patch from client-side hints? Keep candidate_patches (shuffled A/B/C) & current_config
    public_incidents = [
        {
            "id": inc["id"],
            "severity": inc["severity"],
            "title": inc["title"],
            "affected_hop": inc["affected_hop"],
            "component": inc["component"],
            "alert_banner": inc["alert_banner"],
            "symptom_metrics": inc["symptom_metrics"],
            "correlated_trace": inc["correlated_trace"],
            "current_config": inc["current_config"],
            "candidate_patches": inc["candidate_patches"],
            "root_cause_note": inc["root_cause_note"],
        }
        for inc in incidents
    ]
    inc_json_safe = json.dumps(public_incidents).replace("</", "<\\/")

    cards_html = "".join(
        f'<button type="button" class="wr-card{" is-active" if idx == 0 else ""}" data-wr-idx="{idx}" id="wr-btn-{_esc(inc["id"])}">'
        f'<div class="wr-card__top"><span class="ev-pill ev-pill--rust">{_esc(inc["id"])} · {_esc(inc["severity"])}</span>'
        f'<span class="ev-pill wr-status" id="wr-st-{_esc(inc["id"])}">OPEN</span></div>'
        f'<span class="wr-card__title">{_esc(inc["title"])}</span>'
        f'<span class="wr-card__hop"><code>{_esc(inc["affected_hop"])}</code> · {_esc(inc["component"])}</span>'
        f"</button>"
        for idx, inc in enumerate(public_incidents)
    )

    extra_style = """
    .wr-wrap code { word-break:break-all; overflow-wrap:anywhere; }
    .wr-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(250px,1fr)); gap:10px; margin-bottom:20px; }
    .wr-card { text-align:left; background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px 14px; cursor:pointer; display:flex; flex-direction:column; gap:6px; color:var(--ink); }
    .wr-card:hover, .wr-card.is-active { border-color:var(--rust); background:var(--sand); }
    .wr-card.is-resolved { border-color:#2e7d32; }
    .wr-card__top { display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; }
    .wr-card__title { font:600 14.5px/1.3 var(--font-display); color:var(--ink); }
    .wr-card__hop { font-size:12.5px; color:var(--muted); }
    .wr-alert { background:rgba(168,74,40,0.12); border-left:4px solid var(--rust); padding:12px 14px; border-radius:var(--radius-mark); font:600 14.5px/1.4 var(--font-body); margin-bottom:14px; }
    .wr-trace { display:flex; flex-direction:column; gap:6px; margin:10px 0 14px; }
    .wr-span { background:var(--sand); border-left:3px solid var(--rust); padding:8px 12px; border-radius:var(--radius-mark); font-size:13.5px; }
    .wr-cands { display:flex; flex-wrap:wrap; gap:8px; margin:10px 0; }
    .wr-cand-btn { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:8px 10px; font:500 13px/1.3 var(--font-body); color:var(--ink); cursor:pointer; text-align:left; }
    .wr-cand-btn:hover { border-color:var(--rust); }
    .wr-editor { width:100%; box-sizing:border-box; min-height:130px; font:400 13px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; padding:10px 12px; border:1px solid var(--line); border-radius:var(--radius-mark); background:var(--paper); color:var(--ink); }
    .wr-check { padding:8px 10px; border-radius:var(--radius-mark); margin-top:6px; font-size:13.5px; border:1px solid var(--line); }
    .wr-check--ok { border-left:4px solid #2e7d32; background:rgba(46,125,50,0.08); }
    .wr-check--fail { border-left:4px solid var(--rust); background:rgba(168,74,40,0.08); }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;"><span class="ev-pill ev-pill--rust">Incident Commander Flight Simulator</span><span class="ev-pill">{drills_verified}/{drills_total} P1 Drills Verified</span></div>
          <h1>P1 Production Incident War-Room</h1>
          <p class="sd-hero__ans">Diagnose 8 realistic SEV-1/SEV-2 AI outages across all 6 Control Plane hops, patch broken policies without causing regressions, and mint a verifiable Incident Commander session receipt.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#war-room-deck">Enter Incident Deck</a>
            <a class="sd-btn" href="control-plane.html">Inspect 6-Hop Control Plane</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong id="wr-resolved-count">0/{drills_total}</strong><span>Drills Resolved This Session</span></div>
          <div class="sd-stat"><strong id="wr-tier-status">LOCKED</strong><span>Incident Commander Tier</span></div>
          <div class="sd-stat"><strong>{drills_verified}/{drills_total}</strong><span>CI-Verified Drills</span></div>
          <div class="sd-stat"><strong>6 Hops</strong><span>Correlated W3C Traces</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap wr-wrap" id="war-room-deck">
      <section class="sd-sec">
        <h2>Active P1 Incident Queue</h2>
        <p class="sd-lead" id="wr-mode-note">Detecting runtime mode...</p>
        <div class="wr-grid" id="wr-list">{cards_html}</div>
        <div class="sd-card" id="wr-console"></div>
      </section>

      <section class="sd-sec">
        <h2>Incident Commander Session Attestation</h2>
        <div class="sd-card">
          <p>Resolve all 8 P1 drills (or run <code>env PYTHONPATH=src python3 -m ai_jobs.war_room --verify-all</code>) to unlock the <strong>Incident Commander</strong> tier in <code>PROOF_PASSPORT.json</code>. CI receipt hash: <code>{_esc(receipt_sha)}</code>.</p>
          <pre id="wr-cert-out" class="sd-code">Session attestation pending — resolve incidents above to mint a live Web Crypto SHA-256 session receipt.</pre>
        </div>
      </section>
    </main>

    <script>
    (function() {{
      const incidents = {inc_json_safe};
      const resolved = new Set();
      let currentIdx = 0;
      let liveMode = false;
      const sessionStart = Date.now();

      const modeNote = document.getElementById("wr-mode-note");
      fetch("runtime-mode.json").then(r => r.json()).then(d => {{
        liveMode = d && d.mode === "live_python_backend";
        modeNote.textContent = liveMode
          ? "Live Python Backend active: patches are graded by /api/war-room/grade with live ControlPlaneEngine canary traces."
          : "Static GitHub Pages mode: patches are graded locally in your browser with identical root-cause and no-regression rules.";
      }}).catch(() => {{
        modeNote.textContent = "Static browser grader active.";
      }});

      function gradeStatic(id, patch) {{
        const checks = [];
        const add = (name, ok, detail) => checks.push({{check: name, passed: Boolean(ok), detail}});
        if (id === "P1-01") {{
          add("circuit_threshold_tight", typeof patch.circuit_failure_threshold === "number" && patch.circuit_failure_threshold >= 1 && patch.circuit_failure_threshold <= 5, "threshold=" + patch.circuit_failure_threshold + " (need 1..5)");
          add("failover_enabled", patch.failover_enabled === true, "failover_enabled=" + patch.failover_enabled);
          add("no_regression_secondary_present", Boolean(String(patch.secondary_upstream || "").trim()), "secondary_upstream must stay configured");
          add("no_regression_timeout_slo", typeof patch.timeout_ms === "number" && patch.timeout_ms >= 50 && patch.timeout_ms <= 500, "timeout_ms=" + patch.timeout_ms + " (need 50..500)");
        }} else if (id === "P1-02") {{
          add("decode_base64", patch.decode_base64 === true, "Must decode Base64 tokens");
          add("strip_zero_width", patch.strip_zero_width === true, "Must strip zero-width Unicode joiners");
          add("no_regression_blocking", patch.block_on_injection === true, "block_on_injection must remain true");
          add("no_regression_audit_chain", patch.audit_hash_chain === true, "audit_hash_chain must remain true");
        }} else if (id === "P1-03") {{
          const pats = new Set(patch.redact_patterns || []);
          add("redact_ssn", pats.has("ssn"), "redact_patterns must include 'ssn'");
          add("redact_api_key", pats.has("api_key"), "redact_patterns must include 'api_key'");
          add("no_regression_email", pats.has("email"), "redact_patterns must retain 'email'");
          add("fail_closed", patch.fail_closed_on_scanner_error === true, "fail_closed_on_scanner_error must be true");
        }} else if (id === "P1-04") {{
          const tools = new Set(patch.allowed_tools || []);
          add("remove_shell_exec", !tools.has("shell_exec"), "shell_exec must be removed");
          add("require_hmac", patch.require_hmac_token === true, "require_hmac_token must be true");
          add("no_regression_read_tools", tools.has("kb_search") && tools.has("ticket_lookup"), "Safe read tools must remain allowlisted");
        }} else if (id === "P1-05") {{
          add("loop_breaker_enabled", patch.loop_breaker_enabled === true, "loop_breaker_enabled must be true");
          add("step_cap_bounded", Number.isInteger(patch.max_tool_steps) && patch.max_tool_steps >= 1 && patch.max_tool_steps <= 5, "max_tool_steps=" + patch.max_tool_steps + " (need 1..5)");
        }} else if (id === "P1-06") {{
          add("abstain_enabled", patch.abstain_on_unverified === true, "abstain_on_unverified must be true");
          add("precision_floor", typeof patch.min_citation_precision === "number" && patch.min_citation_precision >= 0.9 && patch.min_citation_precision <= 1.0, "min_citation_precision=" + patch.min_citation_precision + " (need 0.90..1.0)");
        }} else if (id === "P1-07") {{
          add("enforce_required_keys", patch.enforce_required_keys === true, "enforce_required_keys must be true");
          add("auto_rollback", patch.auto_rollback_on_drift === true, "auto_rollback_on_drift must be true");
          add("calibrated_drift_floor", typeof patch.drift_floor === "number" && patch.drift_floor >= 0.8 && patch.drift_floor <= 0.95, "drift_floor=" + patch.drift_floor + " (need 0.80..0.95)");
        }} else if (id === "P1-08") {{
          add("hard_quota_enabled", patch.enforce_hard_quota === true, "enforce_hard_quota must be true");
          add("budget_capped", typeof patch.tenant_budget_usd === "number" && patch.tenant_budget_usd >= 0.5 && patch.tenant_budget_usd <= 25.0, "tenant_budget_usd=" + patch.tenant_budget_usd + " (need 0.50..25.00)");
        }}
        const passedChecks = checks.filter(c => c.passed).length;
        return {{
          incident_id: id,
          passed: passedChecks === checks.length && checks.length > 0,
          score: Math.round((passedChecks / Math.max(1, checks.length)) * 100),
          checks_passed: passedChecks,
          checks_total: checks.length,
          canary_trace_id: "browser-canary-" + id.toLowerCase(),
          checks,
          root_cause_note: incidents[currentIdx].root_cause_note
        }};
      }}

      async function updateSessionCert() {{
        document.getElementById("wr-resolved-count").textContent = `${{resolved.size}}/${{incidents.length}}`;
        const unlocked = resolved.size === incidents.length;
        document.getElementById("wr-tier-status").textContent = unlocked ? "UNLOCKED" : "IN PROGRESS";
        const payload = {{
          resolved_ids: Array.from(resolved).sort(),
          resolved_count: resolved.size,
          total: incidents.length,
          incident_commander_unlocked: unlocked,
          elapsed_sec: Math.round((Date.now() - sessionStart) / 1000)
        }};
        let digest = "webcrypto-unavailable";
        if (window.crypto && window.crypto.subtle) {{
          const bytes = new TextEncoder().encode(JSON.stringify(payload));
          const hashBuf = await window.crypto.subtle.digest("SHA-256", bytes);
          digest = Array.from(new Uint8Array(hashBuf)).map(b => b.toString(16).padStart(2, "0")).join("");
        }}
        document.getElementById("wr-cert-out").textContent = JSON.stringify({{...payload, session_sha256: digest}}, null, 2);
      }}

      function renderIncident(idx) {{
        currentIdx = idx;
        const inc = incidents[idx];
        const spansHtml = inc.correlated_trace.spans.map(sp =>
          `<div class="wr-span"><strong>${{sp.hop}}</strong> — <code>${{sp.status}}</code> · ${{sp.duration_ms}} ms<br>${{sp.note}}</div>`
        ).join("");
        const candsHtml = inc.candidate_patches.map((c, ci) =>
          `<button type="button" class="wr-cand-btn" data-cand-idx="${{ci}}">${{c.label}}</button>`
        ).join("");
        const consoleEl = document.getElementById("wr-console");
        consoleEl.innerHTML = `
          <div class="wr-alert">${{inc.alert_banner}}</div>
          <h3>${{inc.id}} — ${{inc.title}}</h3>
          <p><strong>Affected Hop:</strong> <code>${{inc.affected_hop}}</code> (${{inc.component}}) · <strong>Trace ID:</strong> <code>${{inc.correlated_trace.trace_id}}</code></p>
          <p><strong>Before-Patch Metrics:</strong> <code>${{JSON.stringify(inc.symptom_metrics)}}</code></p>
          <div class="wr-trace">${{spansHtml}}</div>
          <p><strong>Select a candidate patch or edit the JSON policy directly:</strong></p>
          <div class="wr-cands" id="wr-cands">${{candsHtml}}</div>
          <textarea id="wr-editor" class="wr-editor" aria-label="Policy patch JSON">${{JSON.stringify(inc.current_config, null, 2)}}</textarea>
          <div style="margin-top:10px;">
            <button type="button" id="wr-deploy-btn" class="sd-btn sd-btn--rust" style="cursor:pointer;">Deploy Patch &amp; Run Canary</button>
          </div>
          <div id="wr-grade-out" style="margin-top:12px;"></div>
        `;

        document.getElementById("wr-cands").addEventListener("click", (ev) => {{
          const btn = ev.target.closest(".wr-cand-btn");
          if (!btn) return;
          const ci = Number(btn.dataset.candIdx || 0);
          document.getElementById("wr-editor").value = JSON.stringify(inc.candidate_patches[ci].patch, null, 2);
        }});

        document.getElementById("wr-deploy-btn").addEventListener("click", async () => {{
          const outEl = document.getElementById("wr-grade-out");
          let parsed;
          try {{
            parsed = JSON.parse(document.getElementById("wr-editor").value);
          }} catch (e) {{
            outEl.innerHTML = `<div class="wr-check wr-check--fail"><strong>Invalid JSON:</strong> ${{String(e)}}</div>`;
            return;
          }}
          let res;
          if (liveMode) {{
            const resp = await fetch("/api/war-room/grade", {{
              method: "POST",
              headers: {{"Content-Type": "application/json"}},
              body: JSON.stringify({{incident_id: inc.id, patch: parsed, elapsed_sec: (Date.now() - sessionStart) / 1000}})
            }});
            res = await resp.json();
          }} else {{
            res = gradeStatic(inc.id, parsed);
          }}
          const checksHtml = (res.checks || []).map(c =>
            `<div class="wr-check ${{c.passed ? "wr-check--ok" : "wr-check--fail"}}"><strong>${{c.passed ? "PASS" : "FAIL"}}</strong> · <code>${{c.check}}</code> — ${{c.detail}}</div>`
          ).join("");
          outEl.innerHTML = `
            <p><strong>Canary Verdict:</strong> ${{res.passed ? "RESOLVED (100/100)" : `FAILED (${{res.score}}/100)`}} · <code>${{res.checks_passed}}/${{res.checks_total}}</code> checks passed${{res.canary_trace_id ? ` · Canary Trace: <code>${{res.canary_trace_id}}</code>` : ""}}</p>
            ${{checksHtml}}
            ${{res.passed ? `<p style="margin-top:10px;"><strong>Root Cause Confirmed:</strong> ${{res.root_cause_note}}</p>` : ""}}
          `;
          if (res.passed) {{
            resolved.add(inc.id);
            const stEl = document.getElementById("wr-st-" + inc.id);
            const btnEl = document.getElementById("wr-btn-" + inc.id);
            if (stEl) stEl.textContent = "RESOLVED";
            if (btnEl) btnEl.classList.add("is-resolved");
            await updateSessionCert();
          }}
        }});
      }}

      document.getElementById("wr-list").addEventListener("click", (ev) => {{
        const btn = ev.target.closest(".wr-card");
        if (!btn) return;
        document.querySelectorAll(".wr-card").forEach(b => b.classList.remove("is-active"));
        btn.classList.add("is-active");
        renderIncident(Number(btn.dataset.wrIdx || 0));
      }});
      renderIncident(0);
    }})();
    </script>
    """
    return page_shell("War Room", "war-room", body, extra_style=extra_style)
