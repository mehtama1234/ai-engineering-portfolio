# T14 — Aerospace, defense, and autonomy: civilian assurance

**Status:** complete for the 2026-11-23 snapshot
**Claim prefix:** `T14-C`  
**Scope:** civilian applications and general assurance only. This chapter excludes military targeting, weapons, and attack use.

## What people in this area actually do

Civilian autonomy and aerospace roles build or assure inspection, navigation, docking, mapping, transport, and other systems that sense the world, estimate state, plan, and act under uncertainty. Assurance work defines hazards, operating envelopes, sensor and actuator failure behavior, runtime monitors, safe aborts, human override, simulation and field evidence, logging, and change control.

## The simplest sensible approach

Keep safety-critical boundaries explicit: independent state checks, geofences or motion constraints where applicable, conservative fallback modes, operator authority, and a deterministic safe stop or abort. Use learning for perception or planning only with evidence that it remains inside the intended envelope. Treat simulation as a coverage and stress tool, not as a substitute for field evidence.

## Strong approaches and evidence

Runtime assurance (RTA) places a monitor or safety controller around an advanced policy and intervenes when constraints are threatened. Run-time assurance research for autonomous spacecraft inspection demonstrates how translational safety constraints can be enforced around an autonomy problem. The result supports the assurance pattern, not a certification of a spacecraft or a general guarantee of safe autonomy.

The FAA's AI safety-assurance roadmap treats assurance as a designer responsibility and emphasizes evidence, responsibility allocation, and lifecycle thinking. Civilian autonomy evidence should therefore include nominal performance, degraded sensors, off-nominal states, operator handoff, abort behavior, and field conditions.

**Failure case:** a simulator shows high navigation success, but a sensor dropout or unexpected obstacle causes the planner to continue with stale state.  
**Practical response:** detect stale/invalid inputs, bound the action, transition to a safe mode, notify the human, and record the event for re-evaluation.

## Reliable practice

- State intended use, operating envelope, hazards, and prohibited states.
- Test sensor dropout, disagreement, delay, calibration drift, occlusion, communication loss, and actuator limits.
- Separate simulation, hardware-in-the-loop, controlled field, and operational evidence.
- Make abort, fallback, and human override observable and testable.
- Use independent monitors for critical constraints where feasible.
- Preserve traceable scenario, configuration, event, and operator records.
- Reassess after model, sensor, environment, or mission changes.

## Practitioner skill map and comparison frame

Civilian autonomy practitioners need systems engineering, hazard analysis, sensing and control literacy, verification planning, human-factors judgment, and disciplined configuration management. The assurance question is whether the system remains within a defined envelope and transitions safely when it cannot establish that it is. A model score is only one input to that argument.

Compare autonomy designs at the same mission, envelope, sensor availability, communication assumptions, and intervention policy. Separate nominal completion from constraint violations, stale-state detection, safe-abort success, operator takeover time, recovery, and field transfer. Report which cases were simulated, hardware-in-the-loop, controlled-field, or operational; do not combine them into one undifferentiated success rate.

**Worked example:** an inspection vehicle may use learned perception to identify a target, a planner to propose a route, and an independent monitor to enforce separation and energy limits. If the camera becomes unreliable, the monitor should bound the action and transition to a safe mode while the operator receives enough state to decide whether to resume or abort.

**Diagnostic failure case:** a simulator hides a sensor-delay failure, so the planner continues using stale state. The assurance response is to model delay and disagreement explicitly, detect stale inputs, test the abort path, and preserve the scenario/configuration trace for the next safety review.

## Evidence comparison snapshot

| Approach | Task/data or condition | Metric/outcome | What the evidence supports | What it does not support |
|---|---|---|---|---|
| Conventional safety envelope | Known hazards, constraints, sensors, and operator authority | Constraint violations, safe-stop success, intervention | Explicit boundaries around autonomy | Robustness to unknown environments by itself |
| Runtime assurance | Advanced policy monitored by an independent constraint/safety layer | Interventions, abort success, unsafe-state avoidance | Bounded consequences of policy failure | Certification or proof of full mission success |
| Simulation/HIL | Scenario distributions, faults, and hardware/software configuration | Coverage, nominal/degraded success, timing | Cheap stress and regression evidence | Field reliability under unmodeled conditions |
| Controlled/operational field evidence | Real sensors, communication, environment, and operator | Handoff, recovery, mission outcome, incidents | Stronger transfer and assurance evidence | Permanent safety after future model or mission changes |

## What the repository demonstrates

Existing aerospace/autonomy, inspection, robotics, and assurance checkpoints identify sensor failures, safe aborts, human override, and simulation-versus-field evidence as the relevant work. They are research inputs, not a claim of flight certification or operational safety.

## Reading path and open questions

- Review autonomy/inspection/assurance entries in `reports/research-entry-2026-11-17.md`.
- Read [Run Time Assurance for Autonomous Spacecraft Inspection](https://arxiv.org/abs/2302.02885).
- Read the [FAA AI Safety Assurance Roadmap](https://www.faa.gov/aircraft/air_cert/step/roadmap_for_AI_safety_assurance).
- Cross-link T07 for physical recovery and T06 for governance and incident evidence.

Open questions: how can simulation coverage be related to field risk; when is an RTA monitor independent enough; and how should human override performance be evaluated under time pressure and degraded communications?

## Claims requiring ledger support

- `T14-C01`: Civilian autonomy assurance requires evidence across nominal, degraded, simulated, and field conditions. **Label:** official roadmap plus systems practice.
- `T14-C02`: Runtime monitors, safe aborts, and human override bound the consequences of autonomy failure. **Label:** primary assurance research plus practice synthesis.
- `T14-C03`: Simulation evidence is not permission to deploy or proof of field reliability. **Label:** evidence-method requirement.
