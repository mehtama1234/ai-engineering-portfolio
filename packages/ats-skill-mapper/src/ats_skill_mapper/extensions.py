"""Production extensions for ats_skill_mapper.

Provides:
- Skill-gap diff against a candidate's owned package list.
- Ranked 4-week study & build plan generator per target role.
- Multi-company comparison matrix with cross-company leverage ranking.
- Deterministic scale/stress benchmark with JSON receipts.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass
from typing import Any, Iterable, Sequence

from .core import (
    DEFAULT_TAXONOMY,
    CapabilitySpec,
    GapRecommendation,
    MappingReport,
    PortfolioArtifact,
    SkillMapper,
)

_PRIORITY_ORDER: dict[str, int] = {
    "required": 0,
    "mentioned": 1,
    "preferred": 2,
}

_CAPABILITY_STUDY_TEMPLATES: dict[str, dict[str, str]] = {
    "llm_evals": {
        "study_focus": "Golden dataset design, LLM-as-a-judge calibration, and inter-rater agreement metrics.",
        "build_deliverable": "Automated regression eval harness with stratified golden fixtures and error taxonomy JSON.",
        "verification_criteria": "Deterministic eval CLI exits 0, reports pass@1 and failure-bucket deltas across prompt versions.",
    },
    "rag_retrieval": {
        "study_focus": "BM25 + dense hybrid fusion (RRF), chunking tradeoffs, and cross-encoder reranking.",
        "build_deliverable": "Reproducible hybrid search pipeline with recall@k and MRR chunking ablation benchmark.",
        "verification_criteria": "Benchmark table documents recall@5, MRR, and latency across >=3 chunk sizes.",
    },
    "agent_orchestration": {
        "study_focus": "Bounded step state machines, tool-call schema validation, and idempotent retry/recovery.",
        "build_deliverable": "Deterministic tool-calling controller with structured trace logs and fault-injection tests.",
        "verification_criteria": "Test suite covers tool timeouts, malformed arguments, and max-step termination without loops.",
    },
    "inference_serving": {
        "study_focus": "Continuous batching, KV-cache memory sizing, quantization accuracy tradeoffs, and P95/P99 latency.",
        "build_deliverable": "Serving load-test harness capturing throughput (tok/s), TTFT, and quantization quality deltas.",
        "verification_criteria": "Reproducible load profile reports P50/P95 latency and throughput under concurrent request sweeps.",
    },
    "fine_tuning": {
        "study_focus": "SFT vs LoRA/QLoRA rank selection, DPO preference pairs, and catastrophic forgetting checks.",
        "build_deliverable": "Versioned training data recipe, reproducible config, and base-vs-tuned evaluation delta report.",
        "verification_criteria": "Eval receipt shows statistically meaningful gain over base model with no regression on control slice.",
    },
    "safety_guardrails": {
        "study_focus": "Prompt injection patterns, jailbreak defense-in-depth, PII redaction, and precision/recall tradeoffs.",
        "build_deliverable": "Adversarial test suite and configurable guardrail policy filter with false-positive audit.",
        "verification_criteria": "Adversarial suite reports block rate, false-positive rate on benign prompts, and latency overhead.",
    },
    "structured_prompting": {
        "study_focus": "JSON schema constrained decoding, prompt versioning, and deterministic output validation.",
        "build_deliverable": "Schema-adherence benchmark harness and prompt-version diff evaluator.",
        "verification_criteria": "100% schema validation pass rate on golden test cases with recorded diff receipts.",
    },
    "data_curation": {
        "study_focus": "MinHash/SimHash deduplication, PII scrubbing, synthetic data filtering, and dataset lineage.",
        "build_deliverable": "Deterministic deduplication and quality-audit pipeline emitting a dataset lineage manifest.",
        "verification_criteria": "Pipeline outputs duplicate removal rate, contamination checks, and SHA-256 dataset manifest.",
    },
    "observability_cost": {
        "study_focus": "Token accounting, prompt-cache hit rates, tiered model routing, and cost-latency Pareto frontiers.",
        "build_deliverable": "Telemetry trace collector and model-routing simulator with cost-vs-quality Pareto report.",
        "verification_criteria": "Simulation receipts quantify $/1k requests, cache savings, and P95 latency per routing tier.",
    },
    "distributed_training": {
        "study_focus": "FSDP/DeepSpeed sharding strategies, activation checkpointing, NCCL collectives, and fault recovery.",
        "build_deliverable": "Scaling-efficiency profiler and automated checkpoint-recovery verification script.",
        "verification_criteria": "Profile records throughput scaling efficiency and verifies clean restart from mid-epoch checkpoint.",
    },
}


def _slugify(value: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return slug


@dataclass(frozen=True)
class OwnedPackage:
    """Represents a standalone package owned by a candidate."""

    package_id: str
    name: str
    summary: str = ""
    capabilities: tuple[str, ...] = ()
    evidence_types: tuple[str, ...] = ()
    metrics_documented: bool = True
    reproducible: bool = True

    def __post_init__(self) -> None:
        if not self.package_id or not self.package_id.strip():
            raise ValueError("package_id must be a non-empty string")
        if not self.name or not self.name.strip():
            raise ValueError("name must be a non-empty string")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> OwnedPackage:
        pkg_id = str(data["package_id"])
        name = str(data.get("name") or pkg_id.replace("-", " ").replace("_", " ").title())
        return cls(
            package_id=pkg_id,
            name=name,
            summary=str(data.get("summary", "")),
            capabilities=tuple(str(item) for item in data.get("capabilities", ())),
            evidence_types=tuple(str(item) for item in data.get("evidence_types", ())),
            metrics_documented=bool(data.get("metrics_documented", True)),
            reproducible=bool(data.get("reproducible", True)),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "package_id": self.package_id,
            "name": self.name,
            "summary": self.summary,
            "capabilities": list(self.capabilities),
            "evidence_types": list(self.evidence_types),
            "metrics_documented": self.metrics_documented,
            "reproducible": self.reproducible,
        }


@dataclass(frozen=True)
class SkillGapDiffEntry:
    """Per-capability diff between a job posting requirement and owned packages."""

    capability_id: str
    capability_name: str
    priority: str
    weight: float
    status: str
    proof_strength: float
    gap_score: float
    covering_packages: tuple[str, ...]
    missing_proof_artifacts: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "capability_id": self.capability_id,
            "capability_name": self.capability_name,
            "priority": self.priority,
            "weight": self.weight,
            "status": self.status,
            "proof_strength": self.proof_strength,
            "gap_score": self.gap_score,
            "covering_packages": list(self.covering_packages),
            "missing_proof_artifacts": list(self.missing_proof_artifacts),
        }


@dataclass(frozen=True)
class SkillGapDiffReport:
    """Structured skill-gap diff against a candidate's owned package list."""

    role_title: str
    owned_package_ids: tuple[str, ...]
    total_capabilities_detected: int
    covered_count: int
    partial_count: int
    missing_count: int
    weighted_coverage_score: float
    required_coverage_score: float
    readiness_band: str
    entries: tuple[SkillGapDiffEntry, ...]
    unused_packages: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "role_title": self.role_title,
            "owned_package_ids": list(self.owned_package_ids),
            "total_capabilities_detected": self.total_capabilities_detected,
            "covered_count": self.covered_count,
            "partial_count": self.partial_count,
            "missing_count": self.missing_count,
            "weighted_coverage_score": self.weighted_coverage_score,
            "required_coverage_score": self.required_coverage_score,
            "readiness_band": self.readiness_band,
            "entries": [entry.to_dict() for entry in self.entries],
            "unused_packages": list(self.unused_packages),
        }


