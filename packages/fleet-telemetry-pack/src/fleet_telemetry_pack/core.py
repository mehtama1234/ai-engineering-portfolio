"""Core domain models, reliability metrics, and compact bundle packing for robot fleets."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import math
from typing import Any, Iterable, Sequence
import zlib

VALID_SEVERITIES: frozenset[str] = frozenset({"info", "minor", "major", "critical"})
SCHEMA_VERSION = "1.0"


class BundleIntegrityError(ValueError):
    """Raised when a packed incident bundle fails decompression, schema, or hash checks."""


def _parse_iso_utc(timestamp: str) -> datetime:
    if not isinstance(timestamp, str) or not timestamp.strip():
        raise ValueError("timestamp_utc must be a non-empty ISO-8601 string")
    raw = timestamp.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError(f"Invalid ISO-8601 timestamp: {timestamp!r}") from exc
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _round_opt(value: float | None, digits: int = 4) -> float | None:
    if value is None:
        return None
    return round(value, digits)


def _nearest_rank_percentile(values: Sequence[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    rank = max(1, math.ceil((pct / 100.0) * len(ordered)))
    return ordered[min(rank - 1, len(ordered) - 1)]


@dataclass(frozen=True)
class ShiftTelemetry:
    """Operating telemetry recorded for a single robot shift."""

    robot_id: str
    site_id: str
    autonomy_hours: float
    distance_km: float
    tasks_completed: int
    software_version: str = "unknown"

    def __post_init__(self) -> None:
        if not self.robot_id or not self.robot_id.strip():
            raise ValueError("robot_id must be a non-empty string")
        if not self.site_id or not self.site_id.strip():
            raise ValueError("site_id must be a non-empty string")
        if self.autonomy_hours < 0 or not math.isfinite(self.autonomy_hours):
            raise ValueError("autonomy_hours must be finite and >= 0")
        if self.distance_km < 0 or not math.isfinite(self.distance_km):
            raise ValueError("distance_km must be finite and >= 0")
        if self.tasks_completed < 0:
            raise ValueError("tasks_completed must be >= 0")


@dataclass(frozen=True)
class IncidentEvent:
    """A human intervention, safety stop, or autonomy disengagement event."""

    incident_id: str
    robot_id: str
    timestamp_utc: str
    severity: str
    cause: str
    disengagement: bool = True
    recovery_seconds: float = 0.0
    sensor_digest: str = ""
    notes: str = ""

    def __post_init__(self) -> None:
        if not self.incident_id or not self.incident_id.strip():
            raise ValueError("incident_id must be a non-empty string")
        if not self.robot_id or not self.robot_id.strip():
            raise ValueError("robot_id must be a non-empty string")
        if self.severity not in VALID_SEVERITIES:
            raise ValueError(
                f"severity must be one of {sorted(VALID_SEVERITIES)}, got {self.severity!r}"
            )
        if not self.cause or not self.cause.strip():
            raise ValueError("cause must be a non-empty string")
        if self.recovery_seconds < 0 or not math.isfinite(self.recovery_seconds):
            raise ValueError("recovery_seconds must be finite and >= 0")
        _parse_iso_utc(self.timestamp_utc)

    def parsed_timestamp(self) -> datetime:
        return _parse_iso_utc(self.timestamp_utc)


@dataclass(frozen=True)
class RobotMetrics:
    """Aggregated reliability metrics for a single robot."""

    robot_id: str
    sites: tuple[str, ...]
    autonomy_hours: float
    distance_km: float
    tasks_completed: int
    incidents: int
    disengagements: int
    intervention_rate_per_hour: float | None
    mtbd_hours: float | None
    mtbd_censored: bool
    mean_recovery_seconds: float


@dataclass(frozen=True)
class FleetMetrics:
    """Fleet-wide intervention rate and disengagement reliability summary."""

    robot_count: int
    shift_count: int
    total_autonomy_hours: float
    total_distance_km: float
    total_tasks_completed: int
    total_incidents: int
    total_disengagements: int
    intervention_rate_per_hour: float | None
    intervention_rate_per_100_tasks: float | None
    disengagements_per_100_km: float | None
    mtbd_hours: float | None
    mtbd_km: float | None
    mtbd_censored: bool
    inter_arrival_mtbd_hours: float | None
    mean_recovery_seconds: float
    p95_recovery_seconds: float
    downtime_ratio: float


@dataclass(frozen=True)
class IncidentBundle:
    """Deterministic, integrity-checked fleet incident bundle."""

    schema_version: str
    fleet_id: str
    summary: FleetMetrics
    by_robot: dict[str, RobotMetrics]
    by_cause: dict[str, int]
    by_severity: dict[str, int]
    hotspot_robots: tuple[str, ...]
    incidents: tuple[dict[str, Any], ...]
    content_sha256: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "fleet_id": self.fleet_id,
            "summary": asdict(self.summary),
            "by_robot": {
                robot_id: {
                    **asdict(metrics),
                    "sites": list(metrics.sites),
                }
                for robot_id, metrics in self.by_robot.items()
            },
            "by_cause": dict(self.by_cause),
            "by_severity": dict(self.by_severity),
            "hotspot_robots": list(self.hotspot_robots),
            "incidents": list(self.incidents),
            "content_sha256": self.content_sha256,
        }


def _canonical_json_bytes(payload: dict[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _compute_payload_sha256(payload_without_hash: dict[str, Any]) -> str:
    return hashlib.sha256(_canonical_json_bytes(payload_without_hash)).hexdigest()


def verify_bundle_dict(data: dict[str, Any]) -> bool:
    """Return True iff the bundle dict's content_sha256 matches its canonical payload."""
    if not isinstance(data, dict) or "content_sha256" not in data:
        return False
    expected = data.get("content_sha256")
    if not isinstance(expected, str) or len(expected) != 64:
        return False
    body = {k: v for k, v in data.items() if k != "content_sha256"}
    return _compute_payload_sha256(body) == expected


