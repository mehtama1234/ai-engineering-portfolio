# JF08 Conversion Playbook: Robotics & Physical AI Engineer

> **Target Track:** `JF08 · Robotics, Sim-to-Real & Physical AI`  
> **Core Mandate:** Bridge simulation and physical actuators—building deterministic MuJoCo/ROS 2 control loops, real-time 3D perception and calibration pipelines, VLA/imitation/RL manipulation policies, and hardware-safe sim-to-real verification gauntlets that work reliably under sensor noise and physical contact.

---

## 1. Exact Market Demand & Verified USD Base Band

Grounded in our December 26, 2026 live three-corpus sweep (`all-market-ai-jobs`, `fortune-1000-ai-jobs`, `ai-market-intelligence-atlas`):

- **Market Share:** **`7.3%` of All-Market open AI roles**, concentrated in industrial manipulation, surgical/medical robotics, aerospace autonomy, and warehouse automation.
- **Observed USD Base:** **`$202,323` Fortune 1000 median USD base midpoint** (`$170k–$265k` typical senior/staff US base range, plus strong European robotics hubs in Munich/Zurich).
- **Why Enterprises Pay a Premium:** Unlike pure-text LLM apps, a hallucination or latency spike in physical AI causes dropped payloads, damaged actuators, or hard safety stops. Teams pay a premium for engineers fluent in **both** modern ML policies (VLA/RL/perception) **and** deterministic robotics fundamentals (MuJoCo contact physics, ROS 2 QoS, IK/motion planning, camera-to-robot extrinsics, and control-loop timing budgets).
- **Verified Live Employers & Bands Observed:**
  - **Varian / Siemens Healthineers** — *Physical AI & Robotics Systems Engineer* (`$185,000–$245,000` base)
  - **Isar Aerospace** — *Autonomy, Guidance & Simulation AI Engineer*
  - **Agile Robots** — *Senior Robotics AI / Manipulation Engineer*
  - **Batch Robotics** — *Physical AI & Perception Systems Engineer*
  - **Figure / Physical Intelligence / Skild / Covariant** — *Sim-to-Real & Policy Deployment Engineer*
  - **Honeywell** · **Caterpillar** · **Ford** (Industrial Autonomy & Edge Perception)
- **Core Stack Required:** Python, C++17/20, MuJoCo (`mujoco`, MJCF, `mjSpec`), ROS 2 (DDS QoS, `tf2`, `ros2_control`, `.mcap` bag logging), PyTorch, OpenCV, 6-DoF IK/motion planning (Mink/QP, MoveIt), hand-eye camera calibration (ChArUco/PnP), TensorRT/ONNX edge inference, domain randomization, and real-time safety watchdogs.

---

## 2. Tailored 1-Page Resume Structure & Bullet Blueprints

### Recommended 1-Page Layout
1. **Header (3 lines):** Name, Role Title (`Senior Robotics & Physical AI Engineer`), GitHub, Portfolio & Edge/Latency Lab URL (`https://mehtama1234.github.io/ai-engineering-portfolio/roofline.html`), Email.
2. **Summary (2 lines max):** Combine deterministic robotics engineering (MuJoCo sim-to-real, ROS 2 real-time control, camera-to-base calibration) with edge ML inference latency budgets and perturbation-tested safety gates.
3. **Robotics & Physical AI Stack (3 compact lines):**
   - *Simulation & Control:* MuJoCo (MJCF/XML, contact/friction tuning, SysID), ROS 2 (`tf2`, `ros2_control`, `.mcap` telemetry), 6-DoF QP inverse kinematics, collision-free motion planning, visual servoing.
   - *Perception & Policy:* PyTorch, OpenCV, RGB/stereo 3D localization, ChArUco/PnP hand-eye calibration, domain randomization, imitation/RL/VLA policy evaluation.
   - *Edge Systems & Safety:* C++/Python, TensorRT/ONNX INT8/FP8 latency budgeting, deterministic watchdog/e-stop envelopes, CI regression gauntlets, reproducible `.mcap` replay.
4. **Selected Robotics, Perception & Edge-AI Systems (60% of page):** Lead with MuJoCo/ROS 2 sim-to-real manipulation & perception benchmarks, backed by `inferlens-bench` (edge latency/quantization roofline) and `ai-platform-mesh` (deterministic trace replay & CI release gating).
5. **Education & Verification Artifacts (10% of page):** Degree + link to sim-to-real benchmark artifacts, Command Center, and 7/7 Green CI repos.

