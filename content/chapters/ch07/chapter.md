# Chapter 07: From Demo to Workflow Value: AI Product & Customer Deployment

- **Theme ID:** `T11`
- **Role Profile:** AI Product & Forward-Deployed Solutions Lead
- **Guiding Question:** Why do most AI pilots stall after a great demo, and what math proves real workflow value?
- **Linked Packages:** `workflow-roi-calc`, `adoption-rework-sim`, `ai-prd-scorer`, `rollout-gatekeeper`, `tco-build-vs-buy`

---

## 01 · The Problem

### Great demos measure single-task speed; real workflows pay for every mistake

An AI product pilot almost always looks impressive in a conference room. A forward-deployed engineer feeds five clean customer tickets or contract clauses into a language model, and a 12-minute task finishes in 4 minutes. Executives extrapolate that 67% speed gain across a 50-person team and approve a rollout. Three months later, usage stalls. Staff quietly copy outputs into scratchpads, double-check every claim against source documents, or abandon the tool altogether.

The problem is not that the model stopped working; it is that a live business workflow is an end-to-end chain of intake, verification, exception handling, and audit logging. A demo only measures the happy path—the cases where the model gets the answer right on the first try. In production, the AI Product and Forward-Deployed Solutions Lead has to answer a harder question: after counting verification time, rework on bad outputs, software licenses, and ongoing maintenance, does the workflow actually cost less or finish faster than before?

---

## 02 · Why the Obvious Shortcut Fails

### Shipping a chat box and tracking 'active users' hides negative ROI

The obvious shortcut is to wrap a general-purpose model in a chat sidebar, run a two-week pilot with enthusiastic volunteers, and declare victory using vanity adoption metrics such as weekly logins or prompts sent. That shortcut fails for three concrete reasons:

1. **Rework is asymmetric.** Catching and fixing a plausible-sounding wrong answer takes longer than doing the work manually from scratch, because the reviewer has to read the flawed draft, distrust it, check the underlying policy, and rewrite it.
2. **Missing failure specifications.** Without a written product specification that names failure modes and fallback rules—the discipline enforced by `ai-prd-scorer`—engineers optimize for demo fluency rather than workflow accuracy.
3. **Fixed and variable costs keep running.** Subscription fees, cloud inference bills, and human quality-assurance hours scale with volume whether or not the outputs are trusted. A team can hit 85% weekly active usage while losing money every month because staff spend more time babysitting the tool than the tool saves.

---

## 03 · The Mechanism

### Instrument end-to-end cycle time, gate low-confidence work, and pass staged rollouts

Proving real workflow value requires replacing demo impressions with four linked engineering and product mechanisms:

1. **Model net workflow economics before integration.** Use `workflow-roi-calc` to compare baseline handle time against clean AI time, rework penalties, and full operating cost, and use `tco-build-vs-buy` to compare total three-year ownership costs of buying a vendor tool versus building an internal workflow.
2. **Simulate adoption and rework breakeven points.** Use `adoption-rework-sim` to find the exact error-rate ceiling where human review stops paying off.
3. **Insert a confidence gate.** Add a lightweight rule or classifier that routes ambiguous, high-risk, or out-of-policy cases straight to a human before the model generates a misleading draft. Skipping a bad draft saves the rework penalty entirely.
4. **Expand traffic only through objective promotion gates.** Use `rollout-gatekeeper` to move from 10% shadow traffic to 50% assisted traffic to 100% production only when measured rework rate, latency, and net cost per resolved case stay inside pre-agreed bounds.

---

## 04 · Where Proof Stops

### Net time saved does not automatically turn into budget savings or long-term adoption

Even clean positive math inside a single workflow has hard boundaries. Saving 80 hours a month across ten employees frees 8 hours per person; it does not reduce payroll unless the team absorbs higher case volume or reallocates those hours to revenue-generating work.

