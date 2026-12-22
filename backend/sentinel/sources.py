"""M02: Simulation catalog and deterministic ordered SourceBatch generator."""

from __future__ import annotations

import json
import math
import random
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from .models import (
    DEFAULT_VISITS,
    DRONE_ID,
    MAX_FRAMES,
    MAX_MONITORED_S,
    MAX_RUN_SPAN_S,
    SITE_TZ,
    ClockMarker,
    ClockMarkerKind,
    FrameInput,
    GateSide,
    Motion,
    PatrolWindow,
    SimObservation,
    SourceBatch,
    TelemetrySample,
    VisitFact,
    VisitFactKind,
    VisitRecord,
    iso_to_ms,
    local_hhmm_to_ms,
    ms_to_iso_z,
)

DEFAULT_DEMO_DATE = "2026-12-15"
MEDIA_DIR = Path(__file__).resolve().parent.parent / "media"


def list_media_assets() -> list[dict[str, Any]]:
    assets: list[dict[str, Any]] = []
    if not MEDIA_DIR.is_dir():
        return assets
    for mp in sorted(MEDIA_DIR.glob("*.manifest.json")):
        try:
            data = json.loads(mp.read_text(encoding="utf-8"))
            aid = data.get("asset_id")
            if aid and (MEDIA_DIR / f"{aid}.mp4").is_file():
                assets.append({
                    "asset_id": aid,
                    "title": data.get("title", aid),
                    "duration_ms": data.get("duration_ms", 0),
                    "width": data.get("width", 960),
                    "height": data.get("height", 540),
                    "preprocessor": data.get("preprocessor", "offline"),
                    "note": data.get("note", ""),
                    "frame_count": len(data.get("frames", [])),
                })
        except Exception:
            continue
    return assets


CATALOG_TEMPLATES: list[dict[str, Any]] = [
    {
        "template_id": "recorded_gate_demo",
        "name": "Recorded Video Replay (Gate & Bay)",
        "summary": "Replay the bundled 24-second H.264 clip with synchronized offline-preprocessed bounding boxes, gate crossing, exit-lane obstruction (H01), and dock pad obstacle (H04).",
        "default_start_at": "2026-12-20T06:00:00.000Z",  # 11:30:00 IST
        "mode": "recorded",
        "parameters": [
            {"name": "asset_id", "label": "Recorded asset", "type": "select", "options": ["atlas_gate_demo", "real_car_detection", "real_property_activity"], "default": "atlas_gate_demo"},
        ],
    },
    {
        "template_id": "recorded_perimeter_crime",
        "name": "Recorded Video Replay (Perimeter Breach & Bag)",
        "summary": "Replay a 22-second H.264 security clip showing a person jumping over the perimeter wall (S10), holding a weapon-like crowbar (E03), leaving an unattended black bag (H05), and fleeing.",
        "default_start_at": "2026-12-21T17:45:00.000Z",  # 23:15:00 IST
        "mode": "recorded",
        "parameters": [
            {"name": "asset_id", "label": "Recorded asset", "type": "select", "options": ["atlas_perimeter_crime"], "default": "atlas_perimeter_crime"},
        ],
    },
    {
        "template_id": "warehouse_week",
        "name": "Full 7-Day Multi-Scenario Week",
        "summary": "7 days (Day 1–Day 7) covering routine ops, repeat Ford F150 & Toyota/Tata trucks with cargo, wall jump (S10), weapon alert (E03), unattended bag (H05), smoke & flame (E01/E02), after-hours dwell (S01), and battery/link outages (O01–O04).",
        "default_start_at": "2026-12-15T04:30:00.000Z",
        "parameters": [
            {"name": "demo_date", "label": "Week start date (IST)", "type": "date", "default": DEFAULT_DEMO_DATE},
        ],
    },
    {
        "template_id": "warehouse_day",
        "name": "Full Warehouse Day Patrol",
        "summary": "Short patrol windows across 24h covering normal work, a repeat blue pickup truck, an authorized technician, an unauthorized restricted sighting, dock pad obstacle, smoke cue, battery drop, feed loss, and midnight gate dwell.",
        "default_start_at": "2026-12-20T04:29:50.000Z",  # 09:59:50 IST
        "parameters": [
            {"name": "demo_date", "label": "Demo date (IST)", "type": "date", "default": DEFAULT_DEMO_DATE},
        ],
    },
    {
        "template_id": "gate_wait",
        "name": "Gate Dwell / Loitering",
        "summary": "One tracked person at the main gate (Z01) followed by a visible departure. Toggle motion or add a visual gap to verify continuity resets.",
        "default_start_at": "2026-12-20T18:29:30.000Z",  # 23:59:30 IST
        "parameters": [
            {"name": "duration_s", "label": "Presence duration (s)", "type": "int", "min": 10, "max": 600, "default": 120},
            {"name": "motion", "label": "Motion", "type": "select", "options": ["stationary", "walking"], "default": "stationary"},
            {"name": "gap_start_s", "label": "Video gap start offset (s, -1=none)", "type": "int", "min": -1, "max": 580, "default": -1},
            {"name": "gap_duration_s", "label": "Video gap duration (s)", "type": "int", "min": 0, "max": 30, "default": 4},
        ],
    },
    {
        "template_id": "vehicle_visits",
        "name": "Repeat Vehicle Entries",
        "summary": "A blue Ford F150 pickup crosses Z01 inside/outside repeatedly. Compare verified asset linking versus unverified crossings.",
        "default_start_at": "2026-12-20T05:30:00.000Z",  # 11:00:00 IST
        "parameters": [
            {"name": "entries", "label": "Total entries", "type": "int", "min": 1, "max": 5, "default": 3},
            {"name": "interval_min", "label": "Interval between entries (min)", "type": "int", "min": 1, "max": 120, "default": 15},
            {"name": "same_asset", "label": "Same verified vehicle asset", "type": "bool", "default": True},
            {"name": "after_hours", "label": "Run after hours (22:30 IST)", "type": "bool", "default": False},
        ],
    },
    {
        "template_id": "service_visit",
        "name": "Scheduled Service Visit",
        "summary": "Test whether a technician with VIS-001 (10:00–11:00 IST, Z01/Z07) is checked in, out-of-scope, or overstaying past the 15-minute allowance.",
        "default_start_at": "2026-12-20T04:30:00.000Z",  # 10:00:00 IST
        "parameters": [
            {"name": "visit_id", "label": "Appointment", "type": "select", "options": ["VIS-001", "VIS-002", "VIS-003", "VIS-004"], "default": "VIS-001"},
            {"name": "checked_in", "label": "Gate check-in present", "type": "bool", "default": True},
            {"name": "destination_zone", "label": "Observed zone", "type": "select", "options": ["Z07", "Z06", "Z05", "Z08", "Z04"], "default": "Z07"},
            {"name": "overstay", "label": "Observe after departure allowance (+20 min)", "type": "bool", "default": False},
        ],
    },
    {
        "template_id": "safety",
        "name": "Safety & Emergency Hazard",
        "summary": "Emit exit-lane obstruction (H01), drone dock pad obstacle (H04), smoke-like (E02), or flame-like (E01) cues.",
        "default_start_at": "2026-12-20T06:30:00.000Z",  # 12:00:00 IST
        "parameters": [
            {"name": "hazard_type", "label": "Hazard type", "type": "select", "options": ["exit_lane", "dock_pad", "smoke", "flame"], "default": "exit_lane"},
            {"name": "zone", "label": "Zone", "type": "select", "options": ["Z05", "Z08", "Z07", "Z06"], "default": "Z05"},
            {"name": "duration_s", "label": "Duration (s)", "type": "int", "min": 5, "max": 120, "default": 25},
        ],
    },
    {
        "template_id": "drone_health",
        "name": "Drone Battery & Link Outages",
        "summary": "Test battery thresholds (O01 < 20%, O02 < 10%) and independent telemetry (O03 > 10s) and video (O04 > 5s) feed interruptions.",
        "default_start_at": "2026-12-20T08:00:00.000Z",  # 13:30:00 IST
        "parameters": [
            {"name": "battery_start_pct", "label": "Starting battery (%)", "type": "int", "min": 5, "max": 100, "default": 24},
            {"name": "battery_drop", "label": "Drain below 10%", "type": "bool", "default": True},
            {"name": "telemetry_gap_s", "label": "Telemetry gap (s)", "type": "int", "min": 0, "max": 30, "default": 14},
            {"name": "video_gap_s", "label": "Video gap (s)", "type": "int", "min": 0, "max": 30, "default": 9},
        ],
    },
]