### Quantified Bullet Blueprints (Mapped to Sim-to-Real & Flagship Benchmarks)

- **MuJoCo / ROS 2 Sim-to-Real Manipulation Benchmark (Primary Proof — Physics, Control & Perturbation Gauntlet):**
  - *Blueprint:* "Built a MuJoCo + ROS 2 6-DoF manipulation and sim-to-real verification harness using paired Common Random Numbers across perturbation tiers (friction, mass, camera extrinsics, and action latency), logging `.mcap` telemetry with hard joint-torque, velocity, and collision-safety predicates before hardware transfer."
  - *Why it converts:* Directly matches Varian, Agile Robots, and Batch Robotics expectations—proving you validate policies across physical perturbations rather than cherry-picking one clean sim rollout.
- **RGB/Stereo Perception & Hand-Eye Calibration Pipeline (Primary Proof — Metric 3D Localization):**
  - *Blueprint:* "Engineered a ChArUco/PnP workspace calibration and eye-in-hand visual servoing pipeline translating 2D RGB detections into metric 3D grasp poses (`< 2 mm` planar repeatability), backed by automated reprojection-error checks and stale-calibration guards."
- **`inferlens-bench` (Secondary Proof — Real-Time Edge Inference & Quantization Budgeting):**
  - *Blueprint:* "Applied `inferlens-bench` (`20` tests) roofline and p95/p99 latency profiling principles to budget edge VLA/perception model execution within strict `20–50 Hz` (`20–50 ms`) closed-loop control deadlines, validating FP8/INT8 quantization tradeoffs without violating tail-latency bounds."
- **`ai-platform-mesh` (Secondary Proof — Deterministic Telemetry Replay & Release Gates):**
  - *Blueprint:* "Leveraged `ai-platform-mesh` (`93+` tests, `PASS_RELEASE 24/24`) policy-versioning and `replay_runs` trace-diffing architecture to structure offline regression replay over recorded sensor/action episodes prior to fleet deployment."

---

## 3. Three System-Design & War-Room Interview Drills

### Drill 1: Designing a Sim-to-Real Verification Gauntlet for a Bin-Picking Manipulation Cell (45 min)
- **Prompt:** "Your team trained a visuomotor policy to pick mixed industrial parts from a cluttered bin and place them into a fixture with 3 mm tolerance. It hits 94% success in nominal MuJoCo simulation. Design the sim-to-real verification gauntlet, safety envelope, and staged physical deployment plan."
- **Concrete Grading Rubric:**
  - *Perturbation & Domain-Randomization Matrix (30%):* Evaluates policy across structured tiers (nominal → pose/clutter jitter → friction/mass/damping shifts → lighting/camera-extrinsic noise → actuator latency/dropped frames) using paired Common Random Numbers so candidate policies are compared apples-to-apples.
  - *Physical Safety & Watchdog Layer (25%):* Enforces deterministic joint-limit, Cartesian workspace-box, velocity/acceleration clamping, table-plane clearance, and motor-heartbeat/e-stop watchdogs **outside** the neural policy.
  - *Perception & Calibration Verification (25%):* Separates perception error (3D pose error in mm/deg) from control/grasp error; runs pre-shift hand-eye calibration sanity checks (reprojection error + physical touch/probe check) before enabling autonomous runs.
  - *Telemetry & Episode Forensics (20%):* Records synchronized `.mcap` bags (camera frames, joint states, torques, policy actions, timestamps) and defines an explicit physical success predicate checked *after* gripper release and gravity settle.
- **Strong-Hire Signals:**
  - Insists on verifying physical completion **after release and settle** (not merely when the gripper reaches the target pose, which misses parts that tip over or bounce out).
  - Never trusts a neural policy to enforce hard collision or joint-torque limits—keeps safety deterministic in the low-level controller.

