"""M03: Controlled observation normalization and asynchronous telemetry joiner."""

from __future__ import annotations

import re

from .models import (
    TELEMETRY_VALID_MAX_MS,
    ZONE_MAP,
    FrameInput,
    JoinedFrame,
    JoinedTelemetry,
    NormalizedDetection,
    ObjectType,
    TelemetryQuality,
    TelemetrySample,
    ms_to_local_str,
)

# Longest matching noun phrase table
_NOUN_PHRASES: list[tuple[str, ObjectType]] = sorted(
    [
        ("pickup truck", ObjectType.truck),
        ("delivery truck", ObjectType.truck),
        ("pickup", ObjectType.truck),
        ("truck", ObjectType.truck),
        ("sedan car", ObjectType.car),
        ("car", ObjectType.car),
        ("sedan", ObjectType.car),
        ("suv", ObjectType.car),
        ("motorcycle", ObjectType.motorcycle),
        ("motorbike", ObjectType.motorcycle),
        ("bike", ObjectType.motorcycle),
        ("person", ObjectType.person),
        ("worker", ObjectType.person),
        ("technician", ObjectType.person),
        ("visitor", ObjectType.person),
        ("package", ObjectType.package),
        ("unattended bag", ObjectType.package),
        ("backpack bag", ObjectType.package),
        ("duffel bag", ObjectType.package),
        ("black bag", ObjectType.package),
        ("backpack", ObjectType.package),
        ("bag", ObjectType.package),
        ("knife weapon", ObjectType.weapon_like),
        ("metal crowbar", ObjectType.weapon_like),
        ("weapon", ObjectType.weapon_like),
        ("knife", ObjectType.weapon_like),
        ("blade", ObjectType.weapon_like),
        ("crowbar", ObjectType.weapon_like),
        ("gun", ObjectType.weapon_like),
        ("crate obstacle", ObjectType.obstacle),
        ("package obstacle", ObjectType.obstacle),
        ("obstacle", ObjectType.obstacle),
        ("crate", ObjectType.obstacle),
        ("smoke plume", ObjectType.smoke_like),
        ("smoke", ObjectType.smoke_like),
        ("flame fire", ObjectType.flame_like),
        ("flame", ObjectType.flame_like),
        ("fire", ObjectType.flame_like),
    ],
    key=lambda kv: -len(kv[0]),
)

_COLORS = ("blue", "red", "white", "black", "silver", "grey", "gray", "green", "yellow", "orange")
_MAKES = ("ford f150", "ford f-150", "toyota hilux", "toyota", "tata prima", "tata", "volvo fh", "volvo", "mahindra")
_CARGO_HINTS = ("metal pipes", "steel rods", "pallets", "cardboard boxes", "construction tools", "fuel drums")
_HOLDING_HINTS = ("knife", "crowbar", "blade", "metal rod", "backpack", "duffel bag", "bag", "flashlight")


def parse_phrase(phrase: str) -> tuple[ObjectType, str | None, dict[str, str]]:
    """Normalize a controlled phrase into (object_type, color, attributes)."""
    cleaned = re.sub(r"\s+", " ", phrase.strip()).lower()
    obj_type = ObjectType.unknown
    for needle, mapped in _NOUN_PHRASES:
        if re.search(rf"\b{re.escape(needle)}\b", cleaned):
            obj_type = mapped
            break

    color: str | None = None
    for c in _COLORS:
        if re.search(rf"\b{c}\b", cleaned):
            color = "grey" if c == "gray" else c
            break

    attrs: dict[str, str] = {}
    for make in _MAKES:
        if make in cleaned:
            attrs["model"] = make.replace("f-150", "f150").title()
            attrs["company"] = make.split()[0].title()
            break
    for cargo in _CARGO_HINTS:
        if cargo in cleaned:
            attrs["cargo"] = cargo
            break
    for item in _HOLDING_HINTS:
        if item in cleaned and obj_type in (ObjectType.person, ObjectType.weapon_like):
            attrs["holding"] = item
            break
    if obj_type == ObjectType.unknown:
        attrs["raw_phrase"] = phrase.strip()
    return obj_type, color, attrs


