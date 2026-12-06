"""Stdlib ThreadingHTTPServer exposing PilotPulse interactive UI and JSON APIs."""

from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from typing import Any
from urllib.parse import urlparse

from pilotpulse._bootstrap import WRAPPED_PACKAGES
from pilotpulse.engine import ProductEngine

UI_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PilotPulse — AI Workflow ROI &amp; Canary Rollout Studio</title>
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
  --espresso: #3a2e26;
  --on-espresso: #f3ede2;
  --peach-soft: #f5e6d3;
  --hold: #8b2e1f;
  --hold-wash: #f4e1d8;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    color-scheme: dark;
    --page: #3b2f28;
    --paper: #46382f;
    --sand: #30261f;
    --line: #5c4b40;
    --line-strong: #8f7d69;
    --ink: #f3ece1;
    --muted: #dccfbe;
    --rust: #e3b98f;
    --espresso: #261e19;
    --on-espresso: #f3ece1;
    --peach-soft: #544236;
    --hold: #f0a193;
    --hold-wash: #5b312a;
  }
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --page: #3b2f28;
  --paper: #46382f;
  --sand: #30261f;
  --line: #5c4b40;
  --line-strong: #8f7d69;
  --ink: #f3ece1;
  --muted: #dccfbe;
  --rust: #e3b98f;
  --espresso: #261e19;
  --on-espresso: #f3ece1;
  --peach-soft: #544236;
  --hold: #f0a193;
  --hold-wash: #5b312a;
}
*, *::before, *::after { box-sizing: border-box; }
html, body {
  margin: 0;
  padding: 0;
  max-width: 100%;
  overflow-x: clip;
  background: var(--page);
  color: var(--ink);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Georgia, serif;
  line-height: 1.5;
}
.pp-bar {
  position: sticky;
  top: 0;
  z-index: 20;
  background: var(--espresso);
  color: var(--on-espresso);
  border-bottom: 1px solid var(--line-strong);
}
.pp-bar__in {
  max-width: 1200px;
  margin: 0 auto;
  padding: 12px 20px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.pp-brand {
  font-weight: 700;
  letter-spacing: 0.02em;
  font-size: 1.05rem;
}
.pp-bar__right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.pp-pill {
  display: inline-flex;
  align-items: center;
  padding: 3px 10px;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 600;
  background: var(--peach-soft);
  color: var(--ink);
  border: 1px solid var(--line-strong);
}
.pp-btn {
  appearance: none;
  cursor: pointer;
  border: 1px solid var(--line-strong);
  background: var(--paper);
  color: var(--ink);
  padding: 8px 14px;
  border-radius: 6px;
  font-weight: 600;
  font-size: 0.9rem;
}
.pp-btn--primary {
  background: var(--rust);
  color: var(--on-espresso);
  border-color: var(--rust);
}
:root[data-theme="dark"] .pp-btn--primary {
  color: var(--espresso);
}
.pp-btn--bar {
  background: transparent;
  color: var(--on-espresso);
  border-color: var(--line-strong);
}
.pp-wrap {
  max-width: 1200px;
  margin: 0 auto;
  padding: 24px 20px 48px;
}
.pp-hero {
  background: var(--paper);
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 20px 24px;
  margin-bottom: 20px;
}
.pp-hero h1 {
  margin: 0 0 8px;
  font-size: 1.65rem;
  line-height: 1.25;
}
.pp-hero p {
  margin: 0 0 12px;
  color: var(--muted);
}
.pp-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.pp-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.35fr);
  gap: 20px;
  align-items: start;
}
.pp-card {
  background: var(--paper);
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 18px;
  min-width: 0;
}
.pp-card h2, .pp-card h3 {
  margin: 0 0 12px;
  font-size: 1.1rem;
}
.pp-field {
  margin-bottom: 12px;
}
.pp-field label {
  display: block;
  font-size: 0.85rem;
  font-weight: 600;
  color: var(--muted);
  margin-bottom: 6px;
}
.pp-select, .pp-textarea {
  width: 100%;
  max-width: 100%;
  background: var(--sand);
  color: var(--ink);
  border: 1px solid var(--line-strong);
  border-radius: 6px;
  padding: 10px 12px;
  font-family: inherit;
  font-size: 0.9rem;
}
.pp-textarea {
  min-height: 360px;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.8rem;
  line-height: 1.45;
  resize: vertical;
}
.pp-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 12px;
}
.pp-kpis {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 16px;
}
.pp-kpi {
  background: var(--sand);
  border: 1px solid var(--line);
  border-radius: 6px;
  padding: 10px 12px;
  min-width: 0;
}
.pp-kpi__label {
  font-size: 0.75rem;
  color: var(--muted);
  text-transform: uppercase;
  letter-spacing: 0.04em;
}
.pp-kpi__val {
  font-size: 1.05rem;
  font-weight: 700;
  margin-top: 4px;
  word-break: break-word;
}
.pp-decision {
  display: inline-block;
  padding: 4px 12px;
  border-radius: 999px;
  font-weight: 700;
  font-size: 0.82rem;
  text-transform: uppercase;
  border: 1px solid var(--line-strong);
  background: var(--peach-soft);
  color: var(--ink);
}
.pp-decision--block {
  background: var(--hold-wash);
  color: var(--hold);
  border-color: var(--hold);
}
.pp-stages {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 12px;
}
.pp-stage {
  background: var(--sand);
  border: 1px solid var(--line);
  border-radius: 6px;
  padding: 12px 14px;
  min-width: 0;
}
.pp-stage__hdr {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}
.pp-stage__title {
  font-weight: 700;
  font-size: 0.95rem;
}
.pp-stage__metrics {
  font-size: 0.86rem;
  color: var(--muted);
  margin: 0 0 8px;
}
pre.pp-json {
  margin: 0;
  padding: 10px 12px;
  background: var(--paper);
  border: 1px solid var(--line);
  border-radius: 6px;
  font-size: 0.78rem;
  overflow-x: auto;
  max-width: 100%;
  max-height: 240px;
}
.pp-error {
  padding: 10px 12px;
  border-radius: 6px;
  background: var(--hold-wash);
  color: var(--hold);
  border: 1px solid var(--hold);
  margin-bottom: 12px;
  display: none;
}
@media (max-width: 860px) {
  .pp-grid {
    grid-template-columns: minmax(0, 1fr);
  }
  .pp-kpis {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
</head>
<body>
<header class="pp-bar">
  <div class="pp-bar__in">
    <div class="pp-brand">PilotPulse · AI Workflow ROI &amp; Canary Rollout Studio</div>
    <div class="pp-bar__right">
      <span class="pp-pill" id="pp-status">Ready</span>
      <button type="button" class="pp-btn pp-btn--bar" id="pp-theme-toggle" aria-label="Toggle color theme">Theme</button>
    </div>
  </div>
</header>

<main class="pp-wrap">
  <section class="pp-hero">
    <h1>Evaluate AI Pilot Economics, Rework Queues, PRD Readiness, Canary Gates &amp; 36-Month TCO</h1>
    <p>Run all five deterministic Python packages in one workflow pass. Adjust scenario parameters in JSON to inspect real shifts across NPV, rework break-even, PRD lint grade, Wilson/SPRT canary gating, and build-vs-buy TCO.</p>
    <div class="pp-badges">
      <span class="pp-pill">workflow-roi-calc</span>
      <span class="pp-pill">adoption-rework-sim</span>
      <span class="pp-pill">ai-prd-scorer</span>
      <span class="pp-pill">rollout-gatekeeper</span>
      <span class="pp-pill">tco-build-vs-buy</span>
    </div>
  </section>

  <div class="pp-grid">
    <section class="pp-card" aria-label="Scenario Controls">
      <h2>Scenario &amp; Input Payload</h2>
      <div class="pp-field">
        <label for="pp-scenario-select">Sample Scenario</label>
        <select id="pp-scenario-select" class="pp-select"></select>
      </div>
      <div class="pp-field">
        <label for="pp-payload-editor">Workflow Payload (JSON)</label>
        <textarea id="pp-payload-editor" class="pp-textarea" spellcheck="false"></textarea>
      </div>
      <div class="pp-actions">
        <button type="button" class="pp-btn pp-btn--primary" id="pp-run-btn">Run Workflow</button>
        <button type="button" class="pp-btn" id="pp-bench-btn">Run 5-Package Benchmark</button>
      </div>
    </section>

    <section class="pp-card" aria-label="Evaluation Results">
      <div class="pp-stage__hdr">
        <h2>Decision &amp; Stage Breakdown</h2>
        <span class="pp-decision" id="pp-decision-badge">PENDING</span>
      </div>
      <div id="pp-error-box" class="pp-error" role="alert"></div>
      <div class="pp-kpis" id="pp-kpi-grid"></div>
      <div class="pp-stages" id="pp-stages-list"></div>
    </section>
  </div>
</main>

<script>
(function () {
  var scenarios = [];
  var selectEl = document.getElementById("pp-scenario-select");
  var editorEl = document.getElementById("pp-payload-editor");
  var statusEl = document.getElementById("pp-status");
  var errorEl = document.getElementById("pp-error-box");
  var decisionEl = document.getElementById("pp-decision-badge");
  var kpiGrid = document.getElementById("pp-kpi-grid");
  var stagesList = document.getElementById("pp-stages-list");
  var runBtn = document.getElementById("pp-run-btn");
  var benchBtn = document.getElementById("pp-bench-btn");
  var themeBtn = document.getElementById("pp-theme-toggle");

  themeBtn.addEventListener("click", function () {
    var root = document.documentElement;
    var cur = root.getAttribute("data-theme");
    var next = cur === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
  });

  function showError(msg) {
    errorEl.textContent = msg;
    errorEl.style.display = "block";
  }
  function clearError() {
    errorEl.textContent = "";
    errorEl.style.display = "none";
  }

  function formatMoney(v) {
    if (v === null || v === undefined) return "N/A";
    var num = Number(v);
    if (Number.isNaN(num)) return String(v);
    return "$" + num.toLocaleString(undefined, { maximumFractionDigits: 0 });
  }

  function renderWorkflow(data) {
    clearError();
    var s = data.summary || {};
    var dec = String(data.decision || "unknown");
    decisionEl.textContent = dec.toUpperCase();
    decisionEl.className = "pp-decision" + (dec === "block" ? " pp-decision--block" : "");

    var kpis = [
      { label: "24m NPV", val: formatMoney(s.npv_usd) },
      { label: "Payback Month", val: s.payback_month !== null && s.payback_month !== undefined ? s.payback_month + " mo" : "No payback" },
      { label: "Human Hours Saved", val: Number(s.net_human_hours_saved || 0).toFixed(1) + " h" },
      { label: "PRD Score / Grade", val: Number(s.prd_score || 0).toFixed(1) + " (" + (s.prd_grade || "-") + ")" },
      { label: "Rollout Action", val: String(s.rollout_action || "-") + " / SPRT: " + String(s.sprt_verdict || "-") },
      { label: "36m TCO Winner", val: String(s.tco_36m_winner || "-") }
    ];
    kpiGrid.innerHTML = "";
    kpis.forEach(function (k) {
      var box = document.createElement("div");
      box.className = "pp-kpi";
      var lbl = document.createElement("div");
      lbl.className = "pp-kpi__label";
      lbl.textContent = k.label;
      var val = document.createElement("div");
      val.className = "pp-kpi__val";
      val.textContent = k.val;
      box.appendChild(lbl);
      box.appendChild(val);
      kpiGrid.appendChild(box);
    });

    var stages = data.stages || {};
    var stageMeta = [
      ["workflow-roi-calc", "1. Workflow ROI & Monte Carlo"],
      ["adoption-rework-sim", "2. Adoption Rework Queue & M/M/c"],
      ["ai-prd-scorer", "3. AI PRD Rubric & Extraction"],
      ["rollout-gatekeeper", "4. Canary Gatekeeper & SPRT"],
      ["tco-build-vs-buy", "5. 12m & 36m Build vs. Buy TCO"]
    ];
    stagesList.innerHTML = "";
    stageMeta.forEach(function (pair) {
      var slug = pair[0];
      var title = pair[1];
      var payload = stages[slug] || {};
      var card = document.createElement("div");
      card.className = "pp-stage";
      var hdr = document.createElement("div");
      hdr.className = "pp-stage__hdr";
      var t = document.createElement("div");
      t.className = "pp-stage__title";
      t.textContent = title;
      var badge = document.createElement("span");
      badge.className = "pp-pill";
      badge.textContent = slug;
      hdr.appendChild(t);
      hdr.appendChild(badge);
      card.appendChild(hdr);

      var pre = document.createElement("pre");
      pre.className = "pp-json";
      pre.textContent = JSON.stringify(payload, null, 2);
      card.appendChild(pre);
      stagesList.appendChild(card);
    });
  }

  function renderBenchmark(data) {
    clearError();
    decisionEl.textContent = "BENCHMARK OK";
    decisionEl.className = "pp-decision";
    kpiGrid.innerHTML = "";
    var kpis = [
      { label: "Packages Benchmarked", val: String(data.packages_benchmarked || 0) },
      { label: "Total Elapsed", val: Number(data.elapsed_ms || 0).toFixed(1) + " ms" },
      { label: "Status", val: String(data.status || "ok") }
    ];
    kpis.forEach(function (k) {
      var box = document.createElement("div");
      box.className = "pp-kpi";
      var lbl = document.createElement("div");
      lbl.className = "pp-kpi__label";
      lbl.textContent = k.label;
      var val = document.createElement("div");
      val.className = "pp-kpi__val";
      val.textContent = k.val;
      box.appendChild(lbl);
      box.appendChild(val);
      kpiGrid.appendChild(box);
    });
    stagesList.innerHTML = "";
    var results = data.results || {};
    Object.keys(results).forEach(function (slug) {
      var card = document.createElement("div");
      card.className = "pp-stage";
      var hdr = document.createElement("div");
      hdr.className = "pp-stage__hdr";
      var t = document.createElement("div");
      t.className = "pp-stage__title";
      t.textContent = slug;
      hdr.appendChild(t);
      card.appendChild(hdr);
      var pre = document.createElement("pre");
      pre.className = "pp-json";
      pre.textContent = JSON.stringify(results[slug], null, 2);
      card.appendChild(pre);
      stagesList.appendChild(card);
    });
  }

  async function runWorkflow() {
    statusEl.textContent = "Running...";
    try {
      var parsed = JSON.parse(editorEl.value);
      var res = await fetch("/api/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(parsed)
      });
      var data = await res.json();
      if (!res.ok) {
        showError(data.error || "Workflow request failed.");
        statusEl.textContent = "Error";
        return;
      }
      renderWorkflow(data);
      statusEl.textContent = "Completed";
    } catch (err) {
      showError("Invalid JSON payload: " + err.message);
      statusEl.textContent = "Error";
    }
  }

  async function runBench() {
    statusEl.textContent = "Benchmarking...";
    try {
      var res = await fetch("/api/bench");
      var data = await res.json();
      if (!res.ok) {
        showError(data.error || "Benchmark request failed.");
        statusEl.textContent = "Error";
        return;
      }
      renderBenchmark(data);
      statusEl.textContent = "Benchmark Done";
    } catch (err) {
      showError("Benchmark failed: " + err.message);
      statusEl.textContent = "Error";
    }
  }

  selectEl.addEventListener("change", function () {
    var chosen = scenarios.find(function (s) { return s.id === selectEl.value; });
    if (chosen) {
      editorEl.value = JSON.stringify(chosen, null, 2);
      runWorkflow();
    }
  });
  runBtn.addEventListener("click", runWorkflow);
  benchBtn.addEventListener("click", runBench);

  fetch("/api/scenarios")
    .then(function (r) { return r.json(); })
    .then(function (data) {
      scenarios = data.scenarios || [];
      selectEl.innerHTML = "";
      scenarios.forEach(function (s) {
        var opt = document.createElement("option");
        opt.value = s.id;
        opt.textContent = s.title || s.id;
        selectEl.appendChild(opt);
      });
      if (scenarios.length > 0) {
        editorEl.value = JSON.stringify(scenarios[0], null, 2);
        runWorkflow();
      }
    })
    .catch(function (err) {
      showError("Failed to load scenarios: " + err.message);
    });
})();
</script>
</body>
</html>
"""


def _make_handler(engine: ProductEngine) -> type[BaseHTTPRequestHandler]:
    class PilotPulseHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _send_html(self, status: int, html: str) -> None:
            body = html.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path == "/":
                self._send_html(HTTPStatus.OK, UI_HTML)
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
                {"status": "error", "error": "Not found", "path": path},
            )

        def do_POST(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path != "/api/run":
                self._send_json(
                    HTTPStatus.NOT_FOUND,
                    {"status": "error", "error": "Not found", "path": path},
                )
                return
            try:
                content_length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": "Invalid Content-Length header"},
                )
                return
            raw_body = self.rfile.read(max(0, content_length))
            if not raw_body:
                payload: dict[str, Any] | None = None
            else:
                try:
                    decoded = json.loads(raw_body.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"status": "error", "error": f"Invalid JSON body: {exc}"},
                    )
                    return
                if not isinstance(decoded, dict):
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"status": "error", "error": "Request body must be a JSON object"},
                    )
                    return
                payload = decoded

            try:
                result = engine.run_workflow(payload)
            except (ValueError, KeyError, TypeError) as exc:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": str(exc)},
                )
                return

            self._send_json(HTTPStatus.OK, result)

    return PilotPulseHandler


def create_server(
    host: str = "127.0.0.1",
    port: int = 0,
    engine: ProductEngine | None = None,
) -> ThreadingHTTPServer:
    """Create a configured stdlib ThreadingHTTPServer for PilotPulse."""
    active_engine = engine or ProductEngine()
    handler_cls = _make_handler(active_engine)
    return ThreadingHTTPServer((host, port), handler_cls)
