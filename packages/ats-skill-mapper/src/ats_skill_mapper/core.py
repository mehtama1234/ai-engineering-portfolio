"""Core taxonomy mapping and portfolio proof-gap analysis engine."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable, Sequence

PRIORITY_WEIGHTS: dict[str, float] = {
    "required": 1.5,
    "mentioned": 1.0,
    "preferred": 0.6,
}

_REQUIRED_HEADING_RE = re.compile(
    r"^\s*(?:#+\s*)?(?:requirements?|must[- ]haves?|minimum qualifications?|required skills?|what you bring|qualifications?)\b",
    re.IGNORECASE,
)
_PREFERRED_HEADING_RE = re.compile(
    r"^\s*(?:#+\s*)?(?:preferred|nice[- ]to[- ]haves?|bonus|plus|good to have|desired qualifications?)\b",
    re.IGNORECASE,
)
_NEUTRAL_HEADING_RE = re.compile(
    r"^\s*(?:#+\s*)?(?:about|overview|role|responsibilities|what you(?:'ll| will) do|benefits|compensation|team)\b",
    re.IGNORECASE,
)

_INLINE_REQUIRED_RE = re.compile(
    r"\b(?:must have|required|mandatory|proven experience|hands-on experience|\d+\+?\s+years?)\b",
    re.IGNORECASE,
)
_INLINE_PREFERRED_RE = re.compile(
    r"\b(?:preferred|nice to have|bonus|a plus|ideally|optional)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class CapabilitySpec:
    """Definition of a controlled AI capability in the taxonomy."""

    capability_id: str
    name: str
    category: str
    canonical_terms: tuple[str, ...]
    required_proof_artifacts: tuple[str, ...]
    base_weight: float = 1.0

    def __post_init__(self) -> None:
        if not self.capability_id or not self.capability_id.strip():
            raise ValueError("capability_id must be a non-empty string")
        if not self.name or not self.name.strip():
            raise ValueError("name must be a non-empty string")
        if not self.canonical_terms:
            raise ValueError(f"capability '{self.capability_id}' must define canonical_terms")
        if self.base_weight <= 0:
            raise ValueError(f"capability '{self.capability_id}' base_weight must be > 0")

    def to_dict(self) -> dict[str, Any]:
        return {
            "capability_id": self.capability_id,
            "name": self.name,
            "category": self.category,
            "canonical_terms": list(self.canonical_terms),
            "required_proof_artifacts": list(self.required_proof_artifacts),
            "base_weight": self.base_weight,
        }


@dataclass(frozen=True)
class PortfolioArtifact:
    """Represents a concrete project, benchmark, or repository in a candidate portfolio."""

    artifact_id: str
    title: str
    summary: str
    evidence_types: tuple[str, ...] = ()
    metrics_documented: bool = False
    reproducible: bool = False

    def __post_init__(self) -> None:
        if not self.artifact_id or not self.artifact_id.strip():
            raise ValueError("artifact_id must be a non-empty string")
        if not self.title or not self.title.strip():
            raise ValueError("title must be a non-empty string")

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> PortfolioArtifact:
        return cls(
            artifact_id=str(data["artifact_id"]),
            title=str(data["title"]),
            summary=str(data.get("summary", "")),
            evidence_types=tuple(str(item) for item in data.get("evidence_types", ())),
            metrics_documented=bool(data.get("metrics_documented", False)),
            reproducible=bool(data.get("reproducible", False)),
        )


@dataclass(frozen=True)
class ExtractedRequirement:
    """A taxonomy capability detected inside a raw job posting."""

    capability_id: str
    capability_name: str
    category: str
    priority: str
    matched_terms: tuple[str, ...]
    mention_count: int
    weight: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "capability_id": self.capability_id,
            "capability_name": self.capability_name,
            "category": self.category,
            "priority": self.priority,
            "matched_terms": list(self.matched_terms),
            "mention_count": self.mention_count,
            "weight": self.weight,
        }


@dataclass(frozen=True)
class PortfolioMatch:
    """Coverage assessment of a detected capability against portfolio artifacts."""

    capability_id: str
    matched_artifact_ids: tuple[str, ...]
    proof_strength: float
    missing_proof_artifacts: tuple[str, ...]
    status: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "capability_id": self.capability_id,
            "matched_artifact_ids": list(self.matched_artifact_ids),
            "proof_strength": self.proof_strength,
            "missing_proof_artifacts": list(self.missing_proof_artifacts),
            "status": self.status,
        }


@dataclass(frozen=True)
class GapRecommendation:
    """Actionable portfolio proof gap ranked by urgency."""

    capability_id: str
    capability_name: str
    priority: str
    gap_score: float
    recommended_artifacts: tuple[str, ...]
    rationale: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "capability_id": self.capability_id,
            "capability_name": self.capability_name,
            "priority": self.priority,
            "gap_score": self.gap_score,
            "recommended_artifacts": list(self.recommended_artifacts),
            "rationale": self.rationale,
        }


@dataclass(frozen=True)
class MappingReport:
    """Deterministic structured output of a job-to-portfolio capability mapping."""

    role_title: str
    total_capabilities_detected: int
    weighted_coverage_score: float
    required_coverage_score: float
    readiness_band: str
    requirements: tuple[ExtractedRequirement, ...]
    portfolio_matches: tuple[PortfolioMatch, ...]
    missing_proof_areas: tuple[GapRecommendation, ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "role_title": self.role_title,
            "total_capabilities_detected": self.total_capabilities_detected,
            "weighted_coverage_score": self.weighted_coverage_score,
            "required_coverage_score": self.required_coverage_score,
            "readiness_band": self.readiness_band,
            "requirements": [req.to_dict() for req in self.requirements],
            "portfolio_matches": [match.to_dict() for match in self.portfolio_matches],
            "missing_proof_areas": [gap.to_dict() for gap in self.missing_proof_areas],
        }


DEFAULT_TAXONOMY: tuple[CapabilitySpec, ...] = (
    CapabilitySpec(
        capability_id="llm_evals",
        name="LLM Evaluation & Regression Testing",
        category="Evaluation & Quality",
        canonical_terms=(
            "llm evals",
            "llm evaluation",
            "eval harness",
            "evaluation pipeline",
            "golden dataset",
            "llm-as-a-judge",
            "benchmarking",
            "regression testing",
            "offline evaluation",
            "evals",
        ),
        required_proof_artifacts=(
            "golden_eval_dataset",
            "automated_eval_harness",
            "error_taxonomy_report",
        ),
        base_weight=1.25,
    ),
    CapabilitySpec(
        capability_id="rag_retrieval",
        name="Retrieval-Augmented Generation & Search",
        category="Retrieval & Knowledge",
        canonical_terms=(
            "rag",
            "retrieval-augmented generation",
            "retrieval augmented generation",
            "hybrid search",
            "vector database",
            "vector search",
            "embeddings",
            "reranking",
            "bm25",
            "chunking",
            "semantic search",
        ),
        required_proof_artifacts=(
            "retrieval_recall_benchmark",
            "chunking_ablation_study",
            "hybrid_search_pipeline",
        ),
        base_weight=1.15,
    ),
    CapabilitySpec(
        capability_id="agent_orchestration",
        name="Agentic Workflows & Tool Calling",
        category="Agents & Workflows",
        canonical_terms=(
            "agentic",
            "ai agents",
            "tool calling",
            "function calling",
            "multi-agent",
            "workflow orchestration",
            "state machine",
            "langgraph",
            "mcp",
            "model context protocol",
        ),
        required_proof_artifacts=(
            "tool_calling_trace_logs",
            "failure_recovery_tests",
            "bounded_step_controller",
        ),
        base_weight=1.1,
    ),
    CapabilitySpec(
        capability_id="inference_serving",
        name="Model Serving, Latency & Throughput Optimization",
        category="Inference & Serving",
        canonical_terms=(
            "vllm",
            "tensorrt",
            "triton",
            "model serving",
            "inference optimization",
            "quantization",
            "kv cache",
            "p95 latency",
            "throughput",
            "batching",
            "gpu serving",
        ),
        required_proof_artifacts=(
            "latency_throughput_benchmark",
            "quantization_quality_tradeoff",
            "serving_load_test",
        ),
        base_weight=1.2,
    ),
    CapabilitySpec(
        capability_id="fine_tuning",
        name="Post-Training & Fine-Tuning",
        category="Model Adaptation",
        canonical_terms=(
            "fine-tuning",
            "fine tuning",
            "lora",
            "qlora",
            "dpo",
            "rlhf",
            "sft",
            "post-training",
            "preference optimization",
            "peft",
        ),
        required_proof_artifacts=(
            "training_data_recipe",
            "base_vs_tuned_eval_delta",
            "reproducible_training_config",
        ),
        base_weight=1.05,
    ),
    CapabilitySpec(
        capability_id="safety_guardrails",
        name="Safety, Guardrails & Red-Teaming",
        category="Safety & Governance",
        canonical_terms=(
            "guardrails",
            "prompt injection",
            "red-teaming",
            "red teaming",
            "pii redaction",
            "hallucination mitigation",
            "content moderation",
            "ai safety",
            "jailbreak",
        ),
        required_proof_artifacts=(
            "adversarial_test_suite",
            "guardrail_precision_recall_report",
            "pii_policy_filter",
        ),
        base_weight=1.1,
    ),
    CapabilitySpec(
        capability_id="structured_prompting",
        name="Prompt Engineering & Structured Outputs",
        category="Prompting & Interfaces",
        canonical_terms=(
            "prompt engineering",
            "structured outputs",
            "json schema",
            "constrained decoding",
            "few-shot",
            "system prompt",
            "context engineering",
        ),
        required_proof_artifacts=(
            "schema_adherence_benchmark",
            "prompt_version_diff_eval",
        ),
        base_weight=0.9,
    ),
    CapabilitySpec(
        capability_id="data_curation",
        name="Data Pipelines & Synthetic Data Curation",
        category="Data Engineering",
        canonical_terms=(
            "data curation",
            "synthetic data",
            "deduplication",
            "data pipeline",
            "etl",
            "annotation pipeline",
            "dataset versioning",
            "data quality",
        ),
        required_proof_artifacts=(
            "data_quality_audit",
            "deduplication_pipeline",
            "dataset_lineage_manifest",
        ),
        base_weight=1.0,
    ),
    CapabilitySpec(
        capability_id="observability_cost",
        name="LLMOps Observability & Token Economics",
        category="Observability & Economics",
        canonical_terms=(
            "observability",
            "tracing",
            "telemetry",
            "token cost",
            "cost optimization",
            "prompt caching",
            "model routing",
            "llmops",
            "monitoring",
        ),
        required_proof_artifacts=(
            "cost_latency_pareto_analysis",
            "trace_telemetry_dashboard",
            "model_routing_policy",
        ),
        base_weight=1.05,
    ),
    CapabilitySpec(
        capability_id="distributed_training",
        name="Distributed Training & GPU Infrastructure",
        category="Training & Scale",
        canonical_terms=(
            "distributed training",
            "fsdp",
            "deepspeed",
            "megatron",
            "pytorch",
            "cuda",
            "multi-gpu",
            "nccl",
            "slurm",
        ),
        required_proof_artifacts=(
            "scaling_efficiency_profile",
            "checkpoint_recovery_script",
        ),
        base_weight=1.1,
    ),
)


def _compile_term_pattern(term: str) -> re.Pattern[str]:
    """Compile a case-insensitive boundary-safe regex for a taxonomy term."""
    escaped = re.escape(term.strip())
    # Allow flexible whitespace or hyphen matching inside multi-word terms.
    escaped = escaped.replace(r"\ ", r"[\s-]+")
    return re.compile(rf"(?<![A-Za-z0-9_]){escaped}(?![A-Za-z0-9_])", re.IGNORECASE)


def _normalize_tag(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", value.strip().lower()).strip("_")


def _classify_readiness_band(weighted_coverage: float) -> str:
    if weighted_coverage >= 0.80:
        return "strong_match"
    if weighted_coverage >= 0.60:
        return "competitive"
    if weighted_coverage >= 0.35:
        return "needs_targeted_proof"
    return "significant_gap"


class SkillMapper:
    """Maps raw job postings to a controlled AI taxonomy and scores portfolio proof."""

    def __init__(self, taxonomy: Sequence[CapabilitySpec] = DEFAULT_TAXONOMY) -> None:
        if not taxonomy:
            raise ValueError("taxonomy must contain at least one CapabilitySpec")
        seen_ids: set[str] = set()
        for spec in taxonomy:
            if spec.capability_id in seen_ids:
                raise ValueError(f"duplicate capability_id in taxonomy: {spec.capability_id}")
            seen_ids.add(spec.capability_id)

        self._taxonomy: tuple[CapabilitySpec, ...] = tuple(taxonomy)
        self._compiled: dict[str, tuple[tuple[str, re.Pattern[str]], ...]] = {
            spec.capability_id: tuple(
                (term, _compile_term_pattern(term)) for term in spec.canonical_terms
            )
            for spec in self._taxonomy
        }

    @property
    def taxonomy(self) -> tuple[CapabilitySpec, ...]:
        return self._taxonomy

    def extract_requirements(self, job_posting: str) -> tuple[ExtractedRequirement, ...]:
        """Parse a raw job posting and extract weighted taxonomy capabilities."""
        if not job_posting or not job_posting.strip():
            raise ValueError("job_posting must be a non-empty string")

        section_priority = "mentioned"
        per_cap_terms: dict[str, set[str]] = {}
        per_cap_counts: dict[str, int] = {}
        per_cap_priority: dict[str, str] = {}

        priority_rank = {"preferred": 0, "mentioned": 1, "required": 2}

        for raw_line in job_posting.splitlines():
            line = raw_line.strip()
            if not line:
                continue

            if _REQUIRED_HEADING_RE.search(line) and len(line) <= 80:
                section_priority = "required"
                continue
            if _PREFERRED_HEADING_RE.search(line) and len(line) <= 80:
                section_priority = "preferred"
                continue
            if _NEUTRAL_HEADING_RE.search(line) and len(line) <= 80:
                section_priority = "mentioned"
                continue

            line_priority = section_priority
            if _INLINE_PREFERRED_RE.search(line):
                line_priority = "preferred"
            elif _INLINE_REQUIRED_RE.search(line):
                line_priority = "required"

            for spec in self._taxonomy:
                matched_on_line = 0
                for term, pattern in self._compiled[spec.capability_id]:
                    hits = pattern.findall(line)
                    if hits:
                        per_cap_terms.setdefault(spec.capability_id, set()).add(term)
                        matched_on_line += len(hits)

                if matched_on_line > 0:
                    per_cap_counts[spec.capability_id] = (
                        per_cap_counts.get(spec.capability_id, 0) + matched_on_line
                    )
                    existing = per_cap_priority.get(spec.capability_id)
                    if existing is None or priority_rank[line_priority] > priority_rank[existing]:
                        per_cap_priority[spec.capability_id] = line_priority

        extracted: list[ExtractedRequirement] = []
        for spec in self._taxonomy:
            cid = spec.capability_id
            if cid not in per_cap_counts:
                continue
            priority = per_cap_priority[cid]
            mentions = per_cap_counts[cid]
            mention_multiplier = 1.0 + 0.15 * min(mentions - 1, 4)
            weight = round(spec.base_weight * PRIORITY_WEIGHTS[priority] * mention_multiplier, 4)
            extracted.append(
                ExtractedRequirement(
                    capability_id=cid,
                    capability_name=spec.name,
                    category=spec.category,
                    priority=priority,
                    matched_terms=tuple(sorted(per_cap_terms[cid])),
                    mention_count=mentions,
                    weight=weight,
                )
            )

        extracted.sort(key=lambda item: (-item.weight, item.capability_id))
        return tuple(extracted)

    def _score_capability_against_portfolio(
        self,
        spec: CapabilitySpec,
        portfolio: Sequence[PortfolioArtifact],
    ) -> PortfolioMatch:
        required_norm = {_normalize_tag(tag): tag for tag in spec.required_proof_artifacts}
        matched_ids: list[str] = []
        covered_evidence: set[str] = set()
        artifact_scores: list[float] = []

        for artifact in portfolio:
            text_blob = f"{artifact.title}\n{artifact.summary}"
            term_matched = any(
                pattern.search(text_blob) for _, pattern in self._compiled[spec.capability_id]
            )
            artifact_evidence_norm = {_normalize_tag(tag) for tag in artifact.evidence_types}
            evidence_overlap = artifact_evidence_norm.intersection(required_norm.keys())

            if not term_matched and not evidence_overlap:
                continue

            matched_ids.append(artifact.artifact_id)
            covered_evidence.update(evidence_overlap)

            score = 0.45
            if artifact.metrics_documented:
                score += 0.25
            if artifact.reproducible:
                score += 0.20
            if evidence_overlap:
                score += 0.10
            artifact_scores.append(min(score, 1.0))

        if not artifact_scores:
            return PortfolioMatch(
                capability_id=spec.capability_id,
                matched_artifact_ids=(),
                proof_strength=0.0,
                missing_proof_artifacts=spec.required_proof_artifacts,
                status="missing",
            )

        best_score = max(artifact_scores)
        multi_artifact_bonus = 0.10 if len(artifact_scores) >= 2 else 0.0
        proof_strength = round(min(best_score + multi_artifact_bonus, 1.0), 4)

        missing_artifacts = tuple(
            orig_tag
            for norm_tag, orig_tag in required_norm.items()
            if norm_tag not in covered_evidence
        )

        if proof_strength >= 0.75:
            status = "covered"
        else:
            status = "partial"

        return PortfolioMatch(
            capability_id=spec.capability_id,
            matched_artifact_ids=tuple(sorted(matched_ids)),
            proof_strength=proof_strength,
            missing_proof_artifacts=missing_artifacts,
            status=status,
        )

    def map_posting(
        self,
        job_posting: str,
        portfolio: Iterable[PortfolioArtifact] = (),
        role_title: str = "Unspecified AI Role",
    ) -> MappingReport:
        """Map a raw job posting against a portfolio and produce a ranked gap report."""
        requirements = self.extract_requirements(job_posting)
        portfolio_list = tuple(portfolio)
        spec_by_id = {spec.capability_id: spec for spec in self._taxonomy}

        matches: list[PortfolioMatch] = []
        gaps: list[GapRecommendation] = []

        total_weight = 0.0
        weighted_covered = 0.0
        req_total_weight = 0.0
        req_weighted_covered = 0.0

        for req in requirements:
            spec = spec_by_id[req.capability_id]
            match = self._score_capability_against_portfolio(spec, portfolio_list)
            matches.append(match)

            total_weight += req.weight
            weighted_covered += req.weight * match.proof_strength

            if req.priority == "required":
                req_total_weight += req.weight
                req_weighted_covered += req.weight * match.proof_strength

            if match.status != "covered":
                gap_score = round(req.weight * (1.0 - match.proof_strength), 4)
                recommended = match.missing_proof_artifacts or spec.required_proof_artifacts
                if match.status == "missing":
                    rationale = (
                        f"Posting flags {req.capability_name} as {req.priority} "
                        f"(matched: {', '.join(req.matched_terms)}), but no portfolio artifact "
                        f"demonstrates this capability."
                    )
                else:
                    rationale = (
                        f"Portfolio has partial evidence ({', '.join(match.matched_artifact_ids)}) "
                        f"with strength {match.proof_strength:.2f}; add reproducible metrics or "
                        f"missing proof artifacts to close the gap."
                    )
                gaps.append(
                    GapRecommendation(
                        capability_id=req.capability_id,
                        capability_name=req.capability_name,
                        priority=req.priority,
                        gap_score=gap_score,
                        recommended_artifacts=recommended,
                        rationale=rationale,
                    )
                )

        if total_weight > 0:
            weighted_coverage_score = round(weighted_covered / total_weight, 4)
        else:
            weighted_coverage_score = 0.0

        if req_total_weight > 0:
            required_coverage_score = round(req_weighted_covered / req_total_weight, 4)
        else:
            required_coverage_score = weighted_coverage_score

        gaps.sort(key=lambda item: (-item.gap_score, item.capability_id))

        return MappingReport(
            role_title=role_title.strip() or "Unspecified AI Role",
            total_capabilities_detected=len(requirements),
            weighted_coverage_score=weighted_coverage_score,
            required_coverage_score=required_coverage_score,
            readiness_band=_classify_readiness_band(weighted_coverage_score),
            requirements=requirements,
            portfolio_matches=tuple(matches),
            missing_proof_areas=tuple(gaps),
        )


def default_demo_inputs() -> tuple[str, str, tuple[PortfolioArtifact, ...]]:
    """Return a realistic sample job posting and candidate portfolio for CLI demos."""
    role_title = "Senior Applied AI Engineer"
    posting = """
    About the Role
    We are building production AI workflows for enterprise knowledge teams.

    Requirements
    - 3+ years building RAG pipelines with hybrid search, BM25, embeddings, and reranking.
    - Hands-on experience designing LLM evaluation pipelines with golden datasets and LLM-as-a-judge regression testing.
    - Strong background in model serving using vLLM, quantization, and P95 latency optimization.
    - Production guardrails for prompt injection defense and PII redaction.
    - Structured outputs using JSON schema and tool calling for multi-step AI agents.

    Preferred
    - Experience with LoRA fine-tuning and DPO preference optimization.
    - LLMOps observability, tracing, and token cost optimization via prompt caching.
    """
    portfolio = (
        PortfolioArtifact(
            artifact_id="hybrid-rag-bench",
            title="Hybrid BM25 + Dense Vector Search Benchmark",
            summary="Evaluated chunking strategies and reranking on 10k technical docs using RAG.",
            evidence_types=("retrieval_recall_benchmark", "hybrid_search_pipeline"),
            metrics_documented=True,
            reproducible=True,
        ),
        PortfolioArtifact(
            artifact_id="support-agent-proto",
            title="Customer Support Tool-Calling Agent",
            summary="Prototype multi-step workflow orchestration using function calling and JSON schema.",
            evidence_types=("tool_calling_trace_logs",),
            metrics_documented=False,
            reproducible=True,
        ),
    )
    return role_title, posting, portfolio
