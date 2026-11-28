"""Production extensions for ablation-ledger: bootstrap p-values, Holm-Bonferroni, and tables."""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass
from typing import Any, Mapping, Sequence

from .core import (
    AblationLedger,
    AblationReport,
    BudgetSpec,
    RunRecord,
    _require_finite,
)

_LATEX_ESCAPES = (
    ("\\", r"\textbackslash{}"),
    ("&", r"\&"),
    ("%", r"\%"),
    ("$", r"\$"),
    ("#", r"\#"),
    ("_", r"\_"),
    ("{", r"\{"),
    ("}", r"\}"),
    ("~", r"\textasciitilde{}"),
    ("^", r"\textasciicircum{}"),
)


def _escape_latex(text: str) -> str:
    out = text
    for src, dst in _LATEX_ESCAPES:
        out = out.replace(src, dst)
    return out


def _escape_markdown(text: str) -> str:
    return text.replace("\\", "\\\\").replace("|", r"\|").replace("\n", " ")


@dataclass(frozen=True)
class BootstrapTestResult:
    """Result of a deterministic paired bootstrap hypothesis test."""

    observed_mean: float
    p_value: float
    ci_low: float
    ci_high: float
    n_paired: int
    samples: int
    seed: int
    alternative: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "observed_mean": round(self.observed_mean, 6),
            "p_value": round(self.p_value, 6),
            "ci_low": round(self.ci_low, 6),
            "ci_high": round(self.ci_high, 6),
            "n_paired": self.n_paired,
            "samples": self.samples,
            "seed": self.seed,
            "alternative": self.alternative,
        }


def bootstrap_paired_p_value(
    diffs: Sequence[float],
    *,
    samples: int = 2000,
    seed: int = 0,
    alpha: float = 0.05,
    alternative: str = "two-sided",
) -> BootstrapTestResult:
    """Compute a deterministic paired-resampling bootstrap p-value and CI under H0: mean(diff) = 0.

    Uses null-centered bootstrap resampling with Phipson-Smyth finite-sample correction
    ``(extreme_count + 1) / (samples + 1)`` so p-values remain strictly positive and calibrated.
    """
    if isinstance(samples, bool) or not isinstance(samples, int) or samples < 1:
        raise ValueError(f"samples must be an integer >= 1, got {samples!r}")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise TypeError(f"seed must be an int, got {type(seed).__name__}")
    alpha_val = _require_finite(alpha, "alpha")
    if not (0.0 < alpha_val < 1.0):
        raise ValueError(f"alpha must be in (0, 1), got {alpha_val}")
    if alternative not in ("two-sided", "greater", "less"):
        raise ValueError(
            f"alternative must be 'two-sided', 'greater', or 'less', got {alternative!r}"
        )

    values = [_require_finite(d, f"diffs[{i}]") for i, d in enumerate(diffs)]
    n = len(values)
    if n == 0:
        return BootstrapTestResult(
            observed_mean=0.0,
            p_value=1.0,
            ci_low=0.0,
            ci_high=0.0,
            n_paired=0,
            samples=samples,
            seed=seed,
            alternative=alternative,
        )

    obs_mean = sum(values) / n
    if n == 1:
        return BootstrapTestResult(
            observed_mean=obs_mean,
            p_value=1.0,
            ci_low=obs_mean,
            ci_high=obs_mean,
            n_paired=1,
            samples=samples,
            seed=seed,
            alternative=alternative,
        )

    centered = [v - obs_mean for v in values]
    rng = random.Random(seed)
    eps = 1e-15
    abs_obs = abs(obs_mean)
    extreme = 0
    boot_means: list[float] = []
    randrange = rng.randrange

    for _ in range(samples):
        null_total = 0.0
        raw_total = 0.0
        for _ in range(n):
            idx = randrange(n)
            null_total += centered[idx]
            raw_total += values[idx]
        null_mean = null_total / n
        boot_means.append(raw_total / n)

        if alternative == "two-sided":
            if abs(null_mean) >= abs_obs - eps:
                extreme += 1
        elif alternative == "greater":
            if null_mean >= obs_mean - eps:
                extreme += 1
        else:
            if null_mean <= obs_mean + eps:
                extreme += 1

    if abs_obs <= eps:
        p_val = 1.0
    else:
        p_val = (extreme + 1) / (samples + 1)

    boot_means.sort()
    low_idx = max(0, min(samples - 1, int(math.floor((alpha_val / 2.0) * samples))))
    high_idx = max(0, min(samples - 1, int(math.ceil((1.0 - alpha_val / 2.0) * samples)) - 1))

    return BootstrapTestResult(
        observed_mean=obs_mean,
        p_value=p_val,
        ci_low=boot_means[low_idx],
        ci_high=boot_means[high_idx],
        n_paired=n,
        samples=samples,
        seed=seed,
        alternative=alternative,
    )


