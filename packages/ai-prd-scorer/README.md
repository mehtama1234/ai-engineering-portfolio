# ai-prd-scorer

Structured AI product-spec linter with zero external runtime dependencies.

It scores an AI product requirement document (PRD) in JSON or Markdown against four required gates:

1. **Named user** — concrete operational role and workflow trigger (flags vague personas like "all users").
2. **Non-AI baseline** — documented deterministic or manual alternative with measured performance and stated limitation.
3. **Failure cost** — named model failure modes, quantified operational or financial impact, and fallback mitigation.
4. **Exit criteria** — numeric launch thresholds, evaluation sample or window, and explicit rollback or kill triggers.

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
