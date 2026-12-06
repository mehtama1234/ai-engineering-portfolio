"""Stdlib ThreadingHTTPServer and interactive light/dark UI for DataForge."""

from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

from ._bootstrap import WRAPPED_PACKAGES
from .engine import DataForgeEngine

INDEX_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>DataForge — Post-Training Data Hygiene &amp; Ablation Workbench</title>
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
  --peach-soft: #f5e6d3;
  --hold: #8b2e1f;
  --hold-wash: #f4e1d8;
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
    --espresso: #30261f;
    --on-espresso: #f3ede2;
    --peach-soft: #46352a;
    --hold: #f2a08d;
    --hold-wash: #4a2a22;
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
  --peach-soft: #46352a;
  --hold: #f2a08d;
  --hold-wash: #4a2a22;
}
*, *::before, *::after { box-sizing: border-box; }
html, body {
  margin: 0;
  padding: 0;
  max-width: 100%;
  overflow-x: clip;
  background: var(--page);
  color: var(--ink);
  font-family: Georgia, "Times New Roman", serif;
  line-height: 1.5;
}
header {
  background: var(--espresso);
  color: var(--on-espresso);
  border-bottom: 2px solid var(--line-strong);
  padding: 14px 20px;
}
.bar {
  max-width: 1180px;
  margin: 0 auto;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.brand {
  font-size: 1.15rem;
  font-weight: 700;
  letter-spacing: 0.02em;
}
.subtitle {
  font-family: system-ui, -apple-system, sans-serif;
  font-size: 0.85rem;
  opacity: 0.88;
}
.theme-btn {
  background: transparent;
  color: var(--on-espresso);
  border: 1px solid var(--on-espresso);
  border-radius: 999px;
  padding: 6px 14px;
  font-family: system-ui, sans-serif;
  font-size: 0.82rem;
  cursor: pointer;
}
main {
  max-width: 1180px;
  margin: 0 auto;
  padding: 20px 16px 40px;
}
.badges {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 18px;
}
.badge {
  background: var(--peach-soft);
  color: var(--ink);
  border: 1px solid var(--line-strong);
  border-radius: 999px;
  padding: 3px 10px;
  font-family: system-ui, sans-serif;
  font-size: 0.78rem;
  font-weight: 600;
}
.layout {
  display: grid;
  grid-template-columns: minmax(0, 360px) minmax(0, 1fr);
  gap: 18px;
  align-items: start;
}
@media (max-width: 860px) {
  .layout { grid-template-columns: minmax(0, 1fr); }
}
.panel {
  background: var(--paper);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 16px;
}
.panel h2 {
  margin: 0 0 12px;
  font-size: 1.05rem;
  border-bottom: 1px solid var(--line);
  padding-bottom: 6px;
}
label {
  display: block;
  font-family: system-ui, sans-serif;
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--muted);
  margin: 10px 0 4px;
}
select, input, textarea {
  width: 100%;
  background: var(--sand);
  color: var(--ink);
  border: 1px solid var(--line-strong);
  border-radius: 4px;
  padding: 8px 10px;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.84rem;
}
textarea {
  min-height: 120px;
  resize: vertical;
}
.param-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}
.actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 14px;
}
button.primary {
  background: var(--rust);
  color: var(--on-espresso);
  border: 1px solid var(--rust-dark);
  border-radius: 4px;
  padding: 9px 16px;
  font-family: system-ui, sans-serif;
  font-weight: 600;
  cursor: pointer;
}
button.secondary {
  background: var(--sand);
  color: var(--ink);
  border: 1px solid var(--line-strong);
  border-radius: 4px;
  padding: 9px 14px;
  font-family: system-ui, sans-serif;
  font-weight: 600;
  cursor: pointer;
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
  border-radius: var(--radius);
  padding: 10px 12px;
}
.kpi-label {
  font-family: system-ui, sans-serif;
  font-size: 0.74rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--muted);
}
.kpi-val {
  font-size: 1.15rem;
  font-weight: 700;
  margin-top: 2px;
  word-break: break-word;
}
.decision-pass { border-left: 4px solid var(--rust); }
.decision-warn { border-left: 4px solid var(--line-strong); }
.decision-block { border-left: 4px solid var(--hold); background: var(--hold-wash); }
.stage-list {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 12px;
}
.stage-card {
  background: var(--sand);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 12px;
}
.stage-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}
.stage-title {
  font-weight: 700;
  font-size: 0.96rem;
}
.pill {
  font-family: system-ui, sans-serif;
  font-size: 0.74rem;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 999px;
  border: 1px solid var(--line-strong);
  background: var(--paper);
}
pre {
  margin: 8px 0 0;
  padding: 10px;
  background: var(--paper);
  border: 1px solid var(--line);
  border-radius: 4px;
  overflow-x: auto;
  font-size: 0.78rem;
  line-height: 1.4;
}
.error-box {
  background: var(--hold-wash);
  color: var(--hold);
  border: 1px solid var(--hold);
  border-radius: 4px;
  padding: 10px;
  margin-bottom: 12px;
  font-family: system-ui, sans-serif;
  font-size: 0.86rem;
  display: none;
}
</style>
</head>
<body>
<header>
  <div class="bar">
    <div>
      <div class="brand">DataForge</div>
      <div class="subtitle">Post-Training Data Hygiene &amp; Ablation Workbench</div>
    </div>
    <button type="button" class="theme-btn" id="theme-toggle">Toggle Theme</button>
  </div>
