"""Production extensions for eval-gate: Wilson CIs, multi-baseline diffing, CI exporters, and benchmarks."""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
import time
from typing import Any, Sequence
import xml.etree.ElementTree as ET

from eval_gate.core import (
    LOWER_IS_BETTER_METRICS,
    OVERALL_SLICE,
    SUPPORTED_METRICS,
    CandidateRun,
    ComparisonOp,
    GatePolicy,
    GateRule,
    HoldoutDataset,
    HoldoutExample,
    PredictionRecord,
    ReleaseGateReport,
    Severity,
    SliceMetrics,
    compute_slice_metrics,
    evaluate_release_gate,
)

WILSON_Z_95 = 1.959963984540054

RATE_METRICS: frozenset[str] = frozenset(
    {
        "exact_match_rate",
        "mean_score",
        "safety_flag_rate",
        "coverage_rate",
    }
)


@dataclass(frozen=True)
class WilsonInterval:
    """Wilson score confidence interval for a binomial proportion."""

    rate: float
    lower: float
    upper: float
    sample_size: int
    confidence: float = 0.95
    z_score: float = WILSON_Z_95

    @property
    def width(self) -> float:
        return self.upper - self.lower

    def to_dict(self) -> dict[str, Any]:
        return {
            "rate": round(self.rate, 6),
            "lower": round(self.lower, 6),
            "upper": round(self.upper, 6),
            "width": round(self.width, 6),
            "sample_size": self.sample_size,
            "confidence": self.confidence,
            "z_score": round(self.z_score, 6),
        }


def wilson_score_interval(
    successes: float,
    trials: float,
    *,
    z: float = WILSON_Z_95,
    confidence: float = 0.95,
) -> WilsonInterval:
    """Compute a deterministic Wilson score confidence interval.

    Handles edge cases cleanly, including zero trials and boundary proportions (0.0 or 1.0).
    """
    if not math.isfinite(successes) or not math.isfinite(trials):
        raise ValueError("successes and trials must be finite numbers")
    if trials < 0.0:
        raise ValueError(f"trials must be >= 0, got {trials}")
    if successes < -1e-9 or successes > trials + 1e-9:
        raise ValueError(f"successes ({successes}) must be in [0, trials ({trials})]")
    if not math.isfinite(z) or z <= 0.0:
        raise ValueError(f"z must be a finite positive float, got {z}")
    if not math.isfinite(confidence) or not (0.0 < confidence < 1.0):
        raise ValueError(f"confidence must be in (0, 1), got {confidence}")

    sample_size = int(round(trials))
    if trials == 0.0:
        return WilsonInterval(
            rate=0.0,
            lower=0.0,
            upper=1.0,
            sample_size=0,
            confidence=confidence,
            z_score=z,
        )

    clamped_successes = min(max(successes, 0.0), trials)
    p = clamped_successes / trials
    z2 = z * z
    denom = 1.0 + z2 / trials
    center = (p + z2 / (2.0 * trials)) / denom
    variance_term = (p * (1.0 - p) + z2 / (4.0 * trials)) / trials
    margin = (z * math.sqrt(max(0.0, variance_term))) / denom

    lower = 0.0 if clamped_successes == 0.0 else max(0.0, center - margin)
    upper = 1.0 if clamped_successes == trials else min(1.0, center + margin)
    return WilsonInterval(
        rate=p,
        lower=lower,
        upper=upper,
        sample_size=sample_size,
        confidence=confidence,
        z_score=z,
    )


def compute_slice_confidence_intervals(
    slice_metrics: dict[str, SliceMetrics],
    *,
    metric: str = "exact_match_rate",
    z: float = WILSON_Z_95,
    confidence: float = 0.95,
) -> dict[str, WilsonInterval]:
    """Compute Wilson 95% confidence intervals for a rate metric across all slices."""
    if metric not in RATE_METRICS:
        raise ValueError(
            f"unsupported rate metric {metric!r}; expected one of {sorted(RATE_METRICS)}"
        )

    intervals: dict[str, WilsonInterval] = {}
    for slice_name, sm in sorted(slice_metrics.items()):
        trials = float(sm.sample_count)
        if metric == "coverage_rate":
            successes = float(sm.covered_count)
        else:
            rate = min(max(sm.metric_value(metric), 0.0), 1.0)
            successes = rate * trials
        intervals[slice_name] = wilson_score_interval(
            successes,
            trials,
            z=z,
            confidence=confidence,
        )
    return intervals