@dataclass(frozen=True)
class HolmBonferroniEntry:
    """Single hypothesis result after Holm-Bonferroni step-down correction."""

    label: str
    raw_p_value: float
    adjusted_p_value: float
    rank: int
    threshold: float
    rejected: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "label": self.label,
            "raw_p_value": round(self.raw_p_value, 6),
            "adjusted_p_value": round(self.adjusted_p_value, 6),
            "rank": self.rank,
            "threshold": round(self.threshold, 6),
            "rejected": self.rejected,
        }


def holm_bonferroni_adjust(
    p_values: Mapping[str, float] | Sequence[float],
    *,
    alpha: float = 0.05,
) -> list[HolmBonferroniEntry]:
    """Apply Holm-Bonferroni step-down FWER correction to a family of p-values.

    Returns entries in the original input order.
    """
    alpha_val = _require_finite(alpha, "alpha")
    if not (0.0 < alpha_val < 1.0):
        raise ValueError(f"alpha must be in (0, 1), got {alpha_val}")

    if isinstance(p_values, Mapping):
        items = [(str(k), _require_finite(v, f"p_values[{k!r}]")) for k, v in p_values.items()]
    else:
        items = [(f"H{i}", _require_finite(v, f"p_values[{i}]")) for i, v in enumerate(p_values)]

    m = len(items)
    if m == 0:
        return []

    for label, p in items:
        if not (0.0 <= p <= 1.0):
            raise ValueError(f"p-value for {label!r} must be in [0, 1], got {p}")

    # Deterministic sort by (raw_p_value, original_index)
    indexed = sorted(enumerate(items), key=lambda pair: (pair[1][1], pair[0]))

    results: list[HolmBonferroniEntry | None] = [None] * m
    running_max = 0.0
    for rank_idx, (orig_idx, (label, raw_p)) in enumerate(indexed):
        remaining = m - rank_idx
        adjusted = min(1.0, max(running_max, raw_p * remaining))
        running_max = adjusted
        threshold = alpha_val / remaining
        rejected = adjusted < alpha_val
        results[orig_idx] = HolmBonferroniEntry(
            label=label,
            raw_p_value=raw_p,
            adjusted_p_value=adjusted,
            rank=rank_idx + 1,
            threshold=threshold,
            rejected=rejected,
        )

    return [entry for entry in results if entry is not None]


@dataclass(frozen=True)
class HolmBonferroniReport:
    """Multiple-comparison corrected ablation report."""

    experiment_id: str
    alpha: float
    entries: list[HolmBonferroniEntry]
    adjusted_verdicts: dict[str, str]
    promoted_variants: list[str]
    demoted_variants: list[str]

    def entry_for(self, variant: str) -> HolmBonferroniEntry:
        for entry in self.entries:
            if entry.label == variant:
                return entry
        raise KeyError(f"No Holm-Bonferroni entry for variant {variant!r}")

    def to_dict(self) -> dict[str, Any]:
        return {
            "experiment_id": self.experiment_id,
            "alpha": self.alpha,
            "entries": [e.to_dict() for e in self.entries],
            "adjusted_verdicts": dict(self.adjusted_verdicts),
            "promoted_variants": list(self.promoted_variants),
            "demoted_variants": list(self.demoted_variants),
        }


