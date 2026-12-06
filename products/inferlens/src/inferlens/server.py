"""Stdlib ThreadingHTTPServer exposing InferLens interactive UI and JSON APIs."""

from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

from ._bootstrap import WRAPPED_PACKAGES
from .engine import ProductEngine

UI_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>InferLens — Serving Capacity, KV-Cache &amp; Cost Control Plane</title>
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
}
@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    color-scheme: dark;
    --page: #3b2f28;
    --paper: #46382f;
    --sand: #30261f;
    --line: #655346;
    --line-strong: #9f8a77;
    --ink: #f3ece1;
    --muted: #dccfbe;
    --rust: #e3b98f;
    --peach-soft: #574539;
    --espresso: #261d17;
    --on-espresso: #f3ece1;
  }
}
:root[data-theme="dark"] {
  color-scheme: dark;
  --page: #3b2f28;
  --paper: #46382f;
  --sand: #30261f;
  --line: #655346;
  --line-strong: #9f8a77;
  --ink: #f3ece1;
  --muted: #dccfbe;
  --rust: #e3b98f;
  --peach-soft: #574539;
  --espresso: #261d17;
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
  font-family: ui-serif, Georgia, Cambria, "Times New Roman", serif;
  line-height: 1.5;
}
header {
  background: var(--espresso);
  color: var(--on-espresso);
  border-bottom: 1px solid var(--line-strong);
  padding: 1rem 1.25rem;
}
.bar {
  max-width: 1180px;
  margin: 0 auto;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 0.75rem;
}
.brand {
  font-size: 1.2rem;
  font-weight: 700;
  letter-spacing: 0.02em;
}
.sub {
  font-size: 0.88rem;
  opacity: 0.88;
}
main {
  max-width: 1180px;
  margin: 0 auto;
  padding: 1.25rem;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 1rem;
}
.grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1.35fr);
  gap: 1rem;
  align-items: start;
  min-width: 0;
  max-width: 100%;
}
@media (max-width: 860px) {
  .grid { grid-template-columns: minmax(0, 1fr); }
}
.card {
  background: var(--paper);
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 1rem 1.1rem;
  min-width: 0;
  max-width: 100%;
}
.card h2 {
  margin: 0 0 0.65rem 0;
  font-size: 1.05rem;
  color: var(--ink);
}
.pills {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
  margin-bottom: 0.75rem;
}
.pill {
  background: var(--peach-soft);
  color: var(--ink);
  border: 1px solid var(--line);
  border-radius: 999px;
  padding: 0.2rem 0.65rem;
  font-size: 0.78rem;
  font-family: ui-sans-serif, system-ui, -apple-system, sans-serif;
}
label {
  display: block;
  font-family: ui-sans-serif, system-ui, -apple-system, sans-serif;
  font-size: 0.82rem;
  color: var(--muted);
  margin: 0.5rem 0 0.25rem;
}
select, input, textarea {
  width: 100%;
  background: var(--sand);
  color: var(--ink);
  border: 1px solid var(--line-strong);
  border-radius: 6px;
  padding: 0.5rem 0.65rem;
  font-size: 0.9rem;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}