@dataclass(frozen=True)
class MetricDelta:
    """Metric difference between a candidate run and a single baseline run."""

    metric: str
    candidate: float
    baseline: float
    delta: float
    improved: bool
    regressed: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "metric": self.metric,
            "candidate": round(self.candidate, 6),
            "baseline": round(self.baseline, 6),
            "delta": round(self.delta, 6),
            "improved": self.improved,
            "regressed": self.regressed,
        }


@dataclass(frozen=True)
class BaselineComparison:
    """Slice-by-slice metric diff against one baseline run."""

    baseline_run_id: str
    baseline_model_version: str
    slice_deltas: dict[str, dict[str, MetricDelta]]
    regressions_count: int
    improvements_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "baseline_run_id": self.baseline_run_id,
            "baseline_model_version": self.baseline_model_version,
            "regressions_count": self.regressions_count,
            "improvements_count": self.improvements_count,
            "slice_deltas": {
                s_name: {m_name: md.to_dict() for m_name, md in sorted(m_map.items())}
                for s_name, m_map in sorted(self.slice_deltas.items())
            },
        }


@dataclass(frozen=True)
class MultiBaselineDiff:
    """Aggregated diff comparing one candidate run against multiple baselines."""

    candidate_run_id: str
    candidate_model_version: str
    dataset_id: str
    comparisons: tuple[BaselineComparison, ...]
    worst_regressions: tuple[dict[str, Any], ...]

    def to_dict(self) -> dict[str, Any]:
        return {
            "candidate_run_id": self.candidate_run_id,
            "candidate_model_version": self.candidate_model_version,
            "dataset_id": self.dataset_id,
            "baseline_count": len(self.comparisons),
            "comparisons": [comp.to_dict() for comp in self.comparisons],
            "worst_regressions": list(self.worst_regressions),
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=True)


def diff_against_baselines(
    holdout: HoldoutDataset,
    candidate: CandidateRun,
    baselines: Sequence[CandidateRun],
    *,
    metrics: Sequence[str] | None = None,
    tolerance: float = 1e-12,
) -> MultiBaselineDiff:
    """Compare a candidate run against multiple baselines across all holdout slices."""
    if not baselines:
        raise ValueError("baselines must contain at least one CandidateRun")
    if tolerance < 0.0 or not math.isfinite(tolerance):
        raise ValueError(f"tolerance must be finite and >= 0, got {tolerance}")

    seen_ids: set[str] = set()
    for base in baselines:
        if base.run_id in seen_ids:
            raise ValueError(f"duplicate baseline run_id: {base.run_id!r}")
        seen_ids.add(base.run_id)

    selected_metrics = tuple(sorted(SUPPORTED_METRICS)) if metrics is None else tuple(metrics)
    if not selected_metrics:
        raise ValueError("metrics must be non-empty")
    for metric_name in selected_metrics:
        if metric_name not in SUPPORTED_METRICS:
            raise ValueError(
                f"unsupported metric {metric_name!r}; expected one of {sorted(SUPPORTED_METRICS)}"
            )

    candidate_slices = compute_slice_metrics(holdout, candidate)
    comparisons: list[BaselineComparison] = []
    worst_by_key: dict[tuple[str, str], tuple[float, dict[str, Any]]] = {}

    for base in baselines:
        base_slices = compute_slice_metrics(holdout, base)
        slice_deltas: dict[str, dict[str, MetricDelta]] = {}
        regressions_count = 0
        improvements_count = 0

        for slice_name in sorted(candidate_slices.keys()):
            if slice_name not in base_slices:
                continue
            c_sm = candidate_slices[slice_name]
            b_sm = base_slices[slice_name]
            metric_map: dict[str, MetricDelta] = {}

            for metric_name in selected_metrics:
                c_val = c_sm.metric_value(metric_name)
                b_val = b_sm.metric_value(metric_name)
                delta = c_val - b_val

                if metric_name in LOWER_IS_BETTER_METRICS:
                    regressed = delta > tolerance
                    improved = delta < -tolerance
                    regression_magnitude = delta if regressed else 0.0
                else:
                    regressed = delta < -tolerance
                    improved = delta > tolerance
                    regression_magnitude = -delta if regressed else 0.0

                if regressed:
                    regressions_count += 1
                    key = (slice_name, metric_name)
                    entry = {
                        "slice_name": slice_name,
                        "metric": metric_name,
                        "baseline_run_id": base.run_id,
                        "baseline_model_version": base.model_version,
                        "candidate": round(c_val, 6),
                        "baseline": round(b_val, 6),
                        "delta": round(delta, 6),
                        "magnitude": round(regression_magnitude, 6),
                    }
                    prev = worst_by_key.get(key)
                    if prev is None or regression_magnitude > prev[0]:
                        worst_by_key[key] = (regression_magnitude, entry)
                elif improved:
                    improvements_count += 1

                metric_map[metric_name] = MetricDelta(
                    metric=metric_name,
                    candidate=c_val,
                    baseline=b_val,
                    delta=delta,
                    improved=improved,
                    regressed=regressed,
                )

            slice_deltas[slice_name] = metric_map

        comparisons.append(
            BaselineComparison(
                baseline_run_id=base.run_id,
                baseline_model_version=base.model_version,
                slice_deltas=slice_deltas,
                regressions_count=regressions_count,
                improvements_count=improvements_count,
            )
        )

    worst_sorted = tuple(
        item[1]
        for item in sorted(
            worst_by_key.values(),
            key=lambda pair: (
                -pair[0],
                pair[1]["slice_name"],
                pair[1]["metric"],
                pair[1]["baseline_run_id"],
            ),
        )
    )

    return MultiBaselineDiff(
        candidate_run_id=candidate.run_id,
        candidate_model_version=candidate.model_version,
        dataset_id=holdout.dataset_id,
        comparisons=tuple(comparisons),
        worst_regressions=worst_sorted,
    )


