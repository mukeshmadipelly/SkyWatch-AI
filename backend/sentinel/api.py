"""M09: FastAPI HTTP API (/api/v1), guest sessions, SSE updates, and static SPA serving."""

from __future__ import annotations

import asyncio
import json
import os
import secrets
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import Cookie, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .analyst import AnalystService, llm_status
from .coordinator import EventHub, RunCoordinator
from .models import (
    DRONE_ID,
    POLICY_RULES,
    POLICY_VERSION,
    SCHEMA_VERSION,
    SITE_ID,
    SITE_NAME,
    SITE_TZ_NAME,
    ZONES,
    iso_to_ms,
    AcknowledgeRequest,
    ControlRequest,
    CreateRunRequest,
    QuestionRequest,
    SummaryRequest,
)
from pydantic import BaseModel, ConfigDict, Field


class UploadFrameItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    offset_s: float = Field(ge=0.0, le=3600.0)
    data_url: str = Field(min_length=32, max_length=450_000)


class AnalyzeUploadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: str = Field(default="uploaded-video.mp4", max_length=160)
    question: str = Field(default="", max_length=300)
    frames: list[UploadFrameItem] = Field(min_length=1, max_length=6)
from .query import QueryService
from .sources import CATALOG_TEMPLATES, MEDIA_DIR, TEMPLATE_MAP, list_media_assets
from .storage import Storage

SESSION_COOKIE = "sentinel_session"
DB_PATH = os.getenv("SENTINEL_DB_PATH", str(Path(__file__).resolve().parent.parent / "data" / "sentinel.db"))
FRONTEND_DIST = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"


