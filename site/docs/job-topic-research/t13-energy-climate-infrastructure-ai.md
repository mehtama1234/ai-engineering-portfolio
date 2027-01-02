# T13 — Energy, climate, and infrastructure AI

**Status:** complete for the 2026-11-23 snapshot
**Claim prefix:** `T13-C`

## What people in this area actually do

These roles forecast demand, weather, renewable generation, failures, or environmental conditions; optimize schedules and resources; monitor assets; and integrate models with physical operating limits, markets, control rooms, or maintenance workflows. They combine data engineering, time-series modeling, uncertainty, optimization, simulation/digital twins, domain expertise, and deployment monitoring.

## The simplest sensible approach

Start with a physical or statistical baseline and a constrained decision model. Use AI where it improves forecast skill, uncertainty, prioritization, or optimization under the actual operating horizon. Keep hard constraints, fallback policies, reserve margins, and human/operator review outside the learned predictor.

## What strong evidence looks like

Energy forecasting papers show that performance depends on horizon, weather inputs, season, location, and the operational decision. Recent probabilistic forecasting work evaluates proper scoring rules and shows how joint demand/supply distributions can improve reserve allocation; this is more decision-relevant than a single point forecast. Digital-twin and optimization studies can demonstrate savings in simulation, but simulated savings are not field savings unless the model, constraints, baseline, and measurement boundary are credible.

**Failure case:** a forecast has low average error but misses extreme weather or ramp events, causing reserve or maintenance decisions to fail.  
**Practical response:** evaluate tails, calibration, scenarios, constraint violations, and downstream decisions, then monitor drift as assets and climate conditions change.

## Reliable practice

- Use chronological and site/asset-aware splits; avoid leakage from future weather or maintenance information.
- Report probabilistic calibration and decision metrics, not only RMSE/MAE.
- Tie optimization to explicit physical, safety, market, and maintenance constraints.
- Compare against persistence, physics-based, statistical, and operator baselines.
- Validate savings or reliability against a defined counterfactual and measurement period.
- Test extreme events, missing sensors, distribution shift, and forecast failure.
- Keep fallback control and operator override available.

## Practitioner skill map and comparison frame

Energy and infrastructure practitioners combine time-series analysis with physical operations, optimization, maintenance, and risk management. They must understand the constraint that makes a prediction useful: reserve allocation, dispatch, maintenance priority, capacity planning, or reliability. The learned model is one component in a constrained decision loop, and the operator needs to know when the forecast is outside its validity range.

Compare forecasting or optimization methods against persistence, physics-based, statistical, and operator baselines at the same horizon, site, data availability, and decision boundary. Report point error, probabilistic calibration, tail behavior, constraint violations, cost/reliability outcomes, and fallback performance. For savings, define the counterfactual, weather normalization, measurement boundary, and time window before deployment. A simulated digital-twin improvement is a planning result until those assumptions are checked against operations.

**Worked example:** a renewable operator uses a probabilistic generation forecast to set reserve. The useful output is a calibrated distribution at the decision horizon, plus a fallback when sensors or weather inputs fail. The operator should be able to see why the forecast is uncertain and how the reserve rule changes—not merely receive a point estimate.

**Diagnostic failure case:** average forecast error improves, but rare ramp events are missed. Tail-weighted evaluation, scenario testing, operator escalation, and a conservative fallback may be more valuable than another small average-error gain.

## Evidence comparison snapshot

| Approach | Task/data or condition | Metric/outcome | What the evidence supports | What it does not support |
|---|---|---|---|---|
| Persistence/statistical baseline | Same site, horizon, and available inputs | Error, calibration, decision cost | A credible minimum for forecast improvement | Physical or operational optimality |
| Probabilistic forecasting | Horizon, weather regime, site, and reserve decision are stated | Proper scores, calibration, tail coverage, reserve outcomes | Better uncertainty-aware decisions in the reported setting | Savings across assets without local validation |
| Constrained optimization | Forecasts plus physical, safety, market, or maintenance limits | Cost, reliability, violations, operator interventions | Decision value under explicit constraints | Safe control if constraints or forecasts are wrong |
| Digital twin | Simulation assumptions, baseline, and measurement boundary are stated | Simulated savings/reliability and sensitivity | Planning insight and scenario analysis | Field savings or live-control permission by itself |

## What the repository demonstrates

Energy, climate, and infrastructure checkpoints in the existing research map forecasting, optimization, digital twins, operating limits, and deployment evidence. They do not establish a field savings result or authorize live control changes under this assignment.

## Reading path and open questions

- Review the energy/climate checkpoint entries in the repository.
- Read [probabilistic day-ahead forecasting](https://www.nature.com/articles/s41467-026-69015-w).
- Read [PV forecasting across plants and horizons](https://www.nature.com/articles/s41467-026-73817-3).
- Read [energy-management digital twins](https://arxiv.org/abs/2007.12129).

Open questions: which uncertainty measures operators actually use; how to measure causal savings under changing weather and demand; and when a digital twin is sufficiently credible for planning versus control.

## Claims requiring ledger support

- `T13-C01`: Energy AI must be evaluated on decisions, constraints, and uncertainty, not forecast error alone. **Label:** primary energy research plus practice synthesis.
- `T13-C02`: Field savings and reliability require a credible counterfactual and measurement boundary. **Label:** deployment-method requirement.
- `T13-C03`: Fallbacks and human/operator override remain necessary under sensor, forecast, and distribution failures. **Label:** repository evidence plus infrastructure practice.