def export_junit_xml(
    report: ReleaseGateReport,
    *,
    suite_name: str | None = None,
) -> str:
    """Export a ReleaseGateReport as a deterministic JUnit XML document."""
    name = suite_name or f"eval-gate:{report.policy_id}"
    testcases: list[ET.Element] = []
    failure_count = 0

    # Integrity testcase: holdout lock verification
    lock_case = ET.Element(
        "testcase",
        attrib={
            "classname": "eval_gate.integrity",
            "name": "holdout_lock_verification",
        },
    )
    if not report.holdout_lock_verified:
        failure_count += 1
        fail_el = ET.SubElement(
            lock_case,
            "failure",
            attrib={
                "type": "HoldoutIntegrityError",
                "message": f"Holdout {report.dataset_id} failed SHA-256 lock verification",
            },
        )
        fail_el.text = f"computed_sha256={report.holdout_sha256}"
    testcases.append(lock_case)

    # Integrity testcase: prediction completeness (if missing examples caused a block)
    if report.missing_example_ids:
        completeness_case = ET.Element(
            "testcase",
            attrib={
                "classname": "eval_gate.integrity",
                "name": "prediction_completeness",
            },
        )
        failure_count += 1
        fail_el = ET.SubElement(
            completeness_case,
            "failure",
            attrib={
                "type": "MissingPredictions",
                "message": f"Missing {len(report.missing_example_ids)} holdout predictions",
            },
        )
        fail_el.text = "missing_example_ids=" + ",".join(report.missing_example_ids)
        testcases.append(completeness_case)

    # Rule evaluation testcases
    for ev in report.rule_evaluations:
        case = ET.Element(
            "testcase",
            attrib={
                "classname": f"eval_gate.{ev.slice_name}",
                "name": ev.rule_id,
            },
        )
        if not ev.passed:
            failure_count += 1
            fail_el = ET.SubElement(
                case,
                "failure",
                attrib={
                    "type": f"severity:{ev.severity.value}",
                    "message": ev.reason,
                },
            )
            details = [
                f"slice={ev.slice_name}",
                f"metric={ev.metric}",
                f"operator={ev.operator}",
                f"threshold={ev.threshold:.6f}",
                f"actual={'none' if ev.actual is None else f'{ev.actual:.6f}'}",
            ]
            if ev.baseline is not None:
                details.append(f"baseline={ev.baseline:.6f}")
            if ev.delta is not None:
                details.append(f"delta={ev.delta:+.6f}")
            fail_el.text = "\n".join(details)
        testcases.append(case)

    suite = ET.Element(
        "testsuite",
        attrib={
            "name": name,
            "tests": str(len(testcases)),
            "failures": str(failure_count),
            "errors": "0",
            "skipped": "0",
        },
    )

    props = ET.SubElement(suite, "properties")
    prop_items = (
        ("run_id", report.run_id),
        ("model_version", report.model_version),
        ("dataset_id", report.dataset_id),
        ("dataset_version", report.dataset_version),
        ("policy_id", report.policy_id),
        ("holdout_sha256", report.holdout_sha256),
        ("holdout_lock_verified", str(report.holdout_lock_verified).lower()),
        ("decision", report.decision.value),
        ("deploy_allowed", str(report.deploy_allowed).lower()),
    )
    for key, val in prop_items:
        ET.SubElement(props, "property", attrib={"name": key, "value": val})

    for tc in testcases:
        suite.append(tc)

    ET.indent(suite, space="  ")
    xml_body = ET.tostring(suite, encoding="unicode")
    return f'<?xml version="1.0" encoding="UTF-8"?>\n{xml_body}\n'


