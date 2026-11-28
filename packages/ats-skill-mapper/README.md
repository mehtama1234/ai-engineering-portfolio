# ats-skill-mapper

`ats-skill-mapper` is a zero-dependency Python package that maps raw AI engineering job postings onto a controlled capability taxonomy and surfaces missing portfolio proof areas.

It parses section-level priority cues (`Requirements`, `Preferred`, inline cues), scores candidate portfolio artifacts based on documented metrics and reproducibility, and ranks concrete proof gaps by weighted urgency.

## Installation

```bash
pip install -e packages/ats-skill-mapper
```

## CLI Usage

Run the built-in Senior Applied AI Engineer demo:

```bash
ats-skill-mapper --demo
```

Inspect the default controlled AI capability taxonomy:

```bash
ats-skill-mapper --taxonomy
```

Map a local job posting against a portfolio JSON file:

```bash
ats-skill-mapper --posting job.txt --portfolio portfolio.json --role-title "Applied AI Engineer"
```

## Example Output

```json
{
  "role_title": "Senior Applied AI Engineer",
  "total_capabilities_detected": 7,
  "weighted_coverage_score": 0.2564,
  "required_coverage_score": 0.2895,
  "readiness_band": "significant_gap",
  "missing_proof_areas": [
    {
      "capability_id": "llm_evals",
      "capability_name": "LLM Evaluation & Regression Testing",
      "priority": "required",
      "gap_score": 2.4375,
      "recommended_artifacts": [
        "golden_eval_dataset",
        "automated_eval_harness",
        "error_taxonomy_report"
      ],
      "rationale": "Posting flags LLM Evaluation & Regression Testing as required (matched: golden dataset, llm evaluation, llm-as-a-judge, regression testing), but no portfolio artifact demonstrates this capability."
    }
  ]
}
```
