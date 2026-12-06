"""Stdlib ThreadingHTTPServer exposing AgentBox JSON APIs and interactive UI."""

from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

from ._bootstrap import WRAPPED_PACKAGES
from .engine import AgentBoxEngine

HTML_PAGE: str = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>AgentBox — Bounded Agent Runtime &amp; MCP Firewall</title>
  <style>
    :root {
      color-scheme: light;
      --page: #f3ede2;
      --paper: #fbf7f0;
      --sand: #ece4d5;
      --line: #d9cdba;
      --line-strong: #8f7d69;
      --control-border: #8f7d69;
      --ink: #2b2622;
      --muted: #5a5047;
      --rust: #9a4a22;
      --rust-dark: #6e3214;
      --espresso: #3a2e26;
      --on-espresso: #f3ede2;
      --on-espresso-muted: #e5dacb;
      --on-rust: #fbf6ee;
      --peach-soft: #f5e6d3;
      --hold: #8b2e1f;
      --hold-wash: #f4e1d8;
      --focus: #2b2622;
      --link: #9a4a22;
      --font-display: Georgia, 'Times New Roman', serif;
      --font-body: Georgia, serif;
      --font-label: system-ui, -apple-system, sans-serif;
      --font-mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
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
        --control-border: #dccfbe;
        --ink: #f3ece1;
        --muted: #dccfbe;
        --rust: #e3b98f;
        --rust-dark: #f0c9a0;
        --espresso: #30261f;
        --on-espresso: #f3ede2;
        --on-espresso-muted: #e5dacb;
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
      --control-border: #dccfbe;
      --ink: #f3ece1;
      --muted: #dccfbe;
      --rust: #e3b98f;
      --rust-dark: #f0c9a0;
      --espresso: #30261f;
      --on-espresso: #f3ede2;
      --on-espresso-muted: #e5dacb;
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
      max-width: 100%;
      overflow-x: hidden;
      background: var(--page);
      color: var(--ink);
      font-family: var(--font-body);
      line-height: 1.5;
    }
    header {
      background: var(--espresso);
      color: var(--on-espresso);
      border-bottom: 2px solid var(--line-strong);
      padding: 16px 20px;
    }
    .header-inner {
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
      font-size: 1.45rem;
      letter-spacing: -0.01em;
    }
    .brand p {
      margin: 2px 0 0;
      font-family: var(--font-label);
      font-size: 0.88rem;
      color: var(--on-espresso-muted);
    }
    .header-actions {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      align-items: center;
    }
    main {
      max-width: 1160px;
      margin: 0 auto;
      padding: 20px;
      display: grid;
      gap: 20px;
    }
    .pkg-strip {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }
    .badge {
      display: inline-block;
      padding: 4px 10px;
      border-radius: 999px;
      border: 1px solid var(--line-strong);
      background: var(--sand);
      color: var(--ink);
      font-family: var(--font-label);
      font-size: 0.78rem;
      font-weight: 600;
    }
    .panel {
      background: var(--paper);
      border: 1px solid var(--line);
      border-radius: var(--radius);
      padding: 18px;
      min-width: 0;
    }
    .panel h2 {
      margin: 0 0 12px;
      font-family: var(--font-display);
      font-size: 1.15rem;
    }
    .layout-grid {
      display: grid;
      grid-template-columns: minmax(0, 1fr) minmax(0, 1.25fr);
      gap: 20px;
    }
    @media (max-width: 860px) {
      .layout-grid {
        grid-template-columns: minmax(0, 1fr);
      }
    }
    .field-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
      margin-bottom: 12px;
    }
    @media (max-width: 540px) {
      .field-grid {
        grid-template-columns: minmax(0, 1fr);
      }
    }
    label {
      display: block;
      font-family: var(--font-label);
      font-size: 0.8rem;
      font-weight: 600;
      color: var(--muted);
      margin-bottom: 4px;
    }
    select, input[type="number"], input[type="text"], textarea {
      width: 100%;
      max-width: 100%;
      padding: 8px 10px;
      border: 1px solid var(--control-border);
      border-radius: var(--radius);
      background: var(--page);
      color: var(--ink);
      font-family: var(--font-label);
      font-size: 0.9rem;
    }
    textarea {
      font-family: var(--font-mono);
      font-size: 0.8rem;
      min-height: 120px;
      resize: vertical;
    }
    .checkbox-row {
      display: flex;
      align-items: center;
      gap: 8px;
      margin: 8px 0 12px;
      font-family: var(--font-label);
      font-size: 0.88rem;
    }
    .btn-row {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin-top: 12px;
    }
    button {
      cursor: pointer;
      padding: 9px 14px;
      border-radius: var(--radius);
      border: 1px solid var(--control-border);
      font-family: var(--font-label);
      font-size: 0.86rem;
      font-weight: 600;
      background: var(--sand);
      color: var(--ink);
    }
    button.primary {
      background: var(--rust);
      border-color: var(--rust);
      color: var(--on-rust);
    }
    button.primary:hover {
      background: var(--rust-dark);
    }
    button.theme-btn {
      background: transparent;
      color: var(--on-espresso);
      border-color: var(--on-espresso-muted);
    }
    button:focus-visible, select:focus-visible, input:focus-visible, textarea:focus-visible {
      outline: 2px solid var(--focus);
      outline-offset: 2px;
    }
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
      gap: 10px;
      margin-bottom: 14px;
    }
    .kpi-card {
      background: var(--sand);
      border: 1px solid var(--line);
      border-radius: var(--radius);
      padding: 10px 12px;
      min-width: 0;
    }
    .kpi-label {
      font-family: var(--font-label);
      font-size: 0.74rem;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--muted);
    }
    .kpi-value {
      font-family: var(--font-display);
      font-size: 1.25rem;
      font-weight: 700;
      margin-top: 2px;
      word-break: break-word;
    }
    .decision-pass {
      background: var(--peach-soft);
      border-color: var(--rust);
    }
    .decision-warn {
      background: var(--peach-soft);
      border-color: var(--line-strong);
    }
    .decision-block {
      background: var(--hold-wash);
      border-color: var(--hold);
      color: var(--hold);
    }
    .stage-list {
      display: grid;
      gap: 10px;
      margin-bottom: 14px;
    }
    .stage-item {
      border: 1px solid var(--line);
      border-radius: var(--radius);
      padding: 10px 12px;
      background: var(--page);
      font-family: var(--font-label);
      font-size: 0.85rem;
    }
    .stage-item strong {
      color: var(--rust);
    }
    pre {
      margin: 0;
      padding: 12px;
      border-radius: var(--radius);
      border: 1px solid var(--line);
      background: var(--sand);
      color: var(--ink);
      font-family: var(--font-mono);
      font-size: 0.78rem;
      overflow-x: auto;
      max-height: 360px;
      white-space: pre;
    }
    .status-note {
      font-family: var(--font-label);
      font-size: 0.84rem;
      color: var(--muted);
      margin: 6px 0 0;
    }
  </style>
