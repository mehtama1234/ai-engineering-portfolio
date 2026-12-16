"""Combined zero-dependency HTTP server serving site/ static files and live /api/* routes.

Intercepts GET /runtime-mode.json to advertise `live_python_backend` mode so
site/workbench.html, site/interview.html, and site/packages.html automatically
upgrade from static browser mode to live Python execution with zero 404 errors
when hosted statically on GitHub Pages.
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import subprocess
import sys
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from ai_jobs.resume_tailor import tailor_resume
from ai_jobs.workbench_api import (
    CitationCheckRequest,
    JobMatchRequest,
    KvCacheRequest,
    citation_check,
    health,
    kv_cache,
    match_jd,
)
from labs.grade import LABS, grade_lab

SITE_DIR = REPO_ROOT / "site"
MANIFEST_PATH = REPO_ROOT / "factory/manifest.json"
PRODUCTS_DIR = REPO_ROOT / "products"
MAX_POST_BODY_BYTES = 1024 * 1024  # 1 MiB cap for JSON POST payloads

PRODUCT_CATALOG: tuple[dict[str, str], ...] = (
    {
        "name": "gatekeeper",
        "title": "Gatekeeper",
        "subtitle": "CI/CD LLM Eval & Trace Diff Studio",
        "domain": "Eval & Observability",
    },
    {
        "name": "vericite",
        "title": "VeriCite",
        "subtitle": "Multi-Tenant Grounded Knowledge Engine",
        "domain": "Data & Retrieval",
    },
    {
        "name": "agentbox",
        "title": "AgentBox",
        "subtitle": "Bounded Agent Runtime & MCP Firewall",
        "domain": "Agents & Tooling",
    },
    {
        "name": "inferlens",
        "title": "InferLens",
        "subtitle": "Serving Capacity, KV-Cache & Cost Control Plane",
        "domain": "Inference & Serving",
    },
    {
        "name": "trustplane",
        "title": "TrustPlane",
        "subtitle": "Policy-as-Code AI Firewall & Regulated Audit Vault",
        "domain": "Security & Regulated AI",
    },
    {
        "name": "dataforge",
        "title": "DataForge",
        "subtitle": "Post-Training Data Hygiene & Ablation Workbench",
        "domain": "Post-Training & Data",
    },
    {
        "name": "pilotpulse",
        "title": "PilotPulse",
        "subtitle": "AI Workflow ROI & Canary Rollout Studio",
        "domain": "Product & Deployment",
    },
    {
        "name": "edgeguard",
        "title": "EdgeGuard",
        "subtitle": "Sim-to-Real, Roofline & Thermal Safety Suite",
        "domain": "Robotics & Hardware",
    },
    {
        "name": "loopcraft",
        "title": "LoopCraft",
        "subtitle": "Real-Time Voice, Science, Energy & Career Proof Suite",
        "domain": "Domain Frontiers",
    },
)
PRODUCT_ALLOWLIST: frozenset[str] = frozenset(p["name"] for p in PRODUCT_CATALOG)
_PRODUCT_ENGINES: dict[str, Any] = {}


def _load_product_engine(name: str) -> Any:
    if name not in PRODUCT_ALLOWLIST:
        raise KeyError(f"unknown_product:{name}")
    if name not in _PRODUCT_ENGINES:
        src_dir = (PRODUCTS_DIR / name / "src").resolve()
        if str(src_dir) not in sys.path:
            sys.path.insert(0, str(src_dir))
        mod = importlib.import_module(name)
        _PRODUCT_ENGINES[name] = {
            "module": mod,
            "engine": mod.ProductEngine(),
            "wrapped_packages": list(mod.WRAPPED_PACKAGES),
        }
    return _PRODUCT_ENGINES[name]


def list_products_live() -> dict[str, Any]:
    items: list[dict[str, Any]] = []
    total_pkgs = 0
    for meta in PRODUCT_CATALOG:
        name = meta["name"]
        loaded = _load_product_engine(name)
        engine = loaded["engine"]
        wrapped = list(loaded["wrapped_packages"])
        total_pkgs += len(wrapped)
        raw_scenarios = engine.list_scenarios()
        scenarios = []
        for s in raw_scenarios:
            sid = s.get("id") or s.get("scenario_id") or ""
            stitle = s.get("title") or s.get("name") or sid
            scenarios.append(
                {
                    "id": sid,
                    "title": stitle,
                    "description": s.get("description", ""),
                }
            )
        items.append(
            {
                "name": name,
                "title": meta["title"],
                "subtitle": meta["subtitle"],
                "domain": meta["domain"],
                "wrapped_packages": wrapped,
                "package_count": len(wrapped),
                "scenarios": scenarios,
            }
        )
    return {
        "product_count": len(items),
        "total_wrapped_packages": total_pkgs,
        "products": items,
    }


def run_product_live(name: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    loaded = _load_product_engine(name)
    engine = loaded["engine"]
    body = dict(payload) if payload is not None else {}
    scenario_id = body.get("scenario_id")
    if scenario_id is not None and not isinstance(scenario_id, str):
        raise ValueError("scenario_id must be a string")
    return engine.run_workflow(body, scenario_id=scenario_id)


def _package_map() -> dict[str, dict[str, Any]]:
    if not MANIFEST_PATH.exists():
        return {}
    m = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return {p["slug"]: p for p in m.get("projects", []) if p.get("track") == "package"}


def run_package_bench_live(slug: str) -> dict[str, Any]:
    pkgs = _package_map()
    if slug not in pkgs:
        return {"error": f"unknown_package:{slug}", "passed": False}
    spec = pkgs[slug]
    src_dir = REPO_ROOT / spec["owned_path"] / "src"
    env = dict(os.environ)
    env["PYTHONPATH"] = f"{src_dir}:{env['PYTHONPATH']}" if env.get("PYTHONPATH") else str(src_dir)
    t0 = time.perf_counter()
    res = subprocess.run(
        [sys.executable, "-m", f"{spec['module']}.cli", "--bench"],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=15.0,
        check=False,
    )
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 1)
    parsed: Any = {}
    if res.stdout.strip():
        try:
            parsed = json.loads(res.stdout)
        except json.JSONDecodeError:
            parsed = {"raw_stdout": res.stdout.strip()[:400]}
    return {
        "slug": slug,
        "passed": res.returncode == 0,
        "elapsed_ms": elapsed_ms,
        "output": parsed,
    }


def grade_lab_live(lab_id: str, submission: dict[str, Any] | None = None, preset: str | None = None) -> dict[str, Any]:
    labs_by_id = {spec.lab_id: spec for spec in LABS}
    if lab_id not in labs_by_id:
        return {"error": f"unknown_lab:{lab_id}", "passed": False}
    spec = labs_by_id[lab_id]
    if submission is not None:
        cfg = submission
    elif preset == "broken":
        cfg = spec.broken
    else:
        cfg = spec.solution
    passed, reasons = grade_lab(lab_id, cfg)
    return {"lab_id": lab_id, "passed": passed, "reasons": reasons, "config": cfg}


class CombinedWorkbenchHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, directory=str(SITE_DIR), **kwargs)

    def log_message(self, format: str, *args: Any) -> None:
        pass

    def _send_json(self, code: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/runtime-mode.json":
            self._send_json(
                200,
                {
                    "mode": "live_python_backend",
                    "endpoints": [
                        "/api/health",
                        "/api/products",
                        "/api/products/<name>/run",
                        "/api/match-jd",
                        "/api/kv-cache",
                        "/api/citation-check",
                        "/api/tailor-resume",
                        "/api/run-bench",
                        "/api/grade-lab",
                        "/api/career-os/pulse",
                        "/api/career-os/analyze",
                        "/api/labs",
                        "/api/labs/run",
                        "/api/arena/report",
                        "/api/design-studio/challenges",
                        "/api/design-studio/grade",
                        "/api/compliance/pack",
                        "/api/redteam/report",
                        "/api/redteam/probe",
                        "/api/agent-debugger/workflows",
                        "/api/agent-debugger/replay",
                        "/api/briefings/pack",
                        "/api/roofline/simulate",
                        "/api/rollout/ledger",
                        "/api/rollout/evaluate",
                        "/api/posttrain/simulate",
                        "/api/rag-lab/query",
                        "/api/voice-lab/simulate",
                        "/api/war-room/incidents",
                        "/api/war-room/grade",
                        "/api/control-plane/query",
                        "/api/command-center/snapshot",
                        "/api/cert/exam",
                        "/api/cert/grade",
                        "/api/openapi.json",
                        "/api/cluster-lab/simulate",
                        "/api/memory-lab/simulate",
                        "/api/finops/forecast",
                        "/api/data-curation/simulate",
                        "/api/edge-quant/simulate",
                        "/api/ann-index/simulate",
                        "/api/specdecode/simulate",
                        "/api/multiregion/simulate",
                        "/api/toolbench/simulate",
                        "/api/kernel-fusion/simulate",
                        "/api/privacy-guardrails/simulate",
                        "/api/eval-flywheel/simulate",
                        "/api/moe-routing/simulate",
                        "/api/testtime-scaling/simulate",
                        "/api/multimodal-vlm/simulate",
                        "/api/interview-sim/grade",
                    ],
                },
            )
            return
        if path == "/api/health":
            info = health()
            info.update(
                {
                    "mode": "live_python_backend",
                    "packages": len(_package_map()),
                    "labs": len(LABS),
                    "products": len(PRODUCT_CATALOG),
                }
            )
            self._send_json(200, info)
            return
        if path == "/api/products":
            self._send_json(200, list_products_live())
            return
        if path == "/api/war-room/incidents":
            from ai_jobs.war_room import INCIDENTS

            self._send_json(200, {"count": len(INCIDENTS), "incidents": INCIDENTS})
            return
        if path == "/api/career-os/pulse":
            from ai_jobs.career_os import export_career_os_bootstrap
            from ai_jobs.market_pulse import compute_market_pulse

            self._send_json(
                200,
                {
                    "pulse": compute_market_pulse(),
                    "bootstrap": export_career_os_bootstrap(),
                },
            )
            return
        if path == "/api/labs":
            from ai_jobs.lab_runner import list_labs

            self._send_json(200, {"labs": list_labs()})
            return
        if path == "/api/arena/report":
            from ai_jobs.arena import load_or_run_arena

            self._send_json(200, load_or_run_arena())
            return
        if path == "/api/design-studio/challenges":
            from ai_jobs.design_studio import GPU_CATALOG, list_challenges

            self._send_json(200, {"challenges": list_challenges(), "gpu_catalog": GPU_CATALOG})
            return
        if path == "/api/compliance/pack":
            from ai_jobs.compliance_export import (
                COMPLIANCE_PACK_PATH,
                build_compliance_pack,
                verify_compliance_pack,
            )

            pack: dict[str, Any] | None = None
            if COMPLIANCE_PACK_PATH.exists():
                try:
                    loaded = json.loads(COMPLIANCE_PACK_PATH.read_text(encoding="utf-8"))
                    ok, _ = verify_compliance_pack(loaded)
                    if ok:
                        pack = loaded
                except (OSError, json.JSONDecodeError, KeyError, TypeError, ValueError):
                    pack = None
            if pack is None:
                pack = build_compliance_pack(write_path=None)
            self._send_json(200, pack)
            return
        if path == "/api/redteam/report":
            from ai_jobs.redteam_lab import load_or_run_redteam_report

            self._send_json(200, load_or_run_redteam_report())
            return
        if path == "/api/agent-debugger/workflows":
            from ai_jobs.agent_debugger import list_workflows, load_or_run_receipt

            self._send_json(
                200,
                {
                    "workflows": list_workflows(),
                    "receipt": load_or_run_receipt(),
                },
            )
            return
        if path == "/api/briefings/pack":
            from ai_jobs.briefings import load_or_build_hiring_proof_pack

            self._send_json(200, load_or_build_hiring_proof_pack())
            return
        if path == "/api/rollout/ledger":
            from ai_jobs.rollout_lab import load_or_run_ledger

            self._send_json(200, load_or_run_ledger())
            return
        if path == "/api/command-center/snapshot":
            from ai_jobs.command_center import build_command_center_snapshot

            self._send_json(200, build_command_center_snapshot())
            return
        if path == "/api/cert/exam":
            from ai_jobs.certification_exam import get_exam_public_payload

            self._send_json(200, get_exam_public_payload())
            return
        if path == "/api/openapi.json":
            from ai_jobs.openapi_gen import build_openapi_spec

            self._send_json(200, build_openapi_spec())
            return
        super().do_GET()

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(400, {"error": "invalid_content_length"})
            return
        if length < 0:
            self._send_json(400, {"error": "invalid_content_length"})
            return
        if length > MAX_POST_BODY_BYTES:
            self._send_json(
                413,
                {"error": "payload_too_large", "max_bytes": MAX_POST_BODY_BYTES},
            )
            return
        raw_body = self.rfile.read(length) if length > 0 else b""
        if raw_body.strip():
            try:
                parsed = json.loads(raw_body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError) as exc:
                self._send_json(400, {"error": "invalid_json", "detail": str(exc)})
                return
            if not isinstance(parsed, dict):
                self._send_json(400, {"error": "invalid_payload", "detail": "JSON body must be an object"})
                return
            body: dict[str, Any] = parsed
        else:
            body = {}

        try:
            if path.startswith("/api/products/") and path.endswith("/run"):
                raw_name = path[len("/api/products/") : -len("/run")]
                name = unquote(raw_name)
                if "/" in name or "\\" in name or ".." in name or name not in PRODUCT_ALLOWLIST:
                    self._send_json(404, {"error": f"unknown_product:{name}"})
                    return
                try:
                    result = run_product_live(name, body)
                except (ValueError, TypeError, KeyError) as exc:
                    self._send_json(400, {"error": "invalid_workflow_input", "detail": str(exc)})
                    return
                self._send_json(200, result)
                return

            if path == "/api/match-jd":
                self._send_json(200, match_jd(JobMatchRequest(**body)))
            elif path == "/api/kv-cache":
                self._send_json(200, kv_cache(KvCacheRequest(**body)))
            elif path == "/api/citation-check":
                self._send_json(200, citation_check(CitationCheckRequest(**body)))
            elif path == "/api/tailor-resume":
                self._send_json(200, tailor_resume(body.get("title", ""), body.get("job_description", "")))
            elif path == "/api/run-bench":
                self._send_json(200, run_package_bench_live(str(body.get("slug", ""))))
            elif path == "/api/grade-lab":
                self._send_json(
                    200,
                    grade_lab_live(
                        str(body.get("lab_id", "")),
                        submission=body.get("submission"),
                        preset=body.get("preset"),
                    ),
                )
            elif path == "/api/control-plane/query":
                if str(REPO_ROOT) not in sys.path:
                    sys.path.insert(0, str(REPO_ROOT))
                from control_plane.pipeline import ControlPlaneEngine

                cp_eng = ControlPlaneEngine()
                faults = body.get("faults") or {}
                if isinstance(faults, dict) and faults:
                    cp_eng.configure_faults(**faults)
                prompt = str(body.get("prompt", "")).strip() or "What is our production p95 inference latency SLA?"
                res = cp_eng.handle_query(prompt, tenant=str(body.get("tenant", "workbench-live")))
                self._send_json(200, res)
            elif path == "/api/war-room/grade":
                from ai_jobs.war_room import grade_incident_patch

                inc_id = str(body.get("incident_id", ""))
                patch = body.get("patch")
                elapsed = float(body.get("elapsed_sec", 30.0))
                self._send_json(200, grade_incident_patch(inc_id, patch, elapsed_sec=elapsed))
            elif path == "/api/career-os/analyze":
                from ai_jobs.career_os import analyze_role_gap

                candidate_skills = body.get("candidate_skills")
                if candidate_skills is not None and not isinstance(candidate_skills, list):
                    raise ValueError("candidate_skills must be a list or null")
                res = analyze_role_gap(
                    str(body.get("job_description", "")),
                    title=str(body.get("title", "")),
                    candidate_skills=candidate_skills,
                )
                self._send_json(200, res)
            elif path == "/api/labs/run":
                from ai_jobs.lab_runner import DEFAULT_TIMEOUT_SEC, run_lab_code

                raw_timeout = body.get("timeout_sec")
                timeout_sec = DEFAULT_TIMEOUT_SEC if raw_timeout is None else float(raw_timeout)
                res = run_lab_code(
                    str(body.get("lab_id", "")),
                    str(body.get("code", "")),
                    timeout_sec=timeout_sec,
                )
                self._send_json(200, res)
            elif path == "/api/design-studio/grade":
                from ai_jobs.design_studio import grade_design

                challenge_id = str(body.get("challenge_id", ""))
                config = body.get("config")
                preset = body.get("preset")
                if config is not None and not isinstance(config, dict):
                    raise ValueError("config must be a JSON object or null")
                if preset is not None and not isinstance(preset, str):
                    raise ValueError("preset must be a string or null")
                res = grade_design(challenge_id, config, preset=preset)
                self._send_json(200, res)
            elif path == "/api/redteam/probe":
                from ai_jobs.redteam_lab import evaluate_custom_probe

                payload = body.get("payload")
                family = body.get("family", "direct_prompt_injection")
                mutation = body.get("mutation", "none")
                defense_enabled = body.get("defense_enabled", True)
                if not isinstance(payload, str) or not payload.strip():
                    raise ValueError("payload must be a non-empty string")
                if not isinstance(family, str):
                    raise ValueError("family must be a string")
                if not isinstance(mutation, str):
                    raise ValueError("mutation must be a string")
                if not isinstance(defense_enabled, bool):
                    raise ValueError("defense_enabled must be a boolean")
                res = evaluate_custom_probe(
                    payload,
                    family=family,
                    mutation=mutation,
                    defense_enabled=defense_enabled,
                )
                self._send_json(200, res)
            elif path == "/api/agent-debugger/replay":
                from ai_jobs.agent_debugger import replay_from_checkpoint

                workflow_id = body.get("workflow_id")
                fork_node_id = body.get("fork_node_id")
                policy_mode = body.get("policy_mode", "strict")
                model_tier = body.get("model_tier", "primary-llm")
                prompt_guard = body.get("prompt_guard", "strict")
                if not isinstance(workflow_id, str) or not workflow_id.strip():
                    raise ValueError("workflow_id must be a non-empty string")
                if not isinstance(fork_node_id, str) or not fork_node_id.strip():
                    raise ValueError("fork_node_id must be a non-empty string")
                if not isinstance(policy_mode, str):
                    raise ValueError("policy_mode must be a string")
                if not isinstance(model_tier, str):
                    raise ValueError("model_tier must be a string")
                if not isinstance(prompt_guard, str):
                    raise ValueError("prompt_guard must be a string")
                res = replay_from_checkpoint(
                    workflow_id,
                    fork_node_id,
                    policy_mode=policy_mode,
                    model_tier=model_tier,
                    prompt_guard=prompt_guard,
                )
                self._send_json(200, res)
            elif path == "/api/roofline/simulate":
                from ai_jobs.roofline_sim import simulate_roofline

                res = simulate_roofline(body)
                self._send_json(200, res)
            elif path == "/api/rollout/evaluate":
                from ai_jobs.rollout_lab import evaluate_candidate_rollout

                baseline_version = body.get("baseline_version")
                if baseline_version is not None and not isinstance(baseline_version, str):
                    raise ValueError("baseline_version must be a string or null")
                raw_candidate = body.get("candidate")
                if "candidate" in body and raw_candidate is not None and not isinstance(raw_candidate, dict):
                    raise ValueError("candidate must be a JSON object")
                cand = raw_candidate if isinstance(raw_candidate, dict) else body
                res = evaluate_candidate_rollout(cand, baseline_version=baseline_version)
                self._send_json(200, res)
            elif path == "/api/posttrain/simulate":
                from ai_jobs.posttrain_lab import simulate_posttrain

                res = simulate_posttrain(body)
                self._send_json(200, res)
            elif path == "/api/rag-lab/query":
                from ai_jobs.rag_lab import handle_query_request

                res = handle_query_request(body)
                self._send_json(200, res)
            elif path == "/api/voice-lab/simulate":
                from ai_jobs.voice_lab import simulate_voice

                res = simulate_voice(body)
                self._send_json(200, res)
            elif path == "/api/cluster-lab/simulate":
                from ai_jobs.cluster_lab import simulate_cluster

                res = simulate_cluster(body)
                self._send_json(200, res)
            elif path == "/api/memory-lab/simulate":
                from ai_jobs.memory_lab import simulate_memory

                res = simulate_memory(body)
                self._send_json(200, res)
            elif path == "/api/finops/forecast":
                from ai_jobs.finops_lab import forecast_finops

                res = forecast_finops(body)
                self._send_json(200, res)
            elif path == "/api/data-curation/simulate":
                from ai_jobs.data_curation_lab import simulate_data_curation

                res = simulate_data_curation(body)
                self._send_json(200, res)
            elif path == "/api/edge-quant/simulate":
                from ai_jobs.edge_quant_lab import simulate_edge_quant

                res = simulate_edge_quant(body)
                self._send_json(200, res)
            elif path == "/api/ann-index/simulate":
                from ai_jobs.ann_index_lab import simulate_ann_index

                res = simulate_ann_index(body)
                self._send_json(200, res)
            elif path == "/api/specdecode/simulate":
                from ai_jobs.specdecode_lab import simulate_specdecode

                res = simulate_specdecode(body)
                self._send_json(200, res)
            elif path == "/api/multiregion/simulate":
                from ai_jobs.multiregion_lab import simulate_multiregion

                res = simulate_multiregion(body)
                self._send_json(200, res)
            elif path == "/api/toolbench/simulate":
                from ai_jobs.toolbench_lab import simulate_toolbench

                res = simulate_toolbench(body)
                self._send_json(200, res)
            elif path == "/api/kernel-fusion/simulate":
                from ai_jobs.kernel_fusion_lab import simulate_kernel_fusion

                res = simulate_kernel_fusion(body)
                self._send_json(200, res)
            elif path == "/api/privacy-guardrails/simulate":
                from ai_jobs.privacy_guardrails_lab import simulate_privacy_guardrails

                res = simulate_privacy_guardrails(body)
                self._send_json(200, res)
            elif path == "/api/eval-flywheel/simulate":
                from ai_jobs.eval_flywheel_lab import simulate_eval_flywheel

                res = simulate_eval_flywheel(body)
                self._send_json(200, res)
            elif path == "/api/moe-routing/simulate":
                from ai_jobs.moe_routing_lab import simulate_moe_routing

                res = simulate_moe_routing(body)
                self._send_json(200, res)
            elif path == "/api/testtime-scaling/simulate":
                from ai_jobs.testtime_scaling_lab import simulate_testtime_scaling

                res = simulate_testtime_scaling(body)
                self._send_json(200, res)
            elif path == "/api/multimodal-vlm/simulate":
                from ai_jobs.multimodal_vlm_lab import simulate_multimodal_vlm

                res = simulate_multimodal_vlm(body)
                self._send_json(200, res)
            elif path == "/api/cert/grade":
                from ai_jobs.certification_exam import grade_exam

                answers = body.get("answers")
                if not isinstance(answers, dict):
                    raise ValueError("answers must be a JSON object mapping challenge_id to answer object")
                candidate_raw = body.get("candidate_name")
                if candidate_raw is None:
                    candidate_raw = body.get("candidate", "Anonymous Engineer")
                if not isinstance(candidate_raw, str):
                    raise ValueError("candidate_name must be a string")
                elapsed_raw = body.get("elapsed_sec", 0.0)
                if isinstance(elapsed_raw, bool) or not isinstance(elapsed_raw, (int, float)):
                    raise ValueError("elapsed_sec must be a number")
                try:
                    elapsed_val = float(elapsed_raw)
                except OverflowError as exc:
                    raise ValueError("elapsed_sec is out of float range") from exc
                res = grade_exam(
                    answers,
                    candidate_name=candidate_raw,
                    elapsed_sec=elapsed_val,
                )
                self._send_json(200, res)
            elif path == "/api/interview-sim/grade":
                from ai_jobs.interview_sim import grade_request_payload

                res = grade_request_payload(body)
                self._send_json(200, res)
            else:
                self._send_json(404, {"error": "not_found"})
        except (ValueError, TypeError, KeyError, OverflowError) as exc:
            self._send_json(400, {"error": "invalid_request", "detail": str(exc)})
        except Exception as exc:  # noqa: BLE001
            self._send_json(500, {"error": "internal_server_error", "detail": str(exc)})


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Serve Sense-to-Silicon site/ and live /api/* workbench routes.")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8080)
    args = ap.parse_args(argv)
    httpd = ThreadingHTTPServer((args.host, args.port), CombinedWorkbenchHandler)
    print(f"AI Jobs Workbench Server (live_python_backend) listening on http://{args.host}:{args.port}")
    httpd.serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