def apply_holm_bonferroni(
    report: AblationReport,
    *,
    alpha: float | None = None,
    p_values_override: Mapping[str, float] | None = None,
) -> HolmBonferroniReport:
    """Apply Holm-Bonferroni FWER control across all variant comparisons in an AblationReport."""
    eff_alpha = report.alpha if alpha is None else alpha
    raw_map: dict[str, float] = {}
    for comp in report.comparisons:
        if p_values_override is not None and comp.variant in p_values_override:
            raw_map[comp.variant] = p_values_override[comp.variant]
        else:
            raw_map[comp.variant] = comp.p_value_two_sided

    entries = holm_bonferroni_adjust(raw_map, alpha=eff_alpha)
    entry_by_variant = {e.label: e for e in entries}

    adjusted_verdicts: dict[str, str] = {}
    promoted: list[str] = []
    demoted: list[str] = []

    for comp in report.comparisons:
        entry = entry_by_variant[comp.variant]
        if comp.verdict in ("REJECT_SEEDS", "REJECT_BUDGET"):
            verdict = comp.verdict
        elif entry.rejected and comp.n_paired >= report.min_seeds:
            verdict = "PROMOTE" if comp.signed_gain > 0.0 else "REJECT_NO_GAIN"
        else:
            verdict = "INCONCLUSIVE"

        adjusted_verdicts[comp.variant] = verdict
        if verdict == "PROMOTE":
            promoted.append(comp.variant)
        if comp.verdict == "PROMOTE" and verdict != "PROMOTE":
            demoted.append(comp.variant)

    return HolmBonferroniReport(
        experiment_id=report.experiment_id,
        alpha=eff_alpha,
        entries=entries,
        adjusted_verdicts=adjusted_verdicts,
        promoted_variants=promoted,
        demoted_variants=demoted,
    )


def render_markdown_table(
    report: AblationReport,
    *,
    holm: HolmBonferroniReport | None = None,
    precision: int = 4,
    include_ci: bool = True,
    include_budget: bool = True,
) -> str:
    """Render an AblationReport as a GitHub-Flavored Markdown table."""
    if precision < 0:
        raise ValueError(f"precision must be >= 0, got {precision}")

    headers = ["Variant", "Seeds", f"Mean ({report.metric_name})", "Signed Gain"]
    align = ["---", "---:", "---:", "---:"]
    if include_ci:
        headers.append(f"{int(round((1.0 - report.alpha) * 100))}% CI")
        align.append("---:")
    headers.append("p-value")
    align.append("---:")
    if holm is not None:
        headers.append("Holm p")
        align.append("---:")
    if include_budget:
        headers.append("Compute Ratio")
        align.append("---:")
    headers.append("Verdict")
    align.append("---")

    lines = [
        "| " + " | ".join(headers) + " |",
        "| " + " | ".join(align) + " |",
    ]

    # Baseline summary row (derived from first comparison with paired seeds, if any)
    base_comp = next((c for c in report.comparisons if c.n_paired > 0), None)
    base_mean_str = f"{base_comp.baseline_mean:.{precision}f}" if base_comp is not None else "—"
    base_seeds_str = str(len(base_comp.seed_audit.baseline_seeds)) if base_comp is not None else "0"
    base_row = [_escape_markdown(report.baseline), base_seeds_str, base_mean_str, "0.0000" if precision == 4 else f"{0.0:.{precision}f}"]
    if include_ci:
        base_row.append("—")
    base_row.append("—")
    if holm is not None:
        base_row.append("—")
    if include_budget:
        base_row.append("1.00x")
    base_row.append("BASELINE")
    lines.append("| " + " | ".join(base_row) + " |")

    for comp in report.comparisons:
        verdict = holm.adjusted_verdicts[comp.variant] if holm is not None else comp.verdict
        name = _escape_markdown(comp.variant)
        if verdict == "PROMOTE":
            name = f"**{name}**"
        row = [
            name,
            str(comp.n_paired),
            f"{comp.variant_mean:.{precision}f}",
            f"{comp.signed_gain:+.{precision}f}",
        ]
        if include_ci:
            row.append(f"[{comp.bootstrap_ci_low:+.{precision}f}, {comp.bootstrap_ci_high:+.{precision}f}]")
        row.append(f"{comp.p_value_two_sided:.{precision}f}")
        if holm is not None:
            adj_p = holm.entry_for(comp.variant).adjusted_p_value
            row.append(f"{adj_p:.{precision}f}")
        if include_budget:
            row.append(f"{comp.budget_audit.compute_ratio:.2f}x")
        row.append(verdict)
        lines.append("| " + " | ".join(row) + " |")

    return "\n".join(lines)


