from __future__ import annotations

from pathlib import Path

from ai_jobs.resume_tailor import tailor_resume
from experiments.live_benchmark_lab import run_live_benchmark
from labs.grade import LABS, grade_lab, verify_all

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_all_10_debugging_labs_verify():
    assert verify_all() == 0
    assert len(LABS) == 10
    for spec in LABS:
        ok_b, reasons_b = grade_lab(spec.lab_id, spec.broken)
        ok_s, reasons_s = grade_lab(spec.lab_id, spec.solution)
        assert not ok_b and len(reasons_b) >= 1
        assert ok_s and reasons_s == []
        assert (REPO_ROOT / "labs" / spec.lab_id / "README.md").exists()


def test_resume_tailor_generates_verified_bullets():
    out = tailor_resume(
        "AI Evaluation & Observability Engineer",
        "Own offline evaluation harnesses, tracing, telemetry, benchmarks, and drift monitoring.",
    )
    assert out["primary_theme"]["id"] == "T01"
    assert len(out["matched_packages"]) >= 1
    assert len(out["verified_resume_bullets"]) == 3
    assert "workbench.html" in out["showcase_links"]["workbench"]


def test_live_benchmark_includes_pareto_matrix():
    res = run_live_benchmark(mode="local-server")
    assert len(res["pareto_matrix"]) == 3
    assert res["pareto_matrix"][0]["profile"] == "fast-small-fp8"


def test_release_and_docker_artifacts_exist():
    for rel in (
        "Dockerfile",
        "compose.yaml",
        ".github/workflows/weekly-pulse.yml",
        ".github/workflows/release-packages.yml",
        "src/ai_jobs/workbench_server.py",
        "site/interview.html",
    ):
        assert (REPO_ROOT / rel).exists(), f"Missing {rel}"
