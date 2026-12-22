import { useEffect, useState } from "react";
import { Filter, Search, X } from "lucide-react";
import { fetchEvents, fetchFrameDetail, fetchFrames } from "../api";
import type { EventItem, FrameDetail, FrameSummary, ZoneInfo } from "../types";
import { VideoReplayPlayer } from "./VideoReplayPlayer";

interface Props {
  runId: string;
  revision: number;
  zones: ZoneInfo[];
  initialMode?: "frames" | "events" | "entries";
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
  const [mode, setMode] = useState<"frames" | "events" | "entries">(initialMode);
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
  const [detail, setDetail] = useState<FrameDetail | null>(null);

  useEffect(() => {
    setMode(initialMode);
  }, [initialMode]);

  useEffect(() => {
    if (initialZone !== undefined) setZone(initialZone);
  }, [initialZone]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    if (mode === "frames") {
      fetchFrames(runId, { object_type: objectType, color, zone, tag, q, limit: 50 })
        .then((res) => {
          if (!cancelled) {
            setFrames(res.items);
            setFramesTotal(res.total);
          }
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
    } else {
      fetchEvents(runId, {
        kind: mode === "entries" ? "entry" : undefined,
        object_type: objectType,
        color,
        zone,
        category: tag,
        limit: 50,
      })
        .then((res) => {
          if (!cancelled) {
            setEvents(res.items);
            setEventsTotal(res.total);
          }
        })
        .finally(() => {
          if (!cancelled) setLoading(false);
        });
    }
    return () => {
      cancelled = true;
    };
  }, [runId, revision, mode, objectType, color, zone, tag, q]);

  useEffect(() => {
    if (!inspectFrameId) return;
    fetchFrameDetail(runId, inspectFrameId).then(setDetail).catch(() => setDetail(null));
  }, [runId, inspectFrameId]);

  function openFrame(frameId: string) {
    fetchFrameDetail(runId, frameId).then(setDetail).catch(() => setDetail(null));
  }

  return (
    <div className="space-y-4">
      <div className="sentinel-card space-y-3 p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center rounded-lg border border-navy-600 bg-navy-950 p-0.5" role="tablist" aria-label="Evidence grain">
            {(["frames", "events", "entries"] as const).map((m) => (
              <button
                key={m}
                type="button"
                role="tab"
                aria-selected={mode === m}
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
            Showing <strong className="text-slate-100">{mode === "frames" ? framesTotal : eventsTotal}</strong> matching{" "}
            {mode}
          </span>
        </div>

        <div className="grid grid-cols-2 gap-2.5 md:grid-cols-6">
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
              <option key={z.zone_id} value={z.zone_id}>{z.zone_id} — {z.name}</option>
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

        {(objectType || color || zone || tag || q) && (
          <button
            type="button"
            onClick={() => {
              setObjectType("");
              setColor("");
              setZone("");
              setTag("");
              setQ("");
            }}
            className="inline-flex items-center gap-1 text-xs text-cyan-300 hover:underline"
          >
            <Filter className="h-3 w-3" /> Clear filters
          </button>
        )}
      </div>

      <div className="sentinel-card overflow-x-auto">
        {loading ? (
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
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-400">No indexed frames match these filters.</td>
                </tr>
              ) : (
                frames.map((f) => (
                  <tr
                    key={f.frame_id}
                    onClick={() => openFrame(f.frame_id)}
                    className="cursor-pointer transition hover:bg-navy-850"
                  >
                    <td className="px-4 py-2.5 font-mono font-semibold text-cyan-300">{f.frame_id}</td>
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
                          <span key={t} className="rounded bg-navy-800 px-1.5 py-0.5 text-[10px] text-slate-300">{t}</span>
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
                <th className="px-4 py-2.5">Event</th>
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
                  <td colSpan={6} className="px-4 py-8 text-center text-slate-400">No matching {mode} found.</td>
                </tr>
              ) : (
                events.map((ev) => (
                  <tr key={ev.event_id} className="hover:bg-navy-850">
                    <td className="px-4 py-2.5 font-mono text-cyan-300">{ev.event_id}</td>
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
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/65 p-4 backdrop-blur-sm" role="dialog" aria-modal="true" aria-label={`Frame ${detail.frame_id} detail`}>
          <div className="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-xl border border-navy-600 bg-navy-950 p-5 shadow-2xl">
            <div className="flex items-center justify-between border-b border-navy-700 pb-3">
              <div>
                <h3 className="text-sm font-semibold text-slate-50">
                  Frame {detail.frame_id} · {detail.segment_id} (#{detail.frame_no})
                </h3>
                <p className="tabular text-xs text-slate-400">{detail.at_local}</p>
              </div>
              <button
                type="button"
                onClick={() => {
                  setDetail(null);
                  onClearInspect();
                }}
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
              <p className="rounded-lg border border-navy-700 bg-navy-900 p-3 text-sm text-slate-100">{detail.description}</p>
              <div>
                <h4 className="mb-1.5 font-semibold uppercase tracking-wider text-slate-400">Derived Classification Flags</h4>
                <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {Object.entries(detail.flags).map(([k, v]) => (
                    <div key={k} className="rounded border border-navy-700 bg-navy-900 px-2.5 py-1.5">
                      <div className="text-[10px] text-slate-400">{k}</div>
                      <div className={`font-mono text-xs font-semibold uppercase ${v === "yes" ? "text-amber-300" : "text-slate-300"}`}>{v}</div>
                    </div>
                  ))}
                </div>
              </div>
              <div>
                <h4 className="mb-1.5 font-semibold uppercase tracking-wider text-slate-400">Associated Telemetry</h4>
                <div className="rounded-lg border border-navy-700 bg-navy-900 p-3 text-slate-200 tabular">
                  {detail.telemetry.telemetry_id ? (
                    <>
                      ID <span className="font-mono text-cyan-300">{detail.telemetry.telemetry_id}</span> ({detail.telemetry.quality}, age{" "}
                      {detail.telemetry.age_ms ?? 0} ms) · Battery {detail.telemetry.battery_pct}% · Alt {detail.telemetry.altitude_m} m · Speed{" "}
                      {detail.telemetry.speed_mps} m/s · State: {detail.telemetry.flight_state}
                    </>
                  ) : (
                    <span className="text-amber-300">Missing — no preceding valid telemetry sample available.</span>
                  )}
                </div>
              </div>
              {detail.linked_events.length > 0 && (
                <div>
                  <h4 className="mb-1.5 font-semibold uppercase tracking-wider text-slate-400">Linked Events</h4>
                  <ul className="space-y-1.5">
                    {detail.linked_events.map((e) => (
                      <li key={`${e.event_id}-${e.role}`} className="rounded border border-navy-700 bg-navy-900 px-3 py-2">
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
        </div>
      )}
    </div>
  );
}