def owned_packages_to_artifacts(
    owned_packages: Sequence[OwnedPackage | str],
    taxonomy: Sequence[CapabilitySpec] = DEFAULT_TAXONOMY,
) -> tuple[PortfolioArtifact, ...]:
    """Convert OwnedPackage objects or raw package slugs into PortfolioArtifacts."""
    spec_by_id = {spec.capability_id: spec for spec in taxonomy}
    artifacts: list[PortfolioArtifact] = []
    seen_ids: set[str] = set()

    for item in owned_packages:
        if isinstance(item, str):
            raw = item.strip()
            if not raw:
                continue
            pkg_id = _slugify(raw)
            if not pkg_id or pkg_id in seen_ids:
                continue
            seen_ids.add(pkg_id)
            normalized_key = raw.strip().lower().replace("-", "_")
            title = raw.replace("-", " ").replace("_", " ").strip()
            summary_parts = [title]
            evidence_types: list[str] = []

            if normalized_key in spec_by_id:
                spec = spec_by_id[normalized_key]
                summary_parts.extend(spec.canonical_terms[:3])
                evidence_types.extend(spec.required_proof_artifacts[:1])
            else:
                # Expand partial token matches for concise package slugs like "vllm-bench" or "rag-eval"
                tokens = set(re.split(r"[^a-z0-9]+", raw.lower()))
                for spec in taxonomy:
                    for term in spec.canonical_terms:
                        term_tokens = set(re.split(r"[^a-z0-9]+", term.lower()))
                        if term_tokens and term_tokens.issubset(tokens):
                            summary_parts.append(term)
                            break

            artifacts.append(
                PortfolioArtifact(
                    artifact_id=pkg_id,
                    title=title,
                    summary=" | ".join(dict.fromkeys(summary_parts)),
                    evidence_types=tuple(dict.fromkeys(evidence_types)),
                    metrics_documented=True,
                    reproducible=True,
                )
            )
        elif isinstance(item, OwnedPackage):
            if item.package_id in seen_ids:
                continue
            seen_ids.add(item.package_id)
            summary_parts = [item.summary] if item.summary else []
            evidence_types = list(item.evidence_types)
            for cap in item.capabilities:
                cap_norm = cap.strip().lower().replace("-", "_")
                if cap_norm in spec_by_id:
                    spec = spec_by_id[cap_norm]
                    summary_parts.append(spec.canonical_terms[0])
                    if not evidence_types and spec.required_proof_artifacts:
                        evidence_types.append(spec.required_proof_artifacts[0])
                elif cap.strip():
                    summary_parts.append(cap.strip())

            artifacts.append(
                PortfolioArtifact(
                    artifact_id=item.package_id,
                    title=item.name,
                    summary=" | ".join(part for part in dict.fromkeys(summary_parts) if part),
                    evidence_types=tuple(dict.fromkeys(evidence_types)),
                    metrics_documented=item.metrics_documented,
                    reproducible=item.reproducible,
                )
            )
        else:
            raise TypeError(f"Expected OwnedPackage or str, got {type(item).__name__}")

    return tuple(artifacts)


