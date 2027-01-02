# T07 — Robotics and physical AI

**Status:** complete for the 2026-11-23 snapshot
**Claim prefix:** `T07-C`  
**Scope:** civilian robotics and physical AI.

## What people in this area actually do

These roles connect sensing, state estimation, perception, planning, manipulation or locomotion, control, simulation, hardware interfaces, safety, and field evaluation. The work includes collecting and labeling demonstrations, training policies, calibrating sensors, defining safe action spaces, testing disturbances, diagnosing failures, and transferring validated behavior from simulation or lab environments to real machines.

## The simplest sensible architecture

Use conventional perception, planning, and feedback control when the environment and constraints are known and safety matters. Add learned perception or policies where hand-coded rules are brittle, but retain explicit state checks, limits, recovery behaviors, and an operator or safe-stop path. A high average success rate on nominal trials is not enough.

## Strong approaches and evidence

Simulation and domain randomization can reduce the cost and risk of collecting real-world data. A manipulation study reports strong real-robot transfer after selecting visual randomization parameters using an offline proxy task, but the result is tied to its tasks, robot, simulator, and transfer protocol. Other work shows that too much or poorly chosen randomization can harm simulation learning even when it seems likely to improve transfer.

Recovery is a first-class capability. Visuomotor imitation can compound small errors into out-of-distribution states; uncertainty-based recovery and failure-recovery demonstrations are approaches for detecting or correcting those states. Recovery must be evaluated on perturbations, partial observability, sensor degradation, changed goals, and safe aborts—not just nominal trajectories.

**Failure case:** a policy succeeds in a visually clean simulator but fails when lighting, object friction, camera pose, occlusion, payload, or calibration changes.  
**Practical response:** characterize the operating envelope, test boundary conditions, monitor uncertainty, and make recovery/stop behaviors explicit.

## Reliable practice

- Define task success, safety constraints, recovery, and abort conditions before training.
- Separate simulation, hardware-in-the-loop, lab, and field evidence; report each layer.
- Test perturbations and environmental slices, not only randomized average success.
- Calibrate sensors and actuators, log state/action traces, and preserve failure measurements where safe.
- Use conservative controllers and action limits around learned components.
- Evaluate repeated trials and long-horizon compounding errors.
- Treat sim-to-real parameters as hypotheses requiring transfer evidence, not universal settings.

## Practitioner skill map and comparison frame

Robotics work is a systems job. A perception improvement is not useful if it increases latency beyond the control loop; a policy improvement is not safe if it has no recovery behavior; and a simulator result is not field evidence. The practitioner should be able to trace a failure from sensor and calibration data through state estimation, planning, action selection, actuator response, and the safety supervisor.

Compare approaches at the same task, robot, operating envelope, and success definition. Report nominal success separately from collision/constraint violations, recovery success, intervention rate, time to completion, and performance after perturbation. For sim-to-real work, report what changed between simulation and the machine: camera, friction, payload, latency, lighting, calibration, and controller. For learned versus conventional components, hold the rest of the stack stable enough to identify where the benefit came from.

**Worked example:** a warehouse grasping system may use learned perception to propose an object pose, a motion planner to check reachability, and a conservative controller to execute the grasp. The meaningful test is not only whether the object was grasped in a clean scene; it includes occlusion, changed object pose, a failed grasp, a moving obstacle, sensor dropout, and safe stop behavior.

**Diagnostic failure case:** a robot enters an unfamiliar state after a small perception error and continues issuing actions because the policy has no uncertainty threshold. A robust design detects the out-of-envelope state, pauses or switches to a recovery policy, records the cause, and requests operator intervention when recovery confidence is low.

## Evidence comparison snapshot

| Approach | Task/data or condition | Metric/outcome | What the evidence supports | What it does not support |
|---|---|---|---|---|
| Conventional planning/control | Known geometry, constraints, and feedback signals | Completion, constraint violations, intervention | Predictable safety envelope and debuggability | Robustness to unmodeled perception variation |
| Learned perception/policy | Demonstrations or labeled data under defined robot/task conditions | Success, latency, generalization, safety violations | Improved behavior where rules are brittle | Safe behavior outside the training envelope |
| Sim-to-real/domain randomization | Simulator with transfer protocol and real-robot check | Transfer success and robustness slices | Reduced real-data cost under measured transfer | Field reliability across unseen hardware/conditions |
| Recovery/uncertainty policy | Perturbed or out-of-distribution states | Recovery success, safe abort, intervention rate | A way to bound compounding errors | That nominal success alone predicts recovery |

## What the repository demonstrates

Existing robotics and physical-AI checkpoints, tests, and role evidence cover sensing, control architecture, recovery, simulation, autonomy, and deployment assurance. They identify the required work but do not constitute a new robot experiment or independent field validation under this assignment.

## Reading path and open questions

- Review robotics/physical-AI checkpoints in `reports/research-entry-2026-11-17.md`.
- Read [Robust Visual Sim-to-Real Transfer](https://arxiv.org/abs/2307.15320).
- Read [Introspective Visuomotor Control](https://arxiv.org/abs/2103.11881) and [RACER](https://arxiv.org/abs/2409.14674).

Open questions: how should recovery quality be measured across task families; how much simulation diversity is enough; and what evidence best predicts safe behavior after deployment conditions change?

## Claims requiring ledger support

- `T07-C01`: Sim-to-real evidence is conditional on the robot, task, simulator, randomization, and operating envelope. **Label:** primary robotics evidence.
- `T07-C02`: Recovery, uncertainty, and safe abort behavior must be evaluated separately from nominal task success. **Label:** primary papers plus practice synthesis.
- `T07-C03`: Learned components should remain inside explicit sensing, control, safety, and operator boundaries. **Label:** repository role evidence plus safety practice.