</head>
<body>
  <header>
    <div class="header-inner">
      <div class="brand">
        <h1>AgentBox — Bounded Agent Runtime &amp; MCP Firewall</h1>
        <p>Contract linting, policy budgets, scoped MCP mediation, idempotent retries, and trajectory scoring.</p>
      </div>
      <div class="header-actions">
        <button id="themeToggle" class="theme-btn" type="button" aria-label="Toggle color theme">Toggle Theme</button>
      </div>
    </div>
  </header>

  <main>
    <div class="pkg-strip" aria-label="Wrapped packages">
      <span class="badge">tool-contract-lint</span>
      <span class="badge">agent-policy-box</span>
      <span class="badge">mcp-perm-proxy</span>
      <span class="badge">idempotent-runner</span>
      <span class="badge">trajectory-scorer</span>
    </div>

    <div class="layout-grid">
      <section class="panel" aria-labelledby="controls-heading">
        <h2 id="controls-heading">Scenario &amp; Firewall Controls</h2>
        <div>
          <label for="scenarioSelect">Sample Scenario</label>
          <select id="scenarioSelect"></select>
          <p id="scenarioDesc" class="status-note"></p>
        </div>

        <div class="field-grid" style="margin-top: 12px;">
          <div>
            <label for="maxCallsInput">MCP Max Calls</label>
            <input id="maxCallsInput" type="number" min="1" max="50" value="6" />
          </div>
          <div>
            <label for="transientInput">Transient Failures</label>
            <input id="transientInput" type="number" min="0" max="10" value="1" />
          </div>
        </div>

        <div>
          <label for="scopesInput">Granted MCP Scopes (comma-separated)</label>
          <input id="scopesInput" type="text" value="config:read, deploy:check, deploy:write" />
        </div>

        <div class="checkbox-row">
          <input id="approveWritesInput" type="checkbox" checked />
          <label for="approveWritesInput" style="margin: 0; color: var(--ink);">Approve write-mode tool calls</label>
        </div>

        <div>
          <label for="payloadEditor">Custom JSON Override Payload</label>
          <textarea id="payloadEditor" spellcheck="false"></textarea>
        </div>

        <div class="btn-row">
          <button id="runBtn" class="primary" type="button">Run Firewall Pipeline</button>
          <button id="benchBtn" type="button">Run 5-Package Benchmark</button>
        </div>
        <p id="statusLine" class="status-note">Ready.</p>
      </section>

      <section class="panel" aria-labelledby="results-heading">
        <h2 id="results-heading">Stage-by-Stage Runtime Verdict</h2>
        <div id="kpiGrid" class="kpi-grid"></div>
        <div id="stageList" class="stage-list"></div>
        <label for="jsonOutput">Structured JSON Output</label>
        <pre id="jsonOutput">{}</pre>
      </section>
    </div>
  </main>

  <script>
    (function () {
      const root = document.documentElement;
      const themeToggle = document.getElementById("themeToggle");
      const scenarioSelect = document.getElementById("scenarioSelect");
      const scenarioDesc = document.getElementById("scenarioDesc");
      const maxCallsInput = document.getElementById("maxCallsInput");
      const transientInput = document.getElementById("transientInput");
      const scopesInput = document.getElementById("scopesInput");
      const approveWritesInput = document.getElementById("approveWritesInput");
      const payloadEditor = document.getElementById("payloadEditor");
      const runBtn = document.getElementById("runBtn");
      const benchBtn = document.getElementById("benchBtn");
      const statusLine = document.getElementById("statusLine");
      const kpiGrid = document.getElementById("kpiGrid");
      const stageList = document.getElementById("stageList");
      const jsonOutput = document.getElementById("jsonOutput");

      let scenarios = [];

      themeToggle.addEventListener("click", function () {
        const current = root.getAttribute("data-theme");
        const prefersDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
        if (current === "dark" || (!current && prefersDark)) {
          root.setAttribute("data-theme", "light");
        } else {
          root.setAttribute("data-theme", "dark");
        }
      });

      function syncEditorFromControls() {
        const scopes = scopesInput.value
          .split(",")
          .map(function (s) { return s.trim(); })
          .filter(Boolean);
        const payload = {
          scenario_id: scenarioSelect.value,
          max_calls: Number(maxCallsInput.value) || 1,
          transient_failures: Number(transientInput.value) || 0,
          approve_writes: Boolean(approveWritesInput.checked),
          granted_scopes: scopes
        };
        payloadEditor.value = JSON.stringify(payload, null, 2);
      }

      function applyScenarioToControls(id) {
        const found = scenarios.find(function (s) { return s.id === id; });
        if (!found) return;
        scenarioDesc.textContent = found.description || "";
        maxCallsInput.value = found.mcp && found.mcp.max_calls ? found.mcp.max_calls : 6;
        transientInput.value = found.runner && typeof found.runner.transient_failures === "number" ? found.runner.transient_failures : 0;
        scopesInput.value = (found.mcp && found.mcp.granted_scopes ? found.mcp.granted_scopes : []).join(", ");
        approveWritesInput.checked = Boolean(found.policy && found.policy.approve_writes);
        syncEditorFromControls();
      }

      function renderResult(data) {
        jsonOutput.textContent = JSON.stringify(data, null, 2);
        const summary = data.summary || {};
        const decision = String(data.decision || summary.decision || "ok");
        const decisionClass = decision === "pass" ? "decision-pass" : (decision === "warn" ? "decision-warn" : "decision-block");

        const kpis = [
          { label: "Decision", value: decision.toUpperCase(), cls: decisionClass },
          { label: "Contracts", value: summary.contracts_passed ? "PASS" : "FAIL", cls: "" },
          { label: "Policy Denied", value: String(summary.policy_denied ?? 0), cls: "" },
          { label: "MCP Denied", value: String(summary.mcp_denied ?? 0), cls: "" },
          { label: "Retries / Cache", value: String(summary.total_retries ?? 0) + " / " + String(summary.cache_hits ?? 0), cls: "" },
          { label: "Trajectory", value: String(summary.trajectory_score ?? "-") + " (" + String(summary.trajectory_grade ?? "-") + ")", cls: "" }
        ];

        kpiGrid.innerHTML = "";
        kpis.forEach(function (item) {
          const card = document.createElement("div");
          card.className = "kpi-card " + item.cls;
          card.innerHTML = '<div class="kpi-label"></div><div class="kpi-value"></div>';
          card.querySelector(".kpi-label").textContent = item.label;
          card.querySelector(".kpi-value").textContent = item.value;
          kpiGrid.appendChild(card);
        });

        stageList.innerHTML = "";
        const stages = data.stages || {};
        const entries = [
          ["1. tool-contract-lint", stages.tool_contract_lint ? (stages.tool_contract_lint.passed_tools + "/" + stages.tool_contract_lint.total_tools + " passed, Draft 2020-12: " + stages.tool_contract_lint.draft2020_compatible) : "n/a"],
          ["2. agent-policy-box", stages.agent_policy_box ? ("allowed=" + stages.agent_policy_box.allowed_count + ", denied=" + stages.agent_policy_box.denied_count + ", rate_limited=" + stages.agent_policy_box.rate_limited_count) : "n/a"],
          ["3. mcp-perm-proxy", stages.mcp_perm_proxy ? ("allowed=" + stages.mcp_perm_proxy.allowed_count + ", denied=" + stages.mcp_perm_proxy.denied_count + ", redactions=" + stages.mcp_perm_proxy.redactions_count) : "n/a"],
          ["4. idempotent-runner", stages.idempotent_runner ? ("executed=" + stages.idempotent_runner.executed_calls + ", retries=" + stages.idempotent_runner.total_retries + ", cache_hits=" + stages.idempotent_runner.cache_hits) : "n/a"],
          ["5. trajectory-scorer", stages.trajectory_scorer ? ("score=" + stages.trajectory_scorer.overall_score + ", end_state=" + stages.trajectory_scorer.end_state_passed + ", waste=" + stages.trajectory_scorer.waste_ratio) : "n/a"]
        ];
        entries.forEach(function (pair) {
          const row = document.createElement("div");
          row.className = "stage-item";
          const strong = document.createElement("strong");
          strong.textContent = pair[0] + ": ";
          row.appendChild(strong);
          row.appendChild(document.createTextNode(pair[1]));
          stageList.appendChild(row);
        });
      }

      async function runWorkflow() {
        statusLine.textContent = "Running 5-stage firewall pipeline...";
        try {
          const payload = JSON.parse(payloadEditor.value);
          const resp = await fetch("/api/run", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(payload)
          });
          const data = await resp.json();
          if (!resp.ok) {
            statusLine.textContent = "Error (" + resp.status + "): " + (data.error || "Invalid request");
            jsonOutput.textContent = JSON.stringify(data, null, 2);
            return;
          }
          renderResult(data);
          statusLine.textContent = "Completed scenario " + data.scenario_id + " -> " + String(data.decision).toUpperCase();
        } catch (err) {
          statusLine.textContent = "Request failed: " + String(err);
        }
      }

      async function runBench() {
        statusLine.textContent = "Running 5-package benchmark suite...";
        try {
          const resp = await fetch("/api/bench");
          const data = await resp.json();
          jsonOutput.textContent = JSON.stringify(data, null, 2);
          statusLine.textContent = "Benchmark finished in " + data.elapsed_ms + " ms across " + (data.packages_benchmarked ?? data.package_count ?? 0) + " packages.";
        } catch (err) {
          statusLine.textContent = "Benchmark failed: " + String(err);
        }
      }

      scenarioSelect.addEventListener("change", function () {
        applyScenarioToControls(scenarioSelect.value);
      });
      maxCallsInput.addEventListener("input", syncEditorFromControls);
      transientInput.addEventListener("input", syncEditorFromControls);
      scopesInput.addEventListener("input", syncEditorFromControls);
      approveWritesInput.addEventListener("change", syncEditorFromControls);
      runBtn.addEventListener("click", runWorkflow);
      benchBtn.addEventListener("click", runBench);

      fetch("/api/scenarios")
        .then(function (r) { return r.json(); })
        .then(function (data) {
          scenarios = data.scenarios || [];
          scenarioSelect.innerHTML = "";
          scenarios.forEach(function (s) {
            const opt = document.createElement("option");
            opt.value = s.id;
            opt.textContent = s.title || s.id;
            scenarioSelect.appendChild(opt);
          });
          if (scenarios.length > 0) {
            applyScenarioToControls(scenarios[0].id);
            runWorkflow();
          }
        })
        .catch(function (err) {
          statusLine.textContent = "Failed to load scenarios: " + String(err);
        });
    })();
  </script>
