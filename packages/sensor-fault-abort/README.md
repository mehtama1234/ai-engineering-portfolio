# sensor-fault-abort

Zero-dependency Python library and CLI implementing a real-time sensor-health watchdog and latched safe-abort state machine for dropped frames, drift, non-monotonic timestamps, and stale telemetry.

## State Machine

- `NOMINAL` (`CONTINUE`): All supervised sensors are within timing and drift bounds.
- `DEGRADED` (`HOLD_AND_WARN`): Non-critical or sub-threshold warning faults occurred; recovers automatically after a configurable streak of clean frames.
- `SAFE_STOP` (`CONTROLLED_STOP`): Latched safety stop triggered by a critical sensor fault or repeated warnings; requires explicit `acknowledge_and_reset()`.
- `ABORTED` (`IMMEDIATE_ABORT`): Latched immediate abort triggered by severe staleness/drift, non-finite readings, non-monotonic timestamps, or a critical fault while already in `SAFE_STOP`.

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
