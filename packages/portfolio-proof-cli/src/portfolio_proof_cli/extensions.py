"""Signed proof-bundle manifests, independent signature verification, HTML recruiter dossier export, and benchmarks."""

from __future__ import annotations

import hashlib
import hmac
import html
import json
import re
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Mapping
from urllib.parse import urlparse

from .core import (
    ArchitectureSummary,
    BenchmarkMetric,
    PortfolioClaim,
    PortfolioPacket,
    TestReceipt,
    _canonical_json,
    _sha256_hex,
    build_portfolio_packet,
    compute_merkle_root,
    verify_portfolio_packet,
)

_HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
_SUPPORTED_SIGNATURE_ALGO = "HMAC-SHA256"


def _normalize_signing_key(signing_key: str | bytes) -> bytes:
    if isinstance(signing_key, bytes):
        key_bytes = signing_key
    elif isinstance(signing_key, str):
        key_bytes = signing_key.encode("utf-8")
    else:
        raise TypeError("signing_key must be str or bytes")
    if not key_bytes:
        raise ValueError("signing_key must be non-empty")
    return key_bytes


def _validate_artifact_path(path: str) -> str:
    if not isinstance(path, str) or not path.strip():
        raise ValueError("artifact path must be a non-empty string")
    normalized = path.replace("\\", "/")
    if normalized.startswith("/") or normalized.startswith("../") or "/../" in normalized or normalized == "..":
        raise ValueError(f"unsafe artifact path: {path!r}")
    if "\x00" in normalized:
        raise ValueError("artifact path must not contain null bytes")
    return normalized


def _infer_media_type(path: str) -> str:
    lower = path.lower()
    if lower.endswith(".json"):
        return "application/json"
    if lower.endswith(".html") or lower.endswith(".htm"):
        return "text/html; charset=utf-8"
    if lower.endswith(".md"):
        return "text/markdown; charset=utf-8"
    if lower.endswith(".txt") or lower.endswith(".log"):
        return "text/plain; charset=utf-8"
    return "application/octet-stream"


def _to_bytes(content: bytes | str) -> bytes:
    if isinstance(content, bytes):
        return content
    if isinstance(content, str):
        return content.encode("utf-8")
    raise TypeError("artifact content must be bytes or str")


def _safe_http_url(url: str) -> str | None:
    stripped = url.strip()
    if not stripped:
        return None
    parsed = urlparse(stripped)
    if parsed.scheme.lower() in {"http", "https"} and parsed.netloc:
        return stripped
    return None


@dataclass(frozen=True)
class BundleArtifact:
    """Integrity record for a single artifact inside a signed proof bundle."""

    path: str
    sha256: str
    size_bytes: int
    media_type: str = "application/octet-stream"

    def __post_init__(self) -> None:
        _validate_artifact_path(self.path)
        if not isinstance(self.sha256, str) or not _HEX64_RE.match(self.sha256):
            raise ValueError("artifact sha256 must be a lowercase 64-character hex digest")
        if not isinstance(self.size_bytes, int) or isinstance(self.size_bytes, bool) or self.size_bytes < 0:
            raise ValueError("artifact size_bytes must be a non-negative integer")
        if not isinstance(self.media_type, str) or not self.media_type.strip():
            raise ValueError("artifact media_type must be a non-empty string")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def canonical_digest(self) -> str:
        return _sha256_hex(_canonical_json({"type": "bundle_artifact", **asdict(self)}))


@dataclass(frozen=True)
class ProofBundleManifest:
    """SHA-256 signed manifest binding a PortfolioPacket and its exported artifacts."""

    manifest_version: str
    bundle_id: str
    packet_digest: str
    packet_merkle_root: str
    artifact_merkle_root: str
    generated_at_utc: str
    signer_id: str
    signature_algorithm: str
    artifacts: list[BundleArtifact]
    payload_sha256: str
    signature: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "manifest_version": self.manifest_version,
            "bundle_id": self.bundle_id,
            "packet_digest": self.packet_digest,
            "packet_merkle_root": self.packet_merkle_root,
            "artifact_merkle_root": self.artifact_merkle_root,
            "generated_at_utc": self.generated_at_utc,
            "signer_id": self.signer_id,
            "signature_algorithm": self.signature_algorithm,
            "artifacts": [a.to_dict() for a in self.artifacts],
            "payload_sha256": self.payload_sha256,
            "signature": self.signature,
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, sort_keys=True)


