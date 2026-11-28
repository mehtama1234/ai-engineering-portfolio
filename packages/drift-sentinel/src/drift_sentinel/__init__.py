"""Zero-dependency PSI and KL-divergence monitor for distribution drift."""

from .core import (
    BinStat,
    DriftReport,
    DriftSentinel,
    DriftThresholds,
    EmbeddingDriftReport,
    FeatureDriftReport,
    compare_categorical,
    compare_embeddings,
    compare_numeric,
    compute_js_divergence,
    compute_kl_divergence,
    compute_psi,
    compute_wasserstein_1d,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "BinStat",
    "DriftReport",
    "DriftSentinel",
    "DriftThresholds",
    "EmbeddingDriftReport",
    "FeatureDriftReport",
    "compare_categorical",
    "compare_embeddings",
    "compare_numeric",
    "compute_js_divergence",
    "compute_kl_divergence",
    "compute_psi",
    "compute_wasserstein_1d",
]