def diff_owned_packages_against_posting(
    job_posting: str,
    owned_packages: Sequence[OwnedPackage | str],
    role_title: str = "Unspecified AI Role",
    mapper: SkillMapper | None = None,
) -> SkillGapDiffReport:
    """Compute a deterministic skill-gap diff between a job posting and owned packages."""
    active_mapper = mapper or SkillMapper()
    artifacts = owned_packages_to_artifacts(owned_packages, taxonomy=active_mapper.taxonomy)
    report = active_mapper.map_posting(job_posting, portfolio=artifacts, role_title=role_title)

    match_by_id = {m.capability_id: m for m in report.portfolio_matches}
    entries: list[SkillGapDiffEntry] = []
    used_packages: set[str] = set()
    covered_count = 0
    partial_count = 0
    missing_count = 0

    for req in report.requirements:
        match = match_by_id[req.capability_id]
        used_packages.update(match.matched_artifact_ids)
        gap_score = round(req.weight * (1.0 - match.proof_strength), 4)
        if match.status == "covered":
            covered_count += 1
        elif match.status == "partial":
            partial_count += 1
        else:
            missing_count += 1

        entries.append(
            SkillGapDiffEntry(
                capability_id=req.capability_id,
                capability_name=req.capability_name,
                priority=req.priority,
                weight=req.weight,
                status=match.status,
                proof_strength=match.proof_strength,
                gap_score=gap_score,
                covering_packages=match.matched_artifact_ids,
                missing_proof_artifacts=match.missing_proof_artifacts,
            )
        )

    entries.sort(key=lambda e: (-e.gap_score, -e.weight, e.capability_id))
    owned_ids = tuple(a.artifact_id for a in artifacts)
    unused_packages = tuple(pkg_id for pkg_id in owned_ids if pkg_id not in used_packages)

    return SkillGapDiffReport(
        role_title=report.role_title,
        owned_package_ids=owned_ids,
        total_capabilities_detected=report.total_capabilities_detected,
        covered_count=covered_count,
        partial_count=partial_count,
        missing_count=missing_count,
        weighted_coverage_score=report.weighted_coverage_score,
        required_coverage_score=report.required_coverage_score,
        readiness_band=report.readiness_band,
        entries=tuple(entries),
        unused_packages=unused_packages,
    )


@dataclass(frozen=True)
class StudyTask:
    """A concrete study and build task inside a weekly execution plan."""

    task_id: str
    capability_id: str
    capability_name: str
    priority: str
    gap_score: float
    action_type: str
    study_focus: str
    build_deliverable: str
    verification_criteria: str
    target_artifacts: tuple[str, ...]
    estimated_hours: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "capability_id": self.capability_id,
            "capability_name": self.capability_name,
            "priority": self.priority,
            "gap_score": self.gap_score,
            "action_type": self.action_type,
            "study_focus": self.study_focus,
            "build_deliverable": self.build_deliverable,
            "verification_criteria": self.verification_criteria,
            "target_artifacts": list(self.target_artifacts),
            "estimated_hours": self.estimated_hours,
        }