@dataclass(frozen=True)
class ManifestVerificationResult:
    """Outcome of independently verifying a signed proof-bundle manifest."""

    valid: bool
    payload_hash_valid: bool
    signature_valid: bool
    merkle_valid: bool
    artifacts_valid: bool
    checked_artifacts: int
    issues: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _unsigned_manifest_body(
    *,
    manifest_version: str,
    bundle_id: str,
    packet_digest: str,
    packet_merkle_root: str,
    artifact_merkle_root: str,
    generated_at_utc: str,
    signer_id: str,
    signature_algorithm: str,
    artifacts: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "manifest_version": manifest_version,
        "bundle_id": bundle_id,
        "packet_digest": packet_digest,
        "packet_merkle_root": packet_merkle_root,
        "artifact_merkle_root": artifact_merkle_root,
        "generated_at_utc": generated_at_utc,
        "signer_id": signer_id,
        "signature_algorithm": signature_algorithm,
        "artifacts": artifacts,
    }


def _sign_payload_sha256(payload_sha256: str, signing_key: bytes) -> str:
    return hmac.new(signing_key, payload_sha256.encode("utf-8"), hashlib.sha256).hexdigest()


def generate_proof_bundle_manifest(
    packet: PortfolioPacket,
    *,
    signing_key: str | bytes,
    artifacts: Mapping[str, bytes | str] | None = None,
    signer_id: str = "portfolio-proof-cli",
    bundle_id: str | None = None,
    generated_at_utc: str | None = None,
    include_packet_artifact: bool = True,
    include_html_dossier: bool = False,
    manifest_version: str = "1.0",
) -> ProofBundleManifest:
    """Generate a deterministic, HMAC-SHA256 signed proof-bundle manifest."""
    key_bytes = _normalize_signing_key(signing_key)
    if not signer_id or not signer_id.strip():
        raise ValueError("signer_id must be a non-empty string")
    if not manifest_version or not manifest_version.strip():
        raise ValueError("manifest_version must be a non-empty string")

    raw_artifacts: dict[str, bytes] = {}
    if include_packet_artifact:
        raw_artifacts["packet.json"] = (packet.to_json() + "\n").encode("utf-8")
    if include_html_dossier:
        raw_artifacts["dossier.html"] = export_recruiter_dossier_html(packet).encode("utf-8")

    if artifacts:
        for raw_path, content in artifacts.items():
            norm_path = _validate_artifact_path(raw_path)
            if norm_path in raw_artifacts:
                raise ValueError(f"duplicate artifact path: {norm_path!r}")
            raw_artifacts[norm_path] = _to_bytes(content)

    bundle_artifacts: list[BundleArtifact] = []
    for path in sorted(raw_artifacts.keys()):
        blob = raw_artifacts[path]
        digest = hashlib.sha256(blob).hexdigest()
        bundle_artifacts.append(
            BundleArtifact(
                path=path,
                sha256=digest,
                size_bytes=len(blob),
                media_type=_infer_media_type(path),
            )
        )

    leaf_digests = [packet.packet_digest, packet.merkle_root]
    leaf_digests.extend(a.canonical_digest() for a in bundle_artifacts)
    artifact_merkle_root = compute_merkle_root(leaf_digests)

    timestamp = generated_at_utc or packet.generated_at_utc or datetime.now(timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )
    resolved_bundle_id = bundle_id or f"bundle-{packet.packet_digest[:12]}"

    unsigned_body = _unsigned_manifest_body(
        manifest_version=manifest_version,
        bundle_id=resolved_bundle_id,
        packet_digest=packet.packet_digest,
        packet_merkle_root=packet.merkle_root,
        artifact_merkle_root=artifact_merkle_root,
        generated_at_utc=timestamp,
        signer_id=signer_id.strip(),
        signature_algorithm=_SUPPORTED_SIGNATURE_ALGO,
        artifacts=[a.to_dict() for a in bundle_artifacts],
    )
    payload_sha256 = _sha256_hex(_canonical_json(unsigned_body))
    signature = _sign_payload_sha256(payload_sha256, key_bytes)

    return ProofBundleManifest(
        manifest_version=manifest_version,
        bundle_id=resolved_bundle_id,
        packet_digest=packet.packet_digest,
        packet_merkle_root=packet.merkle_root,
        artifact_merkle_root=artifact_merkle_root,
        generated_at_utc=timestamp,
        signer_id=signer_id.strip(),
        signature_algorithm=_SUPPORTED_SIGNATURE_ALGO,
        artifacts=bundle_artifacts,
        payload_sha256=payload_sha256,
        signature=signature,
    )


