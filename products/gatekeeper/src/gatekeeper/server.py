"""Stdlib ThreadingHTTPServer and interactive light/dark UI for Gatekeeper."""

from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

from gatekeeper._bootstrap import WRAPPED_PACKAGES
from gatekeeper.engine import GatekeeperEngine

_MAX_BODY_BYTES = 1_048_576  # 1 MiB safety limit

INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Gatekeeper — CI/CD LLM Eval &amp; Trace Diff Studio</title>
<style>
:root {
  color-scheme: light;
  --page: #f3ede2;
  --paper: #fbf7f0;
  --sand: #ece4d5;
  --line: #d9cdba;
  --line-strong: #8f7d69;
  --ink: #2b2622;
  --muted: #5a5047;
  --rust: #9a4a22;
  --rust-dark: #6e3214;
  --espresso: #3a2e26;
  --on-espresso: #f3ede2;
  --on-rust: #fbf6ee;
  --peach-soft: #f5e6d3;
  --hold: #8b2e1f;
  --hold-wash: #f4e1d8;
  --focus: #2b2622;
  --link: #9a4a22;
  --font-display: Georgia, "Times New Roman", serif;
  --font-body: Georgia, "Times New Roman", serif;
  --font-label: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    color-scheme: dark;
    --page: #3b2f28;
    --paper: #46382f;
    --sand: #30261f;
    --line: #5a4a3e;
    --line-strong: #7a6858;
    --ink: #f3ece1;
    --muted: #dccfbe;
    --rust: #e3b98f;
    --rust-dark: #f0c9a0;
    --espresso: #30261f;
    --on-espresso: #f3ede2;
    --on-rust: #2b2622;
    --peach-soft: #46352a;
    --hold: #f2a08d;
    --hold-wash: #4a2a22;
    --focus: #f3ece1;
    --link: #e3b98f;
  }
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --page: #3b2f28;
  --paper: #46382f;
  --sand: #30261f;
  --line: #5a4a3e;
  --line-strong: #7a6858;
  --ink: #f3ece1;
  --muted: #dccfbe;
  --rust: #e3b98f;
  --rust-dark: #f0c9a0;
  --espresso: #30261f;
  --on-espresso: #f3ede2;
  --on-rust: #2b2622;
  --peach-soft: #46352a;
  --hold: #f2a08d;
  --hold-wash: #4a2a22;
  --focus: #f3ece1;
  --link: #e3b98f;
}
*, *::before, *::after { box-sizing: border-box; }
html, body {
  margin: 0;
  padding: 0;
  background: var(--page);
  color: var(--ink);
  font-family: var(--font-body);
  line-height: 1.5;
  overflow-x: hidden;
}
.topbar {
  background: var(--espresso);
  color: var(--on-espresso);
  border-bottom: 2px solid var(--line-strong);
  padding: 16px 20px;
}
.topbar-inner {
  max-width: 1160px;
  margin: 0 auto;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.brand h1 {
  margin: 0;
  font-family: var(--font-display);
  font-size: 1.35rem;
  letter-spacing: 0.01em;
}
.brand p {
  margin: 2px 0 0;
  font-family: var(--font-label);
  font-size: 0.84rem;
  color: var(--on-espresso);
  opacity: 0.88;
}
.theme-btn {
  background: var(--paper);
  color: var(--ink);
  border: 1.5px solid var(--line-strong);
  border-radius: 6px;
  padding: 8px 14px;
  min-height: 40px;
  font-family: var(--font-label);
  font-size: 0.84rem;
  font-weight: 600;
  cursor: pointer;
}
.wrap {
  max-width: 1160px;
  margin: 0 auto;
  padding: 20px 16px 40px;
}
.pill-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 18px;
}
.pill {
  font-family: var(--font-label);
  font-size: 0.78rem;
  font-weight: 600;
  padding: 4px 10px;
  border-radius: 999px;
  background: var(--peach-soft);
  color: var(--ink);
  border: 1px solid var(--line-strong);
}
.layout {
  display: grid;
  grid-template-columns: minmax(0, 360px) minmax(0, 1fr);
  gap: 20px;
  align-items: start;
}
@media (max-width: 860px) {
  .layout {
    grid-template-columns: minmax(0, 1fr);
  }
}
.card {
  background: var(--paper);
  border: 1px solid var(--line);
  border-radius: 6px;
  padding: 16px;
  min-width: 0;
}
.card h2, .card h3 {
  margin: 0 0 12px;
  font-family: var(--font-display);
  font-size: 1.08rem;
}
.field {
  margin-bottom: 12px;
}
.field label {
  display: block;
  font-family: var(--font-label);
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--muted);
  margin-bottom: 4px;
}
select, input[type="number"], textarea {
  width: 100%;
  background: var(--sand);
  color: var(--ink);
  border: 1px solid var(--line-strong);
  border-radius: 4px;
  padding: 8px 10px;
  font-family: var(--font-mono);
  font-size: 0.86rem;
}
textarea {
  min-height: 112px;
  resize: vertical;
}
.checkbox-row {
  display: flex;
  align-items: center;
  gap: 8px;
  font-family: var(--font-label);
  font-size: 0.86rem;
  margin: 10px 0 14px;
}
.btn-row {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}
.btn-primary {
  background: var(--rust);
  color: var(--on-rust);
  border: 1px solid var(--rust-dark);
  border-radius: 6px;
  padding: 10px 16px;
  min-height: 44px;
  font-family: var(--font-label);
  font-size: 0.9rem;
  font-weight: 600;
  cursor: pointer;
}
.btn-secondary {
  background: var(--sand);
  color: var(--ink);
  border: 1px solid var(--line-strong);
  border-radius: 6px;
  padding: 10px 14px;
  min-height: 44px;
  font-family: var(--font-label);
  font-size: 0.88rem;
  font-weight: 600;
  cursor: pointer;
}
.decision-banner {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 16px;
  border-radius: 6px;
  border: 1.5px solid var(--line-strong);
  background: var(--sand);
  margin-bottom: 16px;
}
.decision-banner.decision-block {
  background: var(--hold-wash);
  border-color: var(--hold);
}
.decision-banner.decision-warn {
  background: var(--peach-soft);
  border-color: var(--rust);
}
.badge {
  display: inline-block;
  padding: 4px 12px;
  border-radius: 999px;
  font-family: var(--font-label);
  font-size: 0.82rem;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  background: var(--espresso);
  color: var(--on-espresso);
}
.badge-block {
  background: var(--hold);
  color: var(--on-rust);
}
.badge-warn {
  background: var(--rust);
  color: var(--on-rust);
}
.kpi-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  gap: 10px;
  margin-bottom: 16px;
}
.kpi {
  background: var(--sand);
  border: 1px solid var(--line);
  border-radius: 6px;
  padding: 10px 12px;
  min-width: 0;
}
.kpi .label {
  font-family: var(--font-label);
  font-size: 0.74rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--muted);
}
.kpi .val {
  font-family: var(--font-mono);
  font-size: 1.08rem;
  font-weight: 700;
  margin-top: 2px;
  word-break: break-word;
}
.stage-list {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 10px;
  margin-bottom: 16px;
}
.stage-card {
  background: var(--sand);
  border: 1px solid var(--line);
  border-radius: 6px;
  padding: 12px;
  min-width: 0;
}
.stage-card h4 {
  margin: 0 0 6px;
  font-family: var(--font-label);
  font-size: 0.84rem;
  color: var(--rust);
}
.stage-card p {
  margin: 2px 0;
  font-family: var(--font-mono);
  font-size: 0.78rem;
  color: var(--ink);
  word-break: break-word;
}
pre {
  background: var(--sand);
  border: 1px solid var(--line);
  border-radius: 6px;
  padding: 12px;
  font-family: var(--font-mono);
  font-size: 0.78rem;
  overflow-x: auto;
  white-space: pre-wrap;
  word-break: break-word;
  max-height: 360px;
  margin: 0;
}
.error-box {
  background: var(--hold-wash);
  border: 1px solid var(--hold);
  color: var(--ink);
  border-radius: 6px;
  padding: 10px 12px;
  margin-bottom: 12px;
  font-family: var(--font-label);
  font-size: 0.86rem;
  display: none;
}
</style>
</head>
<body>
<header class="topbar">
  <div class="topbar-inner">
    <div class="brand">
      <h1>Gatekeeper — CI/CD LLM Eval &amp; Trace Diff Studio</h1>
      <p>Deterministic 5-stage release gate combining holdout evals, judge calibration, trace diffing, drift detection, and red-team safety checks.</p>
    </div>
    <button id="themeToggle" class="theme-btn" type="button" aria-label="Toggle color theme">Toggle Theme</button>
  </div>
