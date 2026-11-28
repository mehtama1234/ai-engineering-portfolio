# sensor-fault-abort

Zero-dependency Python library and CLI implementing a real-time sensor-health watchdog and latched safe-abort state machine for dropped frames, drift, non-monotonic timestamps, and stale telemetry.

## State Machine

- `NOMINAL` (`CONTINUE`): All supervised sensors are within timing and drift bounds.
- `DEGRADED` (`HOLD_AND_WARN`): Non-critical or sub-threshold warning faults occurred; recovers automatically after a configurable streak of clean frames.
- `SAFE_STOP` (`CONTROLLED_STOP`): Latched safety stop triggered by a critical sensor fault or repeated warnings; requires explicit `acknowledge_and_reset()`.
- `ABORTED` (`IMMEDIATE_ABORT`): Latched immediate abort triggered by severe staleness/drift, non-finite readings, non-monotonic timestamps, or a critical fault while already in `SAFE_STOP`.

## Redundant Supervision Extensions

- **Multi-Sensor Voting (`MultiSensorVoter`)**: Computes median or trimmed-mean consensus across redundant channels, isolates outlier/non-finite/stale channels, and detects quorum loss.
- **Innovation Residual Monitor (`InnovationResidualMonitor`)**: Evaluates Normalized Innovation Squared (NIS) for sudden spikes and two-sided CUSUM for slow persistent bias.
- **Graceful Degraded-Mode Control (`DegradedModeController`)**: Manages `NOMINAL -> SLOW -> SAFE_STOP` transitions with speed scaling, hysteresis recovery from `SLOW`, and latched `SAFE_STOP` requiring explicit reset.
- **Black-Box Ring Buffer (`BlackBoxRingBuffer`)**: Fixed-capacity flight recorder with freeze-on-trigger and configurable post-trigger frame capture for post-incident JSON export.
- **Unified Supervisor (`RedundantSafetySupervisor`)**: Composes voting, innovation monitoring, degraded-mode transitions, and black-box recording into one per-tick pipeline.

## Install

```bash
pip install -e packages/sensor-fault-abort
```

## CLI Usage

Run the built-in multi-sensor demonstration:

```bash
sensor-fault-abort --demo
```

Run a custom JSON scenario file:

```bash
sensor-fault-abort --scenario path/to/scenario.json
```

Run the deterministic multi-sensor voting, degraded-mode, and black-box benchmark:

```bash
sensor-fault-abort --bench
```

## Example Output

```json
{
  "final_snapshot": {
    "action": "IMMEDIATE_ABORT",
    "latched": true,
    "state": "ABORTED",
    "total_faults": 3,
    "warning_fault_streak": 1
  }
}
```
