# T11 — Applied AI product and customer deployment

**Status:** complete for the 2026-11-23 snapshot
**Claim prefix:** `T11-C`

## What people in this area actually do

Applied AI product and customer-deployment roles choose a valuable workflow, understand the people and systems around it, establish a baseline, integrate AI into existing operations, and measure whether the workflow improved. Responsibilities include discovery, problem framing, data and integration design, evaluation, rollout, user education, adoption, change management, incident handling, and translating field feedback into product priorities.

## The simplest sensible approach

Start with the workflow and its current baseline: time, quality, error rate, rework, escalations, cost, and user satisfaction. Choose a narrow intervention with a clear owner and a safe fallback. Compare against the existing process, not against a demo. Expand only when quality and operational outcomes remain acceptable under real workload and user behavior.

## What strong deployments do

- Define the job to be done and the user decision before selecting a model.
- Measure both model behavior and workflow outcomes; a better answer can still create more review work.
- Integrate with existing permissions, systems of record, and escalation paths.
- Roll out progressively with holdbacks, auditability, and rollback.
- Track adoption, completion, rework, latency, cost, and support burden by user/workflow slice.
- Maintain a feedback loop from incidents and user corrections into the evaluation set and roadmap.

The repository's product and transformation evidence emphasizes connecting customer problems to production applications, owning rollout rather than demos, measuring adoption and value, and balancing model quality with latency and workflow value. Those are job-posting observations from a bounded sample, not proof of market-wide prevalence or ROI.

## Where approaches fail

Common failures are automating a low-value step, ignoring the baseline, measuring usage instead of completed work, shipping without evaluation, creating extra review burden, breaking permissions or system-of-record updates, and treating customer enthusiasm for a prototype as evidence of durable adoption. A pilot can show feasibility while still failing to establish economic or operational value.

## Reliable practice

Use a written value hypothesis, baseline metrics, acceptance thresholds, representative cases, user research, staged rollout, named outcome owner, and a post-launch review. Separate leading indicators such as activation from lagging outcomes such as cycle time, quality, retention, and rework. Record what did not improve and what new work the system created.

## Practitioner skill map and comparison frame

Applied-AI practitioners need product discovery, workflow mapping, data/integration judgment, evaluation design, change management, and outcome measurement. They are responsible for the seam between a model and a living organization: permissions, handoffs, exception paths, training, support, and who owns the result when the model is wrong.

Compare an AI intervention with the existing process and with a credible non-AI alternative. Hold the target workflow, user population, period, and outcome definition steady. Track model quality, task completion, cycle time, rework, escalation, adoption, cost, and user burden separately. A usage metric is a leading indicator; it is not proof that the organization completed better work. A pilot without a baseline or holdback can show enthusiasm while hiding displacement of review work.

**Worked example:** an intake assistant drafts case summaries for a service team. Evaluation should measure factual completeness, correction time, missed escalations, queue time, and user trust—not just whether staff opened the draft. A staged rollout can reveal whether the assistant reduces work or merely moves it into verification.

**Diagnostic failure case:** adoption is high but turnaround time does not improve because every draft requires manual reconciliation with the system of record. The next step is workflow redesign and integration diagnosis, not a larger model.

## Evidence comparison snapshot

| Approach | Task/data or condition | Metric/outcome | What the evidence supports | What it does not support |
|---|---|---|---|---|
| Workflow baseline | Existing process, users, period, and outcome owner | Cycle time, quality, rework, cost, satisfaction | A reference for whether AI changed work | That the current process is optimal |
| Narrow assistive feature | Bounded task with human fallback | Task quality, correction time, completion, adoption | Feasibility and local workflow value | Organization-wide ROI from usage alone |
| Staged rollout/holdback | Representative users and comparable periods | Outcome delta, support burden, retention, incidents | More credible operational and causal evidence | Permanent value if novelty or selection effects remain |
| End-to-end automation | Authorized workflow with exception and rollback paths | Completion, unsafe actions, rework, escalation, cost | Value only if control and outcome measures hold | That removing a human step is inherently better |

## What the repository demonstrates

`tutorials/notes/ai-product-and-transformation.md`, product checkpoints, and job evidence provide a role map for workflow redesign, adoption, value measurement, and cross-functional delivery. They do not establish a causal ROI result for a particular customer deployment.

## Reading path and open questions

- Read `tutorials/notes/ai-product-and-transformation.md`.
- Cross-link T01 evaluation, T02 retrieval, T03 agents, and T06 governance when a product workflow depends on them.
- Ask what evidence would distinguish real productivity from task displacement, hidden review work, or novelty effects.

## Claims requiring ledger support

- `T11-C01`: Applied AI work begins with workflow and baseline design, not model selection. **Label:** repository job evidence plus practice synthesis.
- `T11-C02`: Adoption and model quality do not establish business value without workflow outcome measures. **Label:** product measurement synthesis.
- `T11-C03`: Staged rollout, ownership, fallback, and feedback are part of deployment quality. **Label:** repository evidence plus practice synthesis.