TEMPLATE_MAP = {t["template_id"]: t for t in CATALOG_TEMPLATES}


def build_default_visits(demo_date: str) -> list[VisitRecord]:
    out: list[VisitRecord] = []
    for v in DEFAULT_VISITS:
        out.append(
            VisitRecord(
                visit_id=v.visit_id,
                purpose=v.purpose,
                subject_kind=v.subject_kind,
                start_at_ms=local_hhmm_to_ms(demo_date, v.start_hhmm),
                end_at_ms=local_hhmm_to_ms(demo_date, v.end_hhmm),
                approved_zones=list(v.approved_zones),
                default_subject_ref=v.default_subject_ref,
            )
        )
    return out


class _Builder:
    def __init__(self, run_id: str, seed: int):
        self.run_id = run_id
        self.rng = random.Random(seed)
        self.t_seq = 0
        self.f_seq = 0
        self.v_seq = 0
        self.windows: list[PatrolWindow] = []
        # Keyed by at_ms -> dict
        self._batches: dict[int, dict[str, Any]] = {}
        self._frame_counters: dict[str, int] = {}

    def _ensure(self, at_ms: int, patrol_id: str, segment_id: str) -> dict[str, Any]:
        if at_ms not in self._batches:
            self._batches[at_ms] = {
                "patrol_id": patrol_id,
                "segment_id": segment_id,
                "visit_facts": [],
                "telemetry": [],
                "frames": [],
                "markers": [],
            }
        return self._batches[at_ms]

    def add_window(self, patrol_id: str, segment_id: str, label: str, start_ms: int, end_ms: int) -> None:
        self.windows.append(
            PatrolWindow(
                patrol_id=patrol_id,
                segment_id=segment_id,
                label=label,
                start_at_ms=start_ms,
                end_at_ms=end_ms,
            )
        )
        b_start = self._ensure(start_ms, patrol_id, segment_id)
        b_start["markers"].append(
            ClockMarker(
                at_ms=start_ms, kind=ClockMarkerKind.window_start,
                patrol_id=patrol_id, segment_id=segment_id,
                window_start_ms=start_ms, window_end_ms=end_ms,
            )
        )
        # Window end marker at end_ms
        b_end = self._ensure(end_ms, patrol_id, segment_id)
        b_end["markers"].append(
            ClockMarker(
                at_ms=end_ms, kind=ClockMarkerKind.window_end,
                patrol_id=patrol_id, segment_id=segment_id,
                window_start_ms=start_ms, window_end_ms=end_ms,
            )
        )

    def add_tick(self, at_ms: int, patrol_id: str, segment_id: str) -> None:
        b = self._ensure(at_ms, patrol_id, segment_id)
        b["markers"].append(
            ClockMarker(at_ms=at_ms, kind=ClockMarkerKind.tick, patrol_id=patrol_id, segment_id=segment_id)
        )

    def add_visit_fact(self, at_ms: int, patrol_id: str, segment_id: str, visit_id: str, kind: VisitFactKind, subject_ref: str | None) -> None:
        self.v_seq += 1
        b = self._ensure(at_ms, patrol_id, segment_id)
        b["visit_facts"].append(
            VisitFact(
                fact_id=f"VF{self.v_seq:04d}",
                visit_id=visit_id,
                at_ms=at_ms,
                kind=kind,
                subject_ref=subject_ref,
                source_seq=self.v_seq,
            )
        )

    def add_telemetry(
        self,
        at_ms: int,
        patrol_id: str,
        segment_id: str,
        battery_pct: float,
        altitude_m: float = 28.0,
        speed_mps: float = 2.4,
        flight_state: str = "patrolling",
        heading_deg: float = 90.0,
        signal_pct: float = 94.0,
    ) -> None:
        self.t_seq += 1
        jitter_alt = round(max(0.0, altitude_m + self.rng.uniform(-0.3, 0.3)), 1)
        jitter_spd = round(max(0.0, speed_mps + self.rng.uniform(-0.1, 0.1)), 1)
        lat = round(18.5204 + math.sin(self.t_seq * 0.05) * 0.0005, 6)
        lon = round(73.8567 + math.cos(self.t_seq * 0.05) * 0.0005, 6)
        b = self._ensure(at_ms, patrol_id, segment_id)
        b["telemetry"].append(
            TelemetrySample(
                telemetry_id=f"T{self.t_seq:04d}",
                patrol_id=patrol_id,
                at_ms=at_ms,
                drone_id=DRONE_ID,
                battery_pct=round(max(0.0, min(100.0, battery_pct)), 1),
                altitude_m=jitter_alt,
                speed_mps=jitter_spd,
                flight_state=flight_state,
                heading_deg=round(heading_deg % 360.0, 1),
                camera_pitch_deg=-35.0,
                signal_pct=round(max(0.0, min(100.0, signal_pct)), 1),
                latitude=lat,
                longitude=lon,
                source_seq=self.t_seq,
            )
        )

    def add_frame(
        self,
        at_ms: int,
        patrol_id: str,
        segment_id: str,
        camera_zone: str | None,
        observations: list[SimObservation],
        covered_features: list[str] | None = None,
        source: str = "simulation",
        media_ref: str | None = None,
        media_offset_ms: int | None = None,
    ) -> None:
        self.f_seq += 1
        fno = self._frame_counters.get(segment_id, 0)
        self._frame_counters[segment_id] = fno + 1
        b = self._ensure(at_ms, patrol_id, segment_id)
        b["frames"].append(
            FrameInput(
                frame_id=f"F{self.f_seq:04d}",
                patrol_id=patrol_id,
                segment_id=segment_id,
                frame_no=fno,
                at_ms=at_ms,
                camera_zone=camera_zone,
                source="recorded" if source == "recorded" else "simulation",
                observations=observations,
                media_ref=media_ref,
                media_offset_ms=media_offset_ms,
                covered_features=covered_features or [],
                source_seq=self.f_seq,
            )
        )

    def finalize(self) -> tuple[list[PatrolWindow], list[SourceBatch]]:
        # Validate caps
        total_frames = self.f_seq
        if total_frames > MAX_FRAMES:
            raise ValueError(f"Manifest exceeds max frame cap ({MAX_FRAMES})")
        monitored_ms = sum(w.end_at_ms - w.start_at_ms for w in self.windows)
        if monitored_ms > MAX_MONITORED_S * 1000:
            raise ValueError(f"Manifest exceeds max monitored seconds ({MAX_MONITORED_S}s)")
        if self.windows:
            span_ms = max(w.end_at_ms for w in self.windows) - min(w.start_at_ms for w in self.windows)
            if span_ms > MAX_RUN_SPAN_S * 1000:
                raise ValueError(f"Manifest exceeds max run span ({MAX_RUN_SPAN_S}s)")

        # Mark run_end on final instant
        times = sorted(self._batches.keys())
        batches: list[SourceBatch] = []
        for idx, t in enumerate(times):
            raw = self._batches[t]
            markers = list(raw["markers"])
            if idx == len(times) - 1:
                markers.append(
                    ClockMarker(
                        at_ms=t,
                        kind=ClockMarkerKind.run_end,
                        patrol_id=raw["patrol_id"],
                        segment_id=raw["segment_id"],
                    )
                )
            batches.append(
                SourceBatch(
                    run_id=self.run_id,
                    patrol_id=raw["patrol_id"],
                    segment_id=raw["segment_id"],
                    at_ms=t,
                    visit_facts=raw["visit_facts"],
                    telemetry_samples=raw["telemetry"],
                    frames=raw["frames"],
                    clock_markers=markers,
                    next_cursor=idx + 1,
                )
            )
        return self.windows, batches