@dataclass(frozen=True)
class WeeklyPlan:
    """One week of the 4-week study & build plan."""

    week_number: int
    theme: str
    total_hours: float
    tasks: tuple[StudyTask, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "week_number": self.week_number,
            "theme": self.theme,
            "total_hours": self.total_hours,
            "tasks": [task.to_dict() for task in self.tasks],
        }


@dataclass(frozen=True)
class FourWeekPlan:
    """Ranked 4-week study & build plan tailored to a target role."""

    role_title: str
    readiness_band: str
    current_coverage_score: float
    projected_coverage_score: float
    hours_per_week: float
    total_planned_hours: float
    weeks: tuple[WeeklyPlan, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "role_title": self.role_title,
            "readiness_band": self.readiness_band,
            "current_coverage_score": self.current_coverage_score,
            "projected_coverage_score": self.projected_coverage_score,
            "hours_per_week": self.hours_per_week,
            "total_planned_hours": self.total_planned_hours,
            "weeks": [week.to_dict() for week in self.weeks],
        }


_WEEK_THEMES: tuple[str, str, str, str] = (
    "Week 1: Critical Required Foundations",
    "Week 2: Core Production Proof & Benchmarks",
    "Week 3: Depth, Edge Cases & Reliability",
    "Week 4: Integration, Receipts & Interview Packaging",
)


def _build_task_for_gap(
    gap: GapRecommendation,
    task_index: int,
    hours_cap: float,
    action_type: str = "close_gap",
) -> StudyTask:
    template = _CAPABILITY_STUDY_TEMPLATES.get(gap.capability_id)
    if template is not None:
        study_focus = template["study_focus"]
        build_deliverable = template["build_deliverable"]
        verification_criteria = template["verification_criteria"]
    else:
        artifacts_str = ", ".join(gap.recommended_artifacts) or "reproducible_benchmark"
        study_focus = f"Core architecture, failure modes, and measurement tradeoffs for {gap.capability_name}."
        build_deliverable = f"Standalone reproducible package delivering: {artifacts_str}."
        verification_criteria = "Deterministic pytest suite passes 100% with reproducible JSON benchmark receipts."

    base_hours = 6.0 if gap.priority == "required" else (4.5 if gap.priority == "mentioned" else 3.5)
    estimated_hours = round(min(base_hours, hours_cap), 2)

    return StudyTask(
        task_id=f"T{task_index:02d}-{gap.capability_id}",
        capability_id=gap.capability_id,
        capability_name=gap.capability_name,
        priority=gap.priority,
        gap_score=gap.gap_score,
        action_type=action_type,
        study_focus=study_focus,
        build_deliverable=build_deliverable,
        verification_criteria=verification_criteria,
        target_artifacts=gap.recommended_artifacts,
        estimated_hours=estimated_hours,
    )


