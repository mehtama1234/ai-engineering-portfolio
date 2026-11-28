"""Tests for ats_skill_mapper core logic, edge cases, and CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ats_skill_mapper import (
    CapabilitySpec,
    PortfolioArtifact,
    SkillMapper,
    __version__,
)
from ats_skill_mapper.cli import main as cli_main


def test_section_priority_and_boundary_matching() -> None:
    """Verify section headings assign priorities and prevent false substring hits."""
    posting = """
    About the Role
    We manage large storage volumes and average daily traffic.

    Requirements
    - Build RAG systems with BM25 and vector search.
    - Maintain automated LLM evals and golden datasets.

    Preferred
    - Experience with LoRA fine-tuning.
    """
    mapper = SkillMapper()
    reqs = {req.capability_id: req for req in mapper.extract_requirements(posting)}

    assert "rag_retrieval" in reqs
    assert reqs["rag_retrieval"].priority == "required"
    assert "llm_evals" in reqs
    assert reqs["llm_evals"].priority == "required"
    assert "fine_tuning" in reqs
    assert reqs["fine_tuning"].priority == "preferred"
    assert reqs["rag_retrieval"].weight > reqs["fine_tuning"].weight

    # Ensure 'storage' and 'average' do not falsely trigger 'rag' alone when RAG is absent.
    no_rag_posting = "Requirements\n- Manage cloud storage and average throughput metrics."
    no_rag_reqs = {req.capability_id for req in mapper.extract_requirements(no_rag_posting)}
    assert "rag_retrieval" not in no_rag_reqs
    assert "inference_serving" in no_rag_reqs


def test_portfolio_proof_scoring_and_gap_ranking() -> None:
    """Verify strong, partial, and missing proof statuses and deterministic gap ordering."""
    posting = """
    Requirements
    - Production RAG with hybrid search and reranking.
    - Model serving with vLLM and quantization.
    - Guardrails for prompt injection and PII redaction.
    """
    portfolio = [
        PortfolioArtifact(
            artifact_id="rag-repo",
            title="Hybrid RAG Pipeline",
            summary="Built hybrid search with reranking and recall benchmarks.",
            evidence_types=("retrieval_recall_benchmark", "hybrid_search_pipeline"),
            metrics_documented=True,
            reproducible=True,
        ),
        PortfolioArtifact(
            artifact_id="vllm-notes",
            title="vLLM Serving Prototype",
            summary="Basic vLLM deployment script without load tests.",
            evidence_types=(),
            metrics_documented=False,
            reproducible=False,
        ),
    ]
    mapper = SkillMapper()
    report = mapper.map_posting(posting, portfolio=portfolio, role_title="AI Platform Engineer")

    assert report.role_title == "AI Platform Engineer"
    assert report.total_capabilities_detected == 3

    matches = {m.capability_id: m for m in report.portfolio_matches}
    assert matches["rag_retrieval"].status == "covered"
    assert matches["rag_retrieval"].proof_strength == 1.0
    assert matches["rag_retrieval"].missing_proof_artifacts == ("chunking_ablation_study",)

    assert matches["inference_serving"].status == "partial"
    assert matches["inference_serving"].proof_strength == 0.45

    assert matches["safety_guardrails"].status == "missing"
    assert matches["safety_guardrails"].proof_strength == 0.0

    # Safety guardrails (missing) should rank above inference_serving (partial) in gaps.
    gap_ids = [g.capability_id for g in report.missing_proof_areas]
    assert gap_ids == ["safety_guardrails", "inference_serving"]
    assert 0.0 < report.weighted_coverage_score < 1.0


def test_validation_and_edge_cases() -> None:
    """Verify invalid taxonomy definitions and empty postings raise ValueError."""
    mapper = SkillMapper()
    with pytest.raises(ValueError, match="non-empty"):
        mapper.extract_requirements("   \n  ")

    with pytest.raises(ValueError, match="at least one"):
        SkillMapper(taxonomy=())

    dup_spec = CapabilitySpec(
        capability_id="custom_cap",
        name="Custom",
        category="Custom",
        canonical_terms=("custom term",),
        required_proof_artifacts=("custom_proof",),
    )
    with pytest.raises(ValueError, match="duplicate"):
        SkillMapper(taxonomy=(dup_spec, dup_spec))

    # Posting with no known taxonomy terms still returns a clean zero-capability report.
    report = mapper.map_posting("Requirements\n- Manage office snacks and event scheduling.")
    assert report.total_capabilities_detected == 0
    assert report.weighted_coverage_score == 0.0
    assert report.readiness_band == "significant_gap"
    assert report.missing_proof_areas == ()


def test_cli_demo_and_file_inputs(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Verify CLI --demo, --taxonomy, and file-based execution produce valid JSON."""
    assert __version__ == "0.1.0"

    exit_code = cli_main(["--demo", "--compact"])
    assert exit_code == 0
    demo_data = json.loads(capsys.readouterr().out)
    assert demo_data["role_title"] == "Senior Applied AI Engineer"
    assert demo_data["total_capabilities_detected"] >= 5
    assert len(demo_data["missing_proof_areas"]) >= 1

    tax_exit = cli_main(["--taxonomy"])
    assert tax_exit == 0
    tax_data = json.loads(capsys.readouterr().out)
    assert isinstance(tax_data, list) and len(tax_data) >= 8

    posting_file = tmp_path / "job.txt"
    posting_file.write_text("Requirements\n- Build LLM evals with golden datasets.", encoding="utf-8")
    portfolio_file = tmp_path / "portfolio.json"
    portfolio_file.write_text(
        json.dumps(
            [
                {
                    "artifact_id": "eval-suite",
                    "title": "Golden Dataset Eval Harness",
                    "summary": "Automated LLM evals with regression tracking.",
                    "evidence_types": ["golden_eval_dataset", "automated_eval_harness"],
                    "metrics_documented": True,
                    "reproducible": True,
                }
            ]
        ),
        encoding="utf-8",
    )

    file_exit = cli_main(
        [
            "--posting",
            str(posting_file),
            "--portfolio",
            str(portfolio_file),
            "--role-title",
            "Eval Engineer",
        ]
    )
    assert file_exit == 0
    file_data = json.loads(capsys.readouterr().out)
    assert file_data["role_title"] == "Eval Engineer"
    assert file_data["readiness_band"] == "strong_match"
    assert file_data["weighted_coverage_score"] == 1.0
    assert file_data["missing_proof_areas"] == []


