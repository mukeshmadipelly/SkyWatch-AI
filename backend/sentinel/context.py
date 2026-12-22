"""M04: Context reduction — track continuity, gate crossings, repeat visits, and access resolution."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .models import (
    CONTINUITY_MAX_MS,
    DEPARTURE_ALLOWANCE_MS,
    ON_SITE_ZONES,
    REPEAT_ENTRY_WINDOW_MS,
    RESTRICTED_ZONES,
    VEHICLE_TYPES,
    AccessAssessment,
    AccessStatus,
    GateSide,
    JoinedFrame,
    Motion,
    NormalizedDetection,
    ObjectType,
    VisitFact,
    VisitFactKind,
    VisitRecord,
    ZONE_MAP,
)


@dataclass
class TrackState:
    track_id: str
    segment_id: str
    object_type: str
    color: str | None
    subject_ref: str | None
    first_seen_at_ms: int
    last_seen_at_ms: int
    last_zone: str | None
    last_gate_side: str = GateSide.unknown.value
    last_gate_side_at_ms: int | None = None
    last_gate_frame_id: str | None = None
    last_gate_detection_id: str | None = None
    continuity_broken: bool = False
    # Pending dwell states
    s01_start_at_ms: int | None = None
    s01_start_frame_id: str | None = None
    s01_start_detection_id: str | None = None
    s01_last_at_ms: int | None = None
    h01_start_at_ms: int | None = None
    h01_start_frame_id: str | None = None
    h01_start_detection_id: str | None = None
    h01_last_at_ms: int | None = None
    h05_start_at_ms: int | None = None
    h05_start_frame_id: str | None = None
    h05_start_detection_id: str | None = None
    h05_last_at_ms: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TrackState":
        return cls(**data)


@dataclass
class ActiveBinding:
    visit_id: str
    fact_id: str
    subject_ref: str
    start_at_ms: int
    end_at_ms: int
    approved_zones: list[str]

    def to_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ActiveBinding":
        return cls(**data)


@dataclass
class DerivedEvent:
    event_id: str
    kind: str  # sighting, entry, exit, check_in, check_out, cancel, zone_change, rule_episode
    zone: str | None
    track_id: str | None
    subject_ref: str | None
    started_at_ms: int
    triggered_at_ms: int
    last_supported_at_ms: int
    ended_at_ms: int | None
    end_reason: str | None
    summary: str
    tags: list[str] = field(default_factory=list)
    access_status: str | None = None
    evidence: list[dict[str, Any]] = field(default_factory=list)
    object_type: str | None = None
    color: str | None = None


@dataclass
class CrossingRecord:
    event_id: str
    direction: str  # "entry" or "exit"
    at_ms: int
    zone: str
    track_id: str
    subject_ref: str | None
    detection: NormalizedDetection
    frame_id: str
    prior_frame_id: str
    prior_detection_id: str
    prior_at_ms: int
    access: AccessAssessment
    recent_entry_event_ids: list[str] = field(default_factory=list)
    prior_entry_count_in_window: int = 0
    new_entry_count_in_window: int = 0


@dataclass
class ContextState:
    tracks: dict[str, TrackState] = field(default_factory=dict)
    open_bindings_by_subject: dict[str, ActiveBinding] = field(default_factory=dict)
    open_bindings_by_visit: dict[str, str] = field(default_factory=dict)
    recent_entries_by_subject: dict[str, list[dict[str, Any]]] = field(default_factory=dict)
    event_seq: int = 0
    last_frame_at_ms: int | None = None
    last_frame_id: str | None = None
    last_telemetry_at_ms: int | None = None
    last_telemetry_id: str | None = None
    active_segment_id: str | None = None
    active_patrol_id: str | None = None
    window_start_ms: int | None = None
    active_video_gap_start_ms: int | None = None
    active_video_gap_id: str | None = None
    active_telemetry_gap_start_ms: int | None = None
    active_telemetry_gap_id: str | None = None
    gap_seq: int = 0

    def next_event_id(self) -> str:
        self.event_seq += 1
        return f"EV{self.event_seq:05d}"

    def next_gap_id(self) -> str:
        self.gap_seq += 1
        return f"GAP{self.gap_seq:04d}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "tracks": {k: v.to_dict() for k, v in self.tracks.items()},
            "open_bindings_by_subject": {k: v.to_dict() for k, v in self.open_bindings_by_subject.items()},
            "open_bindings_by_visit": dict(self.open_bindings_by_visit),
            "recent_entries_by_subject": {k: list(v) for k, v in self.recent_entries_by_subject.items()},
            "event_seq": self.event_seq,
            "last_frame_at_ms": self.last_frame_at_ms,
            "last_frame_id": self.last_frame_id,
            "last_telemetry_at_ms": self.last_telemetry_at_ms,
            "last_telemetry_id": self.last_telemetry_id,
            "active_segment_id": self.active_segment_id,
            "active_patrol_id": self.active_patrol_id,
            "window_start_ms": self.window_start_ms,
            "active_video_gap_start_ms": self.active_video_gap_start_ms,
            "active_video_gap_id": self.active_video_gap_id,
            "active_telemetry_gap_start_ms": self.active_telemetry_gap_start_ms,
            "active_telemetry_gap_id": self.active_telemetry_gap_id,
            "gap_seq": self.gap_seq,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ContextState":
        return cls(
            tracks={k: TrackState.from_dict(v) for k, v in data.get("tracks", {}).items()},
            open_bindings_by_subject={k: ActiveBinding.from_dict(v) for k, v in data.get("open_bindings_by_subject", {}).items()},
            open_bindings_by_visit=dict(data.get("open_bindings_by_visit", {})),
            recent_entries_by_subject={k: list(v) for k, v in data.get("recent_entries_by_subject", {}).items()},
            event_seq=data.get("event_seq", 0),
            last_frame_at_ms=data.get("last_frame_at_ms"),
            last_frame_id=data.get("last_frame_id"),
            last_telemetry_at_ms=data.get("last_telemetry_at_ms"),
            last_telemetry_id=data.get("last_telemetry_id"),
            active_segment_id=data.get("active_segment_id"),
            active_patrol_id=data.get("active_patrol_id"),
            window_start_ms=data.get("window_start_ms"),
            active_video_gap_start_ms=data.get("active_video_gap_start_ms"),
            active_video_gap_id=data.get("active_video_gap_id"),
            active_telemetry_gap_start_ms=data.get("active_telemetry_gap_start_ms"),
            active_telemetry_gap_id=data.get("active_telemetry_gap_id"),
            gap_seq=data.get("gap_seq", 0),
        )


def apply_visit_fact(
    state: ContextState,
    fact: VisitFact,
    visits_by_id: dict[str, VisitRecord],
) -> DerivedEvent | None:
    visit = visits_by_id.get(fact.visit_id)
    if visit is None:
        return None
    if fact.kind == VisitFactKind.check_in:
        if not fact.subject_ref:
            return None
        # Reject overlapping open bindings or outside [start, end)
        if fact.visit_id in state.open_bindings_by_visit:
            return None
        if fact.subject_ref in state.open_bindings_by_subject:
            return None
        if not (visit.start_at_ms <= fact.at_ms < visit.end_at_ms):
            return None
        binding = ActiveBinding(
            visit_id=visit.visit_id,
            fact_id=fact.fact_id,
            subject_ref=fact.subject_ref,
            start_at_ms=visit.start_at_ms,
            end_at_ms=visit.end_at_ms,
            approved_zones=list(visit.approved_zones),
        )
        state.open_bindings_by_subject[fact.subject_ref] = binding
        state.open_bindings_by_visit[visit.visit_id] = fact.subject_ref
        return DerivedEvent(
            event_id=state.next_event_id(),
            kind="check_in",
            zone="Z01",
            track_id=None,
            subject_ref=fact.subject_ref,
            started_at_ms=fact.at_ms,
            triggered_at_ms=fact.at_ms,
            last_supported_at_ms=fact.at_ms,
            ended_at_ms=fact.at_ms,
            end_reason="recorded",
            summary=f"Visit {visit.visit_id} ({visit.purpose}) checked in for {fact.subject_ref}.",
            tags=["normal_activity"],
            access_status=AccessStatus.allowed.value,
            evidence=[{"role": "trigger", "target_type": "visit_fact", "target_id": fact.fact_id, "at_ms": fact.at_ms}],
        )
    else:
        # check_out or cancel closes binding immediately
        subj = state.open_bindings_by_visit.pop(fact.visit_id, None) or fact.subject_ref
        if subj and subj in state.open_bindings_by_subject:
            state.open_bindings_by_subject.pop(subj, None)
        kind_str = fact.kind.value
        return DerivedEvent(
            event_id=state.next_event_id(),
            kind=kind_str,
            zone="Z01",
            track_id=None,
            subject_ref=subj,
            started_at_ms=fact.at_ms,
            triggered_at_ms=fact.at_ms,
            last_supported_at_ms=fact.at_ms,
            ended_at_ms=fact.at_ms,
            end_reason="recorded",
            summary=f"Visit {visit.visit_id} {kind_str.replace('_', ' ')} recorded.",
            tags=["normal_activity"],
            evidence=[{"role": "trigger", "target_type": "visit_fact", "target_id": fact.fact_id, "at_ms": fact.at_ms}],
        )


def resolve_access(
    state: ContextState,
    det: NormalizedDetection,
    at_ms: int,
) -> AccessAssessment:
    """Resolve access priority order per section 6.1."""
    if det.object_type not in ({ObjectType.person} | VEHICLE_TYPES):
        return AccessAssessment(
            detection_id=det.detection_id,
            subject_ref=det.subject_ref,
            status=AccessStatus.not_required,
            reason_code="non_subject_object",
        )

    zone = det.object_zone
    if zone is None:
        return AccessAssessment(
            detection_id=det.detection_id,
            subject_ref=det.subject_ref,
            status=AccessStatus.unknown,
            zone_ok=None,
            time_ok=None,
            reason_code="unknown_object_zone",
        )

    binding = state.open_bindings_by_subject.get(det.subject_ref) if det.subject_ref else None
    is_restricted = zone in RESTRICTED_ZONES

    if binding is not None:
        zone_ok = zone in binding.approved_zones
        time_ok = binding.start_at_ms <= at_ms < (binding.end_at_ms + DEPARTURE_ALLOWANCE_MS)
        if not zone_ok and is_restricted:
            return AccessAssessment(
                detection_id=det.detection_id,
                subject_ref=det.subject_ref,
                visit_id=binding.visit_id,
                binding_fact_id=binding.fact_id,
                status=AccessStatus.out_of_scope,
                zone_ok=False,
                time_ok=time_ok,
                reason_code="restricted_zone_outside_approved",
            )
        if not time_ok:
            return AccessAssessment(
                detection_id=det.detection_id,
                subject_ref=det.subject_ref,
                visit_id=binding.visit_id,
                binding_fact_id=binding.fact_id,
                status=AccessStatus.expired,
                zone_ok=zone_ok,
                time_ok=False,
                reason_code="past_departure_allowance",
            )
        if zone_ok:
            return AccessAssessment(
                detection_id=det.detection_id,
                subject_ref=det.subject_ref,
                visit_id=binding.visit_id,
                binding_fact_id=binding.fact_id,
                status=AccessStatus.allowed,
                zone_ok=True,
                time_ok=True,
                reason_code="verified_binding_in_scope",
            )

    if is_restricted:
        return AccessAssessment(
            detection_id=det.detection_id,
            subject_ref=det.subject_ref,
            status=AccessStatus.unverified,
            zone_ok=False,
            time_ok=None,
            reason_code="no_matching_binding_restricted_zone",
        )

    return AccessAssessment(
        detection_id=det.detection_id,
        subject_ref=det.subject_ref,
        status=AccessStatus.not_required,
        zone_ok=True,
        time_ok=None,
        reason_code="public_zone_no_appointment_required",
    )


def break_visual_continuity(state: ContextState) -> None:
    """Break pending dwell and gate-side continuity on video gap or camera cut."""
    for tr in state.tracks.values():
        tr.continuity_broken = True
        tr.last_gate_side = GateSide.unknown.value
        tr.last_gate_side_at_ms = None
        tr.last_gate_frame_id = None
        tr.last_gate_detection_id = None
        tr.s01_start_at_ms = None
        tr.s01_start_frame_id = None
        tr.s01_start_detection_id = None
        tr.s01_last_at_ms = None
        tr.h01_start_at_ms = None
        tr.h01_start_frame_id = None
        tr.h01_start_detection_id = None
        tr.h01_last_at_ms = None
        tr.h05_start_at_ms = None
        tr.h05_start_frame_id = None
        tr.h05_start_detection_id = None
        tr.h05_last_at_ms = None


def process_frame_context(
    state: ContextState,
    frame: JoinedFrame,
) -> tuple[list[AccessAssessment], list[DerivedEvent], list[CrossingRecord]]:
    """Update tracks, access assessments, sightings, zone changes, and gate crossings."""
    assessments: list[AccessAssessment] = []
    events: list[DerivedEvent] = []
    crossings: list[CrossingRecord] = []

    # Check if there was a video gap (> 2s) since previous frame in this segment
    if (
        state.last_frame_at_ms is not None
        and state.active_segment_id == frame.segment_id
        and (frame.at_ms - state.last_frame_at_ms) > CONTINUITY_MAX_MS
    ):
        break_visual_continuity(state)

    for det in frame.detections:
        acc = resolve_access(state, det, frame.at_ms)
        assessments.append(acc)

        if det.track_id is None:
            # Untracked direct detections cannot accrue dwell time or crossings,
            # but still produce factual sighting events for the activity log.
            zname = ZONE_MAP[det.object_zone].name if det.object_zone in ZONE_MAP else (det.object_zone or "unknown zone")
            tags = ["restricted_zone"] if det.object_zone in RESTRICTED_ZONES else []
            if det.object_type not in (ObjectType.smoke_like, ObjectType.flame_like, ObjectType.obstacle, ObjectType.weapon_like):
                tags.append("normal_activity")
            events.append(
                DerivedEvent(
                    event_id=state.next_event_id(),
                    kind="sighting",
                    zone=det.object_zone,
                    track_id=None,
                    subject_ref=det.subject_ref,
                    started_at_ms=frame.at_ms,
                    triggered_at_ms=frame.at_ms,
                    last_supported_at_ms=frame.at_ms,
                    ended_at_ms=frame.at_ms,
                    end_reason="point",
                    summary=f"{det.source_phrase.capitalize()} detected at {zname} (untracked).",
                    tags=tags,
                    access_status=acc.status.value,
                    evidence=[{
                        "role": "first",
                        "target_type": "frame",
                        "target_id": frame.frame_id,
                        "detection_id": det.detection_id,
                        "at_ms": frame.at_ms,
                    }],
                    object_type=det.object_type.value,
                    color=det.color,
                )
            )
            continue

        tr = state.tracks.get(det.track_id)
        if tr is None:
            tr = TrackState(
                track_id=det.track_id,
                segment_id=frame.segment_id,
                object_type=det.object_type.value,
                color=det.color,
                subject_ref=det.subject_ref,
                first_seen_at_ms=frame.at_ms,
                last_seen_at_ms=frame.at_ms,
                last_zone=det.object_zone,
            )
            state.tracks[det.track_id] = tr
            zname = ZONE_MAP[det.object_zone].name if det.object_zone in ZONE_MAP else (det.object_zone or "unknown")
            tags = ["normal_activity"] if acc.status in (AccessStatus.allowed, AccessStatus.not_required) and det.object_type not in (ObjectType.smoke_like, ObjectType.flame_like, ObjectType.obstacle) else []
            if det.object_zone in RESTRICTED_ZONES:
                tags.append("restricted_zone")
            events.append(
                DerivedEvent(
                    event_id=state.next_event_id(),
                    kind="sighting",
                    zone=det.object_zone,
                    track_id=det.track_id,
                    subject_ref=det.subject_ref,
                    started_at_ms=frame.at_ms,
                    triggered_at_ms=frame.at_ms,
                    last_supported_at_ms=frame.at_ms,
                    ended_at_ms=frame.at_ms,
                    end_reason="point",
                    summary=f"{det.source_phrase.capitalize()} sighted at {zname}.",
                    tags=tags,
                    access_status=acc.status.value,
                    evidence=[{
                        "role": "first",
                        "target_type": "frame",
                        "target_id": frame.frame_id,
                        "detection_id": det.detection_id,
                        "at_ms": frame.at_ms,
                    }],
                    object_type=det.object_type.value,
                    color=det.color,
                )
            )
        else:
            # Check gap on this specific track (> 2000ms resets continuity)
            if (frame.at_ms - tr.last_seen_at_ms) > CONTINUITY_MAX_MS:
                tr.continuity_broken = True
                tr.last_gate_side = GateSide.unknown.value
                tr.last_gate_side_at_ms = None
                tr.s01_start_at_ms = None
                tr.s01_last_at_ms = None
                tr.h01_start_at_ms = None
                tr.h01_last_at_ms = None
            else:
                tr.continuity_broken = False

            if det.subject_ref and not tr.subject_ref:
                tr.subject_ref = det.subject_ref
            # Zone change
            if det.object_zone and tr.last_zone and det.object_zone != tr.last_zone:
                old_name = ZONE_MAP[tr.last_zone].name if tr.last_zone in ZONE_MAP else tr.last_zone
                new_name = ZONE_MAP[det.object_zone].name if det.object_zone in ZONE_MAP else det.object_zone
                events.append(
                    DerivedEvent(
                        event_id=state.next_event_id(),
                        kind="zone_change",
                        zone=det.object_zone,
                        track_id=det.track_id,
                        subject_ref=det.subject_ref,
                        started_at_ms=frame.at_ms,
                        triggered_at_ms=frame.at_ms,
                        last_supported_at_ms=frame.at_ms,
                        ended_at_ms=frame.at_ms,
                        end_reason="point",
                        summary=f"{det.source_phrase.capitalize()} moved from {old_name} to {new_name}.",
                        tags=["normal_activity"] if acc.status in (AccessStatus.allowed, AccessStatus.not_required) else [],
                        access_status=acc.status.value,
                        evidence=[{
                            "role": "trigger",
                            "target_type": "frame",
                            "target_id": frame.frame_id,
                            "detection_id": det.detection_id,
                            "at_ms": frame.at_ms,
                        }],
                        object_type=det.object_type.value,
                        color=det.color,
                    )
                )
            if det.object_zone:
                tr.last_zone = det.object_zone
            tr.last_seen_at_ms = frame.at_ms

        # Gate crossings (Z01 outside <-> inside)
        if det.object_zone == "Z01" and det.gate_side in (GateSide.outside, GateSide.inside):
            prev_side = tr.last_gate_side
            new_side = det.gate_side.value
            if (
                prev_side in (GateSide.outside.value, GateSide.inside.value)
                and prev_side != new_side
                and tr.last_gate_frame_id is not None
                and tr.last_gate_detection_id is not None
                and tr.last_gate_side_at_ms is not None
            ):
                direction = "entry" if (prev_side == "outside" and new_side == "inside") else "exit"
                ev_id = state.next_event_id()
                prior_ids: list[str] = []
                prior_cnt = 0
                new_cnt = 0
                if direction == "entry" and det.object_type in VEHICLE_TYPES and det.subject_ref:
                    q = state.recent_entries_by_subject.get(det.subject_ref, [])
                    cutoff = frame.at_ms - REPEAT_ENTRY_WINDOW_MS
                    q = [e for e in q if e["at_ms"] > cutoff]
                    prior_cnt = len(q)
                    prior_ids = [e["event_id"] for e in q]
                    q.append({"event_id": ev_id, "at_ms": frame.at_ms})
                    state.recent_entries_by_subject[det.subject_ref] = q
                    new_cnt = len(q)

                verb = "entered" if direction == "entry" else "exited"
                tags = ["normal_activity"] if acc.status in (AccessStatus.allowed, AccessStatus.not_required) else []
                ev = DerivedEvent(
                    event_id=ev_id,
                    kind=direction,
                    zone="Z01",
                    track_id=det.track_id,
                    subject_ref=det.subject_ref,
                    started_at_ms=tr.last_gate_side_at_ms,
                    triggered_at_ms=frame.at_ms,
                    last_supported_at_ms=frame.at_ms,
                    ended_at_ms=frame.at_ms,
                    end_reason="point",
                    summary=f"{det.source_phrase.capitalize()} {verb} Main gate.",
                    tags=tags,
                    access_status=acc.status.value,
                    evidence=[
                        {
                            "role": "prior",
                            "target_type": "frame",
                            "target_id": tr.last_gate_frame_id,
                            "detection_id": tr.last_gate_detection_id,
                            "at_ms": tr.last_gate_side_at_ms,
                        },
                        {
                            "role": "trigger",
                            "target_type": "frame",
                            "target_id": frame.frame_id,
                            "detection_id": det.detection_id,
                            "at_ms": frame.at_ms,
                        },
                    ],
                    object_type=det.object_type.value,
                    color=det.color,
                )
                events.append(ev)
                crossings.append(
                    CrossingRecord(
                        event_id=ev_id,
                        direction=direction,
                        at_ms=frame.at_ms,
                        zone="Z01",
                        track_id=det.track_id,
                        subject_ref=det.subject_ref,
                        detection=det,
                        frame_id=frame.frame_id,
                        prior_frame_id=tr.last_gate_frame_id,
                        prior_detection_id=tr.last_gate_detection_id,
                        prior_at_ms=tr.last_gate_side_at_ms,
                        access=acc,
                        recent_entry_event_ids=prior_ids + [ev_id],
                        prior_entry_count_in_window=prior_cnt,
                        new_entry_count_in_window=new_cnt,
                    )
                )
            tr.last_gate_side = new_side
            tr.last_gate_side_at_ms = frame.at_ms
            tr.last_gate_frame_id = frame.frame_id
            tr.last_gate_detection_id = det.detection_id
        elif det.object_zone == "Z01" and det.gate_side == GateSide.unknown:
            tr.last_gate_side = GateSide.unknown.value
            tr.last_gate_side_at_ms = None

    return assessments, events, crossings