</body>
</html>
"""


def _make_handler(engine: AgentBoxEngine) -> type[BaseHTTPRequestHandler]:
    class AgentBoxHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, indent=2, sort_keys=True).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _send_html(self, status: int, html: str) -> None:
            body = html.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path in ("/", "/index.html"):
                self._send_html(HTTPStatus.OK, HTML_PAGE)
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

            length_header = self.headers.get("Content-Length", "0")
            try:
                content_length = int(length_header)
            except ValueError:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": "Invalid Content-Length header"},
                )
                return

            if content_length < 0 or content_length > 1_048_576:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": "Payload size out of bounds"},
                )
                return

            raw = self.rfile.read(content_length) if content_length > 0 else b"{}"
            try:
                payload = json.loads(raw.decode("utf-8")) if raw.strip() else {}
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": f"Invalid JSON payload: {exc}"},
                )
                return

            if not isinstance(payload, dict):
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": "Request body must be a JSON object"},
                )
                return

            try:
                result = engine.run_workflow(payload)
            except (ValueError, TypeError, KeyError, OverflowError) as exc:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": str(exc)},
                )
                return

            self._send_json(HTTPStatus.OK, result)

    return AgentBoxHandler


def create_server(
    host: str = "127.0.0.1",
    port: int = 0,
    *,
    engine: AgentBoxEngine | None = None,
) -> ThreadingHTTPServer:
    """Create a stdlib ThreadingHTTPServer serving the AgentBox API and UI."""
    active_engine = engine or AgentBoxEngine()
    handler_cls = _make_handler(active_engine)
    return ThreadingHTTPServer((host, port), handler_cls)
