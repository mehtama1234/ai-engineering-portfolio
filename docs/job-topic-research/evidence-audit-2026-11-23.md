# Evidence audit — 2026-11-23

This audit is the completion gate for the 14-topic assignment. It checks the chapter files, claim ledger, source register, and repository scope together. It does not upgrade an abstract-only or repository-only claim into an independently reproduced result.

## Checks actually run

| Check | Result | Interpretation |
|---|---:|---|
| Index topic rows | 14 | Every assigned topic has one linked standalone chapter. |
| Standalone chapter files | 14 | All files are present under `docs/job-topic-research/`. |
| Evidence-ledger JSONL parsing | 45/45 | Every line parsed as JSON and has a claim ID, topic ID, source IDs, evidence label, confidence, and limitation. |
| Source-register references | 0 missing | Every source ID used by the ledger appears in `source-register.md`. |
| Duplicate claim IDs | 0 | Claim IDs are unique within the ledger. |
| Root-goal diff | clean | `GOAL.md` is not part of the research-doc changes. |
| Research-doc worktree | clean at checkpoint | The docs were committed without absorbing the checkout's unrelated refresh artifacts. |

## Source-register audit boundary

The register records 64 sources. For each source it records the stable ID, topic, URL or repository path, what was read, evidence label, and limitation. The inspection level is intentionally conservative:

- Repository notes and reports are labeled as repository synthesis or job evidence, not independent proof.
- arXiv and journal entries explicitly say when only an abstract or landing-page description was inspected; reported numbers are not treated as independently reproduced.
- Official documentation, benchmark rules, and regulator guidance are treated as normative or methodological sources, not outcome evidence.
- Vendor engineering guidance is treated as a practice lead, not an independent performance comparison.
- No new experiment, deployment, paid collection, credentialed access, or production action was used.

The source inspection appendix now adds a dated inspection record, location, finding, and access gap for all 64 rows. For abstract-only sources, the location is deliberately recorded as the abstract/landing page rather than implying full-text inspection.

## Claim-level audit

Fifteen claims use only one source ID. They are not automatically wrong; they are the claims most sensitive to source scope and therefore remain medium confidence unless the source is a direct primary or official authority:

| Claim | Source | Audit action |
|---|---|---|
| T01-C03 | T01-S05 | Keep high only for the cited controlled judge study; do not generalize to all domains. |
| T01-C05 | T01-S10 | Keep as operational documentation guidance, not an AI deployment result. |
| T02-C01 | T02-S07 | Keep as database capability/practice guidance; compare against local workload before ranking. |
| T02-C03 | T02-S03 | Keep as survey synthesis; do not claim a universal RAG winner. |
| T03-C01 | T03-S01 | Keep as repository practice synthesis; seek a second primary reliability source before upgrading. |
| T03-C02 | T03-S02 | Keep as benchmark evidence; abstract-level access limits reported-result detail. |
| T03-C03 | T03-S01 | Keep as repository role evidence plus practice inference. |
| T05-C02 | T05-S01 | Keep as repository/post-training practice synthesis. |
| T05-C03 | T05-S03 | Keep as comparative research inference; no universal RLHF/DPO ranking. |
| T07-C01 | T07-S02 | Keep scoped to the cited robot/task/simulator setting. |
| T07-C03 | T07-S01 | Keep as repository role evidence plus safety practice, not field proof. |
| T08-C02 | T08-S01 | Keep as systems synthesis; no new board or product measurement. |
| T11-C02 | T11-S01 | Keep as product-measurement synthesis; no causal ROI claim. |
| T12-C02 | T12-S02 | Keep high only for the cited benchmark protocol and system set. |
| T13-C03 | T13-S01 | Keep as repository evidence plus infrastructure practice, not measured savings. |

## Topic disposition

All 14 topics are now `complete for this snapshot`. This means the required chapter sections, provenance, limitations, source IDs, and audit checks pass for the dated snapshot. It does not mean every frontier result or practical recommendation was independently reproduced; those limits remain visible in the chapters and source appendix.

## Exact next question

For each of the 64 registered sources, what retrieval date, page/section or URL anchor, one-sentence finding, and access gap can be added without overstating what was inspected? Then re-run the same structural checks and review whether any chapter's status can move from `in review` to `complete for this snapshot`.
