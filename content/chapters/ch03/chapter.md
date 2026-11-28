# Chapter 03 · Bounded Autonomy: AI Agents & Developer Workflows

**Profile:** AI Agent & Developer Tools Engineer (`T03`)  
**Core Question:** *What keeps a tool-calling agent from deleting production data or looping forever on a flaky API?*

---

## 4-Beat Conceptual Arc

### 01 · The Problem — Tool-calling agents turn language errors into live system mutations

When a language model only writes chat replies, a mistake costs a few seconds of reading time. When that same model is wired to shell commands, database migrations, issue trackers, or deployment APIs, a misunderstood instruction or a flaky network endpoint can cause real operational damage. An agent retrying a timed-out HTTP request without safeguards can create duplicate tickets, double-charge a billing endpoint, or exhaust rate limits in minutes. Teams hire AI Agent & Developer Tools Engineers because giving a probabilistic model write access to production workflows requires deterministic engineering guardrails around every tool call.

### 02 · Why the Obvious Shortcut Fails — Polite system prompts and regex filters cannot enforce security boundaries

The first instinct on most teams is to add stern instructions to the system prompt—such as "never delete production data" or "stop after three failures"—and optionally scan the model's output text with a regular-expression (regex) filter. Both shortcuts collapse under real load. System prompts are soft guidance, not hard access controls: long stack traces or untrusted text inside a bug report (prompt injection) can steer the model away from earlier rules. Regex filters only inspect surface strings, so reordered arguments or multi-step tool chains slip past them.

In our zero-GPU lab benchmark:
- **System prompt warning only:** 41% of unsafe tool calls blocked
- **Regex output filter:** 64% blocked
- **Tool allowlist only:** 84% blocked (allowed write tools can still be called with unsafe arguments or retried blindly)
- **Allowlist + write approval + idempotency:** 100% blocked

### 03 · The Mechanism — Enforce hard execution boundaries outside the model loop

Reliable agent systems move safety out of the prompt and into deterministic runtime infrastructure across five layers, each backed by a standalone package in this repository:

1. **Validate tool schemas before runtime (`tool-contract-lint`):** Check JSON tool contracts statically so required fields, numeric bounds, and side-effect declarations (read-only versus mutating) are explicit before an agent ever runs.
2. **Isolate credentials behind a least-privilege proxy (`mcp-perm-proxy`):** Place a capability proxy—a gatekeeper that grants only narrow, task-specific permissions—between the model client and external tool servers so the model never holds raw admin keys.
3. **Wrap the loop in a runtime policy box (`agent-policy-box`):** Enforce a default-deny tool allowlist, a human write-approval gate for state-changing operations, a hard step budget, and a wall-clock deadline.
4. **Make retries safe (`idempotent-runner`):** Attach an idempotency key (a unique request ID ensuring an action executes at most once even if retried), apply exponential backoff, and record deterministic replay logs.
5. **Audit the full execution path (`trajectory-scorer`):** Score the complete trajectory (the full sequence of tool calls and state transitions) on end-state correctness, wasted steps, and error recovery rather than judging only the final message.

### 04 · Where Proof Stops — Deterministic wrappers stop illegal actions, not subtly wrong legal ones

Runtime policy boxes and scoped proxies provide hard guarantees on what an agent is forbidden to touch, how many steps it can take, and whether a retry can duplicate a write. They do not guarantee that an authorized change is logically correct. An agent permitted to edit application code can still introduce a subtle race condition that passes weak unit tests, and a tired engineer can click "approve" on a large diff without spotting a missing permission check. Bounded autonomy turns silent, unbounded failures into capped, auditable, and reversible ones, but automated test suites and careful human code review remain essential.

---

## Shortcut vs. Mechanism

| Approach | What It Does | Observed Outcome |
| --- | --- | --- |
| **Shortcut:** Prompt-only warnings and unbounded retry loops | Relies on system-prompt prohibitions, regex string filters on model output, shared broad API credentials, and naive retry-until-success loops. | Blocks only 41%–64% of unsafe calls in lab tests; leaves cost, latency, and duplicate side effects unbounded on flaky APIs. |
| **Mechanism:** Static tool contracts, scoped proxy, policy box, and idempotent execution | Validates schemas (`tool-contract-lint`), isolates secrets (`mcp-perm-proxy`), enforces allowlists, write approvals, and step/deadline caps (`agent-policy-box`), wraps retries with idempotency keys (`idempotent-runner`), and scores full trajectories (`trajectory-scorer`). | Reaches 100% containment of unauthorized actions in lab tests and bounds cost and retry behavior deterministically. |

---

## Worked Numerical Example: Bounding a Flaky Pull-Request Triage Agent

**Setup:**  
A developer-workflow agent triages bug reports by reading repository files, running targeted tests, and opening a fix branch. Each model turn costs \$0.04 in tokens and takes 3 seconds; each tool call takes 1 second. The issue-tracker API has a 30% transient timeout rate (HTTP 504), and 1 in 20 incoming bug reports contains untrusted text attempting to invoke a destructive repository deletion tool.

**Calculation:**  
Without runtime bounds, a flaky endpoint can trap an agent in 25+ turns (\$1.00+ per failed run) while posting duplicate comments on retry. Across 100 runs containing 5 prompt-injection attempts, prompt-only warnings (41% containment) allow roughly 3 destructive calls through.

With `agent-policy-box` configured to `max_steps=10`, `deadline=60s`, a default-deny allowlist, and write-approval on branch pushes:
1. All 5 destructive deletion calls are rejected outside the model (**0 executions, 100% containment**).
2. `idempotent-runner` caps transient API retries at 3 attempts using exponential backoff (`1s + 2s + 4s = 7s` total wait) with a single idempotency key so a timed-out write never creates duplicate comments.
3. Worst-case spend on a stalled run is capped at `10 steps × $0.04 = $0.40` and `40 seconds`.
4. `trajectory-scorer` flags any run exceeding 6 steps as high-waste so engineers can tighten tool schemas and prompts.

**Takeaway:**  
Explicit step budgets, idempotency keys, and default-deny policy boundaries turn open-ended operational risk into a predictable \$0.40 worst-case ceiling per run and zero unauthorized destructive actions.

---

## Counterevidence

- Strict write-approval gates can trigger approval fatigue: if an agent requests confirmation for 15 routine file edits per hour, developers start clicking approve without inspecting diffs, weakening real oversight.
- Static tool-contract linting and allowlists cannot detect semantic bugs inside permitted calls, such as an authorized database update with an overly broad filter or a valid code refactor that breaks an untested business rule.
- Aggressive step budgets and short wall-clock deadlines can abort legitimate multi-file debugging tasks mid-way, forcing engineers to redo work manually and reducing net developer throughput.

## Open Questions

- How should teams group approval boundaries—such as batching reversible sandbox edits while gating external production writes—so human reviewers stay alert instead of rubber-stamping?
- What is the minimum external state snapshot needed in `idempotent-runner` and `trajectory-scorer` to replay an agent run faithfully when live third-party SaaS APIs have changed since the original execution?
- When a primary agent delegates subtasks to sub-agents across multiple Model Context Protocol (MCP) servers, how should `mcp-perm-proxy` narrow capability tokens at each hop without breaking legitimate cross-repository workflows?
