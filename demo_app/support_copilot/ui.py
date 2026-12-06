"""Self-contained HTML UI for SupportCopilot.

Zero external CDN assets, automatic light/dark theming aligned with
site/kit/tokens.css, and zero banned marketing cliches.
"""
from __future__ import annotations

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)

SUPPORT_COPILOT_HTML = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>SupportCopilot — Multi-Tenant AI SaaS Reference App</title>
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
      --on-rust: #fbf6ee;
      --hold: #8b2e1f;
      --hold-wash: #f4e1d8;
      --ok: #265c3b;
      --ok-wash: #dff1e5;
      --font-display: Georgia, 'Times New Roman', serif;
      --font-body: system-ui, -apple-system, 'Segoe UI', sans-serif;
      --font-mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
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
        --on-rust: #2b2622;
        --hold: #f2a08d;
        --hold-wash: #4a2a22;
        --ok: #9bd6af;
        --ok-wash: #223b2c;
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
      --on-rust: #2b2622;
      --hold: #f2a08d;
      --hold-wash: #4a2a22;
      --ok: #9bd6af;
      --ok-wash: #223b2c;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      background: var(--page);
      color: var(--ink);
      font-family: var(--font-body);
      line-height: 1.5;
    }
    header {
      background: var(--paper);
      border-bottom: 1px solid var(--line);
      padding: 16px 24px;
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      align-items: center;
      justify-content: space-between;
    }
    h1 {
      margin: 0;
      font-family: var(--font-display);
      font-size: 1.35rem;
    }
    .subtitle {
      font-size: 0.85rem;
      color: var(--muted);
    }
    .controls {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }
    main {
      max-width: 1240px;
      margin: 0 auto;
      padding: 20px;
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
      gap: 18px;
    }
    section.card {
      background: var(--paper);
      border: 1px solid var(--line);
      border-radius: var(--radius);
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    h2 {
      margin: 0;
      font-family: var(--font-display);
      font-size: 1.05rem;
      border-bottom: 1px solid var(--line);
      padding-bottom: 6px;
    }
    label {
      font-size: 0.82rem;
      color: var(--muted);
      display: block;
      margin-bottom: 4px;
    }
    input, textarea, select {
      width: 100%;
      padding: 8px 10px;
      border: 1px solid var(--line-strong);
      border-radius: var(--radius);
      background: var(--sand);
      color: var(--ink);
      font-family: inherit;
      font-size: 0.92rem;
    }
    textarea { min-height: 76px; resize: vertical; }
    button {
      padding: 8px 12px;
      border-radius: var(--radius);
      border: 1px solid var(--rust);
      background: var(--rust);
      color: var(--on-rust);
      font-weight: 600;
      cursor: pointer;
      font-size: 0.86rem;
    }
    button.secondary {
      background: var(--sand);
      color: var(--ink);
      border-color: var(--line-strong);
    }
    .row {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }
    .pill {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 0.75rem;
      border: 1px solid var(--line-strong);
      background: var(--sand);
    }
    .pill.ok { background: var(--ok-wash); color: var(--ok); border-color: var(--ok); }
    .pill.warn { background: var(--hold-wash); color: var(--hold); border-color: var(--hold); }
    pre.output {
      margin: 0;
      padding: 10px;
      border-radius: var(--radius);
      background: var(--sand);
      border: 1px solid var(--line);
      font-family: var(--font-mono);
      font-size: 0.8rem;
      white-space: pre-wrap;
      word-break: break-word;
      max-height: 240px;
      overflow: auto;
    }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>SupportCopilot</h1>
      <div class="subtitle">Multi-Tenant AI Support App wired through TrustPlane, InferLens, AgentBox, and Gatekeeper</div>
    </div>
    <div class="controls">
      <label for="tenantSelect" style="margin:0;">Tenant</label>
      <select id="tenantSelect" style="width:auto;">
        <option value="acme-cloud">acme-cloud</option>
        <option value="globex-fin">globex-fin</option>
      </select>
      <button id="themeToggle" class="secondary" type="button">Toggle Theme</button>
    </div>
  </header>

  <main>
    <section class="card">
      <h2>1. Tenant Knowledge Base (BM25 + Hybrid RRF)</h2>
      <div>
        <label for="docTitle">Document Title</label>
        <input id="docTitle" placeholder="e.g. Incident Escalation Policy" />
      </div>
      <div>
        <label for="docContent">Document Content</label>
        <textarea id="docContent" placeholder="Enter tenant-scoped runbook text..."></textarea>
      </div>
      <div class="row">
        <button id="ingestBtn" type="button">Ingest Document</button>
        <button id="refreshDocsBtn" class="secondary" type="button">Refresh Docs</button>
      </div>
      <pre id="docsOutput" class="output">Loading tenant documents...</pre>
    </section>

    <section class="card">
      <h2>2. Grounded Chat &amp; SSE Stream (TrustPlane + InferLens)</h2>
      <div>
        <label for="chatQuery">Support Question</label>
        <textarea id="chatQuery" placeholder="Ask a tenant-specific question (e.g. How often do we rotate SAML certificates?)"></textarea>
      </div>
      <div class="row">
        <button id="streamChatBtn" type="button">Stream Answer (SSE)</button>
        <button id="syncChatBtn" class="secondary" type="button">JSON Answer</button>
      </div>
      <pre id="chatOutput" class="output">Ready for tenant-scoped queries.</pre>
    </section>

    <section class="card">
      <h2>3. MCP Ticket Tools (AgentBox Sidecar)</h2>
      <div>
        <label for="mcpTool">Tool</label>
        <select id="mcpTool">
          <option value="create_ticket">create_ticket (allowlisted)</option>
          <option value="list_tickets">list_tickets (allowlisted)</option>
          <option value="search_docs">search_docs (allowlisted)</option>
          <option value="drop_database">drop_database (blocked -32001)</option>
        </select>
      </div>
      <div>
        <label for="mcpArgs">JSON Arguments</label>
        <textarea id="mcpArgs">{"subject": "Raise GPU RPM quota", "description": "Need 300 RPM for Q4 load", "priority": "high"}</textarea>
      </div>
      <div class="row">
        <button id="runMcpBtn" type="button">Invoke MCP Tool</button>
      </div>
      <pre id="mcpOutput" class="output">AgentBox sidecar enforces HMAC capability tokens and argument redaction.</pre>
    </section>

    <section class="card">
      <h2>4. Live Integration Telemetry &amp; Gatekeeper</h2>
      <div class="row">
        <button id="refreshTelemetryBtn" type="button">Refresh Telemetry</button>
        <button id="togglePrimaryBtn" class="secondary" type="button">Toggle Primary 503</button>
        <button id="runGatekeeperBtn" class="secondary" type="button">Run Gatekeeper Eval</button>
      </div>
      <pre id="telemetryOutput" class="output">Loading telemetry...</pre>
    </section>
  </main>

  <script>
    const $ = (id) => document.getElementById(id);
    let primaryHealthy = true;

    function currentTenant() {
      return $("tenantSelect").value;
    }

    $("themeToggle").addEventListener("click", () => {
      const root = document.documentElement;
      const cur = root.getAttribute("data-theme");
      root.setAttribute("data-theme", cur === "dark" ? "light" : "dark");
    });

    async function refreshDocs() {
      const res = await fetch(`/api/docs?tenant=${encodeURIComponent(currentTenant())}`);
      const data = await res.json();
      $("docsOutput").textContent = JSON.stringify(data, null, 2);
    }

    async function refreshTelemetry() {
      const res = await fetch("/api/telemetry");
      const data = await res.json();
      primaryHealthy = Boolean(data.inferlens && data.inferlens.primary_healthy);
      $("telemetryOutput").textContent = JSON.stringify(data, null, 2);
    }

    $("tenantSelect").addEventListener("change", () => {
      refreshDocs();
    });

    $("refreshDocsBtn").addEventListener("click", refreshDocs);
    $("refreshTelemetryBtn").addEventListener("click", refreshTelemetry);

    $("ingestBtn").addEventListener("click", async () => {
      const res = await fetch("/api/docs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          tenant: currentTenant(),
          title: $("docTitle").value,
          content: $("docContent").value
        })
      });
      const data = await res.json();
      $("docsOutput").textContent = JSON.stringify(data, null, 2);
      await refreshTelemetry();
    });

    $("syncChatBtn").addEventListener("click", async () => {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tenant: currentTenant(), query: $("chatQuery").value })
      });
      const data = await res.json();
      $("chatOutput").textContent = JSON.stringify(data, null, 2);
      await refreshTelemetry();
    });

    $("streamChatBtn").addEventListener("click", async () => {
      $("chatOutput").textContent = "Streaming...";
      const res = await fetch("/api/chat/stream", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tenant: currentTenant(), query: $("chatQuery").value })
      });
      const text = await res.text();
      $("chatOutput").textContent = text;
      await refreshTelemetry();
    });

    $("runMcpBtn").addEventListener("click", async () => {
      let args = {};
      try { args = JSON.parse($("mcpArgs").value || "{}"); } catch (_) {}
      const res = await fetch("/api/mcp/call", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          tenant: currentTenant(),
          tool: $("mcpTool").value,
          arguments: args
        })
      });
      const data = await res.json();
      $("mcpOutput").textContent = JSON.stringify(data, null, 2);
      await refreshTelemetry();
    });

    $("togglePrimaryBtn").addEventListener("click", async () => {
      primaryHealthy = !primaryHealthy;
      await fetch("/api/inferlens/primary-health", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ healthy: primaryHealthy })
      });
      await refreshTelemetry();
    });

    $("runGatekeeperBtn").addEventListener("click", async () => {
      const res = await fetch("/api/gatekeeper/eval", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
      const data = await res.json();
      $("telemetryOutput").textContent = JSON.stringify(data, null, 2);
    });

    refreshDocs();
    refreshTelemetry();
  </script>
</body>
</html>
"""


def render_ui_html() -> str:
    return SUPPORT_COPILOT_HTML
