# drift-sentinel

Zero-dependency Python library and CLI for detecting distribution drift across numeric inputs, categorical features, model scores, and dense embeddings using Population Stability Index (PSI), Kullback-Leibler (KL) divergence, Jensen-Shannon (JS) divergence, and 1D Wasserstein distance.

## Install

```bash
pip install -e packages/drift-sentinel
```

Requires Python 3.10+ with no external runtime dependencies.

## CLI Usage

Run the deterministic built-in demo covering numeric inputs, model scores, categorical traffic mix, and 8D embeddings:

```bash
drift-sentinel --demo
```

Evaluate a custom JSON batch containing `reference` and `current` distributions:

```bash
drift-sentinel --input batch.json --bins 10 --moderate-psi 0.10 --critical-psi 0.25
```

## Example Output

```json
{
  "overall_status": "critical",
  "feature_count": 3,
  "embedding_count": 1,
  "severity_counts": {
    "stable": 1,
    "moderate": 0,
    "critical": 3
  },
  "alerts": [
    "[CRITICAL] score 'fraud_score': PSI=1.4182, KL=0.7391",
    "[CRITICAL] categorical 'channel': PSI=2.5734, KL=0.1462",
    "[CRITICAL] embedding 'query_embedding': centroid_sim_PSI=0.3125, mean_dim_PSI=0.2941"
  ]
}
```

## Python API

```python
from drift_sentinel import DriftSentinel

sentinel = DriftSentinel(bins=10)
sentinel.fit_numeric("latency_ms", ref_latencies)
sentinel.fit_scores("risk_score", ref_scores)
sentinel.fit_categorical("channel", ref_channels)
sentinel.fit_embeddings("query_embedding", ref_vectors)

report = sentinel.evaluate(
    numeric={"latency_ms": cur_latencies},
    scores={"risk_score": cur_scores},
    categorical={"channel": cur_channels},
    embeddings={"query_embedding": cur_vectors},
)
print(report.overall_status, report.alerts)
```