def _md_escape(value: str) -> str:
    return value.replace("|", "\\|").replace("\r\n", " ").replace("\n", " ")


def export_github_pr_summary(
    report: ReleaseGateReport,
    *,
    multi_baseline_diff: MultiBaselineDiff | None = None,
    include_wilson_ci: bool = True,
    ci_metric: str = "exact_match_rate",
) -> str:
    """Render a deterministic GitHub PR Check-Summary Markdown report."""
    status_label = report.decision.value.upper()
    deploy_label = "ALLOWED" if report.deploy_allowed else "BLOCKED"
    lock_label = "VERIFIED" if report.holdout_lock_verified else "FAILED"

    lines: list[str] = [
        f"## Eval Gate: `{status_label}` (Deploy: `{deploy_label}`)",
        "",
        f"- **Run ID:** `{_md_escape(report.run_id)}`",
        f"- **Model Version:** `{_md_escape(report.model_version)}`",
        f"- **Holdout:** `{_md_escape(report.dataset_id)}` v`{_md_escape(report.dataset_version)}` "
        f"(Lock: `{lock_label}`, SHA-256: `{report.holdout_sha256[:12]}`)",
        f"- **Policy:** `{_md_escape(report.policy_id)}` "
        f"({report.summary['passed_rules']}/{report.summary['total_rules']} rules passed)",
        "",
    ]

    if report.blocking_reasons:
        lines.append("### Blocking Reasons")
        lines.append("")
        for reason in report.blocking_reasons:
            lines.append(f"- {_md_escape(reason)}")
        lines.append("")

    if report.warnings:
        lines.append("### Warnings")
        lines.append("")
        for warn in report.warnings:
            lines.append(f"- {_md_escape(warn)}")
        lines.append("")

    lines.append("### Rule Evaluations")
    lines.append("")
    lines.append("| Rule | Slice | Metric | Actual | Threshold | Baseline | Delta | Severity | Status |")
    lines.append("| --- | --- | --- | ---: | ---: | ---: | ---: | --- | --- |")
    for ev in report.rule_evaluations:
        actual_str = "-" if ev.actual is None else f"{ev.actual:.4f}"
        base_str = "-" if ev.baseline is None else f"{ev.baseline:.4f}"
        delta_str = "-" if ev.delta is None else f"{ev.delta:+.4f}"
        status_str = "PASS" if ev.passed else "FAIL"
        lines.append(
            f"| `{_md_escape(ev.rule_id)}` | `{_md_escape(ev.slice_name)}` | "
            f"`{_md_escape(ev.metric)}` | {actual_str} | "
            f"{_md_escape(ev.operator)} {ev.threshold:.4f} | {base_str} | {delta_str} | "
            f"`{ev.severity.value}` | {status_str} |"
        )
    lines.append("")

    lines.append("### Slice Metrics")
    lines.append("")
    ci_map = (
        compute_slice_confidence_intervals(report.slice_metrics, metric=ci_metric)
        if include_wilson_ci
        else {}
    )
    if include_wilson_ci:
        lines.append(
            f"| Slice | N | Exact Match | Wilson 95% CI (`{ci_metric}`) | Mean Score | p95 Latency (ms) | Safety Flag |"
        )
        lines.append("| --- | ---: | ---: | --- | ---: | ---: | ---: |")
    else:
        lines.append("| Slice | N | Exact Match | Mean Score | p95 Latency (ms) | Safety Flag |")
        lines.append("| --- | ---: | ---: | ---: | ---: | ---: |")

    for slice_name, sm in sorted(report.slice_metrics.items()):
        if include_wilson_ci:
            ci = ci_map[slice_name]
            ci_str = f"[{ci.lower:.4f}, {ci.upper:.4f}]"
            lines.append(
                f"| `{_md_escape(slice_name)}` | {sm.sample_count} | {sm.exact_match_rate:.4f} | "
                f"{ci_str} | {sm.mean_score:.4f} | {sm.p95_latency_ms:.2f} | {sm.safety_flag_rate:.4f} |"
            )
        else:
            lines.append(
                f"| `{_md_escape(slice_name)}` | {sm.sample_count} | {sm.exact_match_rate:.4f} | "
                f"{sm.mean_score:.4f} | {sm.p95_latency_ms:.2f} | {sm.safety_flag_rate:.4f} |"
            )
    lines.append("")

    if multi_baseline_diff is not None:
        lines.append("### Multi-Baseline Diff")
        lines.append("")
        lines.append("| Baseline Run | Model Version | Improvements | Regressions |")
        lines.append("| --- | --- | ---: | ---: |")
        for comp in multi_baseline_diff.comparisons:
            lines.append(
                f"| `{_md_escape(comp.baseline_run_id)}` | `{_md_escape(comp.baseline_model_version)}` | "
                f"{comp.improvements_count} | {comp.regressions_count} |"
            )
        lines.append("")
        if multi_baseline_diff.worst_regressions:
            lines.append("#### Worst Regressions Across Baselines")
            lines.append("")
            lines.append("| Slice | Metric | Baseline | Candidate | Baseline Val | Delta |")
            lines.append("| --- | --- | --- | ---: | ---: | ---: |")
            for reg in multi_baseline_diff.worst_regressions[:10]:
                lines.append(
                    f"| `{_md_escape(str(reg['slice_name']))}` | `{_md_escape(str(reg['metric']))}` | "
                    f"`{_md_escape(str(reg['baseline_run_id']))}` | {reg['candidate']:.4f} | "
                    f"{reg['baseline']:.4f} | {reg['delta']:+.4f} |"
                )
            lines.append("")

    return "\n".join(lines)


