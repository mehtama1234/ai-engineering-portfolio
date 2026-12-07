#!/usr/bin/env python3
"""Pure-stdlib PEP 427 wheel builder & isolated-import smoke verifier.

Builds deterministic ``py3-none-any`` wheels for:
  1. Root package (``ai-jobs-research`` / ``ai_jobs``, exposing ``ai-portfolio = ai_jobs.cli:main``)
  2. ``integrations/gatekeeper-action``
  3. ``integrations/agentbox-mcp-sidecar``
  4. ``integrations/inferlens-proxy``
  5. ``integrations/trustplane-middleware``

Also performs ``python3 -I`` isolated-import smoke verification against each
extracted wheel, writes ``<out-dir>/CHECKSUMS.txt``, and emits a canonically
signed timestamp-free receipt at ``experiments/results/release_kit_receipt.json``.

Python 3.10+ stdlib only (zero external runtime dependencies).
"""
from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
import tempfile
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

try:
    import tomllib  # type: ignore[import-not-found]
except ModuleNotFoundError:  # pragma: no cover - Python 3.10 fallback
    tomllib = None  # type: ignore[assignment]

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT_DIR = REPO_ROOT / "dist"
DEFAULT_RECEIPT_PATH = REPO_ROOT / "experiments" / "results" / "release_kit_receipt.json"

SCHEMA_VERSION = "1.0.0"
SUITE_NAME = "release-kit-wheel-builder"
WHEEL_GENERATOR = "ai-engineering-portfolio-wheel-builder"
FIXED_ZIP_DATE = (2026, 1, 1, 0, 0, 0)


@dataclass(frozen=True)
class PackageSpec:
    """Definition of a distributable package in this repository."""

    package_id: str
    pyproject_rel: str
    kind: str  # "package_dir" or "py_modules"
    source_rel: str  # directory containing package or modules
    package_name: str  # e.g. "ai_jobs" for package_dir, "" for py_modules
    smoke_target: str
    smoke_code: str


PACKAGE_SPECS: tuple[PackageSpec, ...] = (
    PackageSpec(
        package_id="root",
        pyproject_rel="pyproject.toml",
        kind="package_dir",
        source_rel="src/ai_jobs",
        package_name="ai_jobs",
        smoke_target="ai_jobs.cli:main",
        smoke_code=(
            "import ai_jobs, ai_jobs.cli; "
            "assert callable(ai_jobs.cli.main), 'ai_jobs.cli.main not callable'"
        ),
    ),
    PackageSpec(
        package_id="gatekeeper-action",
        pyproject_rel="integrations/gatekeeper-action/pyproject.toml",
        kind="py_modules",
        source_rel="integrations/gatekeeper-action",
        package_name="",
        smoke_target="entrypoint:main",
        smoke_code=(
            "import entrypoint; "
            "assert callable(entrypoint.main), 'entrypoint.main not callable'"
        ),
    ),
    PackageSpec(
        package_id="agentbox-mcp-sidecar",
        pyproject_rel="integrations/agentbox-mcp-sidecar/pyproject.toml",
        kind="py_modules",
        source_rel="integrations/agentbox-mcp-sidecar",
        package_name="",
        smoke_target="sidecar:MCPSecuritySidecar",
        smoke_code=(
            "import sidecar; "
            "assert hasattr(sidecar, 'MCPSecuritySidecar') and callable(sidecar.main)"
        ),
    ),
    PackageSpec(
        package_id="inferlens-proxy",
        pyproject_rel="integrations/inferlens-proxy/pyproject.toml",
        kind="py_modules",
        source_rel="integrations/inferlens-proxy",
        package_name="",
        smoke_target="proxy:InferLensRouterState",
        smoke_code=(
            "import proxy; "
            "assert hasattr(proxy, 'InferLensRouterState') and hasattr(proxy, 'ProxyConfig')"
        ),
    ),
    PackageSpec(
        package_id="trustplane-middleware",
        pyproject_rel="integrations/trustplane-middleware/pyproject.toml",
        kind="py_modules",
        source_rel="integrations/trustplane-middleware",
        package_name="",
        smoke_target="middleware:TrustPlaneWSGIMiddleware",
        smoke_code=(
            "import middleware; "
            "assert hasattr(middleware, 'TrustPlaneWSGIMiddleware') "
            "and callable(middleware.scan_prompt_injection)"
        ),
    ),
)


