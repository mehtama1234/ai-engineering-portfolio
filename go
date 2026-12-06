#!/usr/bin/env bash
# Single-command 22-stage verification entrypoint for the AI Engineering Portfolio platform.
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

run_if_exists "1/22 Zero-GPU local experiments" "experiments/run_all.py" python3 experiments/run_all.py
run_if_exists "2/22 Live HTTP OpenAI-compatible benchmark lab" "experiments/live_benchmark_lab.py" python3 experiments/live_benchmark_lab.py --mode local-server
run_if_exists "3/22 Hiring-Grounded Production Failure Leaderboard" "experiments/failure_leaderboard.py" python3 experiments/failure_leaderboard.py
run_if_exists "4/22 Control Plane 10-Scenario Chaos Game-Day" "control_plane/chaos.py" python3 control_plane/chaos.py
run_if_exists "5/22 Empirical Multi-Provider Benchmark & Receipt Verification" "experiments/empirical_bench.py" bash -c "python3 experiments/empirical_bench.py && python3 experiments/empirical_bench.py --verify-receipt experiments/runs/local_control_plane_receipt.json"
run_if_exists "6/22 P1 Incident War-Room (8 SEV-1/SEV-2 Drills)" "src/ai_jobs/war_room.py" env PYTHONPATH=src python3 -m ai_jobs.war_room --verify-all
run_if_exists "7/22 10 Broken-System Production Debugging Labs" "labs/grade.py" python3 labs/grade.py --verify-all
run_if_exists "8/22 50-Package live --bench receipts" "scripts/collect_benchmarks.py" python3 scripts/collect_benchmarks.py
run_if_exists "9/22 Build Pyodide/WASM pure-Python bundle" "scripts/build_wasm_bundle.py" python3 scripts/build_wasm_bundle.py
run_if_exists "10/22 Mint & verify Fork-and-Prove Skill Passport" "scripts/mint_passport.py" python3 scripts/mint_passport.py
run_if_exists "11/22 Longitudinal Market Pulse (50-company panel)" "src/ai_jobs/market_pulse.py" env PYTHONPATH=src python3 -m ai_jobs.market_pulse
run_if_exists "12/22 Production package unit tests (50 packages)" "src/ai_jobs/suite_cli.py" env PYTHONPATH=src python3 -m ai_jobs.suite_cli test-all
run_if_exists "13/22 Factory manifest & disjoint path check" "factory/integrate.py" python3 factory/integrate.py --verify-only
run_if_exists "14/22 Track 1: Autonomous Market Flywheel & Career OS" "src/ai_jobs/career_os.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.ats_ingestor --mode dry-run && env PYTHONPATH=src python3 -m ai_jobs.career_os --title 'AI Infrastructure Engineer' --jd 'vLLM inference serving, RAG citations, MCP guardrails, eval gates'"
run_if_exists "15/22 Track 2: Multi-Tenant SupportCopilot E2E" "demo_app/support_copilot/__main__.py" python3 -m demo_app.support_copilot --self-check
run_if_exists "16/22 Track 3: Interactive Python Lab Runner Sandbox" "src/ai_jobs/lab_runner.py" env PYTHONPATH=src python3 -m ai_jobs.lab_runner --verify-all
run_if_exists "17/22 Track 1: Head-to-Head Model & Defense Arena" "experiments/arena_runner.py" bash -c "PYTHONPATH=.:src python3 experiments/arena_runner.py && PYTHONPATH=.:src python3 experiments/arena_runner.py --verify-receipt experiments/results/arena_report.json"
run_if_exists "18/22 Track 2: Staff AI System Design Simulator" "src/ai_jobs/design_studio.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.design_studio --verify-all && env PYTHONPATH=src python3 -m ai_jobs.design_studio --verify-receipt experiments/results/design_studio_receipt.json"
run_if_exists "19/22 Track 3: Unified ai-portfolio CLI & Compliance Pack" "src/ai_jobs/cli.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.cli doctor && env PYTHONPATH=src python3 -m ai_jobs.cli export-audit && env PYTHONPATH=src python3 -m ai_jobs.cli export-audit --verify reports/COMPLIANCE_PACK.json"
run_if_exists "20/22 Build Sense-to-Silicon editorial site & hub" "scripts/build_site.py" python3 scripts/build_site.py
run_if_exists "21/22 Verify links, hashes & Playwright layout" "scripts/verify_site.py" python3 scripts/verify_site.py
run_if_exists "22/22 Full pytest suite (unit, products, control-plane, war-room, E2E)" "pyproject.toml" pytest -q

echo ""
echo "ALL GREEN."
