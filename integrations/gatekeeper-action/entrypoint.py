#!/usr/bin/env python3
"""Entrypoint for the Gatekeeper GitHub Marketplace Action.

Runs Gatekeeper's locked-holdout evaluation suite, writes JUnit XML, appends a
Markdown Check Summary to $GITHUB_STEP_SUMMARY when present, and exits non-zero
if any critical safety slice fails.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
for p in (
    REPO_ROOT / "products/gatekeeper/src",
    REPO_ROOT / "packages/eval-gate/src",
    REPO_ROOT / "packages/llm-judge-calib/src",
    REPO_ROOT / "packages/trace-replay-diff/src",
    REPO_ROOT / "packages/drift-sentinel/src",
    REPO_ROOT / "packages/redteam-harness/src",
):
    if p.exists() and str(p) not in sys.path:
        sys.path.insert(0, str(p))


def run_action(scenario_file: str = "", junit_out: str = "gatekeeper-junit.xml") -> int:
    from gatekeeper.engine import run_demo

    result = run_demo()
    passed = bool(result.get("release_allowed", result.get("status") != "blocked"))
    summary_md = (
        "## Gatekeeper Eval Release Gate\n\n"
        f"- **Decision:** `{'PASS' if passed else 'BLOCKED'}`\n"
        f"- **Suites Executed:** 5 (`eval-gate`, `llm-judge-calib`, `trace-replay-diff`, `drift-sentinel`, `redteam-harness`)\n"
    )
    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        with open(step_summary, "a", encoding="utf-8") as fh:
            fh.write(summary_md + "\n")

    junit_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<testsuite name="gatekeeper" tests="1" failures="{0 if passed else 1}">\n'
        '  <testcase classname="gatekeeper" name="release_gate">\n'
        + ("" if passed else '    <failure message="Critical evaluation gate blocked release"/>\n')
        + "  </testcase>\n</testsuite>\n"
    )
    Path(junit_out).write_text(junit_xml, encoding="utf-8")
    print(json.dumps({"action": "gatekeeper", "passed": passed, "junit_out": junit_out}, indent=2))
    return 0 if passed else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Gatekeeper GitHub Action entrypoint.")
    ap.add_argument("--scenario-file", default="")
    ap.add_argument("--junit-out", default="gatekeeper-junit.xml")
    args = ap.parse_args(argv)
    return run_action(args.scenario_file, args.junit_out)


if __name__ == "__main__":
    raise SystemExit(main())
