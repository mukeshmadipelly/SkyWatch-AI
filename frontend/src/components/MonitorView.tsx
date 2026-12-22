import { useState } from "react";
import {
  Activity,
  ArrowRight,
  CalendarClock,
  ChevronRight,
  CircleCheck,
  Gauge,
  Radio,
  Scan,
  ShieldAlert,
  ShieldCheck,
  Video,
} from "lucide-react";
import type { CoverageInfo, EventItem, IncidentItem, RunSnapshot, ZoneInfo } from "../types";
import { SiteMap } from "./SiteMap";
import { VideoReplayPlayer } from "./VideoReplayPlayer";

interface Props {
  snapshot: RunSnapshot;
  zones: ZoneInfo[];
  incidents: IncidentItem[];
  events: EventItem[];
  coverage: CoverageInfo | null;
  onOpenIncident: (incidentId: string) => void;
  onOpenFrame: (frameId: string) => void;
  onSelectZone: (zoneId: string) => void;
  onViewIncidents: () => void;
  onViewEvents: () => void;
}

const severity = {
  critical: "text-rose-300 bg-rose-400/10",
  high: "text-amber-300 bg-amber-400/10",
  medium: "text-sky-300 bg-sky-400/10",
  low: "text-slate-300 bg-slate-400/10",
};