def _validate_int(params: dict[str, Any], key: str, default: int, lo: int, hi: int) -> int:
    val = params.get(key, default)
    if val is None:
        return default
    ival = int(val)
    if ival < lo or ival > hi:
        raise ValueError(f"Parameter '{key}' must be between {lo} and {hi}")
    return ival


def generate_scenario(
    run_id: str,
    template_id: str,
    start_at_iso: str | None,
    seed: int,
    parameters: dict[str, Any],
) -> tuple[str, int, list[VisitRecord], list[PatrolWindow], list[SourceBatch]]:
    """Return (demo_date, start_at_ms, visits, windows, ordered_batches)."""
    if template_id not in TEMPLATE_MAP:
        raise ValueError(f"Unknown template_id: {template_id}")

    tpl = TEMPLATE_MAP[template_id]
    start_iso = start_at_iso or tpl["default_start_at"]
    start_ms = iso_to_ms(start_iso)
    local_dt = datetime.fromtimestamp(start_ms / 1000.0, tz=SITE_TZ)
    demo_date = str(parameters.get("demo_date") or local_dt.strftime("%Y-%m-%d"))
    # Validate demo_date format
    datetime.strptime(demo_date, "%Y-%m-%d")

    visits = build_default_visits(demo_date)
    b = _Builder(run_id=run_id, seed=seed)

    if template_id == "warehouse_day":
        _gen_warehouse_day(b, demo_date, visits)
        actual_start_ms = b.windows[0].start_at_ms
    elif template_id == "warehouse_week":
        _gen_warehouse_week(b, demo_date, visits)
        actual_start_ms = b.windows[0].start_at_ms
    elif template_id == "gate_wait":
        actual_start_ms = start_ms
        _gen_gate_wait(b, start_ms, parameters)
    elif template_id == "vehicle_visits":
        if bool(parameters.get("after_hours", False)):
            start_ms = local_hhmm_to_ms(demo_date, "22:30")
        actual_start_ms = start_ms
        _gen_vehicle_visits(b, start_ms, parameters)
    elif template_id == "service_visit":
        actual_start_ms = start_ms
        _gen_service_visit(b, demo_date, visits, parameters)
    elif template_id == "safety":
        actual_start_ms = start_ms
        _gen_safety(b, start_ms, parameters)
    elif template_id == "drone_health":
        actual_start_ms = start_ms
        _gen_drone_health(b, start_ms, parameters)
    elif template_id in ("recorded_gate_demo", "recorded_perimeter_crime"):
        actual_start_ms = start_ms
        if template_id == "recorded_perimeter_crime" and "asset_id" not in parameters:
            parameters = {**parameters, "asset_id": "atlas_perimeter_crime"}
        _gen_recorded_replay(b, start_ms, parameters)
    else:
        raise ValueError(f"Unsupported template: {template_id}")

    windows, batches = b.finalize()
    return demo_date, actual_start_ms, visits, windows, batches


