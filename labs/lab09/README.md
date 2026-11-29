# LAB09 — Sim-to-Real Field Failure on Stale Sensor Telemetry

- **Job Profile:** Robotics, Physical AI & Hardware Systems Engineer (Chapter 09)
- **Linked Packages:** `sensor-fault-abort`, `sim2real-envelope`, `edge-thermal-budget`

## Production Incident

A manipulation policy ignored 400ms camera frame drops and exceeded edge thermal TDP limits during continuous operation.

## How to Grade

```bash
python3 labs/grade.py --lab lab09 --submission labs/lab09/broken.json
python3 labs/grade.py --lab lab09 --submission labs/lab09/solution.json
```
