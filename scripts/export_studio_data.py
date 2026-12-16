#!/usr/bin/env python3
"""Pure-stdlib data exporter for Signal Desk v0.4.0 Studio.

Aggregates live verified receipts, chapters, labs, 50 packages, 9 products,
6-hop control plane, 10 chaos scenarios, 5 agent DAGs, 8 systems simulators,
8 P1 war-room drills, 12 certification challenges, Career OS, briefings,
16-control compliance pack, and Skill Passport into:

    site/studio/data/studio-bundle.json  (schema_version: "studio-bundle.v1")

Never mutates data/canonical/expansion.sqlite.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
for p in (str(REPO_ROOT), str(SRC_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

OUTPUT_PATH = REPO_ROOT / "site" / "studio" / "data" / "studio-bundle.json"
SCHEMA_VERSION = "studio-bundle.v1"

BANNED_CLICHES = (
    "revolutionary",
    "paradigm shift",
    "state-of-the-art",
    "holistic",
    "unlocks",
    "seamless",
)

CDN_URL_RE = re.compile(
    r"https?://(?:fonts\.googleapis\.com|fonts\.gstatic\.com|unpkg\.com|"
    r"cdn\.jsdelivr\.net|cdnjs\.cloudflare\.com|cdn\.tailwindcss\.com|"
    r"esm\.sh|cdn\.skypack\.dev|ajax\.googleapis\.com)",
    re.IGNORECASE,
)

CONTROL_PLANE_HOPS: list[dict[str, Any]] = [
    {
        "hop": "1_trustplane",
        "order": 1,
        "component": "trustplane-middleware",
        "label": "TrustPlane Shield",
        "role": "Prompt injection firewall, PII redaction, SHA-256 audit chain",
        "fault_key": "prompt_injection",
    },
    {
        "hop": "2_inferlens",
        "order": 2,
        "component": "inferlens-proxy",
        "label": "InferLens Router",
        "role": "EWMA latency routing, circuit breaker & primary-to-fallback failover",
        "fault_key": "primary_503",
    },
    {
        "hop": "3_agentbox",
        "order": 3,
        "component": "agentbox-mcp-sidecar",
        "label": "AgentBox MCP",
        "role": "MCP capability token verification & tool-loop circuit breaker",
        "fault_key": "force_tool_loop",
    },
    {
        "hop": "4_vericite",
        "order": 4,
        "component": "vericite-grounded-verifier",
        "label": "VeriCite Grounding",
        "role": "Citation precision verification & groundedness abstention gate",
        "fault_key": "hallucinate_citation",
    },
    {
        "hop": "5_gatekeeper",
        "order": 5,
        "component": "gatekeeper-shadow-eval",
        "label": "Gatekeeper Eval",
        "role": "JSON schema drift detection & rolling quality rollback signal",
        "fault_key": "schema_drift",
    },
    {
        "hop": "6_pilotpulse",
        "order": 6,
        "component": "pilotpulse-sla-ledger",
        "label": "PilotPulse SLA",
        "role": "Tenant cost quota accounting & end-to-end SLO enforcement",
        "fault_key": "tenant_budget_usd",
    },
]


def _read_json(rel_path: str) -> Any:
    path = REPO_ROOT / rel_path
    if not path.is_file():
        raise FileNotFoundError(f"Required source file missing: {rel_path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _slim_receipt(receipt: dict[str, Any]) -> dict[str, Any]:
    """Keep compact cryptographic verification fields from simulator receipts."""
    keep_keys = (
        "schema_version",
        "suite",
        "verified",
        "all_passed",
        "checks_passed",
        "checks_total",
        "receipt_sha256",
        "summary",
        "invariants",
    )
    slim = {k: receipt[k] for k in keep_keys if k in receipt}
    if not slim:
        return receipt
    return slim


def _load_chapters() -> list[dict[str, Any]]:
    from scripts.chapter_illustrations import render_chapter_illustration

    chapters: list[dict[str, Any]] = []
    for idx in range(1, 11):
        slug = f"ch{idx:02d}"
        ch = _read_json(f"content/chapters/{slug}/chapter.json")
        ch["illustration_svg"] = render_chapter_illustration(idx)
        chapters.append(ch)
    return chapters


def _load_packages() -> list[dict[str, Any]]:
    manifest = _read_json("factory/manifest.json")
    benchmarks = _read_json("experiments/results/package_benchmarks.json")
    by_slug = benchmarks.get("by_slug", {})
    packages: list[dict[str, Any]] = []
    for proj in manifest.get("projects", []):
        if proj.get("track") != "package":
            continue
        slug = proj["slug"]
        bench = by_slug.get(slug, {})
        raw_out = bench.get("output")
        output_snippet = ""
        if isinstance(raw_out, str):
            output_snippet = raw_out[:320]
        elif raw_out is not None:
            output_snippet = json.dumps(raw_out, separators=(",", ":"))[:320]
        packages.append(
            {
                "id": proj.get("id", ""),
                "chapter": proj.get("chapter", 0),
                "theme_id": proj.get("theme_id", ""),
                "profile": proj.get("profile", ""),
                "slug": slug,
                "module": proj.get("module", ""),
                "summary": proj.get("summary", ""),
                "owned_path": proj.get("owned_path", ""),
                "acceptance_cmd": proj.get("acceptance_cmd", ""),
                "bench": {
                    "passed": bool(bench.get("passed", False)),
                    "elapsed_ms": bench.get("elapsed_ms", 0),
                    "headline": bench.get("headline", ""),
                    "output_snippet": output_snippet,
                },
            }
        )
    return packages


def _load_control_plane() -> dict[str, Any]:
    from control_plane.pipeline import ControlPlaneEngine

    engine = ControlPlaneEngine()
    default_trace = engine.handle_query(
        "How does PagedAttention reduce KV cache fragmentation?",
        tenant="studio-demo",
    )
    gameday = _read_json("experiments/results/gameday_report.json")
    local_receipt = _read_json("experiments/runs/local_control_plane_receipt.json")
    return {
        "hops": CONTROL_PLANE_HOPS,
        "default_trace": default_trace,
        "gameday": gameday,
        "local_receipt": local_receipt,
    }


def _load_simulators() -> dict[str, Any]:
    from ai_jobs import (
        ann_index_lab,
        arena,
        cluster_lab,
        data_curation_lab,
        edge_quant_lab,
        eval_flywheel_lab,
        finops_lab,
        kernel_fusion_lab,
        memory_lab,
        moe_routing_lab,
        multimodal_vlm_lab,
        multiregion_lab,
        posttrain_lab,
        privacy_guardrails_lab,
        rag_lab,
        roofline_sim,
        specdecode_lab,
        testtime_scaling_lab,
        toolbench_lab,
        voice_lab,
    )

    rag_catalog = rag_lab.list_catalog()
    rag_default = rag_lab.handle_query_request(
        {
            "query": rag_catalog["benchmark_queries"][0]["query"]
            if rag_catalog.get("benchmark_queries")
            else "How does PagedAttention reduce KV cache fragmentation?",
            "pipeline": "hybrid_rerank",
            **rag_lab.DEFAULT_CONFIG,
        }
    )

    return {
        "roofline": {
            "catalogs": roofline_sim.list_profiles(),
            "default": roofline_sim.simulate_roofline(dict(roofline_sim.DEFAULT_CONFIG)),
            "receipt": _slim_receipt(_read_json("experiments/results/roofline_receipt.json")),
        },
        "cluster": {
            "catalogs": cluster_lab.list_cluster_catalog(),
            "default": cluster_lab.simulate_cluster(dict(cluster_lab.DEFAULT_CONFIG)),
            "receipt": _slim_receipt(_read_json("experiments/results/cluster_lab_receipt.json")),
        },
        "posttrain": {
            "catalogs": posttrain_lab.list_profiles(),
            "default": posttrain_lab.simulate_posttrain(dict(posttrain_lab.DEFAULT_CONFIG)),
            "receipt": _slim_receipt(_read_json("experiments/results/posttrain_receipt.json")),
        },
        "rag": {
            "catalogs": {
                "pipelines": rag_catalog.get("pipelines", []),
                "pipeline_labels": rag_catalog.get("pipeline_labels", {}),
                "default_config": rag_catalog.get("default_config", {}),
                "corpus_doc_count": len(rag_catalog.get("corpus_docs", [])),
                "benchmark_queries": rag_catalog.get("benchmark_queries", [])[:8],
            },
            "default": rag_default,
            "receipt": _slim_receipt(_read_json("experiments/results/rag_lab_receipt.json")),
        },
        "voice": {
            "catalogs": voice_lab.list_profiles(),
            "default": voice_lab.simulate_voice(dict(voice_lab.DEFAULT_CONFIG)),
            "receipt": _slim_receipt(_read_json("experiments/results/voice_lab_receipt.json")),
        },
        "memory": {
            "catalogs": memory_lab.list_memory_catalog(),
            "default": memory_lab.simulate_memory(dict(memory_lab.DEFAULT_CONFIG)),
            "receipt": _slim_receipt(_read_json("experiments/results/memory_lab_receipt.json")),
        },
        "finops": {
            "catalogs": finops_lab.list_finops_catalog(),
            "default": finops_lab.forecast_finops(dict(finops_lab.DEFAULT_CONFIG)),
            "receipt": _slim_receipt(_read_json("experiments/results/finops_receipt.json")),
        },
        "data_curation": {
            "catalogs": data_curation_lab.list_data_curation_catalog(),
            "default": data_curation_lab.simulate_data_curation(dict(data_curation_lab.DEFAULT_CONFIG)),
            "receipt": _slim_receipt(_read_json("experiments/results/data_curation_receipt.json")),
        },
        "edge_quant": {
            "catalogs": edge_quant_lab.list_edge_quant_catalog(),
            "default": edge_quant_lab.simulate_edge_quant(dict(edge_quant_lab.DEFAULT_CONFIG)),
            "receipt": _slim_receipt(_read_json("experiments/results/edge_quant_receipt.json")),
        },
        "ann_index": {
            "catalogs": ann_index_lab.list_ann_index_catalog(),
            "default": ann_index_lab.simulate_ann_index(dict(ann_index_lab.DEFAULT_CONFIG)),
            "receipt": _slim_receipt(_read_json("experiments/results/ann_index_receipt.json")),
        },
        "specdecode": {
            "catalogs": specdecode_lab.list_specdecode_catalog(),
            "default": specdecode_lab.simulate_specdecode(dict(specdecode_lab.DEFAULT_CONFIG)),
            "receipt": _slim_receipt(_read_json("experiments/results/specdecode_receipt.json")),
        },
        "multiregion": {
            "catalogs": multiregion_lab.list_multiregion_catalog(),
            "default": multiregion_lab.simulate_multiregion(dict(multiregion_lab.DEFAULT_CONFIG)),
            "receipt": _slim_receipt(_read_json("experiments/results/multiregion_receipt.json")),
        },
        "toolbench": {
            "catalogs": toolbench_lab.list_toolbench_catalog(),
            "default": toolbench_lab.simulate_toolbench(dict(toolbench_lab.DEFAULT_CONFIG)),
            "receipt": _slim_receipt(_read_json("experiments/results/toolbench_receipt.json")),
        },
        "kernel_fusion": {
            "catalogs": kernel_fusion_lab.list_kernel_fusion_catalog(),
            "default": kernel_fusion_lab.simulate_kernel_fusion(dict(kernel_fusion_lab.DEFAULT_CONFIG)),
            "receipt": _slim_receipt(_read_json("experiments/results/kernel_fusion_receipt.json")),
        },
        "privacy_guardrails": {
            "catalogs": privacy_guardrails_lab.list_privacy_guardrails_catalog(),
            "default": privacy_guardrails_lab.simulate_privacy_guardrails(dict(privacy_guardrails_lab.DEFAULT_CONFIG)),
            "receipt": _slim_receipt(_read_json("experiments/results/privacy_guardrails_receipt.json")),
        },
        "eval_flywheel": {
            "catalogs": eval_flywheel_lab.list_eval_flywheel_catalog(),
            "default": eval_flywheel_lab.simulate_eval_flywheel(dict(eval_flywheel_lab.DEFAULT_CONFIG)),
            "receipt": _slim_receipt(_read_json("experiments/results/eval_flywheel_receipt.json")),
        },
        "moe_routing": {
            "catalogs": moe_routing_lab.list_moe_routing_catalog(),
            "default": moe_routing_lab.simulate_moe_routing(dict(moe_routing_lab.DEFAULT_CONFIG)),
            "receipt": _slim_receipt(_read_json("experiments/results/moe_routing_receipt.json")),
        },
        "testtime_scaling": {
            "catalogs": testtime_scaling_lab.list_testtime_scaling_catalog(),
            "default": testtime_scaling_lab.simulate_testtime_scaling(dict(testtime_scaling_lab.DEFAULT_CONFIG)),
            "receipt": _slim_receipt(_read_json("experiments/results/testtime_scaling_receipt.json")),
        },
        "multimodal_vlm": {
            "catalogs": multimodal_vlm_lab.list_multimodal_vlm_catalog(),
            "default": multimodal_vlm_lab.simulate_multimodal_vlm(dict(multimodal_vlm_lab.DEFAULT_CONFIG)),
            "receipt": _slim_receipt(_read_json("experiments/results/multimodal_vlm_receipt.json")),
        },
        "arena": arena.load_or_run_arena(),
    }


def _load_certification() -> dict[str, Any]:
    from ai_jobs import certification_exam

    exam_pub = certification_exam.get_exam_public_payload()
    cert_receipt = _read_json("experiments/results/certification_receipt.json")

    # Deterministic non-spoiler check metadata: hashes & key structure only
    # (never includes plaintext reference_answer).
    check_metadata: dict[str, dict[str, Any]] = {}
    for ch in certification_exam.CHALLENGES:
        ref = ch.get("reference_answer", {})
        check_metadata[ch["id"]] = {
            "domain_id": ch["domain_id"],
            "required_keys": sorted(ref.keys()) if isinstance(ref, dict) else [],
            "rubric_summary": ch.get("rubric_summary", ""),
            "reference_answer_sha256": _canonical_sha256(ref),
        }

    return {
        "exam": exam_pub,
        "receipt": cert_receipt,
        "check_metadata": check_metadata,
    }


def build_studio_bundle() -> dict[str, Any]:
    from ai_jobs import agent_debugger, career_os, lab_runner, war_room, workbench_server

    command_center = _read_json("experiments/results/command_center_snapshot.json")
    chapters = _load_chapters()
    labs = lab_runner.list_labs()
    packages = _load_packages()
    products = workbench_server.list_products_live()
    control_plane = _load_control_plane()
    agent_dags = agent_debugger.list_workflows()
    simulators = _load_simulators()
    war_room_data = {
        "incidents": war_room.INCIDENTS,
        "receipt": _read_json("experiments/results/war_room_receipt.json"),
    }
    certification = _load_certification()
    career_os_data = {
        "bootstrap": career_os.export_career_os_bootstrap(),
        "market_pulse": _read_json("reports/market-pulse.json"),
    }
    briefings = _read_json("reports/hiring_proof_pack.json")
    compliance = _read_json("reports/COMPLIANCE_PACK.json")
    passport = _read_json("PROOF_PASSPORT.json")

    bundle: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "command_center": command_center,
        "chapters": chapters,
        "labs": labs,
        "packages": packages,
        "products": products,
        "control_plane": control_plane,
        "agent_dags": agent_dags,
        "simulators": simulators,
        "war_room": war_room_data,
        "certification": certification,
        "career_os": career_os_data,
        "briefings": briefings,
        "compliance": compliance,
        "passport": passport,
    }
    return bundle


def verify_bundle(path: Path = OUTPUT_PATH) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if not path.is_file():
        return False, [f"Bundle not found: {path}"]

    raw_text = path.read_text(encoding="utf-8")
    byte_size = len(raw_text.encode("utf-8"))
    if byte_size > 1_200_000:
        errors.append(f"Bundle too large ({byte_size} bytes > 1.2 MB ceiling)")

    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        return False, [f"Invalid JSON: {exc}"]

    if data.get("schema_version") != SCHEMA_VERSION:
        errors.append(f"Unexpected schema_version: {data.get('schema_version')!r}")

    required_top = (
        "command_center",
        "chapters",
        "labs",
        "packages",
        "products",
        "control_plane",
        "agent_dags",
        "simulators",
        "war_room",
        "certification",
        "career_os",
        "briefings",
        "compliance",
        "passport",
    )
    for key in required_top:
        if key not in data:
            errors.append(f"Missing top-level key: {key}")

    # Count checks
    cc_summary = data.get("command_center", {}).get("payload", {}).get("summary", {})
    if cc_summary.get("receipts_verified") != 31:
        errors.append(f"Expected 31 verified command_center receipts, got {cc_summary.get('receipts_verified')}")
    if len(data.get("chapters", [])) != 10:
        errors.append(f"Expected 10 chapters, got {len(data.get('chapters', []))}")
    if len(data.get("labs", [])) != 10:
        errors.append(f"Expected 10 labs, got {len(data.get('labs', []))}")
    if len(data.get("packages", [])) != 50:
        errors.append(f"Expected 50 packages, got {len(data.get('packages', []))}")
    if data.get("products", {}).get("product_count") != 9:
        errors.append(f"Expected 9 products, got {data.get('products', {}).get('product_count')}")
    if len(data.get("control_plane", {}).get("hops", [])) != 6:
        errors.append(f"Expected 6 control_plane hops, got {len(data.get('control_plane', {}).get('hops', []))}")
    if len(data.get("control_plane", {}).get("gameday", {}).get("scenarios", [])) != 10:
        errors.append("Expected 10 gameday scenarios")
    if len(data.get("agent_dags", [])) != 5:
        errors.append(f"Expected 5 agent_dags, got {len(data.get('agent_dags', []))}")
    expected_sims = {
        "roofline",
        "cluster",
        "posttrain",
        "rag",
        "voice",
        "memory",
        "finops",
        "data_curation",
        "edge_quant",
        "ann_index",
        "specdecode",
        "multiregion",
        "toolbench",
        "kernel_fusion",
        "privacy_guardrails",
        "eval_flywheel",
        "moe_routing",
        "testtime_scaling",
        "multimodal_vlm",
        "arena",
    }
    actual_sims = set(data.get("simulators", {}).keys())
    if actual_sims != expected_sims:
        errors.append(f"Simulator keys mismatch: expected {sorted(expected_sims)}, got {sorted(actual_sims)}")
    if len(data.get("war_room", {}).get("incidents", [])) != 8:
        errors.append(f"Expected 8 war_room incidents, got {len(data.get('war_room', {}).get('incidents', []))}")
    if len(data.get("certification", {}).get("exam", {}).get("challenges", [])) != 12:
        errors.append("Expected 12 certification challenges")
    if len(data.get("certification", {}).get("check_metadata", {})) != 12:
        errors.append("Expected 12 certification check_metadata entries")

    # Non-spoiler check: certification.exam.challenges must NOT contain reference_answer
    for ch in data.get("certification", {}).get("exam", {}).get("challenges", []):
        if "reference_answer" in ch:
            errors.append(f"Spoiler leak: reference_answer found in public challenge {ch.get('id')}")

    # Banned cliches scan
    lower_text = raw_text.lower()
    for phrase in BANNED_CLICHES:
        if phrase in lower_text:
            errors.append(f"Banned cliche detected in studio-bundle.json: {phrase!r}")

    # External CDN URL scan
    cdn_hits = CDN_URL_RE.findall(raw_text)
    if cdn_hits:
        errors.append(f"External CDN URL(s) detected: {cdn_hits[:5]}")

    return len(errors) == 0, errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export and verify Signal Desk Studio data bundle.")
    parser.add_argument(
        "--output",
        type=Path,
        default=OUTPUT_PATH,
        help="Destination path for studio-bundle.json",
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Verify existing studio-bundle.json schema, counts, cliches, and CDN URLs",
    )
    args = parser.parse_args(argv)

    if args.verify:
        ok, errs = verify_bundle(args.output)
        if not ok:
            for e in errs:
                print(f"[FAIL] {e}", file=sys.stderr)
            return 1
        size_kb = args.output.stat().st_size / 1024.0
        print(f"[OK] {args.output} verified ({size_kb:.1f} KB, schema={SCHEMA_VERSION})")
        return 0

    bundle = build_studio_bundle()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(bundle, separators=(",", ":"), ensure_ascii=False)
    args.output.write_text(serialized, encoding="utf-8")
    size_kb = len(serialized.encode("utf-8")) / 1024.0
    print(f"[OK] Exported {args.output} ({size_kb:.1f} KB, schema={SCHEMA_VERSION})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
