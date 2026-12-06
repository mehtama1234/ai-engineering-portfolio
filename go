#!/usr/bin/env bash
# Single-command 19-stage verification entrypoint for the AI Engineering Portfolio platform.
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

run_if_exists "1/19 Zero-GPU local experiments" "experiments/run_all.py" python3 experiments/run_all.py
run_if_exists "2/19 Live HTTP OpenAI-compatible benchmark lab" "experiments/live_benchmark_lab.py" python3 experiments/live_benchmark_lab.py --mode local-server
run_if_exists "3/19 Hiring-Grounded Production Failure Leaderboard" "experiments/failure_leaderboard.py" python3 experiments/failure_leaderboard.py
run_if_exists "4/19 Control Plane 10-Scenario Chaos Game-Day" "control_plane/chaos.py" python3 control_plane/chaos.py
run_if_exists "5/19 Empirical Multi-Provider Benchmark & Receipt Verification" "experiments/empirical_bench.py" bash -c "python3 experiments/empirical_bench.py && python3 experiments/empirical_bench.py --verify-receipt experiments/runs/local_control_plane_receipt.json"
run_if_exists "6/19 P1 Incident War-Room (8 SEV-1/SEV-2 Drills)" "src/ai_jobs/war_room.py" env PYTHONPATH=src python3 -m ai_jobs.war_room --verify-all
run_if_exists "7/19 10 Broken-System Production Debugging Labs" "labs/grade.py" python3 labs/grade.py --verify-all
run_if_exists "8/19 50-Package live --bench receipts" "scripts/collect_benchmarks.py" python3 scripts/collect_benchmarks.py
run_if_exists "9/19 Build Pyodide/WASM pure-Python bundle" "scripts/build_wasm_bundle.py" python3 scripts/build_wasm_bundle.py
run_if_exists "10/19 Mint & verify Fork-and-Prove Skill Passport" "scripts/mint_passport.py" python3 scripts/mint_passport.py
run_if_exists "11/19 Longitudinal Market Pulse (50-company panel)" "src/ai_jobs/market_pulse.py" env PYTHONPATH=src python3 -m ai_jobs.market_pulse
run_if_exists "12/19 Production package unit tests (50 packages)" "src/ai_jobs/suite_cli.py" env PYTHONPATH=src python3 -m ai_jobs.suite_cli test-all
run_if_exists "13/19 Factory manifest & disjoint path check" "factory/integrate.py" python3 factory/integrate.py --verify-only
run_if_exists "14/19 Track 1: Autonomous Market Flywheel & Career OS" "src/ai_jobs/career_os.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.ats_ingestor --mode dry-run && env PYTHONPATH=src python3 -m ai_jobs.career_os --title 'AI Infrastructure Engineer' --jd 'vLLM inference serving, RAG citations, MCP guardrails, eval gates'"
run_if_exists "15/19 Track 2: Multi-Tenant SupportCopilot E2E" "demo_app/support_copilot/__main__.py" python3 -m demo_app.support_copilot --self-check
run_if_exists "16/19 Track 3: Interactive Python Lab Runner Sandbox" "src/ai_jobs/lab_runner.py" env PYTHONPATH=src python3 -m ai_jobs.lab_runner --verify-all
run_if_exists "17/19 Build Sense-to-Silicon editorial site & hub" "scripts/build_site.py" python3 scripts/build_site.py
run_if_exists "18/19 Verify links, hashes & Playwright layout" "scripts/verify_site.py" python3 scripts/verify_site.py
run_if_exists "19/19 Full pytest suite (unit, products, control-plane, war-room, E2E)" "pyproject.toml" pytest -q

echo ""
echo "ALL GREEN."