textarea { min-height: 150px; resize: vertical; }
.controls-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0.6rem;
  min-width: 0;
  max-width: 100%;
}
.controls-row > div {
  min-width: 0;
}
@media (max-width: 540px) {
  .controls-row { grid-template-columns: minmax(0, 1fr); }
}
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.55rem;
  margin-top: 0.85rem;
}
button {
  cursor: pointer;
  border-radius: 6px;
  padding: 0.55rem 0.95rem;
  font-size: 0.88rem;
  font-family: ui-sans-serif, system-ui, -apple-system, sans-serif;
  border: 1px solid var(--line-strong);
  background: var(--sand);
  color: var(--ink);
}
button.primary {
  background: var(--rust);
  color: var(--on-espresso);
  border-color: var(--rust);
}
.theme-btn {
  background: transparent;
  color: var(--on-espresso);
  border-color: var(--line-strong);
}
.kpis {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 0.65rem;
  margin-bottom: 0.9rem;
  min-width: 0;
  max-width: 100%;
}
@media (max-width: 640px) {
  .kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
.kpi {
  background: var(--sand);
  border: 1px solid var(--line);
  border-radius: 6px;
  padding: 0.6rem 0.7rem;
  min-width: 0;
  max-width: 100%;
}
.kpi .label {
  font-size: 0.74rem;
  color: var(--muted);
  font-family: ui-sans-serif, system-ui, -apple-system, sans-serif;
}
.kpi .val {
  font-size: 1.05rem;
  font-weight: 700;
  color: var(--ink);
  word-break: break-word;
}
.stages {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 0.65rem;
  min-width: 0;
  max-width: 100%;
}
.stage {
  background: var(--sand);
  border: 1px solid var(--line);
  border-radius: 6px;
  padding: 0.7rem 0.85rem;
  min-width: 0;
  max-width: 100%;
}
.stage h3 {
  margin: 0 0 0.35rem 0;
  font-size: 0.92rem;
  color: var(--rust);
  font-family: ui-sans-serif, system-ui, -apple-system, sans-serif;
}
pre {
  margin: 0;
  max-width: 100%;
  overflow-x: auto;
  box-sizing: border-box;
  background: var(--paper);
  border: 1px solid var(--line);
  border-radius: 6px;
  padding: 0.65rem;
  font-size: 0.78rem;
  color: var(--ink);
}
.status {
  font-family: ui-sans-serif, system-ui, -apple-system, sans-serif;
  font-size: 0.84rem;
  color: var(--muted);
  margin-bottom: 0.5rem;
}
</style>
</head>
<body>
<header>
  <div class="bar">
    <div>
      <div class="brand">InferLens Control Plane</div>
      <div class="sub">KV-Cache Planning · Batch SLO Simulation · Quantization · Resilient Routing · Unit Economics</div>
    </div>
    <button type="button" class="theme-btn" id="theme-toggle">Toggle Theme</button>
  </div>
</header>
<main>
  <section class="card">
    <div class="pills">
      <span class="pill">kv-cache-planner</span>
      <span class="pill">batch-slo-sim</span>
      <span class="pill">quant-tradeoff-lab</span>
      <span class="pill">routing-fallback-sim</span>
      <span class="pill">serving-cost-model</span>
    </div>
    <div class="status" id="status-line">Ready. Select a scenario or override parameters and run the 5-stage pipeline.</div>
  </section>
  <section class="grid">
    <div class="card">
      <h2>Scenario &amp; Parameter Overrides</h2>
      <label for="scenario-select">Preset Scenario</label>
      <select id="scenario-select"></select>
      <div class="controls-row">
        <div>
          <label for="inp-batch">Batch Size</label>
          <input id="inp-batch" type="number" min="1" value="24">
        </div>
        <div>
          <label for="inp-rps">Arrival Rate (RPS)</label>
          <input id="inp-rps" type="number" min="0.5" step="0.5" value="6">
        </div>
        <div>
          <label for="inp-precision">KV Precision</label>
          <select id="inp-precision">
            <option value="fp8">fp8</option>
            <option value="bf16">bf16</option>
            <option value="fp16">fp16</option>
            <option value="int8">int8</option>
            <option value="int4">int4</option>
          </select>
        </div>
        <div>
          <label for="inp-strategy">Routing Strategy</label>
          <select id="inp-strategy">
            <option value="slo_balanced">slo_balanced</option>
            <option value="quality_first">quality_first</option>
            <option value="cost_first">cost_first</option>
          </select>
        </div>
      </div>
      <label for="payload-json">JSON Request Payload (sent to POST /api/run)</label>
      <textarea id="payload-json"></textarea>
      <div class="actions">
        <button type="button" class="primary" id="run-btn">Run 5-Stage Pipeline</button>
        <button type="button" id="bench-btn">Run Benchmark</button>
      </div>
    </div>
    <div class="card">
      <h2>Control Plane Verdict &amp; Stage Outputs</h2>
      <div class="kpis" id="kpi-grid"></div>
      <div class="stages" id="stage-list"></div>
    </div>
  </section>
</main>
<script>
const rootEl = document.documentElement;
document.getElementById('theme-toggle').addEventListener('click', () => {
  const cur = rootEl.getAttribute('data-theme');
  rootEl.setAttribute('data-theme', cur === 'dark' ? 'light' : 'dark');
});

const scenarioSel = document.getElementById('scenario-select');
const payloadBox = document.getElementById('payload-json');
const statusLine = document.getElementById('status-line');
const kpiGrid = document.getElementById('kpi-grid');
const stageList = document.getElementById('stage-list');
const inpBatch = document.getElementById('inp-batch');
const inpRps = document.getElementById('inp-rps');
const inpPrecision = document.getElementById('inp-precision');
const inpStrategy = document.getElementById('inp-strategy');

let scenarios = [];

function syncPayloadFromControls() {
  const payload = {
    scenario_id: scenarioSel.value,
    batch_size: Number(inpBatch.value),
    arrival_rate_rps: Number(inpRps.value),
    precision: inpPrecision.value,
    strategy: inpStrategy.value
  };
  payloadBox.value = JSON.stringify(payload, null, 2);
}

function loadScenarioIntoControls(id) {
  const sc = scenarios.find(s => s.id === id) || scenarios[0];
  if (!sc) return;
  inpBatch.value = sc.kv_cache.batch_size;
  inpRps.value = sc.batch_slo.arrival_rate_rps;
  inpPrecision.value = sc.kv_cache.precision;
  inpStrategy.value = sc.routing.strategy;
  syncPayloadFromControls();
}

function renderWorkflowResult(data) {
  const s = data.summary || {};
  const cards = [
    ['Decision', String(data.decision || '').toUpperCase()],
    ['KV / Rank (GiB)', s.kv_per_rank_gib != null ? Number(s.kv_per_rank_gib).toFixed(2) : 'n/a'],
    ['Colocated TTFT p95', s.colocated_ttft_p95_ms != null ? Number(s.colocated_ttft_p95_ms).toFixed(1) + ' ms' : 'n/a'],
    ['Quant Selected', s.selected_quant_config || 'n/a'],
    ['Routing Success', s.routing_success_rate != null ? (Number(s.routing_success_rate) * 100).toFixed(1) + '%' : 'n/a'],
    ['Self-Hosted / Mo', s.monthly_self_hosted_cost_usd != null ? '$' + Number(s.monthly_self_hosted_cost_usd).toFixed(0) : 'n/a']
  ];
  kpiGrid.innerHTML = cards.map(([k, v]) =>
    '<div class="kpi"><div class="label">' + k + '</div><div class="val">' + v + '</div></div>'
  ).join('');

  const stages = data.stages || {};
  stageList.innerHTML = Object.entries(stages).map(([pkg, val]) => {
    const compact = JSON.stringify(val, null, 2).slice(0, 1400);
    return '<div class="stage"><h3>' + pkg + '</h3><pre>' + compact.replace(/</g, '&lt;') + '</pre></div>';
  }).join('');
}

async function runPipeline() {
  statusLine.textContent = 'Running 5-stage InferLens pipeline...';
  try {
    const body = JSON.parse(payloadBox.value);
    const resp = await fetch('/api/run', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(body)
    });
    const data = await resp.json();
    if (!resp.ok) {
      statusLine.textContent = 'Error (' + resp.status + '): ' + (data.error || 'Request failed');
      return;
    }
    statusLine.textContent = 'Completed scenario "' + data.scenario_name + '" -> decision: ' + data.decision.toUpperCase();
    renderWorkflowResult(data);
  } catch (err) {
    statusLine.textContent = 'Invalid JSON or network error: ' + err.message;
  }
}