def _gen_warehouse_week(b: _Builder, start_date: str, visits: list[VisitRecord]) -> None:
    """7-day scenario spanning usual + unusual + crime + emergency + operational events."""
    base_dt = datetime.strptime(start_date, "%Y-%m-%d")
    day = lambda offset: (base_dt + timedelta(days=offset)).strftime("%Y-%m-%d")

    # Day 1 (offset 0): Authorized tech + repeat blue Ford F150 + restricted sighting + smoke + exit lane + dock obstacle
    _gen_warehouse_day(b, day(0), visits)

    # Day 2 (offset 1): Perimeter wall jump (S10) + unattended black bag left behind (H05)
    d2_start = local_hhmm_to_ms(day(1), "23:10")
    b.add_window("PAT-D2", "seg_d2", "Day 2 — Perimeter breach & unattended bag", d2_start, d2_start + 26_000)
    for s in range(26):
        t = d2_start + s * 1000
        b.add_tick(t, "PAT-D2", "seg_d2")
        b.add_telemetry(t, "PAT-D2", "seg_d2", battery_pct=84.0 - s * 0.1, heading_deg=210.0, altitude_m=24.0)
        if 2 <= s <= 4:
            b.add_frame(t, "PAT-D2", "seg_d2", "Z09", [
                SimObservation(track_local="JMP_D2", phrase="person jumping perimeter wall", motion=Motion.climbing, object_zone="Z09")
            ])
        elif 5 <= s <= 8:
            b.add_frame(t, "PAT-D2", "seg_d2", "Z06", [
                SimObservation(track_local="JMP_D2", phrase="person carrying black bag", motion=Motion.walking, object_zone="Z06"),
                SimObservation(track_local="BAG_D2", phrase="black bag", motion=Motion.stationary, object_zone="Z06"),
            ])
        elif 9 <= s <= 22:
            # Person left; bag remains stationary unattended for 14s -> triggers H05 at +10s (s=19)
            b.add_frame(t, "PAT-D2", "seg_d2", "Z06", [
                SimObservation(track_local="BAG_D2", phrase="black bag", motion=Motion.stationary, object_zone="Z06"),
            ])
        else:
            b.add_frame(t, "PAT-D2", "seg_d2", "Z09", [])

    # Day 3 (offset 2): White Toyota Hilux carrying metal pipes (day) + after-hours Red Tata truck entry (S05)
    d3_day = local_hhmm_to_ms(day(2), "11:20")
    b.add_window("PAT-D3A", "seg_d3a", "Day 3 — Delivery trucks & cargo", d3_day, d3_day + 12_000)
    for s in range(12):
        t = d3_day + s * 1000
        b.add_tick(t, "PAT-D3A", "seg_d3a")
        b.add_telemetry(t, "PAT-D3A", "seg_d3a", battery_pct=93.0 - s * 0.1, heading_deg=90.0)
        if s == 2:
            b.add_frame(t, "PAT-D3A", "seg_d3a", "Z01", [
                SimObservation(track_local="HILUX_1", phrase="white Toyota Hilux pickup truck carrying metal pipes", motion=Motion.moving, object_zone="Z01", gate_side=GateSide.outside, subject_ref="VEH-HILUX-01")
            ])
        elif s == 3:
            b.add_frame(t, "PAT-D3A", "seg_d3a", "Z01", [
                SimObservation(track_local="HILUX_1", phrase="white Toyota Hilux pickup truck carrying metal pipes", motion=Motion.moving, object_zone="Z01", gate_side=GateSide.inside, subject_ref="VEH-HILUX-01")
            ])
        elif 5 <= s <= 8:
            b.add_frame(t, "PAT-D3A", "seg_d3a", "Z05", [
                SimObservation(track_local="HILUX_1", phrase="white Toyota Hilux pickup truck carrying metal pipes", motion=Motion.unloading, object_zone="Z05", subject_ref="VEH-HILUX-01")
            ])
        else:
            b.add_frame(t, "PAT-D3A", "seg_d3a", "Z04", [])

    d3_night = local_hhmm_to_ms(day(2), "22:45")
    b.add_window("PAT-D3B", "seg_d3b", "Day 3 — After-hours cargo truck", d3_night, d3_night + 10_000)
    for s in range(10):
        t = d3_night + s * 1000
        b.add_tick(t, "PAT-D3B", "seg_d3b")
        b.add_telemetry(t, "PAT-D3B", "seg_d3b", battery_pct=88.0 - s * 0.1, heading_deg=90.0)
        if s == 2:
            b.add_frame(t, "PAT-D3B", "seg_d3b", "Z01", [
                SimObservation(track_local="TATA_1", phrase="red Tata Prima truck carrying cardboard boxes", motion=Motion.moving, object_zone="Z01", gate_side=GateSide.outside)
            ])
        elif s == 3:
            b.add_frame(t, "PAT-D3B", "seg_d3b", "Z01", [
                SimObservation(track_local="TATA_1", phrase="red Tata Prima truck carrying cardboard boxes", motion=Motion.moving, object_zone="Z01", gate_side=GateSide.inside)
            ])
        else:
            b.add_frame(t, "PAT-D3B", "seg_d3b", "Z01", [])

    # Day 4 (offset 3): Weapon-like object held (E03) + bright flame fire cue (E01)
    d4_start = local_hhmm_to_ms(day(3), "21:15")
    b.add_window("PAT-D4", "seg_d4", "Day 4 — Weapon & fire emergency", d4_start, d4_start + 16_000)
    for s in range(16):
        t = d4_start + s * 1000
        b.add_tick(t, "PAT-D4", "seg_d4")
        b.add_telemetry(t, "PAT-D4", "seg_d4", battery_pct=79.0 - s * 0.15, heading_deg=45.0)
        if 2 <= s <= 5:
            b.add_frame(t, "PAT-D4", "seg_d4", "Z06", [
                SimObservation(track_local="ARM_D4", phrase="person holding metal crowbar weapon", motion=Motion.walking, object_zone="Z06")
            ])
        elif 9 <= s <= 12:
            b.add_frame(t, "PAT-D4", "seg_d4", "Z07", [
                SimObservation(track_local="FLM_D4", phrase="bright flame fire", motion=Motion.unknown, object_zone="Z07")
            ])
        elif s == 13:
            b.add_frame(t, "PAT-D4", "seg_d4", "Z07", [], covered_features=["Z07_clear"])
        else:
            b.add_frame(t, "PAT-D4", "seg_d4", "Z04", [])

    # Day 5 (offset 4): Calm routine day (normal activity only, ZERO alerts)
    d5_start = local_hhmm_to_ms(day(4), "10:00")
    b.add_window("PAT-D5", "seg_d5", "Day 5 — Normal routine patrol", d5_start, d5_start + 12_000)
    for s in range(12):
        t = d5_start + s * 1000
        b.add_tick(t, "PAT-D5", "seg_d5")
        b.add_telemetry(t, "PAT-D5", "seg_d5", battery_pct=96.0 - s * 0.1, heading_deg=120.0)
        if 2 <= s <= 6:
            b.add_frame(t, "PAT-D5", "seg_d5", "Z02", [
                SimObservation(track_local="CAR_D5", phrase="silver sedan car", motion=Motion.stationary, object_zone="Z02")
            ])
        else:
            b.add_frame(t, "PAT-D5", "seg_d5", "Z03", [])

    # Day 6 (offset 5): Telemetry outage (O03) + video gap (O04)
    d6_start = local_hhmm_to_ms(day(5), "14:00")
    b.add_window("PAT-D6", "seg_d6", "Day 6 — Drone link & video outages", d6_start, d6_start + 26_000)
    for s in range(26):
        t = d6_start + s * 1000
        b.add_tick(t, "PAT-D6", "seg_d6")
        if not (4 <= s < 17):  # 13s telemetry gap -> O03
            b.add_telemetry(t, "PAT-D6", "seg_d6", battery_pct=62.0 - s * 0.2, signal_pct=48.0 if s > 15 else 92.0)
        if not (10 <= s < 18):  # 8s video gap -> O04
            b.add_frame(t, "PAT-D6", "seg_d6", "Z09", [])

    # Day 7 (offset 6): Routine summary patrol + dock pad obstacle (H04)
    d7_start = local_hhmm_to_ms(day(6), "15:30")
    b.add_window("PAT-D7", "seg_d7", "Day 7 — Dock check & closing patrol", d7_start, d7_start + 14_000)
    for s in range(14):
        t = d7_start + s * 1000
        b.add_tick(t, "PAT-D7", "seg_d7")
        b.add_telemetry(t, "PAT-D7", "seg_d7", battery_pct=85.0 - s * 0.1, heading_deg=270.0)
        if 3 <= s <= 7:
            b.add_frame(t, "PAT-D7", "seg_d7", "Z08", [
                SimObservation(track_local="OBS_D7", phrase="package obstacle", motion=Motion.stationary, object_zone="Z08", feature="dock_pad")
            ])
        elif s == 8:
            b.add_frame(t, "PAT-D7", "seg_d7", "Z08", [], covered_features=["dock_pad"])
        else:
            b.add_frame(t, "PAT-D7", "seg_d7", "Z04", [])


