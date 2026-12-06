# DataForge — Post-Training Data Hygiene & Ablation Workbench

DataForge is a zero-dependency Python 3.10+ workbench that orchestrates five post-training data quality, contamination, preference optimization, and statistical ablation packages into a single release gate.

## Architecture

```text
preference pairs + synthetic corpus + eval benchmarks + paired ablation runs
       │
       ├──► Stage 1: pref-pair-auditor  ──► length bias, ties, flips, transitivity cycles, debiased subset
       ├──► Stage 2: synth-data-filter  ──► MinHash dedup, complexity, Self-BLEU diversity curve, bin balance
       ├──► Stage 3: leakage-detector   ──► n-gram + 13-gram MinHash LSH contamination & inflation bounds
       ├──► Stage 4: dpo-rlhf-sim       ──► beta schedule comparison + DPO/IPO/SimPO/ORPO dynamics
       └──► Stage 5: ablation-ledger    ──► budget/seed audit, paired t-test, bootstrap, Holm-Bonferroni table
       │
       ▼
  Unified JSON Decision (`pass` | `warn` | `block`) + CLI + ThreadingHTTPServer UI/API
```

## Wrapped Packages

| Stage | Package | Module | Capabilities Exercised |
|---|---|---|---|
| 1 | `pref-pair-auditor` | `pref_pair_auditor` | `audit_preference_pairs`, `detect_transitivity_violations`, `compute_annotator_confusion_matrix`, `sample_debiased_subset` |
| 2 | `synth-data-filter` | `synth_data_filter` | `filter_dataset`, `cluster_near_duplicates`, `compute_self_bleu_curve`, `balance_difficulty_bins` |
| 3 | `leakage-detector` | `leakage_detector` | `ContaminationScanner.scan`, `MinHash13GramScanner.scan` (13-gram LSH + `InflationBounds`) |
| 4 | `dpo-rlhf-sim` | `dpo_rlhf_sim` | `generate_preference_dataset`, `compare_schedules`, `generate_reward_landscape`, `compare_preference_algorithms` |
| 5 | `ablation-ledger` | `ablation_ledger` | `AblationLedger.evaluate`, `apply_holm_bonferroni`, `bootstrap_paired_p_value`, `render_markdown_table` |

## Sample Scenarios (`data/sample_scenarios.json`)

1. `clean_release_candidate` — Balanced preference pairs, diverse synthetic samples, zero benchmark leakage, stable KL-regularized dynamics, and matched-budget ablations surviving Holm-Bonferroni (`pass`).
2. `contaminated_length_biased_corpus` — Verbosity-biased pairs with label flips and a 3-way transitivity cycle, near-duplicate synthetic templates, verbatim 13-gram benchmark contamination, and an over-budget ablation (`block`).
3. `aggressive_kl_collapse_ablation` — Clean corpus paired with an aggressive adversarial over-optimization schedule that induces KL collapse and compares three ablation variants (`block`).

## Quickstart

### CLI

```bash
# Run default scenario (clean_release_candidate)
PYTHONPATH=products/dataforge/src python3 -m dataforge.cli --demo

# Run a specific scenario
PYTHONPATH=products/dataforge/src python3 -m dataforge.cli --demo --scenario contaminated_length_biased_corpus

# Run deterministic benchmarks across all 5 packages
PYTHONPATH=products/dataforge/src python3 -m dataforge.cli --bench

# Export a JSON report to disk
PYTHONPATH=products/dataforge/src python3 -m dataforge.cli --export-report /tmp/dataforge_report.json

# Launch interactive light/dark UI + JSON API
PYTHONPATH=products/dataforge/src python3 -m dataforge.cli --serve --host 127.0.0.1 --port 8080
```

### HTTP API

- `GET /` — Interactive single-page light/dark UI
- `GET /api/health` — Service health and wrapped package inventory
- `GET /api/scenarios` — Full sample scenario definitions
- `POST /api/run` — Execute the 5-stage pipeline with scenario selection and parameter overrides
- `GET /api/bench` — Run deterministic 5-package benchmarks

Sample `POST /api/run` payload:

```json
{
  "scenario_id": "clean_release_candidate",
  "beta": 0.25,
  "learning_rate": 0.22,
  "jaccard_threshold": 0.72,
  "max_allowed_contamination": 0.10,
  "landscape": "clean"
}
```

### Tests

```bash
PYTHONPATH=products/dataforge/src pytest -q products/dataforge/tests
pytest -q products/dataforge/tests
```
