#!/usr/bin/env python3
"""Generate factory/manifest.json and initialize factory/state.json for all 60 projects.

Stream 1: 50 standalone, installable, zero-dependency Python packages under packages/<slug>/
Stream 2: 10 sequential plain-language full-lifecycle chapters under content/chapters/ch01..ch10/
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
FACTORY_DIR = Path(__file__).resolve().parent

TRACKS: list[dict[str, Any]] = [
    {
        "chapter": 1,
        "slug": "ch01",
        "theme_id": "T01",
        "title": "From Guesswork to Measured Gates: AI Evaluation & Observability",
        "profile": "AI Evaluation & Observability Engineer",
        "question": "How do teams tell whether a model update actually improved the product instead of breaking it quietly?",
        "packages": [
            ("eval-gate", "Deterministic release-gate runner with locked holdouts, slice metrics, and severity-based deployment blocking."),
            ("llm-judge-calib", "Calibrate automated rubric graders against human labels using Cohen's kappa, bias checks, and anchor drift."),
            ("trace-replay-diff", "Compare execution traces between two model versions to isolate regressions in tool calls, latency, and output."),
            ("drift-sentinel", "Zero-dependency PSI and KL-divergence monitor for detecting input, embedding, and score distribution drift."),
            ("redteam-harness", "Structured adversarial test-case runner scoring refusal rates, policy violations, and severity breakdowns."),
        ],
    },
    {
        "chapter": 2,
        "slug": "ch02",
        "theme_id": "T02",
        "title": "Context Before Answers: AI Data, Retrieval & Knowledge Systems",
        "profile": "AI Data & Retrieval Engineer",
        "question": "Why does a strong language model still hallucinate when handed a messy document store?",
        "packages": [
            ("hybrid-rag-eval", "BM25 + dense-vector reciprocal-rank fusion engine with Recall@k, MRR, and nDCG@10 evaluation."),
            ("chunk-provenance", "Versioned document chunker with SHA-256 lineage, tenant isolation, and tombstone deletion tracking."),
            ("citation-verifier", "Verify that every claim sentence in a generated answer is supported by an exact retrieved span."),
            ("context-budgeter", "Token-budget allocator packing system rules, retrieved chunks, and history under strict window limits."),
            ("lineage-guard", "Dataset schema, freshness, and upstream provenance validator that blocks stale training or retrieval slices."),
        ],
    },
    {
        "chapter": 3,
        "slug": "ch03",
        "theme_id": "T03",
        "title": "Bounded Autonomy: AI Agents & Developer Workflows",
        "profile": "AI Agent & Developer Tools Engineer",
        "question": "What keeps a tool-calling agent from deleting production data or looping forever on a flaky API?",
        "packages": [
            ("agent-policy-box", "Default-deny tool allowlist, write-approval gate, step budget, and deadline enforcer for agent loops."),
            ("tool-contract-lint", "Static validator for JSON tool schemas checking required fields, bounds, and side-effect declarations."),
            ("idempotent-runner", "Retry-safe tool executor with idempotency keys, exponential backoff, and deterministic replay logs."),
            ("mcp-perm-proxy", "Least-privilege capability proxy separating model clients from authorized tool servers and scopes."),
            ("trajectory-scorer", "Evaluate multi-step agent trajectories on end-state correctness, wasted steps, and recovery behavior."),
        ],
    },
    {
        "chapter": 4,
        "slug": "ch04",
        "theme_id": "T04",
        "title": "Tokens Under Load: AI Infrastructure, Inference & Serving",
        "profile": "AI Platform & Inference Engineer",
        "question": "Why does a model that feels fast for one user stall or blow the GPU budget at fifty concurrent requests?",
        "packages": [
            ("kv-cache-planner", "Compute exact KV-cache memory footprints across GQA/MQA, sequence lengths, precisions, and batch sizes."),
            ("batch-slo-sim", "Discrete-event continuous-batching simulator measuring TTFT, TPOT, p95 latency, and throughput under load."),
            ("quant-tradeoff-lab", "Model FP16/FP8/INT8/INT4 memory compression, bandwidth speedup, and perplexity-budget tradeoffs."),
            ("routing-fallback-sim", "Multi-tier model router with circuit breakers, latency SLOs, and cost-aware fallback cascades."),
            ("serving-cost-model", "Unit-economics calculator for GPU utilization, $/1M tokens, autoscaling headroom, and break-even traffic."),
        ],
    },
    {
        "chapter": 5,
        "slug": "ch05",
        "theme_id": "T05",
        "title": "Shaping Behavior: Frontier Model Training & Post-Training",
        "profile": "Post-Training & ML Research Engineer",
        "question": "When does fine-tuning or preference optimization actually beat prompting, and how do you prove it?",
        "packages": [
            ("pref-pair-auditor", "Audit human and synthetic preference pairs for length bias, label flips, ties, and annotator disagreement."),
            ("dpo-rlhf-sim", "Pure-Python preference-optimization loss and KL-penalty simulator comparing DPO beta schedules against baselines."),
            ("synth-data-filter", "Multi-stage synthetic dataset deduplicator, complexity scorer, and diversity filter using MinHash-style n-grams."),
            ("leakage-detector", "N-gram and fuzzy-overlap contamination scanner checking training corpora against held-out benchmarks."),
            ("ablation-ledger", "Reproducible experiment tracker enforcing budget-matched baselines, seeds, and paired significance checks."),
        ],
    },
    {
        "chapter": 6,
        "slug": "ch06",
        "theme_id": "T06",
        "title": "Trust as Code: AI Security, Privacy & Governance",
        "profile": "AI Security, Safety & Governance Engineer",
        "question": "How do organizations turn privacy rules and AI risk policies into checks that run on every release?",
        "packages": [
            ("prompt-inject-shield", "Instruction-vs-data boundary scanner detecting indirect prompt injection and exfiltration patterns."),
            ("pii-redaction-gate", "Deterministic PII detector and reversible pseudonymizer for emails, SSNs, cards, phones, and keys."),
            ("model-card-auditor", "Schema validator checking model registrations, intended-use bounds, owner signoff, and review expiry dates."),
            ("policy-as-tests", "Declarative governance rule engine turning compliance policies into pass/fail CI release checks."),
            ("incident-runbook-gen", "Severity classifier and structured AI incident response packet generator with rollback and escalation steps."),
        ],
    },
    {
        "chapter": 7,
        "slug": "ch07",
        "theme_id": "T11",
        "title": "From Demo to Workflow Value: AI Product & Customer Deployment",
        "profile": "AI Product & Forward-Deployed Solutions Lead",
        "question": "Why do most AI pilots stall after a great demo, and what math proves real workflow value?",
        "packages": [
            ("workflow-roi-calc", "Baseline-vs-assisted workflow economics calculator tracking handle time, rework rate, adoption, and payback."),
            ("adoption-rework-sim", "Queueing and human-review simulator showing when AI errors create more review work than they save."),
            ("ai-prd-scorer", "Structured AI product-spec linter verifying named user, non-AI baseline, failure cost, and exit criteria."),
            ("rollout-gatekeeper", "Shadow-mode, canary, and phased rollout decision engine using live quality and override thresholds."),
            ("tco-build-vs-buy", "12-month total-cost-of-ownership comparator for hosted APIs, fine-tuned open models, and self-hosted GPUs."),
        ],
    },
    {
        "chapter": 8,
        "slug": "ch08",
        "theme_id": "T10",
        "title": "High-Consequence Decisions: Clinical & Regulated Healthcare AI",
        "profile": "Clinical & Regulated AI Engineer",
        "question": "What extra engineering controls are mandatory when a wrong model prediction can harm a patient or violate law?",
        "packages": [
            ("clinical-hitl-gate", "Confidence-floor and clinician-review state machine enforcing explicit signoff before finalization."),
            ("consent-lineage-kit", "Purpose-limitation and patient-consent ledger verifying data retention windows and revocation propagation."),
            ("safety-case-builder", "Goal-Structuring-Notation (GSN) safety-case validator linking hazards, mitigations, and verification evidence."),
            ("regulated-audit-pack", "Immutable hash-chained audit log assembler for regulated AI decisions, overrides, and model versions."),
            ("triage-abstention-lab", "Selective-prediction threshold optimizer trading coverage against false-negative risk via abstention."),
        ],
    },
    {
        "chapter": 9,
        "slug": "ch09",
        "theme_id": "T07",
        "title": "Where Software Meets Physics: Robotics, Physical AI & Accelerators",
        "profile": "Robotics, Physical AI & Hardware Systems Engineer",
        "question": "Why do policies that succeed in simulation fail in the field, and what limits hardware throughput?",
        "packages": [
            ("sim2real-envelope", "Operating-envelope comparator measuring sim-to-real transfer gaps across friction, mass, and latency shifts."),
            ("sensor-fault-abort", "Real-time sensor-health watchdog and safe-abort state machine for dropped frames, drift, and stale telemetry."),
            ("accel-roofline-calc", "Hardware roofline analyzer computing arithmetic intensity, compute vs. memory-bandwidth bounds, and utilization."),
            ("edge-thermal-budget", "Edge-AI power, thermal throttling, and latency budget planner for on-device robotics and accelerators."),
            ("fleet-telemetry-pack", "Compact robot fleet incident-bundle packer computing intervention rates and mean time between disengagements."),
        ],
    },
    {
        "chapter": 10,
        "slug": "ch10",
        "theme_id": "T09",
        "title": "Domain Frontiers & Your Portfolio: Science, Voice, Energy & Job Intelligence",
        "profile": "Domain AI Specialist & Career Portfolio Builder",
        "question": "How do scientific, real-time voice, and grid AI systems close the loop—and how do you prove these skills to employers?",
        "packages": [
            ("bio-assay-loop", "Lab-in-the-loop candidate ranker tracking assay provenance, uncertainty intervals, and hit-rate feedback."),
            ("voice-turn-latency", "Real-time speech pipeline budgeter modeling VAD, ASR, LLM TTFT, TTS, and barge-in interruption timing."),
            ("grid-forecast-dispatch", "Probabilistic load-forecasting and battery-dispatch optimizer with physical ramp and reserve constraints."),
            ("ats-skill-mapper", "Map raw job postings onto controlled AI capability taxonomies and surface missing portfolio proof areas."),
            ("portfolio-proof-cli", "Aggregate test receipts, benchmarks, and architecture summaries into a verifiable hiring-ready portfolio packet."),
        ],
    },
]


def build_manifest() -> dict[str, Any]:
    projects: list[dict[str, Any]] = []
    pkg_idx = 0
    for track in TRACKS:
        ch_num = track["chapter"]
        ch_slug = track["slug"]
        for pkg_slug, summary in track["packages"]:
            pkg_idx += 1
            mod_name = pkg_slug.replace("-", "_")
            projects.append(
                {
                    "id": f"pkg-{pkg_idx:02d}-{pkg_slug}",
                    "track": "package",
                    "chapter": ch_num,
                    "theme_id": track["theme_id"],
                    "profile": track["profile"],
                    "slug": pkg_slug,
                    "module": mod_name,
                    "summary": summary,
                    "owned_path": f"packages/{pkg_slug}",
                    "branch": f"auto/pkg-{pkg_idx:02d}-{pkg_slug}",
                    "acceptance_cmd": f"PYTHONPATH=packages/{pkg_slug}/src pytest -q packages/{pkg_slug}/tests",
                }
            )
        projects.append(
            {
                "id": f"ch-{ch_num:02d}-{ch_slug}",
                "track": "chapter",
                "chapter": ch_num,
                "theme_id": track["theme_id"],
                "profile": track["profile"],
                "slug": ch_slug,
                "title": track["title"],
                "question": track["question"],
                "summary": f"Sequential plain-language full-lifecycle chapter {ch_num:02d} covering {track['profile']}.",
                "owned_path": f"content/chapters/{ch_slug}",
                "branch": f"auto/ch-{ch_num:02d}-{ch_slug}",
                "acceptance_cmd": f"python3 -c \"import json, pathlib; d=json.loads(pathlib.Path('content/chapters/{ch_slug}/chapter.json').read_text()); assert len(d['beats'])==4 and d['worked_example']\"",
            }
        )

    return {
        "schema_version": "2.0",
        "repo": "ai-engineering-portfolio",
        "batch_size": 10,
        "project_count": len(projects),
        "tracks": {
            "package": sum(1 for p in projects if p["track"] == "package"),
            "chapter": sum(1 for p in projects if p["track"] == "chapter"),
        },
        "projects": projects,
    }


def main() -> int:
    FACTORY_DIR.mkdir(parents=True, exist_ok=True)
    manifest = build_manifest()
    (FACTORY_DIR / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    state_path = FACTORY_DIR / "state.json"
    existing_by_id: dict[str, Any] = {}
    if state_path.exists():
        existing_by_id = json.loads(state_path.read_text(encoding="utf-8")).get("by_id", {})

    by_id: dict[str, Any] = {}
    for p in manifest["projects"]:
        pid = p["id"]
        by_id[pid] = existing_by_id.get(
            pid,
            {"status": "pending", "attempts": 0, "owned_path": p["owned_path"]},
        )

    state = {"batch_size": manifest["batch_size"], "by_id": by_id}
    state_path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Generated factory/manifest.json ({manifest['project_count']} projects: {manifest['tracks']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
