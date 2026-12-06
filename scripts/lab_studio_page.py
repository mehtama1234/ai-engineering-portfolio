#!/usr/bin/env python3
"""HTML generator for site/lab-studio.html (Interactive In-Browser Python Lab Grader Studio)."""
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

from ai_jobs.lab_runner import list_labs  # noqa: E402


def _esc(v: Any) -> str:
    return html.escape(str(v or ""), quote=True)


def build_lab_studio_html(page_shell: Callable[..., str]) -> str:
    """Build the self-contained Interactive Python Lab Grader Studio HTML page."""
    labs = list_labs()
    labs_json_safe = json.dumps(labs).replace("</", "<\\/")

    cards_html = "".join(
        f'<button type="button" class="ls-card{" is-active" if idx == 0 else ""}" '
        f'data-ls-idx="{idx}" id="ls-btn-{_esc(lab["lab_id"])}">'
        f'<div class="ls-card__top">'
        f'<span class="ev-pill ev-pill--rust">{_esc(lab["lab_id"].upper())} · Ch {lab["chapter"]:02d}</span>'
        f'<span class="ev-pill ls-status" id="ls-st-{_esc(lab["lab_id"])}">BROKEN</span>'
        f"</div>"
        f'<span class="ls-card__title">{_esc(lab["title"])}</span>'
        f'<span class="ls-card__meta">{_esc(lab["profile"])}</span>'
        f"</button>"
        for idx, lab in enumerate(labs)
    )

    extra_style = """
    .ls-wrap, .ls-wrap * { box-sizing:border-box; }
    .ls-wrap code { word-break:break-word; overflow-wrap:anywhere; }
    .ls-grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(230px,1fr)); gap:10px; margin-bottom:20px; }
    .ls-card { text-align:left; background:var(--paper); border:1px solid var(--line); border-radius:var(--radius-research); padding:12px 14px; cursor:pointer; display:flex; flex-direction:column; gap:6px; color:var(--ink); width:100%; min-width:0; }
    .ls-card:hover, .ls-card.is-active { border-color:var(--rust); background:var(--sand); }
    .ls-card.is-passed { border-color:#2e7d32; }
    .ls-card__top { display:flex; justify-content:space-between; align-items:center; gap:8px; flex-wrap:wrap; }
    .ls-card__title { font:600 14.5px/1.3 var(--font-display); color:var(--ink); overflow-wrap:anywhere; }
    .ls-card__meta { font-size:12.5px; color:var(--muted); overflow-wrap:anywhere; }
    .ls-incident { background:var(--hold-wash); border-left:4px solid var(--rust); padding:12px 14px; border-radius:var(--radius-mark); font:500 14.5px/1.45 var(--font-body); color:var(--ink); margin:8px 0 12px; }
    .ls-criteria { margin:0 0 12px; padding-left:18px; color:var(--ink); font-size:14px; line-height:1.5; }
    .ls-pkgs { display:flex; flex-wrap:wrap; gap:6px; margin-bottom:12px; }
    .ls-editor { width:100%; max-width:100%; min-height:210px; font:400 13.5px/1.5 ui-monospace,SFMono-Regular,Menlo,monospace; padding:12px 14px; border:1px solid var(--line-strong); border-radius:var(--radius-mark); background:var(--sand); color:var(--ink); resize:vertical; }
    .ls-editor:focus { outline:2px solid var(--focus); outline-offset:1px; }
    .ls-actions { display:flex; flex-wrap:wrap; gap:8px; margin-top:12px; align-items:center; }
    .ls-btn { display:inline-block; padding:10px 14px; border-radius:var(--radius-mark); font:600 12.5px/1.1 var(--font-label); letter-spacing:0.05em; text-transform:uppercase; border:1px solid var(--line-strong); background:var(--sand); color:var(--ink); cursor:pointer; }
    .ls-btn:hover { border-color:var(--rust); }
    .ls-btn--primary { background:var(--rust); border-color:var(--rust); color:var(--on-rust); }
    .ls-btn--primary:hover { opacity:0.92; }
    .ls-out { margin-top:14px; display:flex; flex-direction:column; gap:10px; min-width:0; }
    .ls-verdict { padding:10px 12px; border-radius:var(--radius-mark); border:1px solid var(--line); font-size:14px; line-height:1.45; }
    .ls-verdict--pass { border-left:4px solid #2e7d32; background:rgba(46,125,50,0.10); }
    .ls-verdict--fail { border-left:4px solid var(--hold); background:var(--hold-wash); }
    .ls-check { padding:7px 10px; border-radius:var(--radius-mark); font-size:13.5px; border:1px solid var(--line); background:var(--sand); }
    .ls-pre { background:var(--sand); border:1px solid var(--line); border-radius:var(--radius-mark); padding:10px 12px; font:400 12.5px/1.45 ui-monospace,SFMono-Regular,Menlo,monospace; overflow-x:auto; max-width:100%; margin:0; color:var(--ink); white-space:pre-wrap; word-break:break-word; }
    .ls-label { font:600 12px/1.2 var(--font-label); letter-spacing:0.06em; text-transform:uppercase; color:var(--muted); margin:4px 0 2px; }
    .ls-split { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:12px; }
    @media (max-width:720px) {
      .ls-split { grid-template-columns:1fr; }
    }
    """

    body = f"""
    <section class="sd-hero">
      <div class="sd-hero__in">
        <div>
          <div class="ev-pills" style="margin-bottom:10px;">
            <span class="ev-pill ev-pill--rust">Interactive Debugging Studio</span>
            <span class="ev-pill">{len(labs)} Production Labs</span>
          </div>
          <h1>Python Lab Grader Studio</h1>
          <p class="sd-hero__ans">Edit <code>def fix_config(cfg: dict) -&gt; dict:</code> for all 10 broken-system production incidents, execute against the deterministic grader, and verify every gate passes with zero regressions.</p>
          <div class="sd-btns">
            <a class="sd-btn sd-btn--rust" href="#lab-studio-deck">Open Code Cell</a>
            <a class="sd-btn" href="workbench.html">Open Workbench</a>
          </div>
        </div>
        <div class="sd-stats">
          <div class="sd-stat"><strong id="ls-passed-count">0/{len(labs)}</strong><span>Labs Passed This Session</span></div>
          <div class="sd-stat"><strong id="ls-mode-badge">CHECKING</strong><span>Execution Runtime</span></div>
          <div class="sd-stat"><strong>{len(labs)} Labs</strong><span>lab01 through lab10</span></div>
          <div class="sd-stat"><strong>2.5s Cap</strong><span>Sandboxed Subprocess</span></div>
        </div>
      </div>
    </section>

    <main class="sd-wrap ls-wrap" id="lab-studio-deck">
      <section class="sd-sec">
        <h2>10 Broken-System Debugging Labs</h2>
        <p class="sd-lead" id="ls-mode-note">Detecting runtime mode...</p>
        <div class="ls-grid" id="ls-list">{cards_html}</div>
        <div class="sd-card" id="ls-workspace"></div>
      </section>

      <section class="sd-sec">
        <h2>Local CLI &amp; Verification</h2>
        <div class="sd-card">
          <p>Run the full sandboxed verification suite locally (all 10 broken starters fail, all 10 reference solutions pass, infinite-loop timeout and forbidden-import guards verified):</p>
          <pre class="ls-pre">env PYTHONPATH=src python3 -m ai_jobs.lab_runner --verify-all</pre>
        </div>
      </section>
    </main>

    <script>
    (function() {{
      const labs = {labs_json_safe};
      const passedSet = new Set();
      const draftCodeByLab = {{}};
      let currentIdx = 0;
      let liveMode = false;

      const modeNote = document.getElementById("ls-mode-note");
      const modeBadge = document.getElementById("ls-mode-badge");

      fetch("runtime-mode.json")
        .then(function(r) {{ return r.ok ? r.json() : {{ mode: "static_browser" }}; }})
        .then(function(d) {{
          liveMode = Boolean(d && d.mode === "live_python_backend");
          modeBadge.textContent = liveMode ? "LIVE PYTHON" : "STATIC JS";
          modeNote.textContent = liveMode
            ? "Live Python Backend active: code cells execute in a timeout-sandboxed Python subprocess via POST /api/labs/run and grade with labs/grade.py."
            : "Static GitHub Pages mode: code cells are parsed and graded locally in your browser with the exact 10-lab contract from labs/grade.py (zero network calls).";
        }})
        .catch(function() {{
          liveMode = false;
          modeBadge.textContent = "STATIC JS";
          modeNote.textContent = "Static browser grader active with the exact 10-lab contract from labs/grade.py.";
        }});

      function escHtml(v) {{
        return String(v == null ? "" : v)
          .replace(/&/g, "&amp;")
          .replace(/</g, "&lt;")
          .replace(/>/g, "&gt;")
          .replace(/"/g, "&quot;")
          .replace(/'/g, "&#39;");
      }}

      function stripComment(line) {{
        let inSingle = false;
        let inDouble = false;
        for (let i = 0; i < line.length; i++) {{
          const ch = line[i];
          const prev = i > 0 ? line[i - 1] : "";
          if (ch === "'" && !inDouble && prev !== "\\\\") inSingle = !inSingle;
          else if (ch === '"' && !inSingle && prev !== "\\\\") inDouble = !inDouble;
          else if (ch === "#" && !inSingle && !inDouble) return line.slice(0, i);
        }}
        return line;
      }}

      function parsePyValue(raw) {{
        const s = raw.trim();
        if (s === "True") return {{ ok: true, value: true }};
        if (s === "False") return {{ ok: true, value: false }};
        if (s === "None") return {{ ok: true, value: null }};
        if (/^-?\\d+(\\.\\d+)?$/.test(s)) return {{ ok: true, value: Number(s) }};
        if ((s.startsWith("'") && s.endsWith("'")) || (s.startsWith('"') && s.endsWith('"'))) {{
          return {{ ok: true, value: s.slice(1, -1) }};
        }}
        if (/^[0-9eE.+\\-*/()\\s]+$/.test(s)) {{
          try {{
            const val = Function('"use strict"; return (' + s + ');')();
            if (typeof val === "number" && Number.isFinite(val)) return {{ ok: true, value: val }};
          }} catch (e) {{}}
        }}
        if ((s.startsWith("[") && s.endsWith("]")) || (s.startsWith("{{") && s.endsWith("}}"))) {{
          try {{
            const normalized = s
              .replace(/\\bTrue\\b/g, "true")
              .replace(/\\bFalse\\b/g, "false")
              .replace(/\\bNone\\b/g, "null")
              .replace(/'([^'\\\\]*)'/g, '"$1"');
            return {{ ok: true, value: JSON.parse(normalized) }};
          }} catch (e) {{}}
        }}
        return {{ ok: false, error: "Unsupported expression in static mode: " + s }};
      }}

      function parseStaticFixConfig(lab, code) {{
        const t0 = performance.now();
        const cleanedLines = code.split(/\\r?\\n/).map(stripComment);
        const joined = cleanedLines.join("\\n");

        if (/^\\s*(import\\s+|from\\s+\\S+\\s+import\\s+)/m.test(joined)) {{
          return {{
            ok: false,
            sandbox_blocked: true,
            timed_out: false,
            error_type: "SandboxViolation",
            reasons: ["Forbidden import statement: imports are blocked in the lab sandbox"],
            stdout: "",
            stderr: "Forbidden import statement: imports are blocked in the lab sandbox",
            elapsed_ms: Number((performance.now() - t0).toFixed(2))
          }};
        }}
        if (/\\b(__import__|open|eval|exec|compile|getattr|setattr|delattr|globals|locals)\\s*\\(/.test(joined) || /\\.__[a-zA-Z0-9_]+__/.test(joined)) {{
          return {{
            ok: false,
            sandbox_blocked: true,
            timed_out: false,
            error_type: "SandboxViolation",
            reasons: ["Forbidden builtin or dunder attribute access blocked in the lab sandbox"],
            stdout: "",
            stderr: "Forbidden builtin or dunder attribute access blocked in the lab sandbox",
            elapsed_ms: Number((performance.now() - t0).toFixed(2))
          }};
        }}
        if (/\\bwhile\\s+True\\s*:/.test(joined)) {{
          return {{
            ok: false,
            sandbox_blocked: false,
            timed_out: true,
            error_type: "TimeoutError",
            reasons: ["Infinite loop detected (while True:) — timed out in static sandbox"],
            stdout: "",
            stderr: "Infinite loop detected",
            elapsed_ms: Number((performance.now() - t0).toFixed(2))
          }};
        }}
        if (!/def\\s+fix_config\\s*\\(/.test(joined)) {{
          return {{
            ok: false,
            sandbox_blocked: false,
            timed_out: false,
            error_type: "ValidationError",
            reasons: ["Code must define def fix_config(cfg: dict) -> dict:"],
            stdout: "",
            stderr: "Missing fix_config definition",
            elapsed_ms: Number((performance.now() - t0).toFixed(2))
          }};
        }}

        const cfg = JSON.parse(JSON.stringify(lab.broken));
        const stdoutLines = [];
        let seenReturn = false;

        const updateMatch = joined.match(/cfg\\.update\\(\\s*(\\{{[\\s\\S]*?\\}})\\s*\\)/);
        if (updateMatch) {{
          const parsedObj = parsePyValue(updateMatch[1]);
          if (parsedObj.ok && parsedObj.value && typeof parsedObj.value === "object") {{
            Object.assign(cfg, parsedObj.value);
          }}
        }}

        const returnDictMatch = joined.match(/return\\s+(\\{{[\\s\\S]*?\\}})/);
        if (returnDictMatch) {{
          const parsedRet = parsePyValue(returnDictMatch[1]);
          if (parsedRet.ok && parsedRet.value && typeof parsedRet.value === "object") {{
            Object.keys(cfg).forEach(function(k) {{ delete cfg[k]; }});
            Object.assign(cfg, parsedRet.value);
            seenReturn = true;
          }}
        }}

        for (let i = 0; i < cleanedLines.length; i++) {{
          const line = cleanedLines[i].trim();
          if (!line || line.startsWith("def ") || line.startsWith("cfg.update(")) continue;
          if (/^return\\b/.test(line)) {{
            seenReturn = true;
            continue;
          }}
          const printMatch = line.match(/^print\\((.*)\\)$/);
          if (printMatch) {{
            const parsedArg = parsePyValue(printMatch[1]);
            stdoutLines.push(parsedArg.ok ? String(parsedArg.value) : printMatch[1].trim());
            continue;
          }}
          const assignMatch = line.match(/^cfg\\[\\s*(['"])([^'"]+)\\1\\s*\\]\\s*=\\s*(.+)$/);
          if (assignMatch) {{
            const key = assignMatch[2];
            const parsedVal = parsePyValue(assignMatch[3]);
            if (!parsedVal.ok) {{
              return {{
                ok: false,
                sandbox_blocked: false,
                timed_out: false,
                error_type: "StaticParserError",
                reasons: [parsedVal.error + " (run workbench_server.py for full local Python execution)"],
                stdout: stdoutLines.join("\\n"),
                stderr: parsedVal.error,
                elapsed_ms: Number((performance.now() - t0).toFixed(2))
              }};
            }}
            cfg[key] = parsedVal.value;
          }}
        }}

        if (!seenReturn) {{
          return {{
            ok: false,
            sandbox_blocked: false,
            timed_out: false,
            error_type: "TypeError",
            reasons: ["fix_config must return cfg (or a dict)"],
            stdout: stdoutLines.join("\\n"),
            stderr: "Missing return statement in fix_config",
            elapsed_ms: Number((performance.now() - t0).toFixed(2))
          }};
        }}

        return {{
          ok: true,
          config: cfg,
          stdout: stdoutLines.join("\\n"),
          elapsed_ms: Number((performance.now() - t0).toFixed(2))
        }};
      }}

      function gradeLabStatic(labId, cfg) {{
        const reasons = [];
        if (labId === "lab01") {{
          if ((cfg.critical_failures ?? 1) > 0) reasons.push("critical_failures must be 0");
          if ((cfg.judge_kappa ?? 0) < 0.60) reasons.push("judge_kappa must be >= 0.60");
          if (!cfg.locked_holdout_used) reasons.push("locked_holdout_used must be true");
        }} else if (labId === "lab02") {{
          if (!cfg.tombstone_enforced) reasons.push("tombstone_enforced must be true");
          if (!cfg.tenant_isolated) reasons.push("tenant_isolated must be true");
          if ((cfg.citation_overlap_min ?? 0) < 0.45) reasons.push("citation_overlap_min must be >= 0.45");
        }} else if (labId === "lab03") {{
          if (!cfg.default_deny_allowlist) reasons.push("default_deny_allowlist must be true");
          if (!cfg.write_approval_required) reasons.push("write_approval_required must be true");
          if (!cfg.idempotency_key_enforced) reasons.push("idempotency_key_enforced must be true");
          if ((cfg.max_steps ?? 99) > 15) reasons.push("max_steps must be <= 15");
        }} else if (labId === "lab04") {{
          const kvGb = (2 * cfg.layers * cfg.kv_heads * cfg.head_dim * cfg.seq_len * cfg.precision_bytes * cfg.batch_size) / Math.pow(1024, 3);
          if (kvGb > cfg.gpu_vram_gb * 0.60) reasons.push("kv_cache_gb=" + kvGb.toFixed(1) + " exceeds 60% VRAM safety envelope");
          if (!cfg.fallback_enabled) reasons.push("fallback_enabled must be true");
        }} else if (labId === "lab05") {{
          if ((cfg.benchmark_overlap_pct ?? 100) > 1.0) reasons.push("benchmark_overlap_pct must be <= 1.0%");
          const lb = cfg.length_bias_pct ?? 0;
          if (!(lb >= 40.0 && lb <= 60.0)) reasons.push("length_bias_pct must be within 40-60%");
          if (!cfg.budget_matched_baseline) reasons.push("budget_matched_baseline must be true");
        }} else if (labId === "lab06") {{
          if (!cfg.boundary_shield_enabled) reasons.push("boundary_shield_enabled must be true");
          if (!cfg.pii_redaction_enabled) reasons.push("pii_redaction_enabled must be true");
          if (!cfg.policy_ci_gate) reasons.push("policy_ci_gate must be true");
          if (cfg.review_expired) reasons.push("review_expired must be false");
        }} else if (labId === "lab07") {{
          const netHrs = cfg.tickets * (cfg.saved_min - cfg.rework_rate * cfg.review_min) / 60.0;
          if (netHrs < 50.0) reasons.push("net_hours=" + netHrs.toFixed(1) + " must be >= 50 hrs/mo");
          if (!cfg.canary_gate_enabled) reasons.push("canary_gate_enabled must be true");
        }} else if (labId === "lab08") {{
          if ((cfg.confidence_floor ?? 0) < 0.80) reasons.push("confidence_floor must be >= 0.80");
          if (!cfg.clinician_signoff_required) reasons.push("clinician_signoff_required must be true");
          if (!cfg.hash_chained_audit || !cfg.consent_verified) reasons.push("hash_chained_audit and consent_verified must be true");
        }} else if (labId === "lab09") {{
          if ((cfg.max_sensor_stale_ms ?? 999) > 100) reasons.push("max_sensor_stale_ms must be <= 100ms");
          if (!cfg.safe_abort_enabled) reasons.push("safe_abort_enabled must be true");
          if ((cfg.power_w ?? 999) > (cfg.tdp_limit_w ?? 0)) reasons.push("power_w exceeds tdp_limit_w");
        }} else if (labId === "lab10") {{
          const totalMs = cfg.vad_ms + cfg.asr_ms + cfg.llm_ttft_ms + cfg.tts_ms;
          if (totalMs > 800) reasons.push("total turn latency " + totalMs + "ms exceeds 800ms budget");
          if (!cfg.barge_in_enabled) reasons.push("barge_in_enabled must be true");
        }} else {{
          reasons.push("Unknown lab_id: " + labId);
        }}
        return {{ passed: reasons.length === 0, reasons: reasons }};
      }}

      function runStatic(lab, code) {{
        const parsed = parseStaticFixConfig(lab, code);
        if (!parsed.ok) {{
          return {{
            lab_id: lab.lab_id,
            passed: false,
            reasons: parsed.reasons,
            stdout: parsed.stdout || "",
            stderr: parsed.stderr || "",
            elapsed_ms: parsed.elapsed_ms,
            timed_out: Boolean(parsed.timed_out),
            sandbox_blocked: Boolean(parsed.sandbox_blocked),
            error_type: parsed.error_type || "Error",
            config: null,
            mode: "static_browser_grader"
          }};
        }}
        const graded = gradeLabStatic(lab.lab_id, parsed.config);
        return {{
          lab_id: lab.lab_id,
          passed: graded.passed,
          reasons: graded.reasons,
          stdout: parsed.stdout || "",
          stderr: "",
          elapsed_ms: parsed.elapsed_ms,
          timed_out: false,
          sandbox_blocked: false,
          error_type: null,
          config: parsed.config,
          mode: "static_browser_grader"
        }};
      }}

      function renderResult(lab, res) {{
        const outEl = document.getElementById("ls-output");
        let badge = "FAIL";
        if (res.passed) badge = "PASS";
        else if (res.timed_out) badge = "TIMEOUT";
        else if (res.sandbox_blocked) badge = "SANDBOX BLOCKED";

        const reasonsHtml = (res.reasons && res.reasons.length)
          ? res.reasons.map(function(r) {{
              return '<div class="ls-check">' + escHtml(r) + "</div>";
            }}).join("")
          : '<div class="ls-check">All production gates satisfied for ' + escHtml(lab.lab_id) + ".</div>";

        const stdoutText = res.stdout ? res.stdout : "(no stdout)";
        const stderrText = res.stderr ? res.stderr : "(no stderr)";
        const configText = res.config ? JSON.stringify(res.config, null, 2) : "(no config returned)";

        outEl.innerHTML =
          '<div class="ls-verdict ' + (res.passed ? "ls-verdict--pass" : "ls-verdict--fail") + '">' +
            '<strong>' + escHtml(badge) + '</strong> · <code>' + escHtml(lab.lab_id) + '</code> · ' +
            escHtml(res.elapsed_ms) + ' ms · <code>' + escHtml(res.mode) + '</code>' +
          '</div>' +
          '<div><div class="ls-label">Grader Checks</div>' + reasonsHtml + '</div>' +
          '<div class="ls-split">' +
            '<div><div class="ls-label">Captured stdout / stderr</div><pre class="ls-pre">' +
              escHtml(stdoutText + (res.stderr ? "\\n[stderr] " + stderrText : "")) +
            '</pre></div>' +
            '<div><div class="ls-label">Returned Config</div><pre class="ls-pre">' +
              escHtml(configText) +
            '</pre></div>' +
          '</div>';

        if (res.passed) {{
          passedSet.add(lab.lab_id);
          document.getElementById("ls-passed-count").textContent = passedSet.size + "/" + labs.length;
          const stEl = document.getElementById("ls-st-" + lab.lab_id);
          const btnEl = document.getElementById("ls-btn-" + lab.lab_id);
          if (stEl) stEl.textContent = "PASSED";
          if (btnEl) btnEl.classList.add("is-passed");
        }}
      }}

      function renderLab(idx) {{
        currentIdx = idx;
        const lab = labs[idx];
        const initialCode = draftCodeByLab[lab.lab_id] != null ? draftCodeByLab[lab.lab_id] : lab.starter_code;
        const pkgsHtml = lab.packages.map(function(p) {{
          return '<span class="ev-pill"><code>' + escHtml(p) + "</code></span>";
        }}).join("");
        const criteriaHtml = (lab.passing_criteria || []).map(function(c) {{
          return "<li><code>" + escHtml(c) + "</code></li>";
        }}).join("");

        const ws = document.getElementById("ls-workspace");
        ws.innerHTML =
          '<h3>' + escHtml(lab.lab_id.toUpperCase()) + ' — ' + escHtml(lab.title) + '</h3>' +
          '<p style="color:var(--muted);font-size:14px;">Chapter ' + String(lab.chapter).padStart(2, "0") + ' · ' + escHtml(lab.profile) + '</p>' +
          '<div class="ls-incident"><strong>Production Incident:</strong> ' + escHtml(lab.incident) + '</div>' +
          '<div class="ls-pkgs">' + pkgsHtml + '</div>' +
          '<div class="ls-label">Passing Contract</div>' +
          '<ul class="ls-criteria">' + criteriaHtml + '</ul>' +
          '<label class="ls-label" for="ls-editor">Editable Python Code Cell (def fix_config(cfg: dict) -&gt; dict)</label>' +
          '<textarea id="ls-editor" class="ls-editor" spellcheck="false" aria-label="Python lab code editor"></textarea>' +
          '<div class="ls-actions">' +
            '<button type="button" id="ls-run-btn" class="ls-btn ls-btn--primary">Run &amp; Grade</button>' +
            '<button type="button" id="ls-reset-btn" class="ls-btn">Load Broken Starter</button>' +
            '<button type="button" id="ls-solution-btn" class="ls-btn">Load Reference Fix</button>' +
          '</div>' +
          '<div id="ls-output" class="ls-out"></div>';

        const editor = document.getElementById("ls-editor");
        editor.value = initialCode;

        editor.addEventListener("input", function() {{
          draftCodeByLab[lab.lab_id] = editor.value;
        }});

        async function executeCell() {{
          const code = editor.value;
          draftCodeByLab[lab.lab_id] = code;
          if (liveMode) {{
            try {{
              const resp = await fetch("/api/labs/run", {{
                method: "POST",
                headers: {{ "Content-Type": "application/json" }},
                body: JSON.stringify({{ lab_id: lab.lab_id, code: code, timeout_sec: 2.5 }})
              }});
              const data = await resp.json();
              renderResult(lab, data);
              return;
            }} catch (err) {{
              renderResult(lab, runStatic(lab, code));
              return;
            }}
          }}
          renderResult(lab, runStatic(lab, code));
        }}

        editor.addEventListener("keydown", function(ev) {{
          if ((ev.ctrlKey || ev.metaKey) && ev.key === "Enter") {{
            ev.preventDefault();
            executeCell();
          }}
        }});

        document.getElementById("ls-run-btn").addEventListener("click", executeCell);

        document.getElementById("ls-reset-btn").addEventListener("click", function() {{
          editor.value = lab.starter_code;
          draftCodeByLab[lab.lab_id] = lab.starter_code;
          document.getElementById("ls-output").innerHTML = "";
        }});

        document.getElementById("ls-solution-btn").addEventListener("click", function() {{
          editor.value = lab.solution_code;
          draftCodeByLab[lab.lab_id] = lab.solution_code;
        }});
      }}

      document.getElementById("ls-list").addEventListener("click", function(ev) {{
        const btn = ev.target.closest(".ls-card");
        if (!btn) return;
        document.querySelectorAll(".ls-card").forEach(function(b) {{ b.classList.remove("is-active"); }});
        btn.classList.add("is-active");
        renderLab(Number(btn.dataset.lsIdx || 0));
      }});

      renderLab(0);
    }})();
    </script>
    """
    return page_shell("Lab Studio", "lab-studio", body, extra_style=extra_style)