def _gen_warehouse_day(b: _Builder, demo_date: str, visits: list[VisitRecord]) -> None:
    """Rich 24h showcase with 4 concise patrol windows (~240 monitored seconds total)."""
    # Patrol 1: Morning technician check-in (VIS-001) + ordinary activity (10:00:00 – 10:00:25 IST)
    p1_start = local_hhmm_to_ms(demo_date, "10:00")
    p1_end = p1_start + 25_000
    b.add_window("PAT-01", "seg_1", "Morning patrol & tech check-in", p1_start, p1_end)
    for s in range(25):
        t = p1_start + s * 1000
        b.add_tick(t, "PAT-01", "seg_1")
        b.add_telemetry(t, "PAT-01", "seg_1", battery_pct=92.0 - s * 0.1, heading_deg=110.0)
        if s == 2:
            b.add_visit_fact(t, "PAT-01", "seg_1", "VIS-001", VisitFactKind.check_in, "SUBJ-TECH-01")
            b.add_frame(t, "PAT-01", "seg_1", "Z01", [
                SimObservation(track_local="TECH1", phrase="person", motion=Motion.walking, object_zone="Z01", gate_side=GateSide.outside, subject_ref="SUBJ-TECH-01")
            ])
        elif s == 3:
            b.add_frame(t, "PAT-01", "seg_1", "Z01", [
                SimObservation(track_local="TECH1", phrase="person", motion=Motion.walking, object_zone="Z01", gate_side=GateSide.inside, subject_ref="SUBJ-TECH-01")
            ])
        elif 6 <= s <= 12:
            # Authorized technician in Z07 -> Allowed, NO alert!
            b.add_frame(t, "PAT-01", "seg_1", "Z07", [
                SimObservation(track_local="TECH1", phrase="person", motion=Motion.stationary, object_zone="Z07", subject_ref="SUBJ-TECH-01")
            ])
        elif 14 <= s <= 18:
            # Unverified person in restricted storage yard Z06 -> S04!
            b.add_frame(t, "PAT-01", "seg_1", "Z06", [
                SimObservation(track_local="UNK1", phrase="person", motion=Motion.walking, object_zone="Z06")
            ])
        elif s == 20:
            # Clear dock pad and normal empty frame
            b.add_frame(t, "PAT-01", "seg_1", "Z02", [
                SimObservation(track_local="CAR1", phrase="silver sedan car", motion=Motion.stationary, object_zone="Z02")
            ])
        else:
            b.add_frame(t, "PAT-01", "seg_1", "Z04", [])

    # Patrol 2: Deliveries & blue Ford F150 repeat entries + exit lane H01 (11:15:00 – 11:15:50 IST)
    p2_start = local_hhmm_to_ms(demo_date, "11:15")
    p2_end = p2_start + 50_000
    b.add_window("PAT-02", "seg_2", "Midday deliveries & repeat entries", p2_start, p2_end)
    for s in range(50):
        t = p2_start + s * 1000
        b.add_tick(t, "PAT-02", "seg_2")
        b.add_telemetry(t, "PAT-02", "seg_2", battery_pct=78.0 - s * 0.15, heading_deg=145.0, altitude_m=32.0)
        if s == 2:
            b.add_frame(t, "PAT-02", "seg_2", "Z01", [
                SimObservation(track_local="TRK_A", phrase="blue Ford F150 pickup truck", motion=Motion.moving, object_zone="Z01", gate_side=GateSide.outside, subject_ref="VEH-F150-01")
            ])
        elif s == 3:
            b.add_frame(t, "PAT-02", "seg_2", "Z01", [
                SimObservation(track_local="TRK_A", phrase="blue Ford F150 pickup truck", motion=Motion.moving, object_zone="Z01", gate_side=GateSide.inside, subject_ref="VEH-F150-01")
            ])
        elif s == 10:
            # First exit
            b.add_frame(t, "PAT-02", "seg_2", "Z01", [
                SimObservation(track_local="TRK_A", phrase="blue Ford F150 pickup truck", motion=Motion.moving, object_zone="Z01", gate_side=GateSide.outside, subject_ref="VEH-F150-01")
            ])
        elif s == 14:
            # Second entry
            b.add_frame(t, "PAT-02", "seg_2", "Z01", [
                SimObservation(track_local="TRK_B", phrase="blue Ford F150 pickup truck", motion=Motion.moving, object_zone="Z01", gate_side=GateSide.outside, subject_ref="VEH-F150-01")
            ])
        elif s == 15:
            b.add_frame(t, "PAT-02", "seg_2", "Z01", [
                SimObservation(track_local="TRK_B", phrase="blue Ford F150 pickup truck", motion=Motion.moving, object_zone="Z01", gate_side=GateSide.inside, subject_ref="VEH-F150-01")
            ])
        elif s == 20:
            # Second exit
            b.add_frame(t, "PAT-02", "seg_2", "Z01", [
                SimObservation(track_local="TRK_B", phrase="blue Ford F150 pickup truck", motion=Motion.moving, object_zone="Z01", gate_side=GateSide.outside, subject_ref="VEH-F150-01")
            ])
        elif s == 24:
            # Third entry -> triggers S03!
            b.add_frame(t, "PAT-02", "seg_2", "Z01", [
                SimObservation(track_local="TRK_C", phrase="blue Ford F150 pickup truck", motion=Motion.moving, object_zone="Z01", gate_side=GateSide.outside, subject_ref="VEH-F150-01")
            ])
        elif s == 25:
            b.add_frame(t, "PAT-02", "seg_2", "Z01", [
                SimObservation(track_local="TRK_C", phrase="blue Ford F150 pickup truck", motion=Motion.moving, object_zone="Z01", gate_side=GateSide.inside, subject_ref="VEH-F150-01")
            ])
        elif 28 <= s <= 46:
            # Vehicle stationary in Z05 exit lane for 18s -> triggers H01 at +15s (s=43)!
            b.add_frame(t, "PAT-02", "seg_2", "Z05", [
                SimObservation(track_local="TRK_C", phrase="blue Ford F150 pickup truck", motion=Motion.stationary, object_zone="Z05", feature="exit_lane", subject_ref="VEH-F150-01")
            ])
        elif s == 47:
            b.add_frame(t, "PAT-02", "seg_2", "Z05", [
                SimObservation(track_local="TRK_C", phrase="blue Ford F150 pickup truck", motion=Motion.moving, object_zone="Z05", subject_ref="VEH-F150-01")
            ], covered_features=["exit_lane"])
        else:
            b.add_frame(t, "PAT-02", "seg_2", "Z05", [])

    # Patrol 3: Dock obstacle (H04), smoke cue (E02), battery warning (O01) (16:10:00 – 16:10:30 IST)
    p3_start = local_hhmm_to_ms(demo_date, "16:10")
    p3_end = p3_start + 30_000
    b.add_window("PAT-03", "seg_3", "Afternoon safety & battery check", p3_start, p3_end)
    for s in range(30):
        t = p3_start + s * 1000
        b.add_tick(t, "PAT-03", "seg_3")
        batt = 23.0 - s * 0.45  # drops below 20% at s=7, below 10% at s=29
        b.add_telemetry(t, "PAT-03", "seg_3", battery_pct=batt, heading_deg=270.0, flight_state="returning" if batt < 18 else "patrolling")
        if 3 <= s <= 8:
            b.add_frame(t, "PAT-03", "seg_3", "Z08", [
                SimObservation(track_local="OBS1", phrase="wooden crate obstacle", motion=Motion.stationary, object_zone="Z08", feature="dock_pad")
            ])
        elif s == 9:
            b.add_frame(t, "PAT-03", "seg_3", "Z08", [], covered_features=["dock_pad"])
        elif 14 <= s <= 18:
            b.add_frame(t, "PAT-03", "seg_3", "Z07", [
                SimObservation(track_local="SMK1", phrase="smoke plume", motion=Motion.unknown, object_zone="Z07")
            ])
        elif s == 19:
            b.add_frame(t, "PAT-03", "seg_3", "Z07", [], covered_features=["Z07_clear"])
        else:
            b.add_frame(t, "PAT-03", "seg_3", "Z09", [])

    # Patrol 4: Midnight gate dwell crossing 23:59:30 -> 00:01:05 IST (triggers S01 at 00:01:00 IST)
    next_date = (datetime.strptime(demo_date, "%Y-%m-%d") + timedelta(days=1)).strftime("%Y-%m-%d")
    p4_start = local_hhmm_to_ms(demo_date, "23:59") + 30_000
    p4_end = local_hhmm_to_ms(next_date, "00:01") + 6_000  # 96 seconds
    b.add_window("PAT-04", "seg_4", "Midnight gate patrol", p4_start, p4_end)
    total_p4 = int((p4_end - p4_start) / 1000)
    for s in range(total_p4):
        t = p4_start + s * 1000
        b.add_tick(t, "PAT-04", "seg_4")
        b.add_telemetry(t, "PAT-04", "seg_4", battery_pct=86.0 - s * 0.05, heading_deg=180.0, altitude_m=24.0)
        if s <= 92:
            b.add_frame(t, "PAT-04", "seg_4", "Z01", [
                SimObservation(track_local="P7", phrase="person", motion=Motion.stationary, object_zone="Z01", gate_side=GateSide.outside)
            ])
        else:
            b.add_frame(t, "PAT-04", "seg_4", "Z01", [
                SimObservation(track_local="P7", phrase="person", motion=Motion.walking, object_zone="Z03", gate_side=GateSide.unknown)
            ])


