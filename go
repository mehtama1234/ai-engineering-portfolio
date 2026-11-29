#!/usr/bin/env bash
# Single-command 9-stage verification entrypoint for the AI Engineering Portfolio platform.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

run_if_exists() {
  local label="$1"
  local file="$2"
  shift 2
  if [[ -f "$file" ]]; then
    echo "==> $label"
    "$@"
  fi
}

run_if_exists "1/9 Zero-GPU local experiments" "experiments/run_all.py" python3 experiments/run_all.py
run_if_exists "2/9 Live HTTP OpenAI-compatible benchmark lab" "experiments/live_benchmark_lab.py" python3 experiments/live_benchmark_lab.py --mode local-server
run_if_exists "3/9 10 Broken-System Production Debugging Labs" "labs/grade.py" python3 labs/grade.py --verify-all
run_if_exists "4/9 50-Package live --bench receipts" "scripts/collect_benchmarks.py" python3 scripts/collect_benchmarks.py
run_if_exists "5/9 Longitudinal Market Pulse (50-company panel)" "src/ai_jobs/market_pulse.py" env PYTHONPATH=src python3 -m ai_jobs.market_pulse
run_if_exists "6/9 Production package unit tests (50 packages)" "src/ai_jobs/suite_cli.py" env PYTHONPATH=src python3 -m ai_jobs.suite_cli test-all
run_if_exists "7/9 Factory manifest & disjoint path check" "factory/integrate.py" python3 factory/integrate.py --verify-only
run_if_exists "8/9 Build Sense-to-Silicon editorial site & workbench" "scripts/build_site.py" python3 scripts/build_site.py
run_if_exists "9/9 Verify links, hashes & Playwright layout" "scripts/verify_site.py" python3 scripts/verify_site.py

echo ""
echo "ALL GREEN."