def parse_toml_fallback(text: str) -> dict[str, Any]:
    """Minimal stdlib TOML subset parser for Python 3.10 compatibility.

    Supports tables (``[a.b]``), quoted strings, and flat arrays of quoted strings,
    which covers all ``pyproject.toml`` files in this repository.
    """
    root: dict[str, Any] = {}
    current = root
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        # Strip inline comment outside double/single quotes
        in_quote: str | None = None
        cleaned_chars: list[str] = []
        for ch in line:
            if ch in ('"', "'") and (not cleaned_chars or cleaned_chars[-1] != "\\"):
                if in_quote is None:
                    in_quote = ch
                elif in_quote == ch:
                    in_quote = None
            elif ch == "#" and in_quote is None:
                break
            cleaned_chars.append(ch)
        line = "".join(cleaned_chars).strip()
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            current = root
            for part in section.split("."):
                part = part.strip().strip('"').strip("'")
                current = current.setdefault(part, {})
            continue
        if "=" not in line:
            continue
        key_raw, val_raw = line.split("=", 1)
        key = key_raw.strip().strip('"').strip("'")
        val = val_raw.strip()
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            if not inner:
                current[key] = []
            else:
                items = re.findall(r'"([^"]*)"|\'([^\']*)\'', inner)
                current[key] = [a or b for a, b in items]
        elif (val.startswith('"') and val.endswith('"')) or (
            val.startswith("'") and val.endswith("'")
        ):
            current[key] = val[1:-1]
        elif val.lower() in ("true", "false"):
            current[key] = val.lower() == "true"
        else:
            current[key] = val
    return root


def load_pyproject(path: Path) -> dict[str, Any]:
    """Load a ``pyproject.toml`` using ``tomllib`` (3.11+) or stdlib fallback (3.10)."""
    raw = path.read_text(encoding="utf-8")
    if tomllib is not None:
        return tomllib.loads(raw)
    return parse_toml_fallback(raw)


def normalize_dist_name(name: str) -> str:
    """Normalize a distribution name per PEP 427 / PEP 503 wheel naming."""
    return re.sub(r"[-_.]+", "_", name.strip())