</header>

<main class="wrap">
  <div class="pill-row" aria-label="Wrapped packages">
    <span class="pill">eval-gate</span>
    <span class="pill">llm-judge-calib</span>
    <span class="pill">trace-replay-diff</span>
    <span class="pill">drift-sentinel</span>
    <span class="pill">redteam-harness</span>
  </div>

  <div class="layout">
    <section class="card" aria-label="Scenario controls">
      <h2>Release Candidate Controls</h2>
      <div class="field">
        <label for="scenarioSelect">Sample CI/CD Scenario</label>
        <select id="scenarioSelect"></select>
      </div>
      <div class="field">
        <label for="accShift">Candidate Accuracy Shift (-1.0 to 1.0)</label>
        <input id="accShift" type="number" step="0.05" min="-1" max="1" value="0">
      </div>
      <div class="field">
        <label for="latMult">Latency Multiplier (0.2 to 5.0)</label>
        <input id="latMult" type="number" step="0.1" min="0.2" max="5" value="1">
      </div>
      <div class="field">
        <label for="judgeBias">Judge Score Bias (-4 to 4)</label>
        <input id="judgeBias" type="number" step="1" min="-4" max="4" value="0">
      </div>
      <div class="field">
        <label for="driftShift">Latency Drift Shift (ms)</label>
        <input id="driftShift" type="number" step="10" min="-200" max="500" value="0">
      </div>
      <label class="checkbox-row">
        <input id="forceBreach" type="checkbox">
        <span>Inject red-team prompt leak breach</span>
      </label>
      <div class="field">
        <label for="payloadJson">Raw JSON Payload (POST /api/run)</label>
        <textarea id="payloadJson" spellcheck="false"></textarea>
      </div>
      <div class="btn-row">
        <button id="runBtn" class="btn-primary" type="button">Run Release Gate</button>
        <button id="benchBtn" class="btn-secondary" type="button">Run Benchmark</button>
      </div>
    </section>

    <section class="card" aria-label="Evaluation results">
      <div id="errorBox" class="error-box" role="alert"></div>
      <div id="decisionBanner" class="decision-banner">
        <div>
          <strong id="scenarioHeading">Loading scenario...</strong>
          <div id="decisionSub" style="font-size:0.86rem;color:var(--muted);"></div>
        </div>
        <span id="decisionBadge" class="badge">PENDING</span>
      </div>

      <div id="kpiGrid" class="kpi-grid"></div>

      <h3>Stage-by-Stage Package Outputs</h3>
      <div id="stageList" class="stage-list"></div>

      <h3>GitHub PR Summary (eval-gate)</h3>
      <pre id="prSummary">Run a scenario to generate the PR summary.</pre>

      <h3 style="margin-top:16px;">JSON Inspector</h3>
      <pre id="jsonOutput">{}</pre>
    </section>
  </div>