def render_latex_table(
    report: AblationReport,
    *,
    holm: HolmBonferroniReport | None = None,
    caption: str | None = None,
    label: str | None = None,
    precision: int = 4,
    include_ci: bool = True,
    include_budget: bool = True,
) -> str:
    """Render an AblationReport as a publication-ready LaTeX booktabs table."""
    if precision < 0:
        raise ValueError(f"precision must be >= 0, got {precision}")

    col_spec = ["l", "r", "r", "r"]
    headers = [
        "Variant",
        "Seeds",
        f"Mean ({_escape_latex(report.metric_name)})",
        "Signed Gain",
    ]
    if include_ci:
        col_spec.append("r")
        headers.append(f"{int(round((1.0 - report.alpha) * 100))}\\% CI")
    col_spec.append("r")
    headers.append("$p$")
    if holm is not None:
        col_spec.append("r")
        headers.append("$p_{\\text{Holm}}$")
    if include_budget:
        col_spec.append("r")
        headers.append("Compute")
    col_spec.append("l")
    headers.append("Verdict")

    cap_text = (
        _escape_latex(caption)
        if caption is not None
        else f"Ablation results for {_escape_latex(report.experiment_id)} ({_escape_latex(report.metric_name)})."
    )
    lbl_text = label if label is not None else f"tab:{report.experiment_id}"

    lines = [
        r"\begin{table}[t]",
        r"\centering",
        f"\\begin{{tabular}}{{{''.join(col_spec)}}}",
        r"\toprule",
        " & ".join(headers) + r" \\",
        r"\midrule",
    ]

    base_comp = next((c for c in report.comparisons if c.n_paired > 0), None)
    base_mean_str = f"{base_comp.baseline_mean:.{precision}f}" if base_comp is not None else "--"
    base_seeds_str = str(len(base_comp.seed_audit.baseline_seeds)) if base_comp is not None else "0"
    base_cells = [
        _escape_latex(report.baseline),
        base_seeds_str,
        base_mean_str,
        f"{0.0:.{precision}f}",
    ]
    if include_ci:
        base_cells.append("--")
    base_cells.append("--")
    if holm is not None:
        base_cells.append("--")
    if include_budget:
        base_cells.append("1.00$\\times$")
    base_cells.append("BASELINE")
    lines.append(" & ".join(base_cells) + r" \\")

    for comp in report.comparisons:
        verdict = holm.adjusted_verdicts[comp.variant] if holm is not None else comp.verdict
        name = _escape_latex(comp.variant)
        if verdict == "PROMOTE":
            name = f"\\textbf{{{name}}}"
        cells = [
            name,
            str(comp.n_paired),
            f"{comp.variant_mean:.{precision}f}",
            f"{comp.signed_gain:+.{precision}f}",
        ]
        if include_ci:
            cells.append(f"[{comp.bootstrap_ci_low:+.{precision}f}, {comp.bootstrap_ci_high:+.{precision}f}]")
        cells.append(f"{comp.p_value_two_sided:.{precision}f}")
        if holm is not None:
            adj_p = holm.entry_for(comp.variant).adjusted_p_value
            cells.append(f"{adj_p:.{precision}f}")
        if include_budget:
            cells.append(f"{comp.budget_audit.compute_ratio:.2f}$\\times$")
        cells.append(_escape_latex(verdict))
        lines.append(" & ".join(cells) + r" \\")

    lines.extend(
        [
            r"\bottomrule",
            r"\end{tabular}",
            f"\\caption{{{cap_text}}}",
            f"\\label{{{lbl_text}}}",
            r"\end{table}",
        ]
    )
    return "\n".join(lines)


def render_ablation_table(
    report: AblationReport,
    *,
    fmt: str = "markdown",
    holm: HolmBonferroniReport | None = None,
    precision: int = 4,
    include_ci: bool = True,
    include_budget: bool = True,
    caption: str | None = None,
    label: str | None = None,
) -> str:
    """Render an AblationReport in either Markdown or LaTeX format."""
    norm = fmt.strip().lower()
    if norm in ("markdown", "md"):
        return render_markdown_table(
            report,
            holm=holm,
            precision=precision,
            include_ci=include_ci,
            include_budget=include_budget,
        )
    if norm in ("latex", "tex"):
        return render_latex_table(
            report,
            holm=holm,
            caption=caption,
            label=label,
            precision=precision,
            include_ci=include_ci,
            include_budget=include_budget,
        )
    raise ValueError(f"Unsupported table format {fmt!r}; expected 'markdown' or 'latex'.")


