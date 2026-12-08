#!/usr/bin/env python3
"""Collect live --bench receipts across all 50 standalone Python packages.

Writes `experiments/results/package_benchmarks.json` so `scripts/build_site.py`
can embed real measured benchmark metrics on every card in `site/packages.html`.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = REPO_ROOT / "factory/manifest.json"
OUT_PATH = REPO_ROOT / "experiments/results/package_benchmarks.json"


def _extract_headline_metric(payload: Any) -> str:
    if isinstance(payload, dict):
        for key in (
            "throughput_ops_per_sec",
            "ops_per_sec",
            "records_per_sec",
            "elapsed_ms",
            "total_ms",
            "duration_ms",
            "cases",
            "count",
            "items",
            "n_items",
            "trials",
            "scenarios",
        ):
            if key in payload and isinstance(payload[key], (int, float, str)):
                return f"{key}={payload[key]}"
        for k, v in payload.items():
            if isinstance(v, (int, float)):
                return f"{k}={v}"
    return "bench_ok"


def run_package_bench(slug: str, module: str, timeout: float = 30.0) -> dict[str, Any]:
    src_dir = REPO_ROOT / "packages" / slug / "src"
    env = dict(os.environ)
    env["PYTHONPATH"] = f"{src_dir}{os.pathsep}{env['PYTHONPATH']}" if env.get("PYTHONPATH") else str(src_dir)
    t0 = time.perf_counter()
    res = subprocess.run(
        [sys.executable, "-m", f"{module}.cli", "--bench"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    parsed: Any = None
    if res.stdout.strip():
        try:
            parsed = json.loads(res.stdout)
        except json.JSONDecodeError:
            parsed = {"raw_stdout": res.stdout.strip()[:200]}
    return {
        "slug": slug,
        "module": module,
        "passed": res.returncode == 0,
        "elapsed_ms": elapsed_ms,
        "headline": _extract_headline_metric(parsed),
        "output": parsed if isinstance(parsed, dict) else {},
    }


def collect_all() -> dict[str, Any]:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    pkgs = [p for p in manifest.get("projects", []) if p.get("track") == "package"]
    by_slug: dict[str, dict[str, Any]] = {}
    passed = 0
    for p in pkgs:
        rec = run_package_bench(p["slug"], p["module"])
        by_slug[p["slug"]] = rec
        if rec["passed"]:
            passed += 1

    summary = {
        "contract": "ai-jobs.package-benchmarks.v1",
        "collected_at": datetime.now(timezone.utc).isoformat(),
        "total_packages": len(pkgs),
        "passed_packages": passed,
        "by_slug": by_slug,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Package Benchmarks PASS: {passed}/{len(pkgs)} packages benchmarked -> {OUT_PATH.relative_to(REPO_ROOT)}")
    return summary


if __name__ == "__main__":
    data = collect_all()
    if data["passed_packages"] != data["total_packages"]:
        raise SystemExit(1)
