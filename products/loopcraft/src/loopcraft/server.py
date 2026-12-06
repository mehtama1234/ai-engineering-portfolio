"""Stdlib ThreadingHTTPServer exposing LoopCraft's JSON API and interactive UI."""

from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

from ._bootstrap import WRAPPED_PACKAGES
from .engine import PRODUCT_NAME, ProductEngine


def render_ui_html() -> str:
    """Return the self-contained LoopCraft interactive HTML UI (zero CDN, light/dark tokens)."""
    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>LoopCraft — Real-Time Voice, Science, Energy &amp; Career Proof Suite</title>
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
      --on-rust: #fbf6ee;
      --peach-soft: #f5e6d3;
      --hold: #8b2e1f;
      --hold-wash: #f4e1d8;
      --font-display: Georgia, 'Times New Roman', serif;
      --font-body: Georgia, 'Times New Roman', serif;
      --font-label: system-ui, -apple-system, 'Segoe UI', sans-serif;
      --font-mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
      --radius: 6px;
      --radius-pill: 999px;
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
        --on-rust: #2b2622;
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
      --control-border: #dccfbe;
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
    }
    *, *::before, *::after { box-sizing: border-box; }
    html, body {
      margin: 0;
      padding: 0;
      max-width: 100%;
      overflow-x: clip;
      background: var(--page);
      color: var(--ink);
      font-family: var(--font-body);
      line-height: 1.5;
    }
    header {
      position: sticky;
      top: 0;
      z-index: 10;
      background: var(--espresso);
      color: var(--on-espresso);
      border-bottom: 1px solid var(--line-strong);
    }
    .bar {
      max-width: 72rem;
      margin: 0 auto;
      padding: 12px 16px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
    }
    .brand {
      font-family: var(--font-display);
      font-size: 1.15rem;
      font-weight: 700;
      letter-spacing: 0.01em;
    }
    .pill-row {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 8px;
    }
    .pill {
      display: inline-block;
      padding: 4px 10px;
      border-radius: var(--radius-pill);
      border: 1px solid var(--line-strong);
      background: var(--sand);
      color: var(--ink);
      font-family: var(--font-label);
      font-size: 0.78rem;
      font-weight: 600;
    }
    .pill--rust {
      background: var(--rust);
      color: var(--on-rust);
      border-color: var(--rust);
    }
    .pill--hold {
      background: var(--hold-wash);
      color: var(--hold);
      border-color: var(--hold);
    }
    .btn {
      min-height: 40px;
      padding: 8px 14px;
      border-radius: var(--radius);
      border: 1px solid var(--control-border);
      background: var(--paper);
      color: var(--ink);
      font-family: var(--font-label);
      font-size: 0.88rem;
      font-weight: 600;
      cursor: pointer;
    }
    .btn--rust {
      background: var(--rust);
      color: var(--on-rust);
      border-color: var(--rust);
    }
    .btn--rust:hover { background: var(--rust-dark); }
    main {
      max-width: 72rem;
      margin: 0 auto;
      padding: 24px 16px 48px;
    }
    h1, h2, h3 {
      font-family: var(--font-display);
      margin-top: 0;
    }
    .lead {
      color: var(--muted);
      max-width: 68ch;
      margin-bottom: 20px;
    }
    .layout {
      display: grid;
      grid-template-columns: minmax(0, 1fr) minmax(0, 1.35fr);
      gap: 20px;
      align-items: start;
    }
    .panel {
      background: var(--paper);
      border: 1px solid var(--line);
      border-radius: var(--radius);
      padding: 18px;
      min-width: 0;
    }
    .controls {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
      margin-bottom: 14px;
    }
    select, textarea {
      width: 100%;
      max-width: 100%;
      border: 1px solid var(--control-border);
      border-radius: var(--radius);
      background: var(--sand);
      color: var(--ink);
      padding: 10px;
      font-family: var(--font-mono);
      font-size: 0.84rem;
    }
    select {
      font-family: var(--font-label);
      min-height: 40px;
    }
    textarea {
      min-height: 300px;
      resize: vertical;
    }
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 12px;
      margin-bottom: 18px;
    }
    .kpi {
      background: var(--sand);
      border: 1px solid var(--line);
      border-radius: var(--radius);
      padding: 12px;
      min-width: 0;
    }
    .kpi__label {
      font-family: var(--font-label);
      font-size: 0.76rem;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }
    .kpi__val {
      font-family: var(--font-display);
      font-size: 1.25rem;
      font-weight: 700;
      margin-top: 4px;
      word-break: break-word;
    }
    .stages {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 14px;
      margin-top: 16px;
    }
    .stage-card {
      background: var(--sand);
      border: 1px solid var(--line);
      border-radius: var(--radius);
      padding: 14px;
      min-width: 0;
    }
    .stage-card h3 {
      font-size: 1rem;
      margin-bottom: 6px;
      font-family: var(--font-label);
    }
    .meta-list {
      margin: 0;
      padding-left: 18px;
      font-size: 0.9rem;
    }
    pre {
      background: var(--sand);
      border: 1px solid var(--line);
      border-radius: var(--radius);
      padding: 12px;
      overflow-x: auto;
      max-width: 100%;
      font-family: var(--font-mono);
      font-size: 0.8rem;
      margin: 12px 0 0;
    }
    .status-banner {
      padding: 10px 12px;
      border-radius: var(--radius);
      border: 1px solid var(--line-strong);
      background: var(--peach-soft);
      color: var(--ink);
      font-family: var(--font-label);
      font-size: 0.9rem;
      margin-bottom: 14px;
    }
    .status-banner--error {
      background: var(--hold-wash);
      border-color: var(--hold);
      color: var(--hold);
    }
    @media (max-width: 860px) {
      .layout, .stages, .kpi-grid {
        grid-template-columns: minmax(0, 1fr);
      }
    }
  </style>
