"""Portfolio proof aggregation and verification toolkit."""

from .core import (
    ArchitectureSummary,
    BenchmarkMetric,
    PacketScorecard,
    PortfolioClaim,
    PortfolioPacket,
    TestReceipt,
    VerificationResult,
    build_demo_packet,
    build_portfolio_packet,
    compute_merkle_root,
    packet_from_dict,
    verify_portfolio_packet,
)

from .extensions import (
    BundleArtifact,
    ManifestVerificationResult,
    ProofBundleManifest,
    export_recruiter_dossier_html,
    generate_proof_bundle_manifest,
    run_proof_benchmark,
    verify_proof_bundle_manifest,
)

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "ArchitectureSummary",
    "BenchmarkMetric",
    "BundleArtifact",
    "ManifestVerificationResult",
    "PacketScorecard",
    "PortfolioClaim",
    "PortfolioPacket",
    "ProofBundleManifest",
    "TestReceipt",
    "VerificationResult",
    "build_demo_packet",
    "build_portfolio_packet",
    "compute_merkle_root",
    "export_recruiter_dossier_html",
    "generate_proof_bundle_manifest",
    "packet_from_dict",
    "run_proof_benchmark",
    "verify_portfolio_packet",
    "verify_proof_bundle_manifest",
]
