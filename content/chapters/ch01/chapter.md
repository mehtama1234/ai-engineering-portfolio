# Chapter 01: From Guesswork to Measured Gates: AI Evaluation & Observability

**Profile:** AI Evaluation & Observability Engineer (T01)  
**Core Question:** How do teams tell whether a prompt, model, or retrieval change actually improved an AI system before users feel the regression?  
**Linked Packages:** `eval-gate`, `llm-judge-calib`, `trace-replay-diff`, `drift-sentinel`, `redteam-harness`

---

## 01 · The Problem — Silent failures hide behind fluent answers

Traditional software tests check exact outputs: a function either returns the expected number or throws an error. Language models break that habit because their outputs are probabilistic—small wording changes in a prompt, a retriever update, or a model snapshot swap can shift behavior without raising a single exception. An assistant can sound polite and confident while citing the wrong refund policy, dropping a required JSON field, or calling the wrong tool. When teams ship changes after skimming a handful of examples, regressions slip straight into production and surface days later as support tickets or quiet user churn.

## 02 · Why the Obvious Shortcut Fails — Vibe checks and uncalibrated judges create false confidence

The first shortcut teams try is manual spot-checking on ten or twenty prompts. Small samples hide rare but expensive failures and invite confirmation bias. The second shortcut is dropping in an LLM-as-a-judge—using one language model to grade another model's answers—without checking whether the judge agrees with human experts. Uncalibrated judges routinely favor longer, more polite responses over accurate ones, and their verdicts can flip simply by swapping which answer appears first. Worse, collapsing all test cases into one unweighted average lets a small gain on easy questions mask a severe failure on high-risk workflows.

## 03 · The Mechanism — Replayable traces, calibrated judges, and slice-level gates

Reliable evaluation treats every AI change like a controlled experiment backed by five linked practices:

1. **Replayable traces (`trace-replay-diff`):** Log full execution traces—prompts, retrieved context, tool calls, and latency—so candidate changes can be replayed against identical historical inputs.
2. **Slice-level release gates (`eval-gate`):** Combine fast deterministic checks (schema validation, policy rules, tool arguments) with risk-stratified pass thresholds, blocking deployment if any critical slice regresses.
3. **Calibrated automated judges (`llm-judge-calib`):** Whenever open-ended grading is needed, calibrate automated judges against a human-labeled gold set using chance-adjusted agreement (such as Cohen's kappa) and bias audits.
4. **Pre-release adversarial probing (`redteam-harness`):** Probe security and policy boundaries systematically before changes reach users.
5. **Post-deploy drift monitoring (`drift-sentinel`):** Watch live traffic after launch for shifts in input topics, refusal rates, or latency distributions.

## 04 · Where Proof Stops — Metrics measure what you wrote down, not what you forgot

An evaluation suite can only catch failure modes represented in its test slices and grading rubrics. If users adopt a new workflow that never appeared in historical traces, or if a rubric rewards brevity at the expense of a legally required disclaimer, every automated gate can stay green while real-world quality drops. Offline trace replay also has a structural ceiling in multi-turn conversations: changing the assistant's reply in turn one alters what a real user would say in turn two, so replaying the recorded turn-two prompt only approximates live behavior. Automated gates narrow the risk of shipping blind, but ongoing human review of sampled production traces remains necessary.

---

## Shortcut vs. Mechanism

| Approach | What Happens |
| --- | --- |
| **Shortcut:** Spot-checking 10 prompts and trusting one unweighted judge score | An engineer edits a system prompt, tests ten manual examples, runs an uncalibrated LLM judge across a mixed dataset, sees the average score rise from 0.84 to 0.85, and deploys. High-risk billing failures, judge length bias, and latency spikes go undetected until customers complain. |
| **Mechanism:** Trace replay, calibrated judges, and risk-stratified release gates | Every candidate change replays a versioned production trace set (`trace-replay-diff`), combines deterministic checks with a human-calibrated judge (`llm-judge-calib`), enforces per-slice regression thresholds (`eval-gate`), tests adversarial prompts (`redteam-harness`), and tracks post-deploy drift (`drift-sentinel`). |

---

## Worked Example: Why a +1.2% overall gain hid a 12% billing regression

- **Setup:** A customer-support assistant is evaluated on 1,000 replayed traces split into two risk slices: 800 routine FAQ queries (low risk) and 200 refund/billing disputes (high risk). The baseline model passes 85.0% of FAQs (680/800) and 80.0% of billing disputes (160/200). A candidate prompt change passes 89.5% of FAQs (716/800) but drops to 68.0% on billing disputes (136/200).
- **Calculation:**
  - Baseline overall pass rate = `(680 + 160) / 1000 = 840 / 1000 = 84.0%`.
  - Candidate overall pass rate = `(716 + 136) / 1000 = 852 / 1000 = 85.2%` (+1.2 percentage points). A naive single-score gate approves the release.
  - Applying a slice-level gate (`eval-gate`) that blocks any >2.0 percentage-point drop on high-risk slices catches the -12.0 percentage-point billing collapse (24 newly broken cases).
  - If an uncalibrated LLM judge has a 10% false-positive rate on billing policy failures, it mislabels about 6 of the 64 failed billing cases as passes, reporting 71.0% instead of 68.0% until corrected via human-labeled calibration (`llm-judge-calib`).
- **Takeaway:** Gate releases on risk-stratified slices and calibrated judge error bounds—never on a single unweighted average.

---

## Counterevidence & Trade-offs

1. Static evaluation suites invite prompt overfitting: teams optimize wording to pass 500 fixed cases while live user satisfaction stays flat or declines on fresh phrasings.
2. Heavy evaluation pipelines with slow LLM judges can stretch CI turnaround from minutes to hours, tempting engineers to bypass gates or bundle too many unrelated edits into one deploy.
3. Overly rigid deterministic checks on free-form text (such as exact string matching) generate high false-failure rates, causing alert fatigue and leading teams to ignore genuine regressions.

---

## Open Questions

1. How small can a human-labeled calibration set be while still detecting judge drift after a model provider silently updates a hosted checkpoint?
2. What is the most reliable way to evaluate multi-turn conversations offline when a new assistant response in turn one invalidates the recorded user message in turn two?
3. How should an engineering team split its compute and human-review budget between pre-release adversarial probing (`redteam-harness`) and post-release production drift monitoring (`drift-sentinel`)?
