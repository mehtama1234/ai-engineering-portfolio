"""Vector DB & ANN Index Internals Lab (Python 3.10+ stdlib only).

Deterministically models 4 Approximate Nearest Neighbor (ANN) index families —
Flat Brute-Force, HNSW (tunable M, ef_search), IVF-PQ (tunable nlist, nprobe,
subquantizers), and DiskANN/Vamana (tunable graph degree R, beam width) — across
1M..100M 1536-dimensional FP32 vectors.

Quantifies Recall@10, QPS, p50/p95 search latency (ms), RAM & SSD footprint (GB),
index build time (minutes/hours), and metadata pre-filtering vs. post-filtering
selectivity collapse across 1%..100% filter selectivity.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
RECEIPT_PATH = REPO_ROOT / "experiments" / "results" / "ann_index_receipt.json"
SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "vector-db-ann-index-internals-lab"

VECTOR_DIM = 1536
RAW_BYTES_PER_VECTOR = VECTOR_DIM * 4  # 6,144 bytes per FP32 vector
SCALE_POINTS_M: tuple[float, ...] = (1.0, 5.0, 10.0, 25.0, 50.0, 100.0)
SELECTIVITY_SWEEP_PCT: tuple[float, ...] = (1.0, 2.0, 5.0, 10.0, 20.0, 35.0, 50.0, 75.0, 100.0)
VALID_SUBQUANTIZERS: tuple[int, ...] = (8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256, 384)

INDEX_FAMILY_CATALOG: dict[str, dict[str, Any]] = {
    "flat": {
        "id": "flat",
        "name": "Flat Brute-Force",
        "storage_tier": "ram_exact",
        "short_label": "Flat",
        "description": (
            "Exact linear scan over every 1536-d FP32 vector in RAM. "
            "Guarantees 100% unfiltered Recall@10 with zero graph overhead, "
            "but latency scales linearly with corpus size."
        ),
        "tuning_summary": "Exact SIMD scan (no approximation knobs)",
    },
    "hnsw": {
        "id": "hnsw",
        "name": "HNSW (Hierarchical Graph)",
        "storage_tier": "ram_graph",
        "short_label": "HNSW",
        "description": (
            "Multi-layer proximity graph kept entirely in RAM. "
            "Delivers low-millisecond latency and high recall via tunable M and ef_search, "
            "at the cost of heavy DRAM footprint and slow build time."
        ),
        "tuning_summary": "Tunable graph degree M (8..64) and search beam ef_search (16..512)",
    },
    "ivf_pq": {
        "id": "ivf_pq",
        "name": "IVF-PQ (Compressed Partitions)",
        "storage_tier": "ram_compressed",
        "short_label": "IVF-PQ",
        "description": (
            "Partitions vectors into Voronoi cells (nlist) and compresses each 1536-d vector "
            "into compact Product Quantization codes (m subquantizers). "
            "Cuts RAM by 50x+ with high QPS, trading away top-end recall ceiling."
        ),
        "tuning_summary": "Tunable nlist (256..65536), nprobe (1..1024), subquantizers m (divides 1536)",
    },
    "diskann": {
        "id": "diskann",
        "name": "DiskANN / Vamana (NVMe SSD)",
        "storage_tier": "ssd_hybrid",
        "short_label": "DiskANN",
        "description": (
            "Keeps tiny PQ navigation codes in RAM while storing full FP32 vectors and "
            "Vamana graph neighbors co-located on NVMe SSD. Serves 100M vectors on a single "
            "machine with >90% recall and single-digit millisecond latency."
        ),
        "tuning_summary": "Tunable Vamana degree R (32..128) and SSD beam width (16..256)",
    },
}

FILTER_MODE_CATALOG: dict[str, dict[str, Any]] = {
    "pre_filter": {
        "id": "pre_filter",
        "name": "Pre-Filtering (Bitmap-Guided Traversal)",
        "description": (
            "Applies a roaring-bitmap metadata filter during graph or partition traversal "
            "(falling back to exact scan at ultra-low selectivity). Preserves Recall@10 across "
            "1%..100% selectivity with modest traversal latency overhead."
        ),
    },
    "post_filter": {
        "id": "post_filter",
        "name": "Post-Filtering (Over-Fetch Then Drop)",
        "description": (
            "Runs an unfiltered ANN search for 4x top-k candidates and discards non-matching rows "
            "afterward. Fast on paper, but suffers severe Recall@10 collapse when filter "
            "selectivity drops below 10%."
        ),
    },
}

DEFAULT_CONFIG: dict[str, Any] = {
    "index_family": "hnsw",
    "num_vectors_m": 10.0,
    "hnsw_m": 32,
    "ef_search": 128,
    "ivf_nlist": 4096,
    "ivf_nprobe": 64,
    "pq_subquantizers": 96,
    "vamana_r": 64,
    "diskann_beam_width": 64,
    "filter_mode": "pre_filter",
    "filter_selectivity_pct": 10.0,
    "top_k": 10,
}

_ALLOWED_KEYS = frozenset(DEFAULT_CONFIG.keys())

_INT_BOUNDS: dict[str, tuple[int, int]] = {
    "hnsw_m": (8, 64),
    "ef_search": (16, 512),
    "ivf_nlist": (256, 65536),
    "ivf_nprobe": (1, 1024),
    "pq_subquantizers": (8, 384),
    "vamana_r": (32, 128),
    "diskann_beam_width": (16, 256),
    "top_k": (1, 100),
}

_FLOAT_BOUNDS: dict[str, tuple[float, float]] = {
    "num_vectors_m": (1.0, 100.0),
    "filter_selectivity_pct": (1.0, 100.0),
}


def _round2(value: float) -> float:
    return round(float(value), 2)


def _round4(value: float) -> float:
    return round(float(value), 4)


def _validate_float(name: str, value: Any, lo: float, hi: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a finite number in [{lo}, {hi}]")
    try:
        fval = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} overflows float range [{lo}, {hi}]") from exc
    if not math.isfinite(fval) or fval < lo or fval > hi:
        raise ValueError(f"{name} must be a finite number in [{lo}, {hi}], got {value!r}")
    return fval


def _validate_int(name: str, value: Any, lo: int, hi: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer in [{lo}, {hi}]")
    if value < lo or value > hi:
        raise ValueError(f"{name} must be an integer in [{lo}, {hi}], got {value!r}")
    return value


def list_ann_index_catalog() -> dict[str, Any]:
    """Return deep copies of index families, filter modes, sweep points, and defaults."""
    return {
        "index_families": copy.deepcopy(INDEX_FAMILY_CATALOG),
        "filter_modes": copy.deepcopy(FILTER_MODE_CATALOG),
        "vector_dim": VECTOR_DIM,
        "scale_points_m": list(SCALE_POINTS_M),
        "selectivity_sweep_pct": list(SELECTIVITY_SWEEP_PCT),
        "valid_subquantizers": list(VALID_SUBQUANTIZERS),
        "default_config": copy.deepcopy(DEFAULT_CONFIG),
    }


def _normalize_config(config: dict[str, Any] | None) -> dict[str, Any]:
    if config is None:
        raw: dict[str, Any] = {}
    elif isinstance(config, dict):
        raw = config
    else:
        raise ValueError(f"config must be a dict or None, got {type(config).__name__}")

    unknown = sorted(set(raw.keys()) - _ALLOWED_KEYS)
    if unknown:
        raise KeyError(f"Unknown config key(s): {', '.join(unknown)}")

    index_family = raw.get("index_family", DEFAULT_CONFIG["index_family"])
    if not isinstance(index_family, str) or index_family not in INDEX_FAMILY_CATALOG:
        raise KeyError(
            f"Unknown index_family {index_family!r}. "
            f"Valid families: {', '.join(INDEX_FAMILY_CATALOG.keys())}"
        )

    filter_mode = raw.get("filter_mode", DEFAULT_CONFIG["filter_mode"])
    if not isinstance(filter_mode, str) or filter_mode not in FILTER_MODE_CATALOG:
        raise KeyError(
            f"Unknown filter_mode {filter_mode!r}. "
            f"Valid modes: {', '.join(FILTER_MODE_CATALOG.keys())}"
        )

    base: dict[str, Any] = copy.deepcopy(DEFAULT_CONFIG)
    base["index_family"] = index_family
    base["filter_mode"] = filter_mode

    for k, (lo, hi) in _INT_BOUNDS.items():
        val = raw.get(k, base[k])
        base[k] = _validate_int(k, val, lo, hi)

    for k, (lo, hi) in _FLOAT_BOUNDS.items():
        val = raw.get(k, base[k])
        base[k] = _validate_float(k, val, lo, hi)

    if base["ivf_nprobe"] > base["ivf_nlist"]:
        raise ValueError(
            f"ivf_nprobe ({base['ivf_nprobe']}) must be <= ivf_nlist ({base['ivf_nlist']})"
        )

    if VECTOR_DIM % base["pq_subquantizers"] != 0:
        raise ValueError(
            f"pq_subquantizers ({base['pq_subquantizers']}) must evenly divide "
            f"VECTOR_DIM ({VECTOR_DIM})"
        )

    return base


def _compute_core_metrics(cfg: dict[str, Any]) -> dict[str, Any]:
    """Core deterministic ANN physics calculation (mirrored identically in browser JS)."""
    fam = cfg["index_family"]
    num_m = cfg["num_vectors_m"]
    n_vecs = num_m * 1_000_000.0
    raw_gb = (n_vecs * RAW_BYTES_PER_VECTOR) / 1_000_000_000.0
    scale_log = math.log10(num_m + 1.0)
    log2_n = math.log2(n_vecs)

    hnsw_m = cfg["hnsw_m"]
    ef_search = cfg["ef_search"]
    ivf_nlist = cfg["ivf_nlist"]
    ivf_nprobe = cfg["ivf_nprobe"]
    pq_m = cfg["pq_subquantizers"]
    vamana_r = cfg["vamana_r"]
    beam_width = cfg["diskann_beam_width"]
    filter_mode = cfg["filter_mode"]
    selectivity_pct = cfg["filter_selectivity_pct"]
    sel = selectivity_pct / 100.0
    top_k = cfg["top_k"]

    nvme_reads_per_query = 0.0

    if fam == "flat":
        ram_gb = raw_gb * 1.02
        ssd_gb = raw_gb * 1.05
        base_recall = 1.0
        scan_frac = (0.03 + 0.97 * sel) if filter_mode == "pre_filter" else 1.0
        p50_ms = (raw_gb / 120.0) * 1000.0 * scan_frac + 0.40
        p95_ms = p50_ms * 1.18
        qps = (4.0 * 1000.0) / p50_ms
        build_time_min = num_m * 0.18
        compression_ratio = 1.0
    elif fam == "hnsw":
        graph_bytes_per_vec = (2.25 * hnsw_m * 4.0) + 16.0
        ram_gb = ((n_vecs * (RAW_BYTES_PER_VECTOR + graph_bytes_per_vec)) / 1_000_000_000.0) * 1.04
        ssd_gb = ram_gb * 1.02

        eff_ef = ef_search / (1.0 + 0.18 * scale_log)
        m_boost = 1.0 - math.exp(-hnsw_m / 14.0)
        base_recall = min(
            0.999,
            0.52 + 0.479 * (1.0 - math.exp(-eff_ef / 38.0)) * (0.72 + 0.28 * m_boost),
        )

        evals = ef_search * (1.2 + 0.42 * log2_n) * (0.65 + 0.35 * (hnsw_m / 32.0))
        base_p50_ms = evals * 0.0018 + 0.35
        if filter_mode == "pre_filter":
            filter_lat_mult = 1.0 + 0.95 * ((1.0 / max(sel, 0.01)) ** 0.35 - 1.0)
        else:
            filter_lat_mult = 1.06
        p50_ms = base_p50_ms * filter_lat_mult
        p95_ms = p50_ms * 1.45
        qps = (24.0 * 1000.0) / p50_ms
        build_time_min = num_m * (1.0 + 0.28 * scale_log) * (hnsw_m / 32.0) * 6.5
        compression_ratio = raw_gb / ram_gb
    elif fam == "ivf_pq":
        ram_gb = (
            (n_vecs * (pq_m + 8.0) + (ivf_nlist + 256.0) * RAW_BYTES_PER_VECTOR) / 1_000_000_000.0
        ) * 1.08
        ssd_gb = ram_gb * 1.10 + raw_gb * 0.15

        probe_ratio = ivf_nprobe / ivf_nlist
        partition_recall = 1.0 - math.exp(
            -4.8 * (probe_ratio ** 0.42) * (ivf_nlist ** 0.12) / (1.0 + 0.08 * scale_log)
        )
        pq_fidelity = 0.62 + 0.35 * (1.0 - math.exp(-pq_m / 48.0))
        base_recall = min(0.965, partition_recall * pq_fidelity)

        coarse_ms = ivf_nlist * 0.00018
        scanned_vecs = n_vecs * probe_ratio
        fine_ms = scanned_vecs * (pq_m / 96.0) * 0.000008
        if filter_mode == "pre_filter":
            p50_ms = 0.25 + coarse_ms + fine_ms * (0.35 + 0.65 * sel) + 0.15 * (1.0 - sel)
        else:
            p50_ms = 0.25 + coarse_ms + fine_ms * 1.04
        p95_ms = p50_ms * 1.28
        qps = (28.0 * 1000.0) / p50_ms
        build_time_min = (
            num_m * (2.1 + 0.00025 * ivf_nlist) * (0.75 + 0.25 * (pq_m / 96.0))
        )
        compression_ratio = raw_gb / ram_gb
    else:  # diskann
        ram_gb = ((n_vecs * (pq_m + 12.0)) / 1_000_000_000.0) * 1.12
        ssd_gb = ((n_vecs * (RAW_BYTES_PER_VECTOR + vamana_r * 4.0 + 32.0)) / 1_000_000_000.0) * 1.08

        eff_beam = beam_width / (1.0 + 0.16 * scale_log)
        r_boost = 1.0 - math.exp(-vamana_r / 28.0)
        pq_nav = 0.88 + 0.12 * (1.0 - math.exp(-pq_m / 48.0))
        base_recall = min(
            0.995,
            0.55 + 0.445 * (1.0 - math.exp(-eff_beam / 24.0)) * (0.76 + 0.24 * r_boost) * pq_nav,
        )

        nvme_reads_per_query = max(
            4.0,
            (beam_width * 0.35 + 6.0 * scale_log) * (0.88 + 0.12 * (vamana_r / 64.0)),
        )
        io_ms = (nvme_reads_per_query / 4.0) * 0.16 * 3.0
        pq_nav_ms = beam_width * 0.012
        base_p50_ms = 0.45 + io_ms + pq_nav_ms
        if filter_mode == "pre_filter":
            filter_lat_mult = 1.0 + 0.70 * ((1.0 / max(sel, 0.01)) ** 0.30 - 1.0)
            nvme_reads_per_query = nvme_reads_per_query * (1.0 + 0.45 * ((1.0 / max(sel, 0.01)) ** 0.25 - 1.0))
        else:
            filter_lat_mult = 1.05
        p50_ms = base_p50_ms * filter_lat_mult
        p95_ms = p50_ms * 1.55
        qps = min(600000.0 / max(nvme_reads_per_query, 1.0), (18.0 * 1000.0) / p50_ms)
        build_time_min = num_m * (1.0 + 0.20 * scale_log) * (vamana_r / 64.0) * 4.4
        compression_ratio = raw_gb / ram_gb

    # Metadata filter recall impact
    k_fetch = max(top_k * 4, 40)
    if filter_mode == "post_filter":
        ratio = (k_fetch * sel) / float(top_k)
        denom = 1.0 - math.exp(-1.25 * (k_fetch / float(top_k)))
        filter_recall_factor = min(1.0, (1.0 - math.exp(-1.25 * ratio)) / denom)
    else:
        if fam == "flat":
            filter_recall_factor = 1.0
        else:
            filter_recall_factor = 1.0 - 0.055 * ((1.0 - sel) ** 2.4)

    effective_recall = min(1.0, base_recall * filter_recall_factor)
    recall_collapse_pct = max(0.0, (base_recall - effective_recall) * 100.0)
    expected_post_survivors = k_fetch * sel

    return {
        "raw_dataset_gb": _round2(raw_gb),
        "base_recall_at_10_pct": _round2(base_recall * 100.0),
        "recall_at_10_pct": _round2(effective_recall * 100.0),
        "recall_collapse_pct": _round2(recall_collapse_pct),
        "filter_recall_factor": _round4(filter_recall_factor),
        "expected_post_survivors": _round2(expected_post_survivors),
        "qps": _round2(qps),
        "p50_latency_ms": _round2(p50_ms),
        "p95_latency_ms": _round2(p95_ms),
        "ram_footprint_gb": _round2(ram_gb),
        "ssd_footprint_gb": _round2(ssd_gb),
        "ram_compression_ratio": _round2(compression_ratio),
        "nvme_reads_per_query": _round2(nvme_reads_per_query),
        "build_time_minutes": _round2(build_time_min),
        "build_time_hours": _round2(build_time_min / 60.0),
    }


def _build_pareto_frontier(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Generate Recall@10 vs. QPS Pareto points across all 4 index families at current scale & filter."""
    points: list[dict[str, Any]] = []

    # 1. Flat Brute-Force (single exact point)
    flat_cfg = dict(cfg, index_family="flat")
    fm = _compute_core_metrics(flat_cfg)
    points.append(
        {
            "index_family": "flat",
            "family_label": "Flat",
            "knob_label": "Exact Scan",
            "recall_at_10_pct": fm["recall_at_10_pct"],
            "qps": fm["qps"],
            "p95_latency_ms": fm["p95_latency_ms"],
            "ram_footprint_gb": fm["ram_footprint_gb"],
        }
    )

    # 2. HNSW sweep over ef_search
    for ef in (16, 32, 64, 128, 256, 512):
        h_cfg = dict(cfg, index_family="hnsw", ef_search=ef)
        hm = _compute_core_metrics(h_cfg)
        points.append(
            {
                "index_family": "hnsw",
                "family_label": "HNSW",
                "knob_label": f"ef={ef}",
                "recall_at_10_pct": hm["recall_at_10_pct"],
                "qps": hm["qps"],
                "p95_latency_ms": hm["p95_latency_ms"],
                "ram_footprint_gb": hm["ram_footprint_gb"],
            }
        )

    # 3. IVF-PQ sweep over nprobe (clamped to <= ivf_nlist)
    for np_val in (4, 16, 64, 128, 256):
        eff_np = min(np_val, cfg["ivf_nlist"])
        i_cfg = dict(cfg, index_family="ivf_pq", ivf_nprobe=eff_np)
        im = _compute_core_metrics(i_cfg)
        points.append(
            {
                "index_family": "ivf_pq",
                "family_label": "IVF-PQ",
                "knob_label": f"nprobe={eff_np}",
                "recall_at_10_pct": im["recall_at_10_pct"],
                "qps": im["qps"],
                "p95_latency_ms": im["p95_latency_ms"],
                "ram_footprint_gb": im["ram_footprint_gb"],
            }
        )

    # 4. DiskANN/Vamana sweep over beam_width
    for bw in (16, 32, 64, 128, 256):
        d_cfg = dict(cfg, index_family="diskann", diskann_beam_width=bw)
        dm = _compute_core_metrics(d_cfg)
        points.append(
            {
                "index_family": "diskann",
                "family_label": "DiskANN",
                "knob_label": f"beam={bw}",
                "recall_at_10_pct": dm["recall_at_10_pct"],
                "qps": dm["qps"],
                "p95_latency_ms": dm["p95_latency_ms"],
                "ram_footprint_gb": dm["ram_footprint_gb"],
            }
        )

    return points


