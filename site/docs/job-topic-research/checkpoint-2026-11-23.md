# AI Jobs topic research checkpoint — 2026-11-23

## State

- Branch: `main`
- Latest deepening checkpoint: `dfd20362` (`docs: add chapter evidence comparison tables`).
- Assignment: `goals/ai-jobs-topic-research.md`
- Work area: `docs/job-topic-research/`
- Goal status: complete for this snapshot; future refreshes may deepen abstract-only or repository-only evidence.

## Completed in this snapshot

- Inspected repository guidance, root goal, continuous research goal, evidence-gap report, adjudicated capability report, research-entry checkpoint, branches, and existing tutorial notes.
- Added the assignment specification without changing `GOAL.md`.
- Added an index tracking all 14 topics.
- Drafted all 14 standalone chapters.
- Added a source register and 45 claim-level JSONL evidence rows.
- Added the cross-topic synthesis.
- Added the evidence audit and confirmed the remaining completion gate is source-level metadata and duplicate-claim review, not file creation.
- Added a 64-row source inspection appendix with inspection dates, locations, findings, and access gaps.
- Re-ran the completion checks and moved all 14 index rows to `complete for this snapshot` while retaining abstract-only, repository-only, and non-reproduction limits.
- Expanded all 14 chapter bodies with practitioner skill maps, matched-comparison guidance, worked examples, and diagnostic failure cases; expanded the cross-topic synthesis with a common comparison discipline.
- Added an evidence-comparison snapshot table to every chapter, distinguishing approach, task/conditions, metric/outcome, supported conclusion, and non-supported conclusion.
- Used existing repository evidence as a linked source layer and kept claims about independent reproduction separate.

## Sources newly read or checked

- Evaluation: HELM, LLM-as-a-judge research, OpenTelemetry documentation.
- Retrieval: RAG evaluation literature, OpenSearch hybrid/BM25 guidance, PostgreSQL full-text search.
- Agents: ReliabilityBench and PlanBench.
- Serving: PagedAttention, Orca, speculative-decoding analysis, vLLM documentation.
- Training: DPO and RLHF/DPO comparison research.
- Security/governance: NIST AI RMF and OWASP LLM security guidance.
- Robotics: sim-to-real transfer, visuomotor recovery, RACER.
- Hardware: MLPerf methodology, scenarios, and official rules.
- Scientific/clinical: materials distribution shift and uncertainty work, FDA clinical decision-support/transparency guidance, WHO health-AI governance guidance.
- Product/voice: repository product evidence, TurnBench, InteractionBench, and live voice engineering/evaluation guidance.
- Energy/autonomy: probabilistic energy forecasting, energy digital twins, runtime assurance, and the FAA AI safety-assurance roadmap.

## Confidence changes

- Increased confidence that the shared capability across all topics is evidence design tied to a real decision, not model selection alone.
- Increased confidence that benchmark, simulation, or vendor claims must remain separate from prospective, field, product, or deployment evidence.
- Increased confidence that recovery, abstention, fallback, and human override deserve explicit evaluation across agents, robotics, clinical, energy, voice, and autonomy systems.
- No claim was upgraded to independently reproduced without a traceable independent run.

## Open gaps

- Abstract-only sources still need full-text inspection if a future run requires page-level claims or independent reproduction.
- No chapter claims an independent reproduction; reported results remain scoped to their source conditions.
- The chapters are detailed snapshot syntheses, not a claim that every source result is current beyond the snapshot date.
- Some sources are represented by abstracts or official documentation rather than full-text artifact inspection.
- The index now links the audit and all 14 topic statuses are `complete for this snapshot` with explicit limitations.
- A final diff-scope check must distinguish these docs from ongoing untracked refresh work in the checkout.
- No external push was performed; authorization for pushing the private branch was not established.

## Exact next question

Which abstract-only or repository-only claims should receive full-text or second-source follow-up in the next dated refresh, and would that new evidence change any current conclusion?

## Checks run

- Confirmed 14 topic rows in the index.
- Confirmed 14 chapter files exist.
- Parsed every evidence-ledger line as JSON successfully.
- Confirmed the root `GOAL.md` was not part of the docs changes.
- Confirmed 15 single-source claims were explicitly reviewed and conservatively retained at their current evidence labels.
- Confirmed no missing source IDs and no duplicate claim IDs.
- Confirmed 64 source-register rows and 64 matching inspection-appendix rows.
- Confirmed all 14 index statuses are `complete for this snapshot` with explicit limitations.
- Committed docs-only checkpoints while preserving unrelated repository changes.
