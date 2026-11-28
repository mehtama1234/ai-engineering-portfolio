"""Command-line interface for kv-cache-planner."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from kv_cache_planner.core import (
    MODEL_PRESETS,
    PRECISION_BYTES,
    ModelAttentionConfig,
    WorkloadConfig,
    compare_precisions,
    compute_kv_footprint,
    get_preset,
    max_batch_size_for_budget,
    max_sequence_length_for_budget,
)
from kv_cache_planner.extensions import (
    HARDWARE_PRESETS,
    PagedAttentionConfig,
    analyze_paged_fragmentation,
    plan_sharding,
    recommend_sharding_plans,
    run_benchmark,
)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kv-cache-planner",
        description="Compute exact KV-cache memory footprints across GQA/MQA/MLA, sequence lengths, precisions, and batch sizes.",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a built-in demonstration comparing Llama-3-70B, Mistral-7B, and DeepSeek-V3 MLA.",
    )
    parser.add_argument(
        "--list-presets",
        action="store_true",
        help="List all built-in model architecture presets as JSON.",
    )
    parser.add_argument(
        "--list-hardware",
        action="store_true",
        help="List built-in GPU hardware presets (H100, H200, B200) as JSON.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale/stress benchmark (<= 200ms) and print JSON receipts.",
    )
    parser.add_argument(
        "--bench-iterations",
        type=int,
        default=50,
        help="Number of sweep iterations for --bench (default: 50).",
    )
    parser.add_argument("--preset", type=str, help="Built-in model preset name (e.g., llama3-70b).")
    parser.add_argument("--name", type=str, default="custom-model", help="Custom model name.")
    parser.add_argument("--layers", type=int, help="Number of transformer layers.")
    parser.add_argument("--q-heads", type=int, help="Number of query attention heads.")
    parser.add_argument("--kv-heads", type=int, help="Number of KV attention heads.")
    parser.add_argument("--head-dim", type=int, help="Dimension per attention head.")
    parser.add_argument("--sliding-window", type=int, default=None, help="Sliding window size in tokens.")
    parser.add_argument(
        "--sliding-layers",
        type=int,
        default=None,
        help="Number of layers using sliding window (defaults to all layers if --sliding-window is set).",
    )
    parser.add_argument("--mla-latent-dim", type=int, default=None, help="MLA compressed KV latent dimension.")

    parser.add_argument("--batch-size", type=int, default=16, help="Batch size (concurrent sequences).")
    parser.add_argument("--prompt-tokens", type=int, default=4096, help="Prompt length in tokens.")
    parser.add_argument("--decode-tokens", type=int, default=512, help="Generated decode tokens.")
    parser.add_argument(
        "--precision",
        type=str,
        default="bf16",
        choices=sorted(PRECISION_BYTES.keys()),
        help="KV-cache storage precision.",
    )
    parser.add_argument("--tp", type=int, default=1, help="Tensor parallelism degree.")
    parser.add_argument("--page-size", type=int, default=None, help="PagedAttention block size in tokens.")
    parser.add_argument("--shared-prefix", type=int, default=0, help="Shared prefix tokens cached once across batch.")
    parser.add_argument("--quant-group-size", type=int, default=None, help="Quantization group size for scale overhead.")
    parser.add_argument("--budget-gib", type=float, default=None, help="Per-rank VRAM budget for KV cache in GiB.")
    parser.add_argument(
        "--compare-precisions",
        action="store_true",
        help="Include precision comparison table (fp16, bf16, fp8, int8, int4).",
    )
    parser.add_argument(
        "--hardware",
        type=str,
        default=None,
        help="Target GPU hardware preset (h100, h100-sxm, h100-nvl, h200, h200-sxm, b200, b200-sxm).",
    )
    parser.add_argument("--pp", type=int, default=1, help="Pipeline parallelism degree for sharding plans.")
    parser.add_argument("--dp", type=int, default=1, help="Data parallelism degree for sharding plans.")
    parser.add_argument(
        "--gpus",
        type=int,
        default=None,
        help="Total cluster GPUs for automatic TP/PP/DP sharding recommendation (requires --hardware).",
    )
    parser.add_argument(
        "--weight-precision",
        type=str,
        default="bf16",
        choices=sorted(PRECISION_BYTES.keys()),
        help="Model weight precision for hardware sharding VRAM estimates.",
    )
    parser.add_argument(
        "--paged-seq-lens",
        type=str,
        default=None,
        help="Comma-separated heterogeneous sequence lengths for PagedAttention fragmentation analysis.",
    )
    return parser


def _resolve_model(args: argparse.Namespace) -> ModelAttentionConfig:
    if args.preset:
        return get_preset(args.preset)
    missing = [
        flag
        for flag, val in [
            ("--layers", args.layers),
            ("--q-heads", args.q_heads),
            ("--kv-heads", args.kv_heads),
            ("--head-dim", args.head_dim),
        ]
        if val is None
    ]
    if missing:
        raise ValueError(f"specify --preset or all custom geometry flags; missing: {', '.join(missing)}")
    return ModelAttentionConfig(
        name=args.name,
        num_layers=args.layers,
        num_query_heads=args.q_heads,
        num_kv_heads=args.kv_heads,
        head_dim=args.head_dim,
        sliding_window=args.sliding_window,
        num_sliding_layers=args.sliding_layers,
        mla_latent_dim=args.mla_latent_dim,
    )


def _run_demo() -> dict:
    llama70b = get_preset("llama3-70b")
    mistral7b = get_preset("mistral-7b")
    deepseek = get_preset("deepseek-v3-mla")

    llama_report = compute_kv_footprint(
        llama70b,
        WorkloadConfig(
            batch_size=32,
            prompt_tokens=8192,
            decode_tokens=512,
            precision="fp8",
            tensor_parallel=4,
            page_size=16,
            shared_prefix_tokens=1024,
            vram_budget_gib=24.0,
        ),
    )
    mistral_report = compute_kv_footprint(
        mistral7b,
        WorkloadConfig(
            batch_size=32,
            prompt_tokens=8192,
            decode_tokens=512,
            precision="bf16",
            tensor_parallel=1,
            page_size=16,
            vram_budget_gib=24.0,
        ),
    )
    deepseek_report = compute_kv_footprint(
        deepseek,
        WorkloadConfig(
            batch_size=32,
            prompt_tokens=8192,
            decode_tokens=512,
            precision="bf16",
            tensor_parallel=8,
            page_size=64,
            vram_budget_gib=24.0,
        ),
    )
    max_batch = max_batch_size_for_budget(
        llama70b,
        prompt_tokens=8192,
        decode_tokens=512,
        vram_budget_gib=24.0,
        precision="fp8",
        tensor_parallel=4,
        page_size=16,
        shared_prefix_tokens=1024,
    )
    return {
        "demo": True,
        "scenarios": [
            llama_report.to_dict(),
            mistral_report.to_dict(),
            deepseek_report.to_dict(),
        ],
        "llama3_70b_max_batch_at_24gib_fp8_tp4": max_batch,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.demo:
            print(json.dumps(_run_demo(), indent=2))
            return 0

        if args.bench:
            print(json.dumps(run_benchmark(iterations=args.bench_iterations), indent=2))
            return 0

        if args.list_hardware:
            payload = {name: hw.to_dict() for name, hw in sorted(HARDWARE_PRESETS.items())}
            print(json.dumps(payload, indent=2))
            return 0

        if args.list_presets:
            payload = {
                name: {
                    "attention_type": cfg.attention_type,
                    "num_layers": cfg.num_layers,
                    "num_query_heads": cfg.num_query_heads,
                    "num_kv_heads": cfg.num_kv_heads,
                    "head_dim": cfg.head_dim,
                    "sliding_window": cfg.sliding_window,
                    "mla_latent_dim": cfg.mla_latent_dim,
                }
                for name, cfg in sorted(MODEL_PRESETS.items())
            }
            print(json.dumps(payload, indent=2))
            return 0

        model = _resolve_model(args)
        workload = WorkloadConfig(
            batch_size=args.batch_size,
            prompt_tokens=args.prompt_tokens,
            decode_tokens=args.decode_tokens,
            precision=args.precision,
            tensor_parallel=args.tp,
            page_size=args.page_size,
            shared_prefix_tokens=args.shared_prefix,
            quant_group_size=args.quant_group_size,
            vram_budget_gib=args.budget_gib,
        )
        report = compute_kv_footprint(model, workload)
        output: dict = {"report": report.to_dict()}

        if args.budget_gib is not None:
            output["capacity_limits"] = {
                "max_batch_size": max_batch_size_for_budget(
                    model,
                    prompt_tokens=workload.prompt_tokens,
                    decode_tokens=workload.decode_tokens,
                    vram_budget_gib=args.budget_gib,
                    precision=workload.precision,
                    tensor_parallel=workload.tensor_parallel,
                    page_size=workload.page_size,
                    shared_prefix_tokens=workload.shared_prefix_tokens,
                    quant_group_size=workload.quant_group_size,
                ),
                "max_sequence_length": max_sequence_length_for_budget(
                    model,
                    batch_size=workload.batch_size,
                    vram_budget_gib=args.budget_gib,
                    precision=workload.precision,
                    tensor_parallel=workload.tensor_parallel,
                    page_size=workload.page_size,
                    quant_group_size=workload.quant_group_size,
                ),
            }

        if args.compare_precisions:
            output["precision_comparison"] = compare_precisions(model, workload)

        if args.paged_seq_lens:
            seq_lens = [int(tok.strip()) for tok in args.paged_seq_lens.split(",") if tok.strip()]
            paged_report = analyze_paged_fragmentation(
                model,
                sequence_lengths=seq_lens,
                precision=workload.precision,
                tensor_parallel=workload.tensor_parallel,
                pipeline_parallel=args.pp,
                paged_config=PagedAttentionConfig(block_size=workload.page_size or 16),
                shared_prefix_tokens=workload.shared_prefix_tokens,
                quant_group_size=workload.quant_group_size,
                vram_budget_gib=args.budget_gib,
            )
            output["paged_fragmentation"] = paged_report.to_dict()

        if args.hardware:
            if args.gpus is not None:
                plans = recommend_sharding_plans(
                    model,
                    workload=workload,
                    hardware=args.hardware,
                    total_gpus=args.gpus,
                    weight_precision=args.weight_precision,
                    top_k=5,
                )
                output["sharding_recommendations"] = [p.to_dict() for p in plans]
            else:
                plan = plan_sharding(
                    model,
                    workload=workload,
                    hardware=args.hardware,
                    tensor_parallel=workload.tensor_parallel,
                    pipeline_parallel=args.pp,
                    data_parallel=args.dp,
                    weight_precision=args.weight_precision,
                )
                output["sharding_plan"] = plan.to_dict()

        print(json.dumps(output, indent=2))
        return 0
    except (ValueError, KeyError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
