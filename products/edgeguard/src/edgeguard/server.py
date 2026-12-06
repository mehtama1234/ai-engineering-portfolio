"""Stdlib ThreadingHTTPServer providing EdgeGuard's JSON API and interactive UI."""

from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

from ._bootstrap import WRAPPED_PACKAGES
from .engine import ProductEngine

HTML_PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>EdgeGuard — Sim-to-Real, Roofline &amp; Thermal Safety Suite</title>
  <style>
    :root {
      color-scheme: light;
      --page: #f3ede2;
      --paper: #fbf7f0;
      --sand: #ece4d5;
      --ink: #2b2622;
      --muted: #5a5047;
      --rust: #9a4a22;
      --line: #d9cdba;
      --line-strong: #8f7d69;
      --peach-soft: #f5e6d3;
      --espresso: #3a2e26;
      --on-espresso: #f3ede2;
      --ok-bg: #e4efe6;
      --ok-ink: #1f5c30;
      --warn-bg: #f6ead4;
      --warn-ink: #7a4b0b;
      --block-bg: #f4e1d8;
      --block-ink: #8b2e1f;
      --radius: 8px;
      --font-sans: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      --font-mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    }
    @media (prefers-color-scheme: dark) {
      :root:not([data-theme="light"]) {
        color-scheme: dark;
        --page: #3b2f28;
        --paper: #46382f;
        --sand: #30261f;
        --ink: #f3ece1;
        --muted: #dccfbe;
        --rust: #e3b98f;
        --line: #5b4a3f;
        --line-strong: #9c8672;
        --peach-soft: #524034;
        --espresso: #261d17;
        --on-espresso: #f3ece1;
        --ok-bg: #263f2e;
        --ok-ink: #b9e3c6;
        --warn-bg: #4b3a22;
        --warn-ink: #f4d39c;
        --block-bg: #522d24;
        --block-ink: #f6c2b8;
      }
    }
    :root[data-theme="dark"] {
      color-scheme: dark;
      --page: #3b2f28;
      --paper: #46382f;
      --sand: #30261f;
      --ink: #f3ece1;
      --muted: #dccfbe;
      --rust: #e3b98f;
      --line: #5b4a3f;
      --line-strong: #9c8672;
      --peach-soft: #524034;
      --espresso: #261d17;
      --on-espresso: #f3ece1;
      --ok-bg: #263f2e;
      --ok-ink: #b9e3c6;
      --warn-bg: #4b3a22;
      --warn-ink: #f4d39c;
      --block-bg: #522d24;
      --block-ink: #f6c2b8;
    }
    *, *::before, *::after { box-sizing: border-box; }
    html, body {
      margin: 0;
      padding: 0;
      max-width: 100%;
      overflow-x: clip;
      background: var(--page);
      color: var(--ink);
      font-family: var(--font-sans);
      line-height: 1.5;
    }
    header {
      background: var(--espresso);
      color: var(--on-espresso);
      border-bottom: 1px solid var(--line-strong);
      padding: 0.9rem 1.25rem;
    }
    .bar {
      max-width: 1200px;
      margin: 0 auto;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 0.75rem;
      flex-wrap: wrap;
    }
    .brand {
      font-size: 1.15rem;
      font-weight: 700;
      letter-spacing: 0.01em;
    }
    .subtitle {
      font-size: 0.88rem;
      opacity: 0.88;
    }
    main {
      max-width: 1200px;
      margin: 0 auto;
      padding: 1.25rem;
      display: grid;
      gap: 1.25rem;
    }
    .panel {
      background: var(--paper);
      border: 1px solid var(--line);
      border-radius: var(--radius);
      padding: 1rem 1.15rem;
      min-width: 0;
    }
    .controls-grid {
      display: grid;
      grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
      gap: 1rem;
    }
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(5, minmax(0, 1fr));
      gap: 0.75rem;
    }
    .stage-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 1rem;
    }
    @media (max-width: 860px) {
      .controls-grid, .kpi-grid, .stage-grid {
        grid-template-columns: minmax(0, 1fr);
      }
    }
    h1, h2, h3 {
      margin: 0 0 0.5rem 0;
      line-height: 1.25;
    }
    h2 { font-size: 1.05rem; }
    h3 { font-size: 0.95rem; color: var(--rust); }
    label {
      display: block;
      font-size: 0.85rem;
      font-weight: 600;
      color: var(--muted);
      margin-bottom: 0.3rem;
    }
    select, input, textarea, button {
      font: inherit;
    }
    select, input[type="number"], textarea {
      width: 100%;
      background: var(--sand);
      color: var(--ink);
      border: 1px solid var(--line-strong);
      border-radius: 6px;
      padding: 0.5rem 0.65rem;
    }
    textarea {
      font-family: var(--font-mono);
      font-size: 0.82rem;
      min-height: 180px;
      resize: vertical;
    }
    .row {
      display: flex;
      gap: 0.65rem;
      flex-wrap: wrap;
      align-items: center;
      margin-top: 0.75rem;
    }
    .btn {
      cursor: pointer;
      border-radius: 6px;
      padding: 0.55rem 0.95rem;
      border: 1px solid var(--line-strong);
      background: var(--sand);
      color: var(--ink);
      font-weight: 600;
    }
    .btn--primary {
      background: var(--rust);
      color: var(--on-espresso);
      border-color: var(--rust);
    }
    .btn--theme {
      background: transparent;
      color: var(--on-espresso);
      border: 1px solid var(--on-espresso);
      padding: 0.35rem 0.7rem;
      font-size: 0.85rem;
    }
    .pill {
      display: inline-block;
      padding: 0.2rem 0.6rem;
      border-radius: 999px;
      font-size: 0.78rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      background: var(--peach-soft);
      color: var(--ink);
    }
    .pill--pass { background: var(--ok-bg); color: var(--ok-ink); }
    .pill--warn { background: var(--warn-bg); color: var(--warn-ink); }
    .pill--block { background: var(--block-bg); color: var(--block-ink); }
    .kpi {
      background: var(--sand);
      border: 1px solid var(--line);
      border-radius: 6px;
      padding: 0.7rem;
      min-width: 0;
    }
    .kpi__label {
      font-size: 0.76rem;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.03em;
    }
    .kpi__val {
      font-size: 1.1rem;
      font-weight: 700;
      margin-top: 0.2rem;
      word-break: break-word;
    }
    pre {
      margin: 0.5rem 0 0 0;
      padding: 0.75rem;
      background: var(--sand);
      border: 1px solid var(--line);
      border-radius: 6px;
      font-family: var(--font-mono);
      font-size: 0.78rem;
      overflow-x: auto;
      max-width: 100%;
    }
    .muted { color: var(--muted); font-size: 0.88rem; }
    .pkg-badges {
      display: flex;
      gap: 0.45rem;
      flex-wrap: wrap;
      margin-top: 0.5rem;
    }
    .error-box {
      padding: 0.7rem;
      border-radius: 6px;
      background: var(--block-bg);
      color: var(--block-ink);
      font-weight: 600;
      display: none;
    }
  </style>