def generate_four_week_plan(
    report: MappingReport | SkillGapDiffReport,
    hours_per_week: float = 12.0,
) -> FourWeekPlan:
    """Generate a ranked, deterministic 4-week study & build plan for a target role."""
    if hours_per_week <= 0:
        raise ValueError("hours_per_week must be > 0")

    gaps: list[GapRecommendation] = []
    total_req_weight = 0.0

    if isinstance(report, MappingReport):
        gaps = list(report.missing_proof_areas)
        total_req_weight = sum(req.weight for req in report.requirements)
        role_title = report.role_title
        readiness_band = report.readiness_band
        current_cov = report.weighted_coverage_score
    elif isinstance(report, SkillGapDiffReport):
        for entry in report.entries:
            total_req_weight += entry.weight
            if entry.status != "covered":
                gaps.append(
                    GapRecommendation(
                        capability_id=entry.capability_id,
                        capability_name=entry.capability_name,
                        priority=entry.priority,
                        gap_score=entry.gap_score,
                        recommended_artifacts=entry.missing_proof_artifacts,
                        rationale=f"Status is {entry.status} with proof strength {entry.proof_strength:.2f}.",
                    )
                )
        role_title = report.role_title
        readiness_band = report.readiness_band
        current_cov = report.weighted_coverage_score
    else:
        raise TypeError("report must be a MappingReport or SkillGapDiffReport")

    gaps.sort(key=lambda g: (-g.gap_score, _PRIORITY_ORDER.get(g.priority, 99), g.capability_id))

    week_buckets: list[list[StudyTask]] = [[], [], [], []]
    week_hours: list[float] = [0.0, 0.0, 0.0, 0.0]
    task_counter = 1
    addressed_gap_score = 0.0

    # Place ranked gaps into weeks 1..4 respecting hours_per_week budget.
    for gap in gaps:
        task = _build_task_for_gap(gap, task_counter, hours_cap=hours_per_week)
        placed = False
        for week_idx in range(4):
            if week_hours[week_idx] + task.estimated_hours <= hours_per_week + 1e-9:
                week_buckets[week_idx].append(task)
                week_hours[week_idx] = round(week_hours[week_idx] + task.estimated_hours, 2)
                addressed_gap_score += gap.gap_score
                task_counter += 1
                placed = True
                break
        if not placed:
            # All 4 weeks are at capacity; stop adding lower-ranked gaps.
            break

    # Populate any remaining empty weeks with hardening & interview-readiness deliverables
    # so the 4-week schedule is always complete and actionable.
    fallback_specs: tuple[tuple[str, str, str, str, tuple[str, ...]], ...] = (
        (
            "portfolio_hardening",
            "Reproducibility & CI Hardening",
            "Deterministic test fixtures, edge-case coverage, and zero-dependency CLI ergonomics.",
            "Add adversarial test cases and reproducible CLI benchmark receipts to top portfolio repos.",
            ("deterministic_test_suite", "cli_benchmark_receipts"),
        ),
        (
            "ablation_metrics",
            "Quantitative Ablation & Tradeoff Receipts",
            "Latency-quality-cost Pareto analysis and documented baseline-vs-improved deltas.",
            "Publish reproducible ablation tables comparing baseline vs optimized configurations.",
            ("ablation_benchmark_table", "pareto_tradeoff_report"),
        ),
        (
            "system_design_prep",
            "Role-Targeted System Design & Failure-Mode Drill",
            "End-to-end architecture walkthroughs, bottleneck analysis, and production incident playbooks.",
            "Write 2 concise architecture decision records (ADRs) mapped directly to role requirements.",
            ("architecture_decision_record", "failure_mode_runbook"),
        ),
        (
            "interview_packaging",
            "End-to-End Integration & Interview Walkthrough",
            "3-minute artifact demos, metric storytelling, and live code walkthrough preparation.",
            "Package top 3 role-aligned repos with reproducible quickstart commands and summary scorecards.",
            ("portfolio_scorecard", "reproducible_quickstart"),
        ),
    )

    for week_idx in range(4):
        if not week_buckets[week_idx]:
            cap_id, cap_name, focus, deliverable, artifacts = fallback_specs[week_idx]
            hours = round(min(4.0, hours_per_week), 2)
            week_buckets[week_idx].append(
                StudyTask(
                    task_id=f"T{task_counter:02d}-{cap_id}",
                    capability_id=cap_id,
                    capability_name=cap_name,
                    priority="preferred",
                    gap_score=0.0,
                    action_type="hardening",
                    study_focus=focus,
                    build_deliverable=deliverable,
                    verification_criteria="All tests pass and README documents reproducible commands and measured metrics.",
                    target_artifacts=artifacts,
                    estimated_hours=hours,
                )
            )
            week_hours[week_idx] = hours
            task_counter += 1

    if total_req_weight > 0 and addressed_gap_score > 0:
        # Assume closing a scheduled gap raises its proof strength by 85% of the remaining gap.
        projected_cov = round(min(1.0, current_cov + (0.85 * addressed_gap_score / total_req_weight)), 4)
    else:
        projected_cov = current_cov

    weeks = tuple(
        WeeklyPlan(
            week_number=idx + 1,
            theme=_WEEK_THEMES[idx],
            total_hours=week_hours[idx],
            tasks=tuple(week_buckets[idx]),
        )
        for idx in range(4)
    )

    return FourWeekPlan(
        role_title=role_title,
        readiness_band=readiness_band,
        current_coverage_score=current_cov,
        projected_coverage_score=projected_cov,
        hours_per_week=round(hours_per_week, 2),
        total_planned_hours=round(sum(week_hours), 2),
        weeks=weeks,
    )


@dataclass(frozen=True)
class CompanyRoleSpec:
    """A target company + role job posting for multi-company comparison."""

    company: str
    role_title: str
    job_posting: str

    def __post_init__(self) -> None:
        if not self.company or not self.company.strip():
            raise ValueError("company must be a non-empty string")
        if not self.role_title or not self.role_title.strip():
            raise ValueError("role_title must be a non-empty string")
        if not self.job_posting or not self.job_posting.strip():
            raise ValueError("job_posting must be a non-empty string")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> CompanyRoleSpec:
        return cls(
            company=str(data["company"]),
            role_title=str(data["role_title"]),
            job_posting=str(data["job_posting"]),
        )