Workflow math also degrades when customer policies, product catalogs, or upstream data formats drift—what passed a rollout gate in January can silently cross the rework breakeven line in July if nobody owns ongoing error audits. Finally, build-versus-buy and ROI models cannot measure organizational trust on their own. One high-profile customer escalation caused by an unchecked AI mistake can trigger a leadership freeze regardless of how strong the average monthly spreadsheet looks.

---

## Shortcut vs. Mechanism

| Approach | Summary |
| --- | --- |
| **The Obvious Shortcut: Demo Speed + Login Counts** | Time five clean examples in a workshop, multiply the best-case minutes saved by total headcount, ship a generic chat interface, and report weekly active users as proof of business value. |
| **The Mechanism: Net Rework Accounting + Gated Rollouts** | Measure full end-to-end handle time across clean cases, reworked defects, and QA overhead; score requirements for explicit fallback rules; route low-confidence cases straight to humans; and advance rollout stages only when net unit economics stay positive. |

---

## Worked Numerical Example: Rework Penalty vs. Time Saved on 1,000 Monthly Support Cases

### Setup
- **Volume:** 1,000 policy-review cases per month.
- **Manual baseline:** 12 minutes per case = 12,000 minutes (**200.0 hours/month**).
- **Loaded staff rate:** $60/hour (**$12,000/month** baseline labor cost).
- **AI drafting assistant:**
  - Clean case handle time: **4 minutes** (saves 8 minutes).
  - Defective draft rework time: **25 minutes** (reading the wrong draft, checking policy, and rewriting).
  - Operating cost (API usage, hosting, and seat licenses): **$2,400/month**.

### Calculation

**Scenario A — Ungated Pilot (80% clean, 20% defective, 30 hours/month QA & prompt maintenance):**
- Clean cases: `800 × 4 min = 3,200 min`
- Defective cases: `200 × 25 min = 5,000 min`
- QA and maintenance: `30 hrs = 1,800 min`
- **Total time:** `10,000 min` (**166.67 hours/month**)
- **Time saved:** `200.0 - 166.67 = 33.33 hours/month` → **$2,000/month** in gross labor value
- **Net monthly value:** `$2,000 - $2,400 = -$400/month` (negative ROI despite an 80% accurate demo)

**Scenario B — Confidence-Gated Rollout (hardest 15% routed straight to humans; remaining 85% at 94% clean / 6% defective; 15 hours/month maintenance):**
- Clean AI cases: `799 × 4 min = 3,196 min`
- Defective AI cases: `51 × 25 min = 1,275 min`
- Human-direct gated cases: `150 × 12 min = 1,800 min`
- QA and maintenance: `15 hrs = 900 min`
- **Total time:** `7,171 min` (**119.52 hours/month**)
- **Time saved:** `200.0 - 119.52 = 80.48 hours/month` → **$4,829/month** in gross labor value
- **Net monthly value:** `$4,829 - $2,400 = +$2,429/month`

### Takeaway
A 20% defect rate erased two-thirds of the demo's time savings and produced negative ROI. Routing just 15% of low-confidence cases around the model turned a **$400/month loss** into a **$2,429/month net gain** without changing the underlying foundation model.

---

## Counterevidence

1. Controlled field studies of customer support and consulting teams show that AI assistance raises speed most for novice workers while delivering smaller or occasionally negative net gains for senior specialists who must verify subtle edge cases.
2. Enterprise pilot surveys consistently find that a large share of generative AI proofs-of-concept never reach full production because integration, data-access permissions, and human review costs exceed the original model-demo estimate.
3. Even when an AI tool cuts per-ticket handle time, organizations frequently see total queue volume rise (induced demand or extra back-and-forth clarifications), keeping total staffing hours flat unless intake rules also change.

---

## Open Questions

1. How should a product lead price the hidden risk of silent errors—bad outputs that pass human review without triggering rework until a customer complains weeks later?
2. When does building a custom gated workflow beat buying a bundled vendor feature once model-upgrade velocity and internal maintenance turnover are included in three-year TCO?
3. What is the smallest continuous audit sample size needed to detect policy or data drift before a previously profitable workflow slips back below breakeven?
