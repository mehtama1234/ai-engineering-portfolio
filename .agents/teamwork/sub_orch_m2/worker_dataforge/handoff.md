# Handoff: `worker_dataforge` — `products/dataforge`

## Summary
Implemented `products/dataforge` (**DataForge — Post-Training Data Hygiene & Ablation Workbench**), genuinely composing all 5 wrapped zero-dependency packages (`pref-pair-auditor`, `dpo-rlhf-sim`, `synth-data-filter`, `leakage-detector`, `ablation-ledger`) via real imports, real execution, parameter-sensitive workflows, 3 deterministic zero-PII scenarios, CLI (`--demo`, `--bench`, `--serve`, `--scenario`, `--export-report`), stdlib `ThreadingHTTPServer` interactive light/dark UI + JSON API, README, and unit + integration tests.

## Files Created (Exclusive Scope: `products/dataforge/**`)
1. `products/dataforge/pyproject.toml` — `setuptools>=68`, `requires-python = ">=3.10"`, `dependencies = []`, `[project.scripts] dataforge = "dataforge.cli:main"`.
2. `products/dataforge/README.md` — architecture diagram, wrapped packages table, scenarios, CLI/API quickstart, sample `POST /api/run` payload, test commands.
3. `products/dataforge/data/sample_scenarios.json` — 3 deterministic, zero-PII scenarios:
   - `clean_release_candidate` (`pass`)
   - `contaminated_length_biased_corpus` (`block`)
   - `aggressive_kl_collapse_ablation` (`block`)
4. `products/dataforge/src/dataforge/_bootstrap.py` — idempotent stdlib-only `sys.path` registration for all 5 `packages/<slug>/src` directories.
5. `products/dataforge/src/dataforge/__init__.py` — re-exports `WRAPPED_PACKAGES`, `bootstrap_packages`, `ProductEngine`, `DataForgeEngine`, `run_demo`, `run_benchmark`, `create_server`.
6. `products/dataforge/src/dataforge/engine.py` — `DataForgeEngine` (`ProductEngine` alias) genuinely invoking:
   - `pref_pair_auditor`: `audit_preference_pairs`, `detect_transitivity_violations`, `compute_annotator_confusion_matrix`, `sample_debiased_subset`
   - `synth_data_filter`: `filter_dataset`, `cluster_near_duplicates`, `compute_self_bleu_curve`, `balance_difficulty_bins`
   - `leakage_detector`: `ContaminationScanner.scan` + `MinHash13GramScanner.scan` (13-gram LSH + `InflationBounds`)
   - `dpo_rlhf_sim`: `generate_preference_dataset`, `compare_schedules`, `generate_reward_landscape`, `compare_preference_algorithms`
   - `ablation_ledger`: `AblationLedger.evaluate`, `apply_holm_bonferroni`, `bootstrap_paired_p_value`, `render_markdown_table`
7. `products/dataforge/src/dataforge/server.py` — `create_server(host="127.0.0.1", port=0) -> ThreadingHTTPServer` serving:
   - `GET /`: responsive light/dark single-page UI using `site/kit/tokens.css`-compatible CSS variables (`--page`, `--paper`, `--sand`, `--ink`, `--muted`, `--rust`, `--line`, `--line-strong`, `--peach-soft`, `--espresso`, `--on-espresso`), `@media (prefers-color-scheme: dark)` + `[data-theme="dark"]` toggle, zero CDN assets, zero banned clichés, scenario selector + parameter/JSON override editor + stage-by-stage results.
   - `GET /api/health`, `GET /api/scenarios`, `POST /api/run` (valid 200 / invalid 400 JSON), `GET /api/bench`.
8. `products/dataforge/src/dataforge/cli.py` — `--demo`, `--bench`, `--serve`, `--host`, `--port`, `--scenario`, `--export-report`.
9. `products/dataforge/tests/test_dataforge.py` — 8 unit + integration tests exercising all 3 scenarios, real parameter sensitivity across all 5 packages, benchmarks, CLI flags, and live HTTP server endpoints + guardrails.

## Verification Commands & Exact Outputs (Run from `/home/antigravity/mehtama1234/ai-engineering-portfolio`)

1. `PYTHONPATH=products/dataforge/src pytest -q products/dataforge/tests`
   ```text
   ........                                                                 [100%]
   8 passed in 2.63s
   ```
2. `pytest -q products/dataforge/tests`
   ```text
   ........                                                                 [100%]
   8 passed in 2.65s
   ```
3. `PYTHONPATH=products/dataforge/src python3 -m dataforge.cli --demo`
   - Exit code `0`, valid JSON:
   ```text
   DEMO: dataforge ok pass ['pref-pair-auditor', 'dpo-rlhf-sim', 'synth-data-filter', 'leakage-detector', 'ablation-ledger'] {'decision': 'pass', 'block_reasons': [], 'warn_reasons': [], 'pref_longer_chosen_rate': 0.3333, 'pref_transitivity_cycles': 0, 'pref_debiased_count': 5, 'synth_keep_rate': 1.0, 'synth_diversity_index': 1.0, 'leakage_max_contamination_rate': 0.0, 'dpo_best_schedule': 'ipo_cosine', 'dpo_best_algorithm': 'dpo', 'dpo_kl_collapsed_count': 0, 'ablation_promoted_variants': ['dpo_debiased_v2', 'ipo_kl_adaptive'], 'ablation_budget_violations': []}
   ```
4. `PYTHONPATH=products/dataforge/src python3 -m dataforge.cli --bench`
   - Exit code `0`, valid JSON:
   ```text
   BENCH: dataforge ok 176.01 ['pref-pair-auditor', 'dpo-rlhf-sim', 'synth-data-filter', 'leakage-detector', 'ablation-ledger']
   ```
5. `PYTHONPATH=products/dataforge/src python3 -m dataforge.cli --export-report /tmp/dataforge_report.json && rm -f /tmp/dataforge_report.json`
   - Exit code `0`:
   ```text
   {"status": "ok", "exported_to": "/tmp/dataforge_report.json", "decision": "pass"}
   ```
6. Guardrail scan across all 9 files in `products/dataforge/`:
   ```text
   GUARDRAILS OK: zero banned cliches, zero external CDN assets.
   ```
