# Milestone M2 Decomposition & Disjoint Ownership (`SCOPE.md`)

| Unit | Worker | Exclusive Write Paths | Wrapped Packages | Catalog Lines (`catalog_body.md`) |
|---|---|---|---|---|
| M2-A | `worker_inferlens` | `products/inferlens/**` | `kv-cache-planner`, `batch-slo-sim`, `quant-tradeoff-lab`, `routing-fallback-sim`, `serving-cost-model` (5) | `486–640` |
| M2-B | `worker_trustplane` | `products/trustplane/**` | `prompt-inject-shield`, `pii-redaction-gate`, `model-card-auditor`, `policy-as-tests`, `incident-runbook-gen`, `clinical-hitl-gate`, `consent-lineage-kit`, `safety-case-builder`, `regulated-audit-pack`, `triage-abstention-lab` (10) | `641–981` |
| M2-C | `worker_dataforge` | `products/dataforge/**` | `pref-pair-auditor`, `dpo-rlhf-sim`, `synth-data-filter`, `leakage-detector`, `ablation-ledger` (5) | `982–1151` |

## Verification Wave (Post-Implementation)
- `reviewer_1` (Primary Reviewer): Full target-scoped pytest + CLI (`--demo`, `--bench`, `--export-report`) + live HTTP server checks across all 3 products.
- `reviewer_2` (Secondary Reviewer): Independent code/interface/guardrail review (tokens, light/dark, zero CDN, zero clichés, README, pyproject, error handling) + targeted checks.
- `challenger_1` (Adversarial Challenger — Engines & APIs): Isolated temp-dir probes testing edge cases, malformed inputs, 400 error handling, real package delegation (non-hardcoded sensitivity to input changes) across all 20 wrapped packages.
- `challenger_2` (Adversarial Challenger — UI, CLI & Guardrails): Isolated temp-dir probes testing HTML UI rendering, CSS token compliance, light/dark, zero CDN, zero clichés, CLI flags, concurrent HTTP requests, and zero external deps.
- `auditor_m2` (Forensic Auditor): Independent intermediate milestone audit verifying genuine implementation of all 20 wrapped packages across all 3 products, zero cheating/hardcoding/facades, zero external runtime dependencies. Binary veto on INTEGRITY VIOLATION.
