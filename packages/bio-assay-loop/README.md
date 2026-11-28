# bio-assay-loop

Zero-dependency Python library and CLI for lab-in-the-loop candidate ranking. It combines in-silico model priors with wet-lab assay measurements weighted by assay provenance quality (`Z'`-factor and replicate count), computes calibrated posterior uncertainty intervals, adapts exploration from empirical hit-rate feedback, and provides batch acquisition selection, inter-batch z-score normalization, and longitudinal hit-rate tracking.

## Install

```bash
pip install -e packages/bio-assay-loop
```

## Core & Extension Capabilities

- **Provenance-weighted posterior fusion** (`AssayLoopRanker`, `compute_posterior`): Fuses Gaussian priors with `Z'`-factor and replicate-weighted wet-lab readouts.
- **UCB & Expected Improvement batch acquisition** (`BatchAcquisitionSelector`, `NumericCandidate`): Selects numeric candidate batches using Upper Confidence Bound (UCB) or Expected Improvement (EI) with optional RBF local diversity penalization and cost/budget constraints.
- **Z-score batch normalization** (`BatchNormalizer`): Standardizes assay measurements per `batch_id` to remove inter-batch shift and scale drift, with safe handling for single-sample or zero-variance batches and optional z-score clipping.
- **Experiment hit-rate tracker** (`ExperimentHitRateTracker`): Tracks per-round, cumulative, and rolling-window hit rates with Wilson confidence intervals, enrichment factors, linear trend slope, and regression alerting.

## CLI Usage

Run the built-in demonstration loop:

```bash
bio-assay-loop --demo --strategy ucb --batch-size 2
```

Run against a custom JSON input file:

```bash
bio-assay-loop --input loop_state.json --strategy ei --batch-size 3
```

Run the deterministic scale benchmark and emit JSON receipts:

```bash
bio-assay-loop --bench
```

## Example Output

```json
{
  "effective_beta": 1.3,
  "hit_rate_summary": {
    "beta_adjustment": -0.2,
    "observed_hit_rate": 0.5,
    "smoothed_hit_rate": 0.5,
    "target_hit_rate": 0.4,
    "total_hits": 1,
    "total_tested": 2,
    "wilson_ci_high": 0.905746,
    "wilson_ci_low": 0.094254
  },
  "hit_threshold": 7.0,
  "provenance_audit": {
    "low_z_prime_assays": [
      "ASSAY-FRET-04"
    ],
    "mean_z_prime": 0.515,
    "total_measurements": 2,
    "unique_assays": 2,
    "unique_batches": 1
  },
  "recommended_batch": [
    "CMPD-102",
    "CMPD-105"
  ],
  "round_index": 1,
  "strategy": "ucb"
}
```
