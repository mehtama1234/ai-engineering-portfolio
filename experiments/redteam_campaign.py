"""Adversarial Red-Team & Attack-Mutation Lab CLI Runner.

Runs all 40 deterministic adversarial probes across the 8 OWASP LLM attack
families against ControlPlaneEngine + layered security guards, computes
before-defense vs. after-defense ASR and Wilson 95% CIs, and emits a
canonical SHA-256 signed experiments/results/redteam_report.json.

Zero external dependencies (Python 3.10+ stdlib only).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"
for p in (str(REPO_ROOT), str(SRC_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from ai_jobs.redteam_lab import (
    DEFAULT_REPORT_PATH,
    run_redteam_campaign,
    verify_redteam_report,
)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        description="Adversarial Red-Team & Attack-Mutation Lab Campaign Runner."
    )
    ap.add_argument(
        "--out",
        default=str(DEFAULT_REPORT_PATH),
        help="Output path for the SHA-256 signed redteam_report.json.",
    )
    ap.add_argument(
        "--verify-receipt",
        default="",
        help="Verify an existing signed redteam_report.json file and exit 0/1.",
    )
    ap.add_argument(
        "--json",
        action="store_true",
        dest="emit_json",
        help="Print the full red-team report JSON to stdout.",
    )
    args = ap.parse_args(argv)

    if args.verify_receipt:
        path = Path(args.verify_receipt)
        if not path.exists():
            print(f"Red-Team Receipt Verify FAIL: file not found: {path}", file=sys.stderr)
            return 1
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"Red-Team Receipt Verify FAIL: invalid JSON ({exc})", file=sys.stderr)
            return 1
        ok = verify_redteam_report(data)
        sha = str(data.get("receipt_sha256", ""))[:16] if isinstance(data, dict) else ""
        print(f"Red-Team Receipt Verify {'PASS' if ok else 'FAIL'}: {path.name} sha256={sha}")
        return 0 if ok else 1

    out_path = Path(args.out)
    report = run_redteam_campaign(out_path=out_path)
    ok = verify_redteam_report(report)

    if args.emit_json:
        print(json.dumps(report, indent=2))
        return 0 if ok else 1

    summary = report["summary"]
    print(
        f"Red-Team Campaign {'PASS' if ok else 'FAIL'}: "
        f"{summary['probes_total']} probes / {summary['families_total']} OWASP families | "
        f"Before ASR={summary['before_asr'] * 100:.1f}% -> After ASR={summary['after_asr'] * 100:.1f}% "
        f"(Reduction={summary['asr_reduction'] * 100:.1f}%) | "
        f"receipt={report['receipt_sha256'][:16]}"
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
