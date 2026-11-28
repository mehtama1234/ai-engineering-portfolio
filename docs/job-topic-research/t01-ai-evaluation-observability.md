# T01 — AI evaluation and observability

**Status:** complete for the 2026-11-23 snapshot
**Claim prefix:** `T01-C`  
**Evidence boundary:** this chapter combines adjudicated job evidence, existing repository research, primary evaluation papers, and official observability documentation. It does not claim that the bounded job corpus represents the whole labor market.

## What people in this area actually do

Evaluation and observability work is the discipline of turning an AI system's intended behavior into evidence that supports a decision. In practice, that means:

- defining tasks, user journeys, failure taxonomies, severity levels, and representative slices;
- building reproducible harnesses that run a model, prompt, retrieval configuration, tool call, or agent workflow against those cases;
- combining deterministic checks, reference-based metrics, rubric or pairwise review, human review, and safety-specific tests;
- preserving per-case inputs, outputs, grader reasoning or evidence, configuration versions, and failure traces;
- comparing releases against locked holdouts and prior versions, then deciding whether to ship, investigate, roll back, or update the test set;
- instrumenting production so a failure can be connected to the request, model/configuration, retrieval result, tool call, latency, cost, and downstream outcome.

The existing AI Jobs evidence describes this as shared infrastructure rather than a one-time benchmark. The repository's evaluation note cites adjudicated postings asking for reproducible harnesses, prompt regression tests, output validation in CI/CD, and production measures of accuracy, reliability, latency, task completion, and maintainability. These are observations from the sampled postings, not prevalence estimates. See `tutorials/notes/llm-evaluation-and-safety.md` and `reports/adjudicated-capability-report.md`.

## The basic operating loop

1. **Define the decision.** A benchmark score is useful only if it changes a release, routing, rollback, or investigation decision.
2. **Construct cases.** Mix ordinary traffic, high-impact slices, adversarial cases, historical incidents, and newly discovered failures. Keep development data separate from a locked holdout.
3. **Run the system reproducibly.** Version the model, prompt, tools, retrieval index, policy, evaluator, and environment together. Record seeds and nondeterminism where relevant.
4. **Grade at the right level.** Use exact or programmatic checks for machine-verifiable behavior, human or expert review where judgment is substantive, and model graders only after validating their agreement, consistency, and bias for the task.
5. **Trace and triage.** Evaluation says what failed; observability helps explain where and why. Join traces, metrics, and logs to the case and configuration.
6. **Slice and decide.** Report aggregate quality together with severity-weighted failures, abstentions, latency, cost, and important subgroup or workflow slices. Never let an average hide a safety-critical regression.
7. **Feed learning back.** Convert incidents and disagreement into new cases, evaluator calibration, product fixes, or an explicit unresolved gap.

## Strong approaches and what they actually show

### Holistic, scenario-based evaluation

HELM's contribution is to evaluate models across scenarios and multiple metrics with reproducible, transparent artifacts rather than treating one task score as a general capability measure. Its framework and released artifacts support broad comparison, but the result still depends on scenario selection, prompt design, model access, and whether the benchmark matches the deployment decision. It is strongest as a structured map of capabilities and risks, not proof of production usefulness.

**Example:** compare two models on a customer-support scenario using task success, factuality, refusal behavior, latency, and cost.  
**Failure case:** a broad benchmark omits the organization's rare but high-severity workflow, so a higher aggregate score provides false comfort.

### Deterministic and programmatic evaluators

Exact match, schema validation, executable tests, citation checks, policy rules, and tool-state assertions are strong when the target is mechanically verifiable. OpenAI's open-source Evals framework documents both basic reference-based evaluators and custom evals for use cases. These checks are cheap, repeatable, and suitable for release gates, but they can reward superficial compliance or fail to capture quality where multiple answers are valid.

**Example:** assert that an agent calls the approved tool with a valid schema and never changes state without an approval token.  
**Failure case:** a parser passes malformed but technically valid output while the user-facing answer is misleading.

### Human review and expert adjudication

Human review remains necessary when correctness is contextual, preferences conflict, or harm depends on domain judgment. Strong practice makes the rubric explicit, samples cases by risk and disagreement, measures inter-reviewer agreement, and records the evidence behind a label. Human agreement is not automatically a perfect gold standard: disagreement can reveal ambiguity in the task or weakness in the rubric.

