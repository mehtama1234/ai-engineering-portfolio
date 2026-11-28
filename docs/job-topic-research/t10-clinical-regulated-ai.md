# T10 — Clinical and regulated AI

**Status:** complete for the 2026-11-23 snapshot
**Claim prefix:** `T10-C`  
**Scope:** public guidance and benign clinical workflow/validation examples.

## What people in this area actually do

Clinical and regulated-AI roles translate a proposed use into an intended user, population, workflow, risk class, evidence plan, oversight model, and lifecycle control. They define data and labeling standards, conduct analytical and clinical validation, assess bias and subgroup performance, document limitations, run local acceptance testing, monitor drift and incidents, and maintain change-control and regulatory records.

## Three different evidence claims

1. **Benchmark performance:** the model performs on a specified dataset and metric.
2. **Prospective or workflow validation:** the system works in the intended setting with real users, inputs, workflow, and outcomes.
3. **Permission to deploy:** the applicable organization and regulator accept the intended use, controls, documentation, and lifecycle process.

These are not interchangeable. A high benchmark score does not establish clinical utility or regulatory authorization.

## Practitioner skill map and comparison frame

The central skill in regulated AI is evidence translation. A practitioner must convert an intended use into measurable outputs, a defined population, a workflow, a risk-control plan, and records that another reviewer can inspect. That includes knowing when a model metric is appropriate, when a workflow study is required, what a qualified user must be able to review, and what changes trigger revalidation.

Compare clinical systems by intended use and decision consequence, not by a leaderboard score alone. Keep analytical performance, calibration, subgroup behavior, workflow time, override rate, missed-case cost, and downstream outcomes distinct. A retrospective dataset comparison can answer whether the model recognized patterns in that dataset; it cannot answer whether clinicians will use it correctly at a new site or whether it changes care safely. A prospective study may provide stronger workflow evidence but still does not itself establish permission to deploy.

**Worked example:** a triage-support tool flags records for review. The evaluation should specify the population, prevalence, time window, reviewer, escalation path, false-negative tolerance, and what happens when the tool is unavailable. The deployment decision must also cover training, monitoring, auditability, override behavior, and change control.

**Diagnostic failure case:** a model with high retrospective sensitivity increases alert volume so much that clinicians ignore alerts or delay other work. The failure is a workflow and safety problem, not merely a threshold problem; prospective acceptance testing and monitoring are needed before relying on the model.

## Evidence comparison snapshot

| Evidence layer | Task/data or condition | Metric/outcome | What the evidence supports | What it does not support |
|---|---|---|---|---|
| Retrospective benchmark | Defined dataset, reference standard, and population | Sensitivity, specificity, calibration, subgroup metrics | Analytical performance under the dataset conditions | Safe workflow use or permission to deploy |
| Local acceptance testing | Intended site, users, instruments, integration, and workflow | Usability, overrides, alert burden, failure handling | Fit and risks at the adopting site | General clinical benefit across sites |
| Prospective/workflow validation | Real users and outcomes under intended use | Workflow, safety, outcome, and equity measures | Stronger evidence of clinical utility and operational effect | Automatic regulatory authorization |
| Regulatory/lifecycle review | Intended use, documentation, controls, monitoring, change plan | Review/authorization status and post-market evidence | Whether the applicable process accepts the system | A guarantee that future updates remain safe |

## What reliable practice looks like

- State intended use, user, patient population, inputs, outputs, and time-criticality precisely.
- Preserve data provenance, reference standards, missingness, prevalence, and site differences.
- Use held-out and prospective evidence where appropriate; report sensitivity, specificity, calibration, subgroup behavior, and workflow consequences.
- Make the basis and limitations of recommendations reviewable by qualified users where required.
- Define human oversight, escalation, override, audit trails, incident response, and change control.
- Conduct site-specific acceptance testing when instruments, populations, workflows, or integrations differ.
- Reassess after model, data, software, or intended-use changes.

FDA guidance distinguishes some non-device clinical decision-support functions from software functions that remain subject to device oversight. The distinction depends on intended use and whether a healthcare professional can independently review the basis rather than primarily relying on a recommendation. FDA transparency guidance also points to intended purpose, limitations, underrepresented populations, and local validation. These are regulatory guidance claims, not legal advice or a guarantee of classification.

WHO guidance places ethics, human rights, accountability, and public benefit at the center of health AI governance. It is a governance framework, not a substitute for local law, clinical evidence, or regulatory review.

**Failure case:** a model performs well retrospectively but changes clinician behavior in a way that increases delay, over-triage, or inequity.  
**Practical response:** validate the workflow and human-AI interaction prospectively, not only the model output.

## What the repository demonstrates

`tutorials/notes/healthcare-and-regulated-ai.md` and clinical checkpoints already map provenance, consent, validation, safety cases, regulatory constraints, and human-in-the-loop design to job responsibilities. They do not establish that any system is clinically validated or authorized for deployment.

## Reading path and open questions

- Read the repository healthcare/regulation note.
- Read [FDA Clinical Decision Support guidance](https://www.fda.gov/regulatory-information/search-fda-guidance-documents/clinical-decision-support-software), [FDA transparency principles](https://www.fda.gov/medical-devices/artificial-intelligence-enabled-medical-devices/transparency-machine-learning-enabled-medical-devices-guiding-principles), and the [FDA CDS navigator](https://www.fda.gov/medical-devices/digital-health-center-excellence/step-6-software-function-intended-provide-clinical-decision-support).
- Read [WHO ethics and governance guidance](https://www.who.int/Publications/i/item/9789240029200).

Open questions: what prospective evidence is proportionate to intended risk; how should adaptive models be monitored and changed; and how can local acceptance testing detect workflow harm that benchmark metrics miss?

## Claims requiring ledger support

- `T10-C01`: Benchmark, prospective validation, and permission to deploy are distinct evidence layers. **Label:** regulatory guidance plus practice synthesis.
- `T10-C02`: Intended use, user, population, limitations, and reviewability affect regulatory and safety evaluation. **Label:** official FDA guidance.
- `T10-C03`: Clinical AI governance requires human oversight, accountability, and lifecycle monitoring. **Label:** FDA/WHO guidance plus repository evidence.