</head>
<body>
  <header>
    <div class="bar">
      <div class="brand">LoopCraft · Closed-Loop Domain Suite</div>
      <div class="pill-row">
        <span class="pill">5 Wrapped Packages</span>
        <span class="pill">Zero-Dep Stdlib</span>
        <button class="btn" type="button" id="theme-toggle" aria-label="Toggle light or dark theme">Toggle Theme</button>
      </div>
    </div>
  </header>
  <main>
    <h1>Real-Time Voice, Science, Energy &amp; Career Proof Suite</h1>
    <p class="lead">
      Execute all five domain-loop packages in one deterministic pipeline: voice turn latency &amp; barge-in SLOs,
      Bayesian bio-assay batch ranking, probabilistic grid battery dispatch, ATS capability mapping, and Merkle-signed
      portfolio proof verification.
    </p>
    <div class="layout">
      <section class="panel" aria-label="Scenario and payload editor">
        <h2>Scenario &amp; Payload</h2>
        <div class="controls">
          <label for="scenario-select" style="font-family:var(--font-label);font-size:0.85rem;">Preset Scenario</label>
          <select id="scenario-select"></select>
        </div>
        <div class="controls">
          <button class="btn btn--rust" type="button" id="run-btn">Run 5-Stage Workflow</button>
          <button class="btn" type="button" id="bench-btn">Run 5-Package Benchmark</button>
        </div>
        <label for="payload-editor" style="font-family:var(--font-label);font-size:0.85rem;display:block;margin-bottom:6px;">
          JSON Payload (editable before Run)
        </label>
        <textarea id="payload-editor" spellcheck="false"></textarea>
      </section>
      <section class="panel" aria-label="Workflow results">
        <div style="display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:8px;margin-bottom:10px;">
          <h2 style="margin:0;">Evaluation &amp; Gate Decision</h2>
          <span class="pill" id="decision-pill">Ready</span>
        </div>
        <div class="status-banner" id="status-banner">Select a scenario and click Run 5-Stage Workflow.</div>
        <div class="kpi-grid" id="kpi-grid"></div>
        <div class="stages" id="stages-grid"></div>
        <details style="margin-top:16px;">
          <summary style="cursor:pointer;font-family:var(--font-label);font-weight:600;">Raw JSON Response</summary>
          <pre id="raw-output">{}</pre>
        </details>
      </section>
    </div>
  </main>
  <script>
    (function () {
      const root = document.documentElement;
      const toggle = document.getElementById('theme-toggle');
      toggle.addEventListener('click', function () {
        const cur = root.getAttribute('data-theme');
        root.setAttribute('data-theme', cur === 'dark' ? 'light' : 'dark');
      });

      const selectEl = document.getElementById('scenario-select');
      const editorEl = document.getElementById('payload-editor');
      const runBtn = document.getElementById('run-btn');
      const benchBtn = document.getElementById('bench-btn');
      const bannerEl = document.getElementById('status-banner');
      const pillEl = document.getElementById('decision-pill');
      const kpiEl = document.getElementById('kpi-grid');
      const stagesEl = document.getElementById('stages-grid');
      const rawEl = document.getElementById('raw-output');

      let scenarios = [];

      function setBanner(text, isError) {
        bannerEl.textContent = text;
        bannerEl.className = isError ? 'status-banner status-banner--error' : 'status-banner';
      }

      function renderResult(data) {
        rawEl.textContent = JSON.stringify(data, null, 2);
        const s = data.summary || {};
        const dec = (data.decision || 'ok').toUpperCase();
        pillEl.textContent = 'Decision: ' + dec;
        pillEl.className = dec === 'BLOCK' ? 'pill pill--hold' : (dec === 'PASS' ? 'pill pill--rust' : 'pill');
        setBanner((s.reasons || ['Workflow complete.']).join(' '), dec === 'BLOCK');

        const kpis = [
          ['Voice p95', (s.voice_p95_ms ?? '-') + ' ms'],
          ['Bio Top Hit', (s.bio_top_candidate ?? '-') + ' (' + Math.round((s.bio_observed_hit_rate || 0) * 100) + '%)'],
          ['Grid Savings', '$' + (s.grid_savings_usd ?? '-') + (s.grid_feasible ? ' (feasible)' : ' (infeasible)')],
          ['ATS Coverage', (s.ats_weighted_coverage_pct ?? '-') + '%'],
          ['Proof Score', (s.proof_total_score ?? '-') + ' (' + (s.proof_readiness_tier ?? '-') + ')'],
          ['Manifest Valid', String(Boolean(s.proof_manifest_valid))]
        ];
        kpiEl.innerHTML = kpis.map(function (item) {
          return '<div class="kpi"><div class="kpi__label">' + item[0] + '</div><div class="kpi__val">' + item[1] + '</div></div>';
        }).join('');

        const st = data.stages || {};
        const cards = [
          ['1. voice-turn-latency', [
            'Preset: ' + (st['voice-turn-latency']?.preset ?? '-'),
            'Turn p50 / p95: ' + st['voice-turn-latency']?.p50_ms + ' / ' + st['voice-turn-latency']?.p95_ms + ' ms',
            'Barge-in p95: ' + st['voice-turn-latency']?.barge_in?.p95_ms + ' ms',
            'Jitter Grade: ' + st['voice-turn-latency']?.jitter?.jitter_stability_grade
          ]],
          ['2. bio-assay-loop', [
            'Strategy: ' + st['bio-assay-loop']?.strategy,
            'Top Candidate: ' + st['bio-assay-loop']?.top_candidate,
            'Recommended Batch: ' + (st['bio-assay-loop']?.recommended_batch || []).join(', '),
            'Low Z-prime Count: ' + (st['bio-assay-loop']?.provenance_audit?.low_z_prime_assays || []).length
          ]],
          ['3. grid-forecast-dispatch', [
            'Horizon Steps: ' + st['grid-forecast-dispatch']?.horizon_steps,
            'DP Cost: $' + st['grid-forecast-dispatch']?.dp_dispatch?.total_cost_usd,
            'Savings vs No-Battery: $' + st['grid-forecast-dispatch']?.dp_dispatch?.savings_usd,
            'Receding Windows: ' + st['grid-forecast-dispatch']?.receding_horizon?.windows_solved
          ]],
          ['4. ats-skill-mapper', [
            'Role: ' + st['ats-skill-mapper']?.role_title,
            'Readiness Band: ' + st['ats-skill-mapper']?.readiness_band,
            'Covered / Missing: ' + st['ats-skill-mapper']?.covered_count + ' / ' + st['ats-skill-mapper']?.missing_count,
            '4-Week Projected: ' + Math.round((st['ats-skill-mapper']?.four_week_plan?.projected_coverage_score || 0) * 100) + '%'
          ]],
          ['5. portfolio-proof-cli', [
            'Candidate: ' + st['portfolio-proof-cli']?.candidate_name,
            'Packet Valid: ' + st['portfolio-proof-cli']?.packet_verification?.valid,
            'Manifest Valid: ' + st['portfolio-proof-cli']?.manifest_verification?.valid,
            'Failed Tests: ' + st['portfolio-proof-cli']?.failed_tests
          ]]
        ];
        stagesEl.innerHTML = cards.map(function (c) {
          return '<article class="stage-card"><h3>' + c[0] + '</h3><ul class="meta-list">' +
            c[1].map(function (li) { return '<li>' + li + '</li>'; }).join('') +
            '</ul></article>';
        }).join('');
      }

      async function runWorkflow() {
        let payload;
        try {
          payload = JSON.parse(editorEl.value);
        } catch (err) {
          setBanner('Invalid JSON in editor: ' + err.message, true);
          return;
        }
        setBanner('Running all 5 wrapped packages...', false);
        const resp = await fetch('/api/run', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify(payload)
        });
        const data = await resp.json();
        if (!resp.ok) {
          setBanner(data.error || 'Workflow error', true);
          rawEl.textContent = JSON.stringify(data, null, 2);
          return;
        }
        renderResult(data);
      }

      async function runBenchmark() {
        setBanner('Running deterministic benchmarks across all 5 packages...', false);
        const resp = await fetch('/api/bench');
        const data = await resp.json();
        pillEl.textContent = 'Benchmarked: ' + (data.packages_benchmarked || 0) + ' pkgs';
        pillEl.className = 'pill pill--rust';
        setBanner('Completed 5-package benchmark in ' + data.elapsed_ms + ' ms.', false);
        rawEl.textContent = JSON.stringify(data, null, 2);
      }

      selectEl.addEventListener('change', function () {
        const chosen = scenarios.find(function (s) { return s.scenario_id === selectEl.value; });
        if (chosen) {
          editorEl.value = JSON.stringify(chosen, null, 2);
        }
      });

      runBtn.addEventListener('click', runWorkflow);
      benchBtn.addEventListener('click', runBenchmark);

      fetch('/api/scenarios')
        .then(function (r) { return r.json(); })
        .then(function (data) {
          scenarios = data.scenarios || [];
          selectEl.innerHTML = scenarios.map(function (s) {
            return '<option value="' + s.scenario_id + '">' + s.title + '</option>';
          }).join('');
          if (scenarios.length > 0) {
            editorEl.value = JSON.stringify(scenarios[0], null, 2);
            runWorkflow();
          }
        })
        .catch(function (err) {
          setBanner('Failed to load scenarios: ' + err.message, true);
        });
    })();
  </script>