def _build_selectivity_curve(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Sweep 1%..100% filter selectivity comparing Pre-Filtering vs. Post-Filtering."""
    curve: list[dict[str, Any]] = []
    for sel_pct in SELECTIVITY_SWEEP_PCT:
        pre = _compute_core_metrics(
            dict(cfg, filter_mode="pre_filter", filter_selectivity_pct=sel_pct)
        )
        post = _compute_core_metrics(
            dict(cfg, filter_mode="post_filter", filter_selectivity_pct=sel_pct)
        )
        curve.append(
            {
                "selectivity_pct": _round2(sel_pct),
                "pre_filter_recall_pct": pre["recall_at_10_pct"],
                "post_filter_recall_pct": post["recall_at_10_pct"],
                "recall_gap_pct": _round2(pre["recall_at_10_pct"] - post["recall_at_10_pct"]),
                "pre_filter_p95_ms": pre["p95_latency_ms"],
                "post_filter_p95_ms": post["p95_latency_ms"],
            }
        )
    return curve


def _determine_verdict(cfg: dict[str, Any], metrics: dict[str, Any]) -> dict[str, Any]:
    """Produce a plain-language operational verdict and bottleneck classification."""
    if cfg["filter_mode"] == "post_filter" and metrics["recall_collapse_pct"] >= 20.0:
        return {
            "status": "warn",
            "bottleneck": "selectivity_collapse",
            "summary": (
                f"Post-filtering selectivity collapse: at {cfg['filter_selectivity_pct']:.0f}% "
                f"selectivity, only ~{metrics['expected_post_survivors']:.1f} of 40 fetched "
                f"candidates survive the filter, dropping Recall@10 to {metrics['recall_at_10_pct']:.1f}%. "
                f"Switch to Pre-Filtering (bitmap-guided traversal)."
            ),
        }
    if metrics["ram_footprint_gb"] > 256.0:
        return {
            "status": "warn",
            "bottleneck": "ram_ceiling",
            "summary": (
                f"Heavy DRAM footprint ({metrics['ram_footprint_gb']:.1f} GB RAM for "
                f"{cfg['num_vectors_m']:.0f}M 1536-d vectors). Consider DiskANN/Vamana (SSD-backed) "
                f"or IVF-PQ compression to cut RAM by 10x-50x."
            ),
        }
    if metrics["p95_latency_ms"] > 100.0:
        return {
            "status": "warn",
            "bottleneck": "latency_budget",
            "summary": (
                f"p95 search latency ({metrics['p95_latency_ms']:.1f} ms) exceeds interactive 100 ms "
                f"SLO at {cfg['num_vectors_m']:.0f}M vectors. Move from linear scan to HNSW, IVF-PQ, "
                f"or DiskANN/Vamana."
            ),
        }
    return {
        "status": "ok",
        "bottleneck": "balanced",
        "summary": (
            f"Healthy ANN operating point: {metrics['recall_at_10_pct']:.1f}% Recall@10 at "
            f"{metrics['qps']:.0f} QPS ({metrics['p95_latency_ms']:.2f} ms p95) using "
            f"{metrics['ram_footprint_gb']:.2f} GB RAM and {metrics['ssd_footprint_gb']:.2f} GB SSD."
        ),
    }


def simulate_ann_index(config: dict[str, Any] | None = None) -> dict[str, Any]:
    """Run deterministic ANN index simulation with Pareto frontier and selectivity-collapse sweep."""
    cfg = _normalize_config(config)
    metrics = _compute_core_metrics(cfg)
    pareto = _build_pareto_frontier(cfg)
    sel_curve = _build_selectivity_curve(cfg)
    verdict = _determine_verdict(cfg, metrics)

    return {
        "config": cfg,
        "index_family": copy.deepcopy(INDEX_FAMILY_CATALOG[cfg["index_family"]]),
        "filter_mode": copy.deepcopy(FILTER_MODE_CATALOG[cfg["filter_mode"]]),
        "vector_dim": VECTOR_DIM,
        "metrics": metrics,
        "verdict": verdict,
        "pareto_frontier": pareto,
        "selectivity_curve": sel_curve,
        "mode": "live_python_simulator",
    }


def sign_receipt(body: dict[str, Any]) -> dict[str, Any]:
    """Attach canonical timestamp-free SHA-256 receipt_sha256 over sorted compact JSON."""
    clean = {k: v for k, v in body.items() if k != "receipt_sha256"}
    digest = hashlib.sha256(
        json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
    return {**clean, "receipt_sha256": digest}


def verify_receipt(receipt: dict[str, Any]) -> bool:
    """Verify canonical SHA-256 signature on a receipt dict."""
    if not isinstance(receipt, dict):
        return False
    claimed = receipt.get("receipt_sha256")
    if not isinstance(claimed, str) or len(claimed) != 64:
        return False
    clean = {k: v for k, v in receipt.items() if k != "receipt_sha256"}
    expected = hashlib.sha256(
        json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("utf-8")
    ).hexdigest()
    return claimed == expected


def verify_ann_index_suite(
    *,
    write_receipt: bool = True,
    out_path: Path | None = None,
) -> dict[str, Any]:
    """Benchmark all 4 ANN index families, verify 8 physics invariants, and emit signed receipt."""
    family_benchmarks: list[dict[str, Any]] = []
    by_family_unfiltered: dict[str, dict[str, Any]] = {}

    for fam_id in INDEX_FAMILY_CATALOG:
        sim_unfiltered = simulate_ann_index(
            {
                "index_family": fam_id,
                "num_vectors_m": 10.0,
                "filter_mode": "pre_filter",
                "filter_selectivity_pct": 100.0,
            }
        )
        by_family_unfiltered[fam_id] = sim_unfiltered
        m = sim_unfiltered["metrics"]
        family_benchmarks.append(
            {
                "index_family": fam_id,
                "name": sim_unfiltered["index_family"]["name"],
                "storage_tier": sim_unfiltered["index_family"]["storage_tier"],
                "num_vectors_m": 10.0,
                "recall_at_10_pct": m["recall_at_10_pct"],
                "qps": m["qps"],
                "p95_latency_ms": m["p95_latency_ms"],
                "ram_footprint_gb": m["ram_footprint_gb"],
                "ssd_footprint_gb": m["ssd_footprint_gb"],
                "build_time_minutes": m["build_time_minutes"],
                "build_time_hours": m["build_time_hours"],
                "ram_compression_ratio": m["ram_compression_ratio"],
            }
        )

    default_sim = simulate_ann_index(DEFAULT_CONFIG)

    # Probe configs for invariants
    hnsw_ef32 = simulate_ann_index({"index_family": "hnsw", "ef_search": 32, "filter_selectivity_pct": 100.0})
    hnsw_ef128 = by_family_unfiltered["hnsw"]
    hnsw_ef512 = simulate_ann_index({"index_family": "hnsw", "ef_search": 512, "filter_selectivity_pct": 100.0})

    ivf_np8 = simulate_ann_index({"index_family": "ivf_pq", "ivf_nprobe": 8, "filter_selectivity_pct": 100.0})
    ivf_np64 = by_family_unfiltered["ivf_pq"]
    ivf_np256 = simulate_ann_index({"index_family": "ivf_pq", "ivf_nprobe": 256, "filter_selectivity_pct": 100.0})

    hnsw_100m = simulate_ann_index({"index_family": "hnsw", "num_vectors_m": 100.0, "filter_selectivity_pct": 100.0})
    diskann_100m = simulate_ann_index({"index_family": "diskann", "num_vectors_m": 100.0, "filter_selectivity_pct": 100.0})

    hnsw_pre_1pct = simulate_ann_index(
        {"index_family": "hnsw", "filter_mode": "pre_filter", "filter_selectivity_pct": 1.0}
    )
    hnsw_post_1pct = simulate_ann_index(
        {"index_family": "hnsw", "filter_mode": "post_filter", "filter_selectivity_pct": 1.0}
    )

    scale_ok = True
    for fam_id in INDEX_FAMILY_CATALOG:
        s1 = simulate_ann_index({"index_family": fam_id, "num_vectors_m": 1.0})["metrics"]
        s100 = simulate_ann_index({"index_family": fam_id, "num_vectors_m": 100.0})["metrics"]
        if not (
            s100["ram_footprint_gb"] > s1["ram_footprint_gb"]
            and s100["ssd_footprint_gb"] > s1["ssd_footprint_gb"]
            and s100["build_time_minutes"] > s1["build_time_minutes"]
        ):
            scale_ok = False

    pareto_families = {pt["index_family"] for pt in default_sim["pareto_frontier"]}
    sel_curve = default_sim["selectivity_curve"]
    post_recalls = [pt["post_filter_recall_pct"] for pt in sel_curve]

    flat_m = by_family_unfiltered["flat"]["metrics"]
    hnsw_m = by_family_unfiltered["hnsw"]["metrics"]
    ivf_m = by_family_unfiltered["ivf_pq"]["metrics"]
    disk_m = by_family_unfiltered["diskann"]["metrics"]

    invariants = [
        {
            "id": "INV-01",
            "name": "all_four_index_families_simulated_valid",
            "passed": (
                len(family_benchmarks) == 4
                and all(
                    0.0 < b["recall_at_10_pct"] <= 100.0
                    and b["qps"] > 0.0
                    and b["p95_latency_ms"] > 0.0
                    and b["ram_footprint_gb"] > 0.0
                    and b["ssd_footprint_gb"] > 0.0
                    and b["build_time_minutes"] > 0.0
                    for b in family_benchmarks
                )
            ),
            "detail": f"{len(family_benchmarks)}/4 index families verified at 10M 1536-d vectors with bounded metrics",
        },
        {
            "id": "INV-02",
            "name": "flat_exact_recall_100_and_slowest_qps",
            "passed": (
                flat_m["recall_at_10_pct"] == 100.0
                and flat_m["qps"] < hnsw_m["qps"]
                and flat_m["qps"] < ivf_m["qps"]
                and flat_m["qps"] < disk_m["qps"]
            ),
            "detail": (
                f"Flat Recall@10={flat_m['recall_at_10_pct']:.1f}%, QPS={flat_m['qps']:.2f} "
                f"< DiskANN ({disk_m['qps']:.0f}), HNSW ({hnsw_m['qps']:.0f}), IVF-PQ ({ivf_m['qps']:.0f})"
            ),
        },
        {
            "id": "INV-03",
            "name": "hnsw_ef_search_trades_qps_for_recall",
            "passed": (
                hnsw_ef32["metrics"]["recall_at_10_pct"]
                < hnsw_ef128["metrics"]["recall_at_10_pct"]
                < hnsw_ef512["metrics"]["recall_at_10_pct"]
                and hnsw_ef32["metrics"]["qps"]
                > hnsw_ef128["metrics"]["qps"]
                > hnsw_ef512["metrics"]["qps"]
            ),
            "detail": (
                f"ef=32 ({hnsw_ef32['metrics']['recall_at_10_pct']:.1f}% / {hnsw_ef32['metrics']['qps']:.0f} QPS) -> "
                f"ef=128 ({hnsw_ef128['metrics']['recall_at_10_pct']:.1f}% / {hnsw_ef128['metrics']['qps']:.0f} QPS) -> "
                f"ef=512 ({hnsw_ef512['metrics']['recall_at_10_pct']:.1f}% / {hnsw_ef512['metrics']['qps']:.0f} QPS)"
            ),
        },
        {
            "id": "INV-04",
            "name": "ivf_pq_compresses_ram_over_10x_and_nprobe_raises_recall",
            "passed": (
                ivf_m["ram_footprint_gb"] * 10.0 < hnsw_m["ram_footprint_gb"]
                and ivf_np8["metrics"]["recall_at_10_pct"]
                < ivf_np64["metrics"]["recall_at_10_pct"]
                < ivf_np256["metrics"]["recall_at_10_pct"]
            ),
            "detail": (
                f"IVF-PQ RAM={ivf_m['ram_footprint_gb']:.2f} GB vs HNSW={hnsw_m['ram_footprint_gb']:.2f} GB; "
                f"nprobe 8->64->256 recall: {ivf_np8['metrics']['recall_at_10_pct']:.1f}%->"
                f"{ivf_np64['metrics']['recall_at_10_pct']:.1f}%->{ivf_np256['metrics']['recall_at_10_pct']:.1f}%"
            ),
        },
        {
            "id": "INV-05",
            "name": "diskann_cuts_ram_over_10x_at_100m_with_high_recall",
            "passed": (
                diskann_100m["metrics"]["ram_footprint_gb"] * 10.0
                < hnsw_100m["metrics"]["ram_footprint_gb"]
                and diskann_100m["metrics"]["recall_at_10_pct"] > 90.0
            ),
            "detail": (
                f"100M vectors: DiskANN RAM={diskann_100m['metrics']['ram_footprint_gb']:.1f} GB "
                f"(Recall@10={diskann_100m['metrics']['recall_at_10_pct']:.1f}%) vs "
                f"HNSW RAM={hnsw_100m['metrics']['ram_footprint_gb']:.1f} GB"
            ),
        },
        {
            "id": "INV-06",
            "name": "post_filter_collapses_recall_at_low_selectivity",
            "passed": (
                hnsw_post_1pct["metrics"]["recall_at_10_pct"] < 15.0
                and hnsw_pre_1pct["metrics"]["recall_at_10_pct"] > 85.0
                and (
                    hnsw_pre_1pct["metrics"]["recall_at_10_pct"]
                    - hnsw_post_1pct["metrics"]["recall_at_10_pct"]
                )
                > 70.0
            ),
            "detail": (
                f"At 1% selectivity: Pre-Filter Recall@10={hnsw_pre_1pct['metrics']['recall_at_10_pct']:.1f}% "
                f"vs Post-Filter={hnsw_post_1pct['metrics']['recall_at_10_pct']:.1f}%"
            ),
        },
        {
            "id": "INV-07",
            "name": "scale_1m_to_100m_increases_footprint_and_build_time",
            "passed": scale_ok,
            "detail": "1M -> 100M vectors increases RAM, SSD, and build time across all 4 index families",
        },
        {
            "id": "INV-08",
            "name": "pareto_and_selectivity_sweeps_complete_and_monotonic",
            "passed": (
                pareto_families == set(INDEX_FAMILY_CATALOG.keys())
                and [pt["selectivity_pct"] for pt in sel_curve] == list(SELECTIVITY_SWEEP_PCT)
                and all(post_recalls[i] < post_recalls[i + 1] for i in range(len(post_recalls) - 1))
            ),
            "detail": (
                f"Pareto covers {len(pareto_families)}/4 families ({len(default_sim['pareto_frontier'])} pts); "
                f"post-filter recall rises {post_recalls[0]:.1f}% -> {post_recalls[-1]:.1f}% across 1%..100% selectivity"
            ),
        },
    ]

    passed_count = sum(1 for inv in invariants if inv["passed"])
    all_verified = passed_count == len(invariants)

    body: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "index_families_total": len(INDEX_FAMILY_CATALOG),
        "filter_modes_total": len(FILTER_MODE_CATALOG),
        "vector_dim": VECTOR_DIM,
        "scale_points_m": list(SCALE_POINTS_M),
        "invariants_passed": passed_count,
        "invariants_total": len(invariants),
        "all_verified": all_verified,
        "default_simulation": default_sim,
        "family_benchmarks": family_benchmarks,
        "invariants": invariants,
    }
    signed = sign_receipt(body)

    if write_receipt:
        target = out_path if out_path is not None else RECEIPT_PATH
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(signed, indent=2) + "\n", encoding="utf-8")

    return signed


def load_or_run_receipt(path: Path | None = None) -> dict[str, Any]:
    """Load an existing verified receipt from disk or compute a fresh one."""
    target = path if path is not None else RECEIPT_PATH
    if target.exists():
        try:
            loaded = json.loads(target.read_text(encoding="utf-8"))
            if (
                isinstance(loaded, dict)
                and verify_receipt(loaded)
                and loaded.get("all_verified") is True
            ):
                return loaded
        except (OSError, json.JSONDecodeError):
            pass
    return verify_ann_index_suite(write_receipt=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Vector DB & ANN Index Internals Lab CLI"
    )
    parser.add_argument(
        "--verify-all",
        action="store_true",
        help="Run all 4 ANN index benchmarks & 8 invariants and write signed receipt",
    )
    parser.add_argument(
        "--verify-receipt",
        type=Path,
        default=None,
        help="Verify SHA-256 signature and invariants of an existing receipt JSON",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Print index family catalog, filter modes, sweep points, and defaults as JSON",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Override output receipt path for --verify-all",
    )
    args = parser.parse_args(argv)

    if args.list:
        print(json.dumps(list_ann_index_catalog(), indent=2))
        return 0

    if args.verify_receipt is not None:
        receipt_file: Path = args.verify_receipt
        if not receipt_file.exists():
            print(f"ERROR: receipt file not found: {receipt_file}", file=sys.stderr)
            return 1
        try:
            data = json.loads(receipt_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"ERROR: failed to read receipt JSON: {exc}", file=sys.stderr)
            return 1
        if not isinstance(data, dict) or not verify_receipt(data):
            print("ERROR: receipt SHA-256 verification failed", file=sys.stderr)
            return 1
        if data.get("all_verified") is not True:
            print("ERROR: receipt all_verified is not True", file=sys.stderr)
            return 1
        print(
            f"VERIFIED: {receipt_file} "
            f"(families={data.get('index_families_total')}, "
            f"invariants={data.get('invariants_passed')}/{data.get('invariants_total')}, "
            f"sha256={data['receipt_sha256'][:16]}...)"
        )
        return 0

    if args.verify_all:
        receipt = verify_ann_index_suite(write_receipt=True, out_path=args.out)
        target = args.out if args.out is not None else RECEIPT_PATH
        print(
            f"ANN INDEX LAB SUITE: {receipt['invariants_passed']}/{receipt['invariants_total']} invariants passed, "
            f"{receipt['index_families_total']} index families verified -> {target} "
            f"(sha256={receipt['receipt_sha256'][:16]}...)"
        )
        return 0 if receipt["all_verified"] else 1

    print(json.dumps(simulate_ann_index(DEFAULT_CONFIG), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
