"""M01: Contracts, site ATLAS-01, policy atlas-policy-v1, enums, and domain records."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = 1
SITE_ID = "ATLAS-01"
SITE_VERSION = 1
SITE_NAME = "Atlas Logistics Hub"
DRONE_ID = "DRONE-01"
POLICY_VERSION = "atlas-policy-v1"
SITE_TZ_NAME = "Asia/Kolkata"
SITE_TZ = ZoneInfo(SITE_TZ_NAME)

NORMAL_OPEN_HOUR = 6   # [06:00, 22:00) local
NORMAL_CLOSE_HOUR = 22
CONTINUITY_MAX_MS = 2000
TELEMETRY_VALID_MAX_MS = 2000
DEPARTURE_ALLOWANCE_MS = 15 * 60 * 1000  # 15 minutes
REPEAT_ENTRY_WINDOW_MS = 2 * 60 * 60 * 1000  # 2 hours
LOITER_THRESHOLD_MS = 90 * 1000  # S01: 90 seconds
EXIT_LANE_THRESHOLD_MS = 15 * 1000  # H01: 15 seconds
UNATTENDED_BAG_THRESHOLD_MS = 10 * 1000  # H05: 10 seconds unattended
BATTERY_MEDIUM_PCT = 20.0  # O01: < 20%
BATTERY_CRITICAL_PCT = 10.0  # O02: < 10%
TELEMETRY_OUTAGE_MS = 10 * 1000  # O03: > 10s
VIDEO_OUTAGE_MS = 5 * 1000  # O04: > 5s

MAX_RUN_SPAN_S = 8 * 24 * 3600
MAX_MONITORED_S = 3600
MAX_FRAMES = 10_000


class ObjectType(str, Enum):
    person = "person"
    truck = "truck"
    car = "car"
    motorcycle = "motorcycle"
    package = "package"
    weapon_like = "weapon_like"
    smoke_like = "smoke_like"
    flame_like = "flame_like"
    obstacle = "obstacle"
    other = "other"
    unknown = "unknown"


VEHICLE_TYPES = {ObjectType.truck, ObjectType.car, ObjectType.motorcycle}


class Motion(str, Enum):
    stationary = "stationary"
    walking = "walking"
    moving = "moving"
    climbing = "climbing"
    loading = "loading"
    unloading = "unloading"
    unknown = "unknown"


class GateSide(str, Enum):
    outside = "outside"
    inside = "inside"
    unknown = "unknown"


class AnalysisStatus(str, Enum):
    analysed = "analysed"
    tracked = "tracked"
    not_analysed = "not_analysed"
    failed = "failed"


class TelemetryQuality(str, Enum):
    valid = "valid"
    stale = "stale"
    missing = "missing"


class AccessStatus(str, Enum):
    allowed = "allowed"
    unverified = "unverified"
    out_of_scope = "out_of_scope"
    expired = "expired"
    not_required = "not_required"
    unknown = "unknown"


class ObservationState(str, Enum):
    active = "active"
    ended = "ended"
    unobserved = "unobserved"


class ReviewState(str, Enum):
    new = "new"
    acknowledged = "acknowledged"


class Severity(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


SEVERITY_RANK = {
    Severity.low: 1,
    Severity.medium: 2,
    Severity.high: 3,
    Severity.critical: 4,
}


class RunStatus(str, Enum):
    ready = "ready"
    running = "running"
    paused = "paused"
    completed = "completed"
    failed = "failed"


class VisitFactKind(str, Enum):
    check_in = "check_in"
    check_out = "check_out"
    cancel = "cancel"


class ClockMarkerKind(str, Enum):
    window_start = "window_start"
    tick = "tick"
    window_end = "window_end"
    run_end = "run_end"


class ZoneInfoModel(BaseModel):
    zone_id: str
    name: str
    normal_use: str
    baseline_policy: str
    restricted: bool = False
    x: int
    y: int
    w: int
    h: int


ZONES: list[ZoneInfoModel] = [
    ZoneInfoModel(
        zone_id="Z01", name="Main gate", normal_use="Staff, deliveries, visitor check-in",
        baseline_policy="Entry/exit boundary, after-hours dwell and vehicle checks",
        restricted=False, x=20, y=155, w=110, h=90,
    ),
    ZoneInfoModel(
        zone_id="Z02", name="Parking", normal_use="Employee vehicles",
        baseline_policy="Log presence and movement; parking alone is not suspicious",
        restricted=False, x=150, y=200, w=135, h=85,
    ),
    ZoneInfoModel(
        zone_id="Z03", name="Office exterior", normal_use="Visitors and staff",
        baseline_policy="Observe external approach only",
        restricted=False, x=150, y=95, w=135, h=85,
    ),
    ZoneInfoModel(
        zone_id="Z04", name="Warehouse exterior", normal_use="Workers, inspections",
        baseline_policy="Log movement and visit context",
        restricted=False, x=305, y=95, w=150, h=95,
    ),
    ZoneInfoModel(
        zone_id="Z05", name="Loading bays", normal_use="Loading and unloading",
        baseline_policy="Emergency exit lane monitored separately from ordinary loading space",
        restricted=False, x=305, y=205, w=150, h=80,
    ),
    ZoneInfoModel(
        zone_id="Z06", name="Restricted storage yard", normal_use="Approved workers",
        baseline_policy="Restricted access (S04/S09)",
        restricted=True, x=475, y=95, w=125, h=95,
    ),
    ZoneInfoModel(
        zone_id="Z07", name="Electrical & utility", normal_use="Approved maintenance",
        baseline_policy="Restricted access and smoke/fire review",
        restricted=True, x=475, y=205, w=125, h=80,
    ),
    ZoneInfoModel(
        zone_id="Z08", name="Drone dock", normal_use="Charging and approved service",
        baseline_policy="Restricted access and landing-pad obstruction (H04)",
        restricted=True, x=20, y=35, w=130, h=80,
    ),
    ZoneInfoModel(
        zone_id="Z09", name="Perimeter", normal_use="Patrols",
        baseline_policy="Log sightings; proximity alone does not prove a crossing",
        restricted=False, x=170, y=25, w=430, h=52,
    ),
]

ZONE_MAP: dict[str, ZoneInfoModel] = {z.zone_id: z for z in ZONES}
RESTRICTED_ZONES = {z.zone_id for z in ZONES if z.restricted}
ON_SITE_ZONES = {"Z02", "Z03", "Z04", "Z05", "Z06", "Z07", "Z08"}


class PolicyRuleSpec(BaseModel):
    rule_id: str
    family: str
    title: str
    condition: str
    category: str
    severity: Severity
    recommendation_code: str
    recommendation: str
    threshold_value: float | None = None
    threshold_unit: str | None = None


POLICY_RULES: list[PolicyRuleSpec] = [
    PolicyRuleSpec(
        rule_id="S01", family="dwell_gate", title="After-hours gate dwell",
        condition="Same stationary person in Z01 after hours, no verified in-scope exception, continuous span >= 90 s",
        category="suspicious", severity=Severity.high,
        recommendation_code="review_gate_sequence",
        recommendation="Review the gate sequence and verify expected presence",
        threshold_value=90, threshold_unit="s",
    ),
    PolicyRuleSpec(
        rule_id="S03", family="repeat_entry", title="Repeat vehicle entry",
        condition="New vehicle entry raises a verified asset's distinct entry count to >= 3 in (t - 2 h, t]",
        category="suspicious", severity=Severity.medium,
        recommendation_code="review_linked_crossings",
        recommendation="Review the linked crossings and delivery schedule",
        threshold_value=3, threshold_unit="entries_per_2h",
    ),
    PolicyRuleSpec(
        rule_id="S04", family="access", title="Unverified restricted-zone presence",
        condition="Direct person or vehicle observation in Z06, Z07 or Z08 with unverified access",
        category="suspicious", severity=Severity.high,
        recommendation_code="check_access_record",
        recommendation="Check the access record with site security",
    ),
    PolicyRuleSpec(
        rule_id="S05", family="after_hours_entry", title="After-hours vehicle entry",
        condition="Vehicle entry outside operating hours [06:00, 22:00) without a matching active gate permission",
        category="suspicious", severity=Severity.medium,
        recommendation_code="verify_delivery_auth",
        recommendation="Verify after-hours delivery authorization",
    ),
    PolicyRuleSpec(
        rule_id="S06", family="access", title="Visitor overstay",
        condition="Checked-in visitor directly observed on site at or after visit.end + 15 min",
        category="suspicious", severity=Severity.medium,
        recommendation_code="verify_work_order_exit",
        recommendation="Verify the work order or exit status",
        threshold_value=15, threshold_unit="min_grace",
    ),
    PolicyRuleSpec(
        rule_id="S09", family="access", title="Out-of-scope restricted entry",
        condition="Subject with an open check-in directly observed in a restricted zone outside approved zones",
        category="suspicious", severity=Severity.high,
        recommendation_code="compare_approved_zones",
        recommendation="Compare approved and observed zones before escalation",
    ),
    PolicyRuleSpec(
        rule_id="H01", family="exit_lane", title="Emergency exit-lane obstruction",
        condition="Same stationary vehicle occupying the Z05 exit lane for >= 15 s",
        category="hazardous", severity=Severity.high,
        recommendation_code="verify_emergency_access",
        recommendation="Ask the site team to verify emergency access",
        threshold_value=15, threshold_unit="s",
    ),
    PolicyRuleSpec(
        rule_id="H04", family="dock_obstruction", title="Drone dock pad obstruction",
        condition="Person, vehicle, package or obstacle directly occupying dock_pad in Z08",
        category="hazardous", severity=Severity.high,
        recommendation_code="inspect_dock_pad",
        recommendation="Flag the dock for operator inspection before use",
    ),
    PolicyRuleSpec(
        rule_id="E01", family="emergency", title="Flame-like cue detected",
        condition="Direct flame-like cue in a monitored scene",
        category="emergency", severity=Severity.critical,
        recommendation_code="verify_emergency_procedure",
        recommendation="Immediately notify the operator to verify and follow the property emergency procedure",
    ),
    PolicyRuleSpec(
        rule_id="E02", family="emergency", title="Smoke-like cue detected",
        condition="Direct smoke-like cue in a monitored scene",
        category="emergency", severity=Severity.critical,
        recommendation_code="verify_emergency_procedure",
        recommendation="Immediately notify the operator to verify and follow the property emergency procedure",
    ),
    PolicyRuleSpec(
        rule_id="O01", family="battery", title="Low battery warning",
        condition="Valid battery sample < 20% (and >= 10%)",
        category="operational", severity=Severity.medium,
        recommendation_code="review_battery_readiness",
        recommendation="Review battery and return-to-dock readiness with the operator",
        threshold_value=20, threshold_unit="pct",
    ),
    PolicyRuleSpec(
        rule_id="O02", family="battery", title="Critical battery warning",
        condition="Valid battery sample < 10%",
        category="operational", severity=Severity.critical,
        recommendation_code="review_battery_readiness",
        recommendation="Review battery and return-to-dock readiness with the operator",
        threshold_value=10, threshold_unit="pct",
    ),
    PolicyRuleSpec(
        rule_id="O03", family="telemetry_outage", title="Telemetry link loss",
        condition="Time since last valid telemetry or window start > 10 s on a monitoring tick",
        category="operational", severity=Severity.high,
        recommendation_code="check_data_link",
        recommendation="Display degraded telemetry and check the data link",
        threshold_value=10, threshold_unit="s",
    ),
    PolicyRuleSpec(
        rule_id="O04", family="video_outage", title="Video feed loss",
        condition="Time since last frame or window start > 5 s on a monitoring tick",
        category="operational", severity=Severity.high,
        recommendation_code="verify_video_feed",
        recommendation="Flag visual coverage loss and verify the video feed",
        threshold_value=5, threshold_unit="s",
    ),
    PolicyRuleSpec(
        rule_id="S10", family="perimeter_breach", title="Perimeter wall/fence jump",
        condition="Person directly observed climbing or jumping over perimeter wall/fence",
        category="suspicious", severity=Severity.high,
        recommendation_code="review_perimeter_breach",
        recommendation="Immediately review perimeter sequence and verify unauthorized entry",
    ),
    PolicyRuleSpec(
        rule_id="E03", family="weapon_alert", title="Weapon-like object detected",
        condition="Direct observation of a harmful/weapon-like object (e.g. knife, crowbar, blade) held by a person",
        category="emergency", severity=Severity.critical,
        recommendation_code="verify_weapon_emergency",
        recommendation="Immediately alert security personnel and follow site emergency protocol; do not approach",
    ),
    PolicyRuleSpec(
        rule_id="H05", family="unattended_bag", title="Unattended bag / package",
        condition="Same stationary bag or package left unattended without a person present for >= 10 s",
        category="hazardous", severity=Severity.high,
        recommendation_code="inspect_unattended_bag",
        recommendation="Keep distance and notify site security to inspect the unattended item",
        threshold_value=10, threshold_unit="s",
    ),
]

POLICY_RULE_MAP: dict[str, PolicyRuleSpec] = {r.rule_id: r for r in POLICY_RULES}


class VisitDefinition(BaseModel):
    visit_id: str
    purpose: str
    subject_kind: Literal["person", "vehicle"]
    start_hhmm: str
    end_hhmm: str
    approved_zones: list[str]
    default_subject_ref: str


DEFAULT_VISITS: list[VisitDefinition] = [
    VisitDefinition(
        visit_id="VIS-001", purpose="Electrical technician", subject_kind="person",
        start_hhmm="10:00", end_hhmm="11:00", approved_zones=["Z01", "Z07"],
        default_subject_ref="SUBJ-TECH-01",
    ),
    VisitDefinition(
        visit_id="VIS-002", purpose="Delivery", subject_kind="vehicle",
        start_hhmm="11:00", end_hhmm="12:00", approved_zones=["Z01", "Z05"],
        default_subject_ref="VEH-DELIV-01",
    ),
    VisitDefinition(
        visit_id="VIS-003", purpose="Equipment inspection", subject_kind="person",
        start_hhmm="14:00", end_hhmm="15:00", approved_zones=["Z01", "Z04"],
        default_subject_ref="SUBJ-INSP-01",
    ),
    VisitDefinition(
        visit_id="VIS-004", purpose="Dock maintenance", subject_kind="person",
        start_hhmm="16:00", end_hhmm="17:00", approved_zones=["Z01", "Z08"],
        default_subject_ref="SUBJ-DOCK-01",
    ),
]


class VisitRecord(BaseModel):
    visit_id: str
    purpose: str
    subject_kind: Literal["person", "vehicle"]
    start_at_ms: int
    end_at_ms: int
    approved_zones: list[str]
    default_subject_ref: str


class VisitFact(BaseModel):
    fact_id: str
    visit_id: str
    at_ms: int
    kind: VisitFactKind
    subject_ref: str | None = None
    source_seq: int


class TelemetrySample(BaseModel):
    telemetry_id: str
    patrol_id: str
    at_ms: int
    drone_id: str = DRONE_ID
    battery_pct: float = Field(ge=0.0, le=100.0)
    altitude_m: float = Field(ge=0.0)
    speed_mps: float = Field(ge=0.0)
    flight_state: str
    heading_deg: float | None = Field(default=None, ge=0.0, lt=360.0)
    camera_pitch_deg: float | None = None
    signal_pct: float | None = Field(default=None, ge=0.0, le=100.0)
    latitude: float | None = None
    longitude: float | None = None
    source_seq: int


class SimObservation(BaseModel):
    track_local: str | None = None
    phrase: str
    motion: Motion = Motion.unknown
    object_zone: str | None = None
    gate_side: GateSide = GateSide.unknown
    feature: str | None = None
    subject_ref: str | None = None
    bbox: list[float] | None = None
    score: float | None = Field(default=None, ge=0.0, le=1.0)


class FrameInput(BaseModel):
    frame_id: str
    patrol_id: str
    segment_id: str
    frame_no: int = Field(ge=0)
    at_ms: int
    camera_zone: str | None = None
    source: Literal["simulation", "recorded"] = "simulation"
    observations: list[SimObservation] = Field(default_factory=list)
    media_ref: str | None = None
    media_offset_ms: int | None = None
    covered_features: list[str] = Field(default_factory=list)
    analysis_status: AnalysisStatus = AnalysisStatus.analysed
    source_seq: int


class ClockMarker(BaseModel):
    at_ms: int
    kind: ClockMarkerKind
    patrol_id: str
    segment_id: str
    window_start_ms: int | None = None
    window_end_ms: int | None = None


class PatrolWindow(BaseModel):
    patrol_id: str
    segment_id: str
    label: str
    start_at_ms: int
    end_at_ms: int  # exclusive


class SourceBatch(BaseModel):
    run_id: str
    patrol_id: str
    segment_id: str
    at_ms: int
    visit_facts: list[VisitFact] = Field(default_factory=list)
    telemetry_samples: list[TelemetrySample] = Field(default_factory=list)
    frames: list[FrameInput] = Field(default_factory=list)
    clock_markers: list[ClockMarker] = Field(default_factory=list)
    next_cursor: int


class NormalizedDetection(BaseModel):
    detection_id: str
    frame_id: str
    track_id: str | None = None
    subject_ref: str | None = None
    source_phrase: str
    object_type: ObjectType
    color: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    motion: Motion
    object_zone: str | None = None
    zone_source: Literal["script", "calibrated", "annotation", "unknown"] = "script"
    gate_side: GateSide = GateSide.unknown
    feature: str | None = None
    bbox: list[float] | None = None
    score: float | None = None
    origin: Literal["script", "detector", "prediction"] = "script"


class JoinedTelemetry(BaseModel):
    telemetry_id: str | None = None
    quality: TelemetryQuality
    age_ms: int | None = None
    sample_at_ms: int | None = None
    battery_pct: float | None = None
    altitude_m: float | None = None
    speed_mps: float | None = None
    heading_deg: float | None = None
    signal_pct: float | None = None
    flight_state: str | None = None


class JoinedFrame(BaseModel):
    schema_version: int = SCHEMA_VERSION
    run_id: str
    patrol_id: str
    segment_id: str
    frame_id: str
    frame_no: int
    at_ms: int
    drone_id: str = DRONE_ID
    source: Literal["simulation", "recorded"] = "simulation"
    camera_zone: str | None = None
    media_ref: str | None = None
    media_offset_ms: int | None = None
    covered_features: list[str] = Field(default_factory=list)
    analysis_status: AnalysisStatus = AnalysisStatus.analysed
    description: str
    telemetry: JoinedTelemetry
    detections: list[NormalizedDetection] = Field(default_factory=list)


class AccessAssessment(BaseModel):
    detection_id: str
    subject_ref: str | None = None
    visit_id: str | None = None
    binding_fact_id: str | None = None
    status: AccessStatus
    zone_ok: bool | None = None
    time_ok: bool | None = None
    reason_code: str


class CreateRunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Literal["simulation", "recorded"] = "simulation"
    template_id: Literal[
        "warehouse_day",
        "warehouse_week",
        "gate_wait",
        "vehicle_visits",
        "service_visit",
        "safety",
        "drone_health",
        "recorded_gate_demo",
        "recorded_perimeter_crime",
    ] = "warehouse_day"
    start_at: str | None = None  # ISO UTC with Z; optional default per template
    seed: int = Field(default=17, ge=0, le=999999)
    parameters: dict[str, Any] = Field(default_factory=dict)


class ControlRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["play", "pause", "set_speed"]
    speed: Literal[1, 10, 30] | None = None


class AcknowledgeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    change_id: str = Field(min_length=1, max_length=128)


class QuestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=500)
    prior_answer_id: str | None = None


class SummaryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    scope: Literal["current_run"] = "current_run"


def ms_to_iso_z(ms: int | None) -> str | None:
    if ms is None:
        return None
    dt = datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc)
    return dt.strftime("%Y-%m-%dT%H:%M:%S.") + f"{ms % 1000:03d}Z"


def iso_to_ms(value: str) -> int:
    s = value.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        raise ValueError("Timestamp must include timezone (UTC Z)")
    return int(round(dt.timestamp() * 1000))


def ms_to_local_str(ms: int | None, with_date: bool = True) -> str | None:
    if ms is None:
        return None
    dt = datetime.fromtimestamp(ms / 1000.0, tz=SITE_TZ)
    if with_date:
        return dt.strftime("%Y-%m-%d %H:%M:%S IST")
    return dt.strftime("%H:%M:%S IST")


def is_after_hours(ms: int) -> bool:
    """True when local site time is outside [06:00, 22:00)."""
    dt = datetime.fromtimestamp(ms / 1000.0, tz=SITE_TZ)
    return dt.hour < NORMAL_OPEN_HOUR or dt.hour >= NORMAL_CLOSE_HOUR


def local_day_bounds_ms(date_str: str) -> tuple[int, int]:
    """Return [start_ms, end_ms) UTC epoch ms for a YYYY-MM-DD local date."""
    parts = [int(p) for p in date_str.split("-")]
    start_local = datetime(parts[0], parts[1], parts[2], 0, 0, 0, tzinfo=SITE_TZ)
    from datetime import timedelta

    end_local = start_local + timedelta(days=1)
    return int(start_local.timestamp() * 1000), int(end_local.timestamp() * 1000)


def local_hhmm_to_ms(date_str: str, hhmm: str) -> int:
    parts = [int(p) for p in date_str.split("-")]
    hh, mm = [int(p) for p in hhmm.split(":")]
    dt = datetime(parts[0], parts[1], parts[2], hh, mm, 0, tzinfo=SITE_TZ)
    return int(dt.timestamp() * 1000)


def current_local_date_str(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000.0, tz=SITE_TZ).strftime("%Y-%m-%d")
