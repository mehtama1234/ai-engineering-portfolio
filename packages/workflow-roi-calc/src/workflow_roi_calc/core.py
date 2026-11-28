"""Core domain models and calculations for baseline-vs-assisted workflow economics."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

VALID_REWORK_MODELS = ("geometric", "single_pass")
VALID_CURVE_TYPES = ("linear", "s_curve")


def _r(value: float, digits: int = 4) -> float:
    """Round floats deterministically for JSON output."""
    return round(float(value), digits)


@dataclass(frozen=True)
class WorkflowState:
    """Operational and cost parameters for a single workflow mode (baseline or assisted)."""

    handle_time_minutes: float
    rework_rate: float = 0.0
    rework_time_multiplier: float = 1.0
    qa_review_minutes: float = 0.0
    hourly_labor_cost: float = 75.0
    variable_tool_cost_per_unit: float = 0.0

    def validate(self, label: str = "workflow") -> None:
        if self.handle_time_minutes <= 0:
            raise ValueError(f"{label}.handle_time_minutes must be > 0")
        if not (0.0 <= self.rework_rate < 1.0):
            raise ValueError(f"{label}.rework_rate must be in [0.0, 1.0)")
        if self.rework_time_multiplier <= 0:
            raise ValueError(f"{label}.rework_time_multiplier must be > 0")
        if self.qa_review_minutes < 0:
            raise ValueError(f"{label}.qa_review_minutes must be >= 0")
        if self.hourly_labor_cost <= 0:
            raise ValueError(f"{label}.hourly_labor_cost must be > 0")
        if self.variable_tool_cost_per_unit < 0:
            raise ValueError(f"{label}.variable_tool_cost_per_unit must be >= 0")


@dataclass(frozen=True)
class AdoptionCurve:
    """Adoption ramp from initial rollout to steady-state utilization."""

    start_rate: float
    target_rate: float
    ramp_months: int
    curve_type: str = "linear"

    def validate(self) -> None:
        if not (0.0 <= self.start_rate <= 1.0):
            raise ValueError("adoption.start_rate must be in [0.0, 1.0]")
        if not (0.0 <= self.target_rate <= 1.0):
            raise ValueError("adoption.target_rate must be in [0.0, 1.0]")
        if self.ramp_months < 0:
            raise ValueError("adoption.ramp_months must be >= 0")
        if self.curve_type not in VALID_CURVE_TYPES:
            raise ValueError(f"adoption.curve_type must be one of {VALID_CURVE_TYPES}")

    def rate_at_month(self, month: int) -> float:
        """Return adoption fraction in [0, 1] for 1-indexed month."""
        if month < 1:
            raise ValueError("month must be >= 1")
        if self.ramp_months == 0:
            return self.target_rate
        progress = min(1.0, max(0.0, (month - 1) / self.ramp_months))
        if self.curve_type == "s_curve":
            # Smoothstep curve: exact 0 at t=0, exact 1 at t=1, zero slope at endpoints.
            eased = progress * progress * (3.0 - 2.0 * progress)
        else:
            eased = progress
        return self.start_rate + (self.target_rate - self.start_rate) * eased


@dataclass(frozen=True)
class InvestmentProfile:
    """Upfront implementation cost, recurring fixed overhead, and discount rate."""

    upfront_implementation_cost: float
    monthly_fixed_cost: float
    discount_rate_annual: float = 0.08

    def validate(self) -> None:
        if self.upfront_implementation_cost < 0:
            raise ValueError("investment.upfront_implementation_cost must be >= 0")
        if self.monthly_fixed_cost < 0:
            raise ValueError("investment.monthly_fixed_cost must be >= 0")
        if self.discount_rate_annual < 0:
            raise ValueError("investment.discount_rate_annual must be >= 0")


@dataclass(frozen=True)
class WorkflowScenario:
    """Complete scenario comparing a baseline workflow to an assisted workflow."""

    name: str
    monthly_volume: float
    baseline: WorkflowState
    assisted: WorkflowState
    adoption: AdoptionCurve
    investment: InvestmentProfile
    horizon_months: int = 24
    rework_model: str = "geometric"

    def validate(self) -> None:
        if not self.name or not self.name.strip():
            raise ValueError("scenario.name must be non-empty")
        if self.monthly_volume <= 0:
            raise ValueError("scenario.monthly_volume must be > 0")
        if self.horizon_months < 1:
            raise ValueError("scenario.horizon_months must be >= 1")
        if self.rework_model not in VALID_REWORK_MODELS:
            raise ValueError(f"scenario.rework_model must be one of {VALID_REWORK_MODELS}")
        self.baseline.validate("baseline")
        self.assisted.validate("assisted")
        self.adoption.validate()
        self.investment.validate()


@dataclass(frozen=True)
class UnitEconomics:
    """Per-unit time and cost breakdown for a single workflow state."""

    expected_rework_passes: float
    rework_minutes_per_unit: float
    effective_minutes_per_unit: float
    labor_cost_per_unit: float
    variable_tool_cost_per_unit: float
    total_cost_per_unit: float

    def to_dict(self) -> dict[str, float]:
        return {
            "expected_rework_passes": _r(self.expected_rework_passes),
            "rework_minutes_per_unit": _r(self.rework_minutes_per_unit),
            "effective_minutes_per_unit": _r(self.effective_minutes_per_unit),
            "labor_cost_per_unit": _r(self.labor_cost_per_unit),
            "variable_tool_cost_per_unit": _r(self.variable_tool_cost_per_unit),
            "total_cost_per_unit": _r(self.total_cost_per_unit),
        }


@dataclass(frozen=True)
class MonthlyCashflow:
    """Single-month economic snapshot under the blended adoption rate."""

    month: int
    adoption_rate: float
    assisted_units: float
    baseline_units: float
    baseline_cost: float
    blended_cost: float
    gross_savings: float
    fixed_cost: float
    net_savings: float
    cumulative_net_cashflow: float
    hours_saved: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "month": self.month,
            "adoption_rate": _r(self.adoption_rate),
            "assisted_units": _r(self.assisted_units, 2),
            "baseline_units": _r(self.baseline_units, 2),
            "baseline_cost": _r(self.baseline_cost, 2),
            "blended_cost": _r(self.blended_cost, 2),
            "gross_savings": _r(self.gross_savings, 2),
            "fixed_cost": _r(self.fixed_cost, 2),
            "net_savings": _r(self.net_savings, 2),
            "cumulative_net_cashflow": _r(self.cumulative_net_cashflow, 2),
            "hours_saved": _r(self.hours_saved, 2),
        }


@dataclass(frozen=True)
class WorkflowROIReport:
    """Full baseline-vs-assisted economics report."""

    scenario_name: str
    horizon_months: int
    rework_model: str
    baseline_unit: UnitEconomics
    assisted_unit: UnitEconomics
    minutes_saved_per_assisted_unit: float
    cost_saved_per_assisted_unit: float
    steady_state_monthly_net_savings: float
    total_hours_saved: float
    total_gross_savings: float
    total_costs: float
    total_net_value: float
    net_present_value: float
    roi_percent: float | None
    payback_month: float | None
    breakeven_adoption_rate: float | None
    monthly_schedule: list[MonthlyCashflow]
    warnings: list[str]

    def to_dict(self, include_schedule: bool = True) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "scenario_name": self.scenario_name,
            "horizon_months": self.horizon_months,
            "rework_model": self.rework_model,
            "baseline_unit": self.baseline_unit.to_dict(),
            "assisted_unit": self.assisted_unit.to_dict(),
            "minutes_saved_per_assisted_unit": _r(self.minutes_saved_per_assisted_unit),
            "cost_saved_per_assisted_unit": _r(self.cost_saved_per_assisted_unit),
            "steady_state_monthly_net_savings": _r(self.steady_state_monthly_net_savings, 2),
            "total_hours_saved": _r(self.total_hours_saved, 2),
            "total_gross_savings": _r(self.total_gross_savings, 2),
            "total_costs": _r(self.total_costs, 2),
            "total_net_value": _r(self.total_net_value, 2),
            "net_present_value": _r(self.net_present_value, 2),
            "roi_percent": _r(self.roi_percent, 2) if self.roi_percent is not None else None,
            "payback_month": _r(self.payback_month, 2) if self.payback_month is not None else None,
            "breakeven_adoption_rate": (
                _r(self.breakeven_adoption_rate, 4)
                if self.breakeven_adoption_rate is not None
                else None
            ),
            "warnings": list(self.warnings),
        }
        if include_schedule:
            payload["monthly_schedule"] = [row.to_dict() for row in self.monthly_schedule]
        return payload


def compute_unit_economics(
    state: WorkflowState,
    rework_model: str = "geometric",
) -> UnitEconomics:
    """Compute effective handle time and total cost per unit for a workflow state."""
    state.validate()
    if rework_model not in VALID_REWORK_MODELS:
        raise ValueError(f"rework_model must be one of {VALID_REWORK_MODELS}")

    if rework_model == "geometric":
        # Each unit may require repeated rework with probability r; expected rework passes = r / (1 - r).
        expected_rework_passes = state.rework_rate / (1.0 - state.rework_rate)
    else:
        expected_rework_passes = state.rework_rate

    rework_minutes = expected_rework_passes * state.handle_time_minutes * state.rework_time_multiplier
    effective_minutes = state.handle_time_minutes + rework_minutes + state.qa_review_minutes
    labor_cost = (effective_minutes / 60.0) * state.hourly_labor_cost
    total_cost = labor_cost + state.variable_tool_cost_per_unit

    return UnitEconomics(
        expected_rework_passes=expected_rework_passes,
        rework_minutes_per_unit=rework_minutes,
        effective_minutes_per_unit=effective_minutes,
        labor_cost_per_unit=labor_cost,
        variable_tool_cost_per_unit=state.variable_tool_cost_per_unit,
        total_cost_per_unit=total_cost,
    )


def evaluate_workflow_roi(scenario: WorkflowScenario) -> WorkflowROIReport:
    """Evaluate baseline-vs-assisted workflow economics across the configured horizon."""
    scenario.validate()

    baseline_unit = compute_unit_economics(scenario.baseline, scenario.rework_model)
    assisted_unit = compute_unit_economics(scenario.assisted, scenario.rework_model)

    minutes_saved_per_unit = (
        baseline_unit.effective_minutes_per_unit - assisted_unit.effective_minutes_per_unit
    )
    cost_saved_per_unit = baseline_unit.total_cost_per_unit - assisted_unit.total_cost_per_unit

    monthly_discount = (1.0 + scenario.investment.discount_rate_annual) ** (1.0 / 12.0) - 1.0
    upfront = scenario.investment.upfront_implementation_cost
    monthly_fixed = scenario.investment.monthly_fixed_cost

    cumulative = -upfront
    npv = -upfront
    total_hours_saved = 0.0
    total_gross_savings = 0.0
    payback_month: float | None = 0.0 if upfront == 0.0 else None

    schedule: list[MonthlyCashflow] = []

    for month in range(1, scenario.horizon_months + 1):
        rate = scenario.adoption.rate_at_month(month)
        assisted_units = scenario.monthly_volume * rate
        baseline_units = scenario.monthly_volume - assisted_units

        baseline_cost = scenario.monthly_volume * baseline_unit.total_cost_per_unit
        blended_cost = (
            baseline_units * baseline_unit.total_cost_per_unit
            + assisted_units * assisted_unit.total_cost_per_unit
        )
        gross_savings = baseline_cost - blended_cost
        net_savings = gross_savings - monthly_fixed
        hours_saved = (assisted_units * minutes_saved_per_unit) / 60.0

        prev_cumulative = cumulative
        cumulative += net_savings

        if payback_month is None and prev_cumulative < 0.0 <= cumulative:
            if net_savings > 0.0:
                fraction = (-prev_cumulative) / net_savings
                payback_month = (month - 1) + fraction
            else:
                payback_month = float(month)

        discount_factor = (1.0 + monthly_discount) ** month
        npv += net_savings / discount_factor

        total_hours_saved += hours_saved
        total_gross_savings += gross_savings

        schedule.append(
            MonthlyCashflow(
                month=month,
                adoption_rate=rate,
                assisted_units=assisted_units,
                baseline_units=baseline_units,
                baseline_cost=baseline_cost,
                blended_cost=blended_cost,
                gross_savings=gross_savings,
                fixed_cost=monthly_fixed,
                net_savings=net_savings,
                cumulative_net_cashflow=cumulative,
                hours_saved=hours_saved,
            )
        )

    # If upfront was 0 but month 1 net savings was negative, clear immediate payback and re-check.
    if upfront == 0.0 and schedule and schedule[0].net_savings < 0.0:
        payback_month = None
        running = 0.0
        for row in schedule:
            prev = running
            running = row.cumulative_net_cashflow
            if prev < 0.0 <= running and row.net_savings > 0.0:
                payback_month = (row.month - 1) + (-prev / row.net_savings)
                break

    total_costs = upfront + monthly_fixed * scenario.horizon_months
    total_net_value = total_gross_savings - total_costs
    roi_percent = (total_net_value / total_costs) * 100.0 if total_costs > 0.0 else None

    steady_state_gross = (
        scenario.monthly_volume * scenario.adoption.target_rate * cost_saved_per_unit
    )
    steady_state_monthly_net = steady_state_gross - monthly_fixed

    if cost_saved_per_unit > 0.0:
        breakeven_adoption = monthly_fixed / (scenario.monthly_volume * cost_saved_per_unit)
    else:
        breakeven_adoption = None

    warnings: list[str] = []
    if minutes_saved_per_unit <= 0.0:
        warnings.append(
            "Assisted effective handle time is not faster than baseline once rework and QA review are included."
        )
    if cost_saved_per_unit <= 0.0:
        warnings.append(
            "Assisted unit cost is higher than or equal to baseline; variable tool cost or rework eliminates unit savings."
        )
    if steady_state_monthly_net <= 0.0:
        warnings.append(
            "Steady-state monthly savings do not cover recurring monthly fixed costs."
        )
    if breakeven_adoption is not None and breakeven_adoption > 1.0:
        warnings.append(
            "Breakeven adoption rate exceeds 100%; volume or unit savings cannot cover monthly fixed costs."
        )
    if payback_month is None:
        warnings.append(
            f"Investment does not reach payback within the {scenario.horizon_months}-month horizon."
        )

    return WorkflowROIReport(
        scenario_name=scenario.name,
        horizon_months=scenario.horizon_months,
        rework_model=scenario.rework_model,
        baseline_unit=baseline_unit,
        assisted_unit=assisted_unit,
        minutes_saved_per_assisted_unit=minutes_saved_per_unit,
        cost_saved_per_assisted_unit=cost_saved_per_unit,
        steady_state_monthly_net_savings=steady_state_monthly_net,
        total_hours_saved=total_hours_saved,
        total_gross_savings=total_gross_savings,
        total_costs=total_costs,
        total_net_value=total_net_value,
        net_present_value=npv,
        roi_percent=roi_percent,
        payback_month=payback_month,
        breakeven_adoption_rate=breakeven_adoption,
        monthly_schedule=schedule,
        warnings=warnings,
    )


def run_sensitivity_grid(
    scenario: WorkflowScenario,
    rework_rates: list[float],
    adoption_targets: list[float],
) -> list[dict[str, Any]]:
    """Evaluate NPV, payback, and steady-state net savings across rework and adoption pairs."""
    scenario.validate()
    if not rework_rates or not adoption_targets:
        raise ValueError("rework_rates and adoption_targets must be non-empty")

    rows: list[dict[str, Any]] = []
    for rework_rate in rework_rates:
        for target_rate in adoption_targets:
            adjusted_start = min(scenario.adoption.start_rate, target_rate)
            variant = replace(
                scenario,
                assisted=replace(scenario.assisted, rework_rate=rework_rate),
                adoption=replace(
                    scenario.adoption,
                    start_rate=adjusted_start,
                    target_rate=target_rate,
                ),
            )
            report = evaluate_workflow_roi(variant)
            rows.append(
                {
                    "assisted_rework_rate": _r(rework_rate),
                    "target_adoption_rate": _r(target_rate),
                    "assisted_effective_minutes": _r(
                        report.assisted_unit.effective_minutes_per_unit
                    ),
                    "cost_saved_per_assisted_unit": _r(report.cost_saved_per_assisted_unit),
                    "steady_state_monthly_net_savings": _r(
                        report.steady_state_monthly_net_savings, 2
                    ),
                    "net_present_value": _r(report.net_present_value, 2),
                    "payback_month": (
                        _r(report.payback_month, 2)
                        if report.payback_month is not None
                        else None
                    ),
                    "roi_percent": (
                        _r(report.roi_percent, 2) if report.roi_percent is not None else None
                    ),
                }
            )
    return rows


def scenario_from_dict(data: dict[str, Any]) -> WorkflowScenario:
    """Parse a JSON-compatible dictionary into a validated WorkflowScenario."""
    try:
        baseline = WorkflowState(**data["baseline"])
        assisted = WorkflowState(**data["assisted"])
        adoption = AdoptionCurve(**data["adoption"])
        investment = InvestmentProfile(**data["investment"])
        scenario = WorkflowScenario(
            name=str(data["name"]),
            monthly_volume=float(data["monthly_volume"]),
            baseline=baseline,
            assisted=assisted,
            adoption=adoption,
            investment=investment,
            horizon_months=int(data.get("horizon_months", 24)),
            rework_model=str(data.get("rework_model", "geometric")),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Invalid scenario payload: {exc}") from exc
    scenario.validate()
    return scenario


def demo_scenario() -> WorkflowScenario:
    """Return a realistic claims-triage and drafting workflow scenario."""
    return WorkflowScenario(
        name="Claims Triage & Response Drafting",
        monthly_volume=2400.0,
        baseline=WorkflowState(
            handle_time_minutes=18.0,
            rework_rate=0.12,
            rework_time_multiplier=0.8,
            qa_review_minutes=2.0,
            hourly_labor_cost=68.0,
            variable_tool_cost_per_unit=0.0,
        ),
        assisted=WorkflowState(
            handle_time_minutes=9.5,
            rework_rate=0.18,
            rework_time_multiplier=0.75,
            qa_review_minutes=3.5,
            hourly_labor_cost=68.0,
            variable_tool_cost_per_unit=0.35,
        ),
        adoption=AdoptionCurve(
            start_rate=0.20,
            target_rate=0.80,
            ramp_months=6,
            curve_type="s_curve",
        ),
        investment=InvestmentProfile(
            upfront_implementation_cost=65000.0,
            monthly_fixed_cost=4500.0,
            discount_rate_annual=0.08,
        ),
        horizon_months=24,
        rework_model="geometric",
    )
