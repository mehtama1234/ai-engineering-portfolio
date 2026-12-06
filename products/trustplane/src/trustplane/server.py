"""Stdlib ThreadingHTTPServer exposing TrustPlane's JSON API and interactive UI."""

from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

from ._bootstrap import WRAPPED_PACKAGES
from .engine import TrustPlaneEngine

_HTML_PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>TrustPlane — Policy-as-Code AI Firewall &amp; Regulated Audit Vault</title>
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
  --peach-soft: #f5e6d3;
  --espresso: #3a2e26;
  --on-espresso: #f3ede2;
  --radius: 8px;
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    color-scheme: dark;
    --page: #3b2f28;
    --paper: #46382f;
    --sand: #30261f;
    --line: #5c4b40;
    --line-strong: #9e8a77;
    --ink: #f3ece1;
    --muted: #dccfbe;
    --rust: #e3b98f;
    --peach-soft: #544136;
    --espresso: #251d18;
    --on-espresso: #f3ece1;
  }
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --page: #3b2f28;
  --paper: #46382f;
  --sand: #30261f;
  --line: #5c4b40;
  --line-strong: #9e8a77;
  --ink: #f3ece1;
  --muted: #dccfbe;
  --rust: #e3b98f;
  --peach-soft: #544136;
  --espresso: #251d18;
  --on-espresso: #f3ece1;
}
* { box-sizing: border-box; }
html, body {
  margin: 0;
  padding: 0;
  max-width: 100%;
  overflow-x: clip;
  background: var(--page);
  color: var(--ink);
  font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  line-height: 1.5;
}
.tp-bar {
  position: sticky;
  top: 0;
  z-index: 10;
  background: var(--espresso);
  color: var(--on-espresso);
  border-bottom: 1px solid var(--line-strong);
}
.tp-bar__in {
  max-width: 1200px;
  margin: 0 auto;
  padding: 0.85rem 1.25rem;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  flex-wrap: wrap;
}
.tp-brand {
  font-weight: 700;
  font-size: 1.05rem;
  letter-spacing: 0.01em;
}
.tp-actions {
  display: flex;
  gap: 0.5rem;
  align-items: center;
}
.tp-wrap {
  max-width: 1200px;
  margin: 0 auto;
  padding: 1.5rem 1.25rem 3rem;
}
.tp-hero {
  background: var(--paper);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 1.25rem 1.5rem;
  margin-bottom: 1.25rem;
}
.tp-hero h1 {
  margin: 0 0 0.35rem;
  font-size: 1.55rem;
  line-height: 1.2;
}
.tp-hero p {
  margin: 0;
  color: var(--muted);
}
.tp-pills {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
  margin-top: 0.85rem;
}
.tp-pill {
  background: var(--sand);
  border: 1px solid var(--line);
  border-radius: 999px;
  padding: 0.18rem 0.65rem;
  font-size: 0.78rem;
  color: var(--ink);
}
.tp-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.35fr);
  gap: 1.25rem;
  align-items: start;
}
.tp-card {
  background: var(--paper);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 1.15rem;
}
.tp-card h2 {
  margin: 0 0 0.75rem;
  font-size: 1.08rem;
}
label {
  display: block;
  font-size: 0.86rem;
  font-weight: 600;
  margin: 0.65rem 0 0.25rem;
  color: var(--ink);
}
select, input[type="text"], input[type="number"], textarea {
  width: 100%;
  background: var(--page);
  color: var(--ink);
  border: 1px solid var(--line-strong);
  border-radius: 6px;
  padding: 0.5rem 0.65rem;
  font-family: inherit;
  font-size: 0.9rem;
}
textarea {
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.8rem;
  min-height: 190px;
  resize: vertical;
}
.tp-row {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 0.75rem;
}
.tp-checks {
  display: flex;
  flex-wrap: wrap;
  gap: 1rem;
  margin: 0.75rem 0;
  font-size: 0.86rem;
}
.tp-checks label {
  display: flex;
  align-items: center;
  gap: 0.4rem;
  margin: 0;
  font-weight: 500;
}
.tp-btn {
  cursor: pointer;
  border: 1px solid var(--line-strong);
  background: var(--sand);
  color: var(--ink);
  padding: 0.52rem 0.95rem;
  border-radius: 6px;
  font-weight: 600;
  font-size: 0.88rem;
}
.tp-btn--rust {
  background: var(--rust);
  color: var(--on-espresso);
  border-color: var(--rust);
}
.tp-btn--bar {
  background: transparent;
  color: var(--on-espresso);
  border: 1px solid var(--line-strong);
}
.tp-kpis {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 0.65rem;
  margin-bottom: 1rem;
}
.tp-kpi {
  background: var(--sand);
  border: 1px solid var(--line);
  border-radius: 6px;
  padding: 0.65rem 0.75rem;
}
.tp-kpi__label {
  font-size: 0.74rem;
  color: var(--muted);
  text-transform: uppercase;
  letter-spacing: 0.04em;
}
.tp-kpi__val {
  font-size: 1.05rem;
  font-weight: 700;
  margin-top: 0.15rem;
  word-break: break-word;
}
.tp-stages {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.75rem;
}
.tp-stage {
  background: var(--page);
  border: 1px solid var(--line);
  border-radius: 6px;
  padding: 0.75rem;
  min-width: 0;
}
.tp-stage h3 {
  margin: 0 0 0.35rem;
  font-size: 0.9rem;
  color: var(--rust);
  word-break: break-word;
}
.tp-pre {
  margin: 0;
  font-size: 0.75rem;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  white-space: pre-wrap;
  word-break: break-word;
  overflow-x: auto;
  color: var(--ink);
}
.tp-banner {
  background: var(--peach-soft);
  border: 1px solid var(--line-strong);
  border-radius: 6px;
  padding: 0.6rem 0.8rem;
  margin-bottom: 0.85rem;
  font-size: 0.88rem;
}
@media (max-width: 860px) {
  .tp-grid, .tp-row, .tp-kpis, .tp-stages {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
</head>
<body>
<header class="tp-bar">
  <div class="tp-bar__in">
    <div class="tp-brand">TrustPlane · Policy-as-Code AI Firewall &amp; Regulated Audit Vault</div>
    <div class="tp-actions">
      <button type="button" class="tp-btn tp-btn--bar" id="tp-bench-btn">Run 10-Package Bench</button>
      <button type="button" class="tp-btn tp-btn--bar" id="tp-theme-toggle">Toggle Theme</button>
    </div>
  </div>
</header>
<main class="tp-wrap">
  <section class="tp-hero">
    <h1>10-Stage Regulated AI Trust &amp; Audit Pipeline</h1>
    <p>Compose prompt-injection defense, PII pseudonymization, EU AI Act model card auditing, policy-as-tests SARIF gates, incident runbooks, clinical HITL escalation, RTBF consent lineage, ISO 14971 safety cases, triage abstention calibration, and 21 CFR Part 11 Merkle audit packs.</p>
    <div class="tp-pills" id="tp-pkg-pills"></div>
  </section>

  <div class="tp-grid">
    <section class="tp-card">
      <h2>Scenario &amp; Payload Controls</h2>
      <label for="tp-scenario">Sample Scenario</label>
      <select id="tp-scenario"></select>

      <label for="tp-prompt">Prompt Input Override</label>
      <input type="text" id="tp-prompt" placeholder="Prompt scanned by prompt-inject-shield &amp; pii-redaction-gate">

      <div class="tp-row">
        <div>
          <label for="tp-confidence">Clinical Confidence (0-1)</label>
          <input type="number" id="tp-confidence" step="0.01" min="0" max="1" value="0.94">
        </div>
        <div>
          <label for="tp-max-fn">Max Missed Positive Rate</label>
          <input type="number" id="tp-max-fn" step="0.01" min="0.01" max="0.5" value="0.05">
        </div>
      </div>

      <div class="tp-checks">
        <label><input type="checkbox" id="tp-revoke"> Revoke Patient Consent (RTBF)</label>
        <label><input type="checkbox" id="tp-orphan"> Inject Orphan GSN Claim</label>
      </div>

      <label for="tp-json">Advanced Payload JSON</label>
      <textarea id="tp-json" spellcheck="false"></textarea>

      <div style="margin-top:0.85rem; display:flex; gap:0.6rem; flex-wrap:wrap;">
        <button type="button" class="tp-btn tp-btn--rust" id="tp-run-btn">Run 10-Stage Pipeline</button>
      </div>
    </section>

    <section class="tp-card">
      <h2>Pipeline Verdict &amp; Stage Outputs</h2>
      <div class="tp-banner" id="tp-status">Loading scenarios...</div>
      <div class="tp-kpis" id="tp-kpis"></div>
      <div class="tp-stages" id="tp-stages"></div>
    </section>
  </div>
</main>
<script>
(function () {
  var scenarios = [];
  var sel = document.getElementById("tp-scenario");
  var promptEl = document.getElementById("tp-prompt");
  var confEl = document.getElementById("tp-confidence");
  var maxFnEl = document.getElementById("tp-max-fn");
  var revokeEl = document.getElementById("tp-revoke");
  var orphanEl = document.getElementById("tp-orphan");
  var jsonEl = document.getElementById("tp-json");
  var statusEl = document.getElementById("tp-status");
  var kpisEl = document.getElementById("tp-kpis");
  var stagesEl = document.getElementById("tp-stages");
  var pillsEl = document.getElementById("tp-pkg-pills");

  document.getElementById("tp-theme-toggle").addEventListener("click", function () {
    var root = document.documentElement;
    var cur = root.getAttribute("data-theme");
    root.setAttribute("data-theme", cur === "dark" ? "light" : "dark");
  });

  function syncFormFromScenario(sc) {
    var p = sc.payload || {};
    promptEl.value = (p.prompt && p.prompt.text) || "";
    confEl.value = (p.clinical_hitl && p.clinical_hitl.confidence) != null ? p.clinical_hitl.confidence : 0.94;
    maxFnEl.value = (p.triage_abstention && p.triage_abstention.max_missed_positive_rate) != null ? p.triage_abstention.max_missed_positive_rate : 0.05;
    revokeEl.checked = Boolean(p.consent && p.consent.revoke_patient);
    orphanEl.checked = Boolean(p.safety_case && p.safety_case.inject_orphan_claim);
    jsonEl.value = JSON.stringify({ scenario_id: sc.id }, null, 2);
  }

  function renderResult(data) {
    var s = data.summary || {};
    statusEl.textContent = "Scenario: " + (data.scenario_id || "custom") + " | Decision: " + String(data.decision || "").toUpperCase() + " | Packages executed: " + (s.packages_executed || 0);
    var kpiItems = [
      ["Decision", String(data.decision || "-").toUpperCase()],
      ["Prompt Risk", String(s.prompt_risk_score != null ? s.prompt_risk_score : "-")],
      ["PII Matches", String(s.pii_matches != null ? s.pii_matches : "-")],
      ["CFR 11 Valid", String(Boolean(s.audit_cfr11_valid))]
    ];
    kpisEl.innerHTML = kpiItems.map(function (item) {
      return '<div class="tp-kpi"><div class="tp-kpi__label">' + item[0] + '</div><div class="tp-kpi__val">' + item[1] + '</div></div>';
    }).join("");

    var stages = data.stages || {};
    stagesEl.innerHTML = Object.keys(stages).map(function (key) {
      return '<article class="tp-stage"><h3>' + key + '</h3><pre class="tp-pre">' +
        JSON.stringify(stages[key], null, 2).replace(/</g, "&lt;") +
        '</pre></article>';
    }).join("");
  }

  function runPipeline() {
    var payload;
    try {
      payload = JSON.parse(jsonEl.value || "{}");
    } catch (err) {
      statusEl.textContent = "Invalid JSON: " + err.message;
      return;
    }
    payload.scenario_id = sel.value;
    payload.prompt = Object.assign({}, payload.prompt || {}, { text: promptEl.value });
    payload.clinical_hitl = Object.assign({}, payload.clinical_hitl || {}, { confidence: parseFloat(confEl.value) });
    payload.triage_abstention = Object.assign({}, payload.triage_abstention || {}, { max_missed_positive_rate: parseFloat(maxFnEl.value) });
    payload.consent = Object.assign({}, payload.consent || {}, { revoke_patient: revokeEl.checked });
    payload.safety_case = Object.assign({}, payload.safety_case || {}, { inject_orphan_claim: orphanEl.checked });

    statusEl.textContent = "Running 10-stage pipeline...";
    fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    }).then(function (r) { return r.json(); }).then(function (data) {
      if (data.status === "error") {
        statusEl.textContent = "Error: " + data.error;
        return;
      }
      renderResult(data);
    }).catch(function (err) {
      statusEl.textContent = "Request failed: " + err.message;
    });
  }

  document.getElementById("tp-run-btn").addEventListener("click", runPipeline);
  document.getElementById("tp-bench-btn").addEventListener("click", function () {
    statusEl.textContent = "Running 10-package benchmark...";
    fetch("/api/bench").then(function (r) { return r.json(); }).then(function (data) {
      statusEl.textContent = "Benchmarked " + data.packages_benchmarked + " packages in " + data.elapsed_ms + " ms";
      stagesEl.innerHTML = '<article class="tp-stage" style="grid-column:1/-1;"><h3>10-Package Benchmark Results</h3><pre class="tp-pre">' +
        JSON.stringify(data, null, 2).replace(/</g, "&lt;") + '</pre></article>';
    }).catch(function (err) {
      statusEl.textContent = "Benchmark failed: " + err.message;
    });
  });

  sel.addEventListener("change", function () {
    var chosen = scenarios.find(function (x) { return x.id === sel.value; });
    if (chosen) {
      syncFormFromScenario(chosen);
      runPipeline();
    }
  });

  Promise.all([
    fetch("/api/health").then(function (r) { return r.json(); }),
    fetch("/api/scenarios").then(function (r) { return r.json(); })
  ]).then(function (res) {
    var health = res[0];
    var scData = res[1];
    pillsEl.innerHTML = (health.wrapped_packages || []).map(function (pkg) {
      return '<span class="tp-pill">' + pkg + '</span>';
    }).join("");
    scenarios = scData.scenarios || [];
    sel.innerHTML = scenarios.map(function (sc) {
      return '<option value="' + sc.id + '">' + sc.title + '</option>';
    }).join("");
    if (scenarios.length > 0) {
      syncFormFromScenario(scenarios[0]);
      runPipeline();
    }
  }).catch(function (err) {
    statusEl.textContent = "Initialization error: " + err.message;
  });
})();
</script>
</body>
</html>
"""


def _build_handler(engine: TrustPlaneEngine) -> type[BaseHTTPRequestHandler]:
    class TrustPlaneHandler(BaseHTTPRequestHandler):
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
            if path in ("/", "/index.html"):
                self._send_html(HTTPStatus.OK, _HTML_PAGE)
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
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": "Invalid Content-Length header."},
                )
                return
            raw_body = self.rfile.read(length) if length > 0 else b"{}"
            try:
                payload = json.loads(raw_body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": f"Invalid JSON payload: {exc}"},
                )
                return
            if not isinstance(payload, dict):
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": "JSON payload must be an object."},
                )
                return
            try:
                result = engine.run_workflow(payload)
            except (ValueError, KeyError, TypeError) as exc:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": str(exc)},
                )
                return
            except Exception as exc:  # noqa: BLE001
                self._send_json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"status": "error", "error": f"Internal workflow error: {exc}"},
                )
                return
            self._send_json(HTTPStatus.OK, result)

    return TrustPlaneHandler


def create_server(
    host: str = "127.0.0.1",
    port: int = 0,
    engine: TrustPlaneEngine | None = None,
) -> ThreadingHTTPServer:
    """Create a stdlib ThreadingHTTPServer serving TrustPlane's API and UI."""
    eng = engine or TrustPlaneEngine()
    return ThreadingHTTPServer((host, port), _build_handler(eng))