</header>
<main>
  <div class="badges" aria-label="Wrapped packages">
    <span class="badge">pref-pair-auditor</span>
    <span class="badge">synth-data-filter</span>
    <span class="badge">leakage-detector</span>
    <span class="badge">dpo-rlhf-sim</span>
    <span class="badge">ablation-ledger</span>
  </div>
  <div class="layout">
    <section class="panel" aria-label="Workflow Controls">
      <h2>Scenario &amp; Parameters</h2>
      <label for="scenario-select">Sample Scenario</label>
      <select id="scenario-select"></select>
      <p id="scenario-desc" style="font-size:0.86rem;color:var(--muted);margin:8px 0 4px;"></p>

      <div class="param-grid">
        <div>
          <label for="param-beta">DPO Beta</label>
          <input id="param-beta" type="number" step="0.01" min="0.01" max="2.0" value="0.25">
        </div>
        <div>
          <label for="param-lr">Learning Rate</label>
          <input id="param-lr" type="number" step="0.05" min="0.01" max="2.0" value="0.22">
        </div>
        <div>
          <label for="param-jaccard">Jaccard Threshold</label>
          <input id="param-jaccard" type="number" step="0.02" min="0.1" max="1.0" value="0.72">
        </div>
        <div>
          <label for="param-contam">Max Contamination</label>
          <input id="param-contam" type="number" step="0.02" min="0.0" max="1.0" value="0.10">
        </div>
      </div>

      <label for="param-landscape">Reward Landscape</label>
      <select id="param-landscape">
        <option value="clean">clean</option>
        <option value="noisy_preferences">noisy_preferences</option>
        <option value="length_bias_hacking">length_bias_hacking</option>
        <option value="adversarial_overopt">adversarial_overopt</option>
      </select>

      <label for="json-overrides">Optional JSON Payload Overrides</label>
      <textarea id="json-overrides" spellcheck="false">{}</textarea>

      <div class="actions">
        <button type="button" class="primary" id="run-btn">Run Pipeline</button>
        <button type="button" class="secondary" id="bench-btn">Run Benchmark</button>
      </div>
    </section>

    <section class="panel" aria-label="Pipeline Results">
      <h2>Stage-by-Stage Audit Output</h2>
      <div id="error-box" class="error-box" role="alert"></div>
      <div id="kpi-grid" class="kpi-grid"></div>
      <div id="stage-list" class="stage-list"></div>
    </section>
  </div>