@dataclass(frozen=True)
class CompanyComparisonRow:
    """Per-company coverage and capability status row in a comparison matrix."""

    company: str
    role_title: str
    weighted_coverage_score: float
    required_coverage_score: float
    readiness_band: str
    total_capabilities_detected: int
    covered_capabilities: tuple[str, ...]
    missing_capabilities: tuple[str, ...]
    top_gap_capability: str | None
    top_gap_score: float
    capability_status: dict[str, str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "company": self.company,
            "role_title": self.role_title,
            "weighted_coverage_score": self.weighted_coverage_score,
            "required_coverage_score": self.required_coverage_score,
            "readiness_band": self.readiness_band,
            "total_capabilities_detected": self.total_capabilities_detected,
            "covered_capabilities": list(self.covered_capabilities),
            "missing_capabilities": list(self.missing_capabilities),
            "top_gap_capability": self.top_gap_capability,
            "top_gap_score": self.top_gap_score,
            "capability_status": dict(self.capability_status),
        }


@dataclass(frozen=True)
class CompanyComparisonMatrix:
    """Cross-company comparison matrix with shared requirements and leverage gaps."""

    companies_ranked: tuple[CompanyComparisonRow, ...]
    capability_columns: tuple[str, ...]
    shared_required_capabilities: tuple[str, ...]
    highest_leverage_gaps: tuple[dict[str, Any], ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "companies_ranked": [row.to_dict() for row in self.companies_ranked],
            "capability_columns": list(self.capability_columns),
            "shared_required_capabilities": list(self.shared_required_capabilities),
            "highest_leverage_gaps": [dict(item) for item in self.highest_leverage_gaps],
        }

    def to_markdown_table(self) -> str:
        """Render a concise Markdown comparison table across companies and capabilities."""
        headers = ["Company", "Role", "Coverage", "Band", *self.capability_columns]
        lines = [
            "| " + " | ".join(headers) + " |",
            "| " + " | ".join("---" for _ in headers) + " |",
        ]
        for row in self.companies_ranked:
            cells = [
                row.company,
                row.role_title,
                f"{row.weighted_coverage_score:.2f}",
                row.readiness_band,
                *(row.capability_status.get(col, "not_requested") for col in self.capability_columns),
            ]
            lines.append("| " + " | ".join(cells) + " |")
        return "\n".join(lines)


def build_company_comparison_matrix(
    company_roles: Sequence[CompanyRoleSpec],
    owned_packages: Sequence[OwnedPackage | str] = (),
    portfolio: Iterable[PortfolioArtifact] = (),
    mapper: SkillMapper | None = None,
) -> CompanyComparisonMatrix:
    """Compare candidate readiness across multiple companies and rank highest-leverage gaps."""
    if not company_roles:
        raise ValueError("company_roles must contain at least one CompanyRoleSpec")

    active_mapper = mapper or SkillMapper()
    pkg_artifacts = owned_packages_to_artifacts(owned_packages, taxonomy=active_mapper.taxonomy)
    combined_portfolio = tuple(pkg_artifacts) + tuple(portfolio)

    seen_keys: set[tuple[str, str]] = set()
    reports: list[tuple[CompanyRoleSpec, MappingReport]] = []
    all_caps: set[str] = set()
    required_sets: list[set[str]] = []

    for spec in company_roles:
        key = (spec.company.strip().lower(), spec.role_title.strip().lower())
        if key in seen_keys:
            raise ValueError(f"duplicate company/role entry: {spec.company} - {spec.role_title}")
        seen_keys.add(key)
        report = active_mapper.map_posting(
            spec.job_posting,
            portfolio=combined_portfolio,
            role_title=spec.role_title,
        )
        reports.append((spec, report))
        all_caps.update(req.capability_id for req in report.requirements)
        required_sets.append(
            {req.capability_id for req in report.requirements if req.priority == "required"}
        )

    capability_columns = tuple(sorted(all_caps))
    shared_required = tuple(sorted(set.intersection(*required_sets))) if required_sets else ()

    gap_company_counts: dict[str, int] = {}
    gap_total_scores: dict[str, float] = {}
    gap_companies_list: dict[str, list[str]] = {}

    rows: list[CompanyComparisonRow] = []
    for spec, report in reports:
        match_by_id = {m.capability_id: m for m in report.portfolio_matches}
        cap_status: dict[str, str] = {}
        covered_caps: list[str] = []
        missing_caps: list[str] = []

        for cap_id in capability_columns:
            match = match_by_id.get(cap_id)
            if match is None:
                cap_status[cap_id] = "not_requested"
            else:
                cap_status[cap_id] = match.status
                if match.status == "covered":
                    covered_caps.append(cap_id)
                elif match.status == "missing":
                    missing_caps.append(cap_id)

        for gap in report.missing_proof_areas:
            gap_company_counts[gap.capability_id] = gap_company_counts.get(gap.capability_id, 0) + 1
            gap_total_scores[gap.capability_id] = round(
                gap_total_scores.get(gap.capability_id, 0.0) + gap.gap_score, 4
            )
            gap_companies_list.setdefault(gap.capability_id, []).append(spec.company)

        top_gap = report.missing_proof_areas[0] if report.missing_proof_areas else None
        rows.append(
            CompanyComparisonRow(
                company=spec.company,
                role_title=spec.role_title,
                weighted_coverage_score=report.weighted_coverage_score,
                required_coverage_score=report.required_coverage_score,
                readiness_band=report.readiness_band,
                total_capabilities_detected=report.total_capabilities_detected,
                covered_capabilities=tuple(sorted(covered_caps)),
                missing_capabilities=tuple(sorted(missing_caps)),
                top_gap_capability=top_gap.capability_id if top_gap else None,
                top_gap_score=top_gap.gap_score if top_gap else 0.0,
                capability_status=cap_status,
            )
        )

    rows.sort(
        key=lambda r: (
            -r.weighted_coverage_score,
            -r.required_coverage_score,
            r.company.lower(),
            r.role_title.lower(),
        )
    )

    leverage_gaps = [
        {
            "capability_id": cap_id,
            "affected_company_count": count,
            "total_gap_score": gap_total_scores[cap_id],
            "affected_companies": sorted(gap_companies_list[cap_id]),
        }
        for cap_id, count in gap_company_counts.items()
    ]
    leverage_gaps.sort(
        key=lambda item: (
            -int(item["affected_company_count"]),
            -float(item["total_gap_score"]),
            str(item["capability_id"]),
        )
    )

    return CompanyComparisonMatrix(
        companies_ranked=tuple(rows),
        capability_columns=capability_columns,
        shared_required_capabilities=shared_required,
        highest_leverage_gaps=tuple(leverage_gaps),
    )


