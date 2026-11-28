# drift-sentinel

Zero-dependency Python library and CLI for detecting distribution drift across numeric inputs, categorical features, model scores, and dense embeddings using Population Stability Index (PSI), Kullback-Leibler (KL) divergence, Jensen-Shannon (JS) divergence, two-sample Kolmogorov-Smirnov (KS) tests, and 1D Wasserstein-1 distance. Includes a SQLite sliding-window checkpoint store and structured webhook alert builders.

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

Run the deterministic scale/stress benchmark (metrics, SQLite sliding-window store, and webhook payload generation) and emit JSON receipts:

```bash
drift-sentinel --bench --seed 42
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

### Core Drift Monitoring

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

### Kolmogorov-Smirnov & Wasserstein-1 Metrics

```python
from drift_sentinel import compute_distribution_distances, compute_ks_2samp, compute_wasserstein_1

ks = compute_ks_2samp(ref_latencies, cur_latencies, alpha=0.05)
w1 = compute_wasserstein_1(ref_latencies, cur_latencies)
summary = compute_distribution_distances(ref_latencies, cur_latencies)
```

### SQLite Sliding-Window Checkpoint Store

```python
from drift_sentinel import SQLiteCheckpointStore

with SQLiteCheckpointStore("drift_state.sqlite3", max_windows=12) as store:
    store.record_window("latency_ms", cur_latencies, metadata={"region": "us-east"})
    recent_samples = store.get_sliding_window("latency_ms", window_count=4)
    store.save_report("latency_ms", report)
```

### Webhook Alert Payload Builder

```python
from drift_sentinel import WebhookAlertConfig, build_webhook_payload

cfg = WebhookAlertConfig(
    service_name="scoring-api",
    environment="production",
    min_severity="moderate",
    routing_key="pagerduty-key",
    runbook_url="https://runbooks.internal/drift",
)
signed_generic = build_webhook_payload(report, target="generic", config=cfg, signing_secret="secret")
slack_msg = build_webhook_payload(report, target="slack", config=cfg)
pagerduty_event = build_webhook_payload(report, target="pagerduty", config=cfg)
```