def join_telemetry(frame_at_ms: int, last_sample: TelemetrySample | None) -> JoinedTelemetry:
    """Associate a frame with the latest preceding telemetry sample (never future)."""
    if last_sample is None or last_sample.at_ms > frame_at_ms:
        return JoinedTelemetry(quality=TelemetryQuality.missing)
    age_ms = frame_at_ms - last_sample.at_ms
    quality = TelemetryQuality.valid if age_ms <= TELEMETRY_VALID_MAX_MS else TelemetryQuality.stale
    return JoinedTelemetry(
        telemetry_id=last_sample.telemetry_id,
        quality=quality,
        age_ms=age_ms,
        sample_at_ms=last_sample.at_ms,
        battery_pct=last_sample.battery_pct,
        altitude_m=last_sample.altitude_m,
        speed_mps=last_sample.speed_mps,
        heading_deg=last_sample.heading_deg,
        signal_pct=last_sample.signal_pct,
        flight_state=last_sample.flight_state,
    )


def build_frame_description(frame: FrameInput, detections: list[NormalizedDetection]) -> str:
    zone_name = ZONE_MAP[frame.camera_zone].name if frame.camera_zone in ZONE_MAP else (frame.camera_zone or "Unknown zone")
    local_t = ms_to_local_str(frame.at_ms, with_date=False)
    if not detections:
        return f"No objects observed at {zone_name.lower()}, {local_t}."
    parts: list[str] = []
    for d in detections:
        label = d.source_phrase.strip()
        if label:
            label = label[0].upper() + label[1:]
        motion_txt = "" if d.motion.value == "unknown" else f" ({d.motion.value})"
        zname = ZONE_MAP[d.object_zone].name.lower() if d.object_zone in ZONE_MAP else (d.object_zone or "unknown zone")
        parts.append(f"{label}{motion_txt} at {zname}")
    return f"{'; '.join(parts)}, {local_t}."


def normalize_frame(
    run_id: str,
    frame: FrameInput,
    last_sample: TelemetrySample | None,
    detection_seq_start: int,
) -> tuple[JoinedFrame, int]:
    """Normalize a FrameInput and join it with the latest preceding telemetry sample."""
    joined_tel = join_telemetry(frame.at_ms, last_sample)
    detections: list[NormalizedDetection] = []
    det_seq = detection_seq_start

    for obs in frame.observations:
        det_seq += 1
        obj_type, color, attrs = parse_phrase(obs.phrase)
        track_id = f"{frame.segment_id}:{obs.track_local}" if obs.track_local else None
        zone_source = "script" if obs.object_zone else "unknown"
        detections.append(
            NormalizedDetection(
                detection_id=f"D{det_seq:05d}",
                frame_id=frame.frame_id,
                track_id=track_id,
                subject_ref=obs.subject_ref,
                source_phrase=obs.phrase.strip(),
                object_type=obj_type,
                color=color,
                attributes=attrs,
                motion=obs.motion,
                object_zone=obs.object_zone,
                zone_source="calibrated" if (frame.source == "recorded" and obs.object_zone) else zone_source,
                gate_side=obs.gate_side,
                feature=obs.feature,
                bbox=obs.bbox,
                score=obs.score,
                origin="detector" if frame.source == "recorded" else "script",
            )
        )

    description = build_frame_description(frame, detections)
    joined = JoinedFrame(
        run_id=run_id,
        patrol_id=frame.patrol_id,
        segment_id=frame.segment_id,
        frame_id=frame.frame_id,
        frame_no=frame.frame_no,
        at_ms=frame.at_ms,
        source=frame.source,
        camera_zone=frame.camera_zone,
        media_ref=frame.media_ref,
        media_offset_ms=frame.media_offset_ms,
        covered_features=list(frame.covered_features),
        analysis_status=frame.analysis_status,
        description=description,
        telemetry=joined_tel,
        detections=detections,
    )
    return joined, det_seq
