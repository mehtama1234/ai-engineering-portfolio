#!/usr/bin/env bash
# Single-command 55-stage verification entrypoint for the AI Engineering Portfolio platform.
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

run_if_exists "1/55 Zero-GPU local experiments" "experiments/run_all.py" python3 experiments/run_all.py
run_if_exists "2/55 Live HTTP OpenAI-compatible benchmark lab" "experiments/live_benchmark_lab.py" python3 experiments/live_benchmark_lab.py --mode local-server
run_if_exists "3/55 Hiring-Grounded Production Failure Leaderboard" "experiments/failure_leaderboard.py" python3 experiments/failure_leaderboard.py
run_if_exists "4/55 Control Plane 10-Scenario Chaos Game-Day" "control_plane/chaos.py" python3 control_plane/chaos.py
run_if_exists "5/55 Empirical Multi-Provider Benchmark & Receipt Verification" "experiments/empirical_bench.py" bash -c "python3 experiments/empirical_bench.py && python3 experiments/empirical_bench.py --verify-receipt experiments/runs/local_control_plane_receipt.json"
run_if_exists "6/55 P1 Incident War-Room (8 SEV-1/SEV-2 Drills)" "src/ai_jobs/war_room.py" env PYTHONPATH=src python3 -m ai_jobs.war_room --verify-all
run_if_exists "7/55 10 Broken-System Production Debugging Labs" "labs/grade.py" python3 labs/grade.py --verify-all
run_if_exists "8/55 50-Package live --bench receipts" "scripts/collect_benchmarks.py" python3 scripts/collect_benchmarks.py
run_if_exists "9/55 Build Pyodide/WASM pure-Python bundle" "scripts/build_wasm_bundle.py" python3 scripts/build_wasm_bundle.py
run_if_exists "10/55 Mint & verify Fork-and-Prove Skill Passport" "scripts/mint_passport.py" python3 scripts/mint_passport.py
run_if_exists "11/55 Longitudinal Market Pulse (50-company panel)" "src/ai_jobs/market_pulse.py" env PYTHONPATH=src python3 -m ai_jobs.market_pulse
run_if_exists "12/55 Production package unit tests (50 packages)" "src/ai_jobs/suite_cli.py" env PYTHONPATH=src python3 -m ai_jobs.suite_cli test-all
run_if_exists "13/55 Factory manifest & disjoint path check" "factory/integrate.py" python3 factory/integrate.py --verify-only
run_if_exists "14/55 Track 1: Autonomous Market Flywheel & Career OS" "src/ai_jobs/career_os.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.ats_ingestor --mode dry-run && env PYTHONPATH=src python3 -m ai_jobs.career_os --title 'AI Infrastructure Engineer' --jd 'vLLM inference serving, RAG citations, MCP guardrails, eval gates'"
run_if_exists "15/55 Track 2: Multi-Tenant SupportCopilot E2E" "demo_app/support_copilot/__main__.py" python3 -m demo_app.support_copilot --self-check
run_if_exists "16/55 Track 3: Interactive Python Lab Runner Sandbox" "src/ai_jobs/lab_runner.py" env PYTHONPATH=src python3 -m ai_jobs.lab_runner --verify-all
run_if_exists "17/55 Track 1: Head-to-Head Model & Defense Arena" "experiments/arena_runner.py" bash -c "PYTHONPATH='$PY_BOTH' python3 experiments/arena_runner.py && PYTHONPATH='$PY_BOTH' python3 experiments/arena_runner.py --verify-receipt experiments/results/arena_report.json"
run_if_exists "18/55 Track 2: Staff AI System Design Simulator" "src/ai_jobs/design_studio.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.design_studio --verify-all && env PYTHONPATH=src python3 -m ai_jobs.design_studio --verify-receipt experiments/results/design_studio_receipt.json"
run_if_exists "19/55 Track 3: Unified ai-portfolio CLI & Compliance Pack" "src/ai_jobs/cli.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.cli doctor && env PYTHONPATH=src python3 -m ai_jobs.cli export-audit && env PYTHONPATH=src python3 -m ai_jobs.cli export-audit --verify reports/COMPLIANCE_PACK.json"
run_if_exists "20/55 Track 1: Adversarial Red-Team & Attack-Mutation Lab" "experiments/redteam_campaign.py" bash -c "PYTHONPATH='$PY_BOTH' python3 experiments/redteam_campaign.py && PYTHONPATH='$PY_BOTH' python3 experiments/redteam_campaign.py --verify-receipt experiments/results/redteam_report.json"
run_if_exists "21/55 Track 2: Multi-Agent DAG Time-Machine & Fork-Replay Studio" "src/ai_jobs/agent_debugger.py" bash -c "env PYTHONPATH='$PY_BOTH' python3 -m ai_jobs.agent_debugger --verify-all && env PYTHONPATH='$PY_BOTH' python3 -m ai_jobs.agent_debugger --verify-receipt experiments/results/agent_debugger_receipt.json"
run_if_exists "22/55 Track 3: Role-Tailored Hiring Briefings & Executive Proof-Pack" "src/ai_jobs/briefings.py" bash -c "env PYTHONPATH='$PY_BOTH' python3 -m ai_jobs.briefings --export && env PYTHONPATH='$PY_BOTH' python3 -m ai_jobs.briefings --verify-receipt reports/hiring_proof_pack.json"
run_if_exists "23/55 Track 1: GPU Roofline & Diurnal Autoscaling Simulator" "src/ai_jobs/roofline_sim.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.roofline_sim --verify-all && env PYTHONPATH=src python3 -m ai_jobs.roofline_sim --verify-receipt experiments/results/roofline_receipt.json"
run_if_exists "24/55 Track 2: Release Regression Ledger & Canary Rollout Lab" "src/ai_jobs/rollout_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.rollout_lab --verify-all && env PYTHONPATH=src python3 -m ai_jobs.rollout_lab --verify-receipt experiments/results/rollout_ledger.json"
run_if_exists "25/55 Track 1: Post-Training, LoRA/QLoRA & DPO/GRPO Alignment Lab" "src/ai_jobs/posttrain_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.posttrain_lab --verify-all && env PYTHONPATH=src python3 -m ai_jobs.posttrain_lab --verify-receipt experiments/results/posttrain_receipt.json"
run_if_exists "26/55 Track 2: Hybrid RAG Retrieval, Chunking & Reranker Diagnostics Lab" "src/ai_jobs/rag_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.rag_lab --verify-all && env PYTHONPATH=src python3 -m ai_jobs.rag_lab --verify-receipt experiments/results/rag_lab_receipt.json"
run_if_exists "27/55 Track 3: Real-Time Voice & Multimodal Turn-Taking Latency Lab" "src/ai_jobs/voice_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.voice_lab --verify-all && env PYTHONPATH=src python3 -m ai_jobs.voice_lab --verify-receipt experiments/results/voice_lab_receipt.json"
run_if_exists "28/55 Track 1: 3D Distributed Training & Cluster Goodput Simulator" "src/ai_jobs/cluster_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.cluster_lab --verify-all && env PYTHONPATH=src python3 -m ai_jobs.cluster_lab --verify-receipt experiments/results/cluster_lab_receipt.json"
run_if_exists "29/55 Track 2: Long-Horizon Agent Memory & Context-Compaction Lab" "src/ai_jobs/memory_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.memory_lab --verify-all && env PYTHONPATH=src python3 -m ai_jobs.memory_lab --verify-receipt experiments/results/memory_lab_receipt.json"
run_if_exists "30/55 Track 3: Enterprise AI FinOps, API-vs-GPU Break-Even & Carbon Ledger" "src/ai_jobs/finops_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.finops_lab --verify-all && env PYTHONPATH=src python3 -m ai_jobs.finops_lab --verify-receipt experiments/results/finops_receipt.json"
run_if_exists "31/55 Track 1: Synthetic Data, Deduplication & Distillation Collapse Lab" "src/ai_jobs/data_curation_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.data_curation_lab --verify-all && env PYTHONPATH=src python3 -m ai_jobs.data_curation_lab --verify-receipt experiments/results/data_curation_receipt.json"
run_if_exists "32/55 Track 2: On-Device Quantization & Edge NPU Deployment Lab" "src/ai_jobs/edge_quant_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.edge_quant_lab --verify-all && env PYTHONPATH=src python3 -m ai_jobs.edge_quant_lab --verify-receipt experiments/results/edge_quant_receipt.json"
run_if_exists "33/55 Track 3: Vector DB & ANN Index Internals Lab" "src/ai_jobs/ann_index_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.ann_index_lab --verify-all && env PYTHONPATH=src python3 -m ai_jobs.ann_index_lab --verify-receipt experiments/results/ann_index_receipt.json"
run_if_exists "34/55 Track 1: Speculative Decoding, KV-Cache Compression & Constrained Grammar Lab" "src/ai_jobs/specdecode_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.specdecode_lab --write && env PYTHONPATH=src python3 -m ai_jobs.specdecode_lab --verify"
run_if_exists "35/55 Track 2: Multi-Region Active-Active AI Routing, Prefix-Cache Affinity & Fairness Lab" "src/ai_jobs/multiregion_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.multiregion_lab --write && env PYTHONPATH=src python3 -m ai_jobs.multiregion_lab --verify"
run_if_exists "36/55 Track 3: Agentic Tool-Use Pass^k Reliability, Schema Fuzzing & Verifiable-Reward Lab" "src/ai_jobs/toolbench_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.toolbench_lab --write && env PYTHONPATH=src python3 -m ai_jobs.toolbench_lab --verify"
run_if_exists "37/55 Track 1: GPU Kernel Fusion, FlashAttention-3 & PagedAttention Memory-Layout Lab" "src/ai_jobs/kernel_fusion_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.kernel_fusion_lab --write && env PYTHONPATH=src python3 -m ai_jobs.kernel_fusion_lab --verify"
run_if_exists "38/55 Track 2: AI Safety Guardrails, Constitutional Classifiers & Privacy Budget Lab" "src/ai_jobs/privacy_guardrails_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.privacy_guardrails_lab --write && env PYTHONPATH=src python3 -m ai_jobs.privacy_guardrails_lab --verify"
run_if_exists "39/55 Track 3: Continuous Eval Flywheel, LLM-as-Judge Calibration & Shadow A/B Lab" "src/ai_jobs/eval_flywheel_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.eval_flywheel_lab --write && env PYTHONPATH=src python3 -m ai_jobs.eval_flywheel_lab --verify"
run_if_exists "40/55 Track 1: Mixture-of-Experts (MoE) Routing, All-to-All Dispatch & Load-Balancing Lab" "src/ai_jobs/moe_routing_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.moe_routing_lab --write && env PYTHONPATH=src python3 -m ai_jobs.moe_routing_lab --verify"
run_if_exists "41/55 Track 2: Test-Time Compute Scaling, Verification Trees & Reasoning Budget Lab" "src/ai_jobs/testtime_scaling_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.testtime_scaling_lab --write && env PYTHONPATH=src python3 -m ai_jobs.testtime_scaling_lab --verify"
run_if_exists "42/55 Track 3: Multimodal Vision-Language Tokenization & Video-Stream Serving Lab" "src/ai_jobs/multimodal_vlm_lab.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.multimodal_vlm_lab --write && env PYTHONPATH=src python3 -m ai_jobs.multimodal_vlm_lab --verify"
run_if_exists "43/55 Track 2: Adaptive 4-Round Staff Interview Loop Simulator" "src/ai_jobs/interview_sim.py" bash -c "env PYTHONPATH=src python3 -m ai_jobs.interview_sim --verify-all && env PYTHONPATH=src python3 -m ai_jobs.interview_sim --verify-receipt experiments/results/interview_sim_receipt.json"
run_if_exists "44/55 Track 1: Live Telemetry Command Center (31-Receipt Merkle Snapshot)" "src/ai_jobs/command_center.py" bash -c "env PYTHONPATH='$PY_BOTH' python3 -m ai_jobs.command_center && env PYTHONPATH='$PY_BOTH' python3 -m ai_jobs.command_center --verify experiments/results/command_center_snapshot.json"
run_if_exists "45/55 Track 2: Staff AI Engineering Practical Capstone Exam (12 Challenges)" "src/ai_jobs/certification_exam.py" bash -c "env PYTHONPATH='$PY_BOTH' python3 -m ai_jobs.certification_exam --verify-all && env PYTHONPATH='$PY_BOTH' python3 -m ai_jobs.certification_exam --verify-receipt experiments/results/certification_receipt.json"
run_if_exists "46/55 Track 3: OpenAPI 3.1 Spec & Embeddable Profile Cards" "src/ai_jobs/openapi_gen.py" env PYTHONPATH="$PY_BOTH" python3 -m ai_jobs.openapi_gen --verify
run_if_exists "47/55 Track 3: Site-Wide Search Index & Verification" "src/ai_jobs/search_index.py" bash -c "env PYTHONPATH='$PY_BOTH' python3 -m ai_jobs.search_index && env PYTHONPATH='$PY_BOTH' python3 -m ai_jobs.search_index --verify site/assets/search-index.json"
run_if_exists "48/55 Release Wheel Builder & Isolated-Import Verification" "scripts/build_release_wheels.py" bash -c "python3 scripts/build_release_wheels.py && python3 scripts/build_release_wheels.py --verify-only"
run_if_exists "49/55 Studio data bundle export & verify" "scripts/export_studio_data.py" bash -c "python3 scripts/export_studio_data.py && python3 scripts/export_studio_data.py --verify"
run_if_exists "50/55 Build Sense-to-Silicon editorial site & hub" "scripts/build_site.py" python3 scripts/build_site.py
run_if_exists "51/55 Verify links, hashes & Playwright layout" "scripts/verify_site.py" python3 scripts/verify_site.py
run_if_exists "52/55 Signal Desk v0.5 Studio & Playwright multi-view audit" "scripts/verify_studio.py" python3 scripts/verify_studio.py
run_if_exists "53/55 Verify Flagship Visual Snapshots & Manifest" "scripts/visual_snapshots.py" python3 scripts/visual_snapshots.py --verify-only
run_if_exists "54/55 Verify Showcase Docs Zero-Drift Sync (README & HANDOFF)" "scripts/sync_showcase_docs.py" python3 scripts/sync_showcase_docs.py --verify-only
run_if_exists "55/55 Full pytest suite (unit, products, control-plane, war-room, E2E)" "pyproject.toml" pytest -q

echo ""
echo "ALL GREEN."
