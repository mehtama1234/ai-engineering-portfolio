# Adversarial Challenger Report — `challenger_1_iter3` (M2 Iteration 3: Engines & APIs)

## Verdict
**APPROVE**

## Scope
Milestone M2 Iteration 3 regression & adversarial verification for:
- `products/inferlens` (5 wrapped packages)
- `products/trustplane` (10 wrapped packages)
- `products/dataforge` (5 wrapped packages)

All probes were executed in isolated `mktemp -d` directories and removed immediately after execution (`TMPDIR removed: YES`). No repository source files or tests were modified.

## Probe Results

### 1. Real Package Delegation (20/20 Wrapped Packages)
- Verified `WRAPPED_PACKAGES` and resolved `__file__` for every wrapped module:
  - **inferlens (5/5)**: `kv-cache-planner`, `batch-slo-sim`, `quant-tradeoff-lab`, `routing-fallback-sim`, `serving-cost-model` — all loaded from `packages/<slug>/src/`.
  - **trustplane (10/10)**: `prompt-inject-shield`, `pii-redaction-gate`, `model-card-auditor`, `policy-as-tests`, `incident-runbook-gen`, `clinical-hitl-gate`, `consent-lineage-kit`, `safety-case-builder`, `regulated-audit-pack`, `triage-abstention-lab` — all loaded from `packages/<slug>/src/`.
  - **dataforge (5/5)**: `pref-pair-auditor`, `dpo-rlhf-sim`, `synth-data-filter`, `leakage-detector`, `ablation-ledger` — all loaded from `packages/<slug>/src/`.
- **Total unique wrapped packages verified**: **20/20**.

### 2. Live HTTP Server Regression & Error Handling (`inferlens`, `trustplane`, `dataforge`)
- **`GET /api/health`**: HTTP 200 OK across all 3 servers (`status == "ok"`, exact `product` name, `package_count` = 5 / 10 / 5).
- **`GET /api/scenarios`**: HTTP 200 OK across all 3 servers (3 scenarios each).
- **`GET /` UI Compliance**: HTTP 200 `text/html; charset=utf-8` across all 3 servers; all 11 required `site/kit/tokens.css` variables present (`--page`, `--paper`, `--sand`, `--ink`, `--muted`, `--rust`, `--line`, `--line-strong`, `--peach-soft`, `--espresso`, `--on-espresso`); `@media (prefers-color-scheme: dark)` and `data-theme="dark"` present; zero external CDN `<link>`/`<script>`/`<img>` tags; zero banned clichés.
- **`POST /api/run` Valid Payloads**: HTTP 200 OK for `{}` and all 3 scenarios per product, returning all expected stages (5 / 10 / 5).
- **`POST /api/run` Malformed Inputs (HTTP 400)**: Syntax error JSON, truncated JSON, JSON array/string/int, and unknown `scenario_id` all return HTTP 400 with structured JSON error payloads across all 3 servers.
- **`POST /api/run` Null Nested Sections (HTTP 400)**:
  - `inferlens`: `kv_cache`, `batch_slo`, `quantization`, `routing`, `cost_model`, `routing.fault_window` -> all HTTP 400.
  - `trustplane`: `prompt`, `pii`, `model_card`, `policy_evidence`, `incident`, `clinical_hitl`, `consent`, `safety_case`, `triage_abstention`, `audit_pack`, `policy` -> all HTTP 400.
  - `dataforge`: `pref_audit_config`, `synth_filter_config`, `leakage_config`, `dpo_sim_config`, `ablation_config`, `preference_pairs`, `synthetic_samples`, `corpus_docs`, `benchmark_docs`, `ablation_runs`, non-dict `benchmark_item_scores` -> all HTTP 400.
- **Concurrency**: 12 parallel `POST /api/run` and `GET /api/health` requests per `ThreadingHTTPServer` all returned HTTP 200 OK with zero errors.
- **Parameter Sensitivity**: Verified live output changes for `inferlens` (`batch_size` 4 vs 64) and `dataforge` (`dpo_sim_config.beta` and top-level `beta` 0.05 vs 0.8).

### 3. TrustPlane PII `"BLOCKED"` Propagation
- Probed baseline scenario `compliant_clinical_release` with a synthetic SSN (`123-45-6789`) and `pii: {"mode": "pseudonymize", "block_on_types": ["SSN"]}` via live `POST /api/run`:
  - HTTP 200 OK
  - `stages["pii_redaction_gate"]["decision"] == "BLOCKED"`
  - `summary["decision"] == "block"` and top-level `decision == "block"`
  - `"pii_gate_blocked"` present in `summary["block_reasons"]` (`['pii_gate_blocked']`)
- Control probe with `block_on_types: []` and synthetic email (`alice@example.invalid`) confirmed `"pii_gate_blocked"` is NOT falsely emitted (`block_reasons == []`).

## Conclusion
Zero regressions and all Iteration 3 fixes verified cleanly. **APPROVE**.