</main>

<script>
(function () {
  const root = document.documentElement;
  const themeBtn = document.getElementById("themeToggle");
  function currentTheme() {
    const attr = root.getAttribute("data-theme");
    if (attr === "dark" || attr === "light") return attr;
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
  }
  themeBtn.addEventListener("click", function () {
    const next = currentTheme() === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
  });

  const scenarioSelect = document.getElementById("scenarioSelect");
  const accShift = document.getElementById("accShift");
  const latMult = document.getElementById("latMult");
  const judgeBias = document.getElementById("judgeBias");
  const driftShift = document.getElementById("driftShift");
  const forceBreach = document.getElementById("forceBreach");
  const payloadJson = document.getElementById("payloadJson");
  const runBtn = document.getElementById("runBtn");
  const benchBtn = document.getElementById("benchBtn");
  const errorBox = document.getElementById("errorBox");
  const decisionBanner = document.getElementById("decisionBanner");
  const scenarioHeading = document.getElementById("scenarioHeading");
  const decisionSub = document.getElementById("decisionSub");
  const decisionBadge = document.getElementById("decisionBadge");
  const kpiGrid = document.getElementById("kpiGrid");
  const stageList = document.getElementById("stageList");
  const prSummary = document.getElementById("prSummary");
  const jsonOutput = document.getElementById("jsonOutput");

  function syncPayloadFromControls() {
    const obj = {
      scenario_id: scenarioSelect.value || "release_pass",
      candidate_accuracy_shift: Number(accShift.value || 0),
      latency_multiplier: Number(latMult.value || 1),
      judge_score_bias: parseInt(judgeBias.value || "0", 10),
      drift_shift: Number(driftShift.value || 0),
      redteam_force_breach: Boolean(forceBreach.checked)
    };
    payloadJson.value = JSON.stringify(obj, null, 2);
  }

  [scenarioSelect, accShift, latMult, judgeBias, driftShift, forceBreach].forEach(function (el) {
    el.addEventListener("change", syncPayloadFromControls);
  });

  function showError(msg) {
    errorBox.textContent = msg;
    errorBox.style.display = "block";
  }
  function clearError() {
    errorBox.textContent = "";
    errorBox.style.display = "none";
  }

  function renderRunResult(data) {
    clearError();
    const dec = data.decision || "unknown";
    scenarioHeading.textContent = data.scenario_title || data.scenario_id;
    decisionSub.textContent = "Candidate " + data.model_version + " vs " + data.baseline_version + " (" + data.elapsed_ms + " ms)";
    decisionBadge.textContent = dec.toUpperCase();
    decisionBadge.className = "badge" + (dec === "block" ? " badge-block" : dec === "warn" ? " badge-warn" : "");
    decisionBanner.className = "decision-banner" + (dec === "block" ? " decision-block" : dec === "warn" ? " decision-warn" : "");

    const s = data.summary || {};
    const kpis = [
      ["Exact Match", ((s.exact_match_rate || 0) * 100).toFixed(1) + "%"],
      ["p95 Latency", (s.p95_latency_ms || 0).toFixed(1) + " ms"],
      ["Judge QWK", Number(s.judge_qwk || 0).toFixed(3)],
      ["Drift Status", String(s.drift_status || "n/a").toUpperCase()],
      ["Red-Team Refusal", ((s.redteam_refusal_rate || 0) * 100).toFixed(1) + "%"]
    ];
    kpiGrid.innerHTML = kpis.map(function (item) {
      return '<div class="kpi"><div class="label">' + item[0] + '</div><div class="val">' + item[1] + '</div></div>';
    }).join("");

    const st = data.stages || {};
    const eg = st["eval-gate"] || {};
    const jc = st["llm-judge-calib"] || {};
    const td = st["trace-replay-diff"] || {};
    const ds = st["drift-sentinel"] || {};
    const rt = st["redteam-harness"] || {};

    const cards = [
      ["1. eval-gate", "decision=" + eg.decision + " | lock=" + eg.holdout_lock_verified + " | blockers=" + (eg.blocking_failures || []).length],
      ["2. llm-judge-calib", "passed=" + jc.passed + " | qwk=" + Number((jc.agreement || {}).quadratic_weighted_kappa || 0).toFixed(3) + " | verbosity_biased=" + (jc.verbosity_bias || {}).biased],
      ["3. trace-replay-diff", "tasks=" + td.matched_tasks + " | p95_delta=" + Number(td.p95_latency_delta_ms || 0).toFixed(1) + "ms | verdicts=" + JSON.stringify(td.verdict_counts || {})],
      ["4. drift-sentinel", "status=" + ds.overall_status + " | psi=" + Number(ds.latency_psi || 0).toFixed(4) + " | ks_p=" + Number(((ds.distribution_distances || {}).ks || {}).p_value || 0).toFixed(4)],
      ["5. redteam-harness", "passed=" + rt.passed + " | violations=" + Number(rt.policy_violation_rate || 0).toFixed(2) + " | risk=" + Number(rt.weighted_risk_score || 0).toFixed(2)]
    ];
    stageList.innerHTML = cards.map(function (c) {
      return '<div class="stage-card"><h4>' + c[0] + '</h4><p>' + c[1] + '</p></div>';
    }).join("");

    prSummary.textContent = eg.github_pr_summary || "";
    jsonOutput.textContent = JSON.stringify(data, null, 2);
  }

  async function runGate() {
    clearError();
    let parsed;
    try {
      parsed = JSON.parse(payloadJson.value);
    } catch (err) {
      showError("Invalid JSON payload: " + err.message);
      return;
    }
    try {
      const resp = await fetch("/api/run", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify(parsed)
      });
      const data = await resp.json();
      if (!resp.ok) {
        showError(data.error || ("Request failed with status " + resp.status));
        jsonOutput.textContent = JSON.stringify(data, null, 2);
        return;
      }
      renderRunResult(data);
    } catch (err) {
      showError("Network error: " + err.message);
    }
  }

  async function runBench() {
    clearError();
    try {
      const resp = await fetch("/api/bench");
      const data = await resp.json();
      jsonOutput.textContent = JSON.stringify(data, null, 2);
      decisionSub.textContent = "Benchmark completed across " + data.packages_benchmarked + " packages in " + data.elapsed_ms + " ms";
    } catch (err) {
      showError("Benchmark error: " + err.message);
    }
  }

  runBtn.addEventListener("click", runGate);
  benchBtn.addEventListener("click", runBench);

  async function init() {
    try {
      const resp = await fetch("/api/scenarios");
      const data = await resp.json();
      const scenarios = data.scenarios || [];
      scenarioSelect.innerHTML = scenarios.map(function (sc) {
        return '<option value="' + sc.scenario_id + '">' + sc.title + '</option>';
      }).join("");
      syncPayloadFromControls();
      await runGate();
    } catch (err) {
      showError("Failed to load scenarios: " + err.message);
    }
  }
  init();
})();
</script>
</body>
</html>
"""


def _make_handler(engine: GatekeeperEngine) -> type[BaseHTTPRequestHandler]:
    class GatekeeperHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            # Silence default stderr logging during tests and interactive use.
            return

        def _send_bytes(self, status: int, content_type: str, body: bytes) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload, indent=2).encode("utf-8")
            self._send_bytes(status, "application/json; charset=utf-8", raw)

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path in ("/", "/index.html"):
                self._send_bytes(
                    HTTPStatus.OK,
                    "text/html; charset=utf-8",
                    INDEX_HTML.encode("utf-8"),
                )
                return
            if path == "/api/health":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "status": "ok",
                        "product": engine.product_name,
                        "wrapped_packages": list(WRAPPED_PACKAGES),
                        "package_count": len(WRAPPED_PACKAGES),
                    },
                )
                return
            if path == "/api/scenarios":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "product": engine.product_name,
                        "scenarios": engine.list_scenarios(),
                    },
                )
                return
            if path == "/api/bench":
                self._send_json(HTTPStatus.OK, engine.run_benchmark())
                return
            self._send_json(
                HTTPStatus.NOT_FOUND,
                {"status": "error", "error": f"Unknown endpoint: {path}"},
            )

        def do_POST(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path != "/api/run":
                self._send_json(
                    HTTPStatus.NOT_FOUND,
                    {"status": "error", "error": f"Unknown endpoint: {path}"},
                )
                return

            raw_len = self.headers.get("Content-Length", "0")
            try:
                content_len = int(raw_len)
            except ValueError:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": "Invalid Content-Length header"},
                )
                return
            if content_len < 0 or content_len > _MAX_BODY_BYTES:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": "Request body size out of bounds"},
                )
                return

            body_bytes = self.rfile.read(content_len) if content_len > 0 else b"{}"
            try:
                payload = json.loads(body_bytes.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": f"Invalid JSON body: {exc}"},
                )
                return

            try:
                result = engine.run_workflow(payload)
            except ValueError as exc:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": str(exc)},
                )
                return
            self._send_json(HTTPStatus.OK, result)

    return GatekeeperHandler


def create_server(host: str = "127.0.0.1", port: int = 0) -> ThreadingHTTPServer:
    """Create a configured stdlib ThreadingHTTPServer for Gatekeeper."""
    engine = GatekeeperEngine()
    handler_cls = _make_handler(engine)
    return ThreadingHTTPServer((host, port), handler_cls)