def test_skill_gap_diff_against_owned_packages() -> None:
    """Verify skill-gap diff maps OwnedPackage objects and raw slugs, surfacing unused packages."""
    from ats_skill_mapper import (
        OwnedPackage,
        diff_owned_packages_against_posting,
    )

    posting = """
    Requirements
    - Build RAG pipelines with BM25, embeddings, and reranking.
    - Design automated LLM evals with golden datasets and regression testing.
    - Production guardrails for prompt injection and PII redaction.
    Preferred
    - Model serving with vLLM and P95 latency tuning.
    """
    owned = [
        OwnedPackage(
            package_id="eval-harness-kit",
            name="Automated LLM Eval Harness",
            summary="Golden dataset regression harness with LLM-as-a-judge checks.",
            capabilities=("llm_evals",),
            evidence_types=("golden_eval_dataset", "automated_eval_harness"),
            metrics_documented=True,
            reproducible=True,
        ),
        "hybrid-rag-bm25",
        "hybrid-rag-bm25",  # duplicate slug should be deduplicated
        "unused-distributed-slurm-tool",
    ]
    diff = diff_owned_packages_against_posting(posting, owned_packages=owned, role_title="Applied AI")

    assert diff.role_title == "Applied AI"
    assert diff.total_capabilities_detected == 4
    assert diff.covered_count == 2
    assert diff.missing_count == 2
    assert "unused-distributed-slurm-tool" in diff.unused_packages
    assert "eval-harness-kit" not in diff.unused_packages
    assert len(diff.owned_package_ids) == 3

    by_id = {entry.capability_id: entry for entry in diff.entries}
    assert by_id["llm_evals"].status == "covered"
    assert by_id["rag_retrieval"].status == "covered"
    assert by_id["safety_guardrails"].status == "missing"
    assert by_id["inference_serving"].status == "missing"
    # Required missing gap must rank ahead of preferred missing gap.
    assert diff.entries[0].capability_id == "safety_guardrails"

    with pytest.raises(ValueError, match="package_id"):
        OwnedPackage(package_id="   ", name="Invalid")