async function runBench() {
  statusLine.textContent = 'Running 5-package benchmark suite...';
  const resp = await fetch('/api/bench');
  const data = await resp.json();
  statusLine.textContent = 'Benchmarked ' + data.packages_benchmarked + ' packages in ' + data.elapsed_ms + ' ms.';
  stageList.innerHTML = '<div class="stage"><h3>Benchmark Results</h3><pre>' +
    JSON.stringify(data, null, 2).replace(/</g, '&lt;') + '</pre></div>';
}

[inpBatch, inpRps, inpPrecision, inpStrategy].forEach(el => el.addEventListener('change', syncPayloadFromControls));
scenarioSel.addEventListener('change', () => loadScenarioIntoControls(scenarioSel.value));
document.getElementById('run-btn').addEventListener('click', runPipeline);
document.getElementById('bench-btn').addEventListener('click', runBench);

fetch('/api/scenarios').then(r => r.json()).then(d => {
  scenarios = d.scenarios || [];
  scenarioSel.innerHTML = scenarios.map(s =>
    '<option value="' + s.id + '">' + s.name + '</option>'
  ).join('');
  if (scenarios.length) {
    loadScenarioIntoControls(scenarios[0].id);
    runPipeline();
  }
});
</script>
</body>
</html>
"""


def _build_handler(engine: ProductEngine) -> type[BaseHTTPRequestHandler]:
    class InferLensHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            encoded = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def _send_html(self, status: int, html: str) -> None:
            encoded = html.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path in ("/", "/index.html"):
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
            self._send_json(HTTPStatus.NOT_FOUND, {"status": "error", "error": f"Unknown path: {path}"})

        def do_POST(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path != "/api/run":
                self._send_json(HTTPStatus.NOT_FOUND, {"status": "error", "error": f"Unknown path: {path}"})
                return
            try:
                content_length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(HTTPStatus.BAD_REQUEST, {"status": "error", "error": "Invalid Content-Length"})
                return
            raw_body = self.rfile.read(content_length) if content_length > 0 else b"{}"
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
                    {"status": "error", "error": "JSON body must be an object"},
                )
                return
            try:
                result = engine.run_workflow(payload)
            except (ValueError, KeyError, TypeError) as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"status": "error", "error": str(exc)})
                return
            except Exception as exc:
                self._send_json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"status": "error", "error": f"Internal server error: {exc}"},
                )
                return
            self._send_json(HTTPStatus.OK, result)

    return InferLensHandler


def create_server(host: str = "127.0.0.1", port: int = 0) -> ThreadingHTTPServer:
    """Create a stdlib ThreadingHTTPServer serving InferLens UI and JSON endpoints."""
    engine = ProductEngine()
    handler_cls = _build_handler(engine)
    return ThreadingHTTPServer((host, port), handler_cls)
