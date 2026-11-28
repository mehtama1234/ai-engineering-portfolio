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

__version__ = "0.1.0"

__all__ = [
    "__version__",
    "ArchitectureSummary",
    "BenchmarkMetric",
    "PacketScorecard",
    "PortfolioClaim",
    "PortfolioPacket",
    "TestReceipt",
    "VerificationResult",
    "build_demo_packet",
    "build_portfolio_packet",
    "compute_merkle_root",
    "packet_from_dict",
    "verify_portfolio_packet",
]
