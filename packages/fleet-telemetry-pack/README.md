# fleet-telemetry-pack

Compact robot fleet incident-bundle packer that computes intervention rates, mean time between disengagements (MTBD), recovery latency percentiles, and hotspot robots using only the Python standard library.

## Features

- Deterministic JSON incident bundles with SHA-256 content verification.
- Compact `zlib`-compressed binary packing and deterministic `gzip` (`mtime=0`) + SHA-256 content-addressed bundle deduplication (`IncidentBundleDeduplicator`).
- Fleet-wide and per-robot metrics: intervention rate per hour and per 100 tasks, disengagements per 100 km, autonomy-hour MTBD, distance MTBD, inter-arrival MTBD, right-censored zero-disengagement handling, p95 recovery time, and downtime ratio.
- Wilson score confidence bounds on hours-per-intervention (`wilson_hours_per_intervention`, `fleet_wilson_hours_bounds`), including finite lower bounds for right-censored zero-intervention cohorts.
- Firmware-version root-cause Pareto breakdown (`firmware_root_cause_pareto`) with per-firmware cumulative cause shares, vital-few classification, and Wilson HPI intervals.
- Fast deterministic `--bench` CLI benchmark emitting JSON receipts.
- Zero external runtime dependencies (Python 3.10+ stdlib only).

## Installation

```bash
pip install -e packages/fleet-telemetry-pack
```

## CLI Usage

Run the built-in warehouse fleet demonstration:

```bash
fleet-telemetry-pack --demo
```

Run the deterministic scale benchmark (pack, gzip/SHA-256 deduplication, Wilson bounds, firmware Pareto):

```bash
fleet-telemetry-pack --bench
```

Pack an input JSON file and write a compressed bundle:

```bash
fleet-telemetry-pack --input fleet_shift.json --write-bundle shift.ftp.zlib
```

Verify and unpack a compressed bundle:

```bash
fleet-telemetry-pack --verify-bundle shift.ftp.zlib
```

## Example Output

```json
{
  "fleet_id": "warehouse-alpha",
  "hotspot_robots": ["amr-03"],
  "summary": {
    "disengagements_per_100_km": 6.25,
    "downtime_ratio": 0.006274,
    "inter_arrival_mtbd_hours": 2.0,
    "intervention_rate_per_100_tasks": 1.5625,
    "intervention_rate_per_hour": 0.2273,
    "mean_recovery_seconds": 100.0,
    "mtbd_censored": false,
    "mtbd_hours": 5.5,
    "mtbd_km": 16.0,
    "p95_recovery_seconds": 210.0,
    "robot_count": 3,
    "shift_count": 3,
    "total_autonomy_hours": 22.0,
    "total_disengagements": 4,
    "total_distance_km": 64.0,
    "total_incidents": 5,
    "total_tasks_completed": 320
  }
}
```
