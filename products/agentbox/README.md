# AgentBox — Bounded Agent Runtime & MCP Firewall

AgentBox composes five zero-dependency Python packages into a deterministic five-stage execution firewall for tool-calling agents. Every tool call passes through schema validation, default-deny policy and rate-limit enforcement, scoped MCP capability mediation with argument redaction, idempotent retry execution, and post-run trajectory scoring.

## Architecture

| Stage | Wrapped Package | Responsibility | Key APIs Exercised |
|---|---|---|---|
| 1. Contract Gate | `tool-contract-lint` | Static JSON schema validation & Draft 2020-12 compatibility checks | `lint_contracts`, `check_draft2020_12_compatibility` |
| 2. Policy & Rate Gate | `agent-policy-box` | Default-deny allowlist, path guards, write-approval tokens, token-bucket rate limits | `PolicyBox`, `PolicyConfig`, `ToolSpec`, `ToolCallRequest`, `ToolMode`, `TokenBucketRateLimiter` |
| 3. MCP Firewall | `mcp-perm-proxy` | Signed least-privilege capability tokens, scope enforcement, argument redaction, hash-chained audit log | `CapabilityProxy`, `ToolSpec`, `CapabilityToken`, `ToolCallRequest`, `ArgumentRedactor` |
| 4. Idempotent Executor | `idempotent-runner` | Deterministic virtual-clock exponential backoff retries and cached replay on duplicate keys | `IdempotentRunner`, `InMemoryStore`, `VirtualClock`, `RetryPolicy`, `TransientToolError`, `compute_idempotency_key` |
| 5. Trajectory Evaluator | `trajectory-scorer` | End-state assertions, waste & recovery scoring, oscillation detection, cost-weighted efficiency | `Trajectory`, `TrajectoryStep`, `EndStateSpec`, `score_trajectory`, `detect_oscillations`, `score_cost_weighted_efficiency` |

## Sample Scenarios (`data/sample_scenarios.json`)

- `bounded_deploy_pass`: Valid Draft 2020-12 contracts, approved write promotion, scoped MCP tokens, one recovered transient error with idempotent cache replay, grade A trajectory (`decision: "pass"`).
- `retry_escalation_warn`: Sensitive credential redaction via `ArgumentRedactor`, two transient retries, and a redundant log probe surfacing trajectory waste (`decision: "warn"`).
- `policy_firewall_block`: Malformed shell contract, path traversal (`/workspace/../etc/shadow`), unapproved write, missing `admin:write` MCP scope, and exhausted retries (`decision: "block"`).

## Quickstart

### CLI

```bash
PYTHONPATH=products/agentbox/src python3 -m agentbox.cli --demo
PYTHONPATH=products/agentbox/src python3 -m agentbox.cli --demo --scenario policy_firewall_block
PYTHONPATH=products/agentbox/src python3 -m agentbox.cli --bench
PYTHONPATH=products/agentbox/src python3 -m agentbox.cli --export-report /tmp/agentbox_report.json
PYTHONPATH=products/agentbox/src python3 -m agentbox.cli --serve --host 127.0.0.1 --port 8080
```

### HTTP API & Interactive UI

Start the server (`--serve`), then open `http://127.0.0.1:8080/` or query the JSON endpoints:

- `GET /api/health` — Liveness check and wrapped package inventory.
- `GET /api/scenarios` — Returns all sample scenarios from `data/sample_scenarios.json`.
- `POST /api/run` — Runs the 5-stage pipeline with optional parameter overrides.
- `GET /api/bench` — Runs real benchmarks across all 5 wrapped packages.

Sample `POST /api/run` payload:

```json
{
  "scenario_id": "bounded_deploy_pass",
  "max_calls": 6,
  "transient_failures": 1,
  "approve_writes": true,
  "granted_scopes": ["config:read", "deploy:check", "deploy:write"]
}
```

## Testing

```bash
PYTHONPATH=products/agentbox/src pytest -q products/agentbox/tests
pytest -q products/agentbox/tests
```
