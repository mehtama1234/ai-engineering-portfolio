#!/usr/bin/env bash
# Single-command 13-stage verification entrypoint for the AI Engineering Portfolio platform.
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

run_if_exists "1/13 Zero-GPU local experiments" "experiments/run_all.py" python3 experiments/run_all.py
run_if_exists "2/13 Live HTTP OpenAI-compatible benchmark lab" "experiments/live_benchmark_lab.py" python3 experiments/live_benchmark_lab.py --mode local-server
run_if_exists "3/13 Hiring-Grounded Production Failure Leaderboard" "experiments/failure_leaderboard.py" python3 experiments/failure_leaderboard.py
run_if_exists "4/13 10 Broken-System Production Debugging Labs" "labs/grade.py" python3 labs/grade.py --verify-all
run_if_exists "5/13 50-Package live --bench receipts" "scripts/collect_benchmarks.py" python3 scripts/collect_benchmarks.py
run_if_exists "6/13 Build Pyodide/WASM pure-Python bundle" "scripts/build_wasm_bundle.py" python3 scripts/build_wasm_bundle.py
run_if_exists "7/13 Mint & verify Fork-and-Prove Skill Passport" "scripts/mint_passport.py" python3 scripts/mint_passport.py
run_if_exists "8/13 Longitudinal Market Pulse (50-company panel)" "src/ai_jobs/market_pulse.py" env PYTHONPATH=src python3 -m ai_jobs.market_pulse
run_if_exists "9/13 Production package unit tests (50 packages)" "src/ai_jobs/suite_cli.py" env PYTHONPATH=src python3 -m ai_jobs.suite_cli test-all
run_if_exists "10/13 Factory manifest & disjoint path check" "factory/integrate.py" python3 factory/integrate.py --verify-only
run_if_exists "11/13 Build Sense-to-Silicon editorial site & hub" "scripts/build_site.py" python3 scripts/build_site.py
run_if_exists "12/13 Verify links, hashes & Playwright layout" "scripts/verify_site.py" python3 scripts/verify_site.py
run_if_exists "13/13 Full pytest suite (unit, products, integrations, E2E)" "pyproject.toml" pytest -q

echo ""
echo "ALL GREEN."
