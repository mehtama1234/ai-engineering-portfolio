"""Production extensions: gzip/SHA-256 deduplicator, Wilson HPI bounds, firmware Pareto, and benchmark."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import gzip
import hashlib
import json
import math
from statistics import NormalDist
import time
from typing import Any, Iterable, Mapping
import zlib

from .core import (
    BundleIntegrityError,
    FleetMetrics,
    IncidentBundle,
    IncidentEvent,
    RobotMetrics,
    ShiftTelemetry,
    pack_bundle,
    verify_bundle_dict,
)

_STANDARD_NORMAL = NormalDist(0.0, 1.0)


def _canonical_json_bytes(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _bundle_from_dict(data: dict[str, Any]) -> IncidentBundle:
    if not verify_bundle_dict(data):
        raise BundleIntegrityError("Bundle SHA-256 integrity check failed")
    try:
        summary = FleetMetrics(**data["summary"])
        by_robot = {
            rid: RobotMetrics(
                robot_id=m["robot_id"],
                sites=tuple(m["sites"]),
                autonomy_hours=m["autonomy_hours"],
                distance_km=m["distance_km"],
                tasks_completed=m["tasks_completed"],
                incidents=m["incidents"],
                disengagements=m["disengagements"],
                intervention_rate_per_hour=m["intervention_rate_per_hour"],
                mtbd_hours=m["mtbd_hours"],
                mtbd_censored=m["mtbd_censored"],
                mean_recovery_seconds=m["mean_recovery_seconds"],
            )
            for rid, m in data["by_robot"].items()
        }
        return IncidentBundle(
            schema_version=data["schema_version"],
            fleet_id=data["fleet_id"],
            summary=summary,
            by_robot=by_robot,
            by_cause=dict(data["by_cause"]),
            by_severity=dict(data["by_severity"]),
            hotspot_robots=tuple(data["hotspot_robots"]),
            incidents=tuple(data["incidents"]),
            content_sha256=data["content_sha256"],
        )
    except (KeyError, TypeError) as exc:
        raise BundleIntegrityError("Bundle JSON is missing required schema fields") from exc


def compress_bundle_gzip(bundle: IncidentBundle, *, compresslevel: int = 9) -> bytes:
    """Deterministically serialize and gzip-compress an IncidentBundle (mtime=0)."""
    if not isinstance(compresslevel, int) or isinstance(compresslevel, bool) or not (0 <= compresslevel <= 9):
        raise ValueError("compresslevel must be an integer between 0 and 9")
    bundle_dict = bundle.to_dict()
    if not verify_bundle_dict(bundle_dict):
        raise BundleIntegrityError("Bundle SHA-256 integrity check failed prior to compression")
    raw = _canonical_json_bytes(bundle_dict)
    return gzip.compress(raw, compresslevel=compresslevel, mtime=0)


def unpack_bundle_gzip(payload: bytes) -> IncidentBundle:
    """Decompress, parse, and SHA-256 verify a gzip-compressed IncidentBundle."""
    if not isinstance(payload, (bytes, bytearray, memoryview)):
        raise BundleIntegrityError("Gzip bundle payload must be bytes")
    try:
        raw = gzip.decompress(bytes(payload))
    except (OSError, EOFError, zlib.error) as exc:
        raise BundleIntegrityError("Failed to decompress gzip incident bundle payload") from exc

    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BundleIntegrityError("Gzip bundle payload is not valid UTF-8 JSON") from exc

    return _bundle_from_dict(data)


@dataclass(frozen=True)
class BundleArchiveEntry:
    """Metadata record for a unique deduplicated incident bundle."""

    content_sha256: str
    gzip_sha256: str
    fleet_id: str
    raw_bytes: int
    gzip_bytes: int
    seen_count: int


@dataclass(frozen=True)
class DeduplicationResult:
    """Outcome of ingesting one bundle into IncidentBundleDeduplicator."""

    content_sha256: str
    gzip_sha256: str
    is_duplicate: bool
    raw_bytes: int
    gzip_bytes: int
    saved_raw_bytes: int
    saved_gzip_bytes: int


@dataclass(frozen=True)
class DeduplicationStats:
    """Aggregate storage and deduplication efficiency metrics."""

    total_ingested: int
    unique_bundles: int
    duplicate_bundles: int
    total_raw_bytes: int
    stored_raw_bytes: int
    stored_gzip_bytes: int
    dedup_ratio: float
    compression_ratio: float
    bytes_saved_total: int


class IncidentBundleDeduplicator:
    """Content-addressed gzip + SHA-256 deduplicator for fleet incident bundles."""

    def __init__(self, *, compresslevel: int = 9) -> None:
        if not isinstance(compresslevel, int) or isinstance(compresslevel, bool) or not (0 <= compresslevel <= 9):
            raise ValueError("compresslevel must be an integer between 0 and 9")
        self._compresslevel = compresslevel
        self._gzip_store: dict[str, bytes] = {}
        self._entries: dict[str, BundleArchiveEntry] = {}
        self._total_ingested = 0
        self._duplicate_bundles = 0
        self._total_raw_bytes = 0

    def __len__(self) -> int:
        return len(self._gzip_store)

    def __contains__(self, content_sha256: str) -> bool:
        return content_sha256 in self._gzip_store

    def ingest(self, bundle: IncidentBundle) -> DeduplicationResult:
        """Ingest an IncidentBundle, deduplicating by SHA-256 and storing deterministic gzip."""
        bundle_dict = bundle.to_dict()
        if not verify_bundle_dict(bundle_dict):
            raise BundleIntegrityError("Refusing to ingest bundle with invalid SHA-256 digest")

        raw = _canonical_json_bytes(bundle_dict)
        raw_len = len(raw)
        gz = gzip.compress(raw, compresslevel=self._compresslevel, mtime=0)
        gz_len = len(gz)
        gz_sha = hashlib.sha256(gz).hexdigest()
        content_sha = bundle.content_sha256

        self._total_ingested += 1
        self._total_raw_bytes += raw_len

        if content_sha in self._entries:
            existing = self._entries[content_sha]
            if existing.gzip_sha256 != gz_sha:
                raise BundleIntegrityError(
                    f"Hash collision or payload mismatch for content_sha256={content_sha}"
                )
            self._duplicate_bundles += 1
            self._entries[content_sha] = BundleArchiveEntry(
                content_sha256=existing.content_sha256,
                gzip_sha256=existing.gzip_sha256,
                fleet_id=existing.fleet_id,
                raw_bytes=existing.raw_bytes,
                gzip_bytes=existing.gzip_bytes,
                seen_count=existing.seen_count + 1,
            )
            return DeduplicationResult(
                content_sha256=content_sha,
                gzip_sha256=gz_sha,
                is_duplicate=True,
                raw_bytes=raw_len,
                gzip_bytes=gz_len,
                saved_raw_bytes=raw_len,
                saved_gzip_bytes=gz_len,
            )

        self._gzip_store[content_sha] = gz
        self._entries[content_sha] = BundleArchiveEntry(
            content_sha256=content_sha,
            gzip_sha256=gz_sha,
            fleet_id=bundle.fleet_id,
            raw_bytes=raw_len,
            gzip_bytes=gz_len,
            seen_count=1,
        )
        return DeduplicationResult(
            content_sha256=content_sha,
            gzip_sha256=gz_sha,
            is_duplicate=False,
            raw_bytes=raw_len,
            gzip_bytes=gz_len,
            saved_raw_bytes=0,
            saved_gzip_bytes=0,
        )

    def ingest_gzip(self, payload: bytes) -> DeduplicationResult:
        """Verify and ingest a gzip-compressed bundle payload."""
        bundle = unpack_bundle_gzip(payload)
        return self.ingest(bundle)

    def get_gzip(self, content_sha256: str) -> bytes:
        """Return stored deterministic gzip payload for content_sha256."""
        return self._gzip_store[content_sha256]

    def get_bundle(self, content_sha256: str) -> IncidentBundle:
        """Unpack and verify a stored bundle by content_sha256."""
        return unpack_bundle_gzip(self._gzip_store[content_sha256])

    def entries(self) -> tuple[BundleArchiveEntry, ...]:
        """Return deduplicated archive entries sorted deterministically by content_sha256."""
        return tuple(self._entries[k] for k in sorted(self._entries))

    def stats(self) -> DeduplicationStats:
        """Compute aggregate deduplication and gzip compression statistics."""
        stored_raw = sum(e.raw_bytes for e in self._entries.values())
        stored_gzip = sum(e.gzip_bytes for e in self._entries.values())
        dedup_ratio = round(self._total_raw_bytes / stored_raw, 4) if stored_raw > 0 else 1.0
        compression_ratio = (
            round(self._total_raw_bytes / stored_gzip, 4) if stored_gzip > 0 else 1.0
        )
        bytes_saved = max(0, self._total_raw_bytes - stored_gzip)
        return DeduplicationStats(
            total_ingested=self._total_ingested,
            unique_bundles=len(self._entries),
            duplicate_bundles=self._duplicate_bundles,
            total_raw_bytes=self._total_raw_bytes,
            stored_raw_bytes=stored_raw,
            stored_gzip_bytes=stored_gzip,
            dedup_ratio=dedup_ratio,
            compression_ratio=compression_ratio,
            bytes_saved_total=bytes_saved,
        )


@dataclass(frozen=True)
class WilsonHoursBound:
    """Wilson score confidence bounds on hours-per-intervention (HPI)."""

    autonomy_hours: float
    interventions: int
    confidence: float
    z_score: float
    point_hours: float | None
    lower_hours: float | None
    upper_hours: float | None
    rate_lower_per_hour: float | None
    rate_upper_per_hour: float | None
    censored: bool


def wilson_hours_per_intervention(
    autonomy_hours: float,
    interventions: int,
    *,
    confidence: float = 0.95,
) -> WilsonHoursBound:
    """Compute Wilson score confidence bounds for hours-per-intervention (T / k).

    Uses the continuous-time Wilson-Poisson score interval for the intervention rate
    lambda = k / T:
        lambda_low, lambda_high = (k + z^2/2 -/+ z * sqrt(k + z^2/4)) / T
    and inverts the rate interval to hours-per-intervention [1/lambda_high, 1/lambda_low].
    For zero interventions (k = 0, right-censored), lower_hours = T / z^2 and upper_hours = None.
    """
    if isinstance(autonomy_hours, bool) or not math.isfinite(autonomy_hours) or autonomy_hours < 0.0:
        raise ValueError("autonomy_hours must be finite and >= 0")
    if isinstance(interventions, bool) or not isinstance(interventions, int) or interventions < 0:
        raise ValueError("interventions must be an integer >= 0")
    if isinstance(confidence, bool) or not math.isfinite(confidence) or not (0.0 < confidence < 1.0):
        raise ValueError("confidence must be finite and strictly between 0 and 1")

    z = _STANDARD_NORMAL.inv_cdf(0.5 + confidence / 2.0)

    if autonomy_hours == 0.0:
        return WilsonHoursBound(
            autonomy_hours=0.0,
            interventions=interventions,
            confidence=confidence,
            z_score=round(z, 6),
            point_hours=None,
            lower_hours=None,
            upper_hours=None,
            rate_lower_per_hour=None,
            rate_upper_per_hour=None,
            censored=True,
        )

    z2 = z * z
    center = interventions + 0.5 * z2
    half = z * math.sqrt(interventions + 0.25 * z2)

    rate_low = 0.0 if interventions == 0 else max(0.0, (center - half) / autonomy_hours)
    rate_high = (center + half) / autonomy_hours

    point_hours = (autonomy_hours / interventions) if interventions > 0 else None
    lower_hours = 1.0 / rate_high
    upper_hours = (1.0 / rate_low) if interventions > 0 and rate_low > 0.0 else None

    return WilsonHoursBound(
        autonomy_hours=round(autonomy_hours, 4),
        interventions=interventions,
        confidence=confidence,
        z_score=round(z, 6),
        point_hours=round(point_hours, 4) if point_hours is not None else None,
        lower_hours=round(lower_hours, 4),
        upper_hours=round(upper_hours, 4) if upper_hours is not None else None,
        rate_lower_per_hour=round(rate_low, 6),
        rate_upper_per_hour=round(rate_high, 6),
        censored=(interventions == 0),
    )


def fleet_wilson_hours_bounds(
    bundle: IncidentBundle,
    *,
    confidence: float = 0.95,
    disengagements_only: bool = False,
) -> dict[str, WilsonHoursBound]:
    """Compute Wilson hours-per-intervention bounds for the fleet and every robot."""
    fleet_count = (
        bundle.summary.total_disengagements
        if disengagements_only
        else bundle.summary.total_incidents
    )
    results: dict[str, WilsonHoursBound] = {
        "fleet": wilson_hours_per_intervention(
            bundle.summary.total_autonomy_hours,
            fleet_count,
            confidence=confidence,
        )
    }
    for rid in sorted(bundle.by_robot):
        metrics = bundle.by_robot[rid]
        count = metrics.disengagements if disengagements_only else metrics.incidents
        results[rid] = wilson_hours_per_intervention(
            metrics.autonomy_hours,
            count,
            confidence=confidence,
        )
    return results


@dataclass(frozen=True)
class ParetoCauseItem:
    """Single root-cause entry in a firmware-version Pareto breakdown."""

    cause: str
    incident_count: int
    disengagement_count: int
    total_recovery_seconds: float
    share: float
    cumulative_share: float
    in_vital_few: bool


@dataclass(frozen=True)
class FirmwareParetoReport:
    """Root-cause Pareto breakdown and reliability summary for one firmware version."""

    firmware_version: str
    robot_count: int
    autonomy_hours: float
    total_incidents: int
    total_disengagements: int
    hours_per_intervention: WilsonHoursBound
    causes: tuple[ParetoCauseItem, ...]
    vital_few_causes: tuple[str, ...]


def firmware_root_cause_pareto(
    shifts: Iterable[ShiftTelemetry],
    incidents: Iterable[IncidentEvent],
    *,
    pareto_threshold: float = 0.8,
    confidence: float = 0.95,
    robot_firmware: Mapping[str, str] | None = None,
) -> dict[str, FirmwareParetoReport]:
    """Build a deterministic firmware-version root-cause Pareto breakdown.

    Robots are mapped to firmware versions via `robot_firmware` if provided, otherwise
    by their dominant `ShiftTelemetry.software_version` (most autonomy hours, tie-broken
    alphabetically), falling back to "unknown" if no shift exists for a robot.
    """
    if (
        isinstance(pareto_threshold, bool)
        or not math.isfinite(pareto_threshold)
        or not (0.0 < pareto_threshold <= 1.0)
    ):
        raise ValueError("pareto_threshold must be finite and in (0, 1]")
    if isinstance(confidence, bool) or not math.isfinite(confidence) or not (0.0 < confidence < 1.0):
        raise ValueError("confidence must be finite and strictly between 0 and 1")

    shift_list = list(shifts)
    incident_list = list(incidents)

    seen_ids: set[str] = set()
    for inc in incident_list:
        if inc.incident_id in seen_ids:
            raise ValueError(f"Duplicate incident_id detected: {inc.incident_id!r}")
        seen_ids.add(inc.incident_id)

    override_map = {k: (v.strip() or "unknown") for k, v in (robot_firmware or {}).items()}

    # Determine dominant firmware version per robot from shift autonomy hours.
    robot_fw_hours: dict[str, dict[str, float]] = {}
    fw_hours: dict[str, float] = {}
    fw_robots: dict[str, set[str]] = {}

    for shift in shift_list:
        fw = override_map.get(shift.robot_id, (shift.software_version or "").strip() or "unknown")
        fw_hours[fw] = fw_hours.get(fw, 0.0) + shift.autonomy_hours
        fw_robots.setdefault(fw, set()).add(shift.robot_id)
        per_robot = robot_fw_hours.setdefault(shift.robot_id, {})
        per_robot[fw] = per_robot.get(fw, 0.0) + shift.autonomy_hours

    resolved_robot_fw: dict[str, str] = {}
    for rid, fw_map in robot_fw_hours.items():
        if rid in override_map:
            resolved_robot_fw[rid] = override_map[rid]
        else:
            resolved_robot_fw[rid] = sorted(fw_map.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]

    fw_incidents: dict[str, list[IncidentEvent]] = {fw: [] for fw in fw_hours}
    for inc in incident_list:
        fw = override_map.get(inc.robot_id, resolved_robot_fw.get(inc.robot_id, "unknown"))
        fw_hours.setdefault(fw, 0.0)
        fw_robots.setdefault(fw, set()).add(inc.robot_id)
        fw_incidents.setdefault(fw, []).append(inc)

    reports: dict[str, FirmwareParetoReport] = {}
    for fw in sorted(fw_hours):
        inc_group = fw_incidents.get(fw, [])
        total_inc = len(inc_group)
        total_dis = sum(1 for i in inc_group if i.disengagement)
        hours = fw_hours[fw]

        cause_stats: dict[str, list[Any]] = {}
        for inc in inc_group:
            entry = cause_stats.get(inc.cause)
            if entry is None:
                cause_stats[inc.cause] = [1, 1 if inc.disengagement else 0, inc.recovery_seconds]
            else:
                entry[0] += 1
                if inc.disengagement:
                    entry[1] += 1
                entry[2] += inc.recovery_seconds

        ordered_causes = sorted(
            cause_stats.items(),
            key=lambda kv: (-kv[1][0], -kv[1][2], kv[0]),
        )

        pareto_items: list[ParetoCauseItem] = []
        vital_few: list[str] = []
        cum_count = 0
        threshold_crossed = False

        for cause, (inc_count, dis_count, rec_sec) in ordered_causes:
            prev_cum_share = cum_count / total_inc if total_inc > 0 else 0.0
            cum_count += inc_count
            share = inc_count / total_inc
            cum_share = cum_count / total_inc
            in_vital = not threshold_crossed
            if in_vital:
                vital_few.append(cause)
            if cum_share >= pareto_threshold - 1e-12 or prev_cum_share >= pareto_threshold - 1e-12:
                threshold_crossed = True

            pareto_items.append(
                ParetoCauseItem(
                    cause=cause,
                    incident_count=inc_count,
                    disengagement_count=dis_count,
                    total_recovery_seconds=round(rec_sec, 2),
                    share=round(share, 4),
                    cumulative_share=round(cum_share, 4),
                    in_vital_few=in_vital,
                )
            )

        reports[fw] = FirmwareParetoReport(
            firmware_version=fw,
            robot_count=len(fw_robots.get(fw, set())),
            autonomy_hours=round(hours, 4),
            total_incidents=total_inc,
            total_disengagements=total_dis,
            hours_per_intervention=wilson_hours_per_intervention(
                hours, total_inc, confidence=confidence
            ),
            causes=tuple(pareto_items),
            vital_few_causes=tuple(vital_few),
        )

    return reports


def run_benchmark(
    *,
    robot_count: int = 40,
    shifts_per_robot: int = 5,
    incidents_per_robot: int = 8,
    duplicate_bundles: int = 4,
) -> dict[str, Any]:
    """Run a fast, deterministic scale benchmark and return JSON-serializable receipts."""
    if robot_count <= 0 or shifts_per_robot <= 0 or incidents_per_robot < 0 or duplicate_bundles < 0:
        raise ValueError("Benchmark counts must be positive (incidents/duplicates >= 0)")

    firmware_versions = ("v2.4.0", "v2.4.1", "v2.5.0-rc1", "v2.5.0")
    causes = (
        "planner_deadlock",
        "perception_occlusion",
        "comms_drop",
        "localization_drift",
        "operator_override",
    )
    severities = ("minor", "major", "critical", "info")
    base_ts = datetime(2026, 6, 1, 0, 0, 0, tzinfo=timezone.utc)

    t0 = time.perf_counter()

    shifts: list[ShiftTelemetry] = []
    incidents: list[IncidentEvent] = []

    for r_idx in range(robot_count):
        rid = f"amr-{r_idx + 1:03d}"
        site_id = f"site-{(r_idx % 4) + 1:02d}"
        fw = firmware_versions[r_idx % len(firmware_versions)]

        for s_idx in range(shifts_per_robot):
            shifts.append(
                ShiftTelemetry(
                    robot_id=rid,
                    site_id=site_id,
                    autonomy_hours=6.0 + ((r_idx + s_idx) % 4) * 0.75,
                    distance_km=16.0 + ((r_idx * 3 + s_idx) % 7) * 1.5,
                    tasks_completed=80 + ((r_idx + s_idx) % 5) * 12,
                    software_version=fw,
                )
            )

        for i_idx in range(incidents_per_robot):
            # Skew causes per firmware to exercise Pareto vital-few concentration.
            cause_idx = (i_idx % 2) if (i_idx % 3 != 0) else ((r_idx + i_idx) % len(causes))
            cause = causes[cause_idx]
            sev = severities[(r_idx + i_idx) % len(severities)]
            ts = base_ts + timedelta(minutes=r_idx * 17 + i_idx * 43)
            incidents.append(
                IncidentEvent(
                    incident_id=f"bench-{r_idx:03d}-{i_idx:03d}",
                    robot_id=rid,
                    timestamp_utc=ts.isoformat().replace("+00:00", "Z"),
                    severity=sev,
                    cause=cause,
                    disengagement=(sev != "info"),
                    recovery_seconds=25.0 + ((r_idx * 11 + i_idx * 19) % 180),
                    sensor_digest=f"sha256:{r_idx:04x}{i_idx:04x}",
                )
            )

    bundle = pack_bundle("bench-fleet", shifts, incidents, hotspot_rate_threshold=0.3)

    deduper = IncidentBundleDeduplicator(compresslevel=6)
    deduper.ingest(bundle)
    gz_payload = deduper.get_gzip(bundle.content_sha256)
    for _ in range(duplicate_bundles):
        deduper.ingest_gzip(gz_payload)

    wilson_bounds = fleet_wilson_hours_bounds(bundle, confidence=0.95)
    pareto_reports = firmware_root_cause_pareto(shifts, incidents, pareto_threshold=0.8)

    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    total_inc = len(incidents)
    incidents_per_sec = round((total_inc / (elapsed_ms / 1000.0)), 1) if elapsed_ms > 0 else 0.0

    return {
        "benchmark": "fleet-telemetry-pack",
        "robots": robot_count,
        "shifts": len(shifts),
        "incidents": total_inc,
        "firmware_versions": len(pareto_reports),
        "elapsed_ms": elapsed_ms,
        "incidents_per_sec": incidents_per_sec,
        "bundle_sha256": bundle.content_sha256,
        "dedup": asdict(deduper.stats()),
        "fleet_wilson_hpi": asdict(wilson_bounds["fleet"]),
        "firmware_pareto_vital_few": {
            fw: list(rep.vital_few_causes) for fw, rep in pareto_reports.items()
        },
    }
