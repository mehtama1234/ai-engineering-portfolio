"""Command-line interface for fleet-telemetry-pack."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Sequence

from .core import (
    BundleIntegrityError,
    IncidentEvent,
    ShiftTelemetry,
    build_demo_dataset,
    compress_bundle,
    pack_bundle,
    unpack_bundle,
)
from .extensions import run_benchmark


def _load_input_json(path: Path) -> tuple[str, list[ShiftTelemetry], list[IncidentEvent]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    fleet_id = raw.get("fleet_id", "default-fleet")
    shifts = [ShiftTelemetry(**item) for item in raw.get("shifts", [])]
    incidents = [IncidentEvent(**item) for item in raw.get("incidents", [])]
    return fleet_id, shifts, incidents


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="fleet-telemetry-pack",
        description=(
            "Pack robot fleet shift telemetry and incident logs into a compact, "
            "integrity-checked bundle with intervention rates and MTBD metrics."
        ),
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run with the built-in sample warehouse robot fleet dataset.",
    )
    parser.add_argument(
        "--bench",
        action="store_true",
        help="Run a fast deterministic scale benchmark and print JSON receipts.",
    )
    parser.add_argument(
        "--input",
        type=Path,
        help="Path to input JSON file with keys: fleet_id, shifts, incidents.",
    )
    parser.add_argument(
        "--hotspot-threshold",
        type=float,
        default=0.4,
        help="Disengagements per autonomy hour threshold for hotspot flagging (default: 0.4).",
    )
    parser.add_argument(
        "--write-bundle",
        type=Path,
        help="Optional path to write the compressed binary bundle (.ftp.zlib).",
    )
    parser.add_argument(
        "--verify-bundle",
        type=Path,
        help="Verify and unpack an existing compressed binary bundle file.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.bench:
        receipt = run_benchmark()
        print(json.dumps(receipt, indent=2, sort_keys=True))
        return 0

    if args.verify_bundle is not None:
        try:
            bundle = unpack_bundle(args.verify_bundle.read_bytes())
        except (OSError, BundleIntegrityError) as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 1
        print(json.dumps(bundle.to_dict(), indent=2, sort_keys=True))
        return 0

    if args.demo:
        fleet_id, shifts, incidents = build_demo_dataset()
    elif args.input is not None:
        try:
            fleet_id, shifts, incidents = _load_input_json(args.input)
        except (OSError, json.JSONDecodeError, TypeError, ValueError) as exc:
            print(json.dumps({"error": str(exc)}), file=sys.stderr)
            return 1
    else:
        parser.error("Specify --demo, --bench, --input <file.json>, or --verify-bundle <file.zlib>.")

    try:
        bundle = pack_bundle(
            fleet_id,
            shifts,
            incidents,
            hotspot_rate_threshold=args.hotspot_threshold,
        )
    except ValueError as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 1

    compressed = compress_bundle(bundle)
    if args.write_bundle is not None:
        args.write_bundle.write_bytes(compressed)

    output = bundle.to_dict()
    output["compression_stats"] = {
        "raw_json_bytes": len(json.dumps(bundle.to_dict(), sort_keys=True, separators=(",", ":")).encode("utf-8")),
        "compressed_bytes": len(compressed),
    }
    print(json.dumps(output, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
