# Milestone M1 Scope Decomposition

Three strictly disjoint parallel workers:

| Worker | Exclusive Ownership | Wrapped Packages (5 each) | Catalog Reference (`catalog_body.md`) |
|---|---|---|---|
| `worker_gatekeeper` | `products/gatekeeper/**` | `eval-gate`, `llm-judge-calib`, `trace-replay-diff`, `drift-sentinel`, `redteam-harness` | Lines 3–174 |
| `worker_vericite` | `products/vericite/**` | `hybrid-rag-eval`, `chunk-provenance`, `citation-verifier`, `context-budgeter`, `lineage-guard` | Lines 175–333 |
| `worker_agentbox` | `products/agentbox/**` | `agent-policy-box`, `tool-contract-lint`, `idempotent-runner`, `mcp-perm-proxy`, `trajectory-scorer` | Lines 334–485 |

## Required Files Per Product
- `products/<name>/README.md`
- `products/<name>/pyproject.toml`
- `products/<name>/data/sample_scenarios.json`
- `products/<name>/src/<name>/__init__.py`
- `products/<name>/src/<name>/_bootstrap.py`
- `products/<name>/src/<name>/engine.py`
- `products/<name>/src/<name>/server.py`
- `products/<name>/src/<name>/cli.py`
- `products/<name>/tests/test_<name>.py`

## Verification Wave (Post-Workers)
1. `reviewer_primary`: Full pytest across all 3 products + CLI `--demo`, `--bench`, `--export-report` + live HTTP server checks.
2. `reviewer_secondary`: Independent code, interface contract (`PROJECT.md`), CSS tokens, zero-CDN, zero-cliché, and error-handling review.
3. `challenger_1`: Isolated `mktemp -d` adversarial probes for `gatekeeper` & `vericite` (malformed inputs, edge cases, real package delegation, light/dark UI, Playwright/layout if available).
4. `challenger_2`: Isolated `mktemp -d` adversarial probes for `agentbox` & cross-product contract/server/CLI resilience.
5. `auditor_m1`: Forensic integrity audit of all 3 products verifying genuine package delegation, zero hardcoding/facades, zero external runtime dependencies.