def _gen_gate_wait(b: _Builder, start_ms: int, params: dict[str, Any]) -> None:
    duration_s = _validate_int(params, "duration_s", 120, 10, 600)
    motion_str = str(params.get("motion", "stationary"))
    if motion_str not in ("stationary", "walking"):
        raise ValueError("motion must be 'stationary' or 'walking'")
    motion = Motion(motion_str)
    gap_start_s = _validate_int(params, "gap_start_s", -1, -1, 580)
    gap_duration_s = _validate_int(params, "gap_duration_s", 4, 0, 30)

    # Include departure at d+1 and 2 buffer seconds
    end_ms = start_ms + (duration_s + 3) * 1000
    b.add_window("PAT-01", "seg_1", "Gate dwell patrol", start_ms, end_ms)
    for s in range(duration_s + 3):
        t = start_ms + s * 1000
        b.add_tick(t, "PAT-01", "seg_1")
        b.add_telemetry(t, "PAT-01", "seg_1", battery_pct=88.0 - s * 0.03, heading_deg=180.0, altitude_m=25.0)
        if gap_start_s >= 0 and gap_start_s <= s < gap_start_s + gap_duration_s:
            continue
        if s <= duration_s:
            b.add_frame(t, "PAT-01", "seg_1", "Z01", [
                SimObservation(track_local="P1", phrase="person", motion=motion, object_zone="Z01", gate_side=GateSide.outside)
            ])
        elif s == duration_s + 1:
            b.add_frame(t, "PAT-01", "seg_1", "Z01", [
                SimObservation(track_local="P1", phrase="person", motion=Motion.walking, object_zone="Z02", gate_side=GateSide.unknown)
            ])
        else:
            b.add_frame(t, "PAT-01", "seg_1", "Z01", [])