def pack_bundle(
    fleet_id: str,
    shifts: Iterable[ShiftTelemetry],
    incidents: Iterable[IncidentEvent],
    *,
    hotspot_rate_threshold: float = 0.5,
) -> IncidentBundle:
    """Compute fleet intervention rates, MTBD metrics, and pack a canonical incident bundle.

    Args:
        fleet_id: Identifier for the robot fleet.
        shifts: Operating shift telemetry records.
        incidents: Intervention and disengagement event records.
        hotspot_rate_threshold: Disengagements per autonomy hour above or equal to which
            a robot is flagged as a hotspot.
    """
    if not fleet_id or not fleet_id.strip():
        raise ValueError("fleet_id must be a non-empty string")
    if hotspot_rate_threshold < 0 or not math.isfinite(hotspot_rate_threshold):
        raise ValueError("hotspot_rate_threshold must be finite and >= 0")

    shift_list = list(shifts)
    incident_list = list(incidents)

    seen_ids: set[str] = set()
    for inc in incident_list:
        if inc.incident_id in seen_ids:
            raise ValueError(f"Duplicate incident_id detected: {inc.incident_id!r}")
        seen_ids.add(inc.incident_id)

    # Sort incidents deterministically by UTC timestamp then incident_id.
    incident_list.sort(key=lambda e: (e.parsed_timestamp(), e.incident_id))

    robot_ids = sorted({s.robot_id for s in shift_list} | {i.robot_id for i in incident_list})

    by_robot: dict[str, RobotMetrics] = {}
    inter_arrival_gaps_hours: list[float] = []
    hotspot_candidates: list[tuple[float, str]] = []

    for rid in robot_ids:
        r_shifts = [s for s in shift_list if s.robot_id == rid]
        r_incidents = [i for i in incident_list if i.robot_id == rid]
        r_disengagements = [i for i in r_incidents if i.disengagement]

        hours = sum(s.autonomy_hours for s in r_shifts)
        distance = sum(s.distance_km for s in r_shifts)
        tasks = sum(s.tasks_completed for s in r_shifts)
        sites = tuple(sorted({s.site_id for s in r_shifts}))

        inc_count = len(r_incidents)
        dis_count = len(r_disengagements)

        rate_per_hour = (inc_count / hours) if hours > 0 else None
        dis_rate_per_hour = (dis_count / hours) if hours > 0 else None
        mtbd_hours = (hours / dis_count) if dis_count > 0 else None
        mean_rec = (
            sum(i.recovery_seconds for i in r_incidents) / inc_count if inc_count > 0 else 0.0
        )

        # Inter-arrival wall-clock gaps between consecutive disengagements on this robot.
        if len(r_disengagements) >= 2:
            for prev_ev, next_ev in zip(r_disengagements, r_disengagements[1:]):
                gap_sec = (next_ev.parsed_timestamp() - prev_ev.parsed_timestamp()).total_seconds()
                if gap_sec >= 0:
                    inter_arrival_gaps_hours.append(gap_sec / 3600.0)

        if dis_rate_per_hour is not None and dis_rate_per_hour >= hotspot_rate_threshold:
            hotspot_candidates.append((dis_rate_per_hour, rid))

        by_robot[rid] = RobotMetrics(
            robot_id=rid,
            sites=sites,
            autonomy_hours=round(hours, 4),
            distance_km=round(distance, 4),
            tasks_completed=tasks,
            incidents=inc_count,
            disengagements=dis_count,
            intervention_rate_per_hour=_round_opt(rate_per_hour),
            mtbd_hours=_round_opt(mtbd_hours),
            mtbd_censored=(dis_count == 0),
            mean_recovery_seconds=round(mean_rec, 2),
        )

    hotspot_candidates.sort(key=lambda item: (-item[0], item[1]))
    hotspot_robots = tuple(rid for _, rid in hotspot_candidates)

    total_hours = sum(s.autonomy_hours for s in shift_list)
    total_distance = sum(s.distance_km for s in shift_list)
    total_tasks = sum(s.tasks_completed for s in shift_list)
    total_incidents = len(incident_list)
    total_disengagements = sum(1 for i in incident_list if i.disengagement)

    recovery_values = [i.recovery_seconds for i in incident_list]
    total_recovery_hours = sum(recovery_values) / 3600.0
    denom_time = total_hours + total_recovery_hours
    downtime_ratio = (total_recovery_hours / denom_time) if denom_time > 0 else 0.0

    summary = FleetMetrics(
        robot_count=len(robot_ids),
        shift_count=len(shift_list),
        total_autonomy_hours=round(total_hours, 4),
        total_distance_km=round(total_distance, 4),
        total_tasks_completed=total_tasks,
        total_incidents=total_incidents,
        total_disengagements=total_disengagements,
        intervention_rate_per_hour=_round_opt(
            (total_incidents / total_hours) if total_hours > 0 else None
        ),
        intervention_rate_per_100_tasks=_round_opt(
            ((total_incidents / total_tasks) * 100.0) if total_tasks > 0 else None
        ),
        disengagements_per_100_km=_round_opt(
            ((total_disengagements / total_distance) * 100.0) if total_distance > 0 else None
        ),
        mtbd_hours=_round_opt(
            (total_hours / total_disengagements) if total_disengagements > 0 else None
        ),
        mtbd_km=_round_opt(
            (total_distance / total_disengagements) if total_disengagements > 0 else None
        ),
        mtbd_censored=(total_disengagements == 0),
        inter_arrival_mtbd_hours=_round_opt(
            (sum(inter_arrival_gaps_hours) / len(inter_arrival_gaps_hours))
            if inter_arrival_gaps_hours
            else None
        ),
        mean_recovery_seconds=round(
            (sum(recovery_values) / total_incidents) if total_incidents > 0 else 0.0, 2
        ),
        p95_recovery_seconds=round(_nearest_rank_percentile(recovery_values, 95.0), 2),
        downtime_ratio=round(downtime_ratio, 6),
    )

    cause_counts: dict[str, int] = {}
    severity_counts: dict[str, int] = {}
    for inc in incident_list:
        cause_counts[inc.cause] = cause_counts.get(inc.cause, 0) + 1
        severity_counts[inc.severity] = severity_counts.get(inc.severity, 0) + 1

    by_cause = dict(sorted(cause_counts.items()))
    by_severity = dict(sorted(severity_counts.items()))

    normalized_incidents = tuple(
        {
            "incident_id": inc.incident_id,
            "robot_id": inc.robot_id,
            "timestamp_utc": inc.parsed_timestamp().isoformat().replace("+00:00", "Z"),
            "severity": inc.severity,
            "cause": inc.cause,
            "disengagement": inc.disengagement,
            "recovery_seconds": round(inc.recovery_seconds, 2),
            "sensor_digest": inc.sensor_digest,
            "notes": inc.notes,
        }
        for inc in incident_list
    )

    body_without_hash = {
        "schema_version": SCHEMA_VERSION,
        "fleet_id": fleet_id.strip(),
        "summary": asdict(summary),
        "by_robot": {
            rid: {**asdict(m), "sites": list(m.sites)} for rid, m in by_robot.items()
        },
        "by_cause": by_cause,
        "by_severity": by_severity,
        "hotspot_robots": list(hotspot_robots),
        "incidents": list(normalized_incidents),
    }
    digest = _compute_payload_sha256(body_without_hash)

    return IncidentBundle(
        schema_version=SCHEMA_VERSION,
        fleet_id=fleet_id.strip(),
        summary=summary,
        by_robot=by_robot,
        by_cause=by_cause,
        by_severity=by_severity,
        hotspot_robots=hotspot_robots,
        incidents=normalized_incidents,
        content_sha256=digest,
    )


