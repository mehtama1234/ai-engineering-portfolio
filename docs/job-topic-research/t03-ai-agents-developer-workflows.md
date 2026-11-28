# T03 — AI agents and developer workflows

**Status:** complete for the 2026-11-23 snapshot
**Claim prefix:** `T03-C`

## What people in this area actually do

Agent and developer-workflow roles turn a model into a bounded system that can inspect context, choose tools, perform actions, and recover or ask for approval. The work includes tool/API contracts, permissions, state and memory, planning, orchestration, retries and idempotency, tracing, evaluation, human gates, sandboxing, and integration with source control, CI, issue trackers, browsers, or enterprise systems.

The practical question is not whether an agent can produce a plausible plan. It is whether the complete workflow reaches the intended end state safely and repeatedly under tool errors, changed context, partial completion, and ambiguous instructions.

## Simplest sensible design

Begin with deterministic rules or a conventional workflow when the steps and state transitions are known. Use one model with explicit tools when the task needs bounded interpretation but has a clear controller. Add planning or multiple agents only when decomposition, parallelism, specialization, or independent review produces a measured benefit that justifies more coordination and failure surface.

Every tool should have a typed contract, explicit authorization, bounded inputs, observable effects, and a clear error model. State should be externalized when work must resume after a process failure. Retries must be idempotent or protected by deduplication and approval gates.

## Representative approaches

### Rules and single-agent workflows

Rules provide predictable control for permissions, validation, routing, and irreversible actions. A single agent is often easier to observe and debug than a multi-agent system. It can still fail through incorrect tool parameters, stale state, hallucinated completion, or loops.

### Planner/executor and reflection patterns

Separating planning from execution can make intermediate intent inspectable and allow validation before action. Reflection can catch some errors, but it adds calls and can reinforce a wrong plan. A planner is not a guarantee of feasibility: planning and execution should be evaluated separately.

### Multi-agent orchestration

Multiple agents can parallelize independent work or assign specialized roles, but coordination introduces message contracts, shared-state races, inconsistent assumptions, and compounded error probability. Use it when tasks are genuinely separable and the coordinator can verify outputs and reconcile conflicts.

### Durable workflows and human approval

Durable execution stores checkpoints, retries transient failures, and resumes after process or infrastructure interruption. Human approval is strongest when placed immediately before high-impact or irreversible actions, with enough evidence for the reviewer to understand the proposed change. Approval that is merely a button after opaque reasoning is weak control.

## What current evidence shows

The ReliabilityBench abstract evaluates agents under repeated execution, semantically equivalent perturbations, and controlled tool/API faults, rather than only a single success rate. Its reported results show that perturbations and rate limits can materially reduce success and that architecture rankings can change under combined stress. This is useful evidence for the evaluation design, not a universal ranking of ReAct, Reflexion, or model providers.

Planning benchmarks similarly report weaknesses in long-horizon planning, tool noise, calibrated refusal, and infeasible tasks. The practical implication is to keep plan correctness, tool selection, state transition correctness, and end-state success as separate measures.

## Reliable practices and limits

- Define success as an observable end state, not a persuasive final message.
- Treat tools as capability boundaries: least privilege, typed schemas, validation, rate limits, audit events, and safe defaults.
- Make every side effect idempotent or require a unique operation key.
- Store durable state outside the model context and record versioned checkpoints.
- Use bounded retries with backoff, classify errors, and require a recovery path or human escalation.
- Test repeated runs, equivalent wording, missing/slow/partial tools, schema drift, stale state, prompt injection in external content, and approval bypasses.
- Record traces for model decisions, tool calls, inputs, outputs, state transitions, and human approvals while minimizing sensitive data.
- Prefer one controller until multi-agent decomposition has a measurable advantage.

Common failures include infinite loops, duplicate side effects after retries, silent partial completion, confused tool selection, context growth that hides the real state, and multi-agent consensus that merely repeats the same error.

## Practitioner skill map and comparison frame

The role combines workflow engineering with model evaluation. A practitioner must define the state machine, tool contracts, authority boundaries, retry semantics, durable checkpoints, and end-state evidence before choosing an orchestration pattern. They also need to distinguish a model error from a controller error, a tool error, a stale-state error, and an approval-process error.

Compare rules, one-agent, planner/executor, and multi-agent designs on the same end-state tasks and fault schedule. Track completion, duplicate actions, unsafe actions, recovery time, human interventions, latency, and cost. A multi-agent design should earn its coordination overhead through measured decomposition, parallelism, or independent checking; a more elaborate trace is not itself greater reliability.

**Worked example:** a code-change workflow can use deterministic repository checks, one agent to propose a patch, a separate validator to run tests, and a human approval before merge. The state record should show which checks passed and whether the patch was actually applied. A final message claiming completion is not evidence of the end state.

**Diagnostic failure case:** a retry submits the same purchase or change twice. The investigation should distinguish transient transport failure from unknown commit state, add an idempotency key or reconciliation step, and require an approval or compensating action before retrying a non-idempotent side effect.

## Evidence comparison snapshot

| Approach | Task/data or condition | Metric/outcome | What the evidence supports | What it does not support |
|---|---|---|---|---|
| Rules/controller | Known transitions, permissions, validation, and irreversible actions | Deterministic state and side-effect checks | Predictable control and clear authority boundaries | Flexible interpretation of ambiguous work |
| Single agent with tools | Bounded interpretation under explicit schemas and permissions | End-state success, tool validity, recovery, cost | Simpler debugging and lower coordination surface | Reliability under untested faults or long horizons |
| Planner/executor | Tasks where intermediate plans can be inspected or checked | Plan validity separately from execution/end state | Better diagnosis of planning versus tool errors | Feasibility or safe execution by planning alone |
| Multi-agent workflow | Genuinely separable work with coordination overhead | Parallel completion, conflict rate, coordination cost | A benefit only when decomposition is measurable | Automatic reliability or independent judgments |

## What the current repository demonstrates

The existing `tutorials/notes/agents-and-tool-systems.md`, agent harness code, and research checkpoints identify contracts, permissions, state, retries, traces, orchestration, and evaluation as connected capabilities. They establish a useful role and practice map. They do not constitute an independent production reproduction of agent reliability; T03 remains in review until the relevant artifacts and source claims are audited.

## Reading path and open questions

- Read `tutorials/notes/agents-and-tool-systems.md` and the agent workflow tests.
- Read [ReliabilityBench](https://arxiv.org/abs/2601.06112) for repeated-run, perturbation, and fault-tolerance dimensions.
- Read [PlanBench](https://arxiv.org/abs/2206.10498) for planning-specific diagnosis.
- Compare a durable workflow implementation with a model-centric orchestration library; document where state and approvals live.

Open questions: how should reliability be summarized across task length and fault intensity; which failures are best caught by static tool contracts versus runtime evaluation; and how can human review remain fast without turning into rubber-stamping?

## Claims requiring ledger support

- `T03-C01`: Deterministic workflows or one controller should be the baseline before multi-agent orchestration. **Label:** practice synthesis.
- `T03-C02`: Agent reliability requires repeated-run, perturbation, and fault-tolerance testing, not only single-run success. **Label:** primary benchmark evidence.
- `T03-C03`: Tool contracts, permissions, durable state, and idempotent recovery are core engineering work. **Label:** repository role evidence plus systems practice.
