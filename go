#!/usr/bin/env bash
# Single-command 41-stage verification entrypoint for the AI Engineering Portfolio platform.
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

PYSEP=":"
case "${OSTYPE:-}" in
  msys*|cygwin*|win32*) PYSEP=";" ;;
esac
PY_BOTH=".${PYSEP}src"

run_if_exists() {
  local label="$1"
  local file="$2"
  shift 2
  if [[ -f "$file" ]]; then
    echo "==> $label"
    "$@"
  fi
}

run_if_exists "1/41 Zero-GPU local experiments" "experiments/run_all.py" python3 experiments/run_all.py
run_if_exists "2/41 Live HTTP OpenAI-compatible benchmark lab" "experiments/live_benchmark_lab.py" python3 experiments/live_benchmark_lab.py --mode local-server
run_if_exists "3/41 Hiring-Grounded Production Failure Leaderboard" "experiments/failure_leaderboard.py" python3 experiments/failure_leaderboard.py
run_if_exists "4/41 Control Plane 10-Scenario Chaos Game-Day" "control_plane/chaos.py" python3 control_plane/chaos.py
run_if_exists "5/41 Empirical Multi-Provider Benchmark & Receipt Verification" "experiments/empirical_bench.py" bash -c "python3 experiments/empirical_bench.py && python3 experiments/empirical_bench.py --verify-receipt experiments/runs/local_control_plane_receipt.json"
run_if_exists "6/41 P1 Incident War-Room (8 SEV-1/SEV-2 Drills)" "src/ai_jobs/war_room.py" env PYTHONPATH=src python3 -m ai_jobs.war_room --verify-all
run_if_exists "7/41 10 Broken-System Production Debugging Labs" "labs/grade.py" python3 labs/grade.py --verify-all
run_if_exists "8/41 50-Package live --bench receipts" "scripts/collect_benchmarks.py" python3 scripts/collect_benchmarks.py
run_if_exists "9/41 Build Pyodide/WASM pure-Python bundle" "scripts/build_wasm_bundle.py" python3 scripts/build_wasm_bundle.py
run_if_exists "10/41 Mint & verify Fork-and-Prove Skill Passport" "scripts/mint_passport.py" python3 scripts/mint_passport.py
run_if_exists "11/41 Longitudinal Market Pulse (50-company panel)" "src/ai_jobs/market_pulse.py" env PYTHONPATH=src python3 -m ai_jobs.market_pulse
run_if_exists "12/41 Production package unit tests (50 packages)" "src/ai_jobs/suite_cli.py" env PYTHONPATH=src python3 -m ai_jobs.suite_cli test-all
run_if_exists "13/41 Factory manifest & disjoint path check" "factory/integrate.py" python3 factory/integrate.py --verify-only
run_if_exists "14/41 Track 1: Autonomous Market Flywheel & Career OS" "src/ai_jobs/career_os.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.ats_ingestor --mode dry-run && env PYTHONPATH=src python3 -m ai_jobs.career_os --title 'AI Infrastructure Engineer' --jd 'vLLM inference serving, RAG citations, MCP guardrails, eval gates'"
run_if_exists "15/41 Track 2: Multi-Tenant SupportCopilot E2E" "demo_app/support_copilot/__main__.py" python3 -m demo_app.support_copilot --self-check
run_if_exists "16/41 Track 3: Interactive Python Lab Runner Sandbox" "src/ai_jobs/lab_runner.py" env PYTHONPATH=src python3 -m ai_jobs.lab_runner --verify-all
run_if_exists "17/41 Track 1: Head-to-Head Model & Defense Arena" "experiments/arena_runner.py" bash -c "PYTHONPATH='$PY_BOTH' python3 experiments/arena_runner.py && PYTHONPATH='$PY_BOTH' python3 experiments/arena_runner.py --verify-receipt experiments/results/arena_report.json"
run_if_exists "18/41 Track 2: Staff AI System Design Simulator" "src/ai_jobs/design_studio.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.design_studio --verify-all && env PYTHONPATH=src python3 -m ai_jobs.design_studio --verify-receipt experiments/results/design_studio_receipt.json"
run_if_exists "19/41 Track 3: Unified ai-portfolio CLI & Compliance Pack" "src/ai_jobs/cli.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.cli doctor && env PYTHONPATH=src python3 -m ai_jobs.cli export-audit && env PYTHONPATH=src python3 -m ai_jobs.cli export-audit --verify reports/COMPLIANCE_PACK.json"
run_if_exists "20/41 Track 1: Adversarial Red-Team & Attack-Mutation Lab" "experiments/redteam_campaign.py" bash -c "PYTHONPATH='$PY_BOTH' python3 experiments/redteam_campaign.py && PYTHONPATH='$PY_BOTH' python3 experiments/redteam_campaign.py --verify-receipt experiments/results/redteam_report.json"
run_if_exists "21/41 Track 2: Multi-Agent DAG Time-Machine & Fork-Replay Studio" "src/ai_jobs/agent_debugger.py" bash -c "env PYTHONPATH='$PY_BOTH' python3 -m ai_jobs.agent_debugger --verify-all && env PYTHONPATH='$PY_BOTH' python3 -m ai_jobs.agent_debugger --verify-receipt experiments/results/agent_debugger_receipt.json"
run_if_exists "22/41 Track 3: Role-Tailored Hiring Briefings & Executive Proof-Pack" "src/ai_jobs/briefings.py" bash -c "env PYTHONPATH='$PY_BOTH' python3 -m ai_jobs.briefings --export && env PYTHONPATH='$PY_BOTH' python3 -m ai_jobs.briefings --verify-receipt reports/hiring_proof_pack.json"
run_if_exists "23/41 Track 1: GPU Roofline & Diurnal Autoscaling Simulator" "src/ai_jobs/roofline_sim.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.roofline_sim --verify-all && env PYTHONPATH=src python3 -m ai_jobs.roofline_sim --verify-receipt experiments/results/roofline_receipt.json"
run_if_exists "24/41 Track 2: Release Regression Ledger & Canary Rollout Lab" "src/ai_jobs/rollout_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.rollout_lab --verify-all && env PYTHONPATH=src python3 -m ai_jobs.rollout_lab --verify-receipt experiments/results/rollout_ledger.json"
run_if_exists "25/41 Track 1: Post-Training, LoRA/QLoRA & DPO/GRPO Alignment Lab" "src/ai_jobs/posttrain_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.posttrain_lab --verify-all && env PYTHONPATH=src python3 -m ai_jobs.posttrain_lab --verify-receipt experiments/results/posttrain_receipt.json"
run_if_exists "26/41 Track 2: Hybrid RAG Retrieval, Chunking & Reranker Diagnostics Lab" "src/ai_jobs/rag_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.rag_lab --verify-all && env PYTHONPATH=src python3 -m ai_jobs.rag_lab --verify-receipt experiments/results/rag_lab_receipt.json"
run_if_exists "27/41 Track 3: Real-Time Voice & Multimodal Turn-Taking Latency Lab" "src/ai_jobs/voice_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.voice_lab --verify-all && env PYTHONPATH=src python3 -m ai_jobs.voice_lab --verify-receipt experiments/results/voice_lab_receipt.json"
run_if_exists "28/41 Track 1: 3D Distributed Training & Cluster Goodput Simulator" "src/ai_jobs/cluster_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.cluster_lab --verify-all && env PYTHONPATH=src python3 -m ai_jobs.cluster_lab --verify-receipt experiments/results/cluster_lab_receipt.json"
run_if_exists "29/41 Track 2: Long-Horizon Agent Memory & Context-Compaction Lab" "src/ai_jobs/memory_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.memory_lab --verify-all && env PYTHONPATH=src python3 -m ai_jobs.memory_lab --verify-receipt experiments/results/memory_lab_receipt.json"
run_if_exists "30/41 Track 3: Enterprise AI FinOps, API-vs-GPU Break-Even & Carbon Ledger" "src/ai_jobs/finops_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.finops_lab --verify-all && env PYTHONPATH=src python3 -m ai_jobs.finops_lab --verify-receipt experiments/results/finops_receipt.json"
run_if_exists "31/41 Track 1: Live Telemetry Command Center (18-Receipt Merkle Snapshot)" "src/ai_jobs/command_center.py" bash -c "env PYTHONPATH='$PY_BOTH' python3 -m ai_jobs.command_center && env PYTHONPATH='$PY_BOTH' python3 -m ai_jobs.command_center --verify experiments/results/command_center_snapshot.json"
run_if_exists "32/41 Track 2: Staff AI Engineering Practical Capstone Exam (12 Challenges)" "src/ai_jobs/certification_exam.py" bash -c "env PYTHONPATH='$PY_BOTH' python3 -m ai_jobs.certification_exam --verify-all && env PYTHONPATH='$PY_BOTH' python3 -m ai_jobs.certification_exam --verify-receipt experiments/results/certification_receipt.json"
run_if_exists "33/41 Track 3: OpenAPI 3.1 Spec & Embeddable Profile Cards" "src/ai_jobs/openapi_gen.py" env PYTHONPATH="$PY_BOTH" python3 -m ai_jobs.openapi_gen --verify
run_if_exists "34/41 Track 3: Site-Wide Search Index & Verification" "src/ai_jobs/search_index.py" bash -c "env PYTHONPATH='$PY_BOTH' python3 -m ai_jobs.search_index && env PYTHONPATH='$PY_BOTH' python3 -m ai_jobs.search_index --verify site/assets/search-index.json"
run_if_exists "35/41 Release Wheel Builder & Isolated-Import Verification" "scripts/build_release_wheels.py" bash -c "python3 scripts/build_release_wheels.py && python3 scripts/build_release_wheels.py --verify-only"
run_if_exists "36/41 Studio data bundle export & verify" "scripts/export_studio_data.py" bash -c "python3 scripts/export_studio_data.py && python3 scripts/export_studio_data.py --verify"
run_if_exists "37/41 Build Sense-to-Silicon editorial site & hub" "scripts/build_site.py" python3 scripts/build_site.py
run_if_exists "38/41 Verify links, hashes & Playwright layout" "scripts/verify_site.py" python3 scripts/verify_site.py
run_if_exists "39/41 Signal Desk v0.4 Studio & Playwright multi-view audit" "scripts/verify_studio.py" python3 scripts/verify_studio.py
run_if_exists "40/41 Verify Flagship Visual Snapshots & Manifest" "scripts/visual_snapshots.py" python3 scripts/visual_snapshots.py --verify-only
run_if_exists "41/41 Full pytest suite (unit, products, control-plane, war-room, E2E)" "pyproject.toml" pytest -q

echo ""
echo "ALL GREEN."