def default_company_comparison_demo() -> tuple[tuple[CompanyRoleSpec, ...], tuple[str, ...]]:
    """Return a built-in 3-company comparison scenario and owned package list."""
    companies = (
        CompanyRoleSpec(
            company="Anthropic-Style Lab",
            role_title="Applied AI Safety & Evals Engineer",
            job_posting=(
                "Requirements\n"
                "- Build automated LLM evals with golden datasets and LLM-as-a-judge regression testing.\n"
                "- Design safety guardrails for prompt injection defense and red-teaming.\n"
                "- Structured outputs with JSON schema and tool calling for agentic workflows.\n"
                "Preferred\n"
                "- LLMOps observability, tracing, and prompt caching.\n"
            ),
        ),
        CompanyRoleSpec(
            company="Inference-Scale Cloud",
            role_title="AI Inference Systems Engineer",
            job_posting=(
                "Requirements\n"
                "- Production model serving with vLLM, TensorRT, quantization, and P95 latency optimization.\n"
                "- Distributed training with PyTorch, FSDP, and multi-GPU profiling.\n"
                "- Automated LLM evals and regression testing for quantized checkpoints.\n"
                "Preferred\n"
                "- Token cost optimization and model routing.\n"
            ),
        ),
        CompanyRoleSpec(
            company="Enterprise Search Co",
            role_title="Senior RAG & Agents Engineer",
            job_posting=(
                "Requirements\n"
                "- Hybrid search RAG pipelines with BM25, embeddings, chunking, and reranking.\n"
                "- Multi-agent workflow orchestration with function calling and MCP.\n"
                "- Automated LLM evaluation pipelines with golden datasets.\n"
                "Preferred\n"
                "- Data curation, deduplication, and LoRA fine-tuning.\n"
            ),
        ),
    )
    owned_packages = (
        "hybrid-rag-bm25-reranking",
        "tool-calling-agent-mcp",
        "json-schema-prompt-eval",
    )
    return companies, owned_packages


