"""M08: Run-scoped query service, frame flags, statistics, coverage, and evidence bundles."""

from __future__ import annotations

import json
from typing import Any

from .models import (
    DEPARTURE_ALLOWANCE_MS,
    POLICY_RULE_MAP,
    ZONE_MAP,
    ZONES,
    current_local_date_str,
    local_day_bounds_ms,
    ms_to_iso_z,
    ms_to_local_str,
)
from .storage import Storage


class QueryService:
    def __init__(self, storage: Storage):
        self.storage = storage

    def get_snapshot(self, run_id: str, session_id: str) -> dict[str, Any] | None:
        run = self.storage.get_run(run_id, session_id)
        if not run:
            return None
        with self.storage.read_conn() as conn:
            indexed_frames = conn.execute("SELECT COUNT(*) FROM frames WHERE run_id = ?", (run_id,)).fetchone()[0]
            unique_tracks = conn.execute("SELECT COUNT(*) FROM tracks WHERE run_id = ?", (run_id,)).fetchone()[0]
            total_events = conn.execute("SELECT COUNT(*) FROM events WHERE run_id = ?", (run_id,)).fetchone()[0]
            total_entries = conn.execute("SELECT COUNT(*) FROM events WHERE run_id = ? AND kind = 'entry'", (run_id,)).fetchone()[0]
            active_incidents = conn.execute(
                "SELECT COUNT(*) FROM incidents WHERE run_id = ? AND observation_state = 'active'", (run_id,)
            ).fetchone()[0]
            unobserved_incidents = conn.execute(
                "SELECT COUNT(*) FROM incidents WHERE run_id = ? AND observation_state = 'unobserved'", (run_id,)
            ).fetchone()[0]
            new_reviews = conn.execute(
                "SELECT COUNT(*) FROM incidents WHERE run_id = ? AND review_state = 'new'", (run_id,)
            ).fetchone()[0]
            open_gaps = conn.execute(
                "SELECT COUNT(*) FROM coverage_gaps WHERE run_id = ? AND end_at_ms IS NULL", (run_id,)
            ).fetchone()[0]

            latest_frame_row = conn.execute(
                "SELECT * FROM frames WHERE run_id = ? ORDER BY at_ms DESC, frame_id DESC LIMIT 1", (run_id,)
            ).fetchone()
            latest_frame = None
            if latest_frame_row:
                dets = conn.execute(
                    """
                    SELECT d.*, a.status AS access_status, a.reason_code AS access_reason
                    FROM detections d
                    LEFT JOIN access_at_capture a ON a.run_id = d.run_id AND a.detection_id = d.detection_id
                    WHERE d.run_id = ? AND d.frame_id = ?
                    """,
                    (run_id, latest_frame_row["frame_id"]),
                ).fetchall()
                latest_frame = {
                    "frame_id": latest_frame_row["frame_id"],
                    "segment_id": latest_frame_row["segment_id"],
                    "frame_no": latest_frame_row["frame_no"],
                    "at": ms_to_iso_z(latest_frame_row["at_ms"]),
                    "at_local": ms_to_local_str(latest_frame_row["at_ms"]),
                    "camera_zone": latest_frame_row["camera_zone"],
                    "camera_zone_name": ZONE_MAP[latest_frame_row["camera_zone"]].name if latest_frame_row["camera_zone"] in ZONE_MAP else None,
                    "description": latest_frame_row["description"],
                    "analysis_status": latest_frame_row["analysis_status"],
                    "telemetry_id": latest_frame_row["telemetry_id"],
                    "telemetry_quality": latest_frame_row["telemetry_quality"],
                    "telemetry_age_ms": latest_frame_row["telemetry_age_ms"],
                    "media_ref": latest_frame_row["media_ref"],
                    "media_offset_ms": latest_frame_row["media_offset_ms"],
                    "detections": [
                        {
                            "detection_id": d["detection_id"],
                            "track_id": d["track_id"],
                            "subject_ref": d["subject_ref"],
                            "source_phrase": d["source_phrase"],
                            "object_type": d["object_type"],
                            "color": d["color"],
                            "motion": d["motion"],
                            "object_zone": d["object_zone"],
                            "gate_side": d["gate_side"],
                            "feature": d["feature"],
                            "access_status": d["access_status"],
                            "bbox": json.loads(d["bbox_json"]) if d["bbox_json"] else None,
                            "score": d["score"],
                        }
                        for d in dets
                    ],
                }

            latest_tel_row = conn.execute(
                "SELECT * FROM telemetry WHERE run_id = ? ORDER BY at_ms DESC, source_seq DESC LIMIT 1", (run_id,)
            ).fetchone()
            latest_telemetry = None
            if latest_tel_row:
                age_ms = (run["committed_at_ms"] - latest_tel_row["at_ms"]) if run["committed_at_ms"] is not None else 0
                latest_telemetry = {
                    "telemetry_id": latest_tel_row["telemetry_id"],
                    "at": ms_to_iso_z(latest_tel_row["at_ms"]),
                    "at_local": ms_to_local_str(latest_tel_row["at_ms"], with_date=False),
                    "age_ms": age_ms,
                    "quality": "valid" if age_ms <= 2000 else "stale",
                    "battery_pct": latest_tel_row["battery_pct"],
                    "altitude_m": latest_tel_row["altitude_m"],
                    "speed_mps": latest_tel_row["speed_mps"],
                    "heading_deg": latest_tel_row["heading_deg"],
                    "signal_pct": latest_tel_row["signal_pct"],
                    "flight_state": latest_tel_row["flight_state"],
                }

            segs = conn.execute("SELECT * FROM segments WHERE run_id = ? ORDER BY start_at_ms", (run_id,)).fetchall()
            segments = [
                {
                    "segment_id": s["segment_id"],
                    "patrol_id": s["patrol_id"],
                    "label": s["label"],
                    "start_at": ms_to_iso_z(s["start_at_ms"]),
                    "end_at": ms_to_iso_z(s["end_at_ms"]),
                    "start_local": ms_to_local_str(s["start_at_ms"], with_date=False),
                    "end_local": ms_to_local_str(s["end_at_ms"], with_date=False),
                }
                for s in segs
            ]

            ref_ms = run["committed_at_ms"] if run["committed_at_ms"] is not None else run["start_at_ms"]
            return {
                "run_id": run["run_id"],
                "site_id": run["site_id"],
                "drone_id": run["drone_id"],
                "mode": run["mode"],
                "template_id": run["template_id"],
                "demo_date": run["demo_date"],
                "local_date": current_local_date_str(ref_ms),
                "policy_version": run["policy_version"],
                "parameters": json.loads(run["parameters_json"]),
                "status": run["status"],
                "speed": run["speed"],
                "revision": run["revision"],
                "cursor": run["cursor"],
                "total_batches": run["total_batches"],
                "committed_at": ms_to_iso_z(run["committed_at_ms"]),
                "committed_at_local": ms_to_local_str(run["committed_at_ms"]),
                "active_segment_id": run["active_segment_id"],
                "counts": {
                    "indexed_frames": indexed_frames,
                    "unique_tracks": unique_tracks,
                    "total_events": total_events,
                    "total_entries": total_entries,
                    "active_incidents": active_incidents,
                    "unobserved_incidents": unobserved_incidents,
                    "new_reviews": new_reviews,
                    "open_gaps": open_gaps,
                },
                "latest_frame": latest_frame,
                "latest_telemetry": latest_telemetry,
                "segments": segments,
            }

    def list_frames(
        self,
        run_id: str,
        *,
        object_type: str | None = None,
        color: str | None = None,
        zone: str | None = None,
        motion: str | None = None,
        access_status: str | None = None,
        telemetry_quality: str | None = None,
        tag: str | None = None,
        q: str | None = None,
        from_ms: int | None = None,
        to_ms: int | None = None,
        limit: int = 25,
        offset: int = 0,
    ) -> dict[str, Any]:
        limit = max(1, min(100, limit))
        where = ["f.run_id = ?"]
        params: list[Any] = [run_id]

        if from_ms is not None:
            where.append("f.at_ms >= ?")
            params.append(from_ms)
        if to_ms is not None:
            where.append("f.at_ms <= ?")
            params.append(to_ms)
        if telemetry_quality:
            where.append("f.telemetry_quality = ?")
            params.append(telemetry_quality)
        if q:
            where.append("(LOWER(f.description) LIKE ? OR f.frame_id = ?)")
            params.extend([f"%{q.lower()}%", q])

        # Use EXISTS for same-detection filtering per section 8.1
        det_conds: list[str] = ["d.run_id = f.run_id", "d.frame_id = f.frame_id"]
        if object_type == "vehicle":
            det_conds.append("d.object_type IN ('truck', 'car', 'motorcycle')")
        elif object_type:
            det_conds.append("d.object_type = ?")
            params.append(object_type)
        if color:
            det_conds.append("LOWER(d.color) = ?")
            params.append(color.lower())
        if zone:
            det_conds.append("d.object_zone = ?")
            params.append(zone)
        if motion:
            det_conds.append("d.motion = ?")
            params.append(motion)
        if access_status:
            det_conds.append(
                "EXISTS (SELECT 1 FROM access_at_capture a WHERE a.run_id = d.run_id AND a.detection_id = d.detection_id AND a.status = ?)"
            )
            params.append(access_status)
        if any((object_type, color, zone, motion, access_status)):
            where.append(f"EXISTS (SELECT 1 FROM detections d WHERE {' AND '.join(det_conds)})")

        if tag:
            where.append(
                """
                EXISTS (
                    SELECT 1 FROM event_evidence ee
                    JOIN event_tags et ON et.run_id = ee.run_id AND et.event_id = ee.event_id
                    WHERE ee.run_id = f.run_id AND ee.target_type = 'frame' AND ee.target_id = f.frame_id
                    AND et.category = ?
                )
                """
            )
            params.append(tag)

        where_sql = " AND ".join(where)
        with self.storage.read_conn() as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM frames f WHERE {where_sql}", params).fetchone()[0]
            rows = conn.execute(
                f"SELECT f.* FROM frames f WHERE {where_sql} ORDER BY f.at_ms DESC, f.frame_id DESC LIMIT ? OFFSET ?",
                params + [limit, offset],
            ).fetchall()

            items = []
            for r in rows:
                dets = conn.execute(
                    """
                    SELECT d.*, a.status AS access_status
                    FROM detections d
                    LEFT JOIN access_at_capture a ON a.run_id = d.run_id AND a.detection_id = d.detection_id
                    WHERE d.run_id = ? AND d.frame_id = ?
                    """,
                    (run_id, r["frame_id"]),
                ).fetchall()
                ev_tags = conn.execute(
                    """
                    SELECT DISTINCT et.category
                    FROM event_evidence ee
                    JOIN event_tags et ON et.run_id = ee.run_id AND et.event_id = ee.event_id
                    WHERE ee.run_id = ? AND ee.target_type = 'frame' AND ee.target_id = ?
                    """,
                    (run_id, r["frame_id"]),
                ).fetchall()
                tag_set = {t["category"] for t in ev_tags}
                items.append({
                    "frame_id": r["frame_id"],
                    "segment_id": r["segment_id"],
                    "frame_no": r["frame_no"],
                    "at": ms_to_iso_z(r["at_ms"]),
                    "at_local": ms_to_local_str(r["at_ms"]),
                    "camera_zone": r["camera_zone"],
                    "description": r["description"],
                    "analysis_status": r["analysis_status"],
                    "telemetry_id": r["telemetry_id"],
                    "telemetry_quality": r["telemetry_quality"],
                    "telemetry_age_ms": r["telemetry_age_ms"],
                    "media_ref": r["media_ref"],
                    "media_offset_ms": r["media_offset_ms"],
                    "detection_count": len(dets),
                    "detections": [
                        {
                            "detection_id": d["detection_id"],
                            "track_id": d["track_id"],
                            "source_phrase": d["source_phrase"],
                            "object_type": d["object_type"],
                            "color": d["color"],
                            "motion": d["motion"],
                            "object_zone": d["object_zone"],
                            "gate_side": d["gate_side"],
                            "feature": d["feature"],
                            "access_status": d["access_status"],
                            "bbox": json.loads(d["bbox_json"]) if d["bbox_json"] else None,
                            "score": d["score"],
                        }
                        for d in dets
                    ],
                    "tags": sorted(tag_set),
                })

            return {"items": items, "total": total, "limit": limit, "offset": offset}

    def get_frame_detail(self, run_id: str, frame_id: str) -> dict[str, Any] | None:
        with self.storage.read_conn() as conn:
            r = conn.execute("SELECT * FROM frames WHERE run_id = ? AND frame_id = ?", (run_id, frame_id)).fetchone()
            if not r:
                return None
            tel = None
            if r["telemetry_id"]:
                t = conn.execute(
                    "SELECT * FROM telemetry WHERE run_id = ? AND telemetry_id = ?", (run_id, r["telemetry_id"])
                ).fetchone()
                if t:
                    tel = {
                        "telemetry_id": t["telemetry_id"],
                        "at": ms_to_iso_z(t["at_ms"]),
                        "at_local": ms_to_local_str(t["at_ms"], with_date=False),
                        "quality": r["telemetry_quality"],
                        "age_ms": r["telemetry_age_ms"],
                        "battery_pct": t["battery_pct"],
                        "altitude_m": t["altitude_m"],
                        "speed_mps": t["speed_mps"],
                        "heading_deg": t["heading_deg"],
                        "signal_pct": t["signal_pct"],
                        "flight_state": t["flight_state"],
                    }
            dets = conn.execute(
                """
                SELECT d.*, a.status AS access_status, a.visit_id, a.zone_ok, a.time_ok, a.reason_code AS access_reason
                FROM detections d
                LEFT JOIN access_at_capture a ON a.run_id = d.run_id AND a.detection_id = d.detection_id
                WHERE d.run_id = ? AND d.frame_id = ?
                """,
                (run_id, frame_id),
            ).fetchall()
            linked_events = conn.execute(
                """
                SELECT DISTINCT e.event_id, e.kind, e.summary, e.triggered_at_ms, ee.role
                FROM event_evidence ee
                JOIN events e ON e.run_id = ee.run_id AND e.event_id = ee.event_id
                WHERE ee.run_id = ? AND ee.target_type = 'frame' AND ee.target_id = ?
                ORDER BY e.triggered_at_ms DESC
                """,
                (run_id, frame_id),
            ).fetchall()
            ev_tags = conn.execute(
                """
                SELECT DISTINCT et.category
                FROM event_evidence ee
                JOIN event_tags et ON et.run_id = ee.run_id AND et.event_id = ee.event_id
                WHERE ee.run_id = ? AND ee.target_type = 'frame' AND ee.target_id = ?
                """,
                (run_id, frame_id),
            ).fetchall()
            tag_set = {t["category"] for t in ev_tags}
            has_restricted = any(d["object_zone"] in ("Z06", "Z07", "Z08") for d in dets)
            has_unverified = any(d["access_status"] in ("unverified", "expired", "out_of_scope") for d in dets)

            flags = {
                "normal_activity": "yes" if "normal_activity" in tag_set else ("no" if r["analysis_status"] == "analysed" else "unknown"),
                "suspicious": "yes" if "suspicious" in tag_set else ("no" if r["analysis_status"] == "analysed" else "unknown"),
                "hazardous": "yes" if "hazardous" in tag_set else ("no" if r["analysis_status"] == "analysed" else "unknown"),
                "emergency": "yes" if "emergency" in tag_set else ("no" if r["analysis_status"] == "analysed" else "unknown"),
                "operational": "yes" if "operational" in tag_set else ("no" if r["analysis_status"] == "analysed" else "unknown"),
                "restricted_zone": "yes" if has_restricted else "no",
                "unverified_access": "yes" if has_unverified else "no",
            }
            return {
                "frame_id": r["frame_id"],
                "segment_id": r["segment_id"],
                "patrol_id": r["patrol_id"],
                "frame_no": r["frame_no"],
                "at": ms_to_iso_z(r["at_ms"]),
                "at_local": ms_to_local_str(r["at_ms"]),
                "camera_zone": r["camera_zone"],
                "description": r["description"],
                "analysis_status": r["analysis_status"],
                "media_ref": r["media_ref"],
                "media_offset_ms": r["media_offset_ms"],
                "covered_features": json.loads(r["covered_features_json"]),
                "telemetry": tel or {"telemetry_id": None, "quality": "missing", "age_ms": None},
                "flags": flags,
                "detections": [
                    {
                        "detection_id": d["detection_id"],
                        "track_id": d["track_id"],
                        "subject_ref": d["subject_ref"],
                        "source_phrase": d["source_phrase"],
                        "object_type": d["object_type"],
                        "color": d["color"],
                        "attributes": json.loads(d["attributes_json"]),
                        "motion": d["motion"],
                        "object_zone": d["object_zone"],
                        "gate_side": d["gate_side"],
                        "feature": d["feature"],
                        "access_status": d["access_status"],
                        "visit_id": d["visit_id"],
                        "access_reason": d["access_reason"],
                        "bbox": json.loads(d["bbox_json"]) if d["bbox_json"] else None,
                        "score": d["score"],
                    }
                    for d in dets
                ],
                "linked_events": [
                    {
                        "event_id": e["event_id"],
                        "kind": e["kind"],
                        "role": e["role"],
                        "summary": e["summary"],
                        "at_local": ms_to_local_str(e["triggered_at_ms"]),
                    }
                    for e in linked_events
                ],
            }

    def list_events(
        self,
        run_id: str,
        *,
        kind: str | None = None,
        from_ms: int | None = None,
        to_ms: int | None = None,
        category: str | None = None,
        object_type: str | None = None,
        color: str | None = None,
        zone: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        limit = max(1, min(100, limit))
        where = ["e.run_id = ?"]
        params: list[Any] = [run_id]
        if from_ms is not None:
            where.append("e.triggered_at_ms >= ?")
            params.append(from_ms)
        if to_ms is not None:
            where.append("e.triggered_at_ms <= ?")
            params.append(to_ms)
        if kind == "tracked_sighting":
            where.append("e.kind = 'sighting' AND e.track_id IS NOT NULL")
        elif kind:
            where.append("e.kind = ?")
            params.append(kind)
        if object_type == "vehicle":
            where.append("e.object_type IN ('truck', 'car', 'motorcycle')")
        elif object_type:
            where.append("e.object_type = ?")
            params.append(object_type)
        if color:
            where.append("LOWER(e.color) = ?")
            params.append(color.lower())
        if zone:
            where.append("e.zone = ?")
            params.append(zone)
        if category:
            where.append(
                "EXISTS (SELECT 1 FROM event_tags et WHERE et.run_id = e.run_id AND et.event_id = e.event_id AND et.category = ?)"
            )
            params.append(category)

        where_sql = " AND ".join(where)
        with self.storage.read_conn() as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM events e WHERE {where_sql}", params).fetchone()[0]
            rows = conn.execute(
                f"SELECT e.* FROM events e WHERE {where_sql} ORDER BY e.triggered_at_ms DESC, e.event_id DESC LIMIT ? OFFSET ?",
                params + [limit, offset],
            ).fetchall()
            items = []
            for r in rows:
                tags = [
                    t["category"]
                    for t in conn.execute(
                        "SELECT category FROM event_tags WHERE run_id = ? AND event_id = ?", (run_id, r["event_id"])
                    ).fetchall()
                ]
                frame_refs = [
                    ev["target_id"]
                    for ev in conn.execute(
                        "SELECT target_id FROM event_evidence WHERE run_id = ? AND event_id = ? AND target_type = 'frame' ORDER BY at_ms",
                        (run_id, r["event_id"]),
                    ).fetchall()
                ]
                items.append({
                    "event_id": r["event_id"],
                    "kind": r["kind"],
                    "zone": r["zone"],
                    "track_id": r["track_id"],
                    "subject_ref": r["subject_ref"],
                    "object_type": r["object_type"],
                    "color": r["color"],
                    "access_status": r["access_status"],
                    "started_at": ms_to_iso_z(r["started_at_ms"]),
                    "triggered_at": ms_to_iso_z(r["triggered_at_ms"]),
                    "triggered_at_local": ms_to_local_str(r["triggered_at_ms"]),
                    "summary": r["summary"],
                    "tags": tags,
                    "frame_ids": list(dict.fromkeys(frame_refs))[:10],
                })
            return {"items": items, "total": total, "limit": limit, "offset": offset}

    def list_incidents(
        self,
        run_id: str,
        *,
        category: str | None = None,
        severity: str | None = None,
        observation_state: str | None = None,
        review_state: str | None = None,
        limit: int = 50,
    ) -> dict[str, Any]:
        where = ["run_id = ?"]
        params: list[Any] = [run_id]
        if category:
            where.append("category = ?")
            params.append(category)
        if severity:
            where.append("current_severity = ?")
            params.append(severity)
        if observation_state:
            where.append("observation_state = ?")
            params.append(observation_state)
        if review_state:
            where.append("review_state = ?")
            params.append(review_state)

        where_sql = " AND ".join(where)
        with self.storage.read_conn() as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM incidents WHERE {where_sql}", params).fetchone()[0]
            rows = conn.execute(
                f"""
                SELECT * FROM incidents WHERE {where_sql}
                ORDER BY
                    CASE current_severity WHEN 'critical' THEN 4 WHEN 'high' THEN 3 WHEN 'medium' THEN 2 ELSE 1 END DESC,
                    CASE observation_state WHEN 'active' THEN 3 WHEN 'unobserved' THEN 2 ELSE 1 END DESC,
                    first_triggered_at_ms DESC
                LIMIT ?
                """,
                params + [limit],
            ).fetchall()
            items = [
                {
                    "incident_id": r["incident_id"],
                    "event_id": r["event_id"],
                    "rule_id": r["rule_id"],
                    "family": r["family"],
                    "category": r["category"],
                    "zone": r["zone"],
                    "zone_name": ZONE_MAP[r["zone"]].name if r["zone"] in ZONE_MAP else r["zone"],
                    "track_id": r["track_id"],
                    "subject_ref": r["subject_ref"],
                    "started_at": ms_to_iso_z(r["started_at_ms"]),
                    "started_at_local": ms_to_local_str(r["started_at_ms"]),
                    "first_triggered_at": ms_to_iso_z(r["first_triggered_at_ms"]),
                    "first_triggered_at_local": ms_to_local_str(r["first_triggered_at_ms"]),
                    "last_supported_at_local": ms_to_local_str(r["last_supported_at_ms"]),
                    "ended_at_local": ms_to_local_str(r["ended_at_ms"]),
                    "current_severity": r["current_severity"],
                    "peak_severity": r["peak_severity"],
                    "observation_state": r["observation_state"],
                    "review_state": r["review_state"],
                    "latest_change_id": r["latest_change_id"],
                    "latest_alert_change_id": r["latest_alert_change_id"],
                    "title": r["title"],
                    "reason": r["reason"],
                    "recommendation": r["recommendation"],
                    "measured_value": r["measured_value"],
                    "threshold_value": r["threshold_value"],
                    "unit": r["unit"],
                }
                for r in rows
            ]
            return {"items": items, "total": total}

    def get_incident_evidence(self, run_id: str, incident_id: str) -> dict[str, Any] | None:
        with self.storage.read_conn() as conn:
            inc = conn.execute(
                "SELECT * FROM incidents WHERE run_id = ? AND incident_id = ?", (run_id, incident_id)
            ).fetchone()
            if not inc:
                return None
            ev_rows = conn.execute(
                "SELECT * FROM event_evidence WHERE run_id = ? AND event_id = ? ORDER BY at_ms, id",
                (run_id, inc["event_id"]),
            ).fetchall()
            changes = conn.execute(
                "SELECT * FROM incident_changes WHERE run_id = ? AND incident_id = ? ORDER BY event_time_ms, revision",
                (run_id, incident_id),
            ).fetchall()

            evidence_items = []
            for er in ev_rows:
                detail: dict[str, Any] = {}
                if er["target_type"] == "frame":
                    fr = conn.execute(
                        "SELECT frame_id, at_ms, description, telemetry_id, telemetry_quality, telemetry_age_ms FROM frames WHERE run_id = ? AND frame_id = ?",
                        (run_id, er["target_id"]),
                    ).fetchone()
                    if fr:
                        detail = {
                            "description": fr["description"],
                            "telemetry_id": fr["telemetry_id"],
                            "telemetry_quality": fr["telemetry_quality"],
                            "telemetry_age_ms": fr["telemetry_age_ms"],
                        }
                elif er["target_type"] == "event":
                    event = conn.execute(
                        "SELECT summary FROM events WHERE run_id = ? AND event_id = ?",
                        (run_id, er["target_id"]),
                    ).fetchone()
                    if event:
                        refs = conn.execute(
                            """SELECT target_id FROM event_evidence
                               WHERE run_id = ? AND event_id = ? AND target_type = 'frame'
                               ORDER BY at_ms, id""",
                            (run_id, er["target_id"]),
                        )
                        detail = {"summary": event["summary"], "frame_ids": [r["target_id"] for r in refs]}
                elif er["target_type"] == "telemetry":
                    tr = conn.execute(
                        "SELECT * FROM telemetry WHERE run_id = ? AND telemetry_id = ?", (run_id, er["target_id"])
                    ).fetchone()
                    if tr:
                        detail = {
                            "battery_pct": tr["battery_pct"],
                            "altitude_m": tr["altitude_m"],
                            "speed_mps": tr["speed_mps"],
                            "signal_pct": tr["signal_pct"],
                            "flight_state": tr["flight_state"],
                        }
                elif er["target_type"] == "gap":
                    gr = conn.execute(
                        "SELECT * FROM coverage_gaps WHERE run_id = ? AND gap_id = ?", (run_id, er["target_id"])
                    ).fetchone()
                    if gr:
                        detail = {
                            "feed": gr["feed"],
                            "cause": gr["cause"],
                            "start_at_local": ms_to_local_str(gr["start_at_ms"]),
                            "end_at_local": ms_to_local_str(gr["end_at_ms"]),
                        }
                evidence_items.append({
                    "role": er["role"],
                    "target_type": er["target_type"],
                    "target_id": er["target_id"],
                    "detection_id": er["detection_id"],
                    "at": ms_to_iso_z(er["at_ms"]),
                    "at_local": ms_to_local_str(er["at_ms"]),
                    "detail": detail,
                })

            rule = POLICY_RULE_MAP.get(inc["rule_id"])
            return {
                "incident": {
                    "incident_id": inc["incident_id"],
                    "rule_id": inc["rule_id"],
                    "policy_version": inc["policy_version"],
                    "rule_condition": rule.condition if rule else "",
                    "category": inc["category"],
                    "title": inc["title"],
                    "reason": inc["reason"],
                    "recommendation": inc["recommendation"],
                    "zone": inc["zone"],
                    "zone_name": ZONE_MAP[inc["zone"]].name if inc["zone"] in ZONE_MAP else inc["zone"],
                    "track_id": inc["track_id"],
                    "subject_ref": inc["subject_ref"],
                    "current_severity": inc["current_severity"],
                    "peak_severity": inc["peak_severity"],
                    "observation_state": inc["observation_state"],
                    "review_state": inc["review_state"],
                    "latest_alert_change_id": inc["latest_alert_change_id"],
                    "started_at_local": ms_to_local_str(inc["started_at_ms"]),
                    "first_triggered_at_local": ms_to_local_str(inc["first_triggered_at_ms"]),
                    "last_supported_at_local": ms_to_local_str(inc["last_supported_at_ms"]),
                    "ended_at_local": ms_to_local_str(inc["ended_at_ms"]),
                    "measured_value": inc["measured_value"],
                    "threshold_value": inc["threshold_value"],
                    "unit": inc["unit"],
                },
                "evidence": evidence_items,
                "changes": [
                    {
                        "change_id": c["change_id"],
                        "revision": c["revision"],
                        "change_kind": c["change_kind"],
                        "severity": c["severity"],
                        "reason": c["reason"],
                        "actor": c["actor"],
                        "at_local": ms_to_local_str(c["event_time_ms"]),
                    }
                    for c in changes
                ],
            }

    def get_visits(self, run_id: str) -> list[dict[str, Any]]:
        with self.storage.read_conn() as conn:
            visits = conn.execute("SELECT * FROM visits WHERE run_id = ? ORDER BY start_at_ms", (run_id,)).fetchall()
            facts = conn.execute("SELECT * FROM visit_facts WHERE run_id = ? ORDER BY at_ms, source_seq", (run_id,)).fetchall()
            facts_by_visit: dict[str, list[dict[str, Any]]] = {}
            for f in facts:
                facts_by_visit.setdefault(f["visit_id"], []).append({
                    "fact_id": f["fact_id"],
                    "kind": f["kind"],
                    "subject_ref": f["subject_ref"],
                    "at_local": ms_to_local_str(f["at_ms"]),
                })
            out = []
            for v in visits:
                vf = facts_by_visit.get(v["visit_id"], [])
                status = "scheduled"
                if any(x["kind"] == "cancel" for x in vf):
                    status = "cancelled"
                elif any(x["kind"] == "check_out" for x in vf):
                    status = "checked_out"
                elif any(x["kind"] == "check_in" for x in vf):
                    status = "checked_in"
                out.append({
                    "visit_id": v["visit_id"],
                    "purpose": v["purpose"],
                    "subject_kind": v["subject_kind"],
                    "default_subject_ref": v["default_subject_ref"],
                    "start_local": ms_to_local_str(v["start_at_ms"]),
                    "end_local": ms_to_local_str(v["end_at_ms"]),
                    "grace_end_local": ms_to_local_str(v["end_at_ms"] + DEPARTURE_ALLOWANCE_MS),
                    "approved_zones": json.loads(v["approved_zones_json"]),
                    "status": status,
                    "facts": vf,
                })
            return out

    def get_coverage(self, run_id: str) -> dict[str, Any]:
        with self.storage.read_conn() as conn:
            segs = conn.execute("SELECT * FROM segments WHERE run_id = ? ORDER BY start_at_ms", (run_id,)).fetchall()
            gaps = conn.execute("SELECT * FROM coverage_gaps WHERE run_id = ? ORDER BY start_at_ms", (run_id,)).fetchall()
            tel_count = conn.execute("SELECT COUNT(*) FROM telemetry WHERE run_id = ?", (run_id,)).fetchone()[0]
            frame_count = conn.execute("SELECT COUNT(*) FROM frames WHERE run_id = ?", (run_id,)).fetchone()[0]
            missing_tel_frames = conn.execute(
                "SELECT COUNT(*) FROM frames WHERE run_id = ? AND telemetry_quality = 'missing'", (run_id,)
            ).fetchone()[0]
            stale_tel_frames = conn.execute(
                "SELECT COUNT(*) FROM frames WHERE run_id = ? AND telemetry_quality = 'stale'", (run_id,)
            ).fetchone()[0]
            return {
                "scheduled_segments": [
                    {
                        "segment_id": s["segment_id"],
                        "patrol_id": s["patrol_id"],
                        "label": s["label"],
                        "start_local": ms_to_local_str(s["start_at_ms"]),
                        "end_local": ms_to_local_str(s["end_at_ms"]),
                    }
                    for s in segs
                ],
                "gaps": [
                    {
                        "gap_id": g["gap_id"],
                        "segment_id": g["segment_id"],
                        "feed": g["feed"],
                        "cause": g["cause"],
                        "start_local": ms_to_local_str(g["start_at_ms"]),
                        "end_local": ms_to_local_str(g["end_at_ms"]),
                        "open": g["end_at_ms"] is None,
                    }
                    for g in gaps
                ],
                "telemetry_samples": tel_count,
                "indexed_frames": frame_count,
                "frames_with_stale_telemetry": stale_tel_frames,
                "frames_with_missing_telemetry": missing_tel_frames,
            }

    def get_statistics(self, run_id: str) -> dict[str, Any]:
        with self.storage.read_conn() as conn:
            by_cat = {
                r["category"]: r["cnt"]
                for r in conn.execute(
                    "SELECT category, COUNT(*) AS cnt FROM incidents WHERE run_id = ? GROUP BY category", (run_id,)
                ).fetchall()
            }
            by_rule = {
                r["rule_id"]: r["cnt"]
                for r in conn.execute(
                    "SELECT rule_id, COUNT(*) AS cnt FROM incidents WHERE run_id = ? GROUP BY rule_id", (run_id,)
                ).fetchall()
            }
            by_obj = {
                r["object_type"]: r["cnt"]
                for r in conn.execute(
                    "SELECT object_type, COUNT(DISTINCT frame_id) AS cnt FROM detections WHERE run_id = ? GROUP BY object_type",
                    (run_id,),
                ).fetchall()
            }
            entries = conn.execute("SELECT COUNT(*) FROM events WHERE run_id = ? AND kind = 'entry'", (run_id,)).fetchone()[0]
            exits = conn.execute("SELECT COUNT(*) FROM events WHERE run_id = ? AND kind = 'exit'", (run_id,)).fetchone()[0]
            return {
                "incidents_by_category": by_cat,
                "incidents_by_rule": by_rule,
                "frames_by_object_type": by_obj,
                "entries": entries,
                "exits": exits,
            }

    def get_report(self, run_id: str, date_filter: str | None = None) -> dict[str, Any]:
        """Build a detailed daily or full-week report grouped by local IST date with frame citations."""
        with self.storage.read_conn() as conn:
            frames = conn.execute("SELECT frame_id, at_ms, camera_zone, description FROM frames WHERE run_id = ? ORDER BY at_ms", (run_id,)).fetchall()
            events = conn.execute("SELECT event_id, kind, zone, triggered_at_ms, summary, object_type, color FROM events WHERE run_id = ? ORDER BY triggered_at_ms", (run_id,)).fetchall()
            incs = conn.execute("SELECT * FROM incidents WHERE run_id = ? ORDER BY first_triggered_at_ms", (run_id,)).fetchall()
            gaps = conn.execute("SELECT * FROM coverage_gaps WHERE run_id = ? ORDER BY start_at_ms", (run_id,)).fetchall()
            dets = conn.execute(
                "SELECT d.object_type, d.color, d.source_phrase, d.attributes_json, f.at_ms, f.frame_id FROM detections d JOIN frames f ON f.run_id = d.run_id AND f.frame_id = d.frame_id WHERE d.run_id = ?",
                (run_id,),
            ).fetchall()

            days: dict[str, dict[str, Any]] = {}

            def _ensure_day(dstr: str) -> dict[str, Any]:
                if dstr not in days:
                    days[dstr] = {
                        "date": dstr,
                        "frame_count": 0,
                        "event_count": 0,
                        "entry_count": 0,
                        "incident_count": 0,
                        "gap_count": 0,
                        "vehicles_seen": [],
                        "usual_events": [],
                        "unusual_incidents": [],
                    }
                return days[dstr]

            for f in frames:
                dstr = current_local_date_str(f["at_ms"])
                if date_filter and dstr != date_filter:
                    continue
                _ensure_day(dstr)["frame_count"] += 1

            seen_veh: dict[str, set[str]] = {}
            for d in dets:
                if d["object_type"] not in ("truck", "car", "motorcycle"):
                    continue
                dstr = current_local_date_str(d["at_ms"])
                if date_filter and dstr != date_filter:
                    continue
                attrs = json.loads(d["attributes_json"] or "{}")
                desc = d["source_phrase"]
                if attrs.get("cargo"):
                    desc += f" [cargo: {attrs['cargo']}]"
                bucket = seen_veh.setdefault(dstr, set())
                if desc not in bucket:
                    bucket.add(desc)
                    _ensure_day(dstr)["vehicles_seen"].append({"description": desc, "frame_id": d["frame_id"], "attributes": attrs})

            for ev in events:
                dstr = current_local_date_str(ev["triggered_at_ms"])
                if date_filter and dstr != date_filter:
                    continue
                day_b = _ensure_day(dstr)
                day_b["event_count"] += 1
                if ev["kind"] == "entry":
                    day_b["entry_count"] += 1
                if ev["kind"] in ("check_in", "entry", "exit", "sighting") and len(day_b["usual_events"]) < 8:
                    day_b["usual_events"].append({
                        "event_id": ev["event_id"],
                        "kind": ev["kind"],
                        "at_local": ms_to_local_str(ev["triggered_at_ms"], with_date=False),
                        "summary": ev["summary"],
                    })

            for inc in incs:
                dstr = current_local_date_str(inc["first_triggered_at_ms"])
                if date_filter and dstr != date_filter:
                    continue
                f_refs = [
                    r["target_id"]
                    for r in conn.execute(
                        "SELECT target_id FROM event_evidence WHERE run_id = ? AND event_id = ? AND target_type = 'frame' ORDER BY at_ms LIMIT 4",
                        (run_id, inc["event_id"]),
                    ).fetchall()
                ]
                day_b = _ensure_day(dstr)
                day_b["incident_count"] += 1
                day_b["unusual_incidents"].append({
                    "incident_id": inc["incident_id"],
                    "rule_id": inc["rule_id"],
                    "category": inc["category"],
                    "severity": inc["current_severity"],
                    "title": inc["title"],
                    "reason": inc["reason"],
                    "recommendation": inc["recommendation"],
                    "zone_name": ZONE_MAP[inc["zone"]].name if inc["zone"] in ZONE_MAP else (inc["zone"] or "Device / Link"),
                    "at_local": ms_to_local_str(inc["first_triggered_at_ms"]),
                    "frame_ids": list(dict.fromkeys(f_refs)),
                })

            for g in gaps:
                dstr = current_local_date_str(g["start_at_ms"])
                if date_filter and dstr != date_filter:
                    continue
                _ensure_day(dstr)["gap_count"] += 1

            ordered_days = [days[k] for k in sorted(days.keys())]
            return {
                "scope": "day" if date_filter else "week",
                "date_filter": date_filter,
                "total_days": len(ordered_days),
                "total_frames": sum(d["frame_count"] for d in ordered_days),
                "total_entries": sum(d["entry_count"] for d in ordered_days),
                "total_incidents": sum(d["incident_count"] for d in ordered_days),
                "total_gaps": sum(d["gap_count"] for d in ordered_days),
                "days": ordered_days,
            }
