import { Modal } from "./Modal";
import { useEffect, useState } from "react";
import { Filter, Search, X } from "lucide-react";
import { fetchEvents, fetchFrameDetail, fetchFrames } from "../api";
import type { EventItem, FrameDetail, FrameSummary, ZoneInfo } from "../types";
import { VideoReplayPlayer } from "./VideoReplayPlayer";

interface Props {
  runId: string;
  revision: number;
  zones: ZoneInfo[];
  initialMode?: "frames" | "events" | "entries" | "tracks";
  initialZone?: string;
  inspectFrameId?: string | null;
  onClearInspect: () => void;
}

export function EvidenceView({
  runId,
  revision,
  zones,
  initialMode = "frames",
  initialZone = "",
  inspectFrameId,
  onClearInspect,
}: Props) {
  const [mode, setMode] = useState<"frames" | "events" | "entries" | "tracks">(initialMode);
  const [objectType, setObjectType] = useState("");
  const [color, setColor] = useState("");
  const [zone, setZone] = useState(initialZone);
  const [tag, setTag] = useState("");
  const [q, setQ] = useState("");
  const [frames, setFrames] = useState<FrameSummary[]>([]);
  const [framesTotal, setFramesTotal] = useState(0);
  const [events, setEvents] = useState<EventItem[]>([]);
  const [eventsTotal, setEventsTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [offset, setOffset] = useState(0);
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [motion, setMotion] = useState("");
  const [access, setAccess] = useState("");
  const [error, setError] = useState("");
  const [openId, openFrame] = useState<string | null>(null);
  const total = mode === "frames" ? framesTotal : eventsTotal;
  const [detail, setDetail] = useState<FrameDetail | null>(null);

  useEffect(() => {
    setMode(initialMode);
  }, [initialMode]);

  useEffect(() => {
    if (initialZone !== undefined) setZone(initialZone);
  }, [initialZone]);

  useEffect(() => {
    setOffset(0);
  }, [mode, objectType, color, zone, tag, q, from, to, motion, access]);

  useEffect(() => {
    let cancelled = false;
    if (from && to && from > to) {
      setError("The end time must follow the start time.");
      setLoading(false);
      return;
    }
    const params = {
      object_type: objectType,
      color,
      zone,
      offset,
      limit: 50,
      from: from && new Date(from + "+05:30").toISOString(),
      to: to && new Date(to + "+05:30").toISOString(),
    };
    async function load() {
      setLoading(true);
      setError("");
      try {
        if (mode === "frames") {
          const res = await fetchFrames(runId, { ...params, tag, q, motion, access_status: access });
          if (!cancelled) {
            setFrames(res.items);
            setFramesTotal(res.total);
          }
        } else {
          const res = await fetchEvents(runId, {
            ...params,
            category: tag,
            kind: mode === "entries" ? "entry" : mode === "tracks" ? "tracked_sighting" : undefined,
          });
          if (!cancelled) {
            setEvents(res.items);
            setEventsTotal(res.total);
          }
        }
      } catch {
        if (!cancelled) setError("Could not load evidence. Check your connection and retry.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }
    load();
    return () => {
      cancelled = true;
    };
  }, [runId, revision, mode, objectType, color, zone, tag, q, offset, from, to, motion, access]);

  useEffect(() => {
    const id = inspectFrameId || openId;
    if (!id) return;
    let cancelled = false;
    fetchFrameDetail(runId, id)
      .then((res) => {
        if (!cancelled) setDetail(res);
      })
      .catch(() => {
        if (!cancelled) {
          setError("This frame is unavailable.");
          closeDetail();
        }
      });
    return () => {
      cancelled = true;
    };
  }, [runId, inspectFrameId, openId]);

  function closeDetail() {
    openFrame(null);
    setDetail(null);
    onClearInspect();
  }

  return (
    <div className="space-y-4">
      <div className="sentinel-card space-y-3 p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="segments flex-wrap" role="group" aria-label="Evidence grain">
            {(["frames", "events", "entries", "tracks"] as const).map((m) => (
              <button
                key={m}
                type="button"
                aria-pressed={mode === m}
                onClick={() => setMode(m)}
                className={`rounded-md px-3 py-1.5 text-xs font-medium capitalize transition ${
                  mode === m ? "bg-cyan-500/20 text-cyan-200" : "text-slate-400 hover:text-slate-200"
                }`}
              >
                {m}
              </button>
            ))}
          </div>
          <span className="tabular text-xs text-slate-400">
            <strong className="text-slate-100">{total}</strong> matching {mode}
          </span>
        </div>

        <div className="grid grid-cols-2 gap-2.5 md:grid-cols-3 xl:grid-cols-6">
          <label className="relative col-span-2">
            <span className="sr-only">Search text</span>
            <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-slate-500" />
            <input
              type="text"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Search description or frame ID (e.g. F0090)…"
              disabled={mode !== "frames"}
              className="w-full rounded-lg border border-navy-600 bg-navy-950 py-1.5 pl-8 pr-2.5 text-xs text-slate-100 placeholder:text-slate-500 focus:border-cyan-400 focus:outline-none disabled:opacity-40"
            />
          </label>
          <select
            value={objectType}
            onChange={(e) => setObjectType(e.target.value)}
            aria-label="Filter by object type"
            className="rounded-lg border border-navy-600 bg-navy-950 px-2.5 py-1.5 text-xs text-slate-100 focus:border-cyan-400 focus:outline-none"
          >
            <option value="">All objects</option>
            <option value="person">person</option>
            <option value="truck">truck</option>
            <option value="car">car</option>
            {["motorcycle", "package", "weapon_like", "unknown", "other"].map((o) => (
              <option key={o} value={o}>
                {o.replace("_", " ")}
              </option>
            ))}
            <option value="obstacle">obstacle</option>
            <option value="smoke_like">smoke_like</option>
            <option value="flame_like">flame_like</option>
          </select>
          <select
            value={color}
            onChange={(e) => setColor(e.target.value)}
            aria-label="Filter by color"
            className="rounded-lg border border-navy-600 bg-navy-950 px-2.5 py-1.5 text-xs text-slate-100 focus:border-cyan-400 focus:outline-none"
          >
            <option value="">All colors</option>
            <option value="blue">blue</option>
            <option value="red">red</option>
            <option value="white">white</option>
            <option value="silver">silver</option>
          </select>
          <select
            value={zone}
            onChange={(e) => setZone(e.target.value)}
            aria-label="Filter by zone"
            className="rounded-lg border border-navy-600 bg-navy-950 px-2.5 py-1.5 text-xs text-slate-100 focus:border-cyan-400 focus:outline-none"
          >
            <option value="">All zones</option>
            {zones.map((z) => (
              <option key={z.zone_id} value={z.zone_id}>
                {z.zone_id} — {z.name}
              </option>
            ))}
          </select>
          <select
            value={tag}
            onChange={(e) => setTag(e.target.value)}
            aria-label="Filter by classification tag"
            className="rounded-lg border border-navy-600 bg-navy-950 px-2.5 py-1.5 text-xs text-slate-100 focus:border-cyan-400 focus:outline-none"
          >
            <option value="">All tags</option>
            <option value="normal_activity">normal_activity</option>
            <option value="suspicious">suspicious</option>
            <option value="hazardous">hazardous</option>
            <option value="emergency">emergency</option>
            <option value="operational">operational</option>
            <option value="restricted_zone">restricted_zone</option>
          </select>
        </div>

        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
          <label className="space-y-1 text-xs text-slate-400">
            From (IST)
            <input
              type="datetime-local"
              step={1}
              className="field"
              value={from}
              onChange={(e) => setFrom(e.target.value)}
            />
          </label>
          <label className="space-y-1 text-xs text-slate-400">
            To (IST)
            <input
              type="datetime-local"
              step={1}
              className="field"
              value={to}
              onChange={(e) => setTo(e.target.value)}
            />
          </label>
          {mode === "frames" && (
            <>
              <label className="space-y-1 text-xs text-slate-400">
                Activity
                <select value={motion} onChange={(e) => setMotion(e.target.value)} className="field">
                  <option value="">All activity</option>
                  {["stationary", "walking", "moving", "climbing", "loading", "unloading", "unknown"].map(
                    (m) => (
                      <option key={m} value={m}>
                        {m}
                      </option>
                    ),
                  )}
                </select>
              </label>
              <label className="space-y-1 text-xs text-slate-400">
                Access
                <select value={access} onChange={(e) => setAccess(e.target.value)} className="field">
                  <option value="">All access states</option>
                  {["allowed", "unverified", "out_of_scope", "expired", "not_required", "unknown"].map(
                    (a) => (
                      <option key={a} value={a}>
                        {a.replace(/_/g, " ")}
                      </option>
                    ),
                  )}
                </select>
              </label>
            </>
          )}
        </div>
        {(objectType || color || zone || tag || q || from || to || motion || access) && (
          <button
            type="button"
            onClick={() => {
              setObjectType("");
              setColor("");
              setZone("");
              setTag("");
              setQ("");
              setFrom("");
              setTo("");
              setMotion("");
              setAccess("");
            }}
            className="inline-flex items-center gap-1 text-xs text-cyan-300 hover:underline"
          >
            <Filter className="h-3 w-3" /> Clear filters
          </button>
        )}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
        <span className="text-slate-400">
          {loading
            ? "Refreshing…"
            : total
              ? offset + 1 + "–" + Math.min(offset + 50, total) + " of " + total
              : "0 results"}
        </span>
        <div className="flex gap-2">
          <button className="sentinel-btn" disabled={!offset} onClick={() => setOffset(offset - 50)}>
            Previous
          </button>
          <button
            className="sentinel-btn"
            disabled={offset + 50 >= total}
            onClick={() => setOffset(offset + 50)}
          >
            Next
          </button>
        </div>
      </div>
      <div className="sentinel-card overflow-x-auto">
        {error ? (
          <p role="alert" className="p-4 text-sm text-amber-300">
            {error}
          </p>
        ) : loading && !total ? (
          <p className="p-6 text-center text-sm text-slate-400">Querying indexed records…</p>
        ) : mode === "frames" ? (
          <table className="w-full text-left text-xs">
            <thead className="border-b border-navy-700 bg-navy-850 text-[11px] uppercase tracking-wider text-slate-400">
              <tr>
                <th className="px-4 py-2.5">Frame</th>
                <th className="px-4 py-2.5">Local Time</th>
                <th className="px-4 py-2.5">Zone</th>
                <th className="px-4 py-2.5">Description</th>
                <th className="px-4 py-2.5">Telemetry</th>
                <th className="px-4 py-2.5">Tags</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-navy-800">
              {frames.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-400">
                    No indexed frames match these filters.
                  </td>
                </tr>
              ) : (
                frames.map((f) => (
                  <tr
                    key={f.frame_id}
                    onClick={() => openFrame(f.frame_id)}
                    className="cursor-pointer transition hover:bg-navy-850"
                  >
                    <td className="px-4 py-2.5 font-mono font-semibold text-cyan-300">
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          openFrame(f.frame_id);
                        }}
                      >
                        {f.frame_id}
                      </button>
                    </td>
                    <td className="px-4 py-2.5 tabular text-slate-300">{f.at_local}</td>
                    <td className="px-4 py-2.5 font-mono text-slate-300">{f.camera_zone || "—"}</td>
                    <td className="px-4 py-2.5 text-slate-100">{f.description}</td>
                    <td className="px-4 py-2.5">
                      <span
                        className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${
                          f.telemetry_quality === "valid"
                            ? "bg-emerald-500/15 text-emerald-300"
                            : "bg-amber-500/15 text-amber-200"
                        }`}
                      >
                        {f.telemetry_quality}
                      </span>
                    </td>
                    <td className="px-4 py-2.5">
                      <div className="flex flex-wrap gap-1">
                        {(f.tags || []).map((t) => (
                          <span
                            key={t}
                            className="rounded bg-navy-800 px-1.5 py-0.5 text-[10px] text-slate-300"
                          >
                            {t}
                          </span>
                        ))}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        ) : (
          <table className="w-full text-left text-xs">
            <thead className="border-b border-navy-700 bg-navy-850 text-[11px] uppercase tracking-wider text-slate-400">
              <tr>
                <th className="px-4 py-2.5">{mode === "tracks" ? "Track" : "Event"}</th>
                <th className="px-4 py-2.5">Kind</th>
                <th className="px-4 py-2.5">Time</th>
                <th className="px-4 py-2.5">Zone</th>
                <th className="px-4 py-2.5">Summary</th>
                <th className="px-4 py-2.5">Frames</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-navy-800">
              {events.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-400">
                    No matching {mode} found.
                  </td>
                </tr>
              ) : (
                events.map((ev) => (
                  <tr key={ev.event_id} className="hover:bg-navy-850">
                    <td className="px-4 py-2.5 font-mono text-cyan-300">
                      {mode === "tracks" ? ev.track_id : ev.event_id}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-[11px] uppercase text-slate-300">{ev.kind}</td>
                    <td className="px-4 py-2.5 tabular text-slate-300">{ev.triggered_at_local}</td>
                    <td className="px-4 py-2.5 font-mono text-slate-300">{ev.zone || "—"}</td>
                    <td className="px-4 py-2.5 text-slate-100">{ev.summary}</td>
                    <td className="px-4 py-2.5">
                      <div className="flex flex-wrap gap-1">
                        {ev.frame_ids.slice(0, 3).map((fid) => (
                          <button
                            key={fid}
                            type="button"
                            onClick={() => openFrame(fid)}
                            className="rounded border border-cyan-500/40 bg-cyan-500/10 px-1.5 py-0.5 font-mono text-[10px] text-cyan-200 hover:bg-cyan-500/20"
                          >
                            {fid}
                          </button>
                        ))}
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        )}
      </div>

      {/* Frame Detail Modal */}
      {detail && (
        <Modal label={`Frame ${detail.frame_id} detail`} onClose={closeDetail}>
          <div className="max-h-[85dvh] w-[94vw] max-w-2xl overflow-y-auto rounded-xl border border-navy-600 bg-navy-950 p-5 shadow-2xl">
            <div className="flex items-center justify-between border-b border-navy-700 pb-3">
              <div>
                <h3 className="text-sm font-semibold text-slate-50">
                  Reviewing frame {detail.frame_id} · {detail.segment_id} (#{detail.frame_no})
                </h3>
                <p className="tabular text-xs text-slate-400">{detail.at_local}</p>
              </div>
              <button
                type="button"
                onClick={closeDetail}
                className="sentinel-btn px-2 py-1"
                aria-label="Close frame detail"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            <div className="mt-4 space-y-4 text-xs">
              {detail.media_ref && (
                <VideoReplayPlayer
                  mediaRef={detail.media_ref}
                  offsetMs={detail.media_offset_ms ?? 0}
                  detections={detail.detections}
                  compact
                />
              )}
              <p className="rounded-lg border border-navy-700 bg-navy-900 p-3 text-sm text-slate-100">
                {detail.description}
              </p>
              {detail.detections.map((d) => (
                <p key={d.detection_id} className="rounded-lg bg-navy-850 p-3 text-slate-300">
                  <strong className="text-cyan-200">{d.source_phrase}</strong> · {d.motion} ·{" "}
                  {d.object_zone || "Unknown zone"} · {d.access_status || "Unknown access"}
                </p>
              ))}
              <div>
                <h4 className="mb-1.5 font-semibold uppercase tracking-wider text-slate-400">
                  Derived Classification Flags
                </h4>
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {Object.entries(detail.flags).map(([k, v]) => (
                    <div key={k} className="rounded border border-navy-700 bg-navy-900 px-2.5 py-1.5">
                      <div className="text-[10px] text-slate-400">{k}</div>
                      <div
                        className={`font-mono text-xs font-semibold uppercase ${v === "yes" ? "text-amber-300" : "text-slate-300"}`}
                      >
                        {v}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
              <div>
                <h4 className="mb-1.5 font-semibold uppercase tracking-wider text-slate-400">
                  Associated Telemetry
                </h4>
                <div className="rounded-lg border border-navy-700 bg-navy-900 p-3 text-slate-200 tabular">
                  {detail.telemetry.telemetry_id ? (
                    <>
                      ID <span className="font-mono text-cyan-300">{detail.telemetry.telemetry_id}</span> (
                      {detail.telemetry.quality}, age {detail.telemetry.age_ms ?? 0} ms) · Battery{" "}
                      {detail.telemetry.battery_pct}% · Alt {detail.telemetry.altitude_m} m · Speed{" "}
                      {detail.telemetry.speed_mps} m/s · State: {detail.telemetry.flight_state}
                    </>
                  ) : (
                    <span className="text-amber-300">
                      Missing — no preceding valid telemetry sample available.
                    </span>
                  )}
                </div>
              </div>
              {detail.linked_events.length > 0 && (
                <div>
                  <h4 className="mb-1.5 font-semibold uppercase tracking-wider text-slate-400">
                    Linked Events
                  </h4>
                  <ul className="space-y-1.5">
                    {detail.linked_events.map((e) => (
                      <li
                        key={`${e.event_id}-${e.role}`}
                        className="rounded border border-navy-700 bg-navy-900 px-3 py-2"
                      >
                        <span className="mr-2 font-mono text-cyan-300">{e.event_id}</span>
                        <span className="mr-2 uppercase text-slate-400">[{e.role}]</span>
                        <span className="text-slate-200">{e.summary}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </div>
        </Modal>
      )}
    </div>
  );
}