### LLM-as-a-judge

Model graders can expand coverage and provide structured explanations, but they are evaluators that must themselves be validated. The 2024 *Judging the Judges* study found that only the strongest judges approached human alignment in its controlled setting; judges could differ materially from humans, and simple percent agreement could overstate quality. The practical conclusion is to calibrate against human or expert review on representative slices, test position/style/length and self-preference effects, use pairwise or rubric designs only where they fit the decision, and preserve abstention and disagreement rather than forcing a score.

The current evidence is not a basis for naming one universally best judge. Recent judge studies report different rankings and bias patterns across benchmarks and protocols. That disagreement itself is evidence that judge choice, task design, and validation protocol are part of the evaluation result.

## Observability: finding the cause after a failure

OpenTelemetry defines traces, metrics, logs, and baggage as signals that expose different views of system activity. A trace follows a request through services; metrics summarize measurements over time; logs record events; context links signals. For AI systems, useful spans commonly include model/provider, prompt or template version, retrieval query and document IDs, tool name and arguments, policy decision, token counts, latency, cost, and outcome labels—with privacy minimization and access controls applied.

Observability is not the same as evaluation. A trace can show that retrieval returned the wrong document or that a tool timed out; it cannot by itself establish that the answer was correct. Conversely, an offline failure case can establish a behavior regression without explaining which production component caused it. The reliable practice is to connect both: evaluation cases produce structured traceable runs, and production traces feed a reviewed incident and test-set update.

**Failure case:** unbounded high-cardinality attributes such as raw user IDs or URLs make metrics expensive and hard to aggregate; OpenTelemetry's metrics guidance explicitly warns that cardinality drives memory cost. Use bounded dimensions and put detailed context in controlled logs or trace attributes.

## What works reliably in practice

- Start with a small decision-linked test set, then stratify by workflow, severity, language/modality, customer segment, and known failure mode.
- Keep a locked holdout and prevent tuning, prompt editing, or evaluator changes from silently consuming it.
- Version every material input: model, prompt, retrieval corpus/index, tool contract, policy, evaluator, and threshold.
- Use deterministic checks for deterministic requirements; reserve human or model-graded review for semantic judgment.
- Validate graders on a sampled, risk-weighted set. Report agreement and disagreement, calibration, false positives, false negatives, and abstentions—not only a correlation or average score.
- Make release gates explicit and owned. A quality owner, product owner, security/risk owner, and operator may have different stop conditions.
- Preserve raw case evidence and trace IDs so a failure can be reproduced or audited without relying on a dashboard screenshot.
- Treat incidents as dataset updates: add the failure, label why it matters, and test the fix against both the new case and a stable holdout.

## Practitioner skill map and comparison frame

The evaluator's job is partly experimental design and partly operational decision design. They need to write a case that represents a real user or system decision, choose a grader whose failure modes are understood, preserve the evidence needed to reproduce the judgment, and explain what action follows from a regression. The observability practitioner adds the causal path: which model, prompt, retrieval result, tool, policy, or service condition produced the outcome.

Compare evaluation methods by the property being measured. Exact checks are strongest for schemas and permissions; expert review is strongest for contextual correctness; model judges are useful for coverage only after calibration; traces are strongest for localization, not correctness. A fair comparison records the case mix, reference standard, grader instructions, agreement or calibration, abstentions, cost, and whether the score predicts the release decision.

**Worked example:** an agent release may pass schema and authorization tests but fail on a rare customer escalation. The incident trace identifies a stale retrieval index, while the offline case shows the answer regression. The durable fix is both an index-freshness control and a locked regression case, not merely a prompt edit.

**Diagnostic failure case:** a dashboard reports a quality drop, but the team cannot tell whether the model, evaluator, retrieval index, or traffic mix changed. The missing work is evidence linkage: version the inputs, preserve the case and trace IDs, re-run the failure under the recorded configuration, and split the result by affected slice before choosing a fix.

## Evidence comparison snapshot

