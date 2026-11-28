"""ats_skill_mapper: Map job postings onto controlled AI capability taxonomies."""

from .core import (
    DEFAULT_TAXONOMY,
    CapabilitySpec,
    ExtractedRequirement,
    GapRecommendation,
    MappingReport,
    PortfolioArtifact,
    PortfolioMatch,
    SkillMapper,
    default_demo_inputs,
)

from .extensions import (
    CompanyComparisonMatrix,
    CompanyComparisonRow,
    CompanyRoleSpec,
    FourWeekPlan,
    OwnedPackage,
    SkillGapDiffEntry,
    SkillGapDiffReport,
    StudyTask,
    WeeklyPlan,
    build_company_comparison_matrix,
    default_company_comparison_demo,
    diff_owned_packages_against_posting,
    generate_four_week_plan,
    owned_packages_to_artifacts,
    run_benchmark,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "DEFAULT_TAXONOMY",
    "CapabilitySpec",
    "CompanyComparisonMatrix",
    "CompanyComparisonRow",
    "CompanyRoleSpec",
    "ExtractedRequirement",
    "FourWeekPlan",
    "GapRecommendation",
    "MappingReport",
    "OwnedPackage",
    "PortfolioArtifact",
    "PortfolioMatch",
    "SkillGapDiffEntry",
    "SkillGapDiffReport",
    "SkillMapper",
    "StudyTask",
    "WeeklyPlan",
    "build_company_comparison_matrix",
    "default_company_comparison_demo",
    "default_demo_inputs",
    "diff_owned_packages_against_posting",
    "generate_four_week_plan",
    "owned_packages_to_artifacts",
    "run_benchmark",
]
