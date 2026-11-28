"""Command-line interface for quant-tradeoff-lab."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from .core import (
    DEFAULT_FORMATS,
    PRESET_HARDWARE,
    PRESET_MODELS,
    WorkloadSpec,
    evaluate_sweep,
    max_feasible_batch_size,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="quant-tradeoff-lab",
        description=(
            "Model FP16/FP8/INT8/INT4 memory compression, decode bandwidth speedup, "
            "and perplexity-budget tradeoffs."
        ),
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a built-in demo sweep (llama-70b on a100-80gb, batch=8, ctx=4096).",
    )
    parser.add_argument(
        "--model",
        choices=sorted(PRESET_MODELS.keys()),
        default="llama-8b",
        help="Preset model configuration (default: llama-8b).",
    )
    parser.add_argument(
        "--hardware",
        choices=sorted(PRESET_HARDWARE.keys()),
        default="rtx-4090-24gb",
        help="Preset accelerator configuration (default: rtx-4090-24gb).",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=1,
        help="Decode batch size (default: 1).",
    )
    parser.add_argument(
        "--context-length",
        type=int,
        default=2048,
        help="Active sequence length per request (default: 2048).",
    )
    parser.add_argument(
        "--kv-cache-bits",
        type=float,
        default=16.0,
        help="Bits per KV cache element (default: 16.0).",
    )
    parser.add_argument(
        "--max-ppl-increase-pct",
        type=float,
        default=1.0,
        help="Maximum tolerated relative perplexity increase in percent (default: 1.0).",
    )
    parser.add_argument(
        "--formats",
        nargs="+",
        choices=list(DEFAULT_FORMATS.keys()),
        default=list(DEFAULT_FORMATS.keys()),
        help="Quantization formats to compare (default: FP16 FP8 INT8 INT4).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.demo:
            model = PRESET_MODELS["llama-70b"]
            hardware = PRESET_HARDWARE["a100-80gb"]
            workload = WorkloadSpec(
                batch_size=8,
                context_length=4096,
                kv_cache_bits=16.0,
                max_ppl_increase_pct=1.0,
            )
            selected_formats = list(DEFAULT_FORMATS.values())
        else:
            model = PRESET_MODELS[args.model]
            hardware = PRESET_HARDWARE[args.hardware]
            workload = WorkloadSpec(
                batch_size=args.batch_size,
                context_length=args.context_length,
                kv_cache_bits=args.kv_cache_bits,
                max_ppl_increase_pct=args.max_ppl_increase_pct,
            )
            selected_formats = [DEFAULT_FORMATS[name] for name in args.formats]

        report = evaluate_sweep(model, hardware, workload, formats=selected_formats)
        payload = report.to_dict()
        payload["max_feasible_batch_by_format"] = {
            fmt.name: max_feasible_batch_size(
                model,
                hardware,
                fmt,
                context_length=workload.context_length,
                kv_cache_bits=workload.kv_cache_bits,
            )
            for fmt in selected_formats
        }
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
        return 2

    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
