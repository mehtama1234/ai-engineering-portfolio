"""Core domain logic for budget-matched, seed-paired ablation tracking."""

from __future__ import annotations

import hashlib
import json
import math
import random
from dataclasses import dataclass, field
from typing import Any, Iterable


def _require_finite(value: float, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a real number, got {type(value).__name__}")
    out = float(value)
    if not math.isfinite(out):
        raise ValueError(f"{name} must be finite, got {value!r}")
    return out


def _betacf(a: float, b: float, x: float) -> float:
    """Evaluate continued fraction for incomplete beta function via modified Lentz's method."""
    max_iter = 200
    eps = 3.0e-12
    fpmin = 1.0e-300

    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d

    for m in range(1, max_iter + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c

        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def _regularized_incomplete_beta(a: float, b: float, x: float) -> float:
    """Compute regularized incomplete beta function I_x(a, b) for 0 <= x <= 1."""
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b)
        - math.lgamma(a)
        - math.lgamma(b)
        + a * math.log(x)
        + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return min(1.0, max(0.0, bt * _betacf(a, b, x) / a))
    return min(1.0, max(0.0, 1.0 - bt * _betacf(b, a, 1.0 - x) / b))


def paired_t_test(diffs: list[float]) -> tuple[float | None, float, float, float, float | None]:
    """Compute two-sided paired t-test statistics on paired differences.

    Returns:
        (t_statistic, p_value_two_sided, mean_diff, std_diff, cohens_dz)
    """
    n = len(diffs)
    if n == 0:
        return None, 1.0, 0.0, 0.0, None
    mean_diff = sum(diffs) / n
    if n < 2:
        return None, 1.0, mean_diff, 0.0, None

    variance = sum((d - mean_diff) ** 2 for d in diffs) / (n - 1)
    std_diff = math.sqrt(variance)
    if std_diff <= 1e-12 * max(1.0, abs(mean_diff)):
        if abs(mean_diff) <= 1e-15:
            return 0.0, 1.0, 0.0, 0.0, 0.0
        # Every paired seed moved by the exact same non-zero delta.
        return None, 0.0, mean_diff, 0.0, None

    se = std_diff / math.sqrt(n)
    t_stat = mean_diff / se
    df = n - 1
    x = df / (df + t_stat * t_stat)
    p_value = _regularized_incomplete_beta(df / 2.0, 0.5, x)
    cohens_dz = mean_diff / std_diff
    return t_stat, p_value, mean_diff, std_diff, cohens_dz


def _bootstrap_ci(
    diffs: list[float],
    *,
    alpha: float,
    samples: int,
    seed: int,
) -> tuple[float, float]:
    """Deterministic paired percentile bootstrap confidence interval for mean difference."""
    if not diffs:
        return 0.0, 0.0
    if len(diffs) == 1 or samples <= 0:
        return diffs[0], diffs[0]

    rng = random.Random(seed)
    n = len(diffs)
    means: list[float] = []
    for _ in range(samples):
        total = 0.0
        for _ in range(n):
            total += diffs[rng.randrange(n)]
        means.append(total / n)
    means.sort()
    low_idx = max(0, min(len(means) - 1, int(math.floor((alpha / 2.0) * len(means)))))
    high_idx = max(0, min(len(means) - 1, int(math.ceil((1.0 - alpha / 2.0) * len(means))) - 1))
    return means[low_idx], means[high_idx]


@dataclass(frozen=True)
class BudgetSpec:
    """Resource budget consumed by a single experiment run."""

    compute_units: float
    wall_clock_seconds: float
    token_budget: int | None = None

    def __post_init__(self) -> None:
        compute = _require_finite(self.compute_units, "compute_units")
        wall = _require_finite(self.wall_clock_seconds, "wall_clock_seconds")
        if compute <= 0.0:
            raise ValueError(f"compute_units must be > 0, got {compute}")
        if wall <= 0.0:
            raise ValueError(f"wall_clock_seconds must be > 0, got {wall}")
        object.__setattr__(self, "compute_units", compute)
        object.__setattr__(self, "wall_clock_seconds", wall)

        if self.token_budget is not None:
            if isinstance(self.token_budget, bool) or not isinstance(self.token_budget, int):
                raise TypeError("token_budget must be an int or None")
            if self.token_budget <= 0:
                raise ValueError(f"token_budget must be > 0, got {self.token_budget}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "compute_units": self.compute_units,
            "wall_clock_seconds": self.wall_clock_seconds,
            "token_budget": self.token_budget,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> BudgetSpec:
        return cls(
            compute_units=float(data["compute_units"]),
            wall_clock_seconds=float(data["wall_clock_seconds"]),
            token_budget=data.get("token_budget"),
        )


@dataclass(frozen=True)
class RunRecord:
    """Single seeded run belonging to a baseline or ablation variant."""

    variant: str
    seed: int
    metric: float
    budget: BudgetSpec
    config_hash: str = ""
    notes: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.variant, str) or not self.variant.strip():
            raise ValueError("variant must be a non-empty string")
        if isinstance(self.seed, bool) or not isinstance(self.seed, int):
            raise TypeError(f"seed must be an int, got {type(self.seed).__name__}")
        metric_val = _require_finite(self.metric, "metric")
        if not isinstance(self.budget, BudgetSpec):
            raise TypeError("budget must be a BudgetSpec instance")
        object.__setattr__(self, "variant", self.variant.strip())
        object.__setattr__(self, "metric", metric_val)

    def to_dict(self) -> dict[str, Any]:
        return {
            "variant": self.variant,
            "seed": self.seed,
            "metric": self.metric,
            "budget": self.budget.to_dict(),
            "config_hash": self.config_hash,
            "notes": self.notes,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> RunRecord:
        return cls(
            variant=str(data["variant"]),
            seed=int(data["seed"]),
            metric=float(data["metric"]),
            budget=BudgetSpec.from_dict(data["budget"]),
            config_hash=str(data.get("config_hash", "")),
            notes=str(data.get("notes", "")),
        )


@dataclass(frozen=True)
class BudgetAudit:
    """Budget parity audit comparing a variant against the baseline."""

    baseline_mean_compute: float
    variant_mean_compute: float
    compute_ratio: float
    baseline_mean_wall_clock: float
    variant_mean_wall_clock: float
    wall_clock_ratio: float
    token_ratio: float | None
    tolerance_ratio: float
    matched: bool
    violations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "baseline_mean_compute": round(self.baseline_mean_compute, 6),
            "variant_mean_compute": round(self.variant_mean_compute, 6),
            "compute_ratio": round(self.compute_ratio, 6),
            "baseline_mean_wall_clock": round(self.baseline_mean_wall_clock, 6),
            "variant_mean_wall_clock": round(self.variant_mean_wall_clock, 6),
            "wall_clock_ratio": round(self.wall_clock_ratio, 6),
            "token_ratio": round(self.token_ratio, 6) if self.token_ratio is not None else None,
            "tolerance_ratio": self.tolerance_ratio,
            "matched": self.matched,
            "violations": list(self.violations),
        }


@dataclass(frozen=True)
class SeedAudit:
    """Seed pairing audit between baseline and variant runs."""

    baseline_seeds: list[int]
    variant_seeds: list[int]
    paired_seeds: list[int]
    missing_from_variant: list[int]
    extra_in_variant: list[int]
    min_seeds_required: int
    complete: bool
    violations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "baseline_seeds": list(self.baseline_seeds),
            "variant_seeds": list(self.variant_seeds),
            "paired_seeds": list(self.paired_seeds),
            "missing_from_variant": list(self.missing_from_variant),
            "extra_in_variant": list(self.extra_in_variant),
            "min_seeds_required": self.min_seeds_required,
            "complete": self.complete,
            "violations": list(self.violations),
        }


