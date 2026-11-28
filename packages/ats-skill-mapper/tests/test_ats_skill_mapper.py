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
