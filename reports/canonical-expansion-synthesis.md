# Canonical Deduplicated AI Jobs Expansion Synthesis

This report is generated directly from the URL-deduplicated SQLite canonical store (`data/canonical/expansion.sqlite`).
All counts reflect **unique job posting URLs** mapped onto the controlled 15-theme taxonomy rather than raw multi-cycle capture counts.

## Deduplication & Normalization Audit

- **Raw promoted captures ingested:** 12,222
- **Unique canonical postings (by URL):** 3,470
- **Duplicate captures collapsed:** 8,752 (71.61%)
- **Unique companies:** 389
- **Controlled taxonomy themes:** 15 (collapsed from N/A free-text theme variants)
- **Single-capture postings:** 1,788 | **Recurring postings (2+ cycles):** 1,682

## Controlled Theme Distribution (Unique Postings)

| ID | Canonical Theme | Unique Postings | Unique Companies | Raw Captures | Research Chapter |
|---|---|---:|---:|---:|---|
| `T15` | Vertical & Enterprise Domain AI | 570 | 72 | 1315 | `docs/job-topic-research/cross-topic-synthesis.md` |
| `T06` | AI Security, Privacy & Governance | 497 | 106 | 1869 | `docs/job-topic-research/t06-ai-security-privacy-governance.md` |
| `T11` | Applied AI Product & Customer Deployment | 404 | 121 | 1267 | `docs/job-topic-research/t11-applied-ai-product-customer-deployment.md` |
| `T07` | Robotics & Physical AI | 393 | 40 | 1037 | `docs/job-topic-research/t07-robotics-physical-ai.md` |
| `T08` | AI Hardware & Accelerator Systems | 373 | 35 | 992 | `docs/job-topic-research/t08-ai-hardware-accelerator-systems.md` |
| `T04` | AI Infrastructure, Inference & Serving | 338 | 76 | 1432 | `docs/job-topic-research/t04-ai-infrastructure-inference-serving.md` |
| `T03` | AI Agents & Developer Workflows | 154 | 50 | 604 | `docs/job-topic-research/t03-ai-agents-developer-workflows.md` |
| `T13` | Energy, Climate & Industrial AI | 154 | 49 | 383 | `docs/job-topic-research/t13-energy-climate-infrastructure-ai.md` |
| `T01` | AI Evaluation & Observability | 148 | 58 | 965 | `docs/job-topic-research/t01-ai-evaluation-observability.md` |
| `T09` | Scientific & Biomedical AI | 107 | 21 | 688 | `docs/job-topic-research/t09-scientific-biomedical-ai.md` |
| `T02` | AI Data, Retrieval & Knowledge Systems | 102 | 42 | 485 | `docs/job-topic-research/t02-ai-data-retrieval-knowledge.md` |
| `T12` | Voice, Audio & Real-Time Multimodal AI | 72 | 33 | 275 | `docs/job-topic-research/t12-voice-audio-realtime-multimodal.md` |
| `T05` | Frontier Model Training & Post-Training | 65 | 17 | 383 | `docs/job-topic-research/t05-frontier-model-training-posttraining.md` |
| `T10` | Clinical & Regulated Healthcare AI | 61 | 19 | 468 | `docs/job-topic-research/t10-clinical-regulated-ai.md` |
| `T14` | Aerospace, Defense & Autonomy Assurance | 32 | 10 | 59 | `docs/job-topic-research/t14-civilian-aerospace-autonomy-assurance.md` |

## Top 20 Companies by Unique Postings

| Company | Unique Postings | Primary Theme | Distinct Themes |
|---|---:|---|---:|
| OpenAI | 224 | `T11` Applied AI Product & Customer Deployment | 12 |
| Motive | 210 | `T15` Vertical & Enterprise Domain AI | 5 |
| Tenstorrent | 165 | `T08` AI Hardware & Accelerator Systems | 6 |
| Figure AI | 107 | `T07` Robotics & Physical AI | 3 |
| Apptronik | 90 | `T07` Robotics & Physical AI | 3 |
| CoreWeave | 87 | `T04` AI Infrastructure, Inference & Serving | 8 |
| Cohere | 81 | `T15` Vertical & Enterprise Domain AI | 9 |
| Agility Robotics | 74 | `T07` Robotics & Physical AI | 5 |
| SambaNova Systems | 73 | `T08` AI Hardware & Accelerator Systems | 3 |
| Anthropic | 67 | `T06` AI Security, Privacy & Governance | 8 |
| Suno | 57 | `T06` AI Security, Privacy & Governance | 1 |
| Harvey | 51 | `T15` Vertical & Enterprise Domain AI | 7 |
| Etched | 48 | `T08` AI Hardware & Accelerator Systems | 5 |
| Writer | 39 | `T03` AI Agents & Developer Workflows | 3 |
| Reflection AI | 39 | `T15` Vertical & Enterprise Domain AI | 4 |
| Samsara | 38 | `T15` Vertical & Enterprise Domain AI | 8 |
| Chainguard | 34 | `T06` AI Security, Privacy & Governance | 5 |
| Databricks | 34 | `T02` AI Data, Retrieval & Knowledge Systems | 6 |
| Isomorphic Labs | 33 | `T09` Scientific & Biomedical AI | 2 |
| Lambda | 32 | `T04` AI Infrastructure, Inference & Serving | 3 |

## Method & Limitations

- URL canonicalization strips tracking query parameters (`utm_*`, `gh_src`, `lever-*`, etc.) and normalizes trailing slashes.
- Company counts reflect public ATS availability and selection scope, not total employer hiring volume or market share.
- Raw historical theme labels and exact evidence spans remain preserved inside `data/canonical/expansion.sqlite`.
