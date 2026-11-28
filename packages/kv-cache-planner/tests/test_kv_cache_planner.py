"""Tests for kv_cache_planner core logic, edge cases, capacity planning, and CLI."""

from __future__ import annotations

import json
import pytest

from kv_cache_planner import (
    ModelAttentionConfig,
    WorkloadConfig,
    compare_precisions,
    compute_kv_footprint,
    get_preset,
    max_batch_size_for_budget,
    max_sequence_length_for_budget,
    sweep_scenarios,
)
from kv_cache_planner.cli import main as cli_main


def test_exact_gqa_vs_mha_formula() -> None:
    """Verify exact byte count for Llama-3-70B (GQA 8:1) in BF16 at TP=1."""
    llama70b = get_preset("llama3-70b")
    assert llama70b.attention_type == "GQA"
    assert llama70b.gqa_group_size == 8

    workload = WorkloadConfig(
        batch_size=4,
        prompt_tokens=2048,
        decode_tokens=0,
        precision="bf16",
        tensor_parallel=1,
    )
    report = compute_kv_footprint(llama70b, workload)

    # Exact formula: 2 (K,V) * 80 layers * 8 kv_heads * 128 head_dim * 2 bytes * 4 batch * 2048 seq
    expected_bytes = 2 * 80 * 8 * 128 * 2 * 4 * 2048
    assert report.logical_bytes_per_rank == expected_bytes
    assert report.allocated_bytes_per_rank == expected_bytes
    assert report.fragmentation_bytes_per_rank == 0
    assert report.compression_vs_mha_fp16 == 8.0


def test_mqa_replication_and_paged_fragmentation() -> None:
    """Verify KV head replication when TP > num_kv_heads and PagedAttention block rounding."""
    mqa = get_preset("falcon-40b-mqa")
    assert mqa.attention_type == "MQA"

    # 100 tokens with page_size=16 allocates ceil(100/16)*16 = 112 tokens per sequence
    workload = WorkloadConfig(
        batch_size=2,
        prompt_tokens=90,
        decode_tokens=10,
        precision="fp16",
        tensor_parallel=4,
        page_size=16,
    )
    report = compute_kv_footprint(mqa, workload)

    assert report.kv_heads_per_rank == 1
    assert report.kv_heads_replicated is True
    bytes_per_tok = 2 * 60 * 1 * 64 * 2  # 15,360 bytes/token across all layers per rank
    assert report.bytes_per_token_total_per_rank == bytes_per_tok
    assert report.logical_bytes_per_rank == bytes_per_tok * 2 * 100
    assert report.allocated_bytes_per_rank == bytes_per_tok * 2 * 112
    assert report.fragmentation_bytes_per_rank == bytes_per_tok * 2 * 12
    assert report.total_cluster_bytes == report.allocated_bytes_per_rank * 4


def test_sliding_window_hybrid_and_prefix_sharing() -> None:
    """Verify Gemma-2 hybrid sliding/full layers and shared prefix deduplication."""
    gemma = get_preset("gemma2-27b")
    assert gemma.effective_sliding_layers == 23
    assert gemma.full_attention_layers == 23

    # Sequence 8192 > sliding_window 4096:
    # - Full layers store 1024 shared + 8 * 7168 unique = 58,368 token slots
    # - Sliding layers evict oldest 4096 tokens, so all 1024 prefix tokens are evicted;
    #   each sequence keeps 4096 unique tokens -> 8 * 4096 = 32,768 token slots
    workload = WorkloadConfig(
        batch_size=8,
        prompt_tokens=8192,
        decode_tokens=0,
        precision="fp8",
        shared_prefix_tokens=1024,
    )
    report = compute_kv_footprint(gemma, workload)

    bytes_per_tok_layer = 2 * 16 * 128 * 1  # 4,096 bytes
    expected_full = bytes_per_tok_layer * 23 * (1024 + 8 * 7168)
    expected_slide = bytes_per_tok_layer * 23 * (8 * 4096)
    assert report.logical_bytes_per_rank == expected_full + expected_slide


