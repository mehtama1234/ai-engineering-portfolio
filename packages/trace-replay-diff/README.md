# trace-replay-diff

Compare execution traces between two model versions to isolate regressions in tool calls, latency, and final output. Uses only the Python 3.10+ standard library.

## Install

```bash
pip install -e packages/trace-replay-diff
```

## CLI Usage

Run the built-in two-task demo:

```bash
trace-replay-diff --demo
```

Compare two trace JSON or OpenTelemetry span JSONL files and optionally write a differential flamegraph SVG:

```bash
trace-replay-diff \
  --baseline baseline_spans.jsonl \
  --candidate candidate_spans.jsonl \
  --flamegraph-svg diff_flamegraph.svg \
  --latency-ratio 1.25 \
  --similarity-floor 0.85
```

Run the built-in deterministic scale benchmark (OTel JSONL round-trip, suite diff, Levenshtein alignment, and flamegraph SVG export):

```bash
trace-replay-diff --bench
```

## Extensions API

- **OpenTelemetry JSONL ingestion**: `ingest_otel_jsonl` parses both flat OTel span JSONL lines and OTLP `resourceSpans` envelopes into `ExecutionTrace` objects, preserving parent-child span timing metadata. `export_traces_to_otel_jsonl` serializes traces back to flat OTel JSONL.
- **Levenshtein tool-call alignment**: `align_tool_calls_levenshtein` runs exact Wagner-Fischer dynamic programming with deterministic backtracking, configurable edit costs, and structured argument diffs on matched tool names.
- **Flamegraph SVG export**: `export_flamegraph_svg` and `export_diff_flamegraph_svg` render standalone, XML-escaped SVG flamegraphs highlighting span hierarchy and per-step latency deltas.

## Example Output

```json
{
  "baseline_model": "model-v1.4",
  "candidate_model": "model-v1.5-rc1",
  "matched_tasks": 2,
  "mean_output_similarity": 0.7279,
  "p50_latency_delta_ms": 180.5,
  "p95_latency_delta_ms": 351.05,
  "verdict_counts": {
    "fail": 1,
    "pass": 1,
    "warn": 0
  },
  "worst_tasks": [
    {
      "finding_count": 4,
      "latency_delta_ms": 370.0,
      "output_similarity": 0.4557,
      "regression_score": 87.0,
      "task_id": "refund-eligibility",
      "verdict": "fail"
    }
  ]
}
```