def _gen_vehicle_visits(b: _Builder, start_ms: int, params: dict[str, Any]) -> None:
    entries = _validate_int(params, "entries", 3, 1, 5)
    interval_min = _validate_int(params, "interval_min", 15, 1, 120)
    same_asset = bool(params.get("same_asset", True))

    for i in range(entries):
        pat_id = f"PAT-{i + 1:02d}"
        seg_id = f"seg_{i + 1}"
        w_start = start_ms + i * interval_min * 60_000
        w_end = w_start + 12_000
        b.add_window(pat_id, seg_id, f"Gate crossing window {i + 1}", w_start, w_end)
        subj = "VEH-F150-01" if same_asset else f"VEH-F150-{i + 1:02d}"
        for s in range(12):
            t = w_start + s * 1000
            b.add_tick(t, pat_id, seg_id)
            b.add_telemetry(t, pat_id, seg_id, battery_pct=90.0 - i * 4 - s * 0.1, heading_deg=90.0, altitude_m=28.0)
            if s == 2:
                b.add_frame(t, pat_id, seg_id, "Z01", [
                    SimObservation(track_local=f"TRK{i+1}", phrase="blue Ford F150 pickup truck", motion=Motion.moving, object_zone="Z01", gate_side=GateSide.outside, subject_ref=subj)
                ])
            elif s == 3:
                b.add_frame(t, pat_id, seg_id, "Z01", [
                    SimObservation(track_local=f"TRK{i+1}", phrase="blue Ford F150 pickup truck", motion=Motion.moving, object_zone="Z01", gate_side=GateSide.inside, subject_ref=subj)
                ])
            elif 5 <= s <= 7:
                b.add_frame(t, pat_id, seg_id, "Z05", [
                    SimObservation(track_local=f"TRK{i+1}", phrase="blue Ford F150 pickup truck", motion=Motion.unloading, object_zone="Z05", subject_ref=subj)
                ])
            elif s == 9:
                b.add_frame(t, pat_id, seg_id, "Z01", [
                    SimObservation(track_local=f"TRK{i+1}", phrase="blue Ford F150 pickup truck", motion=Motion.moving, object_zone="Z01", gate_side=GateSide.inside, subject_ref=subj)
                ])
            elif s == 10:
                b.add_frame(t, pat_id, seg_id, "Z01", [
                    SimObservation(track_local=f"TRK{i+1}", phrase="blue Ford F150 pickup truck", motion=Motion.moving, object_zone="Z01", gate_side=GateSide.outside, subject_ref=subj)
                ])
            else:
                b.add_frame(t, pat_id, seg_id, "Z01", [])


def _gen_service_visit(b: _Builder, demo_date: str, visits: list[VisitRecord], params: dict[str, Any]) -> None:
    visit_id = str(params.get("visit_id", "VIS-001"))
    visit = next((v for v in visits if v.visit_id == visit_id), None)
    if not visit:
        raise ValueError(f"Unknown visit_id: {visit_id}")
    checked_in = bool(params.get("checked_in", True))
    dest_zone = str(params.get("destination_zone", visit.approved_zones[-1]))
    overstay = bool(params.get("overstay", False))

    w1_start = visit.start_at_ms
    w1_end = w1_start + 15_000
    b.add_window("PAT-01", "seg_1", f"{visit.visit_id} arrival & zone observation", w1_start, w1_end)
    phrase = "person" if visit.subject_kind == "person" else "white delivery truck"
    subj = visit.default_subject_ref
    for s in range(15):
        t = w1_start + s * 1000
        b.add_tick(t, "PAT-01", "seg_1")
        b.add_telemetry(t, "PAT-01", "seg_1", battery_pct=94.0 - s * 0.1)
        if s == 1 and checked_in:
            b.add_visit_fact(t, "PAT-01", "seg_1", visit.visit_id, VisitFactKind.check_in, subj)
        if s == 2:
            b.add_frame(t, "PAT-01", "seg_1", "Z01", [
                SimObservation(track_local="V1", phrase=phrase, motion=Motion.moving, object_zone="Z01", gate_side=GateSide.outside, subject_ref=subj if checked_in else None)
            ])
        elif s == 3:
            b.add_frame(t, "PAT-01", "seg_1", "Z01", [
                SimObservation(track_local="V1", phrase=phrase, motion=Motion.moving, object_zone="Z01", gate_side=GateSide.inside, subject_ref=subj if checked_in else None)
            ])
        elif 6 <= s <= 11:
            b.add_frame(t, "PAT-01", "seg_1", dest_zone, [
                SimObservation(track_local="V1", phrase=phrase, motion=Motion.stationary, object_zone=dest_zone, subject_ref=subj if checked_in else None)
            ])
        else:
            b.add_frame(t, "PAT-01", "seg_1", "Z01", [])

    if overstay:
        w2_start = visit.end_at_ms + 20 * 60_000  # 5 min past 15-min departure allowance
        w2_end = w2_start + 10_000
        b.add_window("PAT-02", "seg_2", f"{visit.visit_id} overstay observation", w2_start, w2_end)
        for s in range(10):
            t = w2_start + s * 1000
            b.add_tick(t, "PAT-02", "seg_2")
            b.add_telemetry(t, "PAT-02", "seg_2", battery_pct=85.0 - s * 0.1)
            if 2 <= s <= 6:
                b.add_frame(t, "PAT-02", "seg_2", dest_zone, [
                    SimObservation(track_local="V2", phrase=phrase, motion=Motion.stationary, object_zone=dest_zone, subject_ref=subj if checked_in else None)
                ])
            else:
                b.add_frame(t, "PAT-02", "seg_2", dest_zone, [])


