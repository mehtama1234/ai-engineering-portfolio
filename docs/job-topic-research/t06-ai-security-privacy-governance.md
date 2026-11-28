# T06 — AI security, privacy, and governance

**Status:** complete for the 2026-11-23 snapshot
**Claim prefix:** `T06-C`  
**Scope:** defensive controls and assurance only.

## What people in this area actually do

Practitioners keep AI systems within authorized data, actions, and operating limits. They threat-model the model, data, retrieval, orchestration, tools, integrations, and users; define identity and access controls; test prompt injection and data leakage; protect secrets and personal information; validate outputs before downstream use; log decisions and actions; assign risk ownership; and run incident response and change review.

Governance is not only policy writing. It connects a system's intended use, risk classification, controls, evidence, approvals, monitoring, and retirement or rollback decisions.

## Strong defensive approaches

### Layered authorization and least privilege

The model should not be the authority for access. Enforce identity, tenant, resource, and action permissions outside the prompt, and constrain tools to the minimum operations needed. Separate read, propose, and execute capabilities; require explicit approval for irreversible or high-impact actions.

### Treat model context as untrusted data

User text, retrieved documents, tool output, memory, images, and audio may contain instructions that conflict with the application's policy. Prompt-injection defenses are therefore layered: source trust and provenance, context separation, tool allowlists, output validation, egress controls, human gates, monitoring, and rapid revocation. No single prompt sentence is a reliable security boundary.

### Privacy and data governance

Minimize collection, restrict retention, classify sensitive data, control training and retrieval use, redact or tokenize where appropriate, and make deletion and access requests traceable. Logs and traces need their own privacy policy; observability can become a new data-exfiltration surface.

### Risk management and evidence

NIST's AI RMF frames trustworthy AI risk management across design, development, use, and evaluation. OWASP's current LLM guidance organizes application risks such as prompt injection, sensitive-information disclosure, excessive agency, supply chain, poisoning, and improper output handling. These are control and threat-modeling references, not proof that a system is secure.

## What works reliably in practice

- Inventory models, data sources, tools, connectors, identities, and high-impact decisions.
- Define explicit allowed actions, denied actions, approval points, and emergency shutdown paths.
- Test direct and indirect prompt injection, retrieval poisoning, sensitive-data disclosure, unsafe output handling, excessive agency, and denial-of-service/resource abuse in a controlled environment.
- Validate authorization at every data and action boundary; do not rely on the model to filter private records.
- Correlate security events with traces and configuration versions, while minimizing sensitive content.
- Review model, prompt, retrieval, tool, and policy changes as one change surface.
- Preserve incident evidence, severity, containment, user impact, root cause, and follow-up test cases.

## What fails

Common failures are excessive permissions, hidden connectors, trusting retrieved instructions, logging secrets, unreviewed model updates, treating a benchmark as a security certification, and confusing a refusal with access control. Red-team findings without an owner, remediation, retest, and rollback path are not an operational control.

## Practitioner skill map and control comparison

The practitioner has to reason across three boundaries:

- **Data boundary:** who may read which source, for what purpose, for how long, and whether the model or its logs create a new copy.
- **Decision boundary:** which outputs are advisory, which can trigger a workflow, and which require a qualified human or a second control.
- **Action boundary:** which tools can change external state, what inputs they accept, and how an action is authorized, logged, reversed, or stopped.

The simplest control is an explicit allowlist and a deterministic authorization check outside the model. A more sophisticated classifier, policy model, or prompt defense may improve detection of suspicious content, but it should be evaluated as a layer—not treated as the authority. Compare controls by the attack or failure they address, false positives and false negatives, coverage of indirect inputs, bypass cost, operator burden, and recovery time. A control that blocks a benign workflow but cannot stop a privileged tool call is not equivalent to one that enforces the tool boundary.

**Worked example:** a retrieval assistant may quote a private document only when the caller is authorized for that document. The model can summarize the permitted text, but it must not decide permission. The retrieval service filters candidates, the tool layer checks identity again before any action, and the trace records the policy decision without storing unnecessary sensitive content.

**Diagnostic failure case:** a prompt-injection test shows that the model follows a malicious instruction in a retrieved page. The remediation is to separate content from policy, reduce tool permissions, validate outputs, add an approval gate, and retest the complete path. Merely adding a stronger system prompt leaves the underlying authority confusion intact.

## Evidence comparison snapshot

| Control | Threat/condition | Evidence to inspect | What it supports | What it does not support |
|---|---|---|---|---|
| External authorization and least privilege | Unauthorized reads or high-impact tool actions | Denied/allowed cases, identity/resource logs, approval records | Boundary enforcement independent of model intent | That the model will never produce unsafe text |
| Context separation and provenance | Direct or indirect prompt injection | Trusted/untrusted source tests, tool-call validation, egress checks | Reduced authority of untrusted instructions | Complete immunity to adaptive attacks |
| Privacy minimization | Sensitive data in prompts, retrieval, logs, or traces | Retention, access, deletion, redaction, and audit evidence | Lower exposure and more accountable handling | Zero disclosure risk under every integration |
| Lifecycle governance | Model/prompt/data/tool changes and incidents | Owners, risk records, monitoring, remediation, retest | Traceable accountability and response | A certification or legal approval by itself |

## What the repository demonstrates

The repository's governance note and security checkpoints connect privacy, lineage, access control, auditability, human oversight, and incident response to AI job responsibilities. They provide a defensive capability map. They do not claim an exhaustive threat model or a security certification for the repository or any deployed system.

## Reading path and open questions

- Read `tutorials/notes/ai-governance-and-responsible-delivery.md`.
- Read the [NIST AI Risk Management Framework](https://airc.nist.gov/airmf-resources/airmf/).
- Read [OWASP's LLM risks](https://genai.owasp.org/top-10-for-llm-applications-2026/) and its [prompt-injection guidance](https://genai.owasp.org/llm2026/llm012026-prompt-injection/).
- Map each control to a concrete identity, data, tool, logging, approval, and incident test.

Open questions include how to measure residual risk under adaptive attacks, how to preserve privacy in traces while retaining forensic value, and how governance evidence should differ between advisory systems and systems that can change external state.

## Claims requiring ledger support

- `T06-C01`: AI security boundaries must include the surrounding data, retrieval, orchestration, and integration layers, not just the model. **Label:** official defensive guidance.
- `T06-C02`: Least privilege, external authorization, output validation, and human approval reduce the impact of model failure but do not eliminate it. **Label:** defensive practice synthesis.
- `T06-C03`: Governance requires lifecycle evidence, ownership, monitoring, and incident response, not only principles or policy text. **Label:** NIST guidance plus repository evidence.
