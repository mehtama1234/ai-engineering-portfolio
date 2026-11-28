"""Core domain models, scoring, Merkle integrity, and verification for portfolio packets."""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
_VALID_DIRECTIONS = frozenset({"lower_is_better", "higher_is_better"})


def _canonical_json(data: Any) -> str:
    """Serialize data to deterministic canonical JSON."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def _sha256_hex(payload: str) -> str:
    """Compute lowercase SHA-256 hex digest of a UTF-8 string."""
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def compute_merkle_root(digests: list[str]) -> str:
    """Compute a deterministic SHA-256 Merkle root over a list of hex digests.

    Digests are sorted lexicographically before tree construction so the root
    is invariant to input ordering while remaining sensitive to any addition,
    removal, or modification of a leaf.
    """
    if not digests:
        return _sha256_hex("empty-merkle-tree")

    level = sorted(digests)
    while len(level) > 1:
        next_level: list[str] = []
        for idx in range(0, len(level), 2):
            left = level[idx]
            right = level[idx + 1] if idx + 1 < len(level) else left
            next_level.append(_sha256_hex(f"{left}:{right}"))
        level = next_level
    return level[0]


@dataclass(frozen=True)
class TestReceipt:
    """Verifiable record of an executed test suite."""

    __test__ = False

    suite_name: str
    passed: int
    failed: int
    skipped: int = 0
    duration_ms: float = 0.0
    command: str = ""
    commit_sha: str = ""
    timestamp_utc: str = ""
    artifact_hash: str = ""

    def __post_init__(self) -> None:
        if not self.suite_name or not self.suite_name.strip():
            raise ValueError("suite_name must be a non-empty string")
        if self.passed < 0 or self.failed < 0 or self.skipped < 0:
            raise ValueError("test counts (passed, failed, skipped) must be >= 0")
        if not math.isfinite(self.duration_ms) or self.duration_ms < 0:
            raise ValueError("duration_ms must be a finite number >= 0")
        if self.artifact_hash and not _HEX64_RE.match(self.artifact_hash.lower()):
            raise ValueError("artifact_hash must be a 64-character hex SHA-256 digest")

    @property
    def total_tests(self) -> int:
        return self.passed + self.failed + self.skipped

    @property
    def executed_tests(self) -> int:
        return self.passed + self.failed

    @property
    def pass_rate(self) -> float:
        if self.executed_tests == 0:
            return 0.0
        return round(self.passed / self.executed_tests, 4)

    @property
    def is_green(self) -> bool:
        return self.failed == 0 and self.passed > 0

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["total_tests"] = self.total_tests
        data["pass_rate"] = self.pass_rate
        data["is_green"] = self.is_green
        return data

    def canonical_digest(self) -> str:
        return _sha256_hex(_canonical_json({"type": "test_receipt", **asdict(self)}))


@dataclass(frozen=True)
class BenchmarkMetric:
    """Quantitative benchmark measurement with optional baseline and target."""

    name: str
    value: float
    unit: str
    direction: str
    baseline: float | None = None
    target: float | None = None
    sample_size: int = 1
    environment: str = ""

    def __post_init__(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("benchmark name must be a non-empty string")
        if not self.unit or not self.unit.strip():
            raise ValueError("benchmark unit must be a non-empty string")
        if self.direction not in _VALID_DIRECTIONS:
            raise ValueError(
                f"direction must be one of {sorted(_VALID_DIRECTIONS)}, got {self.direction!r}"
            )
        if not math.isfinite(self.value):
            raise ValueError("benchmark value must be finite")
        if self.baseline is not None and not math.isfinite(self.baseline):
            raise ValueError("benchmark baseline must be finite")
        if self.target is not None and not math.isfinite(self.target):
            raise ValueError("benchmark target must be finite")
        if self.sample_size < 1:
            raise ValueError("sample_size must be >= 1")

    def improvement_pct(self) -> float | None:
        """Return signed percentage improvement over baseline (positive = better)."""
        if self.baseline is None or self.baseline == 0:
            return None
        if self.direction == "lower_is_better":
            pct = ((self.baseline - self.value) / abs(self.baseline)) * 100.0
        else:
            pct = ((self.value - self.baseline) / abs(self.baseline)) * 100.0
        return round(pct, 2)

    def meets_target(self) -> bool | None:
        """Return whether the measurement satisfies target, or None if unset."""
        if self.target is None:
            return None
        if self.direction == "lower_is_better":
            return self.value <= self.target
        return self.value >= self.target

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["improvement_pct"] = self.improvement_pct()
        data["meets_target"] = self.meets_target()
        return data

    def canonical_digest(self) -> str:
        return _sha256_hex(_canonical_json({"type": "benchmark_metric", **asdict(self)}))


@dataclass(frozen=True)
class ArchitectureSummary:
    """Structured architecture narrative capturing design choices and tradeoffs."""

    project_name: str
    problem_statement: str
    components: list[str]
    constraints: list[str] = field(default_factory=list)
    tradeoffs: list[str] = field(default_factory=list)
    repo_url: str = ""
    entry_command: str = ""

    def __post_init__(self) -> None:
        if not self.project_name or not self.project_name.strip():
            raise ValueError("project_name must be a non-empty string")
        if not self.problem_statement or not self.problem_statement.strip():
            raise ValueError("problem_statement must be a non-empty string")
        if not self.components or any(not c.strip() for c in self.components):
            raise ValueError("components must contain at least one non-empty item")

    def completeness_score(self) -> float:
        """Return a 0.0-1.0 completeness ratio across key architectural dimensions."""
        score = 0.0
        if len(self.problem_statement.strip()) >= 20:
            score += 0.25
        else:
            score += 0.10
        if len(self.components) >= 2:
            score += 0.20
        else:
            score += 0.10
        if self.constraints:
            score += 0.20
        if self.tradeoffs:
            score += 0.20
        if self.repo_url.strip():
            score += 0.075
        if self.entry_command.strip():
            score += 0.075
        return round(min(score, 1.0), 4)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["completeness_score"] = self.completeness_score()
        return data

    def canonical_digest(self) -> str:
        return _sha256_hex(_canonical_json({"type": "architecture_summary", **asdict(self)}))


@dataclass(frozen=True)
class PortfolioClaim:
    """Explicit engineering claim linked to concrete evidence identifiers."""

    claim_id: str
    statement: str
    evidence_refs: list[str]

    def __post_init__(self) -> None:
        if not self.claim_id or not self.claim_id.strip():
            raise ValueError("claim_id must be a non-empty string")
        if not self.statement or not self.statement.strip():
            raise ValueError("claim statement must be a non-empty string")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def canonical_digest(self) -> str:
        return _sha256_hex(_canonical_json({"type": "portfolio_claim", **asdict(self)}))


@dataclass(frozen=True)
class PacketScorecard:
    """Deterministic readiness scorecard for a portfolio proof packet."""

    test_score: float
    benchmark_score: float
    architecture_score: float
    traceability_score: float
    total_score: float
    readiness_tier: str
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class PortfolioPacket:
    """Complete, tamper-evident portfolio proof packet."""

    packet_version: str
    candidate_name: str
    role_target: str
    generated_at_utc: str
    architecture: ArchitectureSummary
    test_receipts: list[TestReceipt]
    benchmarks: list[BenchmarkMetric]
    claims: list[PortfolioClaim]
    scorecard: PacketScorecard
    merkle_root: str
    packet_digest: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "packet_version": self.packet_version,
            "candidate_name": self.candidate_name,
            "role_target": self.role_target,
            "generated_at_utc": self.generated_at_utc,
            "architecture": self.architecture.to_dict(),
            "test_receipts": [r.to_dict() for r in self.test_receipts],
            "benchmarks": [b.to_dict() for b in self.benchmarks],
            "claims": [c.to_dict() for c in self.claims],
            "scorecard": self.scorecard.to_dict(),
            "merkle_root": self.merkle_root,
            "packet_digest": self.packet_digest,
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=True)

    def to_markdown(self) -> str:
        """Render a concise hiring-ready Markdown summary of the packet."""
        lines = [
            f"# Portfolio Proof Packet: {self.architecture.project_name}",
            "",
            f"- **Candidate:** {self.candidate_name}",
            f"- **Target Role:** {self.role_target}",
            f"- **Readiness Tier:** `{self.scorecard.readiness_tier}` ({self.scorecard.total_score}/100)",
            f"- **Generated (UTC):** {self.generated_at_utc}",
            f"- **Merkle Root:** `{self.merkle_root}`",
            f"- **Packet Digest:** `{self.packet_digest}`",
            "",
            "## Architecture Summary",
            "",
            self.architecture.problem_statement,
            "",
            "**Components:** " + ", ".join(self.architecture.components),
        ]
        if self.architecture.constraints:
            lines.append("**Constraints:** " + "; ".join(self.architecture.constraints))
        if self.architecture.tradeoffs:
            lines.append("**Tradeoffs:** " + "; ".join(self.architecture.tradeoffs))
        if self.architecture.entry_command:
            lines.append(f"**Reproduce:** `{self.architecture.entry_command}`")

        lines.extend(["", "## Test Receipts", ""])
        if self.test_receipts:
            lines.append("| Suite | Passed | Failed | Skipped | Pass Rate | Duration (ms) |")
            lines.append("| --- | ---: | ---: | ---: | ---: | ---: |")
            for r in self.test_receipts:
                lines.append(
                    f"| {r.suite_name} | {r.passed} | {r.failed} | {r.skipped} "
                    f"| {r.pass_rate * 100:.1f}% | {r.duration_ms:.1f} |"
                )
        else:
            lines.append("_No test receipts recorded._")

        lines.extend(["", "## Benchmarks", ""])
        if self.benchmarks:
            lines.append("| Metric | Value | Baseline | Target | Improvement | Samples |")
            lines.append("| --- | ---: | ---: | ---: | ---: | ---: |")
            for b in self.benchmarks:
                imp = b.improvement_pct()
                imp_str = f"{imp:+.2f}%" if imp is not None else "n/a"
                base_str = f"{b.baseline} {b.unit}" if b.baseline is not None else "n/a"
                tgt_str = f"{b.target} {b.unit}" if b.target is not None else "n/a"
                lines.append(
                    f"| {b.name} | {b.value} {b.unit} | {base_str} | {tgt_str} "
                    f"| {imp_str} | {b.sample_size} |"
                )
        else:
            lines.append("_No benchmarks recorded._")

        if self.claims:
            lines.extend(["", "## Linked Claims", ""])
            for c in self.claims:
                refs = ", ".join(c.evidence_refs) if c.evidence_refs else "none"
                lines.append(f"- **{c.claim_id}**: {c.statement} _(evidence: {refs})_")

        if self.scorecard.warnings:
            lines.extend(["", "## Audit Warnings", ""])
            for w in self.scorecard.warnings:
                lines.append(f"- {w}")

        return "\n".join(lines) + "\n"


@dataclass(frozen=True)
class VerificationResult:
    """Outcome of verifying a serialized portfolio packet."""

    valid: bool
    merkle_valid: bool
    digest_valid: bool
    scorecard_valid: bool
    issues: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _compute_scorecard(
    architecture: ArchitectureSummary,
    test_receipts: list[TestReceipt],
    benchmarks: list[BenchmarkMetric],
    claims: list[PortfolioClaim],
) -> PacketScorecard:
    warnings: list[str] = []

    # 1. Test score (0 - 40)
    any_failed = any(r.failed > 0 for r in test_receipts)
    if not test_receipts:
        test_score = 0.0
        warnings.append("No test receipts provided.")
    else:
        total_passed = sum(r.passed for r in test_receipts)
        total_failed = sum(r.failed for r in test_receipts)
        total_exec = total_passed + total_failed
        pass_ratio = (total_passed / total_exec) if total_exec > 0 else 0.0
        base_test_score = 32.0 * pass_ratio
        # Bonus for provenance (commit SHA or command recorded)
        provenance_hits = sum(
            1 for r in test_receipts if r.command.strip() or r.commit_sha.strip()
        )
        provenance_bonus = 8.0 * (provenance_hits / len(test_receipts))
        test_score = round(base_test_score + provenance_bonus, 2)
        if any_failed:
            warnings.append(f"{total_failed} failing test(s) detected across receipts.")
        if provenance_hits < len(test_receipts):
            warnings.append("Some test receipts are missing command or commit_sha provenance.")

    # 2. Benchmark score (0 - 30)
    if not benchmarks:
        benchmark_score = 0.0
        warnings.append("No benchmarks provided.")
    else:
        per_metric_scores: list[float] = []
        for b in benchmarks:
            metric_pts = 0.5  # recorded measurement
            if b.baseline is not None:
                metric_pts += 0.25
            else:
                warnings.append(f"Benchmark '{b.name}' has no baseline for comparison.")
            target_met = b.meets_target()
            if target_met is True:
                metric_pts += 0.25
            elif target_met is False:
                warnings.append(f"Benchmark '{b.name}' missed its target ({b.target} {b.unit}).")
            else:
                metric_pts += 0.10
            if b.sample_size < 3:
                warnings.append(
                    f"Benchmark '{b.name}' has low sample_size ({b.sample_size}); >= 3 recommended."
                )
            per_metric_scores.append(min(metric_pts, 1.0))
        benchmark_score = round(30.0 * (sum(per_metric_scores) / len(per_metric_scores)), 2)

    # 3. Architecture score (0 - 20)
    architecture_score = round(20.0 * architecture.completeness_score(), 2)
    if not architecture.tradeoffs:
        warnings.append("Architecture summary lists no explicit tradeoffs.")
    if not architecture.constraints:
        warnings.append("Architecture summary lists no explicit constraints.")

    # 4. Traceability score (0 - 10)
    known_evidence = {r.suite_name for r in test_receipts} | {b.name for b in benchmarks}
    if not claims:
        traceability_score = 0.0
        warnings.append("No explicit claims linked to evidence.")
    else:
        linked_claims = 0
        for claim in claims:
            if not claim.evidence_refs:
                warnings.append(f"Claim '{claim.claim_id}' has no evidence_refs.")
                continue
            missing = [ref for ref in claim.evidence_refs if ref not in known_evidence]
            if missing:
                warnings.append(
                    f"Claim '{claim.claim_id}' references unknown evidence: {', '.join(missing)}."
                )
            else:
                linked_claims += 1
        traceability_score = round(10.0 * (linked_claims / len(claims)), 2)

    total_score = round(
        test_score + benchmark_score + architecture_score + traceability_score, 2
    )

    if any_failed or total_score < 50.0:
        readiness_tier = "incomplete"
    elif total_score >= 80.0:
        readiness_tier = "hiring_ready"
    else:
        readiness_tier = "needs_evidence"

    return PacketScorecard(
        test_score=test_score,
        benchmark_score=benchmark_score,
        architecture_score=architecture_score,
        traceability_score=traceability_score,
        total_score=total_score,
        readiness_tier=readiness_tier,
        warnings=warnings,
    )


def _compute_packet_digest(packet_without_digest: dict[str, Any]) -> str:
    return _sha256_hex(_canonical_json(packet_without_digest))


def build_portfolio_packet(
    *,
    candidate_name: str,
    role_target: str,
    architecture: ArchitectureSummary,
    test_receipts: list[TestReceipt],
    benchmarks: list[BenchmarkMetric],
    claims: list[PortfolioClaim] | None = None,
    generated_at_utc: str | None = None,
    packet_version: str = "1.0",
) -> PortfolioPacket:
    """Aggregate evidence into a deterministic, tamper-evident portfolio packet."""
    if not candidate_name or not candidate_name.strip():
        raise ValueError("candidate_name must be a non-empty string")
    if not role_target or not role_target.strip():
        raise ValueError("role_target must be a non-empty string")

    suite_names = [r.suite_name for r in test_receipts]
    if len(suite_names) != len(set(suite_names)):
        raise ValueError("duplicate test receipt suite_name entries are not allowed")

    benchmark_names = [b.name for b in benchmarks]
    if len(benchmark_names) != len(set(benchmark_names)):
        raise ValueError("duplicate benchmark name entries are not allowed")

    claim_list = list(claims) if claims is not None else []
    claim_ids = [c.claim_id for c in claim_list]
    if len(claim_ids) != len(set(claim_ids)):
        raise ValueError("duplicate claim_id entries are not allowed")

    timestamp = generated_at_utc or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    scorecard = _compute_scorecard(architecture, test_receipts, benchmarks, claim_list)

    leaf_digests = [architecture.canonical_digest()]
    leaf_digests.extend(r.canonical_digest() for r in test_receipts)
    leaf_digests.extend(b.canonical_digest() for b in benchmarks)
    leaf_digests.extend(c.canonical_digest() for c in claim_list)
    merkle_root = compute_merkle_root(leaf_digests)

    payload_for_digest = {
        "packet_version": packet_version,
        "candidate_name": candidate_name,
        "role_target": role_target,
        "generated_at_utc": timestamp,
        "architecture": architecture.to_dict(),
        "test_receipts": [r.to_dict() for r in test_receipts],
        "benchmarks": [b.to_dict() for b in benchmarks],
        "claims": [c.to_dict() for c in claim_list],
        "scorecard": scorecard.to_dict(),
        "merkle_root": merkle_root,
    }
    packet_digest = _compute_packet_digest(payload_for_digest)

    return PortfolioPacket(
        packet_version=packet_version,
        candidate_name=candidate_name,
        role_target=role_target,
        generated_at_utc=timestamp,
        architecture=architecture,
        test_receipts=list(test_receipts),
        benchmarks=list(benchmarks),
        claims=claim_list,
        scorecard=scorecard,
        merkle_root=merkle_root,
        packet_digest=packet_digest,
    )


def packet_from_dict(data: dict[str, Any]) -> PortfolioPacket:
    """Reconstruct and build a PortfolioPacket from an input dictionary."""
    arch_raw = data["architecture"]
    architecture = ArchitectureSummary(
        project_name=arch_raw["project_name"],
        problem_statement=arch_raw["problem_statement"],
        components=list(arch_raw["components"]),
        constraints=list(arch_raw.get("constraints", [])),
        tradeoffs=list(arch_raw.get("tradeoffs", [])),
        repo_url=arch_raw.get("repo_url", ""),
        entry_command=arch_raw.get("entry_command", ""),
    )

    test_receipts = [
        TestReceipt(
            suite_name=item["suite_name"],
            passed=int(item["passed"]),
            failed=int(item["failed"]),
            skipped=int(item.get("skipped", 0)),
            duration_ms=float(item.get("duration_ms", 0.0)),
            command=item.get("command", ""),
            commit_sha=item.get("commit_sha", ""),
            timestamp_utc=item.get("timestamp_utc", ""),
            artifact_hash=item.get("artifact_hash", ""),
        )
        for item in data.get("test_receipts", [])
    ]

    benchmarks = [
        BenchmarkMetric(
            name=item["name"],
            value=float(item["value"]),
            unit=item["unit"],
            direction=item["direction"],
            baseline=float(item["baseline"]) if item.get("baseline") is not None else None,
            target=float(item["target"]) if item.get("target") is not None else None,
            sample_size=int(item.get("sample_size", 1)),
            environment=item.get("environment", ""),
        )
        for item in data.get("benchmarks", [])
    ]

    claims = [
        PortfolioClaim(
            claim_id=item["claim_id"],
            statement=item["statement"],
            evidence_refs=list(item.get("evidence_refs", [])),
        )
        for item in data.get("claims", [])
    ]

    return build_portfolio_packet(
        candidate_name=data["candidate_name"],
        role_target=data["role_target"],
        architecture=architecture,
        test_receipts=test_receipts,
        benchmarks=benchmarks,
        claims=claims,
        generated_at_utc=data.get("generated_at_utc"),
        packet_version=data.get("packet_version", "1.0"),
    )


def verify_portfolio_packet(packet_data: dict[str, Any]) -> VerificationResult:
    """Verify Merkle root, packet digest, and scorecard integrity of a serialized packet."""
    issues: list[str] = []
    required_keys = {
        "packet_version",
        "candidate_name",
        "role_target",
        "generated_at_utc",
        "architecture",
        "test_receipts",
        "benchmarks",
        "claims",
        "scorecard",
        "merkle_root",
        "packet_digest",
    }
    missing = sorted(required_keys - set(packet_data.keys()))
    if missing:
        return VerificationResult(
            valid=False,
            merkle_valid=False,
            digest_valid=False,
            scorecard_valid=False,
            issues=[f"Missing required packet fields: {', '.join(missing)}"],
        )

    try:
        rebuilt = packet_from_dict(packet_data)
    except (KeyError, TypeError, ValueError) as exc:
        return VerificationResult(
            valid=False,
            merkle_valid=False,
            digest_valid=False,
            scorecard_valid=False,
            issues=[f"Invalid packet payload: {exc}"],
        )

    merkle_valid = packet_data["merkle_root"] == rebuilt.merkle_root
    if not merkle_valid:
        issues.append("Merkle root mismatch: one or more evidence items were altered.")

    scorecard_valid = packet_data["scorecard"] == rebuilt.scorecard.to_dict()
    if not scorecard_valid:
        issues.append("Scorecard mismatch: reported scores do not match underlying evidence.")

    digest_valid = packet_data["packet_digest"] == rebuilt.packet_digest
    if not digest_valid:
        issues.append("Packet digest mismatch: packet envelope was modified after signing.")

    valid = merkle_valid and digest_valid and scorecard_valid
    return VerificationResult(
        valid=valid,
        merkle_valid=merkle_valid,
        digest_valid=digest_valid,
        scorecard_valid=scorecard_valid,
        issues=issues,
    )


def build_demo_packet() -> PortfolioPacket:
    """Build a deterministic demonstration portfolio packet."""
    architecture = ArchitectureSummary(
        project_name="Deterministic Log Compactor",
        problem_statement=(
            "Compact high-volume append-only event logs into bounded-memory sorted runs "
            "with reproducible checksums and zero external runtime dependencies."
        ),
        components=[
            "WAL reader with CRC32 frame checks",
            "Bounded-memory external merge sorter",
            "Manifest writer with atomic rename",
        ],
        constraints=[
            "Peak RSS must stay under 64 MB on 1 GB input logs",
            "Output files must be byte-identical across repeated runs",
        ],
        tradeoffs=[
            "Chose k-way disk merge over in-memory hash tables to bound RSS at the cost of extra sequential I/O",
            "Used pure Python standard library for zero-install portability instead of C extensions",
        ],
        repo_url="https://github.com/example/deterministic-log-compactor",
        entry_command="pytest -q tests && python -m compactor.bench --runs 5",
    )

    test_receipts = [
        TestReceipt(
            suite_name="unit_compaction",
            passed=42,
            failed=0,
            skipped=0,
            duration_ms=318.4,
            command="pytest -q tests/test_compaction.py",
            commit_sha="a1b2c3d4e5f6",
            timestamp_utc="2026-01-15T11:55:00Z",
        ),
        TestReceipt(
            suite_name="crash_recovery_fuzz",
            passed=16,
            failed=0,
            skipped=0,
            duration_ms=1420.7,
            command="pytest -q tests/test_crash_recovery.py",
            commit_sha="a1b2c3d4e5f6",
            timestamp_utc="2026-01-15T11:57:00Z",
        ),
    ]

    benchmarks = [
        BenchmarkMetric(
            name="p95_compaction_latency_ms",
            value=184.2,
            unit="ms",
            direction="lower_is_better",
            baseline=410.0,
            target=220.0,
            sample_size=10,
            environment="linux-x86_64-py3.11",
        ),
        BenchmarkMetric(
            name="peak_rss_mb",
            value=41.5,
            unit="MB",
            direction="lower_is_better",
            baseline=128.0,
            target=64.0,
            sample_size=5,
            environment="linux-x86_64-py3.11",
        ),
    ]

    claims = [
        PortfolioClaim(
            claim_id="C1",
            statement="Compaction cuts p95 latency by over 50% while passing all unit and crash tests.",
            evidence_refs=["unit_compaction", "crash_recovery_fuzz", "p95_compaction_latency_ms"],
        ),
        PortfolioClaim(
            claim_id="C2",
            statement="Peak memory stays well below the 64 MB budget under 1 GB compaction load.",
            evidence_refs=["peak_rss_mb"],
        ),
    ]

    return build_portfolio_packet(
        candidate_name="Alex Rivera",
        role_target="Systems & Infrastructure Engineer",
        architecture=architecture,
        test_receipts=test_receipts,
        benchmarks=benchmarks,
        claims=claims,
        generated_at_utc="2026-01-15T12:00:00Z",
    )