def run_benchmark(
    num_postings: int = 16,
    num_packages: int = 10,
    num_companies: int = 6,
) -> dict[str, Any]:
    """Run a fast, deterministic scale/stress benchmark and return JSON receipts."""
    if num_postings < 1 or num_packages < 1 or num_companies < 1:
        raise ValueError("num_postings, num_packages, and num_companies must all be >= 1")

    mapper = SkillMapper()
    specs = mapper.taxonomy
    n_specs = len(specs)

    # Deterministically synthesize owned packages covering a rotating subset of capabilities.
    owned_packages: list[OwnedPackage] = []
    for idx in range(num_packages):
        cap = specs[idx % max(1, n_specs // 2)]
        owned_packages.append(
            OwnedPackage(
                package_id=f"pkg-{idx:03d}-{cap.capability_id}",
                name=f"Synthetic {cap.name} Package {idx}",
                summary=f"Deterministic benchmark package covering {cap.canonical_terms[0]}.",
                capabilities=(cap.capability_id,),
                evidence_types=cap.required_proof_artifacts[:2],
                metrics_documented=(idx % 3 != 0),
                reproducible=(idx % 4 != 0),
            )
        )

    # Deterministically synthesize job postings across taxonomy slices.
    postings: list[tuple[str, str]] = []
    for idx in range(num_postings):
        req_caps = [specs[(idx + offset) % n_specs] for offset in range(4)]
        pref_caps = [specs[(idx + 4 + offset) % n_specs] for offset in range(2)]
        lines = ["About the Role", f"Building production AI systems for workload cohort {idx}.", "", "Requirements"]
        for cap in req_caps:
            lines.append(f"- Hands-on experience with {cap.canonical_terms[0]} and {cap.canonical_terms[-1]}.")
        lines.append("")
        lines.append("Preferred")
        for cap in pref_caps:
            lines.append(f"- Familiarity with {cap.canonical_terms[0]}.")
        postings.append((f"AI Engineer Role #{idx:03d}", "\n".join(lines)))

    artifacts = owned_packages_to_artifacts(owned_packages, taxonomy=specs)

    t0 = time.perf_counter()
    total_reqs = 0
    sample_reports: list[MappingReport] = []
    for role_title, posting in postings:
        rep = mapper.map_posting(posting, portfolio=artifacts, role_title=role_title)
        total_reqs += rep.total_capabilities_detected
        if len(sample_reports) < 8:
            sample_reports.append(rep)
    t1 = time.perf_counter()

    diff_reports: list[SkillGapDiffReport] = []
    for role_title, posting in postings[: min(num_postings, 10)]:
        diff_reports.append(
            diff_owned_packages_against_posting(
                posting,
                owned_packages=owned_packages,
                role_title=role_title,
                mapper=mapper,
            )
        )
    t2 = time.perf_counter()

    plans = [generate_four_week_plan(rep, hours_per_week=12.0) for rep in sample_reports]
    t3 = time.perf_counter()

    company_specs = [
        CompanyRoleSpec(
            company=f"Company-{idx:02d}",
            role_title=postings[idx % num_postings][0],
            job_posting=postings[idx % num_postings][1],
        )
        for idx in range(num_companies)
    ]
    matrix = build_company_comparison_matrix(
        company_specs,
        owned_packages=owned_packages,
        mapper=mapper,
    )
    t4 = time.perf_counter()

    mapping_ms = round((t1 - t0) * 1000.0, 3)
    diff_ms = round((t2 - t1) * 1000.0, 3)
    plan_ms = round((t3 - t2) * 1000.0, 3)
    matrix_ms = round((t4 - t3) * 1000.0, 3)
    total_ms = round((t4 - t0) * 1000.0, 3)

    top_leverage = (
        matrix.highest_leverage_gaps[0]["capability_id"]
        if matrix.highest_leverage_gaps
        else None
    )

    canonical_digest_payload = {
        "total_reqs": total_reqs,
        "first_diff_cov": diff_reports[0].weighted_coverage_score if diff_reports else 0.0,
        "first_plan_hours": plans[0].total_planned_hours if plans else 0.0,
        "matrix_top_company": matrix.companies_ranked[0].company,
        "top_leverage_gap": top_leverage,
    }
    checksum = hashlib.sha256(
        json.dumps(canonical_digest_payload, sort_keys=True).encode("utf-8")
    ).hexdigest()[:16]

    return {
        "benchmark": "ats_skill_mapper_scale_stress",
        "parameters": {
            "num_postings": num_postings,
            "num_packages": num_packages,
            "num_companies": num_companies,
            "taxonomy_size": n_specs,
        },
        "timings_ms": {
            "mapping_ms": mapping_ms,
            "skill_gap_diff_ms": diff_ms,
            "study_plan_ms": plan_ms,
            "company_matrix_ms": matrix_ms,
            "total_ms": total_ms,
        },
        "throughput": {
            "postings_per_sec": round(num_postings / max(t1 - t0, 1e-6), 1),
            "diffs_per_sec": round(len(diff_reports) / max(t2 - t1, 1e-6), 1),
        },
        "verification": {
            "total_requirements_extracted": total_reqs,
            "diffs_computed": len(diff_reports),
            "plans_generated": len(plans),
            "matrix_companies": len(matrix.companies_ranked),
            "matrix_capability_columns": len(matrix.capability_columns),
            "top_leverage_gap": top_leverage,
            "deterministic_checksum": checksum,
        },
    }