def create_app(db_path: str | Path | None = None) -> FastAPI:
    storage = Storage(db_path or DB_PATH)
    hub = EventHub()
    coordinator = RunCoordinator(storage, hub)
    query = QueryService(storage)
    analyst = AnalystService(query)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        hub.bind_loop(asyncio.get_running_loop())
        yield

    app = FastAPI(title="SkyeWatch API", version="1.0.0", lifespan=lifespan)
    app.state.storage = storage
    app.state.coordinator = coordinator
    app.state.query = query
    app.state.hub = hub

    # Security headers middleware
    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("X-Frame-Options", "DENY")
        resp.headers.setdefault("Referrer-Policy", "same-origin")
        if request.url.path.startswith("/api/"):
            resp.headers.setdefault("Cache-Control", "no-store")
        return resp

    # CORS only for local Vite dev server
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def _require_session(session_id: str | None) -> dict[str, Any]:
        if not session_id:
            raise HTTPException(status_code=401, detail={"code": "no_session", "message": "Guest session required."})
        sess = storage.get_session(session_id)
        if not sess:
            raise HTTPException(status_code=401, detail={"code": "session_expired", "message": "Guest session expired."})
        return sess

    def _require_run(run_id: str, session_id: str) -> dict[str, Any]:
        run = storage.get_run(run_id, session_id)
        if not run:
            raise HTTPException(status_code=404, detail={"code": "run_not_found", "message": "Run not found for this session."})
        return run

    def _check_csrf(sess: dict[str, Any], csrf_header: str | None) -> None:
        if not csrf_header or not secrets.compare_digest(csrf_header, sess["csrf_token"]):
            raise HTTPException(status_code=403, detail={"code": "invalid_csrf", "message": "Missing or invalid CSRF token."})

    # Health endpoints
    @app.get("/health/live")
    async def health_live():
        return {"status": "ok"}

    @app.get("/health/ready")
    async def health_ready():
        if not storage.ping():
            raise HTTPException(status_code=503, detail={"code": "db_unavailable", "message": "Database unavailable."})
        st = llm_status()
        return {
            "status": "ready",
            "policy_version": POLICY_VERSION,
            "ai_provider": st["provider"],
            "ai_mode": st["mode"],
            "ai_base_url": st["base_url"],
            "ai_model": st["model"],
        }

    # Root API routes
    @app.post("/api/v1/sessions")
    async def create_session(response: Response, sentinel_session: str | None = Cookie(default=None)):
        existing = storage.get_session(sentinel_session) if sentinel_session else None
        if existing:
            return {"session_id": existing["session_id"], "csrf_token": existing["csrf_token"], "reused": True}
        sid = f"sess_{uuid.uuid4().hex[:16]}"
        csrf = secrets.token_urlsafe(24)
        created = storage.create_session(sid, csrf)
        secure_cookie = bool(os.getenv("RENDER") or os.getenv("SENTINEL_SECURE_COOKIES") == "1")
        response.set_cookie(
            key=SESSION_COOKIE,
            value=sid,
            httponly=True,
            samesite="lax",
            secure=secure_cookie,
            path="/",
            max_age=24 * 3600,
        )
        return {"session_id": created["session_id"], "csrf_token": created["csrf_token"], "reused": False}

    @app.get("/api/v1/catalog")
    async def get_catalog():
        st = llm_status()
        return {
            "schema_version": SCHEMA_VERSION,
            "site": {"site_id": SITE_ID, "name": SITE_NAME, "drone_id": DRONE_ID, "timezone": SITE_TZ_NAME},
            "policy_version": POLICY_VERSION,
            "zones": [z.model_dump() for z in ZONES],
            "policies": [p.model_dump() for p in POLICY_RULES],
            "templates": CATALOG_TEMPLATES,
            "features": {
                "analyst_mode": st["mode"],
                "analyst_provider": st["provider"],
                "analyst_model": st["model"],
                "recorded_video": len(list_media_assets()) > 0,
            },
            "media_assets": list_media_assets(),
        }

    @app.post("/api/v1/runs", status_code=201)
    async def create_run(
        body: CreateRunRequest,
        sentinel_session: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
    ):
        sess = _require_session(sentinel_session)
        _check_csrf(sess, x_csrf_token)
        try:
            effective_mode = TEMPLATE_MAP.get(body.template_id, {}).get("mode", "simulation")
            run_id = coordinator.create_run(
                session_id=sess["session_id"],
                mode=effective_mode,
                template_id=body.template_id,
                start_at=body.start_at,
                seed=body.seed,
                parameters=body.parameters,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail={"code": "invalid_parameters", "message": str(exc)})
        snap = query.get_snapshot(run_id, sess["session_id"])
        return {"run_id": run_id, "snapshot": snap}

    @app.get("/api/v1/runs")
    async def list_runs(sentinel_session: str | None = Cookie(default=None)):
        sess = _require_session(sentinel_session)
        rows = storage.list_runs(sess["session_id"])
        return {
            "items": [
                {
                    "run_id": r["run_id"],
                    "template_id": r["template_id"],
                    "mode": r["mode"],
                    "demo_date": r["demo_date"],
                    "status": r["status"],
                    "speed": r["speed"],
                    "cursor": r["cursor"],
                    "total_batches": r["total_batches"],
                    "revision": r["revision"],
                    "parameters": json.loads(r["parameters_json"]),
                }
                for r in rows
            ]
        }

    @app.get("/api/v1/runs/{run_id}/snapshot")
    async def get_snapshot(run_id: str, sentinel_session: str | None = Cookie(default=None)):
        sess = _require_session(sentinel_session)
        snap = query.get_snapshot(run_id, sess["session_id"])
        if not snap:
            raise HTTPException(status_code=404, detail={"code": "run_not_found", "message": "Run not found."})
        return snap

    @app.post("/api/v1/runs/{run_id}/controls")
    async def control_run(
        run_id: str,
        body: ControlRequest,
        sentinel_session: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
    ):
        sess = _require_session(sentinel_session)
        _check_csrf(sess, x_csrf_token)
        _require_run(run_id, sess["session_id"])
        if body.action == "play":
            rev = await coordinator.start_playback(run_id)
        elif body.action == "pause":
            rev = await coordinator.pause_playback(run_id)
        elif body.action == "set_speed":
            if body.speed is None:
                raise HTTPException(status_code=422, detail={"code": "missing_speed", "message": "speed is required for set_speed."})
            rev = await coordinator.set_speed(run_id, body.speed)
        else:
            raise HTTPException(status_code=422, detail={"code": "invalid_action", "message": "Unsupported action."})
        return {"run_id": run_id, "revision": rev, "snapshot": query.get_snapshot(run_id, sess["session_id"])}

    @app.post("/api/v1/runs/{run_id}/step")
    async def step_run(
        run_id: str,
        steps: int = Query(default=1, ge=1, le=500),
        sentinel_session: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
    ):
        sess = _require_session(sentinel_session)
        _check_csrf(sess, x_csrf_token)
        _require_run(run_id, sess["session_id"])
        processed = 0
        for _ in range(steps):
            if not coordinator.step_once(run_id):
                break
            processed += 1
        return {"processed": processed, "snapshot": query.get_snapshot(run_id, sess["session_id"])}

    @app.get("/api/v1/runs/{run_id}/updates")
    async def stream_updates(run_id: str, sentinel_session: str | None = Cookie(default=None)):
        sess = _require_session(sentinel_session)
        _require_run(run_id, sess["session_id"])
        q = hub.subscribe(run_id)

        async def event_gen():
            try:
                while True:
                    try:
                        msg = await asyncio.wait_for(q.get(), timeout=15.0)
                        yield f"id: {msg['revision']}\nevent: changed\ndata: {json.dumps(msg)}\n\n"
                    except asyncio.TimeoutError:
                        yield ": keep-alive\n\n"
            except asyncio.CancelledError:
                pass
            finally:
                hub.unsubscribe(run_id, q)

        return StreamingResponse(
            event_gen(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    def evidence_range(start: str | None, end: str | None) -> dict[str, int | None]:
        try:
            first = iso_to_ms(start) if start else None
            last = iso_to_ms(end) if end else None
            if first is not None and last is not None and first > last:
                raise ValueError
        except (ValueError, OverflowError, OSError):
            raise HTTPException(status_code=422, detail={"message": "Invalid evidence time range."})
        return {"from_ms": first, "to_ms": last}

    @app.get("/api/v1/runs/{run_id}/frames")
    async def get_frames(
        run_id: str,
        start: str | None = Query(default=None, alias="from"),
        to: str | None = None,
        object_type: str | None = None,
        color: str | None = None,
        zone: str | None = None,
        motion: str | None = None,
        access_status: str | None = None,
        telemetry_quality: str | None = None,
        tag: str | None = None,
        q: str | None = None,
        limit: int = Query(default=25, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        sentinel_session: str | None = Cookie(default=None),
    ):
        sess = _require_session(sentinel_session)
        _require_run(run_id, sess["session_id"])
        return query.list_frames(
            run_id,
            **evidence_range(start, to),
            object_type=object_type or None,
            color=color or None,
            zone=zone or None,
            motion=motion or None,
            access_status=access_status or None,
            telemetry_quality=telemetry_quality or None,
            tag=tag or None,
            q=q or None,
            limit=limit,
            offset=offset,
        )

    @app.get("/api/v1/runs/{run_id}/frames/{frame_id}")
    async def get_frame_detail(run_id: str, frame_id: str, sentinel_session: str | None = Cookie(default=None)):
        sess = _require_session(sentinel_session)
        _require_run(run_id, sess["session_id"])
        detail = query.get_frame_detail(run_id, frame_id)
        if not detail:
            raise HTTPException(status_code=404, detail={"code": "frame_not_found", "message": "Frame not found."})
        return detail

    @app.get("/api/v1/runs/{run_id}/events")
    async def get_events(
        run_id: str,
        start: str | None = Query(default=None, alias="from"),
        to: str | None = None,
        kind: str | None = None,
        category: str | None = None,
        object_type: str | None = None,
        color: str | None = None,
        zone: str | None = None,
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        sentinel_session: str | None = Cookie(default=None),
    ):
        sess = _require_session(sentinel_session)
        _require_run(run_id, sess["session_id"])
        return query.list_events(
            run_id, kind=kind or None, category=category or None,
            **evidence_range(start, to),
            object_type=object_type or None, color=color or None,
            zone=zone or None, limit=limit, offset=offset,
        )

    @app.get("/api/v1/runs/{run_id}/incidents")
    async def get_incidents(
        run_id: str,
        category: str | None = None,
        severity: str | None = None,
        observation_state: str | None = None,
        review_state: str | None = None,
        sentinel_session: str | None = Cookie(default=None),
    ):
        sess = _require_session(sentinel_session)
        _require_run(run_id, sess["session_id"])
        return query.list_incidents(
            run_id, category=category or None, severity=severity or None,
            observation_state=observation_state or None, review_state=review_state or None,
        )

    @app.get("/api/v1/runs/{run_id}/incidents/{incident_id}/evidence")
    async def get_incident_evidence(run_id: str, incident_id: str, sentinel_session: str | None = Cookie(default=None)):
        sess = _require_session(sentinel_session)
        _require_run(run_id, sess["session_id"])
        bundle = query.get_incident_evidence(run_id, incident_id)
        if not bundle:
            raise HTTPException(status_code=404, detail={"code": "incident_not_found", "message": "Incident not found."})
        return bundle

    @app.put("/api/v1/runs/{run_id}/incidents/{incident_id}/acknowledgement")
    async def acknowledge_incident(
        run_id: str,
        incident_id: str,
        body: AcknowledgeRequest,
        sentinel_session: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
    ):
        sess = _require_session(sentinel_session)
        _check_csrf(sess, x_csrf_token)
        _require_run(run_id, sess["session_id"])
        status_code, rev, payload = coordinator.acknowledge_incident(
            run_id=run_id,
            session_id=sess["session_id"],
            incident_id=incident_id,
            expected_change_id=body.change_id,
        )
        if status_code == "not_found":
            raise HTTPException(status_code=404, detail=payload)
        if status_code == "conflict":
            raise HTTPException(status_code=409, detail=payload)
        hub.publish(run_id, {"revision": rev, "as_of": None, "changed_resources": ["incidents", "snapshot"], "alert_changes": []})
        return payload

    @app.get("/api/v1/runs/{run_id}/visits")
    async def get_visits(run_id: str, sentinel_session: str | None = Cookie(default=None)):
        sess = _require_session(sentinel_session)
        _require_run(run_id, sess["session_id"])
        return {"items": query.get_visits(run_id)}

    @app.get("/api/v1/runs/{run_id}/policies")
    async def get_policies(run_id: str, sentinel_session: str | None = Cookie(default=None)):
        sess = _require_session(sentinel_session)
        _require_run(run_id, sess["session_id"])
        return {"policy_version": POLICY_VERSION, "items": [p.model_dump() for p in POLICY_RULES]}

    @app.get("/api/v1/runs/{run_id}/coverage")
    async def get_coverage(run_id: str, sentinel_session: str | None = Cookie(default=None)):
        sess = _require_session(sentinel_session)
        _require_run(run_id, sess["session_id"])
        return query.get_coverage(run_id)

    @app.get("/api/v1/runs/{run_id}/statistics")
    async def get_statistics(run_id: str, sentinel_session: str | None = Cookie(default=None)):
        sess = _require_session(sentinel_session)
        _require_run(run_id, sess["session_id"])
        return query.get_statistics(run_id)

    @app.get("/api/v1/runs/{run_id}/report")
    async def get_report(
        run_id: str,
        date: str | None = Query(default=None),
        sentinel_session: str | None = Cookie(default=None),
    ):
        sess = _require_session(sentinel_session)
        _require_run(run_id, sess["session_id"])
        if date:
            from datetime import datetime as _dt
            try:
                _dt.strptime(date, "%Y-%m-%d")
            except ValueError:
                raise HTTPException(status_code=422, detail={"code": "invalid_date", "message": "date must be YYYY-MM-DD."})
        return query.get_report(run_id, date_filter=date or None)

    @app.get("/api/v1/runs/{run_id}/notifications")
    async def get_notifications(run_id: str, sentinel_session: str | None = Cookie(default=None)):
        sess = _require_session(sentinel_session)
        _require_run(run_id, sess["session_id"])
        items = storage.list_notifications(run_id)
        unread = sum(1 for n in items if not n["read_flag"])
        return {"items": items, "unread": unread}

    @app.post("/api/v1/runs/{run_id}/notifications/read")
    async def mark_notifications_read(
        run_id: str,
        sentinel_session: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
    ):
        sess = _require_session(sentinel_session)
        _check_csrf(sess, x_csrf_token)
        _require_run(run_id, sess["session_id"])
        updated = storage.mark_notifications_read(run_id)
        return {"marked_read": updated}

    @app.get("/api/v1/media/{asset_id}")
    async def get_media(asset_id: str, range_header: str | None = Header(default=None, alias="range")):
        """Stream an approved bundled MP4 with HTTP Range (206) support for smooth seeking."""
        if not asset_id.replace("_", "").replace("-", "").isalnum():
            raise HTTPException(status_code=400, detail={"code": "invalid_asset_id", "message": "Invalid asset ID."})
        path = MEDIA_DIR / f"{asset_id}.mp4"
        if not path.is_file():
            raise HTTPException(status_code=404, detail={"code": "media_not_found", "message": "Media asset not found."})

        file_size = path.stat().st_size
        if not range_header:
            return FileResponse(str(path), media_type="video/mp4", headers={"Accept-Ranges": "bytes"})

        # Parse single Range header: bytes=start-end
        try:
            units, rng = range_header.split("=", 1)
            if units.strip() != "bytes":
                raise ValueError("Unsupported range unit")
            start_s, end_s = rng.split("-", 1)
            start = int(start_s) if start_s else 0
            end = int(end_s) if end_s else file_size - 1
            end = min(end, file_size - 1)
            if start < 0 or start > end or start >= file_size:
                raise ValueError("Range out of bounds")
        except Exception:
            return Response(status_code=416, headers={"Content-Range": f"bytes */{file_size}"})

        chunk_size = end - start + 1
        with open(path, "rb") as f:
            f.seek(start)
            data = f.read(chunk_size)

        return Response(
            content=data,
            status_code=206,
            media_type="video/mp4",
            headers={
                "Content-Range": f"bytes {start}-{end}/{file_size}",
                "Accept-Ranges": "bytes",
                "Content-Length": str(chunk_size),
                "Cache-Control": "public, max-age=3600",
            },
        )

    @app.get("/api/v1/media/{asset_id}/frame/{frame_no}")
    async def get_media_keyframe(asset_id: str, frame_no: int):
        """Serve a pre-extracted JPEG keyframe thumbnail for a recorded asset."""
        if not asset_id.replace("_", "").replace("-", "").isalnum() or frame_no < 0:
            raise HTTPException(status_code=400, detail={"code": "invalid_asset_id", "message": "Invalid asset or frame ID."})
        path = MEDIA_DIR / "keyframes" / asset_id / f"frame_{frame_no:04d}.jpg"
        if not path.is_file():
            raise HTTPException(status_code=404, detail={"code": "keyframe_not_found", "message": "Keyframe thumbnail not found."})
        return FileResponse(str(path), media_type="image/jpeg", headers={"Cache-Control": "public, max-age=3600"})

    @app.post("/api/v1/runs/{run_id}/summary")
    async def get_summary(
        run_id: str,
        body: SummaryRequest,
        sentinel_session: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
    ):
        sess = _require_session(sentinel_session)
        _check_csrf(sess, x_csrf_token)
        _require_run(run_id, sess["session_id"])
        res = await analyst.summarize_run(sess["session_id"], run_id)
        return res

    @app.post("/api/v1/runs/{run_id}/questions")
    async def ask_question(
        run_id: str,
        body: QuestionRequest,
        sentinel_session: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
    ):
        sess = _require_session(sentinel_session)
        _check_csrf(sess, x_csrf_token)
        _require_run(run_id, sess["session_id"])
        res = await analyst.answer_question(sess["session_id"], run_id, body.question, body.prior_answer_id)
        return res

    @app.post("/api/v1/analyze-upload")
    async def analyze_upload(
        body: AnalyzeUploadRequest,
        sentinel_session: str | None = Cookie(default=None),
        x_csrf_token: str | None = Header(default=None),
    ):
        """Stateless multimodal analysis of client-sampled JPEG frames (video never touches disk)."""
        sess = _require_session(sentinel_session)
        _check_csrf(sess, x_csrf_token)
        for item in body.frames:
            if not item.data_url.startswith("data:image/jpeg;base64,"):
                raise HTTPException(
                    status_code=422,
                    detail={"code": "invalid_frame_format", "message": "Frames must be base64 JPEG data URLs."},
                )
        return await analyst.analyze_uploaded_frames(
            frames=[f.model_dump() for f in body.frames],
            filename=body.filename,
            question=body.question,
        )

    # Serve built React SPA if present
    if FRONTEND_DIST.exists():
        assets_dir = FRONTEND_DIST / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}")
        async def serve_spa(full_path: str):
            if full_path.startswith("api/") or full_path.startswith("health/"):
                raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Endpoint not found."})
            target = FRONTEND_DIST / full_path
            if full_path and target.exists() and target.is_file():
                return FileResponse(str(target))
            return FileResponse(str(FRONTEND_DIST / "index.html"))

    return app


app = create_app()
