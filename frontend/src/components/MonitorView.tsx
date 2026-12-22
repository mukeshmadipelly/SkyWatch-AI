import { AlertOctagon, Camera, CheckCircle2, Compass, Gauge, Radio, Wifi } from "lucide-react";
import type { EventItem, IncidentItem, RunSnapshot, ZoneInfo } from "../types";
import { SiteMap } from "./SiteMap";
import { VideoReplayPlayer } from "./VideoReplayPlayer";

interface Props {
  snapshot: RunSnapshot;
  zones: ZoneInfo[];
  incidents: IncidentItem[];
  events: EventItem[];
  onOpenIncident: (incidentId: string) => void;
  onOpenFrame: (frameId: string) => void;
  onSelectZone: (zoneId: string) => void;
}

const SEV_STYLE: Record<string, string> = {
  critical: "border-rose-500/60 bg-rose-500/15 text-rose-200",
  high: "border-amber-500/50 bg-amber-500/15 text-amber-200",
  medium: "border-cyan-500/40 bg-cyan-500/10 text-cyan-200",
  low: "border-slate-500/40 bg-slate-500/10 text-slate-300",
};

export function MonitorView({
  snapshot,
  zones,
  incidents,
  events,
  onOpenIncident,
  onOpenFrame,
  onSelectZone,
}: Props) {
  const frame = snapshot.latest_frame;
  const tel = snapshot.latest_telemetry;
  const pct = snapshot.total_batches ? Math.round((snapshot.cursor / snapshot.total_batches) * 100) : 0;

  return (
    <div className="space-y-4">
      <div className="grid gap-4 lg:grid-cols-12">
        {/* Main left: Current Frame + Telemetry Strip */}
        <div className="space-y-4 lg:col-span-7">
          <div className="sentinel-card overflow-hidden">
            <div className="flex items-center justify-between border-b border-navy-700/80 bg-navy-850 px-4 py-2.5">
              <div className="flex items-center gap-2">
                <Camera className="h-4 w-4 text-cyan-300" aria-hidden="true" />
                <span className="text-xs font-semibold uppercase tracking-wider text-slate-200">
                  {frame ? `Frame ${frame.frame_id} · ${frame.camera_zone || "—"} ${frame.camera_zone_name || ""}` : "Awaiting First Frame"}
                </span>
              </div>
              <span className="tabular font-mono text-xs text-slate-400">
                {frame ? frame.at_local : `Progress ${pct}%`}
              </span>
            </div>

            <div className="p-5">
              {frame ? (
                <div className="space-y-4">
                  <div className="rounded-xl border border-navy-700 bg-navy-950 p-4 space-y-3">
                    {frame.media_ref ? (
                      <VideoReplayPlayer
                        mediaRef={frame.media_ref}
                        offsetMs={frame.media_offset_ms ?? 0}
                        detections={frame.detections}
                      />
                    ) : (
                      <div className="flex items-center justify-between text-[11px] uppercase tracking-wider text-slate-400">
                        <span>Observed Scene (Text Feed Simulation)</span>
                        <span className="font-mono text-cyan-300">{frame.segment_id} · #{frame.frame_no}</span>
                      </div>
                    )}
                    <p className="text-lg font-medium leading-snug text-slate-50">{frame.description}</p>
                    <div className="mt-4 flex flex-wrap gap-2">
                      {frame.detections.length === 0 ? (
                        <span className="rounded-md border border-navy-700 bg-navy-900 px-2.5 py-1 text-xs text-slate-400">
                          Empty frame (analysed — no objects visible)
                        </span>
                      ) : (
                        frame.detections.map((d) => (
                          <div
                            key={d.detection_id}
                            className="flex items-center gap-2 rounded-lg border border-navy-600 bg-navy-850 px-2.5 py-1.5 text-xs"
                          >
                            <span className="font-semibold text-cyan-200">{d.source_phrase}</span>
                            <span className="text-slate-400">{d.motion}</span>
                            {d.object_zone && (
                              <span className="rounded bg-navy-700 px-1.5 py-0.5 font-mono text-[10px] text-slate-200">
                                {d.object_zone}
                              </span>
                            )}
                            {d.gate_side !== "unknown" && (
                              <span className="text-[10px] uppercase text-slate-400">{d.gate_side}</span>
                            )}
                            {d.access_status && d.access_status !== "not_required" && (
                              <span
                                className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${
                                  d.access_status === "allowed"
                                    ? "bg-emerald-500/20 text-emerald-300"
                                    : "bg-amber-500/20 text-amber-200"
                                }`}
                              >
                                {d.access_status}
                              </span>
                            )}
                          </div>
                        ))
                      )}
                    </div>
                  </div>

                  {/* Progress bar */}
                  <div>
                    <div className="mb-1 flex justify-between text-[11px] text-slate-400">
                      <span>Patrol Progress ({snapshot.segments.length} windows)</span>
                      <span className="tabular">{snapshot.cursor} / {snapshot.total_batches} ticks ({pct}%)</span>
                    </div>
                    <div className="h-1.5 w-full overflow-hidden rounded-full bg-navy-800">
                      <div className="h-full rounded-full bg-cyan-400 transition-all duration-200" style={{ width: `${pct}%` }} />
                    </div>
                  </div>

                  <div className="flex items-center justify-between text-xs text-slate-400">
                    <span>
                      Linked telemetry:{" "}
                      <span className={frame.telemetry_quality === "valid" ? "text-emerald-300" : "text-amber-300"}>
                        {frame.telemetry_id || "none"} ({frame.telemetry_quality})
                      </span>
                    </span>
                    <button
                      type="button"
                      onClick={() => onOpenFrame(frame.frame_id)}
                      className="font-medium text-cyan-300 hover:underline"
                    >
                      Inspect full frame record →
                    </button>
                  </div>
                </div>
              ) : (
                <div className="flex min-h-[160px] flex-col items-center justify-center rounded-xl border border-dashed border-navy-700 p-6 text-center">
                  <p className="text-sm font-medium text-slate-200">Simulation ready ({snapshot.template_id})</p>
                  <p className="mt-1 text-xs text-slate-400">
                    Click <strong>Play</strong>, <strong>+1s</strong>, or <strong>Run all</strong> in the header to begin processing telemetry and frames.
                  </p>
                </div>
              )}
            </div>
          </div>

          {/* Telemetry Strip */}
          <div className="sentinel-card grid grid-cols-2 gap-3 p-3.5 sm:grid-cols-5">
            <div className="flex flex-col gap-0.5">
              <span className="flex items-center gap-1 text-[11px] text-slate-400"><Gauge className="h-3 w-3" /> Altitude</span>
              <span className="tabular font-mono text-sm font-semibold text-slate-100">
                {tel?.altitude_m !== undefined ? `${tel.altitude_m.toFixed(1)} m` : "—"}
              </span>
            </div>
            <div className="flex flex-col gap-0.5">
              <span className="flex items-center gap-1 text-[11px] text-slate-400"><Radio className="h-3 w-3" /> Speed</span>
              <span className="tabular font-mono text-sm font-semibold text-slate-100">
                {tel?.speed_mps !== undefined ? `${tel.speed_mps.toFixed(1)} m/s` : "—"}
              </span>
            </div>
            <div className="flex flex-col gap-0.5">
              <span className="flex items-center gap-1 text-[11px] text-slate-400"><Compass className="h-3 w-3" /> Heading</span>
              <span className="tabular font-mono text-sm font-semibold text-slate-100">
                {tel?.heading_deg !== undefined && tel.heading_deg !== null ? `${Math.round(tel.heading_deg)}°` : "—"}
              </span>
            </div>
            <div className="flex flex-col gap-0.5">
              <span className="flex items-center gap-1 text-[11px] text-slate-400"><Wifi className="h-3 w-3" /> Signal</span>
              <span className="tabular font-mono text-sm font-semibold text-slate-100">
                {tel?.signal_pct !== undefined && tel.signal_pct !== null ? `${Math.round(tel.signal_pct)}%` : "—"}
              </span>
            </div>
            <div className="flex flex-col gap-0.5">
              <span className="text-[11px] text-slate-400">Flight state</span>
              <span className="text-xs font-semibold capitalize text-cyan-300">
                {tel?.flight_state || "No sample"}
              </span>
            </div>
          </div>
        </div>

        {/* Main right: Severity-sorted incident queue */}
        <div className="sentinel-card flex flex-col lg:col-span-5">
          <div className="flex items-center justify-between border-b border-navy-700/80 px-4 py-2.5">
            <div className="flex items-center gap-2">
              <AlertOctagon className="h-4 w-4 text-rose-400" aria-hidden="true" />
              <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-200">
                Incident Queue ({incidents.length})
              </h2>
            </div>
            <span className="text-[11px] text-slate-400">{snapshot.policy_version}</span>
          </div>
          <div className="flex-1 space-y-2 overflow-y-auto p-3" style={{ maxHeight: "360px" }}>
            {incidents.length === 0 ? (
              <div className="flex h-40 flex-col items-center justify-center rounded-lg border border-dashed border-navy-700 p-4 text-center text-xs text-slate-400">
                <CheckCircle2 className="mb-1.5 h-5 w-5 text-emerald-400/70" aria-hidden="true" />
                No policy alerts triggered in committed observations.
              </div>
            ) : (
              incidents.map((inc) => (
                <button
                  key={inc.incident_id}
                  type="button"
                  onClick={() => onOpenIncident(inc.incident_id)}
                  className="w-full rounded-lg border border-navy-700 bg-navy-950 p-3 text-left transition hover:border-cyan-400/60 focus-visible:outline focus-visible:outline-2 focus-visible:outline-cyan-400"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className={`rounded border px-1.5 py-0.5 text-[10px] font-bold uppercase ${SEV_STYLE[inc.current_severity] || SEV_STYLE.low}`}>
                        {inc.current_severity}
                      </span>
                      <span className="font-mono text-xs font-semibold text-cyan-300">{inc.rule_id}</span>
                      <span className="text-xs font-medium text-slate-100">{inc.title}</span>
                    </div>
                    <span
                      className={`shrink-0 rounded px-1.5 py-0.5 text-[10px] capitalize ${
                        inc.review_state === "acknowledged"
                          ? "bg-emerald-500/15 text-emerald-300"
                          : "bg-amber-500/20 text-amber-200"
                      }`}
                    >
                      {inc.review_state}
                    </span>
                  </div>
                  <p className="mt-1.5 text-xs text-slate-300">{inc.reason}</p>
                  <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
                    <span>{inc.zone_name || "Device / Link"} · Obs: {inc.observation_state}</span>
                    <span className="tabular">{inc.first_triggered_at_local}</span>
                  </div>
                </button>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Lower panel: Site Map + Activity Log */}
      <div className="grid gap-4 lg:grid-cols-12">
        <div className="lg:col-span-6">
          <SiteMap
            zones={zones}
            activeZoneId={frame?.camera_zone || null}
            incidents={incidents}
            onSelectZone={onSelectZone}
          />
        </div>
        <div className="sentinel-card flex flex-col p-3 lg:col-span-6">
          <div className="mb-2 flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
              Recent Activity Log ({events.length})
            </h3>
            <span className="text-[11px] text-slate-400">Factual events · newest first</span>
          </div>
          <div className="flex-1 overflow-y-auto" style={{ maxHeight: "260px" }}>
            {events.length === 0 ? (
              <p className="p-4 text-center text-xs text-slate-400">No events logged yet.</p>
            ) : (
              <ul className="divide-y divide-navy-800 text-xs">
                {events.slice(0, 18).map((ev) => (
                  <li key={ev.event_id} className="flex items-start justify-between gap-3 py-2">
                    <div>
                      <span className="mr-1.5 rounded bg-navy-800 px-1.5 py-0.5 font-mono text-[10px] uppercase text-cyan-300">
                        {ev.kind}
                      </span>
                      <span className="text-slate-200">{ev.summary}</span>
                    </div>
                    <span className="shrink-0 tabular text-[11px] text-slate-500">{ev.triggered_at_local}</span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
