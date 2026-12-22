"""M06: SQLite WAL persistence, foreign keys, indexed schema, and atomic batch commits."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .models import (
    DRONE_ID,
    POLICY_VERSION,
    SCHEMA_VERSION,
    SITE_ID,
    SITE_VERSION,
    AccessAssessment,
    JoinedFrame,
    PatrolWindow,
    RunStatus,
    TelemetrySample,
    VisitFact,
    VisitRecord,
)
from .context import DerivedEvent
from .policy import ActiveIncident, PolicyOutput

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    csrf_token TEXT NOT NULL,
    created_at_ms INTEGER NOT NULL,
    expires_at_ms INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    site_id TEXT NOT NULL,
    drone_id TEXT NOT NULL,
    mode TEXT NOT NULL,
    template_id TEXT NOT NULL,
    demo_date TEXT NOT NULL,
    start_at_ms INTEGER NOT NULL,
    seed INTEGER NOT NULL,
    parameters_json TEXT NOT NULL,
    schema_version INTEGER NOT NULL,
    site_version INTEGER NOT NULL,
    policy_version TEXT NOT NULL,
    status TEXT NOT NULL,
    speed INTEGER NOT NULL DEFAULT 10,
    revision INTEGER NOT NULL DEFAULT 0,
    cursor INTEGER NOT NULL DEFAULT 0,
    total_batches INTEGER NOT NULL DEFAULT 0,
    committed_at_ms INTEGER,
    active_segment_id TEXT,
    checkpoint_json TEXT NOT NULL DEFAULT '{}',
    error_message TEXT,
    created_at_ms INTEGER NOT NULL,
    FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS segments (
    run_id TEXT NOT NULL,
    segment_id TEXT NOT NULL,
    patrol_id TEXT NOT NULL,
    label TEXT NOT NULL,
    start_at_ms INTEGER NOT NULL,
    end_at_ms INTEGER NOT NULL,
    source TEXT NOT NULL DEFAULT 'simulation',
    PRIMARY KEY (run_id, segment_id),
    FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS visits (
    run_id TEXT NOT NULL,
    visit_id TEXT NOT NULL,
    purpose TEXT NOT NULL,
    subject_kind TEXT NOT NULL,
    start_at_ms INTEGER NOT NULL,
    end_at_ms INTEGER NOT NULL,
    approved_zones_json TEXT NOT NULL,
    default_subject_ref TEXT NOT NULL,
    PRIMARY KEY (run_id, visit_id),
    FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS visit_facts (
    run_id TEXT NOT NULL,
    fact_id TEXT NOT NULL,
    visit_id TEXT NOT NULL,
    at_ms INTEGER NOT NULL,
    kind TEXT NOT NULL,
    subject_ref TEXT,
    source_seq INTEGER NOT NULL,
    PRIMARY KEY (run_id, fact_id),
    FOREIGN KEY (run_id, visit_id) REFERENCES visits(run_id, visit_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS telemetry (
    run_id TEXT NOT NULL,
    telemetry_id TEXT NOT NULL,
    patrol_id TEXT NOT NULL,
    drone_id TEXT NOT NULL,
    at_ms INTEGER NOT NULL,
    source_seq INTEGER NOT NULL,
    battery_pct REAL NOT NULL,
    altitude_m REAL NOT NULL,
    speed_mps REAL NOT NULL,
    flight_state TEXT NOT NULL,
    heading_deg REAL,
    camera_pitch_deg REAL,
    signal_pct REAL,
    latitude REAL,
    longitude REAL,
    PRIMARY KEY (run_id, telemetry_id),
    UNIQUE (run_id, source_seq),
    FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_tel_lookup ON telemetry(run_id, drone_id, patrol_id, at_ms, source_seq);

CREATE TABLE IF NOT EXISTS frames (
    run_id TEXT NOT NULL,
    frame_id TEXT NOT NULL,
    patrol_id TEXT NOT NULL,
    segment_id TEXT NOT NULL,
    frame_no INTEGER NOT NULL,
    at_ms INTEGER NOT NULL,
    camera_zone TEXT,
    covered_features_json TEXT NOT NULL,
    analysis_status TEXT NOT NULL,
    description TEXT NOT NULL,
    telemetry_id TEXT,
    telemetry_quality TEXT NOT NULL,
    telemetry_age_ms INTEGER,
    media_ref TEXT,
    media_offset_ms INTEGER,
    PRIMARY KEY (run_id, frame_id),
    UNIQUE (run_id, segment_id, frame_no),
    FOREIGN KEY (run_id, segment_id) REFERENCES segments(run_id, segment_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_frames_time ON frames(run_id, at_ms, frame_id);

CREATE TABLE IF NOT EXISTS detections (
    run_id TEXT NOT NULL,
    detection_id TEXT NOT NULL,
    frame_id TEXT NOT NULL,
    track_id TEXT,
    subject_ref TEXT,
    source_phrase TEXT NOT NULL,
    object_type TEXT NOT NULL,
    color TEXT,
    attributes_json TEXT NOT NULL,
    motion TEXT NOT NULL,
    object_zone TEXT,
    zone_source TEXT NOT NULL,
    gate_side TEXT NOT NULL,
    feature TEXT,
    origin TEXT NOT NULL,
    bbox_json TEXT,
    score REAL,
    PRIMARY KEY (run_id, detection_id),
    FOREIGN KEY (run_id, frame_id) REFERENCES frames(run_id, frame_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_det_obj ON detections(run_id, object_type, color, frame_id);
CREATE INDEX IF NOT EXISTS idx_det_frame ON detections(run_id, frame_id);
CREATE INDEX IF NOT EXISTS idx_det_track ON detections(run_id, track_id, frame_id);
CREATE INDEX IF NOT EXISTS idx_det_zone ON detections(run_id, object_zone, frame_id);

CREATE TABLE IF NOT EXISTS access_at_capture (
    run_id TEXT NOT NULL,
    detection_id TEXT NOT NULL,
    subject_ref TEXT,
    visit_id TEXT,
    binding_fact_id TEXT,
    status TEXT NOT NULL,
    zone_ok INTEGER,
    time_ok INTEGER,
    reason_code TEXT NOT NULL,
    PRIMARY KEY (run_id, detection_id),
    FOREIGN KEY (run_id, detection_id) REFERENCES detections(run_id, detection_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS tracks (
    run_id TEXT NOT NULL,
    track_id TEXT NOT NULL,
    segment_id TEXT NOT NULL,
    subject_ref TEXT,
    object_type TEXT NOT NULL,
    color TEXT,
    first_seen_at_ms INTEGER NOT NULL,
    last_seen_at_ms INTEGER NOT NULL,
    last_zone TEXT,
    PRIMARY KEY (run_id, track_id),
    FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS events (
    run_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    zone TEXT,
    track_id TEXT,
    subject_ref TEXT,
    object_type TEXT,
    color TEXT,
    started_at_ms INTEGER NOT NULL,
    triggered_at_ms INTEGER NOT NULL,
    last_supported_at_ms INTEGER NOT NULL,
    ended_at_ms INTEGER,
    end_reason TEXT,
    access_status TEXT,
    summary TEXT NOT NULL,
    PRIMARY KEY (run_id, event_id),
    FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_events_kind ON events(run_id, kind, triggered_at_ms, event_id);
CREATE INDEX IF NOT EXISTS idx_events_zone ON events(run_id, zone, triggered_at_ms);

CREATE TABLE IF NOT EXISTS event_tags (
    run_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    category TEXT NOT NULL,
    PRIMARY KEY (run_id, event_id, category),
    FOREIGN KEY (run_id, event_id) REFERENCES events(run_id, event_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_evtags_cat ON event_tags(run_id, category, event_id);

CREATE TABLE IF NOT EXISTS incidents (
    run_id TEXT NOT NULL,
    incident_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    family TEXT NOT NULL,
    scope_key TEXT NOT NULL,
    rule_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    category TEXT NOT NULL,
    zone TEXT,
    track_id TEXT,
    subject_ref TEXT,
    started_at_ms INTEGER NOT NULL,
    first_triggered_at_ms INTEGER NOT NULL,
    last_supported_at_ms INTEGER NOT NULL,
    ended_at_ms INTEGER,
    current_severity TEXT NOT NULL,
    peak_severity TEXT NOT NULL,
    observation_state TEXT NOT NULL,
    review_state TEXT NOT NULL,
    latest_change_id TEXT NOT NULL,
    latest_alert_change_id TEXT NOT NULL,
    title TEXT NOT NULL,
    reason TEXT NOT NULL,
    recommendation_code TEXT NOT NULL,
    recommendation TEXT NOT NULL,
    measured_value REAL,
    threshold_value REAL,
    unit TEXT,
    PRIMARY KEY (run_id, incident_id),
    UNIQUE (run_id, event_id),
    FOREIGN KEY (run_id, event_id) REFERENCES events(run_id, event_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_inc_review ON incidents(run_id, review_state, first_triggered_at_ms);
CREATE INDEX IF NOT EXISTS idx_inc_obs ON incidents(run_id, observation_state, first_triggered_at_ms);

CREATE TABLE IF NOT EXISTS incident_changes (
    run_id TEXT NOT NULL,
    change_id TEXT NOT NULL,
    incident_id TEXT NOT NULL,
    revision INTEGER NOT NULL,
    event_time_ms INTEGER NOT NULL,
    recorded_at_ms INTEGER NOT NULL,
    change_kind TEXT NOT NULL,
    reason TEXT NOT NULL,
    severity TEXT NOT NULL,
    actor TEXT NOT NULL,
    measured_value REAL,
    PRIMARY KEY (run_id, change_id),
    FOREIGN KEY (run_id, incident_id) REFERENCES incidents(run_id, incident_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS coverage_gaps (
    run_id TEXT NOT NULL,
    gap_id TEXT NOT NULL,
    segment_id TEXT NOT NULL,
    feed TEXT NOT NULL,
    start_at_ms INTEGER NOT NULL,
    end_at_ms INTEGER,
    cause TEXT NOT NULL,
    last_valid_id TEXT,
    trigger_tick_ms INTEGER,
    PRIMARY KEY (run_id, gap_id),
    FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS event_evidence (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    role TEXT NOT NULL,
    target_type TEXT NOT NULL,
    target_id TEXT NOT NULL,
    detection_id TEXT,
    at_ms INTEGER NOT NULL,
    UNIQUE (run_id, event_id, role, target_type, target_id, detection_id),
    FOREIGN KEY (run_id, event_id) REFERENCES events(run_id, event_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_ee_ev ON event_evidence(run_id, event_id, at_ms);
CREATE INDEX IF NOT EXISTS idx_ee_target ON event_evidence(run_id, target_type, target_id);

CREATE TABLE IF NOT EXISTS idempotency_keys (
    session_id TEXT NOT NULL,
    idem_key TEXT NOT NULL,
    request_hash TEXT NOT NULL,
    response_json TEXT NOT NULL,
    created_at_ms INTEGER NOT NULL,
    PRIMARY KEY (session_id, idem_key),
    FOREIGN KEY (session_id) REFERENCES sessions(session_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts_ms INTEGER NOT NULL,
    session_id TEXT,
    run_id TEXT,
    revision INTEGER,
    action TEXT NOT NULL,
    outcome TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    incident_id TEXT NOT NULL,
    change_id TEXT NOT NULL,
    channel TEXT NOT NULL,
    severity TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at_ms INTEGER NOT NULL,
    read_flag INTEGER NOT NULL DEFAULT 0,
    UNIQUE (run_id, change_id, channel),
    FOREIGN KEY (run_id) REFERENCES runs(run_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_notif_run ON notifications(run_id, created_at_ms DESC);
"""


