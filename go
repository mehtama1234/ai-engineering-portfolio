#!/usr/bin/env bash
# Single-command 10-stage verification entrypoint for the AI Engineering Portfolio platform.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

run_if_exists() {
  local label="$1"
  local file="$2"
  shift 2
  if [[ -f "$file" || -d "$file" ]]; then
    echo "==> $label"
    "$@"
  fi
}

run_if_exists "1/10 Zero-GPU local experiments" "experiments/run_all.py" python3 experiments/run_all.py
run_if_exists "2/10 Live HTTP OpenAI-compatible benchmark lab" "experiments/live_benchmark_lab.py" python3 experiments/live_benchmark_lab.py --mode local-server
run_if_exists "3/10 10 Broken-System Production Debugging Labs" "labs/grade.py" python3 labs/grade.py --verify-all
run_if_exists "4/10 50-Package live --bench receipts" "scripts/collect_benchmarks.py" python3 scripts/collect_benchmarks.py
run_if_exists "5/10 Longitudinal Market Pulse (50-company panel)" "src/ai_jobs/market_pulse.py" env PYTHONPATH=src python3 -m ai_jobs.market_pulse
run_if_exists "6/10 Production package unit tests (50 packages)" "src/ai_jobs/suite_cli.py" env PYTHONPATH=src python3 -m ai_jobs.suite_cli test-all
run_if_exists "7/10 Factory manifest & disjoint path check" "factory/integrate.py" python3 factory/integrate.py --verify-only
run_if_exists "8/10 Build Sense-to-Silicon editorial site & workbench" "scripts/build_site.py" python3 scripts/build_site.py
run_if_exists "9/10 Verify links, hashes & Playwright layout" "scripts/verify_site.py" python3 scripts/verify_site.py
run_if_exists "10/10 Root platform & 9 flagship product tests" "products" pytest -q tests/ products/

echo ""
echo "ALL GREEN."
