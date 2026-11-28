# ats-skill-mapper

`ats-skill-mapper` is a zero-dependency Python package that maps raw AI engineering job postings onto a controlled capability taxonomy, diffs requirements against a candidate's owned package list, generates ranked 4-week study & build plans, and builds multi-company comparison matrices.

It parses section-level priority cues (`Requirements`, `Preferred`, inline cues), scores candidate portfolio artifacts and owned packages based on documented metrics and reproducibility, and ranks concrete proof gaps by weighted urgency.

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

Diff a job posting against a candidate's owned package list (comma-separated slugs or JSON file):

```bash
ats-skill-mapper --demo --owned-packages "hybrid-rag-bm25,tool-calling-agent,json-schema-prompt-eval"
```

Generate a ranked 4-week study & build plan tailored to a target role:

```bash
ats-skill-mapper --demo --owned-packages "hybrid-rag-bm25,tool-calling-agent" --study-plan --hours-per-week 12
```

Build a multi-company comparison matrix with cross-company leverage gaps:

```bash
ats-skill-mapper --compare-companies demo
```

Run the deterministic scale/stress benchmark and print JSON receipts:

```bash
ats-skill-mapper --bench
```

## Python API

```python
from ats_skill_mapper import (
    OwnedPackage,
    build_company_comparison_matrix,
    default_company_comparison_demo,
    diff_owned_packages_against_posting,
    generate_four_week_plan,
)

diff = diff_owned_packages_against_posting(
    job_posting="Requirements\n- Automated LLM evals with golden datasets.\n- Hybrid RAG with BM25.",
    owned_packages=[
        OwnedPackage(
            package_id="hybrid-rag-bench",
            name="Hybrid RAG Benchmark",
            capabilities=("rag_retrieval",),
            evidence_types=("retrieval_recall_benchmark",),
        )
    ],
    role_title="Senior Applied AI Engineer",
)

plan = generate_four_week_plan(diff, hours_per_week=12.0)

companies, owned_slugs = default_company_comparison_demo()
matrix = build_company_comparison_matrix(companies, owned_packages=owned_slugs)
print(matrix.to_markdown_table())
```

## Example Benchmark Receipt (`--bench`)

```json
{
  "benchmark": "ats_skill_mapper_scale_stress",
  "parameters": {
    "num_postings": 16,
    "num_packages": 10,
    "num_companies": 6,
    "taxonomy_size": 10
  },
  "timings_ms": {
    "mapping_ms": 54.629,
    "skill_gap_diff_ms": 36.11,
    "study_plan_ms": 0.605,
    "company_matrix_ms": 21.273,
    "total_ms": 112.617
  },
  "verification": {
    "total_requirements_extracted": 96,
    "diffs_computed": 10,
    "plans_generated": 8,
    "matrix_companies": 6,
    "matrix_capability_columns": 10,
    "top_leverage_gap": "safety_guardrails",
    "deterministic_checksum": "61e5ee08763966be"
  }
}
```