def _now_ms() -> int:
    return int(time.time() * 1000)


class Storage:
    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._write_lock = threading.RLock()
        self.init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15.0, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        return conn

    @contextmanager
    def read_conn(self) -> Iterator[sqlite3.Connection]:
        conn = self._connect()
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def write_conn(self) -> Iterator[sqlite3.Connection]:
        with self._write_lock:
            conn = self._connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                yield conn
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.close()

    def init_db(self) -> None:
        with self._write_lock:
            conn = self._connect()
            try:
                conn.executescript(SCHEMA_SQL)
                # Additive column migrations for existing databases
                for stmt in (
                    "ALTER TABLE frames ADD COLUMN media_ref TEXT",
                    "ALTER TABLE frames ADD COLUMN media_offset_ms INTEGER",
                    "ALTER TABLE detections ADD COLUMN bbox_json TEXT",
                    "ALTER TABLE detections ADD COLUMN score REAL",
                ):
                    try:
                        conn.execute(stmt)
                    except sqlite3.OperationalError:
                        pass
                # Restore any previously running runs as paused per section 5.2
                conn.execute(
                    "UPDATE runs SET status = ? WHERE status = ?",
                    (RunStatus.paused.value, RunStatus.running.value),
                )
                conn.commit()
            finally:
                conn.close()

    def ping(self) -> bool:
        try:
            with self.read_conn() as conn:
                conn.execute("SELECT 1").fetchone()
            return True
        except Exception:
            return False

    def create_session(self, session_id: str, csrf_token: str, ttl_ms: int = 24 * 3600 * 1000) -> dict[str, Any]:
        now = _now_ms()
        expires = now + ttl_ms
        with self.write_conn() as conn:
            conn.execute(
                "INSERT INTO sessions(session_id, csrf_token, created_at_ms, expires_at_ms) VALUES (?, ?, ?, ?)",
                (session_id, csrf_token, now, expires),
            )
        return {"session_id": session_id, "csrf_token": csrf_token, "expires_at_ms": expires}

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        with self.read_conn() as conn:
            row = conn.execute("SELECT * FROM sessions WHERE session_id = ?", (session_id,)).fetchone()
            if not row:
                return None
            if row["expires_at_ms"] < _now_ms():
                return None
            return dict(row)

    def create_run(
        self,
        *,
        run_id: str,
        session_id: str,
        mode: str,
        template_id: str,
        demo_date: str,
        start_at_ms: int,
        seed: int,
        parameters: dict[str, Any],
        total_batches: int,
        visits: list[VisitRecord],
        windows: list[PatrolWindow],
    ) -> None:
        now = _now_ms()
        with self.write_conn() as conn:
            conn.execute(
                """
                INSERT INTO runs(
                    run_id, session_id, site_id, drone_id, mode, template_id, demo_date,
                    start_at_ms, seed, parameters_json, schema_version, site_version,
                    policy_version, status, speed, revision, cursor, total_batches,
                    committed_at_ms, active_segment_id, checkpoint_json, created_at_ms
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id, session_id, SITE_ID, DRONE_ID, mode, template_id, demo_date,
                    start_at_ms, seed, json.dumps(parameters), SCHEMA_VERSION, SITE_VERSION,
                    POLICY_VERSION, RunStatus.ready.value, 10, 0, 0, total_batches,
                    None, None, json.dumps({}), now,
                ),
            )
            for w in windows:
                conn.execute(
                    "INSERT INTO segments(run_id, segment_id, patrol_id, label, start_at_ms, end_at_ms, source) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (run_id, w.segment_id, w.patrol_id, w.label, w.start_at_ms, w.end_at_ms, mode),
                )
            for v in visits:
                conn.execute(
                    """
                    INSERT INTO visits(run_id, visit_id, purpose, subject_kind, start_at_ms, end_at_ms, approved_zones_json, default_subject_ref)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (run_id, v.visit_id, v.purpose, v.subject_kind, v.start_at_ms, v.end_at_ms, json.dumps(v.approved_zones), v.default_subject_ref),
                )
            conn.execute(
                "INSERT INTO audit(ts_ms, session_id, run_id, revision, action, outcome) VALUES (?, ?, ?, ?, ?, ?)",
                (now, session_id, run_id, 0, "create_run", "ok"),
            )

    def get_run(self, run_id: str, session_id: str | None = None) -> dict[str, Any] | None:
        with self.read_conn() as conn:
            if session_id:
                row = conn.execute("SELECT * FROM runs WHERE run_id = ? AND session_id = ?", (run_id, session_id)).fetchone()
            else:
                row = conn.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
            return dict(row) if row else None

    def list_runs(self, session_id: str, limit: int = 25) -> list[dict[str, Any]]:
        with self.read_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM runs WHERE session_id = ? ORDER BY created_at_ms DESC LIMIT ?",
                (session_id, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def get_visits(self, run_id: str) -> list[VisitRecord]:
        with self.read_conn() as conn:
            rows = conn.execute("SELECT * FROM visits WHERE run_id = ? ORDER BY start_at_ms", (run_id,)).fetchall()
            return [
                VisitRecord(
                    visit_id=r["visit_id"],
                    purpose=r["purpose"],
                    subject_kind=r["subject_kind"],
                    start_at_ms=r["start_at_ms"],
                    end_at_ms=r["end_at_ms"],
                    approved_zones=json.loads(r["approved_zones_json"]),
                    default_subject_ref=r["default_subject_ref"],
                )
                for r in rows
            ]

    def update_run_status(self, run_id: str, status: str, speed: int | None = None, error_message: str | None = None) -> int:
        with self.write_conn() as conn:
            row = conn.execute("SELECT revision FROM runs WHERE run_id = ?", (run_id,)).fetchone()
            if not row:
                raise KeyError(run_id)
            new_rev = row["revision"] + 1
            if speed is not None:
                conn.execute(
                    "UPDATE runs SET status = ?, speed = ?, revision = ?, error_message = ? WHERE run_id = ?",
                    (status, speed, new_rev, error_message, run_id),
                )
            else:
                conn.execute(
                    "UPDATE runs SET status = ?, revision = ?, error_message = ? WHERE run_id = ?",
                    (status, new_rev, error_message, run_id),
                )
            return new_rev

    def commit_batch(
        self,
        *,
        run_id: str,
        next_cursor: int,
        committed_at_ms: int,
        active_segment_id: str,
        new_status: str,
        visit_facts: list[VisitFact],
        telemetry_samples: list[TelemetrySample],
        joined_frames: list[JoinedFrame],
        assessments: list[AccessAssessment],
        context_events: list[DerivedEvent],
        policy_out: PolicyOutput,
        tracks_snapshot: dict[str, Any],
        gaps_to_upsert: list[dict[str, Any]],
        gaps_to_close: list[tuple[str, int]],
        checkpoint_dict: dict[str, Any],
    ) -> int:
        """Atomically persist one SourceBatch's inputs, derived facts, incidents, and checkpoint."""
        now = _now_ms()
        with self.write_conn() as conn:
            row = conn.execute("SELECT revision FROM runs WHERE run_id = ?", (run_id,)).fetchone()
            if not row:
                raise KeyError(run_id)
            new_rev = row["revision"] + 1

            for vf in visit_facts:
                conn.execute(
                    "INSERT OR IGNORE INTO visit_facts(run_id, fact_id, visit_id, at_ms, kind, subject_ref, source_seq) VALUES (?, ?, ?, ?, ?, ?, ?)",
                    (run_id, vf.fact_id, vf.visit_id, vf.at_ms, vf.kind.value, vf.subject_ref, vf.source_seq),
                )

            for s in telemetry_samples:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO telemetry(
                        run_id, telemetry_id, patrol_id, drone_id, at_ms, source_seq,
                        battery_pct, altitude_m, speed_mps, flight_state, heading_deg,
                        camera_pitch_deg, signal_pct, latitude, longitude
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id, s.telemetry_id, s.patrol_id, s.drone_id, s.at_ms, s.source_seq,
                        s.battery_pct, s.altitude_m, s.speed_mps, s.flight_state, s.heading_deg,
                        s.camera_pitch_deg, s.signal_pct, s.latitude, s.longitude,
                    ),
                )

            for jf in joined_frames:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO frames(
                        run_id, frame_id, patrol_id, segment_id, frame_no, at_ms,
                        camera_zone, covered_features_json, analysis_status, description,
                        telemetry_id, telemetry_quality, telemetry_age_ms, media_ref, media_offset_ms
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id, jf.frame_id, jf.patrol_id, jf.segment_id, jf.frame_no, jf.at_ms,
                        jf.camera_zone, json.dumps(jf.covered_features), jf.analysis_status.value, jf.description,
                        jf.telemetry.telemetry_id, jf.telemetry.quality.value, jf.telemetry.age_ms,
                        jf.media_ref, jf.media_offset_ms,
                    ),
                )
                for d in jf.detections:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO detections(
                            run_id, detection_id, frame_id, track_id, subject_ref, source_phrase,
                            object_type, color, attributes_json, motion, object_zone,
                            zone_source, gate_side, feature, origin, bbox_json, score
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            run_id, d.detection_id, d.frame_id, d.track_id, d.subject_ref, d.source_phrase,
                            d.object_type.value, d.color, json.dumps(d.attributes), d.motion.value, d.object_zone,
                            d.zone_source, d.gate_side.value, d.feature, d.origin,
                            json.dumps(d.bbox) if d.bbox is not None else None, d.score,
                        ),
                    )

            for acc in assessments:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO access_at_capture(
                        run_id, detection_id, subject_ref, visit_id, binding_fact_id,
                        status, zone_ok, time_ok, reason_code
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id, acc.detection_id, acc.subject_ref, acc.visit_id, acc.binding_fact_id,
                        acc.status.value,
                        None if acc.zone_ok is None else int(acc.zone_ok),
                        None if acc.time_ok is None else int(acc.time_ok),
                        acc.reason_code,
                    ),
                )

            for tr in tracks_snapshot.values():
                conn.execute(
                    """
                    INSERT INTO tracks(
                        run_id, track_id, segment_id, subject_ref, object_type, color,
                        first_seen_at_ms, last_seen_at_ms, last_zone
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(run_id, track_id) DO UPDATE SET
                        subject_ref=excluded.subject_ref,
                        last_seen_at_ms=excluded.last_seen_at_ms,
                        last_zone=excluded.last_zone
                    """,
                    (
                        run_id, tr.track_id, tr.segment_id, tr.subject_ref, tr.object_type,
                        tr.color, tr.first_seen_at_ms, tr.last_seen_at_ms, tr.last_zone,
                    ),
                )

            for gap in gaps_to_upsert:
                conn.execute(
                    """
                    INSERT INTO coverage_gaps(
                        run_id, gap_id, segment_id, feed, start_at_ms, end_at_ms, cause, last_valid_id, trigger_tick_ms
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(run_id, gap_id) DO UPDATE SET
                        trigger_tick_ms=excluded.trigger_tick_ms
                    """,
                    (
                        run_id, gap["gap_id"], gap["segment_id"], gap["feed"],
                        gap["start_at_ms"], gap["end_at_ms"], gap["cause"],
                        gap.get("last_valid_id"), gap.get("trigger_tick_ms"),
                    ),
                )

            for gap_id, end_ms in gaps_to_close:
                conn.execute(
                    "UPDATE coverage_gaps SET end_at_ms = ? WHERE run_id = ? AND gap_id = ? AND end_at_ms IS NULL",
                    (end_ms, run_id, gap_id),
                )

            # Base context events before rule events
            for ev in context_events + policy_out.new_events:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO events(
                        run_id, event_id, kind, zone, track_id, subject_ref, object_type, color,
                        started_at_ms, triggered_at_ms, last_supported_at_ms, ended_at_ms,
                        end_reason, access_status, summary
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id, ev.event_id, ev.kind, ev.zone, ev.track_id, ev.subject_ref, ev.object_type, ev.color,
                        ev.started_at_ms, ev.triggered_at_ms, ev.last_supported_at_ms, ev.ended_at_ms,
                        ev.end_reason, ev.access_status, ev.summary,
                    ),
                )
                for tag in ev.tags:
                    conn.execute(
                        "INSERT OR IGNORE INTO event_tags(run_id, event_id, category) VALUES (?, ?, ?)",
                        (run_id, ev.event_id, tag),
                    )
                for ref in ev.evidence:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO event_evidence(
                            run_id, event_id, role, target_type, target_id, detection_id, at_ms
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            run_id, ev.event_id, ref["role"], ref["target_type"],
                            ref["target_id"], ref.get("detection_id"), ref["at_ms"],
                        ),
                    )

            def notify(inc: ActiveIncident, change_id: str) -> None:
                channels = ["dashboard_toast"]
                if inc.current_severity in ("high", "critical"):
                    channels.append("simulated_email")
                if inc.current_severity == "critical":
                    channels.append("simulated_sms")
                for channel in channels:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO notifications(
                            run_id, incident_id, change_id, channel, severity, title, message, created_at_ms
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (run_id, inc.incident_id, change_id, channel, inc.current_severity,
                         f"{inc.rule_id} · {inc.title}", f"{inc.reason} Action: {inc.recommendation}", now),
                    )

            for inc, chg, _ev in policy_out.opened_incidents:
                conn.execute(
                    """
                    INSERT INTO incidents(
                        run_id, incident_id, event_id, family, scope_key, rule_id, policy_version,
                        category, zone, track_id, subject_ref, started_at_ms, first_triggered_at_ms,
                        last_supported_at_ms, ended_at_ms, current_severity, peak_severity,
                        observation_state, review_state, latest_change_id, latest_alert_change_id,
                        title, reason, recommendation_code, recommendation, measured_value,
                        threshold_value, unit
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id, inc.incident_id, inc.event_id, inc.family, inc.scope_key, inc.rule_id, POLICY_VERSION,
                        inc.category, inc.zone, inc.track_id, inc.subject_ref, inc.started_at_ms, inc.first_triggered_at_ms,
                        inc.last_supported_at_ms, inc.ended_at_ms, inc.current_severity, inc.peak_severity,
                        inc.observation_state, inc.review_state, inc.latest_change_id, inc.latest_alert_change_id,
                        inc.title, inc.reason, inc.recommendation_code, inc.recommendation, inc.measured_value,
                        inc.threshold_value, inc.unit,
                    ),
                )
                conn.execute(
                    """
                    INSERT INTO incident_changes(
                        run_id, change_id, incident_id, revision, event_time_ms, recorded_at_ms,
                        change_kind, reason, severity, actor, measured_value
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        run_id, chg["change_id"], chg["incident_id"], new_rev, chg["event_time_ms"], now,
                        chg["change_kind"], chg["reason"], chg["severity"], chg["actor"], chg.get("measured_value"),
                    ),
                )
                notify(inc, chg["change_id"])

            for inc, chg, extra_ev in policy_out.updated_incidents:
                conn.execute(
                    """
                    UPDATE incidents SET
                        rule_id = ?, title = ?, reason = ?, current_severity = ?, peak_severity = ?,
                        last_supported_at_ms = ?, ended_at_ms = ?, observation_state = ?, review_state = ?,
                        latest_change_id = ?, latest_alert_change_id = ?, measured_value = ?,
                        threshold_value = ?, unit = ?, recommendation_code = ?, recommendation = ?
                    WHERE run_id = ? AND incident_id = ?
                    """,
                    (
                        inc.rule_id, inc.title, inc.reason, inc.current_severity, inc.peak_severity,
                        inc.last_supported_at_ms, inc.ended_at_ms, inc.observation_state, inc.review_state,
                        inc.latest_change_id, inc.latest_alert_change_id, inc.measured_value,
                        inc.threshold_value, inc.unit, inc.recommendation_code, inc.recommendation,
                        run_id, inc.incident_id,
                    ),
                )
                conn.execute(
                    "UPDATE events SET last_supported_at_ms = ?, ended_at_ms = ? WHERE run_id = ? AND event_id = ?",
                    (inc.last_supported_at_ms, inc.ended_at_ms, run_id, inc.event_id),
                )
                for ref in extra_ev:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO event_evidence(
                            run_id, event_id, role, target_type, target_id, detection_id, at_ms
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            run_id, inc.event_id,
                            "support" if ref["role"] == "trigger" else ref["role"],
                            ref["target_type"], ref["target_id"], ref.get("detection_id"), ref["at_ms"],
                        ),
                    )
                if chg is not None:
                    if chg["change_kind"] == "escalated":
                        notify(inc, chg["change_id"])
                    conn.execute(
                        """
                        INSERT INTO incident_changes(
                            run_id, change_id, incident_id, revision, event_time_ms, recorded_at_ms,
                            change_kind, reason, severity, actor, measured_value
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            run_id, chg["change_id"], chg["incident_id"], new_rev, chg["event_time_ms"], now,
                            chg["change_kind"], chg["reason"], chg["severity"], chg["actor"], chg.get("measured_value"),
                        ),
                    )

            conn.execute(
                """
                UPDATE runs SET
                    cursor = ?, revision = ?, committed_at_ms = ?, active_segment_id = ?,
                    status = ?, checkpoint_json = ?
                WHERE run_id = ?
                """,
                (next_cursor, new_rev, committed_at_ms, active_segment_id, new_status, json.dumps(checkpoint_dict), run_id),
            )
            return new_rev

    def acknowledge_incident(
        self,
        *,
        run_id: str,
        session_id: str,
        incident_id: str,
        expected_change_id: str,
    ) -> tuple[str, int, dict[str, Any]]:
        """Acknowledge an incident at its exact alert change ID. Returns (status_code, revision, payload)."""
        now = _now_ms()
        with self.write_conn() as conn:
            inc = conn.execute(
                "SELECT * FROM incidents WHERE run_id = ? AND incident_id = ?",
                (run_id, incident_id),
            ).fetchone()
            if not inc:
                return "not_found", 0, {"code": "not_found", "message": "Incident not found"}
            if inc["latest_alert_change_id"] != expected_change_id:
                return "conflict", 0, {
                    "code": "escalation_conflict",
                    "message": "A newer alert escalation occurred; refresh before acknowledging.",
                    "latest_alert_change_id": inc["latest_alert_change_id"],
                }
            run_row = conn.execute("SELECT revision, checkpoint_json FROM runs WHERE run_id = ?", (run_id,)).fetchone()
            new_rev = run_row["revision"] + 1
            if inc["review_state"] == "acknowledged":
                return "ok", run_row["revision"], {"incident_id": incident_id, "review_state": "acknowledged", "already": True}
            chg_id = f"CHGACK{new_rev:05d}"
            conn.execute(
                "UPDATE incidents SET review_state = 'acknowledged', latest_change_id = ? WHERE run_id = ? AND incident_id = ?",
                (chg_id, run_id, incident_id),
            )
            conn.execute(
                """
                INSERT INTO incident_changes(
                    run_id, change_id, incident_id, revision, event_time_ms, recorded_at_ms,
                    change_kind, reason, severity, actor, measured_value
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id, chg_id, incident_id, new_rev, inc["last_supported_at_ms"], now,
                    "acknowledged", "Operator acknowledged alert.", inc["current_severity"], session_id[:12], None,
                ),
            )
            checkpoint = json.loads(run_row["checkpoint_json"])
            for active in checkpoint["pstate"]["active_incidents"].values():
                if active["incident_id"] == incident_id:
                    active.update(review_state="acknowledged", latest_change_id=chg_id)
            conn.execute("UPDATE runs SET revision = ?, checkpoint_json = ? WHERE run_id = ?",
                         (new_rev, json.dumps(checkpoint), run_id))
            conn.execute(
                "INSERT INTO audit(ts_ms, session_id, run_id, revision, action, outcome) VALUES (?, ?, ?, ?, ?, ?)",
                (now, session_id, run_id, new_rev, f"ack:{incident_id}", "ok"),
            )
            return "ok", new_rev, {"incident_id": incident_id, "review_state": "acknowledged", "change_id": chg_id}

    def list_notifications(self, run_id: str, limit: int = 50) -> list[dict[str, Any]]:
        with self.read_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM notifications WHERE run_id = ? ORDER BY id DESC LIMIT ?",
                (run_id, limit),
            ).fetchall()
            return [dict(r) for r in rows]

    def mark_notifications_read(self, run_id: str) -> int:
        with self.write_conn() as conn:
            cur = conn.execute("UPDATE notifications SET read_flag = 1 WHERE run_id = ? AND read_flag = 0", (run_id,))
            return cur.rowcount