</head>
<body>
  <header>
    <div class="bar">
      <div>
        <div class="brand">EdgeGuard · Sim-to-Real, Roofline &amp; Thermal Safety Suite</div>
        <div class="subtitle">Deterministic 5-stage deployment gate for autonomous robotics and edge accelerators</div>
      </div>
      <button type="button" class="btn btn--theme" id="theme-toggle" aria-label="Toggle color theme">Toggle Theme</button>
    </div>
  </header>

  <main>
    <section class="panel">
      <div class="bar" style="padding: 0;">
        <div>
          <h2>Deployment Gate Controls</h2>
          <div class="pkg-badges" id="pkg-badges"></div>
        </div>
        <div id="decision-badge" class="pill">Ready</div>
      </div>

      <div class="controls-grid" style="margin-top: 0.85rem;">
        <div>
          <label for="scenario-select">Sample Scenario</label>
          <select id="scenario-select"></select>
          <p class="muted" id="scenario-desc" style="margin: 0.45rem 0 0.75rem 0;"></p>

          <div class="controls-grid">
            <div>
              <label for="ambient-input">Ambient Temp Override (°C)</label>
              <input id="ambient-input" type="number" step="1" value="25">
            </div>
            <div>
              <label for="preset-select">Hardware Preset Override</label>
              <select id="preset-select">
                <option value="l4_fp16">l4_fp16</option>
                <option value="a100_sxm_bf16">a100_sxm_bf16</option>
                <option value="h100_sxm_bf16">h100_sxm_bf16</option>
                <option value="mi300x_bf16">mi300x_bf16</option>
                <option value="tpu_v5p_bf16">tpu_v5p_bf16</option>
              </select>
            </div>
          </div>

          <div class="row">
            <label style="display:flex;align-items:center;gap:0.4rem;margin:0;cursor:pointer;">
              <input type="checkbox" id="tamper-toggle">
              Simulate tampered fleet telemetry bundle
            </label>
          </div>

          <div class="row">
            <button type="button" class="btn btn--primary" id="run-btn">Run Safety Pipeline</button>
            <button type="button" class="btn" id="bench-btn">Run 5-Package Benchmark</button>
          </div>
          <div id="error-box" class="error-box" style="margin-top:0.75rem;"></div>
        </div>

        <div>
          <label for="payload-json">Request Payload JSON (POST /api/run)</label>
          <textarea id="payload-json" spellcheck="false"></textarea>
        </div>
      </div>
    </section>

    <section class="panel">
      <h2>Gate Summary KPIs</h2>
      <div class="kpi-grid" id="kpi-grid"></div>
      <div class="muted" id="reasons-box" style="margin-top: 0.7rem;"></div>
    </section>

    <section class="panel">
      <h2>Stage-by-Stage Verification Outputs</h2>
      <div class="stage-grid" id="stage-grid"></div>
    </section>

    <section class="panel" id="bench-panel" style="display:none;">
      <h2>5-Package Benchmark Output (GET /api/bench)</h2>
      <pre id="bench-output"></pre>
    </section>
  </main>

  <script>
    (function () {
      const root = document.documentElement;
      const themeBtn = document.getElementById("theme-toggle");
      themeBtn.addEventListener("click", function () {
        const cur = root.getAttribute("data-theme");
        const next = cur === "dark" ? "light" : "dark";
        root.setAttribute("data-theme", next);
      });

      const scenarioSelect = document.getElementById("scenario-select");
      const scenarioDesc = document.getElementById("scenario-desc");
      const ambientInput = document.getElementById("ambient-input");
      const presetSelect = document.getElementById("preset-select");
      const tamperToggle = document.getElementById("tamper-toggle");
      const payloadArea = document.getElementById("payload-json");
      const errorBox = document.getElementById("error-box");
      const decisionBadge = document.getElementById("decision-badge");
      const kpiGrid = document.getElementById("kpi-grid");
      const reasonsBox = document.getElementById("reasons-box");
      const stageGrid = document.getElementById("stage-grid");
      const pkgBadges = document.getElementById("pkg-badges");
      const benchPanel = document.getElementById("bench-panel");
      const benchOutput = document.getElementById("bench-output");

      let scenarios = [];

      function showError(msg) {
        errorBox.textContent = msg;
        errorBox.style.display = msg ? "block" : "none";
      }

      function syncPayloadFromControls() {
        const sid = scenarioSelect.value;
        const sc = scenarios.find((s) => s.id === sid);
        if (!sc) return;
        const override = {
          scenario_id: sid,
          roofline: { hardware_preset: presetSelect.value },
          thermal: { profile: { ambient_c: Number(ambientInput.value) } },
          fleet_telemetry: { tamper_bundle: Boolean(tamperToggle.checked) }
        };
        payloadArea.value = JSON.stringify(override, null, 2);
      }

      function onScenarioChange() {
        const sc = scenarios.find((s) => s.id === scenarioSelect.value);
        if (!sc) return;
        scenarioDesc.textContent = sc.description || "";
        ambientInput.value = sc.thermal && sc.thermal.profile ? sc.thermal.profile.ambient_c : 25;
        presetSelect.value = sc.roofline && sc.roofline.hardware_preset ? sc.roofline.hardware_preset : "l4_fp16";
        tamperToggle.checked = Boolean(sc.fleet_telemetry && sc.fleet_telemetry.tamper_bundle);
        syncPayloadFromControls();
      }

      function renderResult(data) {
        const dec = data.decision || "warn";
        decisionBadge.textContent = "Decision: " + dec.toUpperCase();
        decisionBadge.className = "pill pill--" + dec;

        const s = data.summary || {};
        const kpis = [
          ["Sim2Real Transfer", (s.sim2real_safe_transfer_rate * 100).toFixed(1) + "% (" + s.sim2real_verdict + ")"],
          ["Sensor Watchdog", s.sensor_state + " / " + s.sensor_action],
          ["Roofline Bound", s.roofline_dominant_bound + " (util " + (s.roofline_utilization ?? "n/a") + ")"],
          ["Peak Junction Temp", s.thermal_peak_temp_c + " °C (feasible: " + s.thermal_feasible + ")"],
          ["Fleet Telemetry", "valid=" + s.fleet_integrity_verified + " (" + s.fleet_intervention_rate_per_hour + "/hr)"]
        ];
        kpiGrid.innerHTML = "";
        kpis.forEach(function (pair) {
          const div = document.createElement("div");
          div.className = "kpi";
          div.innerHTML = '<div class="kpi__label"></div><div class="kpi__val"></div>';
          div.querySelector(".kpi__label").textContent = pair[0];
          div.querySelector(".kpi__val").textContent = pair[1];
          kpiGrid.appendChild(div);
        });

        const blocks = s.block_reasons || [];
        const warns = s.warn_reasons || [];
        const lines = [];
        if (blocks.length) lines.push("Block reasons: " + blocks.join("; "));
        if (warns.length) lines.push("Warnings: " + warns.join("; "));
        if (!lines.length) lines.push("All 5 safety envelopes passed within nominal limits.");
        reasonsBox.textContent = lines.join(" | ");

        stageGrid.innerHTML = "";
        const stages = data.stages || {};
        Object.keys(stages).forEach(function (slug) {
          const card = document.createElement("div");
          card.className = "panel";
          const title = document.createElement("h3");
          title.textContent = slug;
          const pre = document.createElement("pre");
          pre.textContent = JSON.stringify(stages[slug], null, 2);
          card.appendChild(title);
          card.appendChild(pre);
          stageGrid.appendChild(card);
        });
      }

      async function runPipeline() {
        showError("");
        let parsed;
        try {
          parsed = JSON.parse(payloadArea.value);
        } catch (err) {
          showError("Invalid JSON payload: " + err.message);
          return;
        }
        try {
          const resp = await fetch("/api/run", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(parsed)
          });
          const body = await resp.json();
          if (!resp.ok) {
            showError(body.error || "Request failed with status " + resp.status);
            return;
          }
          renderResult(body);
        } catch (err) {
          showError("Network error: " + err.message);
        }
      }

      async function runBenchmark() {
        showError("");
        try {
          const resp = await fetch("/api/bench");
          const body = await resp.json();
          benchPanel.style.display = "block";
          benchOutput.textContent = JSON.stringify(body, null, 2);
        } catch (err) {
          showError("Benchmark error: " + err.message);
        }
      }

      scenarioSelect.addEventListener("change", onScenarioChange);
      ambientInput.addEventListener("input", syncPayloadFromControls);
      presetSelect.addEventListener("change", syncPayloadFromControls);
      tamperToggle.addEventListener("change", syncPayloadFromControls);
      document.getElementById("run-btn").addEventListener("click", runPipeline);
      document.getElementById("bench-btn").addEventListener("click", runBenchmark);

      async function bootstrap() {
        const health = await (await fetch("/api/health")).json();
        pkgBadges.innerHTML = "";
        (health.wrapped_packages || []).forEach(function (slug) {
          const span = document.createElement("span");
          span.className = "pill";
          span.textContent = slug;
          pkgBadges.appendChild(span);
        });

        const scResp = await (await fetch("/api/scenarios")).json();
        scenarios = scResp.scenarios || [];
        scenarioSelect.innerHTML = "";
        scenarios.forEach(function (sc) {
          const opt = document.createElement("option");
          opt.value = sc.id;
          opt.textContent = sc.name + " (" + sc.id + ")";
          scenarioSelect.appendChild(opt);
        });
        onScenarioChange();
        await runPipeline();
      }

      bootstrap().catch(function (err) {
        showError("Initialization error: " + err.message);
      });
    })();
  </script>