def compress_bundle(bundle: IncidentBundle, *, level: int = 9) -> bytes:
    """Serialize and zlib-compress an IncidentBundle into a compact binary payload."""
    raw = _canonical_json_bytes(bundle.to_dict())
    return zlib.compress(raw, level=level)


def unpack_bundle(payload: bytes) -> IncidentBundle:
    """Decompress, parse, and verify a binary bundle produced by compress_bundle."""
    try:
        raw = zlib.decompress(payload)
    except zlib.error as exc:
        raise BundleIntegrityError("Failed to decompress incident bundle payload") from exc

    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BundleIntegrityError("Bundle payload is not valid UTF-8 JSON") from exc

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


def build_demo_dataset() -> tuple[str, list[ShiftTelemetry], list[IncidentEvent]]:
    """Return a deterministic sample fleet dataset for demonstrations and smoke tests."""
    shifts = [
        ShiftTelemetry(
            robot_id="amr-01",
            site_id="wh-east",
            autonomy_hours=8.0,
            distance_km=24.5,
            tasks_completed=120,
            software_version="v2.4.1",
        ),
        ShiftTelemetry(
            robot_id="amr-02",
            site_id="wh-east",
            autonomy_hours=7.5,
            distance_km=21.0,
            tasks_completed=105,
            software_version="v2.4.1",
        ),
        ShiftTelemetry(
            robot_id="amr-03",
            site_id="wh-west",
            autonomy_hours=6.5,
            distance_km=18.5,
            tasks_completed=95,
            software_version="v2.4.0",
        ),
    ]
    incidents = [
        IncidentEvent(
            incident_id="inc-101",
            robot_id="amr-01",
            timestamp_utc="2026-05-01T09:15:00Z",
            severity="minor",
            cause="perception_occlusion",
            disengagement=True,
            recovery_seconds=42.0,
            sensor_digest="sha256:aaa111",
            notes="Shrink-wrap glare on aisle 4 pallet.",
        ),
        IncidentEvent(
            incident_id="inc-102",
            robot_id="amr-01",
            timestamp_utc="2026-05-01T13:45:00Z",
            severity="info",
            cause="operator_override",
            disengagement=False,
            recovery_seconds=18.0,
            sensor_digest="sha256:bbb222",
            notes="Manual pause for floor sweep.",
        ),
        IncidentEvent(
            incident_id="inc-103",
            robot_id="amr-03",
            timestamp_utc="2026-05-01T10:00:00Z",
            severity="major",
            cause="planner_deadlock",
            disengagement=True,
            recovery_seconds=135.0,
            sensor_digest="sha256:ccc333",
            notes="Two-way narrow dock choke point.",
        ),
        IncidentEvent(
            incident_id="inc-104",
            robot_id="amr-03",
            timestamp_utc="2026-05-01T11:30:00Z",
            severity="major",
            cause="planner_deadlock",
            disengagement=True,
            recovery_seconds=95.0,
            sensor_digest="sha256:ddd444",
            notes="Repeated choke point oscillation.",
        ),
        IncidentEvent(
            incident_id="inc-105",
            robot_id="amr-03",
            timestamp_utc="2026-05-01T14:00:00Z",
            severity="critical",
            cause="comms_drop",
            disengagement=True,
            recovery_seconds=210.0,
            sensor_digest="sha256:eee555",
            notes="Wi-Fi roaming timeout near cold storage.",
        ),
    ]
    return "warehouse-alpha", shifts, incidents