def verify_proof_bundle_manifest(
    manifest_data: dict[str, Any] | ProofBundleManifest,
    *,
    signing_key: str | bytes,
    artifacts: Mapping[str, bytes | str] | None = None,
    expected_packet_digest: str | None = None,
) -> ManifestVerificationResult:
    """Independently verify manifest integrity, Merkle root, HMAC-SHA256 signature, and optional artifact bytes."""
    try:
        key_bytes = _normalize_signing_key(signing_key)
    except (TypeError, ValueError) as exc:
        return ManifestVerificationResult(
            valid=False,
            payload_hash_valid=False,
            signature_valid=False,
            merkle_valid=False,
            artifacts_valid=False,
            checked_artifacts=0,
            issues=[str(exc)],
        )

    data = manifest_data.to_dict() if isinstance(manifest_data, ProofBundleManifest) else manifest_data
    if not isinstance(data, dict):
        return ManifestVerificationResult(
            valid=False,
            payload_hash_valid=False,
            signature_valid=False,
            merkle_valid=False,
            artifacts_valid=False,
            checked_artifacts=0,
            issues=["Manifest payload must be a JSON object."],
        )

    required_fields = {
        "manifest_version",
        "bundle_id",
        "packet_digest",
        "packet_merkle_root",
        "artifact_merkle_root",
        "generated_at_utc",
        "signer_id",
        "signature_algorithm",
        "artifacts",
        "payload_sha256",
        "signature",
    }
    missing = sorted(required_fields - set(data.keys()))
    if missing:
        return ManifestVerificationResult(
            valid=False,
            payload_hash_valid=False,
            signature_valid=False,
            merkle_valid=False,
            artifacts_valid=False,
            checked_artifacts=0,
            issues=[f"Missing required manifest fields: {', '.join(missing)}"],
        )

    issues: list[str] = []
    if data["signature_algorithm"] != _SUPPORTED_SIGNATURE_ALGO:
        issues.append(
            f"Unsupported signature_algorithm: {data['signature_algorithm']!r} "
            f"(expected {_SUPPORTED_SIGNATURE_ALGO!r})."
        )

    if not isinstance(data["artifacts"], list):
        return ManifestVerificationResult(
            valid=False,
            payload_hash_valid=False,
            signature_valid=False,
            merkle_valid=False,
            artifacts_valid=False,
            checked_artifacts=0,
            issues=["Manifest artifacts field must be a list."],
        )

    parsed_artifacts: list[BundleArtifact] = []
    seen_paths: set[str] = set()
    try:
        for item in data["artifacts"]:
            if not isinstance(item, dict):
                raise TypeError("each artifact entry must be an object")
            artifact = BundleArtifact(
                path=item["path"],
                sha256=item["sha256"],
                size_bytes=item["size_bytes"],
                media_type=item.get("media_type", "application/octet-stream"),
            )
            if artifact.path in seen_paths:
                raise ValueError(f"duplicate artifact path in manifest: {artifact.path!r}")
            seen_paths.add(artifact.path)
            parsed_artifacts.append(artifact)
    except (KeyError, TypeError, ValueError) as exc:
        return ManifestVerificationResult(
            valid=False,
            payload_hash_valid=False,
            signature_valid=False,
            merkle_valid=False,
            artifacts_valid=False,
            checked_artifacts=0,
            issues=[f"Invalid artifact entry: {exc}"],
        )

    if expected_packet_digest is not None:
        if not isinstance(data["packet_digest"], str) or not hmac.compare_digest(
            data["packet_digest"], expected_packet_digest
        ):
            issues.append("Manifest packet_digest does not match expected_packet_digest.")

    leaf_digests = [str(data["packet_digest"]), str(data["packet_merkle_root"])]
    leaf_digests.extend(a.canonical_digest() for a in parsed_artifacts)
    expected_merkle = compute_merkle_root(leaf_digests)
    merkle_valid = isinstance(data["artifact_merkle_root"], str) and hmac.compare_digest(
        data["artifact_merkle_root"], expected_merkle
    )
    if not merkle_valid:
        issues.append("Artifact Merkle root mismatch: manifest artifact list was altered.")

    unsigned_body = _unsigned_manifest_body(
        manifest_version=data["manifest_version"],
        bundle_id=data["bundle_id"],
        packet_digest=data["packet_digest"],
        packet_merkle_root=data["packet_merkle_root"],
        artifact_merkle_root=data["artifact_merkle_root"],
        generated_at_utc=data["generated_at_utc"],
        signer_id=data["signer_id"],
        signature_algorithm=data["signature_algorithm"],
        artifacts=[a.to_dict() for a in parsed_artifacts],
    )
    expected_payload_sha256 = _sha256_hex(_canonical_json(unsigned_body))
    payload_hash_valid = isinstance(data["payload_sha256"], str) and hmac.compare_digest(
        data["payload_sha256"], expected_payload_sha256
    )
    if not payload_hash_valid:
        issues.append("Payload SHA-256 mismatch: manifest metadata was modified after signing.")

    expected_signature = _sign_payload_sha256(expected_payload_sha256, key_bytes)
    signature_valid = (
        data["signature_algorithm"] == _SUPPORTED_SIGNATURE_ALGO
        and isinstance(data["signature"], str)
        and hmac.compare_digest(data["signature"], expected_signature)
    )
    if not signature_valid:
        issues.append("HMAC-SHA256 signature verification failed.")

    artifacts_valid = True
    checked_artifacts = 0
    if artifacts is not None:
        normalized_supplied: dict[str, bytes] = {}
        for raw_path, content in artifacts.items():
            norm_path = _validate_artifact_path(raw_path)
            normalized_supplied[norm_path] = _to_bytes(content)

        manifest_paths = {a.path for a in parsed_artifacts}
        extra_paths = sorted(set(normalized_supplied.keys()) - manifest_paths)
        if extra_paths:
            artifacts_valid = False
            issues.append(f"Unexpected unmanifested artifact(s): {', '.join(extra_paths)}.")

        for artifact in parsed_artifacts:
            if artifact.path not in normalized_supplied:
                artifacts_valid = False
                issues.append(f"Missing artifact bytes for manifest entry: {artifact.path!r}.")
                continue
            blob = normalized_supplied[artifact.path]
            checked_artifacts += 1
            actual_size = len(blob)
            actual_sha256 = hashlib.sha256(blob).hexdigest()
            if actual_size != artifact.size_bytes:
                artifacts_valid = False
                issues.append(
                    f"Artifact size mismatch for {artifact.path!r}: "
                    f"expected {artifact.size_bytes}, got {actual_size}."
                )
            if not hmac.compare_digest(actual_sha256, artifact.sha256):
                artifacts_valid = False
                issues.append(f"Artifact SHA-256 mismatch for {artifact.path!r}.")

    valid = (
        payload_hash_valid
        and signature_valid
        and merkle_valid
        and artifacts_valid
        and len(issues) == 0
    )
    return ManifestVerificationResult(
        valid=valid,
        payload_hash_valid=payload_hash_valid,
        signature_valid=signature_valid,
        merkle_valid=merkle_valid,
        artifacts_valid=artifacts_valid,
        checked_artifacts=checked_artifacts,
        issues=issues,
    )


