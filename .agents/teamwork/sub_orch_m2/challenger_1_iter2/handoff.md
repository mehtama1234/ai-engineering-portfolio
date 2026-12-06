# Challenger 1 (Engines & APIs) Adversarial Verification Report — Milestone M2 (Iteration 2)

**Verdict: `APPROVE`**

## Summary
Executed isolated adversarial probe suites (created in fresh `mktemp -d` directories and automatically removed on exit via `trap 'rm -rf "$TMPDIR"' EXIT`; zero repository files modified) across all three M2 products (`products/inferlens`, `products/trustplane`, `products/dataforge`).

Both Iteration 1 defects are fully resolved, all 20/20 wrapped packages load directly from `packages/<slug>/src`, parameter sensitivity proves genuine delegation with zero hardcoded outputs, HTTP error handling returns clean JSON with zero connection drops, and 12× concurrent mixed requests succeed 100%.

---

## Detailed Probe Results

### 1. Re-Probe Iteration 1 Defect 1 (`trustplane` PII Block) — PASS
- **Direct engine repro**:
  `TrustPlaneEngine().run_workflow({"scenario_id": "compliant_clinical_release", "prompt": {"text": "Patient contact SSN 123-45-6789 for billing."}, "pii": {"mode": "pseudonymize", "block_on_types": ["SSN"]}})`
  - `stages["pii_redaction_gate"]["decision"] == "BLOCKED"`
  - Top-level `decision == "block"`
  - `"pii_gate_blocked"` present in `summary["block_reasons"]` (`['pii_gate_blocked']`)
- **HTTP `POST /api/run` repro**: Returned `200` JSON with `stages.pii_redaction_gate.decision == "BLOCKED"`, top-level `decision == "block"`, and `"pii_gate_blocked"` in `summary.block_reasons`.
- **Non-blocking control** (`block_on_types: ["API_KEY"]` with SSN text): Did not falsely block (`decision == "warn"`, `block_reasons == []`).

### 2. Re-Probe Iteration 1 Defect 2 (`null` & Non-Dict Nested Sections via HTTP `POST /api/run`) — PASS
Tested every nested config/list section across all three products with `null`, `"not_a_dict"`/`"not_a_list"`, `42`, and `[1, 2, 3]`/`{"k": "v"}`:
- **`inferlens`**: **24/24** clean HTTP `400` valid JSON across `kv_cache`, `batch_slo`, `quantization`, `routing`, `cost_model`, and `routing.fault_window` (zero socket drops / `RemoteDisconnected`).
- **`trustplane`**: **40/40** clean HTTP `400` valid JSON across all 10 top-level nested dict sections (`prompt`, `pii`, `model_card`, `policy_evidence`, `incident`, `clinical_hitl`, `consent`, `safety_case`, `triage_abstention`, `audit_pack`). Nested `model_card` subfields (`intended_use`, `owner`, `review`) set to `null`/non-dict are evaluated cleanly by `model-card-auditor` (`status: "fail"`, top-level `decision: "block"`) with zero crashes or socket drops.
- **`dataforge`**: **43/44** clean HTTP `400` valid JSON across all 5 config dict sections (`pref_audit_config`, `synth_filter_config`, `leakage_config`, `dpo_sim_config`, `ablation_config`) and all list sections (`preference_pairs`, `synthetic_samples`, `benchmark_docs`, `corpus_docs`, `ablation_runs`, `benchmark_item_scores` non-list types); optional `benchmark_item_scores: null` handled gracefully with HTTP `200` JSON. Zero socket drops.
- **Top-level malformed payloads** (all 3 products): Invalid JSON, `[1,2,3]`, `"hello"`, `null`, invalid UTF-8 bytes, and unknown `scenario_id` all returned clean HTTP `400` valid JSON.
- **Post-adversarial health**: `GET /api/health` returned `200` `{"status": "ok", ...}` on all 3 servers after the full malformed-input blast.

### 3. Real Package Loading (`sys.modules` from `packages/<slug>/src`) — PASS (20/20)
Verified in fresh isolated subprocesses executing `run_workflow()` + `run_benchmark()`:
- **`inferlens`** (5/5): `kv-cache-planner`, `batch-slo-sim`, `quant-tradeoff-lab`, `routing-fallback-sim`, `serving-cost-model`.
- **`trustplane`** (10/10): `prompt-inject-shield`, `pii-redaction-gate`, `model-card-auditor`, `policy-as-tests`, `incident-runbook-gen`, `clinical-hitl-gate`, `consent-lineage-kit`, `safety-case-builder`, `regulated-audit-pack`, `triage-abstention-lab`.
- **`dataforge`** (5/5): `pref-pair-auditor`, `dpo-rlhf-sim`, `synth-data-filter`, `leakage-detector`, `ablation-ledger`.

### 4. Parameter Sensitivity & Concurrency — PASS
- **`inferlens`**:
  - `batch_size` `4 → 64`: `per_rank_gib` `0.097656 → 1.269531`
  - `prompt_tokens` `512 → 8192`: `per_rank_gib` `0.097656 → 1.269531`
  - `precision` `fp16 → fp8`: `per_rank_gib` halved (`2.539062 → 1.269531`)
  - `hourly_gpu_cost_usd` `\$1 → \$10`: `monthly_self_hosted_cost_usd` `26732.95 → 257474.53`
  - `arrival_rate_rps` `1 → 40`: `colocated_ttft_p95_ms` `83.482 → 4434.538`
- **`trustplane`**:
  - Prompt injection raised `risk_score` `0.0 → 92.75` and flipped `decision` to `"block"`.
  - Consent revocation raised `rtbf_tainted_count` `0 → 3`.
  - Safety case orphan claim injection raised `orphan_claim_count` `0 → 2`.
- **`dataforge`**:
  - Benchmark leakage injection raised `leakage_max_contamination_rate` `0.0 → 0.25` and flipped `decision` to `"block"`.
  - DPO `beta`/`learning_rate` mutation shifted `stages["dpo_rlhf_sim"]` dynamics output.
- **Concurrency (all 3 products)**: 12× concurrent mixed `POST /api/run` requests (8 valid `200` + 4 malformed `400`) completed 100% cleanly on every server with zero dropped connections or race errors.

---

## Final Verdict
**`APPROVE`** — All Iteration 1 defects are verified fixed, and all M2 engine, API, delegation, error-handling, and concurrency adversarial probes pass.
