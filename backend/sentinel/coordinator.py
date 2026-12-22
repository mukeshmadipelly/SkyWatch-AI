"""M07: Run coordinator — ordered batch processor, playback scheduler, and SSE hub."""

from __future__ import annotations

import asyncio
import json
import threading
import uuid
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any

from .adapter import normalize_frame
from .context import ContextState, apply_visit_fact, break_visual_continuity, process_frame_context
from .models import (
    DRONE_ID,
    ClockMarkerKind,
    PatrolWindow,
    RunStatus,
    SourceBatch,
    TelemetrySample,
    VisitRecord,
    ms_to_iso_z,
)
from .policy import (
    PolicyOutput,
    PolicyState,
    evaluate_frame_policy,
    evaluate_health_tick,
    evaluate_telemetry_policy,
    mark_window_end_unobserved,
)
from .sources import generate_scenario
from .storage import Storage


@dataclass
class RunRuntime:
    run_id: str
    session_id: str
    batches: list[SourceBatch]
    windows: list[PatrolWindow]
    visits_by_id: dict[str, VisitRecord]
    ctx: ContextState = field(default_factory=ContextState)
    pstate: PolicyState = field(default_factory=PolicyState)
    last_telemetry_sample: TelemetrySample | None = None
    det_seq: int = 0
    cursor: int = 0
    speed: int = 10
    status: RunStatus = RunStatus.ready
    lock: threading.Lock = field(default_factory=threading.Lock)


class EventHub:
    """In-memory bounded SSE subscriber hub keyed by run_id."""

    def __init__(self) -> None:
        self._subs: dict[str, list[asyncio.Queue[dict[str, Any]]]] = {}
        self._loop: asyncio.AbstractEventLoop | None = None

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def subscribe(self, run_id: str) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=32)
        self._subs.setdefault(run_id, []).append(q)
        return q

    def unsubscribe(self, run_id: str, q: asyncio.Queue[dict[str, Any]]) -> None:
        lst = self._subs.get(run_id)
        if lst and q in lst:
            lst.remove(q)

    def publish(self, run_id: str, payload: dict[str, Any]) -> None:
        if self._loop is None:
            return
        self._loop.call_soon_threadsafe(self._dispatch, run_id, payload)

    def _dispatch(self, run_id: str, payload: dict[str, Any]) -> None:
        for q in list(self._subs.get(run_id, [])):
            if q.full():
                try:
                    q.get_nowait()
                except asyncio.QueueEmpty:
                    pass
                resync = {"revision": payload["revision"], "as_of": payload["as_of"], "resync": True, "alert_changes": payload.get("alert_changes", [])}
                try:
                    q.put_nowait(resync)
                except asyncio.QueueFull:
                    pass
            else:
                try:
                    q.put_nowait(payload)
                except asyncio.QueueFull:
                    pass