</main>
<script>
(function () {
  var root = document.documentElement;
  var themeBtn = document.getElementById("theme-toggle");
  themeBtn.addEventListener("click", function () {
    var cur = root.getAttribute("data-theme");
    root.setAttribute("data-theme", cur === "dark" ? "light" : "dark");
  });

  var scenarios = [];
  var sel = document.getElementById("scenario-select");
  var descEl = document.getElementById("scenario-desc");
  var errBox = document.getElementById("error-box");
  var kpiGrid = document.getElementById("kpi-grid");
  var stageList = document.getElementById("stage-list");

  function showError(msg) {
    errBox.textContent = msg;
    errBox.style.display = "block";
  }
  function clearError() {
    errBox.textContent = "";
    errBox.style.display = "none";
  }
  function syncInputsFromScenario(sc) {
    if (!sc) return;
    descEl.textContent = sc.description || "";
    document.getElementById("param-beta").value = sc.dpo_sim_config.beta;
    document.getElementById("param-lr").value = sc.dpo_sim_config.learning_rate;
    document.getElementById("param-jaccard").value = sc.synth_filter_config.jaccard_threshold;
    document.getElementById("param-contam").value = sc.leakage_config.max_allowed_contamination;
    document.getElementById("param-landscape").value = sc.dpo_sim_config.landscape;
  }

  function renderResult(data) {
    clearError();
    var s = data.summary || {};
    var dec = (data.decision || "unknown").toUpperCase();
    var decClass = "decision-" + (data.decision || "warn");
    kpiGrid.innerHTML =
      '<div class="kpi ' + decClass + '"><div class="kpi-label">Gate Decision</div><div class="kpi-val">' + dec + '</div></div>' +
      '<div class="kpi"><div class="kpi-label">Longer Chosen</div><div class="kpi-val">' + ((s.pref_longer_chosen_rate || 0) * 100).toFixed(1) + '%</div></div>' +
      '<div class="kpi"><div class="kpi-label">Synth Keep Rate</div><div class="kpi-val">' + ((s.synth_keep_rate || 0) * 100).toFixed(1) + '%</div></div>' +
      '<div class="kpi"><div class="kpi-label">Max Leakage</div><div class="kpi-val">' + ((s.leakage_max_contamination_rate || 0) * 100).toFixed(1) + '%</div></div>' +
      '<div class="kpi"><div class="kpi-label">Best Algorithm</div><div class="kpi-val">' + (s.dpo_best_algorithm || "-") + '</div></div>' +
      '<div class="kpi"><div class="kpi-label">Promoted Variants</div><div class="kpi-val">' + ((s.ablation_promoted_variants || []).join(", ") || "none") + '</div></div>';

    var stages = data.stages || {};
    var order = [
      ["pref_pair_auditor", "1. Preference Pair Audit & Debiasing"],
      ["synth_data_filter", "2. Synthetic Data MinHash Filter & Self-BLEU"],
      ["leakage_detector", "3. Benchmark Leakage & 13-Gram LSH Scan"],
      ["dpo_rlhf_sim", "4. DPO / IPO / SimPO / ORPO Dynamics"],
      ["ablation_ledger", "5. Paired Ablation Ledger & Holm-Bonferroni"]
    ];
    stageList.innerHTML = "";
    order.forEach(function (entry) {
      var key = entry[0], title = entry[1];
      var st = stages[key] || {};
      var statusLabel = st.passed === false ? "FLAGGED" : "OK";
      var compact = {};
      Object.keys(st).forEach(function (k) {
        if (k !== "audit" && k !== "filter_report" && k !== "standard_scan" && k !== "lsh_13gram_scan" && k !== "schedule_comparison" && k !== "algorithm_dynamics" && k !== "ablation_report") {
          compact[k] = st[k];
        }
      });
      var card = document.createElement("div");
      card.className = "stage-card";
      var preText = key === "ablation_ledger" && st.markdown_table
        ? st.markdown_table + "\\n\\n" + JSON.stringify(compact, null, 2)
        : JSON.stringify(compact, null, 2);
      card.innerHTML =
        '<div class="stage-head"><span class="stage-title">' + title + '</span><span class="pill">' + statusLabel + '</span></div>' +
        '<pre></pre>';
      card.querySelector("pre").textContent = preText;
      stageList.appendChild(card);
    });
  }

  function runPipeline() {
    clearError();
    var extra = {};
    var raw = document.getElementById("json-overrides").value.trim();
    if (raw) {
      try { extra = JSON.parse(raw); }
      catch (e) { showError("Invalid JSON override: " + e.message); return; }
    }
    var payload = Object.assign({}, extra, {
      scenario_id: sel.value,
      beta: parseFloat(document.getElementById("param-beta").value),
      learning_rate: parseFloat(document.getElementById("param-lr").value),
      jaccard_threshold: parseFloat(document.getElementById("param-jaccard").value),
      max_allowed_contamination: parseFloat(document.getElementById("param-contam").value),
      landscape: document.getElementById("param-landscape").value
    });
    fetch("/api/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, body: j }; }); })
      .then(function (res) {
        if (!res.ok) { showError(res.body.error || "Pipeline run failed"); return; }
        renderResult(res.body);
      })
      .catch(function (e) { showError("Network error: " + e.message); });
  }

  function runBench() {
    clearError();
    fetch("/api/bench")
      .then(function (r) { return r.json(); })
      .then(function (data) {
        kpiGrid.innerHTML =
          '<div class="kpi"><div class="kpi-label">Benchmark Status</div><div class="kpi-val">' + (data.status || "ok").toUpperCase() + '</div></div>' +
          '<div class="kpi"><div class="kpi-label">Elapsed</div><div class="kpi-val">' + data.elapsed_ms + ' ms</div></div>' +
          '<div class="kpi"><div class="kpi-label">Packages</div><div class="kpi-val">' + (typeof data.packages_benchmarked === "number" ? data.packages_benchmarked : (data.packages_benchmarked || []).length) + '</div></div>';
        stageList.innerHTML = '<div class="stage-card"><div class="stage-head"><span class="stage-title">Benchmark Results</span><span class="pill">5 PACKAGES</span></div><pre></pre></div>';
        stageList.querySelector("pre").textContent = JSON.stringify(data, null, 2);
      })
      .catch(function (e) { showError("Benchmark error: " + e.message); });
  }

  document.getElementById("run-btn").addEventListener("click", runPipeline);
  document.getElementById("bench-btn").addEventListener("click", runBench);
  sel.addEventListener("change", function () {
    var found = scenarios.find(function (s) { return s.id === sel.value; });
    syncInputsFromScenario(found);
  });

  fetch("/api/scenarios")
    .then(function (r) { return r.json(); })
    .then(function (data) {
      scenarios = data.scenarios || [];
      scenarios.forEach(function (sc) {
        var opt = document.createElement("option");
        opt.value = sc.id;
        opt.textContent = sc.name;
        sel.appendChild(opt);
      });
      if (scenarios.length) {
        syncInputsFromScenario(scenarios[0]);
        runPipeline();
      }
    })
    .catch(function (e) { showError("Failed to load scenarios: " + e.message); });
})();
</script>
</body>
</html>
"""


def _make_handler(engine: DataForgeEngine) -> type[BaseHTTPRequestHandler]:
    class DataForgeHandler(BaseHTTPRequestHandler):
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
                self._send_html(HTTPStatus.OK, INDEX_HTML)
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
                content_length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": "Invalid Content-Length header"},
                )
                return
            if content_length < 0:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": "Content-Length must be non-negative"},
                )
                return
            raw = self.rfile.read(content_length) if content_length > 0 else b"{}"
            try:
                payload = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": f"Invalid JSON body: {exc}"},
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
            except (ValueError, KeyError, TypeError) as exc:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": str(exc)},
                )
                return
            except Exception as exc:  # noqa: BLE001
                self._send_json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"status": "error", "error": f"Internal server error: {exc}"},
                )
                return
            self._send_json(HTTPStatus.OK, result)

    return DataForgeHandler


def create_server(
    host: str = "127.0.0.1",
    port: int = 0,
    *,
    engine: DataForgeEngine | None = None,
) -> ThreadingHTTPServer:
    """Create a ThreadingHTTPServer serving the DataForge UI and JSON API."""
    eng = engine or DataForgeEngine()
    handler_cls = _make_handler(eng)
    return ThreadingHTTPServer((host, port), handler_cls)