@dataclass(frozen=True)
class PairedComparison:
    """Paired statistical and governance comparison of a variant vs baseline."""

    baseline: str
    variant: str
    metric_name: str
    higher_is_better: bool
    n_paired: int
    baseline_mean: float
    variant_mean: float
    raw_mean_diff: float
    signed_gain: float
    std_diff: float
    cohens_dz: float | None
    t_statistic: float | None
    p_value_two_sided: float
    bootstrap_ci_low: float
    bootstrap_ci_high: float
    alpha: float
    significant: bool
    budget_audit: BudgetAudit
    seed_audit: SeedAudit
    verdict: str
    reasons: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "baseline": self.baseline,
            "variant": self.variant,
            "metric_name": self.metric_name,
            "higher_is_better": self.higher_is_better,
            "n_paired": self.n_paired,
            "baseline_mean": round(self.baseline_mean, 6),
            "variant_mean": round(self.variant_mean, 6),
            "raw_mean_diff": round(self.raw_mean_diff, 6),
            "signed_gain": round(self.signed_gain, 6),
            "std_diff": round(self.std_diff, 6),
            "cohens_dz": round(self.cohens_dz, 6) if self.cohens_dz is not None else None,
            "t_statistic": round(self.t_statistic, 6) if self.t_statistic is not None else None,
            "p_value_two_sided": round(self.p_value_two_sided, 6),
            "bootstrap_ci_low": round(self.bootstrap_ci_low, 6),
            "bootstrap_ci_high": round(self.bootstrap_ci_high, 6),
            "alpha": self.alpha,
            "significant": self.significant,
            "budget_audit": self.budget_audit.to_dict(),
            "seed_audit": self.seed_audit.to_dict(),
            "verdict": self.verdict,
            "reasons": list(self.reasons),
        }