def test_four_week_study_and_build_plan() -> None:
    """Verify 4-week plan respects weekly hour caps, orders by gap urgency, and handles zero gaps."""
    from ats_skill_mapper import (
        diff_owned_packages_against_posting,
        generate_four_week_plan,
    )

    posting = """
    Requirements
    - Automated LLM evals with golden datasets and regression testing.
    - Model serving using vLLM, quantization, and P95 latency optimization.
    - Guardrails for prompt injection and PII redaction.
    Preferred
    - LoRA fine-tuning and DPO.
    """
    diff = diff_owned_packages_against_posting(posting, owned_packages=(), role_title="AI Infra Engineer")
    plan = generate_four_week_plan(diff, hours_per_week=10.0)

    assert plan.role_title == "AI Infra Engineer"
    assert len(plan.weeks) == 4
    assert [w.week_number for w in plan.weeks] == [1, 2, 3, 4]
    assert all(w.total_hours <= 10.0 for w in plan.weeks)
    assert plan.projected_coverage_score > plan.current_coverage_score
    # First scheduled task must be a required capability gap.
    assert plan.weeks[0].tasks[0].priority == "required"

    # Zero-gap candidate still receives a complete 4-week hardening plan.
    covered_posting = "Requirements\n- Build LLM evals with golden datasets."
    covered_diff = diff_owned_packages_against_posting(
        covered_posting,
        owned_packages=("llm_evals",),
        role_title="Eval Lead",
    )
    assert covered_diff.missing_count == 0
    zero_gap_plan = generate_four_week_plan(covered_diff, hours_per_week=8.0)
    assert len(zero_gap_plan.weeks) == 4
    assert all(len(w.tasks) >= 1 for w in zero_gap_plan.weeks)

    with pytest.raises(ValueError, match="hours_per_week"):
        generate_four_week_plan(diff, hours_per_week=0.0)


def test_company_comparison_matrix_and_leverage_gaps() -> None:
    """Verify multi-company comparison matrix ranking, shared requirements, and edge validation."""
    from ats_skill_mapper import (
        CompanyRoleSpec,
        build_company_comparison_matrix,
        default_company_comparison_demo,
    )

    companies, owned_packages = default_company_comparison_demo()
    matrix = build_company_comparison_matrix(companies, owned_packages=owned_packages)

    assert len(matrix.companies_ranked) == 3
    scores = [row.weighted_coverage_score for row in matrix.companies_ranked]
    assert scores == sorted(scores, reverse=True)
    # All 3 demo companies require llm_evals, and candidate lacks it -> highest leverage gap.
    assert "llm_evals" in matrix.shared_required_capabilities
    assert matrix.highest_leverage_gaps[0]["capability_id"] == "llm_evals"
    assert matrix.highest_leverage_gaps[0]["affected_company_count"] == 3

    md_table = matrix.to_markdown_table()
    assert "| Company | Role | Coverage | Band |" in md_table
    assert "Enterprise Search Co" in md_table

    with pytest.raises(ValueError, match="at least one"):
        build_company_comparison_matrix(())

    dup_spec = CompanyRoleSpec(
        company="Acme AI",
        role_title="ML Engineer",
        job_posting="Requirements\n- Build RAG pipelines.",
    )
    with pytest.raises(ValueError, match="duplicate"):
        build_company_comparison_matrix((dup_spec, dup_spec))


def test_cli_bench_and_extended_modes(capsys: pytest.CaptureFixture[str]) -> None:
    """Verify CLI --bench determinism/speed and extended --owned-packages, --study-plan, --compare-companies."""
    exit_1 = cli_main(["--bench", "--compact"])
    assert exit_1 == 0
    receipt_1 = json.loads(capsys.readouterr().out)
    assert receipt_1["benchmark"] == "ats_skill_mapper_scale_stress"
    assert receipt_1["timings_ms"]["total_ms"] <= 200.0
    assert receipt_1["verification"]["plans_generated"] == 8
    assert receipt_1["verification"]["matrix_companies"] == 6

    exit_2 = cli_main(["--bench", "--compact"])
    assert exit_2 == 0
    receipt_2 = json.loads(capsys.readouterr().out)
    assert receipt_1["verification"]["deterministic_checksum"] == receipt_2["verification"]["deterministic_checksum"]

    plan_exit = cli_main(
        [
            "--demo",
            "--owned-packages",
            "hybrid-rag-bm25,tool-calling-agent",
            "--study-plan",
            "--hours-per-week",
            "10",
            "--compact",
        ]
    )
    assert plan_exit == 0
    plan_data = json.loads(capsys.readouterr().out)
    assert len(plan_data["weeks"]) == 4

    cmp_exit = cli_main(["--compare-companies", "demo", "--compact"])
    assert cmp_exit == 0
    cmp_data = json.loads(capsys.readouterr().out)
    assert len(cmp_data["companies_ranked"]) == 3
    assert len(cmp_data["highest_leverage_gaps"]) >= 1