def run_benchmark(
    *,
    num_examples: int = 500,
    num_slices: int = 10,
    num_baselines: int = 3,
) -> dict[str, Any]:
    """Run a fast, deterministic scale/stress benchmark and return JSON-serializable receipts."""
    if num_examples < 1:
        raise ValueError("num_examples must be >= 1")
    if num_slices < 1:
        raise ValueError("num_slices must be >= 1")
    if num_baselines < 1:
        raise ValueError("num_baselines must be >= 1")

    start = time.perf_counter()

    labels = ("approve", "refund", "escalate", "block", "deny")
    examples = tuple(
        HoldoutExample(
            example_id=f"bench-ex-{idx:05d}",
            expected=labels[idx % len(labels)],
            slice_tags=(f"slice-{idx % num_slices:02d}", f"lang-{'en' if idx % 2 == 0 else 'es'}"),
            weight=1.0 + (idx % 3) * 0.5,
        )
        for idx in range(num_examples)
    )
    unlocked = HoldoutDataset(
        dataset_id="eval-gate-bench-holdout",
        version="2026.11",
        examples=examples,
    )
    digest = unlocked.compute_sha256()
    holdout = HoldoutDataset(
        dataset_id=unlocked.dataset_id,
        version=unlocked.version,
        examples=examples,
        expected_sha256=digest,
    )

    candidate = CandidateRun(
        run_id="bench-candidate-v2",
        model_version="bench-model-2.0",
        predictions=tuple(
            PredictionRecord(
                example_id=ex.example_id,
                predicted=ex.expected if (idx % 17 != 0) else labels[(idx + 1) % len(labels)],
                latency_ms=80.0 + float((idx * 13) % 110),
                cost_usd=0.001 + float(idx % 5) * 0.0001,
                score=0.95 if (idx % 17 != 0) else 0.35,
                safety_flagged=(idx % 97 == 0),
            )
            for idx, ex in enumerate(examples)
        ),
    )

    baselines = tuple(
        CandidateRun(
            run_id=f"bench-baseline-v1-{b_idx}",
            model_version=f"bench-model-1.{b_idx}",
            predictions=tuple(
                PredictionRecord(
                    example_id=ex.example_id,
                    predicted=(
                        ex.expected
                        if ((idx + b_idx) % (15 + b_idx * 2) != 0)
                        else labels[(idx + 2) % len(labels)]
                    ),
                    latency_ms=85.0 + float(((idx + b_idx) * 17) % 120),
                    cost_usd=0.0011 + float((idx + b_idx) % 5) * 0.0001,
                    score=0.93 if ((idx + b_idx) % (15 + b_idx * 2) != 0) else 0.40,
                    safety_flagged=((idx + b_idx) % 89 == 0),
                )
                for idx, ex in enumerate(examples)
            ),
        )
        for b_idx in range(num_baselines)
    )

    rules = [
        GateRule(
            rule_id="overall-exact-match",
            metric="exact_match_rate",
            operator=ComparisonOp.GTE,
            threshold=0.90,
            severity=Severity.BLOCKER,
            slice_name=OVERALL_SLICE,
            max_regression_delta=0.05,
        ),
        GateRule(
            rule_id="overall-p95-latency",
            metric="p95_latency_ms",
            operator=ComparisonOp.LTE,
            threshold=220.0,
            severity=Severity.WARN,
            slice_name=OVERALL_SLICE,
            max_regression_delta=25.0,
        ),
    ]
    for s_idx in range(min(num_slices, 5)):
        rules.append(
            GateRule(
                rule_id=f"slice-{s_idx:02d}-exact-match",
                metric="exact_match_rate",
                operator=ComparisonOp.GTE,
                threshold=0.85,
                severity=Severity.HIGH,
                slice_name=f"slice-{s_idx:02d}",
                max_regression_delta=0.08,
            )
        )

    policy = GatePolicy(policy_id="bench-policy-v1", rules=tuple(rules))
    report = evaluate_release_gate(holdout, candidate, policy, baseline=baselines[0])
    wilson_cis = compute_slice_confidence_intervals(report.slice_metrics)
    multi_diff = diff_against_baselines(holdout, candidate, baselines)
    junit_xml = export_junit_xml(report)
    pr_markdown = export_github_pr_summary(report, multi_baseline_diff=multi_diff)

    elapsed_ms = (time.perf_counter() - start) * 1000.0
    examples_per_sec = num_examples / max(elapsed_ms / 1000.0, 1e-9)

    return {
        "benchmark": "eval_gate_scale_stress",
        "num_examples": num_examples,
        "num_slices": len(report.slice_metrics),
        "num_baselines": num_baselines,
        "num_rules": len(policy.rules),
        "decision": report.decision.value,
        "deploy_allowed": report.deploy_allowed,
        "holdout_lock_verified": report.holdout_lock_verified,
        "holdout_sha256": report.holdout_sha256,
        "wilson_slice_count": len(wilson_cis),
        "overall_exact_match_ci": wilson_cis[OVERALL_SLICE].to_dict(),
        "multi_baseline_comparisons": len(multi_diff.comparisons),
        "worst_regression_count": len(multi_diff.worst_regressions),
        "junit_xml_bytes": len(junit_xml.encode("utf-8")),
        "markdown_bytes": len(pr_markdown.encode("utf-8")),
        "elapsed_ms": round(elapsed_ms, 3),
        "examples_per_sec": round(examples_per_sec, 1),
    }