@dataclass(frozen=True)
class AblationReport:
    """Complete deterministic audit report for an ablation study."""

    experiment_id: str
    baseline: str
    metric_name: str
    higher_is_better: bool
    alpha: float
    budget_tolerance: float
    min_seeds: int
    comparisons: list[PairedComparison]
    promoted_variants: list[str]
    ledger_digest: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "experiment_id": self.experiment_id,
            "baseline": self.baseline,
            "metric_name": self.metric_name,
            "higher_is_better": self.higher_is_better,
            "alpha": self.alpha,
            "budget_tolerance": self.budget_tolerance,
            "min_seeds": self.min_seeds,
            "comparisons": [c.to_dict() for c in self.comparisons],
            "promoted_variants": list(self.promoted_variants),
            "ledger_digest": self.ledger_digest,
        }


class AblationLedger:
    """Append-only experiment ledger enforcing seed pairing, budget parity, and paired tests."""

    def __init__(
        self,
        experiment_id: str,
        baseline: str,
        metric_name: str = "score",
        *,
        higher_is_better: bool = True,
        alpha: float = 0.05,
        budget_tolerance: float = 0.05,
        min_seeds: int = 3,
        bootstrap_samples: int = 2000,
        bootstrap_seed: int = 0,
    ) -> None:
        if not experiment_id.strip():
            raise ValueError("experiment_id must be a non-empty string")
        if not baseline.strip():
            raise ValueError("baseline must be a non-empty string")
        if not metric_name.strip():
            raise ValueError("metric_name must be a non-empty string")
        alpha_val = _require_finite(alpha, "alpha")
        if not (0.0 < alpha_val < 1.0):
            raise ValueError(f"alpha must be in (0, 1), got {alpha_val}")
        tol_val = _require_finite(budget_tolerance, "budget_tolerance")
        if not (0.0 <= tol_val <= 1.0):
            raise ValueError(f"budget_tolerance must be in [0, 1], got {tol_val}")
        if min_seeds < 2:
            raise ValueError(f"min_seeds must be >= 2 for paired tests, got {min_seeds}")
        if bootstrap_samples < 0:
            raise ValueError(f"bootstrap_samples must be >= 0, got {bootstrap_samples}")

        self.experiment_id = experiment_id.strip()
        self.baseline = baseline.strip()
        self.metric_name = metric_name.strip()
        self.higher_is_better = bool(higher_is_better)
        self.alpha = alpha_val
        self.budget_tolerance = tol_val
        self.min_seeds = int(min_seeds)
        self.bootstrap_samples = int(bootstrap_samples)
        self.bootstrap_seed = int(bootstrap_seed)
        self._runs: dict[str, dict[int, RunRecord]] = {}

    def record(self, run: RunRecord) -> None:
        """Append a run record, rejecting duplicate (variant, seed) pairs."""
        if not isinstance(run, RunRecord):
            raise TypeError("run must be a RunRecord instance")
        variant_runs = self._runs.setdefault(run.variant, {})
        if run.seed in variant_runs:
            raise ValueError(
                f"Duplicate run for variant={run.variant!r}, seed={run.seed}; "
                "ledger is append-only to prevent silent overwrites."
            )
        variant_runs[run.seed] = run

    def record_many(self, runs: Iterable[RunRecord]) -> None:
        for run in runs:
            self.record(run)

    @property
    def variants(self) -> list[str]:
        return sorted(v for v in self._runs if v != self.baseline)

    def _get_variant_runs(self, variant: str) -> dict[int, RunRecord]:
        if variant not in self._runs:
            raise KeyError(f"Unknown variant {variant!r}")
        return self._runs[variant]

    def audit_seeds(self, variant: str) -> SeedAudit:
        if self.baseline not in self._runs:
            raise KeyError(f"Baseline {self.baseline!r} has no recorded runs")
        base_runs = self._runs[self.baseline]
        var_runs = self._get_variant_runs(variant)

        base_seeds = sorted(base_runs)
        var_seeds = sorted(var_runs)
        base_set = set(base_seeds)
        var_set = set(var_seeds)

        paired = sorted(base_set & var_set)
        missing = sorted(base_set - var_set)
        extra = sorted(var_set - base_set)

        violations: list[str] = []
        if len(paired) < self.min_seeds:
            violations.append(
                f"Only {len(paired)} paired seed(s) found; at least {self.min_seeds} required."
            )
        if missing:
            violations.append(f"Variant {variant!r} is missing baseline seeds: {missing}.")
        if extra:
            violations.append(f"Variant {variant!r} has unpaired extra seeds: {extra}.")

        return SeedAudit(
            baseline_seeds=base_seeds,
            variant_seeds=var_seeds,
            paired_seeds=paired,
            missing_from_variant=missing,
            extra_in_variant=extra,
            min_seeds_required=self.min_seeds,
            complete=len(violations) == 0,
            violations=violations,
        )

    def audit_budget(self, variant: str) -> BudgetAudit:
        if self.baseline not in self._runs:
            raise KeyError(f"Baseline {self.baseline!r} has no recorded runs")
        base_runs = self._runs[self.baseline]
        var_runs = self._get_variant_runs(variant)

        paired_seeds = sorted(set(base_runs) & set(var_runs))
        if paired_seeds:
            base_sample = [base_runs[s] for s in paired_seeds]
            var_sample = [var_runs[s] for s in paired_seeds]
        else:
            base_sample = [base_runs[s] for s in sorted(base_runs)]
            var_sample = [var_runs[s] for s in sorted(var_runs)]

        base_compute = sum(r.budget.compute_units for r in base_sample) / len(base_sample)
        var_compute = sum(r.budget.compute_units for r in var_sample) / len(var_sample)
        compute_ratio = var_compute / base_compute

        base_wall = sum(r.budget.wall_clock_seconds for r in base_sample) / len(base_sample)
        var_wall = sum(r.budget.wall_clock_seconds for r in var_sample) / len(var_sample)
        wall_ratio = var_wall / base_wall

        base_tokens = [r.budget.token_budget for r in base_sample if r.budget.token_budget is not None]
        var_tokens = [r.budget.token_budget for r in var_sample if r.budget.token_budget is not None]

        violations: list[str] = []
        max_ratio = 1.0 + self.budget_tolerance

        if compute_ratio > max_ratio:
            violations.append(
                f"Compute budget exceeded tolerance: ratio={compute_ratio:.4f} > {max_ratio:.4f}."
            )
        if wall_ratio > max_ratio:
            violations.append(
                f"Wall-clock budget exceeded tolerance: ratio={wall_ratio:.4f} > {max_ratio:.4f}."
            )

        token_ratio: float | None = None
        if base_tokens or var_tokens:
            if len(base_tokens) != len(base_sample) or len(var_tokens) != len(var_sample):
                violations.append("Incomplete token_budget annotations across baseline/variant runs.")
            else:
                base_mean_tok = sum(base_tokens) / len(base_tokens)
                var_mean_tok = sum(var_tokens) / len(var_tokens)
                token_ratio = var_mean_tok / base_mean_tok
                if token_ratio > max_ratio:
                    violations.append(
                        f"Token budget exceeded tolerance: ratio={token_ratio:.4f} > {max_ratio:.4f}."
                    )

        return BudgetAudit(
            baseline_mean_compute=base_compute,
            variant_mean_compute=var_compute,
            compute_ratio=compute_ratio,
            baseline_mean_wall_clock=base_wall,
            variant_mean_wall_clock=var_wall,
            wall_clock_ratio=wall_ratio,
            token_ratio=token_ratio,
            tolerance_ratio=self.budget_tolerance,
            matched=len(violations) == 0,
            violations=violations,
        )

    def compare(self, variant: str) -> PairedComparison:
        if variant == self.baseline:
            raise ValueError("Cannot compare baseline against itself")

        seed_audit = self.audit_seeds(variant)
        budget_audit = self.audit_budget(variant)
        base_runs = self._runs[self.baseline]
        var_runs = self._runs[variant]

        paired = seed_audit.paired_seeds
        if paired:
            base_vals = [base_runs[s].metric for s in paired]
            var_vals = [var_runs[s].metric for s in paired]
            base_mean = sum(base_vals) / len(base_vals)
            var_mean = sum(var_vals) / len(var_vals)
            raw_diffs = [v - b for b, v in zip(base_vals, var_vals)]
            sign = 1.0 if self.higher_is_better else -1.0
            signed_diffs = [sign * d for d in raw_diffs]
        else:
            base_mean = 0.0
            var_mean = 0.0
            raw_diffs = []
            signed_diffs = []

        t_stat, p_val, signed_gain, std_diff, cohens_dz = paired_t_test(signed_diffs)
        raw_mean_diff = sum(raw_diffs) / len(raw_diffs) if raw_diffs else 0.0
        ci_low, ci_high = _bootstrap_ci(
            signed_diffs,
            alpha=self.alpha,
            samples=self.bootstrap_samples,
            seed=self.bootstrap_seed,
        )
        significant = len(paired) >= self.min_seeds and p_val < self.alpha

        reasons: list[str] = []
        if not seed_audit.complete:
            verdict = "REJECT_SEEDS"
            reasons.extend(seed_audit.violations)
        elif not budget_audit.matched:
            verdict = "REJECT_BUDGET"
            reasons.extend(budget_audit.violations)
        elif signed_gain > 0.0 and significant:
            verdict = "PROMOTE"
            reasons.append(
                f"Statistically significant gain ({signed_gain:+.6f}, p={p_val:.6f} < {self.alpha}) "
                "under matched seeds and budget."
            )
        elif signed_gain <= 0.0 and significant:
            verdict = "REJECT_NO_GAIN"
            reasons.append(
                f"Statistically significant regression ({signed_gain:+.6f}, p={p_val:.6f} < {self.alpha})."
            )
        else:
            verdict = "INCONCLUSIVE"
            reasons.append(
                f"No statistically significant improvement (gain={signed_gain:+.6f}, p={p_val:.6f} >= {self.alpha})."
            )

        return PairedComparison(
            baseline=self.baseline,
            variant=variant,
            metric_name=self.metric_name,
            higher_is_better=self.higher_is_better,
            n_paired=len(paired),
            baseline_mean=base_mean,
            variant_mean=var_mean,
            raw_mean_diff=raw_mean_diff,
            signed_gain=signed_gain,
            std_diff=std_diff,
            cohens_dz=cohens_dz,
            t_statistic=t_stat,
            p_value_two_sided=p_val,
            bootstrap_ci_low=ci_low,
            bootstrap_ci_high=ci_high,
            alpha=self.alpha,
            significant=significant,
            budget_audit=budget_audit,
            seed_audit=seed_audit,
            verdict=verdict,
            reasons=reasons,
        )

    def digest(self) -> str:
        """Compute deterministic SHA-256 digest of all ledger settings and runs."""
        canonical_runs = []
        for variant in sorted(self._runs):
            for seed in sorted(self._runs[variant]):
                canonical_runs.append(self._runs[variant][seed].to_dict())
        payload = {
            "experiment_id": self.experiment_id,
            "baseline": self.baseline,
            "metric_name": self.metric_name,
            "higher_is_better": self.higher_is_better,
            "alpha": self.alpha,
            "budget_tolerance": self.budget_tolerance,
            "min_seeds": self.min_seeds,
            "runs": canonical_runs,
        }
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    def evaluate(self) -> AblationReport:
        """Evaluate every variant against the baseline and produce a deterministic report."""
        if self.baseline not in self._runs:
            raise KeyError(f"Baseline {self.baseline!r} has no recorded runs")
        comparisons = [self.compare(variant) for variant in self.variants]
        promoted = [c.variant for c in comparisons if c.verdict == "PROMOTE"]
        return AblationReport(
            experiment_id=self.experiment_id,
            baseline=self.baseline,
            metric_name=self.metric_name,
            higher_is_better=self.higher_is_better,
            alpha=self.alpha,
            budget_tolerance=self.budget_tolerance,
            min_seeds=self.min_seeds,
            comparisons=comparisons,
            promoted_variants=promoted,
            ledger_digest=self.digest(),
        )

    def to_dict(self) -> dict[str, Any]:
        runs = []
        for variant in sorted(self._runs):
            for seed in sorted(self._runs[variant]):
                runs.append(self._runs[variant][seed].to_dict())
        return {
            "experiment_id": self.experiment_id,
            "baseline": self.baseline,
            "metric_name": self.metric_name,
            "higher_is_better": self.higher_is_better,
            "alpha": self.alpha,
            "budget_tolerance": self.budget_tolerance,
            "min_seeds": self.min_seeds,
            "bootstrap_samples": self.bootstrap_samples,
            "bootstrap_seed": self.bootstrap_seed,
            "runs": runs,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> AblationLedger:
        ledger = cls(
            experiment_id=str(data["experiment_id"]),
            baseline=str(data["baseline"]),
            metric_name=str(data.get("metric_name", "score")),
            higher_is_better=bool(data.get("higher_is_better", True)),
            alpha=float(data.get("alpha", 0.05)),
            budget_tolerance=float(data.get("budget_tolerance", 0.05)),
            min_seeds=int(data.get("min_seeds", 3)),
            bootstrap_samples=int(data.get("bootstrap_samples", 2000)),
            bootstrap_seed=int(data.get("bootstrap_seed", 0)),
        )
        for run_dict in data.get("runs", []):
            ledger.record(RunRecord.from_dict(run_dict))
        return ledger