def _gen_safety(b: _Builder, start_ms: int, params: dict[str, Any]) -> None:
    hazard = str(params.get("hazard_type", "exit_lane"))
    zone = str(params.get("zone", "Z05"))
    duration_s = _validate_int(params, "duration_s", 25, 5, 120)
    end_ms = start_ms + (duration_s + 5) * 1000
    b.add_window("PAT-01", "seg_1", f"Safety check: {hazard}", start_ms, end_ms)

    for s in range(duration_s + 5):
        t = start_ms + s * 1000
        b.add_tick(t, "PAT-01", "seg_1")
        b.add_telemetry(t, "PAT-01", "seg_1", battery_pct=80.0 - s * 0.1, altitude_m=22.0)
        if 2 <= s <= 2 + duration_s:
            if hazard == "exit_lane":
                b.add_frame(t, "PAT-01", "seg_1", "Z05", [
                    SimObservation(track_local="TRK_H1", phrase="red truck", motion=Motion.stationary, object_zone="Z05", feature="exit_lane")
                ])
            elif hazard == "dock_pad":
                b.add_frame(t, "PAT-01", "seg_1", "Z08", [
                    SimObservation(track_local="PKG_H4", phrase="abandoned package obstacle", motion=Motion.stationary, object_zone="Z08", feature="dock_pad")
                ])
            elif hazard == "smoke":
                b.add_frame(t, "PAT-01", "seg_1", zone, [
                    SimObservation(track_local="SMK1", phrase="grey smoke plume", motion=Motion.unknown, object_zone=zone)
                ])
            elif hazard == "flame":
                b.add_frame(t, "PAT-01", "seg_1", zone, [
                    SimObservation(track_local="FLM1", phrase="bright flame fire", motion=Motion.unknown, object_zone=zone)
                ])
        elif s == 3 + duration_s:
            cleared = ["exit_lane"] if hazard == "exit_lane" else (["dock_pad"] if hazard == "dock_pad" else [])
            b.add_frame(t, "PAT-01", "seg_1", zone, [], covered_features=cleared)
        else:
            b.add_frame(t, "PAT-01", "seg_1", zone, [])


def _gen_drone_health(b: _Builder, start_ms: int, params: dict[str, Any]) -> None:
    batt_start = _validate_int(params, "battery_start_pct", 24, 5, 100)
    batt_drop = bool(params.get("battery_drop", True))
    t_gap = _validate_int(params, "telemetry_gap_s", 14, 0, 30)
    v_gap = _validate_int(params, "video_gap_s", 9, 0, 30)

    total_s = max(35, 10 + t_gap + v_gap + 10)
    end_ms = start_ms + total_s * 1000
    b.add_window("PAT-01", "seg_1", "Drone health & link-loss test", start_ms, end_ms)

    t_gap_start = 8
    v_gap_start = 12 + t_gap
    for s in range(total_s):
        t = start_ms + s * 1000
        b.add_tick(t, "PAT-01", "seg_1")

        # Telemetry
        if not (t_gap > 0 and t_gap_start <= s < t_gap_start + t_gap):
            if batt_drop:
                batt = max(6.0, batt_start - s * 0.7)
            else:
                batt = max(21.0, batt_start - s * 0.1)
            b.add_telemetry(
                t, "PAT-01", "seg_1",
                battery_pct=batt,
                flight_state="returning" if batt < 15 else "patrolling",
                signal_pct=max(35.0, 95.0 - s * 0.8),
            )

        # Video frames
        if not (v_gap > 0 and v_gap_start <= s < v_gap_start + v_gap):
            b.add_frame(t, "PAT-01", "seg_1", "Z09", [
                SimObservation(track_local="P_PER", phrase="person", motion=Motion.walking, object_zone="Z09")
            ] if 3 <= s <= 6 else [])


def _gen_recorded_replay(b: _Builder, start_ms: int, params: dict[str, Any]) -> None:
    asset_id = str(params.get("asset_id", "atlas_gate_demo"))
    if "/" in asset_id or "\\" in asset_id or ".." in asset_id:
        raise ValueError("Invalid asset_id")
    manifest_path = MEDIA_DIR / f"{asset_id}.manifest.json"
    if not manifest_path.is_file():
        raise ValueError(f"Recorded manifest not found for asset_id: {asset_id}")
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    duration_ms = int(data.get("duration_ms", 24_000))
    end_ms = start_ms + duration_ms
    b.add_window("PAT-REC1", "seg_rec1", f"Recorded replay: {data.get('title', asset_id)}", start_ms, end_ms)

    for fr in data.get("frames", []):
        offset_ms = int(fr.get("media_offset_ms", 0))
        t = start_ms + offset_ms
        b.add_tick(t, "PAT-REC1", "seg_rec1")
        b.add_telemetry(
            t, "PAT-REC1", "seg_rec1",
            battery_pct=91.0 - (offset_ms / 1000.0) * 0.12,
            altitude_m=26.0,
            speed_mps=0.4,
            flight_state="hovering",
            heading_deg=90.0,
            signal_pct=96.0,
        )
        obs = [
            SimObservation(
                track_local=o.get("track_local"),
                phrase=o.get("phrase", "unknown"),
                motion=Motion(o.get("motion", "unknown")),
                object_zone=o.get("object_zone"),
                gate_side=GateSide(o.get("gate_side", "unknown")),
                feature=o.get("feature"),
                subject_ref=o.get("subject_ref"),
                bbox=o.get("bbox"),
                score=o.get("score"),
            )
            for o in fr.get("observations", [])
        ]
        b.add_frame(
            t, "PAT-REC1", "seg_rec1", fr.get("camera_zone"), obs,
            covered_features=fr.get("covered_features", []),
            source="recorded",
            media_ref=asset_id,
            media_offset_ms=offset_ms,
        )
