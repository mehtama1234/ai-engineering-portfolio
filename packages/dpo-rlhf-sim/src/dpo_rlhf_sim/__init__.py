"""Pure-Python DPO and RLHF preference-optimization simulator."""

from .core import (
    BetaSchedule,
    ComparisonReport,
    PreferencePair,
    ScheduleComparisonRow,
    SimulationConfig,
    SimulationResult,
    StepMetrics,
    compare_schedules,
    dpo_implicit_rewards,
    dpo_loss,
    evaluate_beta,
    generate_preference_dataset,
    ipo_loss,
    kl_k3_estimate,
    log_sigmoid,
    rlhf_kl_objective,
    sigmoid,
    simulate_schedule,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "BetaSchedule",
    "ComparisonReport",
    "PreferencePair",
    "ScheduleComparisonRow",
    "SimulationConfig",
    "SimulationResult",
    "StepMetrics",
    "compare_schedules",
    "dpo_implicit_rewards",
    "dpo_loss",
    "evaluate_beta",
    "generate_preference_dataset",
    "ipo_loss",
    "kl_k3_estimate",
    "log_sigmoid",
    "rlhf_kl_objective",
    "sigmoid",
    "simulate_schedule",
]
