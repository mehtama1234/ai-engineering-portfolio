"""Command-line interface for accel-roofline-calc."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from .core import (
    HARDWARE_PRESETS,
    HardwareSpec,
    KernelSpec,
    analyze_kernel,
    analyze_workload,
    attention_kernel,
    elementwise_kernel,
    gemm_kernel,
    get_hardware_preset,
    sweep_roofline_curve,
)
from .extensions import (
    analyze_memory_hierarchy,
    build_operator_suite,
    get_hierarchy_preset,
    render_roofline_svg,
    run_benchmark,
)


def _resolve_hardware(args: argparse.Namespace) -> HardwareSpec:
    if args.peak_tflops is not None or args.bandwidth_gbs is not None:
        if args.peak_tflops is None or args.bandwidth_gbs is None:
            raise ValueError(
                "Both --peak-tflops and --bandwidth-gbs must be provided for custom hardware"
            )
        return HardwareSpec(
            name=args.hardware_name or "Custom Accelerator",
            peak_tflops=args.peak_tflops,
            memory_bandwidth_gbs=args.bandwidth_gbs,
            precision=args.precision,
        )
    return get_hardware_preset(args.preset)


def _run_demo(preset: str) -> dict[str, object]:
    hw = get_hardware_preset(preset)
    kernels = [
        elementwise_kernel(
            num_elements=67_108_864,
            ops_per_element=8.0,
            reads=1,
            writes=1,
            dtype_bytes=2,
            name="gelu_64m",
            measured_time_ms=0.11,
        ),
        gemm_kernel(
            m=16,
            n=4096,
            k=4096,
            dtype_bytes=2,
            name="decode_gemm_b16",
            measured_time_ms=0.015,
        ),
        gemm_kernel(
            m=4096,
            n=4096,
            k=4096,
            dtype_bytes=2,
            name="prefill_gemm_4k",
            measured_time_ms=0.22,
        ),
        attention_kernel(
            batch=4,
            heads=32,
            seq_len=2048,
            head_dim=128,
            dtype_bytes=2,
            flash=False,
            measured_time_ms=1.15,
        ),
        attention_kernel(
            batch=4,
            heads=32,
            seq_len=2048,
            head_dim=128,
            dtype_bytes=2,
            flash=True,
            measured_time_ms=0.38,
        ),
    ]
    report = analyze_workload(hw, kernels)
    payload = report.to_dict()
    payload["roofline_curve"] = sweep_roofline_curve(hw)
    return payload


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="accel-roofline-calc",
        description=(
            "Hardware roofline analyzer computing arithmetic intensity, "
            "compute vs. memory-bandwidth bounds, and utilization."
        ),
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run a built-in multi-kernel demo workload and emit JSON.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a deterministic scale/stress benchmark across FlashAttention/GEMM/MoE operators and emit JSON receipts.",
    )
    parser.add_argument(
        "--bench-iterations",
        type=int,
        default=40,
        help="Number of suite iterations for --bench (default: 40).",
    )
    parser.add_argument(
        "--list-presets",
        action="store_true",
        help="List built-in hardware presets as JSON.",
    )
    parser.add_argument(
        "--preset",
        default="h100_sxm_bf16",
        help="Built-in hardware preset (default: h100_sxm_bf16).",
    )
    parser.add_argument(
        "--hardware-name",
        default=None,
        help="Custom hardware name (used with --peak-tflops and --bandwidth-gbs).",
    )
    parser.add_argument(
        "--peak-tflops",
        type=float,
        default=None,
        help="Custom peak compute throughput in TFLOP/s.",
    )
    parser.add_argument(
        "--bandwidth-gbs",
        type=float,
        default=None,
        help="Custom peak memory bandwidth in GB/s.",
    )
    parser.add_argument(
        "--precision",
        default="bf16",
        help="Precision label for custom hardware (default: bf16).",
    )

    subparsers = parser.add_subparsers(dest="command")

    analyze_p = subparsers.add_parser(
        "analyze",
        help="Analyze a single custom kernel given FLOPs and bytes moved.",
    )
    analyze_p.add_argument("--name", default="custom_kernel", help="Kernel name.")
    analyze_p.add_argument("--flops", type=float, required=True, help="Total FLOPs.")
    analyze_p.add_argument(
        "--bytes", dest="bytes_moved", type=float, required=True, help="Total bytes moved."
    )
    analyze_p.add_argument(
        "--time-ms",
        type=float,
        default=None,
        help="Optional measured execution time in milliseconds.",
    )

    gemm_p = subparsers.add_parser(
        "gemm",
        help="Analyze a dense GEMM kernel C[M,N] = A[M,K] @ B[K,N].",
    )
    gemm_p.add_argument("-m", type=int, required=True, help="M dimension.")
    gemm_p.add_argument("-n", type=int, required=True, help="N dimension.")
    gemm_p.add_argument("-k", type=int, required=True, help="K dimension.")
    gemm_p.add_argument("--dtype-bytes", type=int, default=2, help="Bytes per element.")
    gemm_p.add_argument("--time-ms", type=float, default=None, help="Measured time in ms.")

    curve_p = subparsers.add_parser(
        "curve",
        help="Emit the hardware roofline ceiling curve as JSON.",
    )
    curve_p.add_argument(
        "--intensities",
        type=float,
        nargs="+",
        default=None,
        help="Optional explicit arithmetic intensity sample points (FLOP/byte).",
    )

    subparsers.add_parser(
        "hierarchy",
        help="Evaluate the FlashAttention/GEMM/MoE operator suite against HBM/L2/SRAM tiers.",
    )

    svg_p = subparsers.add_parser(
        "svg",
        help="Render a multi-tier HBM/L2/SRAM roofline SVG plot for the operator suite.",
    )
    svg_p.add_argument("--width", type=int, default=860, help="SVG width in pixels.")
    svg_p.add_argument("--height", type=int, default=520, help="SVG height in pixels.")
    svg_p.add_argument("--title", default=None, help="Optional chart title.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.list_presets:
            payload: object = {
                key: spec.to_dict() for key, spec in sorted(HARDWARE_PRESETS.items())
            }
        elif args.bench:
            payload = run_benchmark(args.preset, iterations=args.bench_iterations)
        elif args.demo or args.command is None:
            payload = _run_demo(args.preset)
        elif args.command == "analyze":
            hw = _resolve_hardware(args)
            kernel = KernelSpec(
                name=args.name,
                flops=args.flops,
                bytes_moved=args.bytes_moved,
                measured_time_ms=args.time_ms,
            )
            payload = {
                "hardware": hw.to_dict(),
                "result": analyze_kernel(hw, kernel).to_dict(),
            }
        elif args.command == "gemm":
            hw = _resolve_hardware(args)
            kernel = gemm_kernel(
                args.m,
                args.n,
                args.k,
                dtype_bytes=args.dtype_bytes,
                measured_time_ms=args.time_ms,
            )
            payload = {
                "hardware": hw.to_dict(),
                "result": analyze_kernel(hw, kernel).to_dict(),
            }
        elif args.command == "curve":
            hw = _resolve_hardware(args)
            payload = {
                "hardware": hw.to_dict(),
                "curve": sweep_roofline_curve(hw, args.intensities),
            }
        elif args.command == "hierarchy":
            hierarchy = get_hierarchy_preset(args.preset)
            suite = build_operator_suite()
            results = [analyze_memory_hierarchy(hierarchy, op) for op in suite]
            payload = {
                "hierarchy": hierarchy.to_dict(),
                "results": [r.to_dict() for r in results],
            }
        elif args.command == "svg":
            hierarchy = get_hierarchy_preset(args.preset)
            suite = build_operator_suite()
            results = [analyze_memory_hierarchy(hierarchy, op) for op in suite]
            svg_markup = render_roofline_svg(
                hierarchy,
                results,
                width=args.width,
                height=args.height,
                title=args.title,
            )
            print(svg_markup)
            return 0
        else:
            parser.print_help(sys.stderr)
            return 2
    except (ValueError, KeyError, TypeError) as exc:
        print(json.dumps({"error": str(exc)}, indent=2), file=sys.stderr)
        return 2

    print(json.dumps(payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