</body>
</html>
"""


def _make_handler(engine: ProductEngine) -> type[BaseHTTPRequestHandler]:
    class LoopCraftHandler(BaseHTTPRequestHandler):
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
                self._send_html(HTTPStatus.OK, render_ui_html())
                return
            if path == "/api/health":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "status": "ok",
                        "product": PRODUCT_NAME,
                        "wrapped_packages": list(WRAPPED_PACKAGES),
                        "package_count": len(WRAPPED_PACKAGES),
                    },
                )
                return
            if path == "/api/scenarios":
                self._send_json(
                    HTTPStatus.OK,
                    {
                        "product": PRODUCT_NAME,
                        "scenarios": engine.list_scenarios(),
                    },
                )
                return
            if path == "/api/bench":
                self._send_json(HTTPStatus.OK, engine.run_benchmark())
                return
            self._send_json(
                HTTPStatus.NOT_FOUND,
                {"error": "not_found", "path": path},
            )

        def do_POST(self) -> None:  # noqa: N802
            path = urlparse(self.path).path
            if path != "/api/run":
                self._send_json(
                    HTTPStatus.NOT_FOUND,
                    {"error": "not_found", "path": path},
                )
                return

            raw_length = self.headers.get("Content-Length", "0")
            try:
                content_length = int(raw_length)
            except ValueError:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"error": "Invalid Content-Length header."},
                )
                return

            raw_body = self.rfile.read(content_length) if content_length > 0 else b"{}"
            try:
                payload = json.loads(raw_body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"error": f"Invalid JSON payload: {exc}"},
                )
                return

            if not isinstance(payload, dict):
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"error": "JSON payload must be an object."},
                )
                return

            try:
                result = engine.run_workflow(payload)
            except (ValueError, KeyError, TypeError) as exc:
                self._send_json(
                    HTTPStatus.BAD_REQUEST,
                    {"error": str(exc)},
                )
                return

            self._send_json(HTTPStatus.OK, result)

    return LoopCraftHandler


def create_server(
    host: str = "127.0.0.1",
    port: int = 0,
    *,
    engine: ProductEngine | None = None,
) -> ThreadingHTTPServer:
    """Create a stdlib ThreadingHTTPServer for LoopCraft."""
    resolved_engine = engine or ProductEngine()
    handler_cls = _make_handler(resolved_engine)
    return ThreadingHTTPServer((host, port), handler_cls)