</body>
</html>
"""


def _make_handler(engine: ProductEngine) -> type[BaseHTTPRequestHandler]:
    class EdgeGuardHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            raw = json.dumps(payload, indent=2).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def _send_html(self, status: int, html: str) -> None:
            raw = html.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path == "/":
                self._send_html(HTTPStatus.OK, HTML_PAGE)
                return
            if path == "/api/health":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "status": "ok",
                        "product": engine.product,
                        "wrapped_packages": list(WRAPPED_PACKAGES),
                        "package_count": len(WRAPPED_PACKAGES),
                    },
                )
                return
            if path == "/api/scenarios":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "product": engine.product,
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
                content_len = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": "Invalid Content-Length header"},
                )
                return
            body = self.rfile.read(content_len) if content_len > 0 else b"{}"
            try:
                payload = json.loads(body.decode("utf-8"))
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
            except (ValueError, KeyError, TypeError) as exc:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"status": "error", "error": str(exc)},
                )
                return
            self._send_json(HTTPStatus.OK, result)

    return EdgeGuardHandler


def create_server(
    host: str = "127.0.0.1",
    port: int = 0,
    *,
    engine: ProductEngine | None = None,
) -> ThreadingHTTPServer:
    """Create a configured stdlib ThreadingHTTPServer for EdgeGuard."""
    eng = engine or ProductEngine()
    handler = _make_handler(eng)
    return ThreadingHTTPServer((host, port), handler)
