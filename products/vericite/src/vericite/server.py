"""Stdlib ThreadingHTTPServer JSON API and interactive single-page UI for VeriCite."""

from __future__ import annotations

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from typing import Any
from urllib.parse import urlparse

from ._bootstrap import WRAPPED_PACKAGES
from .engine import VeriCiteEngine

_HTML_PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>VeriCite — Multi-Tenant Grounded Knowledge Engine</title>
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
      --on-rust: #fbf6ee;
      --espresso: #3a2e26;
      --on-espresso: #f3ede2;
      --peach-soft: #f5e6d3;
      --hold: #8b2e1f;
      --hold-wash: #f4e1d8;
      --focus: #2b2622;
      --font-display: Georgia, 'Times New Roman', serif;
      --font-body: Georgia, 'Times New Roman', serif;
      --font-label: system-ui, -apple-system, 'Segoe UI', sans-serif;
      --font-mono: ui-monospace, 'SFMono-Regular', Menlo, Consolas, monospace;
      --radius: 6px;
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
        --on-rust: #2b2622;
        --espresso: #30261f;
        --on-espresso: #f3ede2;
        --peach-soft: #46352a;
        --hold: #f2a08d;
        --hold-wash: #4a2a22;
        --focus: #f3ece1;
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
      --on-rust: #2b2622;
      --espresso: #30261f;
      --on-espresso: #f3ede2;
      --peach-soft: #46352a;
      --hold: #f2a08d;
      --hold-wash: #4a2a22;
      --focus: #f3ece1;
    }

    *, *::before, *::after {
      box-sizing: border-box;
    }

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
      border-bottom: 1px solid var(--line-strong);
      padding: 14px 16px;
    }

    .topbar-inner {
      max-width: 1180px;
      margin: 0 auto;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }

    .brand {
      display: flex;
      flex-direction: column;
      gap: 2px;
      min-width: 0;
    }

    .brand-eyebrow {
      font-family: var(--font-label);
      font-size: 11px;
      letter-spacing: 0.08em;
      text-transform: uppercase;
      color: var(--on-espresso);
      opacity: 0.85;
    }

    .brand-title {
      margin: 0;
      font-family: var(--font-display);
      font-size: 22px;
      font-weight: 700;
      line-height: 1.2;
    }

    .topbar-actions {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }

    .wrap {
      max-width: 1180px;
      margin: 0 auto;
      padding: 20px 16px 40px;
    }

    .badges {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin: 0 0 18px;
    }

    .badge {
      font-family: var(--font-label);
      font-size: 12px;
      font-weight: 600;
      padding: 4px 10px;
      border-radius: 999px;
      background: var(--peach-soft);
      color: var(--ink);
      border: 1px solid var(--line-strong);
    }

    .layout {
      display: grid;
      grid-template-columns: minmax(0, 380px) minmax(0, 1fr);
      gap: 18px;
      align-items: start;
    }

    @media (max-width: 860px) {
      .layout {
        grid-template-columns: minmax(0, 1fr);
      }
    }

    .panel {
      background: var(--paper);
      border: 1px solid var(--line);
      border-radius: var(--radius);
      padding: 16px;
      min-width: 0;
    }

    .panel h2 {
      margin: 0 0 12px;
      font-family: var(--font-display);
      font-size: 18px;
      color: var(--ink);
    }

    .field {
      margin-bottom: 12px;
    }

    .field label {
      display: block;
      font-family: var(--font-label);
      font-size: 12px;
      font-weight: 600;
      color: var(--muted);
      margin-bottom: 4px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }

    .field-row {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
    }

    select, input, textarea {
      width: 100%;
      max-width: 100%;
      background: var(--sand);
      color: var(--ink);
      border: 1px solid var(--line-strong);
      border-radius: 4px;
      padding: 8px 10px;
      font-family: var(--font-label);
      font-size: 14px;
    }

    textarea {
      font-family: var(--font-mono);
      font-size: 12px;
      resize: vertical;
    }

    button {
      font-family: var(--font-label);
      font-size: 13px;
      font-weight: 600;
      padding: 9px 14px;
      border-radius: 4px;
      cursor: pointer;
      border: 1px solid var(--line-strong);
      background: var(--sand);
      color: var(--ink);
      min-height: 40px;
    }

    button.primary {
      background: var(--rust);
      color: var(--on-rust);
      border-color: var(--rust-dark);
    }

    button.ghost {
      background: transparent;
      color: var(--on-espresso);
      border-color: var(--on-espresso);
    }

    button:focus-visible, select:focus-visible, input:focus-visible, textarea:focus-visible {
      outline: 2px solid var(--focus);
      outline-offset: 2px;
    }

    .btn-row {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: 10px;
    }

    .decision-banner {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      padding: 12px 14px;
      border-radius: var(--radius);
      background: var(--sand);
      border: 1px solid var(--line-strong);
      margin-bottom: 14px;
    }

    .decision-banner.block {
      background: var(--hold-wash);
      border-color: var(--hold);
    }

    .decision-pill {
      font-family: var(--font-label);
      font-size: 12px;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      padding: 4px 10px;
      border-radius: 999px;
      background: var(--rust);
      color: var(--on-rust);
    }

    .decision-banner.block .decision-pill {
      background: var(--hold);
      color: var(--on-rust);
    }

    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
      gap: 10px;
      margin-bottom: 16px;
    }

    .kpi {
      background: var(--sand);
      border: 1px solid var(--line);
      border-radius: var(--radius);
      padding: 10px 12px;
      min-width: 0;
    }

    .kpi-label {
      font-family: var(--font-label);
      font-size: 11px;
      text-transform: uppercase;
      color: var(--muted);
      letter-spacing: 0.04em;
    }

    .kpi-value {
      font-family: var(--font-display);
      font-size: 20px;
      font-weight: 700;
      color: var(--ink);
      margin-top: 2px;
      overflow-wrap: anywhere;
    }

    .stages-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 10px;
      margin-bottom: 16px;
    }

    .stage-card {
      background: var(--sand);
      border: 1px solid var(--line);
      border-radius: var(--radius);
      padding: 12px;
      min-width: 0;
    }

    .stage-card h3 {
      margin: 0 0 6px;
      font-family: var(--font-label);
      font-size: 13px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--rust);
    }

    .stage-meta {
      margin: 0;
      font-family: var(--font-label);
      font-size: 13px;
      color: var(--ink);
      overflow-wrap: anywhere;
    }

    pre.json-out {
      margin: 0;
      padding: 12px;
      background: var(--sand);
      border: 1px solid var(--line);
      border-radius: var(--radius);
      font-family: var(--font-mono);
      font-size: 12px;
      color: var(--ink);
      overflow-x: auto;
      max-height: 420px;
      white-space: pre-wrap;
      word-break: break-word;
    }

    .error-box {
      display: none;
      padding: 10px 12px;
      border-radius: var(--radius);
      background: var(--hold-wash);
      border: 1px solid var(--hold);
      color: var(--hold);
      font-family: var(--font-label);
      font-size: 13px;
      margin-bottom: 12px;
    }

    .muted-note {
      font-family: var(--font-label);
      font-size: 12px;
      color: var(--muted);
      margin: 4px 0 0;
    }
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <div class="brand">
        <span class="brand-eyebrow">Flagship Product &middot; Grounded Knowledge Plane</span>
        <h1 class="brand-title">VeriCite — Multi-Tenant Grounded Knowledge Engine</h1>
      </div>
      <div class="topbar-actions">
        <button type="button" class="ghost" id="bench-btn">Run Package Benchmark</button>
        <button type="button" class="ghost" id="theme-toggle">Toggle Theme</button>
      </div>
    </div>
  </header>

  <main class="wrap">
    <div class="badges" aria-label="Wrapped packages">
      <span class="badge">chunk-provenance</span>
      <span class="badge">hybrid-rag-eval</span>
      <span class="badge">context-budgeter</span>
      <span class="badge">citation-verifier</span>
      <span class="badge">lineage-guard</span>
    </div>

    <div class="layout">
      <section class="panel" aria-label="Workflow controls">
        <h2>Scenario &amp; Overrides</h2>
        <div class="field">
          <label for="scenario-select">Sample Scenario</label>
          <select id="scenario-select"></select>
          <p class="muted-note" id="scenario-desc"></p>
        </div>

        <div class="field-row">
          <div class="field">
            <label for="tenant-input">Tenant ID</label>
            <input id="tenant-input" type="text" value="acme-cloud">
          </div>
          <div class="field">
            <label for="window-input">Window Limit (tokens)</label>
            <input id="window-input" type="number" min="64" step="16" value="900">
          </div>
        </div>

        <div class="field-row">
          <div class="field">
            <label for="rrf-input">RRF k</label>
            <input id="rrf-input" type="number" min="1" step="5" value="60">
          </div>
          <div class="field">
            <label for="age-input">Max Lineage Age (hrs)</label>
            <input id="age-input" type="number" min="0" step="1" value="24">
          </div>
        </div>

        <div class="field">
          <label for="answer-input">Candidate Answer (with [S#] citations)</label>
          <textarea id="answer-input" rows="4"></textarea>
        </div>

        <div class="field">
          <label for="json-payload">Raw JSON Payload (optional override)</label>
          <textarea id="json-payload" rows="5"></textarea>
        </div>

        <div class="btn-row">
          <button type="button" class="primary" id="run-btn">Run 5-Stage Verification</button>
          <button type="button" id="sync-btn">Sync Form to JSON</button>
        </div>
      </section>

      <section class="panel" aria-label="Verification results">
        <h2>Pipeline Telemetry</h2>
        <div id="error-box" class="error-box" role="alert"></div>

        <div id="decision-banner" class="decision-banner">
          <div>
            <strong id="decision-title">Ready</strong>
            <div class="muted-note" id="decision-sub">Select a scenario and click Run.</div>
          </div>
          <span id="decision-pill" class="decision-pill">IDLE</span>
        </div>

        <div class="kpi-grid" id="kpi-grid"></div>
        <div class="stages-grid" id="stages-grid"></div>

        <h2>Structured JSON Output</h2>
        <pre class="json-out" id="json-out">{}</pre>
      </section>
    </div>
  </main>

  <script>
    (function () {
      const scenarioSelect = document.getElementById("scenario-select");
      const scenarioDesc = document.getElementById("scenario-desc");
      const tenantInput = document.getElementById("tenant-input");
      const windowInput = document.getElementById("window-input");
      const rrfInput = document.getElementById("rrf-input");
      const ageInput = document.getElementById("age-input");
      const answerInput = document.getElementById("answer-input");
      const jsonPayload = document.getElementById("json-payload");
      const runBtn = document.getElementById("run-btn");
      const syncBtn = document.getElementById("sync-btn");
      const benchBtn = document.getElementById("bench-btn");
      const themeToggle = document.getElementById("theme-toggle");
      const errorBox = document.getElementById("error-box");
      const decisionBanner = document.getElementById("decision-banner");
      const decisionTitle = document.getElementById("decision-title");
      const decisionSub = document.getElementById("decision-sub");
      const decisionPill = document.getElementById("decision-pill");
      const kpiGrid = document.getElementById("kpi-grid");
      const stagesGrid = document.getElementById("stages-grid");
      const jsonOut = document.getElementById("json-out");

      let scenarios = [];

      function showError(msg) {
        errorBox.textContent = msg;
        errorBox.style.display = "block";
      }

      function clearError() {
        errorBox.textContent = "";
        errorBox.style.display = "none";
      }

      function buildFormPayload() {
        return {
          scenario_id: scenarioSelect.value,
          tenant_id: tenantInput.value.trim(),
          window_limit: Number(windowInput.value),
          rrf_k: Number(rrfInput.value),
          max_age_hours: Number(ageInput.value),
          candidate_answer: answerInput.value.trim()
        };
      }

      function syncFormToJson() {
        jsonPayload.value = JSON.stringify(buildFormPayload(), null, 2);
      }

      function applyScenarioDefaults(scenarioId) {
        const sc = scenarios.find((s) => s.scenario_id === scenarioId);
        if (!sc) return;
        scenarioDesc.textContent = sc.description;
        tenantInput.value = sc.defaults.tenant_id;
        windowInput.value = sc.defaults.window_limit;
        rrfInput.value = sc.defaults.rrf_k;
        ageInput.value = sc.defaults.max_age_hours;
        answerInput.value = sc.defaults.candidate_answer;
        syncFormToJson();
      }

      function renderResult(data) {
        clearError();
        const summary = data.summary || {};
        const stages = data.stages || {};
        const decision = (data.decision || "ok").toLowerCase();

        decisionBanner.className = "decision-banner" + (decision === "block" ? " block" : "");
        decisionTitle.textContent = "Tenant: " + (data.tenant_id || "-") + " · Scenario: " + (data.scenario_id || "-");
        decisionSub.textContent = "Elapsed: " + (data.elapsed_ms || 0) + " ms · Root: " + String(summary.corpus_root || "").slice(0, 16);
        decisionPill.textContent = decision.toUpperCase();

        const kpis = [
          ["Grounded Ratio", summary.grounded_ratio],
          ["Hybrid NDCG@10", summary.hybrid_ndcg_at_10],
          ["Budget Util.", summary.budget_utilization],
          ["Evicted Items", summary.evicted_items],
          ["Contradictions", summary.contradiction_count],
          ["Lineage Allowed", String(summary.lineage_allowed)]
        ];
        kpiGrid.innerHTML = kpis.map(([k, v]) => (
          '<div class="kpi"><div class="kpi-label">' + k + '</div><div class="kpi-value">' + v + '</div></div>'
        )).join("");

        const cp = stages.chunk_provenance || {};
        const rag = stages.hybrid_rag_eval || {};
        const cb = stages.context_budgeter || {};
        const cv = stages.citation_verifier || {};
        const lg = stages.lineage_guard || {};

        const stageCards = [
          ["1. chunk-provenance", "Chunks: " + cp.active_chunk_count + " · Merkle proof: " + cp.sample_proof_verified + " · Valid: " + cp.all_lineages_valid],
          ["2. hybrid-rag-eval", "NDCG@10: " + rag.mean_ndcg_at_10 + " · MRR: " + rag.mean_mrr + " · RRF k=" + rag.rrf_k],
          ["3. context-budgeter", "Used: " + cb.used_tokens + "/" + cb.available_budget + " tok · Evicted: " + cb.evicted_count + " · Dropped: " + cb.dropped_count],
          ["4. citation-verifier", "Supported: " + cv.supported_count + "/" + cv.total_claims + " · Contradictions: " + cv.contradiction_finding_count],
          ["5. lineage-guard", "Status: " + lg.status + " · Slice age: " + lg.slice_age_hours + "h · Violations: " + lg.violation_count]
        ];
        stagesGrid.innerHTML = stageCards.map(([title, meta]) => (
          '<div class="stage-card"><h3>' + title + '</h3><p class="stage-meta">' + meta + '</p></div>'
        )).join("");

        jsonOut.textContent = JSON.stringify(data, null, 2);
      }

      async function runWorkflow() {
        clearError();
        let bodyObj;
        try {
          bodyObj = JSON.parse(jsonPayload.value);
        } catch (err) {
          showError("Invalid JSON in payload editor: " + err.message);
          return;
        }
        try {
          const resp = await fetch("/api/run", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(bodyObj)
          });
          const data = await resp.json();
          if (!resp.ok) {
            showError(data.error || ("HTTP " + resp.status));
            jsonOut.textContent = JSON.stringify(data, null, 2);
            return;
          }
          renderResult(data);
        } catch (err) {
          showError("Request failed: " + err.message);
        }
      }

      async function runBenchmark() {
        clearError();
        decisionPill.textContent = "BENCH";
        try {
          const resp = await fetch("/api/bench");
          const data = await resp.json();
          decisionTitle.textContent = "Package Benchmark Suite";
          const pkgCount = typeof data.packages_benchmarked === "number"
            ? data.packages_benchmarked
            : (data.packages_benchmarked || []).length;
          decisionSub.textContent = "Total elapsed: " + data.elapsed_ms + " ms across " + pkgCount + " packages";
          jsonOut.textContent = JSON.stringify(data, null, 2);
        } catch (err) {
          showError("Benchmark request failed: " + err.message);
        }
      }

      scenarioSelect.addEventListener("change", () => applyScenarioDefaults(scenarioSelect.value));
      [tenantInput, windowInput, rrfInput, ageInput, answerInput].forEach((el) => {
        el.addEventListener("input", syncFormToJson);
      });
      syncBtn.addEventListener("click", syncFormToJson);
      runBtn.addEventListener("click", runWorkflow);
      benchBtn.addEventListener("click", runBenchmark);

      themeToggle.addEventListener("click", () => {
        const root = document.documentElement;
        const current = root.getAttribute("data-theme");
        if (current === "dark") {
          root.setAttribute("data-theme", "light");
        } else if (current === "light") {
          root.setAttribute("data-theme", "dark");
        } else {
          const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
          root.setAttribute("data-theme", prefersDark ? "light" : "dark");
        }
      });

      fetch("/api/scenarios")
        .then((r) => r.json())
        .then((data) => {
          scenarios = data.scenarios || [];
          scenarioSelect.innerHTML = scenarios.map((s) => (
            '<option value="' + s.scenario_id + '">' + s.title + '</option>'
          )).join("");
          if (scenarios.length > 0) {
            applyScenarioDefaults(scenarios[0].scenario_id);
            runWorkflow();
          }
        })
        .catch((err) => showError("Failed to load scenarios: " + err.message));
    })();
  </script>
</body>
</html>
"""


def create_server(host: str = "127.0.0.1", port: int = 0) -> ThreadingHTTPServer:
    """Create a ThreadingHTTPServer serving the VeriCite UI and JSON APIs."""
    engine = VeriCiteEngine()

    class VeriCiteHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, indent=2, sort_keys=True, allow_nan=False).encode("utf-8")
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
                self._send_html(HTTPStatus.OK, _HTML_PAGE)
            elif path == "/api/health":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "status": "ok",
                        "product": engine.product_name,
                        "wrapped_packages": list(WRAPPED_PACKAGES),
                        "package_count": len(WRAPPED_PACKAGES),
                    },
                )
            elif path == "/api/scenarios":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "product": engine.product_name,
                        "scenarios": engine.list_scenarios(),
                    },
                )
            elif path == "/api/bench":
                self._send_json(HTTPStatus.OK, engine.run_benchmark())
            else:
                self._send_json(
                    HTTPStatus.NOT_FOUND,
                    {"error": f"Not found: {path}", "product": engine.product_name},
                )

        def do_POST(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path != "/api/run":
                self._send_json(
                    HTTPStatus.NOT_FOUND,
                    {"error": f"Not found: {path}", "product": engine.product_name},
                )
                return

            try:
                content_length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid Content-Length header."})
                return

            raw_body = self.rfile.read(max(0, content_length))
            if not raw_body.strip():
                payload: dict[str, Any] = {}
            else:
                def _reject_constant(token: str) -> Any:
                    raise ValueError(f"Non-standard JSON constant not allowed: {token}")

                try:
                    parsed = json.loads(
                        raw_body.decode("utf-8"),
                        parse_constant=_reject_constant,
                    )
                except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as exc:
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": f"Invalid JSON body: {exc}"},
                    )
                    return
                if not isinstance(parsed, dict):
                    self._send_json(
                        HTTPStatus.BAD_REQUEST,
                        {"error": "Request body must be a JSON object."},
                    )
                    return
                payload = parsed

            try:
                result = engine.run_workflow(payload)
            except (ValueError, KeyError, TypeError, OverflowError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            self._send_json(HTTPStatus.OK, result)

    return ThreadingHTTPServer((host, port), VeriCiteHandler)
