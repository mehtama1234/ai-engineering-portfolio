"""Tests for kv_cache_planner core logic, edge cases, capacity planning, and CLI."""

from __future__ import annotations

import json
import pytest

from kv_cache_planner import (
    HARDWARE_PRESETS,
    ModelAttentionConfig,
    PagedAttentionConfig,
    WorkloadConfig,
    analyze_paged_fragmentation,
    compare_precisions,
    compute_kv_footprint,
    get_hardware_preset,
    get_preset,
    max_batch_size_for_budget,
    max_sequence_length_for_budget,
    plan_sharding,
    recommend_sharding_plans,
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


def test_paged_attention_fragmentation_and_prefix_caching() -> None:
    """Verify heterogeneous PagedAttention block math, prefix deduplication, and watermark pool limits."""
    llama8b = get_preset("llama3-8b")
    # Sequence lengths with partial tail blocks and a 40-token shared prefix at block_size=16:
    # Only floor(40/16) = 2 full blocks (32 tokens) can be hash-shared across sequences.
    # Remaining unique tokens: [17-32 -> capped at 17 -> 1 shared block, 1 unique],
    # Let's test [17, 50, 80] with shared_prefix=40, block_size=16:
    # - seq 17: eff_prefix=17 -> 1 shared block (16 tok), 1 unique tok -> 1 unique block (15 waste)
    # - seq 50: eff_prefix=40 -> 2 shared blocks (32 tok), 18 unique tok -> 2 unique blocks (14 waste)
    # - seq 80: eff_prefix=40 -> 2 shared blocks (32 tok), 48 unique tok -> 3 unique blocks (0 waste)
    # Total shared blocks = max(1, 2, 2) = 2; unique blocks = 1 + 2 + 3 = 6; total = 8 blocks.
    report = analyze_paged_fragmentation(
        llama8b,
        sequence_lengths=[17, 50, 80],
        precision="bf16",
        tensor_parallel=1,
        paged_config=PagedAttentionConfig(
            block_size=16,
            num_gpu_blocks=10,
            block_table_entry_bytes=4,
            watermark_fraction=0.1,
            enable_prefix_caching=True,
        ),
        shared_prefix_tokens=40,
    )
    assert report.prefix_blocks_shared == 2
    assert report.unique_blocks_allocated == 6
    assert report.total_blocks_allocated == 8
    assert report.per_sequence_waste_tokens_max == 15
    assert report.prefix_cache_savings_bytes_per_rank > 0
    # 10 pool blocks with 10% watermark -> 1 reserved, 9 usable -> 8 blocks fits
    assert report.watermark_reserved_blocks == 1
    assert report.usable_pool_blocks == 9
    assert report.fits_block_pool is True
    # Block table metadata: ceil(17/16)+ceil(50/16)+ceil(80/16) = 2 + 4 + 5 = 11 entries * 4 bytes
    assert report.block_table_metadata_bytes_per_rank == 44

    # Tight pool that fails watermark check
    tight = analyze_paged_fragmentation(
        llama8b,
        sequence_lengths=[17, 50, 80],
        precision="bf16",
        paged_config=PagedAttentionConfig(block_size=16, num_gpu_blocks=8, watermark_fraction=0.1),
        shared_prefix_tokens=40,
    )
    assert tight.usable_pool_blocks == 7
    assert tight.fits_block_pool is False


def test_hardware_presets_and_sharding_planner() -> None:
    """Verify H100/H200/B200 presets, uneven PP layer split, and cluster sharding recommendations."""
    assert {"h100-sxm", "h100-nvl", "h200-sxm", "b200-sxm"}.issubset(HARDWARE_PRESETS.keys())
    h100 = get_hardware_preset("h100")
    h200 = get_hardware_preset("h200")
    b200 = get_hardware_preset("b200")
    assert h100.vram_gib < h200.vram_gib < b200.vram_gib
    assert h100.hbm_bandwidth_gbps < h200.hbm_bandwidth_gbps < b200.hbm_bandwidth_gbps

    # Uneven PP split on DeepSeek-V3 (61 layers across PP=4 -> [16, 15, 15, 15])
    deepseek = get_preset("deepseek-v3-mla")
    ds_workload = WorkloadConfig(batch_size=16, prompt_tokens=4096, decode_tokens=256, precision="fp8")
    ds_plan = plan_sharding(
        deepseek,
        workload=ds_workload,
        hardware=b200,
        tensor_parallel=2,
        pipeline_parallel=4,
        data_parallel=1,
        weight_precision="fp8",
    )
    assert ds_plan.layers_per_pp_stage == [16, 15, 15, 15]
    assert ds_plan.max_layers_per_stage == 16
    assert ds_plan.total_gpus == 8

    # Hardware comparison for Llama-3-70B FP8 across H100, H200, B200 at TP=4
    llama70b = get_preset("llama3-70b")
    wl = WorkloadConfig(batch_size=32, prompt_tokens=8192, decode_tokens=512, precision="fp8", page_size=16)
    p_h100 = plan_sharding(llama70b, wl, "h100-sxm", tensor_parallel=4, weight_precision="fp8")
    p_h200 = plan_sharding(llama70b, wl, "h200-sxm", tensor_parallel=4, weight_precision="fp8")
    p_b200 = plan_sharding(llama70b, wl, "b200-sxm", tensor_parallel=4, weight_precision="fp8")
    assert p_h100.available_kv_vram_per_rank_gib < p_h200.available_kv_vram_per_rank_gib < p_b200.available_kv_vram_per_rank_gib
    assert p_b200.estimated_decode_kv_read_ms < p_h200.estimated_decode_kv_read_ms < p_h100.estimated_decode_kv_read_ms

    # Cluster recommendation on 8x H100 SXM
    recs = recommend_sharding_plans(llama70b, wl, "h100-sxm", total_gpus=8, weight_precision="fp8", top_k=5)
    assert len(recs) > 0
    assert recs[0].fits_hardware is True
    assert all(r.total_gpus == 8 for r in recs)

    # Single H100 cannot hold Llama-3-70B in BF16 (~141 GB weights > 80 GiB VRAM)
    infeasible = plan_sharding(llama70b, wl, "h100-sxm", tensor_parallel=1, weight_precision="bf16")
    assert infeasible.fits_hardware is False
    assert infeasible.available_kv_vram_per_rank_gib == 0.0
    assert infeasible.max_batch_size_per_replica == 0


def test_extension_adversarial_edge_cases() -> None:
    """Verify strict validation on malformed PagedAttention, hardware, and sharding inputs."""
    llama8b = get_preset("llama3-8b")
    with pytest.raises(ValueError, match="non-empty"):
        analyze_paged_fragmentation(llama8b, sequence_lengths=[])

    with pytest.raises(ValueError, match="positive"):
        analyze_paged_fragmentation(llama8b, sequence_lengths=[128, 0, 64])

    with pytest.raises(ValueError, match="watermark_fraction"):
        PagedAttentionConfig(block_size=16, watermark_fraction=1.0)

    with pytest.raises(KeyError, match="unknown hardware preset"):
        get_hardware_preset("a100-imaginary")

    wl = WorkloadConfig(batch_size=1, prompt_tokens=128)
    with pytest.raises(ValueError, match="cannot exceed num_layers"):
        plan_sharding(llama8b, wl, "h100", tensor_parallel=1, pipeline_parallel=64)


def test_cli_bench_and_extension_flags(capsys: pytest.CaptureFixture[str]) -> None:
    """Verify CLI --bench executes within 200ms budget and --list-hardware/--hardware/--paged-seq-lens work."""
    rc_bench = cli_main(["--bench"])
    assert rc_bench == 0
    bench_out = json.loads(capsys.readouterr().out)
    assert bench_out["benchmark"] is True
    assert bench_out["within_budget_200ms"] is True
    assert bench_out["elapsed_ms"] <= 200.0
    assert bench_out["footprint_evals"] > 0
    assert len(bench_out["hardware_summary"]) == 3
    assert len(bench_out["paged_summary"]) == 3

    rc_hw = cli_main(["--list-hardware"])
    assert rc_hw == 0
    hw_out = json.loads(capsys.readouterr().out)
    assert "h100-sxm" in hw_out and "h200-sxm" in hw_out and "b200-sxm" in hw_out

    rc_plan = cli_main(
        [
            "--preset",
            "llama3-70b",
            "--batch-size",
            "16",
            "--prompt-tokens",
            "4096",
            "--decode-tokens",
            "512",
            "--precision",
            "fp8",
            "--tp",
            "4",
            "--page-size",
            "16",
            "--hardware",
            "b200",
            "--gpus",
            "8",
            "--weight-precision",
            "fp8",
            "--paged-seq-lens",
            "513,1025,2049",
        ]
    )
    assert rc_plan == 0
    plan_out = json.loads(capsys.readouterr().out)
    assert plan_out["paged_fragmentation"]["num_sequences"] == 3
    assert len(plan_out["sharding_recommendations"]) > 0
    assert plan_out["sharding_recommendations"][0]["hardware_name"] == "b200-sxm"