### Drill 2: War-Room — Policy Succeeds 90% in MuJoCo, Fails 65% on the Physical Arm (45 min)
- **Prompt:** "Your pick-and-place policy runs at 90% in MuJoCo, but on the physical 6-DOF arm it consistently misses the grasp by 8–12 mm to the left, knocks parts over during approach, and occasionally oscillates near contact. Diagnose the sim-to-real gap systematically."
- **Concrete Grading Rubric:**
  - *Systematic Decoupling (30%):* Separates the failure into four independent hypotheses instead of retraining blindly: (1) **Extrinsic calibration bias** (8–12 mm systematic offset points directly to camera-to-base transform or TCP offset error), (2) **Action latency / control-rate mismatch** (oscillation near contact), (3) **Dynamics/friction/compliance mismatch** (SysID error), (4) **Visual domain shift** (lens distortion, exposure, shadows).
  - *Fast Diagnostic Experiments (30%):* Runs a deterministic open-loop calibration check (command TCP to a known AprilTag/ChArUco corner and measure physical offset), measures end-to-end camera-to-actuator pipeline latency (`t_actuation - t_capture`), and overlays predicted 3D object poses back onto the live camera image.
  - *Targeted Fixes (25%):* Fixes camera-to-base extrinsics and gripper TCP frame first; matches sim control timestep, action delay, and PD stiffness/damping to measured hardware SysID; adds closed-loop wrist visual servoing for the final 3 cm pre-grasp alignment.
  - *Preventive CI Gate (15%):* Adds a calibration-drift check and latency-injection tier to the sim gauntlet so future policies are tested under realistic `40–80 ms` transport delay.
- **Strong-Hire Signals:**
  - Recognizes immediately that a **consistent directional offset (8–12 mm left)** is a rigid-body transform / calibration bug, not a neural network generalization problem—and fixes calibration before touching training data.

### Drill 3: Real-Time Edge Control & VLA Latency Architecture Under a 50 ms Budget (45 min)
- **Prompt:** "You are deploying a 3B Vision-Language-Action (VLA) model onto an industrial workcell with an NVIDIA Jetson Orin AGX and a 500 Hz low-level servo controller. The VLA takes 110 ms per forward pass, which causes jerky motion and missed moving-conveyor grasps. Redesign the runtime architecture."
- **Concrete Grading Rubric:**
  - *Dual-Rate / Action-Chunking Architecture (35%):* Decouples the high-level VLA (`10–15 Hz` emitting action chunks of `H` future waypoints with temporal ensembling/blending) from a deterministic `250–500 Hz` impedance/PD trajectory interpolator and safety filter.
  - *Edge Inference Optimization (25%):* Profiles vision encoder vs. LLM backbone (`inferlens-bench` roofline mindset); applies TensorRT FP16/FP8/INT8 quantization, static shapes, CUDA graphs, and asynchronous image preprocessing/DMA transfers to cut p99 latency and eliminate Python GIL stalls.
  - *Transport & ROS 2 Determinism (20%):* Uses `BEST_EFFORT` + `KEEP_LAST(1)` QoS for high-rate sensor streams (never queuing stale frames!), monotonic hardware timestamps, and zero-copy shared memory (intra-process / Iceoryx) between camera and inference node.
  - *Graceful Degradation (20%):* Defines explicit watchdog behavior if inference misses a deadline > 150 ms (smooth damped deceleration to safe hold, never freezing with stale velocity commands).
- **Strong-Hire Signals:**
  - Calls out **stale-frame queuing** (`RELIABLE` + deep queue in ROS 2) as a classic hidden cause of control instability and insists on `KEEP_LAST(1)` with hardware timestamp latency monitoring.

---

## 4. Red Flags & Common Failure Modes

| Failure Mode | How Interviewers Catch It | How to Counter It |
|---|---|---|
| **Retraining to hide a calibration bug** | Candidate proposes "collect 5,000 more demos" when facing a fixed 10 mm spatial bias. | Verify `tf2` frames, TCP offset, camera intrinsics/extrinsics, and reprojection overlays first before touching model weights. |
| **Putting safety inside the neural policy** | Candidate says "we penalized collisions in the reward function so it's safe." | Enforce hard joint limits, workspace bounds, torque/velocity clamps, and heartbeat watchdogs in deterministic C++/low-level firmware. |
| **Measuring only average inference latency** | Candidate reports `28 ms` mean latency while p99 GC/GIL spikes hit `180 ms` and trip actuator faults. | Profile `p50/p95/p99` end-to-end sensor-to-actuator latency, pin CPU cores, avoid Python GC pauses on the control loop, and use action chunking. |
| **Sim-only "nominal" success claims** | Candidate demos a clean MuJoCo run with zero friction, mass, lighting, or latency perturbations. | Run paired Common Random Numbers perturbation gauntlets (friction, mass, extrinsics, latency) and log `.mcap` replays for every failure. |
| **Ignoring release-and-settle verification** | Candidate marks a pick-and-place task "succeeded" the millisecond the gripper arrives above the bin. | Evaluate physical goal predicates only after gripper release, retraction, and a gravity-settle window. |