def run_benchmark(
    *,
    num_variants: int = 10,
    num_seeds: int = 8,
    bootstrap_samples: int = 250,
    seed: int = 42,
) -> dict[str, Any]:
    """Run a fast, deterministic scale benchmark covering ingestion, audits, bootstrap p-values, Holm-Bonferroni, and tables."""
    if num_variants < 4:
        raise ValueError(f"num_variants must be >= 4, got {num_variants}")
    if num_seeds < 3:
        raise ValueError(f"num_seeds must be >= 3, got {num_seeds}")

    t0 = time.perf_counter()
    rng = random.Random(seed)
    seeds = [100 + i for i in range(num_seeds)]

    ledger = AblationLedger(
        experiment_id="bench-ablation-scale",
        baseline="baseline",
        metric_name="exact_match",
        higher_is_better=True,
        alpha=0.05,
        budget_tolerance=0.05,
        min_seeds=num_seeds,
        bootstrap_samples=bootstrap_samples,
        bootstrap_seed=seed,
    )

    base_scores = [0.70 + rng.gauss(0.0, 0.008) for _ in seeds]
    for s, m in zip(seeds, base_scores):
        ledger.record(
            RunRecord(
                variant="baseline",
                seed=s,
                metric=m,
                budget=BudgetSpec(compute_units=100.0, wall_clock_seconds=600.0, token_budget=500_000),
                config_hash="base-bench",
            )
        )

    variant_diffs: dict[str, list[float]] = {}
    for idx in range(num_variants):
        vname = f"variant_{idx:02d}"
        if idx % 5 == 0:
            # Strong matched-budget gain
            delta_mean, compute, used_seeds = 0.030, 102.0, seeds
        elif idx % 5 == 1:
            # Marginal gain (candidate for Holm demotion)
            delta_mean, compute, used_seeds = 0.006, 101.0, seeds
        elif idx % 5 == 2:
            # Null variant
            delta_mean, compute, used_seeds = 0.000, 100.0, seeds
        elif idx % 5 == 3:
            # Budget overrun
            delta_mean, compute, used_seeds = 0.045, 120.0, seeds
        else:
            # Missing one seed
            delta_mean, compute, used_seeds = 0.025, 100.0, seeds[:-1]

        diffs: list[float] = []
        for s, b_score in zip(used_seeds, base_scores):
            noise = rng.gauss(0.0, 0.005)
            v_score = b_score + delta_mean + noise
            diffs.append(v_score - b_score)
            ledger.record(
                RunRecord(
                    variant=vname,
                    seed=s,
                    metric=v_score,
                    budget=BudgetSpec(compute_units=compute, wall_clock_seconds=605.0, token_budget=500_000),
                    config_hash=f"cfg-{idx:02d}",
                )
            )
        variant_diffs[vname] = diffs

    report = ledger.evaluate()
    boot_p: dict[str, float] = {}
    for idx, comp in enumerate(report.comparisons):
        res = bootstrap_paired_p_value(
            variant_diffs[comp.variant],
            samples=bootstrap_samples,
            seed=seed + idx + 1,
            alpha=report.alpha,
        )
        boot_p[comp.variant] = res.p_value

    holm = apply_holm_bonferroni(report, p_values_override=boot_p)
    md_table = render_markdown_table(report, holm=holm)
    tex_table = render_latex_table(report, holm=holm)

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    total_runs = num_seeds + sum(len(d) for d in variant_diffs.values())

    verdicts = list(holm.adjusted_verdicts.values())
    return {
        "benchmark": "ablation-ledger-scale",
        "config": {
            "num_variants": num_variants,
            "num_seeds": num_seeds,
            "total_runs": total_runs,
            "bootstrap_samples": bootstrap_samples,
            "seed": seed,
        },
        "counts": {
            "promoted_raw": len(report.promoted_variants),
            "promoted_holm": len(holm.promoted_variants),
            "demoted_by_holm": len(holm.demoted_variants),
            "rejected_budget": verdicts.count("REJECT_BUDGET"),
            "rejected_seeds": verdicts.count("REJECT_SEEDS"),
            "inconclusive": verdicts.count("INCONCLUSIVE"),
        },
        "table_bytes": {
            "markdown": len(md_table.encode("utf-8")),
            "latex": len(tex_table.encode("utf-8")),
        },
        "ledger_digest": report.ledger_digest,
        "elapsed_ms": round(elapsed_ms, 3),
        "runs_per_sec": round(total_runs / max(elapsed_ms / 1000.0, 1e-9), 2),
    }
