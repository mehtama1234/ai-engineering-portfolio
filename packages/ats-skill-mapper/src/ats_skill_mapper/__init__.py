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

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "DEFAULT_TAXONOMY",
    "CapabilitySpec",
    "ExtractedRequirement",
    "GapRecommendation",
    "MappingReport",
    "PortfolioArtifact",
    "PortfolioMatch",
    "SkillMapper",
    "default_demo_inputs",
]
