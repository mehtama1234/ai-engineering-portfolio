# AI Jobs topic research index

Snapshot date: 2026-11-23

This index tracks the separate 14-topic synthesis requested in `goals/ai-jobs-topic-research.md`. It is intentionally not a replacement for the repository root `GOAL.md` or the existing continuous-research goal. The current checkout contains substantial untracked refresh output; this work must remain docs-only and must not absorb or reset those files.

Cross-topic synthesis: [cross-topic-synthesis.md](cross-topic-synthesis.md). Latest resume record: [checkpoint-2026-11-23.md](checkpoint-2026-11-23.md).

Evidence audit: [evidence-audit-2026-11-23.md](evidence-audit-2026-11-23.md).

## Evidence starting point

- Role evidence: `reports/adjudicated-capability-report.md`, `reports/job-evidence-gaps.md`, `reports/research-entry-2026-11-17.md`.
- Existing continuous research: `goals/continuous-ai-jobs-research-2026-11-17.md` and `reports/continuous-ai-jobs-research-current.md`.
- Existing practitioner-oriented notes: `tutorials/notes/` and `tutorials/sources.jsonl`.
- Current repository state: branch `main`, local commit history ahead of `origin/main`, with 217 untracked refresh/report artifacts present at the start of this assignment. Those artifacts are preserved and are not treated as this assignment's changes.
- Evidence rule: existing repository material is a lead and source layer. A chapter is not complete merely because a topic appears in a report or tutorial note; claims need claim-level provenance and evidence labels.

## Progress table

| ID | Topic | Chapter | Status | Existing evidence to inspect first | Open gap at kickoff |
|---|---|---|---|---|---|
| T01 | AI evaluation and observability | [chapter](t01-ai-evaluation-observability.md) | complete for this snapshot | `tutorials/notes/llm-evaluation-and-safety.md`; evaluation/observability checkpoints in `reports/research-entry-2026-11-17.md`; T01 source register | Abstract-only judge evidence and task-specific transfer limits remain explicit |
| T02 | AI data, retrieval, and knowledge systems | [chapter](t02-ai-data-retrieval-knowledge.md) | complete for this snapshot | `tutorials/notes/rag-and-context-engineering.md`; `tutorials/notes/ai-data-and-platform-engineering.md`; T02 source register | Workload-specific retrieval results and vendor-doc limits remain explicit |
| T03 | AI agents and developer workflows | [chapter](t03-ai-agents-developer-workflows.md) | complete for this snapshot | `tutorials/notes/agents-and-tool-systems.md`; agent workflow checkpoints; T03 source register | Abstract-level benchmark access and limited multi-agent evidence remain explicit |
| T04 | AI infrastructure, inference, and serving | [chapter](t04-ai-infrastructure-inference-serving.md) | complete for this snapshot | `tutorials/notes/inference-and-serving.md`; inference/runtime checkpoints; T04 source register | Results remain conditional on workload, system, and quality boundary |
| T05 | Frontier-model training and post-training | [chapter](t05-frontier-model-training-posttraining.md) | complete for this snapshot | `tutorials/notes/post-training-and-preference-optimization.md`; post-training checkpoints; T05 source register | Budget, leakage, and comparison limits remain explicit |
| T06 | AI security, privacy, and governance | [chapter](t06-ai-security-privacy-governance.md) | complete for this snapshot | `tutorials/notes/ai-governance-and-responsible-delivery.md`; security/governance reports; T06 source register | Guidance is not certification; residual risk remains explicit |
| T07 | Robotics and physical AI | [chapter](t07-robotics-physical-ai.md) | complete for this snapshot | robotics and physical-AI checkpoints in `reports/research-entry-2026-11-17.md`; T07 source register | Robot/task-specific and abstract-only recovery limits remain explicit |
| T08 | AI hardware and accelerator systems | [chapter](t08-ai-hardware-accelerator-systems.md) | complete for this snapshot | hardware/accelerator checkpoints and existing hardware research; T08 source register | No new board/product measurement; benchmark scope remains explicit |
| T09 | Scientific and biomedical AI | [chapter](t09-scientific-biomedical-ai.md) | complete for this snapshot | scientific/biomedical checkpoints and capability reports; T09 source register | Materials-specific and proof-of-concept evidence limits remain explicit |
| T10 | Clinical and regulated AI | [chapter](t10-clinical-regulated-ai.md) | complete for this snapshot | `tutorials/notes/healthcare-and-regulated-ai.md`; clinical checkpoints; T10 source register | Guidance is not approval; prospective-validation limits remain explicit |
| T11 | Applied AI product and customer deployment | [chapter](t11-applied-ai-product-customer-deployment.md) | complete for this snapshot | `tutorials/notes/ai-product-and-transformation.md`; product checkpoints; T11 source register | No causal ROI claim; local baseline and adoption measurement remain necessary |
| T12 | Voice, audio, and real-time multimodal AI | [chapter](t12-voice-audio-realtime-multimodal.md) | complete for this snapshot | voice/audio and multimodal checkpoint entries; T12 source register | Protocol- and system-version-specific benchmark limits remain explicit |
| T13 | Energy, climate, and infrastructure AI | [chapter](t13-energy-climate-infrastructure-ai.md) | complete for this snapshot | energy/climate checkpoint entries; T13 source register | No measured savings claim; region, plant, and simulation limits remain explicit |
| T14 | Aerospace, defense, and autonomy (civilian/general assurance only) | [chapter](t14-civilian-aerospace-autonomy-assurance.md) | complete for this snapshot | autonomy/inspection/assurance checkpoint entries; T14 source register | Translational/roadmap evidence is not certification or field proof |

## Status meanings

- `not started`: no standalone chapter has passed the evidence review.
- `in review`: chapter draft exists and its sources/claims are being checked.
- `complete for this snapshot`: required sections, provenance, limitations, and checks pass for the dated snapshot.
- `blocked`: a specific access or owner decision is required; the reason must be recorded.

## Next question

What source-level retrieval dates, page/section anchors, findings, and access gaps are still needed before any chapter can move from `in review` to `complete for this snapshot`?