export function IncidentList({ items, onOpen }: { items: IncidentItem[]; onOpen: (id: string) => void }) {
  return (
    <ul className="divide-y divide-navy-700">
      {items.map((i) => (
        <li key={i.incident_id}>
          <button
            type="button"
            className="group w-full space-y-2 px-5 py-4 text-left hover:bg-navy-850 focus-visible:!outline-offset-[-3px]"
            onClick={() => onOpen(i.incident_id)}
          >
            <span className="flex flex-wrap items-center gap-2 text-xs">
              <span
                className={`rounded px-1.5 py-0.5 text-[11px] font-semibold capitalize ${severity[i.current_severity]}`}
              >
                {i.current_severity}
              </span>
              <span className="font-mono text-slate-400">{i.rule_id}</span>
              <span
                className={`ml-auto capitalize ${i.review_state === "new" ? "text-amber-200" : "text-emerald-300"}`}
              >
                {i.review_state}
              </span>
              <ChevronRight size={15} className="text-slate-400 group-hover:text-cyan-300" />
            </span>
            <span className="block text-sm font-semibold text-white">{i.title}</span>
            <span className="block text-[13px] leading-5 text-slate-300">{i.reason}</span>
            <span className="flex flex-wrap justify-between gap-1 text-xs text-slate-400">
              <span>
                {i.zone_name || "Drone link"} · {i.observation_state}
              </span>
              <span>{i.first_triggered_at_local}</span>
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}

export function MonitorView({
  snapshot: run,
  zones,
  incidents,
  events,
  coverage,
  onOpenIncident,
  onOpenFrame,
  onSelectZone,
  onViewIncidents,
  onViewEvents,
}: Props) {
  const [panel, setPanel] = useState<"activity" | "schedule" | null>(null);
  const [showMap, setShowMap] = useState(false);
  const frame = run.latest_frame;
  const tel = run.latest_telemetry;
  const pct = run.total_batches ? (run.cursor / run.total_batches) * 100 : 0;
  const schedule = panel ? panel === "schedule" : events.length === 0;
  const gaps = coverage?.gaps || [];
  const videoGap = gaps.some((g) => g.open && g.feed === "video");
  const telemetry = [
    ["Altitude", tel?.altitude_m == null ? null : `${tel.altitude_m.toFixed(1)} m`],
    ["Speed", tel?.speed_mps == null ? null : `${tel.speed_mps.toFixed(1)} m/s`],
    ["Heading", tel?.heading_deg == null ? null : `${Math.round(tel.heading_deg)}°`],
    ["Signal", tel?.signal_pct == null ? null : `${Math.round(tel.signal_pct)}%`],
    ["Battery", tel?.battery_pct == null ? null : `${+tel.battery_pct.toFixed(1)}%`],
    ["Flight state", tel?.flight_state?.replace(/_/g, " ")],
  ];
  return (
    <div className="grid min-w-0 gap-4 lg:grid-cols-[minmax(0,1.92fr)_minmax(340px,1fr)] xl:gap-5">
      <section className="sentinel-card overflow-hidden">
        {frame?.media_ref && !showMap ? (
          <div className="p-4">
            <VideoReplayPlayer
              mediaRef={frame.media_ref}
              offsetMs={frame.media_offset_ms ?? 0}
              detections={frame.detections}
            />
          </div>
        ) : (
          <SiteMap
            zones={zones}
            activeZoneId={videoGap ? null : frame?.camera_zone || null}
            incidents={incidents}
            onSelectZone={onSelectZone}
          />
        )}
        <div className="space-y-3 border-t border-navy-700 px-4 py-4 sm:px-5">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span
              className={`flex items-center gap-1.5 rounded-md px-2 py-1 font-medium capitalize ${run.status === "running" ? "bg-emerald-400/10 text-emerald-300" : "bg-cyan-400/10 text-cyan-200"}`}
            >
              <Radio size={14} />
              {run.status}
            </span>
            <span className="font-medium text-slate-300">
              {frame
                ? `${videoGap ? "Last frame · " : ""}${frame.frame_id} · ${frame.camera_zone_name || "Unknown zone"}`
                : run.segments.length + " patrol window" + (run.segments.length === 1 ? "" : "s")}
            </span>
            {frame?.media_ref && (
              <button className="link" onClick={() => setShowMap(!showMap)}>
                <Video size={14} />
                {showMap ? "Recording" : "Site map"}
              </button>
            )}
            <span className="ml-auto font-mono text-[11px] text-slate-400">
              {run.cursor} / {run.total_batches} · {Math.floor(pct)}%
            </span>
          </div>
          <div
            role="progressbar"
            aria-label="Run progress"
            aria-valuenow={Math.floor(pct)}
            className="h-1 overflow-hidden rounded-full bg-navy-700"
          >
            <div className="h-full rounded-full bg-cyan-300 transition-all" style={{ width: `${pct}%` }} />
          </div>
          {videoGap && (
            <p className="text-xs text-amber-300">
              No current video sample. Last observation at {frame?.at_local || "unknown time"}.
            </p>
          )}
          {frame ? (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="min-w-[60%] flex-1 text-sm leading-relaxed">{frame.description}</p>
                <button onClick={() => onOpenFrame(frame.frame_id)} className="link">
                  <Scan size={15} /> Inspect frame
                </button>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {frame.detections.map((d) => (
                  <button
                    key={d.detection_id}
                    className="rounded-md border border-navy-600 bg-navy-850 px-2 py-1 text-xs text-cyan-200 hover:border-cyan-300"
                    onClick={() => onOpenFrame(frame.frame_id)}
                  >
                    {d.source_phrase} · {d.motion} {d.object_zone} {d.gate_side !== "unknown" && d.gate_side}{" "}
                    {d.access_status !== "not_required" && d.access_status}
                  </button>
                ))}
                <span className="ml-auto self-center text-[11px] text-slate-400">
                  Frame telemetry · {frame.telemetry_quality}
                </span>
              </div>
            </>
          ) : (
            <p className="text-[13px] text-slate-400">
              Select <strong className="text-slate-200">Play</strong> to follow the patrol or{" "}
              <strong className="text-slate-200">Run all</strong> to review the full scenario.
            </p>
          )}
        </div>
      </section>

      <div className="grid min-w-0 gap-4 lg:row-span-2 lg:min-h-[570px] lg:grid-rows-2 lg:[contain:size] xl:gap-5">
        <section className="sentinel-card flex min-h-[225px] flex-col overflow-hidden">
          <div className="panel-title">
            <h2>
              <ShieldAlert />
              Incident queue{" "}
              <span className="rounded-md bg-navy-700 px-2 py-0.5 font-mono text-xs text-slate-300">
                {incidents.length}
              </span>
            </h2>
            <button className="link" onClick={onViewIncidents}>
              View all <ArrowRight size={14} />
            </button>
          </div>
          {incidents.length ? (
            <div className="max-h-[350px] overflow-y-auto lg:h-0 lg:max-h-none lg:flex-1">
              <IncidentList items={incidents} onOpen={onOpenIncident} />
            </div>
          ) : (
            <div className="flex flex-1 flex-col items-center justify-center gap-2 px-5 py-6 text-center">
              <div className="mb-2 grid h-14 w-14 place-items-center rounded-full border border-emerald-300/15 bg-emerald-400/[.06] text-emerald-300 shadow-[0_0_0_8px_#34d39905]">
                <ShieldCheck size={27} />
              </div>
              <h3 className="text-[15px] font-semibold">No incidents yet</h3>
              <p className="max-w-[245px] text-[13px] leading-relaxed text-slate-400">
                {run.cursor
                  ? "No alerts were raised in the indexed observations."
                  : "Security and safety alerts will appear here during the patrol."}
              </p>
            </div>
          )}
        </section>
        <section className="sentinel-card flex flex-col overflow-hidden">
          <div className="panel-title">
            <h2>
              {schedule ? (
                <>
                  <CalendarClock />
                  Patrol schedule
                </>
              ) : (
                <>
                  <Activity />
                  Activity log
                </>
              )}
            </h2>
            <button className="link" onClick={() => setPanel(schedule ? "activity" : "schedule")}>
              {schedule ? "Activity log" : "Schedule"} <ChevronRight size={14} />
            </button>
          </div>
          <div className="max-h-72 overflow-y-auto px-5 lg:h-0 lg:max-h-none lg:flex-1">
            {schedule ? (
              <ol className="py-2">
                {run.segments.map((s, index) => {
                  const done = run.committed_at && run.committed_at >= s.end_at;
                  const current = !done && s.segment_id === run.active_segment_id;
                  return (
                    <li key={s.segment_id} className="relative flex items-center gap-3 py-2.5">
                      {index < run.segments.length - 1 && (
                        <span className="absolute left-[13px] top-1/2 h-full w-px bg-navy-600" />
                      )}
                      <span
                        className={`relative grid h-7 w-7 shrink-0 place-items-center rounded-full border font-mono text-[11px] ${done ? "border-emerald-400/25 bg-[#123033] text-emerald-300" : current || (!run.cursor && !index) ? "border-cyan-400/30 bg-[#103444] text-cyan-200" : "border-navy-600 bg-navy-850 text-slate-300"}`}
                      >
                        {done ? <CircleCheck size={15} /> : String(index + 1).padStart(2, "0")}
                      </span>
                      <div>
                        <p className="text-[13px] font-medium text-slate-200">{s.label}</p>
                        <p className="mt-0.5 font-mono text-[11px] text-slate-400">
                          {s.start_local.slice(0, 8)} – {s.end_local}
                        </p>
                      </div>
                    </li>
                  );
                })}
              </ol>
            ) : (
              <>
                {!events.length && (
                  <p className="py-10 text-center text-sm text-slate-400">No observations logged yet.</p>
                )}
                {events.map((ev) => (
                  <div key={ev.event_id} className="border-b border-navy-700 py-3 text-[13px]">
                    <p className="mb-1 flex justify-between gap-2 text-[11px]">
                      <span className="font-mono uppercase text-cyan-300">{ev.kind.replace(/_/g, " ")}</span>
                      <span className="text-slate-400">{ev.triggered_at_local}</span>
                    </p>
                    {ev.frame_ids.length ? (
                      <button
                        className="text-left hover:text-cyan-200"
                        onClick={() => onOpenFrame(ev.frame_ids[0])}
                      >
                        {ev.summary}
                      </button>
                    ) : (
                      ev.summary
                    )}
                  </div>
                ))}
              </>
            )}
          </div>
          {!schedule && (
            <button className="link border-t border-navy-700 px-5 py-3" onClick={onViewEvents}>
              Explore events <ArrowRight size={14} />
            </button>
          )}
        </section>
      </div>

      <section className="sentinel-card">
        <div className="panel-title">
          <h2>
            <Gauge />
            Flight telemetry
          </h2>
          <span className={`text-xs ${tel?.quality === "stale" ? "text-amber-300" : "text-slate-400"}`}>
            {tel
              ? `${tel.at_local} · ${tel.quality} · ${(tel.age_ms ?? 0) / 1000}s old`
              : "Awaiting first sample"}
          </span>
        </div>
        <dl className="grid grid-cols-3 gap-4 px-5 py-4 sm:grid-cols-6">
          {telemetry.map(([label, value]) => (
            <div key={label}>
              <dt className="text-xs text-slate-400">{label}</dt>
              <dd className="mt-1.5 font-mono text-sm text-slate-100">{value ?? "—"}</dd>
            </div>
          ))}
        </dl>
        {gaps.length > 0 && (
          <details className="border-t border-navy-700 px-5 py-3 text-xs text-amber-200">
            <summary className="cursor-pointer">
              {gaps.length} recorded feed gap{gaps.length === 1 ? "" : "s"} · {run.counts.open_gaps} open
            </summary>
            {gaps.map((g) => (
              <p key={g.gap_id} className="mt-2 capitalize">
                {g.feed} · {g.start_local} → {g.end_local || "ongoing"}
              </p>
            ))}
          </details>
        )}
      </section>
    </div>
  );
}