def export_recruiter_dossier_html(
    packet: PortfolioPacket,
    *,
    manifest: ProofBundleManifest | None = None,
    title: str | None = None,
) -> str:
    """Export a self-contained static HTML5 recruiter dossier for a PortfolioPacket."""
    esc = lambda s: html.escape(str(s), quote=True)
    doc_title = title or f"{packet.candidate_name} — {packet.architecture.project_name} Proof Dossier"

    tier = packet.scorecard.readiness_tier
    tier_color = {
        "hiring_ready": "#0f766e",
        "needs_evidence": "#b45309",
        "incomplete": "#b91c1c",
    }.get(tier, "#334155")

    safe_repo = _safe_http_url(packet.architecture.repo_url)
    repo_html = (
        f'<a href="{esc(safe_repo)}" rel="noopener noreferrer">{esc(safe_repo)}</a>'
        if safe_repo
        else "<span>Not provided</span>"
    )

    components_html = "".join(f"<li>{esc(c)}</li>" for c in packet.architecture.components)
    constraints_html = (
        "".join(f"<li>{esc(c)}</li>" for c in packet.architecture.constraints)
        if packet.architecture.constraints
        else "<li><em>None recorded</em></li>"
    )
    tradeoffs_html = (
        "".join(f"<li>{esc(t)}</li>" for t in packet.architecture.tradeoffs)
        if packet.architecture.tradeoffs
        else "<li><em>None recorded</em></li>"
    )

    if packet.test_receipts:
        receipt_rows = "".join(
            "<tr>"
            f"<td><code>{esc(r.suite_name)}</code></td>"
            f"<td class=\"num\">{r.passed}</td>"
            f"<td class=\"num\">{r.failed}</td>"
            f"<td class=\"num\">{r.skipped}</td>"
            f"<td class=\"num\">{r.pass_rate * 100:.1f}%</td>"
            f"<td class=\"num\">{r.duration_ms:.1f} ms</td>"
            f"<td><code>{esc(r.commit_sha or 'n/a')}</code></td>"
            "</tr>"
            for r in packet.test_receipts
        )
        receipts_section = (
            "<table><thead><tr>"
            "<th>Suite</th><th class=\"num\">Passed</th><th class=\"num\">Failed</th>"
            "<th class=\"num\">Skipped</th><th class=\"num\">Pass Rate</th>"
            "<th class=\"num\">Duration</th><th>Commit</th>"
            f"</tr></thead><tbody>{receipt_rows}</tbody></table>"
        )
    else:
        receipts_section = "<p class=\"muted\">No test receipts recorded.</p>"

    if packet.benchmarks:
        bench_rows = []
        for b in packet.benchmarks:
            imp = b.improvement_pct()
            imp_str = f"{imp:+.2f}%" if imp is not None else "n/a"
            base_str = f"{b.baseline} {b.unit}" if b.baseline is not None else "n/a"
            tgt_str = f"{b.target} {b.unit}" if b.target is not None else "n/a"
            target_state = b.meets_target()
            status_label = "Met" if target_state is True else ("Missed" if target_state is False else "Unset")
            bench_rows.append(
                "<tr>"
                f"<td><code>{esc(b.name)}</code></td>"
                f"<td class=\"num\">{esc(f'{b.value} {b.unit}')}</td>"
                f"<td class=\"num\">{esc(base_str)}</td>"
                f"<td class=\"num\">{esc(tgt_str)}</td>"
                f"<td class=\"num\">{esc(imp_str)}</td>"
                f"<td class=\"num\">{b.sample_size}</td>"
                f"<td>{esc(status_label)}</td>"
                "</tr>"
            )
        benchmarks_section = (
            "<table><thead><tr>"
            "<th>Metric</th><th class=\"num\">Measured</th><th class=\"num\">Baseline</th>"
            "<th class=\"num\">Target</th><th class=\"num\">Delta</th>"
            "<th class=\"num\">Samples</th><th>Target Status</th>"
            f"</tr></thead><tbody>{''.join(bench_rows)}</tbody></table>"
        )
    else:
        benchmarks_section = "<p class=\"muted\">No benchmarks recorded.</p>"

    if packet.claims:
        claims_items = "".join(
            "<li>"
            f"<strong>{esc(c.claim_id)}</strong>: {esc(c.statement)} "
            f"<span class=\"muted\">(evidence: {esc(', '.join(c.evidence_refs) if c.evidence_refs else 'none')})</span>"
            "</li>"
            for c in packet.claims
        )
        claims_section = f"<ul class=\"claims\">{claims_items}</ul>"
    else:
        claims_section = "<p class=\"muted\">No claims linked.</p>"

    if packet.scorecard.warnings:
        warnings_items = "".join(f"<li>{esc(w)}</li>" for w in packet.scorecard.warnings)
        warnings_section = f"<section class=\"card warn\"><h2>Audit Warnings</h2><ul>{warnings_items}</ul></section>"
    else:
        warnings_section = ""

    manifest_rows = ""
    if manifest is not None:
        manifest_rows = (
            f"<tr><th>Bundle ID</th><td><code>{esc(manifest.bundle_id)}</code></td></tr>"
            f"<tr><th>Signer</th><td><code>{esc(manifest.signer_id)}</code> ({esc(manifest.signature_algorithm)})</td></tr>"
            f"<tr><th>Artifact Merkle Root</th><td><code>{esc(manifest.artifact_merkle_root)}</code></td></tr>"
            f"<tr><th>Payload SHA-256</th><td><code>{esc(manifest.payload_sha256)}</code></td></tr>"
            f"<tr><th>Signature</th><td><code>{esc(manifest.signature)}</code></td></tr>"
        )

    entry_cmd_html = (
        f"<p><strong>Reproduce:</strong> <code>{esc(packet.architecture.entry_command)}</code></p>"
        if packet.architecture.entry_command
        else ""
    )

    sc = packet.scorecard
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(doc_title)}</title>
<style>
  :root {{ color-scheme: light; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: #0f172a; background: #f8fafc; margin: 0; padding: 24px; line-height: 1.5; }}
  .container {{ max-width: 960px; margin: 0 auto; }}
  header {{ background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 24px; margin-bottom: 18px; }}
  .eyebrow {{ font-size: 12px; text-transform: uppercase; letter-spacing: 0.08em; color: #475569; margin: 0 0 6px; }}
  h1 {{ margin: 0 0 8px; font-size: 26px; }}
  h2 {{ margin: 0 0 12px; font-size: 18px; border-bottom: 1px solid #e2e8f0; padding-bottom: 6px; }}
  .meta {{ display: flex; flex-wrap: wrap; gap: 16px; font-size: 14px; color: #334155; }}
  .badge {{ display: inline-block; padding: 3px 10px; border-radius: 999px; color: #ffffff; font-weight: 600; font-size: 12px; background: {tier_color}; }}
  .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin-bottom: 18px; }}
  .metric {{ background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px; }}
  .metric .label {{ font-size: 12px; color: #475569; text-transform: uppercase; }}
  .metric .val {{ font-size: 22px; font-weight: 700; margin-top: 4px; }}
  .card {{ background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 20px; margin-bottom: 18px; }}
  .card.warn {{ border-left: 4px solid #b45309; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
  th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid #e2e8f0; vertical-align: top; }}
  th {{ color: #334155; font-weight: 600; background: #f8fafc; }}
  td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  code {{ font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12.5px; word-break: break-all; }}
  .muted {{ color: #64748b; }}
  .two-col {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; }}
  @media print {{ body {{ background: #ffffff; padding: 0; }} .card, header, .metric {{ break-inside: avoid; }} }}
</style>
</head>
<body>
<div class="container">
  <header>
    <p class="eyebrow">Verifiable Engineering Proof Dossier &middot; v{esc(packet.packet_version)}</p>
    <h1>{esc(packet.architecture.project_name)}</h1>
    <div class="meta">
      <span><strong>Candidate:</strong> {esc(packet.candidate_name)}</span>
      <span><strong>Target Role:</strong> {esc(packet.role_target)}</span>
      <span><strong>Generated (UTC):</strong> {esc(packet.generated_at_utc)}</span>
      <span class="badge">{esc(tier)} &middot; {sc.total_score:.1f}/100</span>
    </div>
  </header>

  <section class="grid" aria-label="Scorecard Summary">
    <div class="metric"><div class="label">Test Receipts</div><div class="val">{sc.test_score:.1f} / 40</div></div>
    <div class="metric"><div class="label">Benchmarks</div><div class="val">{sc.benchmark_score:.1f} / 30</div></div>
    <div class="metric"><div class="label">Architecture</div><div class="val">{sc.architecture_score:.1f} / 20</div></div>
    <div class="metric"><div class="label">Traceability</div><div class="val">{sc.traceability_score:.1f} / 10</div></div>
  </section>

  <section class="card">
    <h2>Architecture Summary</h2>
    <p>{esc(packet.architecture.problem_statement)}</p>
    <p><strong>Repository:</strong> {repo_html}</p>
    {entry_cmd_html}
    <div class="two-col">
      <div><h3>Components</h3><ul>{components_html}</ul></div>
      <div><h3>Constraints</h3><ul>{constraints_html}</ul></div>
    </div>
    <h3>Engineering Tradeoffs</h3>
    <ul>{tradeoffs_html}</ul>
  </section>

  <section class="card">
    <h2>Test Receipts</h2>
    {receipts_section}
  </section>

  <section class="card">
    <h2>Quantitative Benchmarks</h2>
    {benchmarks_section}
  </section>

  <section class="card">
    <h2>Linked Engineering Claims</h2>
    {claims_section}
  </section>

  {warnings_section}

  <section class="card">
    <h2>Cryptographic Provenance</h2>
    <table>
      <tbody>
        <tr><th>Packet Merkle Root (SHA-256)</th><td><code>{esc(packet.merkle_root)}</code></td></tr>
        <tr><th>Packet Envelope Digest (SHA-256)</th><td><code>{esc(packet.packet_digest)}</code></td></tr>
        {manifest_rows}
      </tbody>
    </table>
  </section>
</div>
</body>
</html>
"""


def run_proof_benchmark(
    *,
    num_packets: int = 25,
    receipts_per_packet: int = 6,
    benchmarks_per_packet: int = 6,
    claims_per_packet: int = 4,
    signing_key: str = "bench-deterministic-key-v1",
) -> dict[str, Any]:
    """Run a fast, deterministic scale benchmark over packet building, manifest signing, HTML export, and verification."""
    if num_packets < 1:
        raise ValueError("num_packets must be >= 1")
    if receipts_per_packet < 1 or benchmarks_per_packet < 1 or claims_per_packet < 1:
        raise ValueError("receipts_per_packet, benchmarks_per_packet, and claims_per_packet must be >= 1")

    start = time.perf_counter()
    signatures: list[str] = []
    all_packets_valid = True
    all_manifests_valid = True
    total_artifacts_hashed = 0
    total_html_bytes = 0

    for idx in range(num_packets):
        arch = ArchitectureSummary(
            project_name=f"Deterministic Service {idx:03d}",
            problem_statement=(
                f"Process high-throughput telemetry streams for workload {idx:03d} "
                "with bounded memory and reproducible SHA-256 receipts."
            ),
            components=["Ingest parser", "Bounded sorter", "Signed manifest writer"],
            constraints=["Peak RSS <= 64 MB", "Zero external runtime dependencies"],
            tradeoffs=["Sequential disk merge over hash table to cap memory"],
            repo_url=f"https://github.com/example/service-{idx:03d}",
            entry_command="pytest -q tests",
        )
        receipts = [
            TestReceipt(
                suite_name=f"suite_{idx}_{r}",
                passed=20 + r,
                failed=0,
                skipped=0,
                duration_ms=12.5 + r,
                command=f"pytest -q tests/test_{r}.py",
                commit_sha=f"{idx:06x}{r:06x}",
                timestamp_utc="2026-01-15T12:00:00Z",
            )
            for r in range(receipts_per_packet)
        ]
        benchmarks = [
            BenchmarkMetric(
                name=f"metric_{idx}_{b}",
                value=100.0 - b * 2.5,
                unit="ms",
                direction="lower_is_better",
                baseline=200.0,
                target=120.0,
                sample_size=5,
                environment="linux-x86_64-py3",
            )
            for b in range(benchmarks_per_packet)
        ]
        claims = [
            PortfolioClaim(
                claim_id=f"C{c + 1}",
                statement=f"Workload {idx:03d} claim {c + 1} meets latency and test gates.",
                evidence_refs=[
                    receipts[c % receipts_per_packet].suite_name,
                    benchmarks[c % benchmarks_per_packet].name,
                ],
            )
            for c in range(claims_per_packet)
        ]

        packet = build_portfolio_packet(
            candidate_name=f"Engineer {idx:03d}",
            role_target="Systems Engineer",
            architecture=arch,
            test_receipts=receipts,
            benchmarks=benchmarks,
            claims=claims,
            generated_at_utc="2026-01-15T12:00:00Z",
        )

        dossier_html = export_recruiter_dossier_html(packet)
        dossier_bytes = dossier_html.encode("utf-8")
        total_html_bytes += len(dossier_bytes)
        packet_bytes = (packet.to_json() + "\n").encode("utf-8")

        manifest = generate_proof_bundle_manifest(
            packet,
            signing_key=signing_key,
            artifacts={"dossier.html": dossier_bytes},
            signer_id="bench-signer",
            generated_at_utc="2026-01-15T12:00:00Z",
        )
        signatures.append(manifest.signature)
        total_artifacts_hashed += len(manifest.artifacts)

        pkt_check = verify_portfolio_packet(packet.to_dict())
        manifest_check = verify_proof_bundle_manifest(
            manifest,
            signing_key=signing_key,
            artifacts={"packet.json": packet_bytes, "dossier.html": dossier_bytes},
            expected_packet_digest=packet.packet_digest,
        )
        all_packets_valid = all_packets_valid and pkt_check.valid
        all_manifests_valid = all_manifests_valid and manifest_check.valid

    elapsed_s = max(time.perf_counter() - start, 1e-9)
    elapsed_ms = round(elapsed_s * 1000.0, 3)

    return {
        "benchmark": "portfolio_proof_bundle_pipeline",
        "config": {
            "num_packets": num_packets,
            "receipts_per_packet": receipts_per_packet,
            "benchmarks_per_packet": benchmarks_per_packet,
            "claims_per_packet": claims_per_packet,
        },
        "packets_built": num_packets,
        "manifests_signed": num_packets,
        "manifests_verified": num_packets,
        "total_artifacts_hashed": total_artifacts_hashed,
        "html_bytes_exported": total_html_bytes,
        "all_packets_valid": all_packets_valid,
        "all_manifests_valid": all_manifests_valid,
        "elapsed_ms": elapsed_ms,
        "packets_per_sec": round(num_packets / elapsed_s, 2),
        "deterministic_digest": compute_merkle_root(signatures),
    }
