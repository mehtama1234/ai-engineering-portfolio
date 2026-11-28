# ai-prd-scorer

Structured AI product-spec linter and Markdown PRD gate extractor with zero external runtime dependencies.

It scores an AI product requirement document (PRD) in JSON or Markdown against four required gates:

1. **Named user** — concrete operational role and workflow trigger (flags vague personas like "all users").
2. **Non-AI baseline** — documented deterministic or manual alternative with measured performance and stated limitation.
3. **Failure cost** — named model failure modes, quantified operational or financial impact, and fallback mitigation.
4. **Exit criteria** — numeric launch thresholds, evaluation sample or window, and explicit rollback or kill triggers.

## Structured Markdown PRD Extraction

`parse_structured_markdown_prd()` and `analyze_markdown_prd()` parse Markdown PRDs (ignoring fenced code blocks and stripping YAML frontmatter) to extract:

- **Explicit hypotheses** with falsifiability checks (numeric targets and comparators).
- **Non-AI baselines** (mechanism, quantitative metrics, and stated limitation).
- **Latency and cost budgets** from both prose and Markdown tables, including anomaly detection for non-positive caps or inverted latency percentiles (`p50 > p95`).
- **Go/no-go kill criteria** verified for numeric trigger thresholds.
- **Actionable rewrite suggestions** with concrete drop-in Markdown templates for every missing or under-specified gate.

## Install

```bash
pip install -e packages/ai-prd-scorer
```

## CLI Usage

Run the built-in strong vs. weak PRD comparison:

```bash
ai-prd-scorer --demo
```

Lint a JSON or Markdown PRD file (add `--strict` to exit with code `1` unless `status == "pass"`):

```bash
ai-prd-scorer --input path/to/prd.md --strict
```

Run full structured Markdown extraction (hypotheses, non-AI baselines, latency/cost budgets, kill criteria, and rewrite suggestions):

```bash
ai-prd-scorer --input path/to/prd.md --extract --strict
```

Run the deterministic scale benchmark and print JSON latency/throughput receipts:

```bash
ai-prd-scorer --bench
```

## Python API

```python
from ai_prd_scorer import parse_structured_markdown_prd

parsed = parse_structured_markdown_prd(markdown_text)
print(parsed.go_no_go_verdict, parsed.readiness_score)
for suggestion in parsed.rewrite_suggestions:
    print(suggestion.code, "->", suggestion.suggested_rewrite)
```

## Example Output

```json
{
  "blocking_issues": [],
  "grade": "A",
  "overall_score": 100.0,
  "status": "pass",
  "title": "Billing Dispute Triage Assistant"
}
```