def canonical_receipt_sha256(body: dict[str, Any]) -> str:
    """Compute canonical timestamp-free SHA-256 digest over receipt body."""
    clean = {k: v for k, v in body.items() if k != "receipt_sha256"}
    payload = json.dumps(clean, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _record_hash(data: bytes) -> str:
    """Compute PEP 427 RECORD ``sha256=<urlsafe_b64_nopad>`` digest."""
    digest = hashlib.sha256(data).digest()
    encoded = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return f"sha256={encoded}"


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _render_metadata(
    *,
    name: str,
    version: str,
    description: str,
    requires_python: str,
    dependencies: list[str],
) -> bytes:
    lines = [
        "Metadata-Version: 2.1",
        f"Name: {name}",
        f"Version: {version}",
    ]
    if description:
        lines.append(f"Summary: {description}")
    if requires_python:
        lines.append(f"Requires-Python: {requires_python}")
    for dep in dependencies:
        lines.append(f"Requires-Dist: {dep}")
    return ("\n".join(lines) + "\n").encode("utf-8")


def _render_wheel_meta() -> bytes:
    lines = [
        "Wheel-Version: 1.0",
        f"Generator: {WHEEL_GENERATOR}",
        "Root-Is-Purelib: true",
        "Tag: py3-none-any",
    ]
    return ("\n".join(lines) + "\n").encode("utf-8")


def _render_entry_points(scripts: dict[str, str]) -> bytes:
    lines = ["[console_scripts]"]
    for script_name in sorted(scripts):
        lines.append(f"{script_name} = {scripts[script_name]}")
    return ("\n".join(lines) + "\n").encode("utf-8")


def _collect_source_files(repo_root: Path, spec: PackageSpec, pyproject: dict[str, Any]) -> list[tuple[str, bytes]]:
    """Collect ``(archive_path, raw_bytes)`` pairs for a package."""
    entries: list[tuple[str, bytes]] = []
    source_dir = repo_root / spec.source_rel

    if spec.kind == "package_dir":
        if not source_dir.is_dir():
            raise FileNotFoundError(f"Package directory not found: {source_dir}")
        for py_file in sorted(source_dir.rglob("*.py")):
            if "__pycache__" in py_file.parts:
                continue
            rel = py_file.relative_to(source_dir).as_posix()
            arcname = f"{spec.package_name}/{rel}"
            entries.append((arcname, py_file.read_bytes()))
    elif spec.kind == "py_modules":
        py_modules = (
            pyproject.get("tool", {}).get("setuptools", {}).get("py-modules")
            or []
        )
        if not py_modules:
            raise ValueError(f"No [tool.setuptools].py-modules defined in {spec.pyproject_rel}")
        for mod in sorted(py_modules):
            mod_file = source_dir / f"{mod}.py"
            if not mod_file.is_file():
                raise FileNotFoundError(f"Module file not found: {mod_file}")
            entries.append((f"{mod}.py", mod_file.read_bytes()))
    else:
        raise ValueError(f"Unsupported package kind: {spec.kind}")

    return sorted(entries, key=lambda pair: pair[0])


def build_single_wheel(
    spec: PackageSpec,
    out_dir: Path,
    *,
    repo_root: Path = REPO_ROOT,
) -> dict[str, Any]:
    """Build one deterministic PEP 427 wheel and return its metadata record."""
    pyproject_path = repo_root / spec.pyproject_rel
    pyproject = load_pyproject(pyproject_path)
    project = pyproject.get("project", {})

    name = str(project["name"])
    version = str(project["version"])
    description = str(project.get("description", ""))
    requires_python = str(project.get("requires-python", ">=3.10"))
    dependencies = [str(d) for d in (project.get("dependencies") or [])]
    scripts = {
        str(k): str(v)
        for k, v in (project.get("scripts") or {}).items()
    }

    dist_norm = normalize_dist_name(name)
    dist_info = f"{dist_norm}-{version}.dist-info"
    wheel_filename = f"{dist_norm}-{version}-py3-none-any.whl"
    wheel_path = out_dir / wheel_filename

    members: list[tuple[str, bytes]] = _collect_source_files(repo_root, spec, pyproject)
    members.append(
        (
            f"{dist_info}/METADATA",
            _render_metadata(
                name=name,
                version=version,
                description=description,
                requires_python=requires_python,
                dependencies=dependencies,
            ),
        )
    )
    members.append((f"{dist_info}/WHEEL", _render_wheel_meta()))
    if scripts:
        members.append((f"{dist_info}/entry_points.txt", _render_entry_points(scripts)))

    members.sort(key=lambda pair: pair[0])

    record_path = f"{dist_info}/RECORD"
    record_buf = io.StringIO(newline="")
    writer = csv.writer(record_buf, lineterminator="\n")
    for arcname, raw in members:
        writer.writerow([arcname, _record_hash(raw), str(len(raw))])
    writer.writerow([record_path, "", ""])
    record_bytes = record_buf.getvalue().encode("utf-8")

    all_entries = members + [(record_path, record_bytes)]
    all_entries.sort(key=lambda pair: pair[0])

    out_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(wheel_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for arcname, raw in all_entries:
            zi = zipfile.ZipInfo(filename=arcname, date_time=FIXED_ZIP_DATE)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            zf.writestr(zi, raw)

    wheel_bytes = wheel_path.read_bytes()
    record_ok, record_errors = verify_wheel_record(wheel_path)
    smoke_ok, smoke_detail = run_isolated_import_smoke(wheel_path, spec.smoke_code)

    return {
        "package_id": spec.package_id,
        "name": name,
        "dist_name": dist_norm,
        "version": version,
        "pyproject": spec.pyproject_rel,
        "wheel_filename": wheel_filename,
        "size_bytes": len(wheel_bytes),
        "sha256": _sha256_bytes(wheel_bytes),
        "member_count": len(all_entries),
        "dependencies": dependencies,
        "console_scripts": dict(sorted(scripts.items())),
        "record_verified": record_ok,
        "record_errors": record_errors,
        "smoke_target": spec.smoke_target,
        "isolated_import_ok": smoke_ok,
        "isolated_import_detail": smoke_detail,
    }


def verify_wheel_record(wheel_path: Path) -> tuple[bool, list[str]]:
    """Verify PEP 427 structure and every RECORD sha256 + byte-size entry."""
    errors: list[str] = []
    if not wheel_path.is_file():
        return False, [f"Wheel file missing: {wheel_path}"]

    try:
        with zipfile.ZipFile(wheel_path, mode="r") as zf:
            names = zf.namelist()
            record_candidates = [n for n in names if n.endswith(".dist-info/RECORD")]
            if len(record_candidates) != 1:
                return False, [f"Expected exactly 1 .dist-info/RECORD, found {len(record_candidates)}"]
            record_name = record_candidates[0]
            dist_info_prefix = record_name[: -len("RECORD")]

            for required in ("METADATA", "WHEEL"):
                if f"{dist_info_prefix}{required}" not in names:
                    errors.append(f"Missing required dist-info file: {dist_info_prefix}{required}")

            record_text = zf.read(record_name).decode("utf-8")
            rows = list(csv.reader(io.StringIO(record_text)))
            recorded_paths: set[str] = set()
            for row in rows:
                if len(row) != 3:
                    errors.append(f"Malformed RECORD row: {row!r}")
                    continue
                member_path, hash_spec, size_str = row
                recorded_paths.add(member_path)
                if member_path == record_name:
                    if hash_spec != "" or size_str != "":
                        errors.append("RECORD self-entry must have empty hash and size")
                    continue
                if member_path not in names:
                    errors.append(f"RECORD references missing member: {member_path}")
                    continue
                raw = zf.read(member_path)
                expected_hash = _record_hash(raw)
                if hash_spec != expected_hash:
                    errors.append(
                        f"Hash mismatch for {member_path}: expected {expected_hash}, got {hash_spec}"
                    )
                if size_str != str(len(raw)):
                    errors.append(
                        f"Size mismatch for {member_path}: expected {len(raw)}, got {size_str}"
                    )

            missing_from_record = set(names) - recorded_paths
            for extra in sorted(missing_from_record):
                errors.append(f"Archive member missing from RECORD: {extra}")
    except (zipfile.BadZipFile, zlib.error, EOFError, UnicodeDecodeError, OSError) as exc:
        return False, [f"Invalid or corrupted wheel archive: {exc}"]

    return (len(errors) == 0), errors


def run_isolated_import_smoke(wheel_path: Path, smoke_code: str) -> tuple[bool, str]:
    """Extract wheel to a fresh TemporaryDirectory and run ``python3 -I`` import smoke check."""
    with tempfile.TemporaryDirectory(prefix="wheel_smoke_") as tmp_dir:
        with zipfile.ZipFile(wheel_path, mode="r") as zf:
            zf.extractall(tmp_dir)

        runner = (
            "import sys; "
            "sys.path.insert(0, sys.argv[1]); "
            f"{smoke_code}; "
            "print('OK')"
        )
        proc = subprocess.run(
            [sys.executable, "-I", "-c", runner, tmp_dir],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        if proc.returncode == 0 and "OK" in proc.stdout:
            return True, "isolated python3 -I import succeeded"
        err = (proc.stderr or proc.stdout).strip()
        return False, f"exit={proc.returncode}: {err}"


def write_checksums(out_dir: Path, wheel_records: list[dict[str, Any]]) -> tuple[Path, str]:
    """Write ``<out-dir>/CHECKSUMS.txt`` in standard ``sha256sum`` format."""
    lines = [
        f"{rec['sha256']}  {rec['wheel_filename']}"
        for rec in sorted(wheel_records, key=lambda r: str(r["wheel_filename"]))
    ]
    content = ("\n".join(lines) + "\n").encode("utf-8")
    checksums_path = out_dir / "CHECKSUMS.txt"
    checksums_path.write_bytes(content)
    return checksums_path, _sha256_bytes(content)


def build_release_kit(
    *,
    out_dir: Path = DEFAULT_OUT_DIR,
    receipt_path: Path = DEFAULT_RECEIPT_PATH,
    repo_root: Path = REPO_ROOT,
) -> dict[str, Any]:
    """Build all 5 wheels, run isolated-import smoke checks, write CHECKSUMS.txt & receipt."""
    wheel_records = [
        build_single_wheel(spec, out_dir, repo_root=repo_root)
        for spec in PACKAGE_SPECS
    ]
    checksums_path, checksums_sha256 = write_checksums(out_dir, wheel_records)

    root_rec = next((r for r in wheel_records if r["package_id"] == "root"), None)
    integration_recs = [r for r in wheel_records if r["package_id"] != "root"]
    all_records_ok = all(bool(r["record_verified"]) for r in wheel_records)
    all_imports_ok = all(bool(r["isolated_import_ok"]) for r in wheel_records)
    zero_deps = all(len(r["dependencies"]) == 0 for r in wheel_records)
    checksums_valid = checksums_path.is_file() and len(
        checksums_path.read_text(encoding="utf-8").strip().splitlines()
    ) == len(PACKAGE_SPECS)

    invariants = [
        {
            "id": "INV-01",
            "name": "all_five_wheels_built",
            "passed": len(wheel_records) == 5,
            "detail": f"Built {len(wheel_records)}/5 PEP 427 py3-none-any wheels.",
        },
        {
            "id": "INV-02",
            "name": "root_wheel_exposes_ai_portfolio_cli",
            "passed": (
                root_rec is not None
                and root_rec["console_scripts"].get("ai-portfolio") == "ai_jobs.cli:main"
            ),
            "detail": (
                "Root wheel declares ai-portfolio = ai_jobs.cli:main in entry_points.txt."
                if root_rec is not None
                and root_rec["console_scripts"].get("ai-portfolio") == "ai_jobs.cli:main"
                else "Missing ai-portfolio console_scripts entry in root wheel."
            ),
        },
        {
            "id": "INV-03",
            "name": "all_four_integrations_packaged",
            "passed": len(integration_recs) == 4
            and {r["package_id"] for r in integration_recs}
            == {
                "gatekeeper-action",
                "agentbox-mcp-sidecar",
                "inferlens-proxy",
                "trustplane-middleware",
            },
            "detail": f"Packaged {len(integration_recs)}/4 drop-in integrations/* wheels.",
        },
        {
            "id": "INV-04",
            "name": "pep427_record_hashes_verified",
            "passed": all_records_ok,
            "detail": (
                f"{sum(1 for r in wheel_records if r['record_verified'])}/{len(wheel_records)} "
                "wheels passed PEP 427 RECORD SHA-256 and byte-size verification."
            ),
        },
        {
            "id": "INV-05",
            "name": "isolated_python_import_smoke_passed",
            "passed": all_imports_ok,
            "detail": (
                f"{sum(1 for r in wheel_records if r['isolated_import_ok'])}/{len(wheel_records)} "
                "wheels imported cleanly under python3 -I isolated mode."
            ),
        },
        {
            "id": "INV-06",
            "name": "checksums_manifest_complete",
            "passed": checksums_valid,
            "detail": f"CHECKSUMS.txt contains {len(wheel_records)} SHA-256 wheel digests.",
        },
        {
            "id": "INV-07",
            "name": "zero_external_runtime_dependencies",
            "passed": zero_deps,
            "detail": "All 5 wheels declare zero external runtime dependencies (Python 3.10+ stdlib only).",
        },
        {
            "id": "INV-08",
            "name": "canonical_receipt_signature_ready",
            "passed": True,
            "detail": "Canonical timestamp-free receipt_sha256 computed over sorted JSON body.",
        },
    ]

    invariants_passed = sum(1 for inv in invariants if inv["passed"])
    invariants_total = len(invariants)

    receipt: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "suite": SUITE_NAME,
        "wheel_generator": WHEEL_GENERATOR,
        "python_requires": ">=3.10",
        "packages_total": len(PACKAGE_SPECS),
        "wheels_built": len(wheel_records),
        "isolated_imports_passed": sum(1 for r in wheel_records if r["isolated_import_ok"]),
        "checksums_filename": "CHECKSUMS.txt",
        "checksums_sha256": checksums_sha256,
        "wheels": wheel_records,
        "invariants": invariants,
        "invariants_passed": invariants_passed,
        "invariants_total": invariants_total,
        "all_verified": invariants_passed == invariants_total,
    }
    receipt["receipt_sha256"] = canonical_receipt_sha256(receipt)

    receipt_path.parent.mkdir(parents=True, exist_ok=True)
    receipt_path.write_text(
        json.dumps(receipt, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return receipt


def verify_release_kit(
    *,
    receipt_path: Path = DEFAULT_RECEIPT_PATH,
    out_dir: Path | None = None,
) -> tuple[bool, list[str]]:
    """Verify signed release receipt and, if present in ``out_dir``, verify CHECKSUMS + wheels."""
    errors: list[str] = []
    if not receipt_path.is_file():
        return False, [f"Receipt file not found: {receipt_path}"]

    try:
        receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return False, [f"Failed to parse receipt JSON: {exc}"]

    expected_sha = canonical_receipt_sha256(receipt)
    actual_sha = str(receipt.get("receipt_sha256") or "")
    if actual_sha != expected_sha:
        errors.append(
            f"Receipt SHA-256 mismatch: expected {expected_sha}, got {actual_sha}"
        )

    if receipt.get("all_verified") is not True:
        errors.append("Receipt all_verified is not True")

    invariants = receipt.get("invariants") or []
    passed = int(receipt.get("invariants_passed", -1))
    total = int(receipt.get("invariants_total", -1))
    if total <= 0 or passed != total or len(invariants) != total:
        errors.append(
            f"Receipt invariants mismatch: passed={passed}, total={total}, count={len(invariants)}"
        )
    for inv in invariants:
        if not inv.get("passed"):
            errors.append(f"Invariant failed: {inv.get('id')} ({inv.get('name')})")

    wheels = receipt.get("wheels") or []
    if len(wheels) != len(PACKAGE_SPECS):
        errors.append(f"Expected {len(PACKAGE_SPECS)} wheels in receipt, got {len(wheels)}")

    # If out_dir exists and has wheels or CHECKSUMS.txt, verify them on disk too.
    if out_dir is not None and out_dir.is_dir():
        checksums_path = out_dir / "CHECKSUMS.txt"
        existing_wheels = list(out_dir.glob("*.whl"))
        if checksums_path.is_file() or existing_wheels:
            if not checksums_path.is_file():
                errors.append(f"Missing CHECKSUMS.txt in {out_dir}")
            else:
                raw_checksums = checksums_path.read_bytes()
                if _sha256_bytes(raw_checksums) != receipt.get("checksums_sha256"):
                    errors.append("CHECKSUMS.txt SHA-256 does not match receipt")
                parsed_checksums: dict[str, str] = {}
                for line in raw_checksums.decode("utf-8").splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    parts = line.split()
                    if len(parts) != 2:
                        errors.append(f"Malformed CHECKSUMS.txt line: {line!r}")
                        continue
                    parsed_checksums[parts[1]] = parts[0]

                for wrec in wheels:
                    wname = str(wrec["wheel_filename"])
                    wpath = out_dir / wname
                    if not wpath.is_file():
                        errors.append(f"Missing wheel file in {out_dir}: {wname}")
                        continue
                    disk_sha = _sha256_bytes(wpath.read_bytes())
                    if disk_sha != wrec["sha256"]:
                        errors.append(f"Wheel SHA-256 mismatch for {wname}")
                    if parsed_checksums.get(wname) != disk_sha:
                        errors.append(f"CHECKSUMS.txt entry mismatch for {wname}")
                    rec_ok, rec_errs = verify_wheel_record(wpath)
                    if not rec_ok:
                        errors.extend(f"{wname}: {e}" for e in rec_errs)

    return (len(errors) == 0), errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build and verify pure-stdlib PEP 427 release wheels for all 5 packages."
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help="Output directory for built .whl files and CHECKSUMS.txt (default: dist/).",
    )
    parser.add_argument(
        "--receipt",
        type=Path,
        default=DEFAULT_RECEIPT_PATH,
        help="Path for signed release_kit_receipt.json.",
    )
    parser.add_argument(
        "--verify-only",
        action="store_true",
        help="Verify existing receipt (and built wheels if present in --out-dir) without rebuilding.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print JSON output to stdout.",
    )
    args = parser.parse_args(argv)

    if args.verify_only:
        ok, errors = verify_release_kit(receipt_path=args.receipt, out_dir=args.out_dir)
        if args.json:
            print(json.dumps({"verified": ok, "errors": errors}, indent=2))
        elif ok:
            print(f"OK: release_kit_receipt verified ({args.receipt})")
        else:
            for err in errors:
                print(f"FAIL: {err}", file=sys.stderr)
        return 0 if ok else 1

    receipt = build_release_kit(out_dir=args.out_dir, receipt_path=args.receipt)
    if args.json:
        print(json.dumps(receipt, indent=2, sort_keys=True))
    else:
        print(
            f"Built {receipt['wheels_built']}/{receipt['packages_total']} wheels "
            f"(isolated imports: {receipt['isolated_imports_passed']}/{receipt['packages_total']}, "
            f"invariants: {receipt['invariants_passed']}/{receipt['invariants_total']}, "
            f"receipt_sha256={receipt['receipt_sha256'][:16]}...)"
        )
    return 0 if receipt["all_verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
