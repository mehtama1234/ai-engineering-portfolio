# safety-case-builder

Standalone zero-dependency Python package for building and validating Goal Structuring Notation (GSN) safety cases linking hazards, mitigations, and verification evidence.

## What It Checks

- **GSN grammar compliance**: Enforces legal `SUPPORTED_BY` and `IN_CONTEXT_OF` node-type transitions across `GOAL`, `STRATEGY`, `SOLUTION`, `CONTEXT`, `ASSUMPTION`, and `JUSTIFICATION` nodes.
- **Graph integrity**: Detects dangling links, self-loops, directed cycles in `SUPPORTED_BY` arguments, missing root goals, and unreachable orphan nodes.
- **Evidence grounding**: Verifies that every `SOLUTION` has a `VERIFIED` status, a non-empty `artifact_ref`, and has not expired relative to a reference date, then propagates grounding bottom-up through the argument graph.
- **Hazard traceability**: Traces every `Hazard` through its `Mitigation` entries to GSN `GOAL` claims and underlying `SOLUTION` artifacts.

## Install

```bash
pip install -e packages/safety-case-builder
```

## CLI Usage

Run the built-in Autonomous Emergency Braking (AEB) demo safety case:

```bash
safety-case-builder --demo
```

Export the demo JSON, edit it, and validate with strict exit-code enforcement:

```bash
safety-case-builder --export-demo aeb_case.json
safety-case-builder --input aeb_case.json --reference-date 2026-06-01 --strict
```

## Example Output

```json
{
  "case_id": "SC-AEB-001",
  "valid": true,
  "summary": {
    "node_count": 9,
    "link_count": 8,
    "hazard_count": 2,
    "root_goal_ids": ["G1"],
    "grounded_goals": ["G1", "G2", "G3"],
    "ungrounded_goals": [],
    "grounded_ratio": 1.0,
    "error_count": 0,
    "warning_count": 0
  },
  "issues": [],
  "hazard_traces": [
    {
      "hazard_id": "H1",
      "severity": "CATASTROPHIC",
      "mitigation_ids": ["M1"],
      "goal_ids": ["G2"],
      "evidence_ids": ["Sn1"],
      "verified_evidence_ids": ["Sn1"],
      "fully_verified": true
    },
    {
      "hazard_id": "H2",
      "severity": "CRITICAL",
      "mitigation_ids": ["M2"],
      "goal_ids": ["G3"],
      "evidence_ids": ["Sn2"],
      "verified_evidence_ids": ["Sn2"],
      "fully_verified": true
    }
  ]
}
```
