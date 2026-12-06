# Challenger 2 Handoff — Milestone M1 (`products/agentbox` & Cross-Product Resilience)

## Verdict: APPROVE

All adversarial probes across `products/agentbox` and cross-product resilience (`gatekeeper`, `vericite`, `agentbox`) passed with **zero crashes, zero HTTP 500s, zero state leakage under concurrency, zero external CDN URLs, zero banned clichés, and zero Playwright overflows or console errors** across desktop (`1280×800`) and mobile (`390×844`) in both `light` and `dark` themes.

All temporary probe scripts were executed inside isolated `mktemp -d` directories and removed immediately after execution. Zero repository files were modified.

---

## 1. AgentBox Input-Sensitivity & Genuine Package Delegation

Every wrapped package (`tool-contract-lint`, `agent-policy-box`, `mcp-perm-proxy`, `idempotent-runner`, `trajectory-scorer`) responded deterministically and genuinely to input mutations:

| Probe | Input Mutation | Observed Stage & Summary Delta | Result |
|---|---|---|---|
| Determinism | Repeated `bounded_deploy_pass` | Byte-identical JSON output (`decision="pass"`, `trajectory_score=0.975`) | PASS |
| `approve_writes` | `approve_writes: false` | `agent_policy_box.denied_count`: `0 → 1`; `decision`: `pass → block`; `trajectory_scorer.end_state_passed`: `True → False` | PASS |
| `granted_scopes` | `granted_scopes: ["config:read"]` | `mcp_perm_proxy.denied_count`: `0 → 2`; `idempotent_runner.executed_calls`: `4 → 2`; `decision`: `pass → block` | PASS |
| `max_calls` | `max_calls: 1` | `mcp_perm_proxy.max_calls=1`, `denied_count=2`, `decision="block"` | PASS |
| `transient_failures` | `0` vs `2` vs `5` | `idempotent_runner.total_retries`: `0 / 2 / 2`; `virtual_clock_ms` increases; `failed_executions=1` at `5` (`decision="block"`); `trajectory_scorer.overall_score`: `1.0 → 0.9037` | PASS |
| `contracts` | Malformed contract injected | `tool_contract_lint.passed=False`, `failed_tools=1`, `decision="block"` | PASS |
| Built-in scenarios | All 3 scenarios | `bounded_deploy_pass → pass`, `retry_escalation_warn → warn`, `policy_firewall_block → block` | PASS |

---

## 2. Malformed & Boundary Input Probes (`agentbox` Engine + HTTP API)

All malformed requests returned clean JSON responses with zero crashes, zero HTTP 500s, and `/api/health` remaining `200 ok` afterward:

- **Invalid JSON / non-dict JSON**: `{not valid json`, `[1, 2, 3]`, `"hello"`, `42` → `400` JSON.
- **Invalid `scenario_id`**: `"does_not_exist"`, `123` → `400` JSON.
- **Invalid numeric / type overrides**: `max_calls: -1`, `max_calls: 0`, `max_calls: "bad"`, `transient_failures: -2`, `transient_failures: "bad"`, `approve_writes: "yes"`, `granted_scopes: "config:read"`, `granted_scopes: [1, 2]` → `400` JSON.
- **Malformed `calls` elements**: `[123]`, `[{}]`, `[{"tool": "read_config", "args": "bad"}]` → `400` JSON.
- **Malformed `contracts` elements**: `[123]`, `[null]` → gracefully linted by `tool-contract-lint` into `200` JSON with `decision: "block"` (no crash/500).
- **Empty bodies**: `{}` and empty raw body `""` → `200` JSON running default scenario.
- **Unknown routes**: `GET /nope`, `POST /api/nope` → `404` JSON.

---

## 3. Cross-Product Concurrency & CLI Probes (`agentbox`, `gatekeeper`, `vericite`)

- **Concurrency (`ThreadingHTTPServer`, 24 concurrent requests across 12 worker threads cycling all scenarios)**:
  - `agentbox`: **0/24** mismatches (100% deterministic, zero state leakage).
  - `vericite`: **0/24** non-volatile mismatches (only wall-clock `elapsed_ms` varies; zero state leakage).
  - `gatekeeper`: **0/24** semantic mismatches (only wall-clock `elapsed_ms` and `redteam-harness` per-eval `latency_ms` vary; zero state leakage).
- **CLI `--demo --scenario <valid>`**: Exit `0` and selects the requested scenario across all 3 products (`policy_firewall_block`, `safety_regression_block`, `stale_contradicted_block`).
- **CLI `--demo --scenario __nonexistent__`**: Exits non-zero (`1`) across all 3 products.

---

## 4. UI / Guardrail / Playwright Browser Probes

- **Static HTML & README checks**:
  - `agentbox` `GET /` serves `200 text/html` (19,538 bytes) with **0** `http://` or `https://` URLs.
  - All 11 required light/dark CSS tokens (`--page`, `--paper`, `--sand`, `--ink`, `--muted`, `--rust`, `--line`, `--line-strong`, `--peach-soft`, `--espresso`, `--on-espresso`) plus `@media (prefers-color-scheme: dark)` and `:root[data-theme="dark"]` are present.
  - **0** banned clichés (`revolutionary`, `paradigm shift`, `state-of-the-art`, `holistic`, `unlocks`, `seamless`) in HTML and README across all 3 products (`agentbox`, `gatekeeper`, `vericite`).
- **Playwright Live Render (`agentbox` `GET /`)**:
  - `desktop 1280×800 (light)`: `scrollWidth=1280 <= 1280`, 6 KPIs, 5 stages, `bg=rgb(243, 237, 226)`, 0 console/page/external errors.
  - `desktop 1280×800 (dark)`: `scrollWidth=1280 <= 1280`, 6 KPIs, 5 stages, `bg=rgb(59, 47, 40)`, 0 console/page/external errors.
  - `mobile 390×844 (light)`: `scrollWidth=390 <= 390`, 6 KPIs, 5 stages, `bg=rgb(243, 237, 226)`, 0 console/page/external errors.
  - `mobile 390×844 (dark)`: `scrollWidth=390 <= 390`, 6 KPIs, 5 stages, `bg=rgb(59, 47, 40)`, 0 console/page/external errors.

---

## Non-Blocking Hardening Notes (Informational)

1. In `agentbox/engine.py`, integer overrides (`max_calls`, `transient_failures`) use `int(val)`, which accepts JSON booleans (`true` → `1`) because `bool` subclasses `int` in Python. Explicitly rejecting `isinstance(val, bool)` would tighten type validation.
2. In `agentbox/cli.py` and `gatekeeper/cli.py`, `--demo --scenario <unknown>` exits `1` with an unhandled `ValueError` traceback, whereas `vericite/cli.py` catches `ValueError` and prints a clean JSON error to stderr. Catching `ValueError` in all CLIs would improve UX consistency.