class RunCoordinator:
    def __init__(self, storage: Storage, hub: EventHub):
        self.storage = storage
        self.hub = hub
        self._runs: dict[str, RunRuntime] = {}
        self._tasks: dict[str, asyncio.Task[None]] = {}
        self._global_lock = threading.RLock()

    def create_run(
        self,
        *,
        session_id: str,
        mode: str,
        template_id: str,
        start_at: str | None,
        seed: int,
        parameters: dict[str, Any],
        autoplay_steps: int = 0,
    ) -> str:
        run_id = f"run_{uuid.uuid4().hex[:10]}"
        demo_date, start_ms, visits, windows, batches = generate_scenario(
            run_id=run_id,
            template_id=template_id,
            start_at_iso=start_at,
            seed=seed,
            parameters=parameters,
        )
        self.storage.create_run(
            run_id=run_id,
            session_id=session_id,
            mode=mode,
            template_id=template_id,
            demo_date=demo_date,
            start_at_ms=start_ms,
            seed=seed,
            parameters=parameters,
            total_batches=len(batches),
            visits=visits,
            windows=windows,
        )
        rt = RunRuntime(
            run_id=run_id,
            session_id=session_id,
            batches=batches,
            windows=windows,
            visits_by_id={v.visit_id: v for v in visits},
            speed=10,
            status=RunStatus.ready,
        )
        with self._global_lock:
            self._runs[run_id] = rt

        for _ in range(autoplay_steps):
            if not self.step_once(run_id):
                break
        return run_id

    def _get_or_restore(self, run_id: str) -> RunRuntime | None:
        with self._global_lock:
            if run_id in self._runs:
                return self._runs[run_id]
        row = self.storage.get_run(run_id)
        if not row:
            return None
        params = json.loads(row["parameters_json"])
        _, _, visits, windows, batches = generate_scenario(
            run_id=run_id,
            template_id=row["template_id"],
            start_at_iso=ms_to_iso_z(row["start_at_ms"]),
            seed=row["seed"],
            parameters=params,
        )
        ckpt = json.loads(row["checkpoint_json"] or "{}")
        ctx = ContextState.from_dict(ckpt.get("ctx", {})) if ckpt.get("ctx") else ContextState()
        pstate = PolicyState.from_dict(ckpt.get("pstate", {})) if ckpt.get("pstate") else PolicyState()
        last_tel = TelemetrySample(**ckpt["last_telemetry"]) if ckpt.get("last_telemetry") else None
        rt = RunRuntime(
            run_id=run_id,
            session_id=row["session_id"],
            batches=batches,
            windows=windows,
            visits_by_id={v.visit_id: v for v in visits},
            ctx=ctx,
            pstate=pstate,
            last_telemetry_sample=last_tel,
            det_seq=ckpt.get("det_seq", 0),
            cursor=row["cursor"],
            speed=row["speed"],
            status=RunStatus(row["status"]),
        )
        with self._global_lock:
            self._runs[run_id] = rt
        return rt

    def acknowledge_incident(
        self, run_id: str, session_id: str, incident_id: str, expected_change_id: str,
    ) -> tuple[str, int, dict[str, Any]]:
        rt = self._get_or_restore(run_id)
        if rt is None or rt.session_id != session_id:
            return "not_found", 0, {"message": "Run not found."}
        with rt.lock:
            result = self.storage.acknowledge_incident(
                run_id=run_id, session_id=session_id, incident_id=incident_id, expected_change_id=expected_change_id,
            )
            if result[0] == "ok" and "change_id" in result[2]:
                for active in rt.pstate.active_incidents.values():
                    if active.incident_id == incident_id:
                        active.review_state = "acknowledged"
                        active.latest_change_id = result[2]["change_id"]
            return result

    def step_once(self, run_id: str) -> bool:
        """Process the next atomic SourceBatch synchronously. Returns True if a batch was processed."""
        rt = self._get_or_restore(run_id)
        if rt is None:
            return False
        with rt.lock:
            if rt.cursor >= len(rt.batches):
                return False
            batch = rt.batches[rt.cursor]
            # Publish in-memory changes only once their SQLite transaction commits.
            ctx = deepcopy(rt.ctx)
            pstate = deepcopy(rt.pstate)
            last_sample = rt.last_telemetry_sample
            det_seq = rt.det_seq
            out = PolicyOutput()
            ctx_events = []
            all_joined = []
            all_assessments = []
            gaps_to_upsert: list[dict[str, Any]] = []
            gaps_to_close: list[tuple[str, int]] = []

            # 1. Handle window_start markers
            for mk in batch.clock_markers:
                if mk.kind == ClockMarkerKind.window_start:
                    if ctx.active_segment_id and ctx.active_segment_id != mk.segment_id:
                        break_visual_continuity(ctx)
                    ctx.active_segment_id = mk.segment_id
                    ctx.active_patrol_id = mk.patrol_id
                    ctx.window_start_ms = mk.window_start_ms or mk.at_ms
                    ctx.last_frame_at_ms = ctx.last_frame_id = None
                    ctx.last_telemetry_at_ms = ctx.last_telemetry_id = None
                    ctx.active_telemetry_gap_id = None
                    ctx.active_telemetry_gap_start_ms = None
                    ctx.active_video_gap_id = None
                    ctx.active_video_gap_start_ms = None
                    last_sample = None

            # 2. Apply visit facts in source order
            for vf in batch.visit_facts:
                ev = apply_visit_fact(ctx, vf, rt.visits_by_id)
                if ev:
                    ctx_events.append(ev)

            # 3. Apply telemetry samples (available to same-time frames)
            for s in batch.telemetry_samples:
                if ctx.active_telemetry_gap_id is not None:
                    gaps_to_close.append((ctx.active_telemetry_gap_id, s.at_ms))
                    ctx.active_telemetry_gap_id = None
                    ctx.active_telemetry_gap_start_ms = None
                ctx.last_telemetry_at_ms = s.at_ms
                ctx.last_telemetry_id = s.telemetry_id
                last_sample = s
                evaluate_telemetry_policy(ctx, pstate, s, out)

            # 4. Normalize and evaluate frames in frame_no order
            for fi in sorted(batch.frames, key=lambda x: x.frame_no):
                if ctx.active_video_gap_id is not None:
                    gaps_to_close.append((ctx.active_video_gap_id, fi.at_ms))
                    ctx.active_video_gap_id = None
                    ctx.active_video_gap_start_ms = None
                joined, det_seq = normalize_frame(run_id, fi, last_sample, det_seq)
                all_joined.append(joined)
                assessments, evs, crossings = process_frame_context(ctx, joined)
                all_assessments.extend(assessments)
                ctx_events.extend(evs)
                evaluate_frame_policy(ctx, pstate, joined, assessments, crossings, out)
                ctx.last_frame_at_ms = fi.at_ms
                ctx.last_frame_id = fi.frame_id

            # 5. Evaluate health ticks AFTER same-time arrivals
            has_tick = any(mk.kind == ClockMarkerKind.tick for mk in batch.clock_markers)
            if has_tick:
                gaps_to_upsert.extend(evaluate_health_tick(ctx, pstate, batch.at_ms, DRONE_ID, out))

            # 6. Close windows on window_end
            for mk in batch.clock_markers:
                if mk.kind == ClockMarkerKind.window_end:
                    if ctx.active_telemetry_gap_id is not None:
                        gaps_to_close.append((ctx.active_telemetry_gap_id, mk.at_ms))
                        ctx.active_telemetry_gap_id = None
                    if ctx.active_video_gap_id is not None:
                        gaps_to_close.append((ctx.active_video_gap_id, mk.at_ms))
                        ctx.active_video_gap_id = None
                    mark_window_end_unobserved(pstate, out, mk.at_ms)

            is_done = (batch.next_cursor >= len(rt.batches))
            new_status = RunStatus.completed if is_done else rt.status

            ckpt = {
                "ctx": ctx.to_dict(),
                "pstate": pstate.to_dict(),
                "det_seq": det_seq,
                "last_telemetry": last_sample.model_dump() if last_sample else None,
            }
            new_rev = self.storage.commit_batch(
                run_id=run_id,
                next_cursor=batch.next_cursor,
                committed_at_ms=batch.at_ms,
                active_segment_id=ctx.active_segment_id or batch.segment_id,
                new_status=new_status.value,
                visit_facts=batch.visit_facts,
                telemetry_samples=batch.telemetry_samples,
                joined_frames=all_joined,
                assessments=all_assessments,
                context_events=ctx_events,
                policy_out=out,
                tracks_snapshot=ctx.tracks,
                gaps_to_upsert=gaps_to_upsert,
                gaps_to_close=gaps_to_close,
                checkpoint_dict=ckpt,
            )
            rt.ctx, rt.pstate = ctx, pstate
            rt.last_telemetry_sample, rt.det_seq = last_sample, det_seq
            rt.cursor = batch.next_cursor
            rt.status = new_status

            changed_resources = ["snapshot"]
            if all_joined:
                changed_resources.append("frames")
            if batch.telemetry_samples:
                changed_resources.append("telemetry")
            if ctx_events or out.new_events:
                changed_resources.append("events")
            if out.opened_incidents or out.updated_incidents:
                changed_resources.append("incidents")

            self.hub.publish(
                run_id,
                {
                    "revision": new_rev,
                    "as_of": ms_to_iso_z(batch.at_ms),
                    "changed_resources": changed_resources,
                    "alert_changes": out.alert_changes,
                },
            )
            return True

    def run_to_completion(self, run_id: str) -> None:
        while self.step_once(run_id):
            pass

    async def start_playback(self, run_id: str) -> int:
        rt = self._get_or_restore(run_id)
        if rt is None:
            raise KeyError(run_id)
        if rt.cursor >= len(rt.batches):
            rt.status = RunStatus.completed
            return self.storage.update_run_status(run_id, RunStatus.completed.value)
        rt.status = RunStatus.running
        rev = self.storage.update_run_status(run_id, RunStatus.running.value)
        self.hub.publish(run_id, {"revision": rev, "as_of": None, "changed_resources": ["snapshot"], "alert_changes": []})
        if run_id not in self._tasks or self._tasks[run_id].done():
            self._tasks[run_id] = asyncio.create_task(self._playback_loop(run_id))
        return rev

    async def pause_playback(self, run_id: str) -> int:
        rt = self._get_or_restore(run_id)
        if rt is None:
            raise KeyError(run_id)
        task = self._tasks.pop(run_id, None)
        if task:
            task.cancel()
        rt.status = RunStatus.paused if rt.cursor < len(rt.batches) else RunStatus.completed
        rev = self.storage.update_run_status(run_id, rt.status.value)
        self.hub.publish(run_id, {"revision": rev, "as_of": None, "changed_resources": ["snapshot"], "alert_changes": []})
        return rev

    async def set_speed(self, run_id: str, speed: int) -> int:
        rt = self._get_or_restore(run_id)
        if rt is None:
            raise KeyError(run_id)
        rt.speed = speed
        rev = self.storage.update_run_status(run_id, rt.status.value, speed=speed)
        self.hub.publish(run_id, {"revision": rev, "as_of": None, "changed_resources": ["snapshot"], "alert_changes": []})
        return rev

    async def _playback_loop(self, run_id: str) -> None:
        try:
            while True:
                rt = self._get_or_restore(run_id)
                if rt is None or rt.status != RunStatus.running:
                    break
                processed = self.step_once(run_id)
                if not processed or rt.status == RunStatus.completed:
                    break
                delay = 1.0 / max(1, rt.speed)
                await asyncio.sleep(delay)
        except asyncio.CancelledError:
            pass