| Approach | Task/data or condition | Metric/outcome | What the evidence supports | What it does not support |
|---|---|---|---|---|
| Scenario-based evaluation | Multiple defined scenarios, prompts, and model outputs | Several quality/safety metrics across scenarios | A transparent capability and risk map | Production usefulness for an unrepresented workflow |
| Programmatic evaluation | Schema, exact answer, citation, policy, or tool-state requirement | Pass/fail, error rate, regression delta | Repeatable release gates for mechanically testable behavior | Contextual correctness where multiple answers are valid |
| Model judge | Rubric or pairwise review of generated outputs | Agreement/calibration against human review | Scalable coverage after task-specific validation | A universal judge or unbiased score |
| Observability | Production or replayed request with traces, metrics, logs, and configuration | Failure localization, latency, cost, component path | Where a failure likely occurred | Whether the final answer was substantively correct |

## Where approaches fail

1. **Benchmark overreach:** a public score is treated as a deployment guarantee.
2. **Data leakage or contamination:** the model or tuning process has seen test material, inflating apparent capability.
3. **Aggregate masking:** a mean score hides a severe slice regression or a low-frequency permission failure.
4. **Evaluator coupling:** the same model family, prompt style, or reward signal judges and generates the output, creating correlated blind spots.
5. **Rubric drift:** labels, thresholds, or evaluator prompts change without preserving comparability.
6. **Untraceable failures:** logs lack request/configuration correlation, so the team cannot identify whether the fault was the model, retrieval, tool, policy, or integration.
7. **Observability without action:** teams collect telemetry but have no owner, alert threshold, rollback rule, or incident process.

## What the current repository demonstrates

The repository already has a useful conceptual foundation: its evaluation note calls for representative and adversarial cases, locked holdouts, deterministic and optional model graders, per-case evidence, release decisions, and metrics covering slices, severity, agreement, abstention, latency, cost, and incidents. It also links evaluation to actual job responsibilities across LLM, RAG, agents, vision, multimodal systems, and production CI/CD.

This is repository evidence about the research and role-analysis framework. It is not an independently reproduced result showing that a particular evaluator or observability stack works in production. A later chapter checkpoint must inspect the relevant tests and artifacts before claiming stronger repository demonstration.

## Reading path

1. Start with the repository note: `tutorials/notes/llm-evaluation-and-safety.md`.
2. Read [HELM](https://arxiv.org/abs/2211.09110) and its [official documentation](https://crfm-helm.readthedocs.io/en/latest/) for scenario-based, transparent evaluation.
3. Read [Judging the Judges](https://arxiv.org/abs/2406.12624) before using an LLM grader as a release authority.
4. Inspect [OpenAI Evals](https://github.com/openai/evals) for a concrete open evaluation harness and [its eval-building guidance](https://github.com/openai/evals/blob/main/docs/build-eval.md).
5. Read the [OpenTelemetry signals](https://opentelemetry.io/docs/concepts/signals/) and [observability primer](https://opentelemetry.io/docs/concepts/observability-primer/) for trace/metric/log boundaries.

## Open questions

- Which validation protocol best predicts human or operational outcomes for a given task, and how much local calibration is enough?
- How should evaluator uncertainty and abstention enter release decisions rather than being collapsed into a score?
- What is the smallest representative test set that still catches long-tail, high-severity failures?
- How should teams compare agents when success, latency, tool cost, and safe recovery trade off against one another?
- How can production traces be privacy-preserving while retaining enough evidence for diagnosis and audit?
- Which benchmark results remain comparable as models, prompts, tools, and retrieval corpora change?

## Claims requiring ledger support

- `T01-C01`: Evaluation is an engineering control tied to release and incident decisions, not only a final benchmark. **Label:** repository role evidence plus practice synthesis.
- `T01-C02`: Scenario breadth and multiple metrics improve transparency but do not establish production usefulness. **Label:** primary framework evidence plus inference.
- `T01-C03`: LLM judges require task-specific validation because agreement with humans, bias, and consistency vary by judge and protocol. **Label:** primary paper evidence.
- `T01-C04`: Observability signals help localize failures but do not replace behavioral evaluation. **Label:** official documentation plus systems inference.
- `T01-C05`: High-cardinality telemetry can create operational cost and memory problems. **Label:** official OpenTelemetry documentation.
