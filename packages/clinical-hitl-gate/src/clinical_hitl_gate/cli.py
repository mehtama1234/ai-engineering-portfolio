"""Command-line interface for clinical-hitl-gate."""

from __future__ import annotations

import argparse
import json
from typing import Sequence

from .core import (
    ClinicalHitlGate,
    GateError,
    ReviewDecision,
    RiskTier,
    summarize_queue,
    verify_audit_chain,
)
from .extensions import run_benchmark


def run_demo() -> dict[str, object]:
    """Execute a deterministic multi-case demonstration of the HITL gate."""
    gate = ClinicalHitlGate()
    base_ts = 1_700_000_000

    # Case 1: Moderate risk meeting floor -> single clinician signoff -> finalized
    case_routine = gate.submit_case(
        case_id="CASE-1001",
        patient_ref="PT-8841",
        recommendation="Order BMP and repeat troponin in 3 hours.",
        confidence=0.87,
        risk_tier=RiskTier.MODERATE,
        created_epoch=base_ts,
    )
    gate.claim_case(
        case_routine, clinician_id="clin-np-12", role="NP", timestamp_epoch=base_ts + 60
    )
    gate.record_signoff(
        case_routine,
        clinician_id="clin-np-12",
        role="NP",
        decision=ReviewDecision.APPROVE,
        timestamp_epoch=base_ts + 120,
        rationale="Consistent with chest pain protocol.",
    )
    gate.finalize(case_routine, actor_id="ehr_bridge", timestamp_epoch=base_ts + 150)

    # Case 2: High risk below escalation floor -> dual signoff with attending -> finalized with edit
    case_escalated = gate.submit_case(
        case_id="CASE-1002",
        patient_ref="PT-9920",
        recommendation="Initiate IV heparin bolus 80 units/kg.",
        confidence=0.74,
        risk_tier=RiskTier.HIGH,
        created_epoch=base_ts + 10,
    )
    gate.claim_case(
        case_escalated,
        clinician_id="clin-md-01",
        role="MD",
        timestamp_epoch=base_ts + 90,
    )
    gate.record_signoff(
        case_escalated,
        clinician_id="clin-md-01",
        role="MD",
        decision=ReviewDecision.APPROVE_WITH_EDITS,
        timestamp_epoch=base_ts + 180,
        rationale="Reduced bolus for renal impairment.",
        edited_recommendation="Initiate IV heparin bolus 60 units/kg and check aPTT in 6h.",
    )
    gate.claim_case(
        case_escalated,
        clinician_id="clin-pharm-04",
        role="PHARMD",
        timestamp_epoch=base_ts + 240,
    )
    gate.record_signoff(
        case_escalated,
        clinician_id="clin-pharm-04",
        role="PHARMD",
        decision=ReviewDecision.APPROVE,
        timestamp_epoch=base_ts + 300,
        rationale="Renal-adjusted dosing verified.",
    )
    gate.finalize(case_escalated, actor_id="ehr_bridge", timestamp_epoch=base_ts + 330)

    # Case 3: Attempted finalization without signoff -> blocked
    case_blocked = gate.submit_case(
        case_id="CASE-1003",
        patient_ref="PT-7715",
        recommendation="Discharge with outpatient cardiology follow-up.",
        confidence=0.96,
        risk_tier=RiskTier.CRITICAL,
        created_epoch=base_ts + 20,
    )
    blocked_reason = ""
    try:
        gate.finalize(case_blocked, actor_id="ehr_bridge", timestamp_epoch=base_ts + 40)
    except GateError as exc:
        blocked_reason = str(exc)

    cases = [case_routine, case_escalated, case_blocked]
    return {
        "summary": summarize_queue(cases),
        "blocked_finalization_example": {
            "case_id": case_blocked.case_id,
            "state": case_blocked.state.value,
            "error": blocked_reason,
        },
        "cases": [
            {
                "case_id": c.case_id,
                "risk_tier": c.risk_tier.value,
                "confidence": c.confidence,
                "state": c.state.value,
                "signoff_count": len(c.signoffs),
                "finalized_recommendation": c.finalized_recommendation,
                "audit_chain_valid": verify_audit_chain(c),
            }
            for c in cases
        ],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="clinical-hitl-gate",
        description="Confidence-floor and clinician-review state machine enforcing explicit signoff.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a deterministic demonstration showing routine signoff, escalation, and blocked finalization.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale benchmark exercising dual signoff, SLA alerts, overrides, and FHIR export.",
    )
    parser.add_argument(
        "--bench-cases",
        type=int,
        default=200,
        help="Number of synthetic cases to process when --bench is specified (default: 200).",
    )
    subparsers = parser.add_subparsers(dest="command")

    eval_parser = subparsers.add_parser(
        "evaluate",
        help="Evaluate a confidence score and risk tier against default policy floors.",
    )
    eval_parser.add_argument(
        "--confidence",
        type=float,
        required=True,
        help="Calibrated model confidence in [0.0, 1.0].",
    )
    eval_parser.add_argument(
        "--risk-tier",
        choices=[tier.value for tier in RiskTier],
        required=True,
        help="Clinical risk tier.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.demo:
        print(json.dumps(run_demo(), indent=2, sort_keys=True))
        return 0

    if args.bench:
        print(json.dumps(run_benchmark(case_count=args.bench_cases), indent=2, sort_keys=True))
        return 0

    if args.command == "evaluate":
        gate = ClinicalHitlGate()
        result = gate.evaluate(
            confidence=args.confidence,
            risk_tier=RiskTier(args.risk_tier),
        )
        print(json.dumps(result.to_dict(), indent=2, sort_keys=True))
        return 0

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