def test_mla_and_int4_quantization_overhead() -> None:
    """Verify MLA latent cache sizing and int4 per-group scale byte overhead."""
    mla = get_preset("deepseek-v3-mla")
    assert mla.attention_type == "MLA"

    workload = WorkloadConfig(
        batch_size=1,
        prompt_tokens=1024,
        decode_tokens=0,
        precision="int4",
        quant_group_size=64,
        scale_bytes=2.0,
    )
    report = compute_kv_footprint(mla, workload)
    # Effective bytes/element = 0.5 + 2.0/64 = 0.53125
    expected_bytes_per_tok_layer = 576 * (0.5 + 2.0 / 64)
    assert report.bytes_per_token_per_layer_per_rank == expected_bytes_per_tok_layer
    assert report.logical_bytes_per_rank == int(expected_bytes_per_tok_layer * 61 * 1024)


def test_capacity_planners_and_sweeps() -> None:
    """Verify max_batch_size_for_budget, max_sequence_length_for_budget, sweep, and precision comparison."""
    llama8b = get_preset("llama3-8b")
    # Per token total in bf16 = 2 * 32 * 8 * 128 * 2 = 131,072 bytes (128 KiB)
    # At 4096 tokens, 1 sequence = 512 MiB = 0.5 GiB -> 4.0 GiB fits exactly 8 sequences
    max_b = max_batch_size_for_budget(
        llama8b,
        prompt_tokens=4096,
        decode_tokens=0,
        vram_budget_gib=4.0,
        precision="bf16",
    )
    assert max_b == 8

    # With batch_size=4 and 2.0 GiB budget -> 0.5 GiB per sequence -> 4096 tokens
    max_seq = max_sequence_length_for_budget(
        llama8b,
        batch_size=4,
        vram_budget_gib=2.0,
        precision="bf16",
    )
    assert max_seq == 4096

    grid = sweep_scenarios(llama8b, batch_sizes=[1, 4], seq_lens=[1024, 2048], precisions=["bf16", "fp8"])
    assert len(grid) == 8

    comp = compare_precisions(
        llama8b,
        WorkloadConfig(batch_size=4, prompt_tokens=2048, precision="bf16"),
    )
    by_prec = {row["precision"]: row["per_rank_gib"] for row in comp}
    assert by_prec["fp16"] == by_prec["bf16"]
    assert pytest.approx(by_prec["fp8"], rel=1e-6) == by_prec["bf16"] / 2.0
    assert pytest.approx(by_prec["int4"], rel=1e-6) == by_prec["bf16"] / 4.0


def test_validation_errors() -> None:
    """Verify invalid model geometry, TP mismatch, and workload parameters raise ValueError."""
    with pytest.raises(ValueError, match="divisible"):
        ModelAttentionConfig("bad", num_layers=12, num_query_heads=32, num_kv_heads=6, head_dim=128)

    with pytest.raises(ValueError, match="unsupported precision"):
        WorkloadConfig(batch_size=1, prompt_tokens=128, precision="fp6")

    with pytest.raises(ValueError, match="shared_prefix_tokens"):
        WorkloadConfig(batch_size=1, prompt_tokens=128, shared_prefix_tokens=256)

    llama8b = get_preset("llama3-8b")
    with pytest.raises(ValueError, match="divisible"):
        compute_kv_footprint(
            llama8b,
            WorkloadConfig(batch_size=1, prompt_tokens=128, tensor_parallel=3),
        )


def test_cli_demo_and_preset_execution(capsys: pytest.CaptureFixture[str]) -> None:
    """Verify CLI --demo, --preset with budget, and error exit codes."""
    rc = cli_main(["--demo"])
    assert rc == 0
    demo_out = json.loads(capsys.readouterr().out)
    assert demo_out["demo"] is True
    assert len(demo_out["scenarios"]) == 3
    assert demo_out["llama3_70b_max_batch_at_24gib_fp8_tp4"] > 0

    rc2 = cli_main(
        [
            "--preset",
            "llama3-8b",
            "--batch-size",
            "8",
            "--prompt-tokens",
            "4096",
            "--decode-tokens",
            "0",
            "--precision",
            "bf16",
            "--budget-gib",
            "4.0",
            "--compare-precisions",
        ]
    )
    assert rc2 == 0
    out2 = json.loads(capsys.readouterr().out)
    assert out2["report"]["fits_budget"] is True
    assert out2["capacity_limits"]["max_batch_size"] == 8
    assert len(out2["precision_comparison"]) == 5

    rc_err = cli_main(["--preset", "nonexistent-model"])
    assert rc_err == 2
    err_out = json.loads(capsys.readouterr().err)
    assert "error" in err_out
