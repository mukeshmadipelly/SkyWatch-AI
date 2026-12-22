"""M05: Deterministic policy engine for atlas-policy-v1 (14 rules) and incident lifecycle."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .context import ContextState, CrossingRecord, DerivedEvent, TrackState, break_visual_continuity
from .models import (
    BATTERY_CRITICAL_PCT,
    BATTERY_MEDIUM_PCT,
    CONTINUITY_MAX_MS,
    EXIT_LANE_THRESHOLD_MS,
    LOITER_THRESHOLD_MS,
    ON_SITE_ZONES,
    POLICY_RULE_MAP,
    POLICY_VERSION,
    RESTRICTED_ZONES,
    SEVERITY_RANK,
    TELEMETRY_OUTAGE_MS,
    UNATTENDED_BAG_THRESHOLD_MS,
    VEHICLE_TYPES,
    VIDEO_OUTAGE_MS,
    AccessAssessment,
    AccessStatus,
    JoinedFrame,
    Motion,
    ObjectType,
    ObservationState,
    ReviewState,
    Severity,
    TelemetrySample,
    is_after_hours,
)


@dataclass
class ActiveIncident:
    incident_id: str
    event_id: str
    family: str
    scope_key: str
    rule_id: str
    category: str
    zone: str | None
    track_id: str | None
    subject_ref: str | None
    started_at_ms: int
    first_triggered_at_ms: int
    last_supported_at_ms: int
    ended_at_ms: int | None
    current_severity: str
    peak_severity: str
    observation_state: str
    review_state: str
    latest_change_id: str
    latest_alert_change_id: str
    title: str
    reason: str
    recommendation_code: str
    recommendation: str
    measured_value: float | None = None
    threshold_value: float | None = None
    unit: str | None = None
    opening_input_key: str = ""

    def to_dict(self) -> dict[str, Any]:
        return dict(self.__dict__)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ActiveIncident":
        return cls(**data)


@dataclass
class PolicyState:
    active_incidents: dict[str, ActiveIncident] = field(default_factory=dict)  # keyed by f"{family}::{scope_key}"
    incident_seq: int = 0
    change_seq: int = 0

    def next_incident_id(self) -> str:
        self.incident_seq += 1
        return f"INC{self.incident_seq:05d}"

    def next_change_id(self) -> str:
        self.change_seq += 1
        return f"CHG{self.change_seq:05d}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "active_incidents": {k: v.to_dict() for k, v in self.active_incidents.items()},
            "incident_seq": self.incident_seq,
            "change_seq": self.change_seq,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "PolicyState":
        return cls(
            active_incidents={k: ActiveIncident.from_dict(v) for k, v in data.get("active_incidents", {}).items()},
            incident_seq=data.get("incident_seq", 0),
            change_seq=data.get("change_seq", 0),
        )


@dataclass
class PolicyOutput:
    new_events: list[DerivedEvent] = field(default_factory=list)
    opened_incidents: list[tuple[ActiveIncident, dict[str, Any], list[dict[str, Any]]]] = field(default_factory=list)
    updated_incidents: list[tuple[ActiveIncident, dict[str, Any] | None, list[dict[str, Any]]]] = field(default_factory=list)
    alert_changes: list[dict[str, str]] = field(default_factory=list)


def _ep_key(family: str, scope_key: str) -> str:
    return f"{family}::{scope_key}"


def _open_incident(
    ctx: ContextState,
    pstate: PolicyState,
    out: PolicyOutput,
    *,
    rule_id: str,
    scope_key: str,
    zone: str | None,
    track_id: str | None,
    subject_ref: str | None,
    started_at_ms: int,
    triggered_at_ms: int,
    reason: str,
    evidence: list[dict[str, Any]],
    severity_override: Severity | None = None,
    measured_value: float | None = None,
    point_event: bool = False,
    access_status: str | None = None,
    object_type: str | None = None,
    color: str | None = None,
    opening_input_key: str = "",
) -> ActiveIncident:
    rule = POLICY_RULE_MAP[rule_id]
    key = _ep_key(rule.family, scope_key)
    existing = pstate.active_incidents.get(key)
    if existing is not None and not point_event:
        # Update existing active episode in place (no duplicate opening)
        sev = severity_override or rule.severity
        existing.last_supported_at_ms = max(existing.last_supported_at_ms, triggered_at_ms)
        if measured_value is not None:
            existing.measured_value = measured_value
        change: dict[str, Any] | None = None
        if SEVERITY_RANK[sev] > SEVERITY_RANK[Severity(existing.peak_severity)]:
            existing.current_severity = sev.value
            existing.peak_severity = sev.value
            existing.rule_id = rule_id
            existing.title = rule.title
            existing.reason = reason
            existing.recommendation_code = rule.recommendation_code
            existing.recommendation = rule.recommendation
            existing.threshold_value = rule.threshold_value
            existing.unit = rule.threshold_unit
            existing.review_state = ReviewState.new.value
            cid = pstate.next_change_id()
            existing.latest_change_id = cid
            existing.latest_alert_change_id = cid
            change = {
                "change_id": cid,
                "incident_id": existing.incident_id,
                "event_time_ms": triggered_at_ms,
                "change_kind": "escalated",
                "reason": reason,
                "severity": sev.value,
                "actor": "policy",
                "measured_value": measured_value,
            }
            out.alert_changes.append({"incident_id": existing.incident_id, "change_id": cid, "kind": "escalated"})
        elif sev.value != existing.current_severity or rule_id != existing.rule_id:
            existing.current_severity = sev.value
            existing.rule_id = rule_id
            existing.title = rule.title
            existing.reason = reason
            existing.recommendation_code = rule.recommendation_code
            existing.recommendation = rule.recommendation
            existing.threshold_value = rule.threshold_value
            existing.unit = rule.threshold_unit
            cid = pstate.next_change_id()
            existing.latest_change_id = cid
            change = {
                "change_id": cid,
                "incident_id": existing.incident_id,
                "event_time_ms": triggered_at_ms,
                "change_kind": "updated",
                "reason": reason,
                "severity": sev.value,
                "actor": "policy",
                "measured_value": measured_value,
            }
        out.updated_incidents.append((existing, change, evidence))
        return existing

    # New episode opening
    sev = severity_override or rule.severity
    ev_id = ctx.next_event_id()
    inc_id = pstate.next_incident_id()
    cid = pstate.next_change_id()
    obs_state = ObservationState.ended.value if point_event else ObservationState.active.value
    ended_at = triggered_at_ms if point_event else None
    ev = DerivedEvent(
        event_id=ev_id,
        kind="rule_episode",
        zone=zone,
        track_id=track_id,
        subject_ref=subject_ref,
        started_at_ms=started_at_ms,
        triggered_at_ms=triggered_at_ms,
        last_supported_at_ms=triggered_at_ms,
        ended_at_ms=ended_at,
        end_reason="point" if point_event else None,
        summary=reason,
        tags=[rule.category] + (["restricted_zone"] if zone in RESTRICTED_ZONES else []),
        access_status=access_status,
        evidence=evidence,
        object_type=object_type,
        color=color,
    )
    out.new_events.append(ev)

    inc = ActiveIncident(
        incident_id=inc_id,
        event_id=ev_id,
        family=rule.family,
        scope_key=scope_key,
        rule_id=rule_id,
        category=rule.category,
        zone=zone,
        track_id=track_id,
        subject_ref=subject_ref,
        started_at_ms=started_at_ms,
        first_triggered_at_ms=triggered_at_ms,
        last_supported_at_ms=triggered_at_ms,
        ended_at_ms=ended_at,
        current_severity=sev.value,
        peak_severity=sev.value,
        observation_state=obs_state,
        review_state=ReviewState.new.value,
        latest_change_id=cid,
        latest_alert_change_id=cid,
        title=rule.title,
        reason=reason,
        recommendation_code=rule.recommendation_code,
        recommendation=rule.recommendation,
        measured_value=measured_value,
        threshold_value=rule.threshold_value,
        unit=rule.threshold_unit,
        opening_input_key=opening_input_key or f"{rule_id}:{scope_key}:{started_at_ms}",
    )
    if not point_event:
        pstate.active_incidents[key] = inc

    change = {
        "change_id": cid,
        "incident_id": inc_id,
        "event_time_ms": triggered_at_ms,
        "change_kind": "opened",
        "reason": reason,
        "severity": sev.value,
        "actor": "policy",
        "measured_value": measured_value,
    }
    out.opened_incidents.append((inc, change, evidence))
    out.alert_changes.append({"incident_id": inc_id, "change_id": cid, "kind": "opened"})
    return inc


def _close_incident(
    pstate: PolicyState,
    out: PolicyOutput,
    family: str,
    scope_key: str,
    at_ms: int,
    new_obs_state: ObservationState,
    reason: str,
    evidence: list[dict[str, Any]] | None = None,
) -> None:
    key = _ep_key(family, scope_key)
    inc = pstate.active_incidents.pop(key, None)
    if inc is None:
        return
    inc.observation_state = new_obs_state.value
    if new_obs_state == ObservationState.ended:
        inc.ended_at_ms = at_ms
    cid = pstate.next_change_id()
    inc.latest_change_id = cid
    change = {
        "change_id": cid,
        "incident_id": inc.incident_id,
        "event_time_ms": at_ms,
        "change_kind": new_obs_state.value,
        "reason": reason,
        "severity": inc.current_severity,
        "actor": "policy",
        "measured_value": inc.measured_value,
    }
    out.updated_incidents.append((inc, change, evidence or []))


def evaluate_telemetry_policy(
    ctx: ContextState,
    pstate: PolicyState,
    sample: TelemetrySample,
    out: PolicyOutput,
) -> None:
    """Evaluate O01/O02 battery rules and resolve O03 telemetry outage."""
    # Any valid telemetry ends O03 outage
    _close_incident(
        pstate, out, "telemetry_outage", sample.drone_id, sample.at_ms,
        ObservationState.ended,
        f"Telemetry link restored ({sample.telemetry_id}).",
        [{"role": "end", "target_type": "telemetry", "target_id": sample.telemetry_id, "at_ms": sample.at_ms}],
    )

    if sample.battery_pct < BATTERY_CRITICAL_PCT:
        _open_incident(
            ctx, pstate, out,
            rule_id="O02",
            scope_key=sample.drone_id,
            zone=None, track_id=None, subject_ref=sample.drone_id,
            started_at_ms=sample.at_ms, triggered_at_ms=sample.at_ms,
            reason=f"Critical battery level {sample.battery_pct:.1f}% (< {BATTERY_CRITICAL_PCT:.0f}%).",
            evidence=[{"role": "trigger", "target_type": "telemetry", "target_id": sample.telemetry_id, "at_ms": sample.at_ms}],
            severity_override=Severity.critical,
            measured_value=sample.battery_pct,
        )
    elif sample.battery_pct < BATTERY_MEDIUM_PCT:
        _open_incident(
            ctx, pstate, out,
            rule_id="O01",
            scope_key=sample.drone_id,
            zone=None, track_id=None, subject_ref=sample.drone_id,
            started_at_ms=sample.at_ms, triggered_at_ms=sample.at_ms,
            reason=f"Low battery level {sample.battery_pct:.1f}% (< {BATTERY_MEDIUM_PCT:.0f}%).",
            evidence=[{"role": "trigger", "target_type": "telemetry", "target_id": sample.telemetry_id, "at_ms": sample.at_ms}],
            severity_override=Severity.medium,
            measured_value=sample.battery_pct,
        )
    else:
        _close_incident(
            pstate, out, "battery", sample.drone_id, sample.at_ms,
            ObservationState.ended,
            f"Battery recovered to {sample.battery_pct:.1f}% (>= {BATTERY_MEDIUM_PCT:.0f}%).",
            [{"role": "end", "target_type": "telemetry", "target_id": sample.telemetry_id, "at_ms": sample.at_ms}],
        )


def evaluate_frame_policy(
    ctx: ContextState,
    pstate: PolicyState,
    frame: JoinedFrame,
    assessments: list[AccessAssessment],
    crossings: list[CrossingRecord],
    out: PolicyOutput,
) -> None:
    """Evaluate visual rules (S01, S03, S04, S05, S06, S09, H01, H04, E01, E02) and end O04."""
    # Any arriving frame ends O04 outage
    _close_incident(
        pstate, out, "video_outage", frame.drone_id, frame.at_ms,
        ObservationState.ended,
        f"Video feed restored ({frame.frame_id}).",
        [{"role": "end", "target_type": "frame", "target_id": frame.frame_id, "at_ms": frame.at_ms}],
    )

    acc_by_det = {a.detection_id: a for a in assessments}

    # Track explicit clears for dock_pad / exit_lane
    if "dock_pad" in frame.covered_features:
        if not any(d.feature == "dock_pad" and d.object_zone == "Z08" for d in frame.detections):
            _close_incident(
                pstate, out, "dock_obstruction", "Z08:dock_pad", frame.at_ms,
                ObservationState.ended,
                "Dock landing pad observed clear.",
                [{"role": "end", "target_type": "frame", "target_id": frame.frame_id, "at_ms": frame.at_ms}],
            )
    if "exit_lane" in frame.covered_features:
        # Close active exit_lane incidents on Z05 if no stationary vehicle occupies exit_lane
        active_exit_keys = [k for k in list(pstate.active_incidents.keys()) if k.startswith("exit_lane::")]
        if active_exit_keys and not any(
            d.feature == "exit_lane" and d.object_zone == "Z05" and d.motion == Motion.stationary for d in frame.detections
        ):
            for k in active_exit_keys:
                scope = k.split("::", 1)[1]
                _close_incident(
                    pstate, out, "exit_lane", scope, frame.at_ms,
                    ObservationState.ended,
                    "Emergency exit lane observed clear.",
                    [{"role": "end", "target_type": "frame", "target_id": frame.frame_id, "at_ms": frame.at_ms}],
                )
    if "Z07_clear" in frame.covered_features:
        _close_incident(
            pstate, out, "emergency", "Z07", frame.at_ms,
            ObservationState.ended,
            "No smoke or flame cue observed in Z07.",
            [{"role": "end", "target_type": "frame", "target_id": frame.frame_id, "at_ms": frame.at_ms}],
        )

    # Crossings -> S03 & S05 (point events)
    for c in crossings:
        if c.direction != "entry":
            continue
        if c.detection.object_type in VEHICLE_TYPES:
            cross_ev = [
                {"role": "prior", "target_type": "frame", "target_id": c.prior_frame_id, "detection_id": c.prior_detection_id, "at_ms": c.prior_at_ms},
                {"role": "trigger", "target_type": "frame", "target_id": c.frame_id, "detection_id": c.detection.detection_id, "at_ms": c.at_ms},
                {"role": "support", "target_type": "event", "target_id": c.event_id, "at_ms": c.at_ms},
            ]
            # S03: Repeat vehicle entry >= 3 in 2h for verified asset
            if c.subject_ref and c.prior_entry_count_in_window < 3 <= c.new_entry_count_in_window:
                prior_entries = [
                    {"role": "prior", "target_type": "event", "target_id": entry["event_id"], "at_ms": entry["at_ms"]}
                    for entry in ctx.recent_entries_by_subject[c.subject_ref]
                    if entry["event_id"] in c.recent_entry_event_ids[:-1]
                ]
                _open_incident(
                    ctx, pstate, out,
                    rule_id="S03",
                    scope_key=f"{c.subject_ref}:{c.event_id}",
                    zone=c.zone, track_id=c.track_id, subject_ref=c.subject_ref,
                    started_at_ms=c.at_ms, triggered_at_ms=c.at_ms,
                    reason=f"Verified vehicle {c.subject_ref} ({c.detection.source_phrase}) reached {c.new_entry_count_in_window} entries within 2 hours.",
                    evidence=prior_entries + cross_ev,
                    measured_value=float(c.new_entry_count_in_window),
                    point_event=True,
                    object_type=c.detection.object_type.value,
                    color=c.detection.color,
                )
            # S05: After-hours vehicle entry without active allowed gate permission
            if is_after_hours(c.at_ms) and c.access.status != AccessStatus.allowed:
                _open_incident(
                    ctx, pstate, out,
                    rule_id="S05",
                    scope_key=c.event_id,
                    zone=c.zone, track_id=c.track_id, subject_ref=c.subject_ref,
                    started_at_ms=c.at_ms, triggered_at_ms=c.at_ms,
                    reason=f"After-hours vehicle entry ({c.detection.source_phrase}) at Main gate without active permission.",
                    evidence=cross_ev,
                    point_event=True,
                    access_status=c.access.status.value,
                    object_type=c.detection.object_type.value,
                    color=c.detection.color,
                )

    # Per-detection rules
    has_person_in_frame = any(d.object_type == ObjectType.person for d in frame.detections)
    for det in frame.detections:
        acc = acc_by_det[det.detection_id]
        ev_ref = {"role": "trigger", "target_type": "frame", "target_id": frame.frame_id, "detection_id": det.detection_id, "at_ms": frame.at_ms}
        if frame.telemetry.telemetry_id:
            tel_refs = [{"role": "support", "target_type": "telemetry", "target_id": frame.telemetry.telemetry_id, "at_ms": frame.telemetry.sample_at_ms or frame.at_ms}]
        else:
            tel_refs = []

        # Emergency E01 (flame_like) / E02 (smoke_like) — never exempted by visit
        if det.object_type == ObjectType.flame_like:
            em_scope = det.object_zone or frame.segment_id
            _open_incident(
                ctx, pstate, out,
                rule_id="E01", scope_key=em_scope,
                zone=det.object_zone, track_id=det.track_id, subject_ref=det.subject_ref,
                started_at_ms=frame.at_ms, triggered_at_ms=frame.at_ms,
                reason=f"Flame-like cue ({det.source_phrase}) observed in {det.object_zone or 'unknown zone'}.",
                evidence=[ev_ref] + tel_refs,
                severity_override=Severity.critical,
                object_type=det.object_type.value,
            )
        elif det.object_type == ObjectType.smoke_like:
            em_scope = det.object_zone or frame.segment_id
            _open_incident(
                ctx, pstate, out,
                rule_id="E02", scope_key=em_scope,
                zone=det.object_zone, track_id=det.track_id, subject_ref=det.subject_ref,
                started_at_ms=frame.at_ms, triggered_at_ms=frame.at_ms,
                reason=f"Smoke-like cue ({det.source_phrase}) observed in {det.object_zone or 'unknown zone'}.",
                evidence=[ev_ref] + tel_refs,
                severity_override=Severity.critical,
                object_type=det.object_type.value,
            )

        # E03: Weapon-like object / harmful item held
        if det.object_type == ObjectType.weapon_like or det.attributes.get("holding") in ("knife", "crowbar", "blade", "metal rod"):
            held_desc = det.attributes.get("holding") or det.source_phrase
            _open_incident(
                ctx, pstate, out,
                rule_id="E03", scope_key=det.track_id or (det.object_zone or frame.segment_id),
                zone=det.object_zone, track_id=det.track_id, subject_ref=det.subject_ref,
                started_at_ms=frame.at_ms, triggered_at_ms=frame.at_ms,
                reason=f"Harmful/weapon-like object detected ({held_desc}) in {det.object_zone or 'unknown zone'}.",
                evidence=[ev_ref] + tel_refs,
                severity_override=Severity.critical,
                object_type=det.object_type.value,
            )

        # S10: Perimeter wall / fence jump
        if det.object_type == ObjectType.person and (
            det.motion == Motion.climbing or any(k in det.source_phrase.lower() for k in ("jump", "climb"))
        ):
            _open_incident(
                ctx, pstate, out,
                rule_id="S10", scope_key=f"{det.track_id or 'perim'}:{det.object_zone or 'Z09'}",
                zone=det.object_zone or "Z09", track_id=det.track_id, subject_ref=det.subject_ref,
                started_at_ms=frame.at_ms, triggered_at_ms=frame.at_ms,
                reason=f"Person climbing/jumping perimeter wall or fence ({det.source_phrase}) at {det.object_zone or 'Z09'}.",
                evidence=[ev_ref] + tel_refs,
                severity_override=Severity.high,
                access_status=acc.status.value,
                object_type=det.object_type.value,
            )

        # H05: Unattended bag / package left without a person present for >= 10s
        if det.object_type == ObjectType.package and det.motion == Motion.stationary and det.track_id and det.track_id in ctx.tracks:
            tr_bag: TrackState = ctx.tracks[det.track_id]
            if not has_person_in_frame:
                if tr_bag.h05_start_at_ms is None or tr_bag.h05_last_at_ms is None or (frame.at_ms - tr_bag.h05_last_at_ms) > CONTINUITY_MAX_MS:
                    tr_bag.h05_start_at_ms = frame.at_ms
                    tr_bag.h05_start_frame_id = frame.frame_id
                    tr_bag.h05_start_detection_id = det.detection_id
                tr_bag.h05_last_at_ms = frame.at_ms
                bag_span_ms = frame.at_ms - tr_bag.h05_start_at_ms
                if bag_span_ms >= UNATTENDED_BAG_THRESHOLD_MS:
                    bag_ev = []
                    if tr_bag.h05_start_frame_id and tr_bag.h05_start_frame_id != frame.frame_id:
                        bag_ev.append({"role": "first", "target_type": "frame", "target_id": tr_bag.h05_start_frame_id, "detection_id": tr_bag.h05_start_detection_id, "at_ms": tr_bag.h05_start_at_ms})
                    bag_ev.append(ev_ref)
                    bag_ev.extend(tel_refs)
                    _open_incident(
                        ctx, pstate, out,
                        rule_id="H05", scope_key=f"{det.track_id}:{det.object_zone or 'site'}",
                        zone=det.object_zone, track_id=det.track_id, subject_ref=None,
                        started_at_ms=tr_bag.h05_start_at_ms, triggered_at_ms=frame.at_ms,
                        reason=f"Unattended {det.source_phrase} left in {det.object_zone or 'monitored area'} with no person nearby for {bag_span_ms // 1000} s.",
                        evidence=bag_ev,
                        measured_value=round(bag_span_ms / 1000.0, 1),
                        object_type=det.object_type.value,
                        color=det.color,
                    )
            else:
                tr_bag.h05_start_at_ms = None
                tr_bag.h05_last_at_ms = None

        # H04: Drone dock pad obstruction
        if det.object_zone == "Z08" and det.feature == "dock_pad" and det.object_type in (
            ObjectType.person, ObjectType.truck, ObjectType.car, ObjectType.motorcycle,
            ObjectType.package, ObjectType.obstacle,
        ):
            _open_incident(
                ctx, pstate, out,
                rule_id="H04", scope_key="Z08:dock_pad",
                zone="Z08", track_id=det.track_id, subject_ref=det.subject_ref,
                started_at_ms=frame.at_ms, triggered_at_ms=frame.at_ms,
                reason=f"{det.source_phrase.capitalize()} occupying the drone dock landing pad (Z08).",
                evidence=[ev_ref] + tel_refs,
                object_type=det.object_type.value,
                color=det.color,
            )

        # Access precedence: S09 -> S06 -> S04
        if det.object_type in ({ObjectType.person} | VEHICLE_TYPES):
            scope = det.track_id or f"untracked:{det.object_zone or 'unknown'}"
            if acc.status == AccessStatus.out_of_scope:
                _open_incident(
                    ctx, pstate, out,
                    rule_id="S09", scope_key=scope,
                    zone=det.object_zone, track_id=det.track_id, subject_ref=det.subject_ref,
                    started_at_ms=frame.at_ms, triggered_at_ms=frame.at_ms,
                    reason=f"Checked-in subject ({det.subject_ref or 'visitor'}) observed in restricted zone {det.object_zone} outside approved zones.",
                    evidence=[ev_ref] + tel_refs,
                    severity_override=Severity.high,
                    access_status=acc.status.value,
                    object_type=det.object_type.value,
                    color=det.color,
                )
            elif acc.status == AccessStatus.expired and det.object_zone in ON_SITE_ZONES:
                sev = Severity.high if det.object_zone in RESTRICTED_ZONES else Severity.medium
                _open_incident(
                    ctx, pstate, out,
                    rule_id="S06", scope_key=scope,
                    zone=det.object_zone, track_id=det.track_id, subject_ref=det.subject_ref,
                    started_at_ms=frame.at_ms, triggered_at_ms=frame.at_ms,
                    reason=f"Checked-in visitor ({det.subject_ref or 'visitor'}) observed on site in {det.object_zone} after departure allowance expired.",
                    evidence=[ev_ref] + tel_refs,
                    severity_override=sev,
                    access_status=acc.status.value,
                    object_type=det.object_type.value,
                    color=det.color,
                )
            elif acc.status == AccessStatus.unverified and det.object_zone in RESTRICTED_ZONES:
                _open_incident(
                    ctx, pstate, out,
                    rule_id="S04", scope_key=scope,
                    zone=det.object_zone, track_id=det.track_id, subject_ref=det.subject_ref,
                    started_at_ms=frame.at_ms, triggered_at_ms=frame.at_ms,
                    reason=f"Unverified {det.source_phrase} observed in restricted zone {det.object_zone}.",
                    evidence=[ev_ref] + tel_refs,
                    severity_override=Severity.high,
                    access_status=acc.status.value,
                    object_type=det.object_type.value,
                    color=det.color,
                )

        # Track-based dwell rules (S01, H01)
        if det.track_id is not None and det.track_id in ctx.tracks:
            tr: TrackState = ctx.tracks[det.track_id]
            # S01: Same stationary person in Z01 after hours, not allowed, >= 90s
            s01_qualifies = (
                det.object_type == ObjectType.person
                and det.object_zone == "Z01"
                and det.motion == Motion.stationary
                and is_after_hours(frame.at_ms)
                and acc.status != AccessStatus.allowed
            )
            if s01_qualifies:
                if tr.s01_start_at_ms is None or tr.s01_last_at_ms is None or (frame.at_ms - tr.s01_last_at_ms) > CONTINUITY_MAX_MS:
                    tr.s01_start_at_ms = frame.at_ms
                    tr.s01_start_frame_id = frame.frame_id
                    tr.s01_start_detection_id = det.detection_id
                tr.s01_last_at_ms = frame.at_ms
                span_ms = frame.at_ms - tr.s01_start_at_ms
                if span_ms >= LOITER_THRESHOLD_MS:
                    ev_list = []
                    if tr.s01_start_frame_id and tr.s01_start_frame_id != frame.frame_id:
                        ev_list.append({"role": "first", "target_type": "frame", "target_id": tr.s01_start_frame_id, "detection_id": tr.s01_start_detection_id, "at_ms": tr.s01_start_at_ms})
                    ev_list.append(ev_ref)
                    ev_list.extend(tel_refs)
                    _open_incident(
                        ctx, pstate, out,
                        rule_id="S01",
                        scope_key=f"{det.track_id}:Z01",
                        zone="Z01", track_id=det.track_id, subject_ref=det.subject_ref,
                        started_at_ms=tr.s01_start_at_ms, triggered_at_ms=frame.at_ms,
                        reason=f"Person remained stationary at Main gate (Z01) for {span_ms // 1000} s after closing.",
                        evidence=ev_list,
                        measured_value=round(span_ms / 1000.0, 1),
                        access_status=acc.status.value,
                        object_type=det.object_type.value,
                    )
            else:
                tr.s01_start_at_ms = None
                tr.s01_start_frame_id = None
                tr.s01_start_detection_id = None
                tr.s01_last_at_ms = None
                _close_incident(
                    pstate, out, "dwell_gate", f"{det.track_id}:Z01", frame.at_ms,
                    ObservationState.ended,
                    "Person left or stopped meeting after-hours stationary gate criteria.",
                    [ev_ref],
                )

            # H01: Same stationary vehicle occupying Z05 exit_lane for >= 15s
            h01_qualifies = (
                det.object_type in VEHICLE_TYPES
                and det.object_zone == "Z05"
                and det.feature == "exit_lane"
                and det.motion == Motion.stationary
            )
            if h01_qualifies:
                if tr.h01_start_at_ms is None or tr.h01_last_at_ms is None or (frame.at_ms - tr.h01_last_at_ms) > CONTINUITY_MAX_MS:
                    tr.h01_start_at_ms = frame.at_ms
                    tr.h01_start_frame_id = frame.frame_id
                    tr.h01_start_detection_id = det.detection_id
                tr.h01_last_at_ms = frame.at_ms
                span_ms = frame.at_ms - tr.h01_start_at_ms
                if span_ms >= EXIT_LANE_THRESHOLD_MS:
                    ev_list = []
                    if tr.h01_start_frame_id and tr.h01_start_frame_id != frame.frame_id:
                        ev_list.append({"role": "first", "target_type": "frame", "target_id": tr.h01_start_frame_id, "detection_id": tr.h01_start_detection_id, "at_ms": tr.h01_start_at_ms})
                    ev_list.append(ev_ref)
                    ev_list.extend(tel_refs)
                    _open_incident(
                        ctx, pstate, out,
                        rule_id="H01",
                        scope_key=f"{det.track_id}:Z05:exit_lane",
                        zone="Z05", track_id=det.track_id, subject_ref=det.subject_ref,
                        started_at_ms=tr.h01_start_at_ms, triggered_at_ms=frame.at_ms,
                        reason=f"{det.source_phrase.capitalize()} blocking Z05 emergency exit lane for {span_ms // 1000} s.",
                        evidence=ev_list,
                        measured_value=round(span_ms / 1000.0, 1),
                        object_type=det.object_type.value,
                        color=det.color,
                    )
            else:
                tr.h01_start_at_ms = None
                tr.h01_start_frame_id = None
                tr.h01_start_detection_id = None
                tr.h01_last_at_ms = None
                _close_incident(
                    pstate, out, "exit_lane", f"{det.track_id}:Z05:exit_lane", frame.at_ms,
                    ObservationState.ended,
                    "Vehicle moved or cleared Z05 emergency exit lane.",
                    [ev_ref],
                )


def evaluate_health_tick(
    ctx: ContextState,
    pstate: PolicyState,
    at_ms: int,
    drone_id: str,
    out: PolicyOutput,
) -> list[dict[str, Any]]:
    """Evaluate O03 telemetry outage (> 10s) and O04 video outage (> 5s). Return gap records to persist."""
    gaps_to_upsert: list[dict[str, Any]] = []
    if ctx.window_start_ms is None:
        return gaps_to_upsert

    # Telemetry freshness reference: latest arrival in this window or window start
    t_ref = ctx.last_telemetry_at_ms if (ctx.last_telemetry_at_ms is not None and ctx.last_telemetry_at_ms >= ctx.window_start_ms) else ctx.window_start_ms
    t_elapsed = at_ms - t_ref
    if ctx.last_telemetry_at_ms is None or t_elapsed >= 1000:
        if ctx.active_telemetry_gap_id is None:
            ctx.active_telemetry_gap_id = ctx.next_gap_id()
            ctx.active_telemetry_gap_start_ms = ctx.window_start_ms if ctx.last_telemetry_at_ms is None else t_ref + 1000
        gap_rec = {
            "gap_id": ctx.active_telemetry_gap_id,
            "segment_id": ctx.active_segment_id,
            "feed": "telemetry",
            "start_at_ms": ctx.active_telemetry_gap_start_ms,
            "end_at_ms": None,
            "cause": "feed_loss",
            "last_valid_id": ctx.last_telemetry_id,
            "trigger_tick_ms": at_ms if t_elapsed > TELEMETRY_OUTAGE_MS else None,
        }
        gaps_to_upsert.append(gap_rec)
    if t_elapsed > TELEMETRY_OUTAGE_MS:
        ev_list: list[dict[str, Any]] = [{"role": "trigger", "target_type": "gap", "target_id": ctx.active_telemetry_gap_id, "at_ms": at_ms}]
        if ctx.last_telemetry_id:
            ev_list.append({"role": "prior", "target_type": "telemetry", "target_id": ctx.last_telemetry_id, "at_ms": ctx.last_telemetry_at_ms or t_ref})
        _open_incident(
            ctx, pstate, out,
            rule_id="O03", scope_key=drone_id,
            zone=None, track_id=None, subject_ref=drone_id,
            started_at_ms=t_ref, triggered_at_ms=at_ms,
            reason=f"No valid telemetry received for {t_elapsed // 1000} s (threshold > 10 s).",
            evidence=ev_list,
            measured_value=round(t_elapsed / 1000.0, 1),
        )

    # Video freshness reference: latest frame in this window or window start
    v_ref = ctx.last_frame_at_ms if (ctx.last_frame_at_ms is not None and ctx.last_frame_at_ms >= ctx.window_start_ms) else ctx.window_start_ms
    v_elapsed = at_ms - v_ref
    if ctx.last_frame_at_ms is None or v_elapsed >= 1000:
        if ctx.active_video_gap_id is None:
            break_visual_continuity(ctx)
            ctx.active_video_gap_id = ctx.next_gap_id()
            ctx.active_video_gap_start_ms = ctx.window_start_ms if ctx.last_frame_at_ms is None else v_ref + 1000
        gap_rec = {
            "gap_id": ctx.active_video_gap_id,
            "segment_id": ctx.active_segment_id,
            "feed": "video",
            "start_at_ms": ctx.active_video_gap_start_ms,
            "end_at_ms": None,
            "cause": "feed_loss",
            "last_valid_id": ctx.last_frame_id,
            "trigger_tick_ms": at_ms if v_elapsed > VIDEO_OUTAGE_MS else None,
        }
        gaps_to_upsert.append(gap_rec)
    if v_elapsed > VIDEO_OUTAGE_MS:
        ev_list = [{"role": "trigger", "target_type": "gap", "target_id": ctx.active_video_gap_id, "at_ms": at_ms}]
        if ctx.last_frame_id:
            ev_list.append({"role": "prior", "target_type": "frame", "target_id": ctx.last_frame_id, "at_ms": ctx.last_frame_at_ms or v_ref})
        _open_incident(
            ctx, pstate, out,
            rule_id="O04", scope_key=drone_id,
            zone=None, track_id=None, subject_ref=drone_id,
            started_at_ms=v_ref, triggered_at_ms=at_ms,
            reason=f"No video frame received for {v_elapsed // 1000} s (threshold > 5 s).",
            evidence=ev_list,
            measured_value=round(v_elapsed / 1000.0, 1),
        )
    # Coverage is lost immediately, even when the outage alert is not yet due.
    if v_elapsed >= 1000:
        for key in list(pstate.active_incidents.keys()):
            fam = key.split("::", 1)[0]
            if fam not in ("battery", "telemetry_outage", "video_outage"):
                scope = key.split("::", 1)[1]
                _close_incident(
                    pstate, out, fam, scope, at_ms,
                    ObservationState.unobserved,
                    "Video feed lost; observation state marked unobserved.",
                )

    return gaps_to_upsert


def mark_window_end_unobserved(pstate: PolicyState, out: PolicyOutput, at_ms: int) -> None:
    """At patrol window end, mark all still-active episodes as unobserved (never 'resolved')."""
    for key in list(pstate.active_incidents.keys()):
        fam, scope = key.split("::", 1)
        _close_incident(
            pstate, out, fam, scope, at_ms,
            ObservationState.unobserved,
            "Patrol window ended without verified end condition.",
        )
