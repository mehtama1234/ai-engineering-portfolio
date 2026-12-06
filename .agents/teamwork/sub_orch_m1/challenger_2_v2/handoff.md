# Challenger 2 (Iteration 2) Handoff — Milestone M1 (`products/agentbox` & Cross-Product Resilience)

## Verdict: APPROVE

All Iteration 2 adversarial probes across `products/agentbox` and cross-product resilience (`gatekeeper`, `vericite`, `agentbox`) passed. All Iteration 1 hardening items for `agentbox` have been verified fixed: `packages_benchmarked == 5` (`int`) across HTTP & CLI, strict HTTP `400` JSON rejection of booleans/`NaN`/`±Infinity`/negative/zero/float inputs on `POST /api/run`, and clean non-zero CLI exit without Python traceback on `--demo --scenario __nonexistent__`.

All temporary probe scripts were executed inside isolated `mktemp -d` directories with `EXIT` traps and removed immediately after execution. Zero repository files were modified.

---

## 1. AgentBox Iteration 2 Re-Probes

### 1.1 Benchmark Contract (`packages_benchmarked == 5`, `int`)
| Probe | Result | Observed |
|---|---|---|
| `GET /api/bench` | **PASS** | HTTP `200`, `type(packages_benchmarked) is int`, `value == 5` |
| `python3 -m agentbox.cli --bench` | **PASS** | Exit `0`, valid JSON, `type(packages_benchmarked) is int`, `value == 5` |

### 1.2 `POST /api/run` Strict Validation & Malformed Payload Probes (25/25 PASS)
Every malformed or out-of-bounds payload returned clean HTTP `400` JSON with `{"error": ..., "status": "error"}` and zero HTTP 500s:
- **Booleans**: `max_calls: true/false`, `transient_failures: true/false` → HTTP `400` (`"...must be an integer, not a boolean"`).
- **Non-finite floats**: `max_calls: NaN/Infinity/-Infinity`, `transient_failures: NaN/Infinity/-Infinity` → HTTP `400` (`"...must be a finite number"`).
- **Negative & zero bounds**: `max_calls: -1`, `max_calls: 0`, `transient_failures: -1`, `transient_failures: -100` → HTTP `400`.
- **Non-integer floats & strings**: `max_calls: 1.5`, `transient_failures: 1.5`, `max_calls: "abc"`, `transient_failures: "abc"` → HTTP `400`.
- **JSON / schema errors**: malformed JSON (`{not valid json`), array root (`[1, 2, 3]`), string root (`"hello"`), unknown `scenario_id` (`"__nonexistent__"`), non-string `scenario_id` (`123`), invalid `approve_writes` (`"yes"`), invalid `granted_scopes` (`"config:read"`) → HTTP `400`.
- **Post-probe health**: `GET /api/health` returned HTTP `200` (`status="ok"`, `package_count=5`).

### 1.3 CLI Error Handling & Report Export
- `python3 -m agentbox.cli --demo --scenario __nonexistent__`: **PASS** — exits `1` cleanly with JSON on stderr (`{"error": "Unknown scenario_id '__nonexistent__'...", "status": "error"}`) and **no** raw Python traceback.
- `python3 -m agentbox.cli --export-report <tmp>/agentbox_report.json`: **PASS** — exits `0`, writes valid JSON report with `product == "agentbox"` and all 5 wrapped packages.

### 1.4 Input-Sensitivity Across All 5 Wrapped Packages (6/6 PASS)
| Package / Check | Mutation | Observed Delta | Result |
|---|---|---|---|
| Determinism | Repeated `bounded_deploy_pass` | Byte-identical JSON (`decision="pass"`, `trajectory_score=0.975`) | **PASS** |
| `tool-contract-lint` | Malformed contract injected | `passed: True → False`, `decision="block"` | **PASS** |
| `agent-policy-box` | `approve_writes: false` | `denied_count: 0 → 1`, `decision="block"` | **PASS** |
| `mcp-perm-proxy` | `granted_scopes: ["config:read"]`, `max_calls: 1` | `denied_count: 0 → 2`, `max_calls=1`, `decision="block"` | **PASS** |
| `idempotent-runner` | `transient_failures: 2` | `total_retries: 1 → 2`, `virtual_clock_ms: 1110 → 1220` | **PASS** |
| `trajectory-scorer` | Combined retry & policy mutations | `overall_score: 0.975 → 0.9037`, `end_state_passed: True → False` | **PASS** |

---

## 2. Cross-Product Concurrency & Guardrail Checks (`gatekeeper`, `vericite`, `agentbox`)

| Check | `gatekeeper` | `vericite` | `agentbox` |
|---|---|---|---|
| `pyproject.toml` `dependencies = []` | **PASS** | **PASS** | **PASS** |
| `README.md` zero banned clichés | **PASS** (0 hits) | **PASS** (0 hits) | **PASS** (0 hits) |
| `GET /` zero CDN & zero `http(s)://` URLs | **PASS** (0 hits) | **PASS** (0 hits) | **PASS** (0 hits) |
| `GET /` zero banned clichés | **PASS** (0 hits) | **PASS** (0 hits) | **PASS** (0 hits) |
| `GET /` all 11 light/dark CSS tokens + `prefers-color-scheme: dark` + `data-theme="dark"` | **PASS** | **PASS** | **PASS** |
| `GET /api/health` (`200 ok`, `package_count == 5`) | **PASS** | **PASS** | **PASS** |
| `GET /api/bench` & CLI `--bench` (`packages_benchmarked == 5`, `int`) | **PASS** | **PASS** | **PASS** |
| `POST /api/run` malformed JSON / array / unknown scenario → HTTP `400` JSON | **PASS** | **PASS** | **PASS** |
| `GET /api/does_not_exist` → HTTP `404` | **PASS** | **PASS** | **PASS** |
| Concurrent `POST /api/run` (24 reqs across 12 threads, cycling all scenarios) | **PASS** (0/24 mismatches) | **PASS** (0/24 mismatches) | **PASS** (0/24 mismatches) |
| CLI `--demo --scenario __nonexistent__` exits non-zero | Exits `1` (note below) | **PASS** (exit `1`, JSON stderr, no traceback) | **PASS** (exit `1`, JSON stderr, no traceback) |

### Pytest Verification
- `pytest -q products/gatekeeper/tests products/vericite/tests products/agentbox/tests`: **24 passed in 6.86s**.

---

## Non-Blocking Informational Note
- `gatekeeper` CLI `--demo --scenario __nonexistent__` exits non-zero (`rc=1`), but still prints an uncaught `ValueError` traceback rather than a structured JSON error on stderr (unlike `vericite` and `agentbox`, which both now catch `ValueError` cleanly). Non-blocking for M1 approval.
