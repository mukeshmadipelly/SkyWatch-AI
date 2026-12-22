import { CheckCircle2, Clock, FileWarning, ShieldAlert, X } from "lucide-react";
import { Modal } from "./Modal";
import type { IncidentBundle } from "../types";

interface Props {
  bundle: IncidentBundle | null;
  loading: boolean;
  acking: boolean;
  error: string | null;
  onClose: () => void;
  onAcknowledge: (incidentId: string, changeId: string) => void;
  onOpenFrame: (frameId: string) => void;
}

export function IncidentDrawer({
  bundle,
  loading,
  acking,
  error,
  onClose,
  onAcknowledge,
  onOpenFrame,
}: Props) {
  if (!bundle && !loading && !error) return null;

  const inc = bundle?.incident;

  return (
    <Modal label="Incident evidence" onClose={onClose} drawer>
      <div className="flex h-full w-full max-w-xl flex-col border-l border-navy-600 bg-navy-950 shadow-2xl">
        <div className="flex items-center justify-between border-b border-navy-700 px-5 py-4">
          <div className="flex items-center gap-2">
            <ShieldAlert className="h-5 w-5 text-cyan-300" aria-hidden="true" />
            <div>
              <h2 className="text-sm font-semibold text-slate-50">
                {inc ? `${inc.rule_id} · ${inc.title}` : error ? "Evidence unavailable" : "Loading evidence…"}
              </h2>
              {inc && (
                <p className="font-mono text-[11px] text-slate-400">
                  {inc.incident_id} · {inc.policy_version}
                </p>
              )}
            </div>
          </div>
          <button type="button" onClick={onClose} className="sentinel-btn px-2 py-1.5" aria-label="Close evidence drawer">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto px-5 py-4">
          {loading && <p className="text-sm text-slate-400">Loading committed evidence bundle…</p>}
          {error && (
            <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
              {error}
            </div>
          )}

          {inc && bundle && (
            <>
              <div className="flex flex-wrap gap-2 text-xs">
                <span className="rounded border border-rose-500/40 bg-rose-500/15 px-2 py-0.5 font-medium uppercase text-rose-200">
                  {inc.current_severity}
                </span>
                <span className="rounded border border-navy-600 bg-navy-800 px-2 py-0.5 text-slate-200">
                  Observation: <strong className="capitalize">{inc.observation_state}</strong>
                </span>
                <span className="rounded border border-navy-600 bg-navy-800 px-2 py-0.5 text-slate-200">
                  Review: <strong className="capitalize">{inc.review_state}</strong>
                </span>
                {inc.zone && (
                  <span className="rounded border border-cyan-500/30 bg-cyan-500/10 px-2 py-0.5 text-cyan-200">
                    {inc.zone} {inc.zone_name ? `(${inc.zone_name})` : ""}
                  </span>
                )}
              </div>

              <div className="sentinel-card space-y-2 p-4">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">Why this triggered</h3>
                <p className="text-sm text-slate-100">{inc.reason}</p>
                <p className="text-xs text-slate-400">Rule condition: {inc.rule_condition}</p>
                {inc.threshold_value !== null && (
                  <div className="mt-2 grid grid-cols-2 gap-2 rounded-lg border border-navy-700 bg-navy-950 p-2.5 text-xs">
                    <div>
                      <span className="text-slate-400">Measured</span>
                      <div className="font-mono text-sm font-semibold text-cyan-300 tabular">
                        {inc.measured_value ?? "—"} {inc.unit || ""}
                      </div>
                    </div>
                    <div>
                      <span className="text-slate-400">Threshold</span>
                      <div className="font-mono text-sm font-semibold text-slate-200 tabular">
                        {inc.threshold_value} {inc.unit || ""}
                      </div>
                    </div>
                  </div>
                )}
              </div>

              <div className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 p-3.5">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-cyan-300">Recommended action</h3>
                <p className="mt-1 text-sm text-slate-100">{inc.recommendation}</p>
              </div>

              <div>
                <h3 className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  <FileWarning className="h-3.5 w-3.5" aria-hidden="true" />
                  Supporting Evidence ({bundle.evidence.length})
                </h3>
                <ul className="space-y-2">
                  {bundle.evidence.map((ev, idx) => (
                    <li key={`${ev.target_id}-${idx}`} className="rounded-lg border border-navy-700 bg-navy-900 p-3 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="rounded bg-navy-800 px-1.5 py-0.5 font-mono text-[10px] uppercase text-cyan-300">
                            {ev.role}
                          </span>
                          <span className="font-mono font-semibold text-slate-200">
                            {ev.target_type}: {ev.target_id}
                          </span>
                        </div>
                        <span className="tabular text-[11px] text-slate-400">{ev.at_local}</span>
                      </div>
                      {ev.target_type === "frame" && (
                        <div className="mt-1.5 space-y-1">
                          <p className="text-slate-300">{String(ev.detail.description || "")}</p>
                          <div className="flex items-center justify-between text-[11px] text-slate-400">
                            <span>
                              Telemetry: {String(ev.detail.telemetry_id || "none")} ({String(ev.detail.telemetry_quality || "missing")})
                            </span>
                            <button
                              type="button"
                              onClick={() => onOpenFrame(ev.target_id)}
                              className="font-medium text-cyan-300 hover:underline"
                            >
                              Inspect frame →
                            </button>
                          </div>
                        </div>
                      )}
                      {ev.target_type === "event" && (
                        <div className="mt-2 space-y-2">
                          <p>{String(ev.detail.summary || "")}</p>
                          <div className="flex flex-wrap gap-2">
                            {Array.isArray(ev.detail.frame_ids) && ev.detail.frame_ids.map(id=>
                              <button key={id} className="link" onClick={()=>onOpenFrame(id)}>Inspect {id}</button>
                            )}
                          </div>
                        </div>
                      )}
                      {ev.target_type === "telemetry" && (
                        <p className="mt-1 text-slate-300 tabular">
                          Battery {String(ev.detail.battery_pct ?? "—")}% · Alt {String(ev.detail.altitude_m ?? "—")} m ·
                          Speed {String(ev.detail.speed_mps ?? "—")} m/s · State: {String(ev.detail.flight_state ?? "—")}
                        </p>
                      )}
                      {ev.target_type === "gap" && (
                        <p className="mt-1 text-amber-200">
                          {String(ev.detail.feed)} feed gap ({String(ev.detail.cause)}): {String(ev.detail.start_at_local)} →{" "}
                          {String(ev.detail.end_at_local || "open")}
                        </p>
                      )}
                    </li>
                  ))}
                </ul>
              </div>

              <div>
                <h3 className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
                  <Clock className="h-3.5 w-3.5" aria-hidden="true" />
                  Audit Timeline
                </h3>
                <ol className="space-y-1.5 text-xs">
                  {bundle.changes.map((c) => (
                    <li key={c.change_id} className="flex items-start justify-between gap-2 rounded border border-navy-800 bg-navy-900/60 px-3 py-2">
                      <div>
                        <span className="font-medium capitalize text-slate-100">{c.change_kind}</span>
                        <span className="ml-1.5 text-slate-400">— {c.reason}</span>
                      </div>
                      <span className="shrink-0 tabular text-[11px] text-slate-500">{c.at_local}</span>
                    </li>
                  ))}
                </ol>
              </div>
            </>
          )}
        </div>

        {inc && (
          <div className="flex items-center justify-between border-t border-navy-700 bg-navy-900 px-5 py-3">
            <span className="text-xs text-slate-400">
              Acknowledging updates review state only — never closes active observations.
            </span>
            {inc.review_state === "acknowledged" ? (
              <span className="inline-flex items-center gap-1.5 text-xs font-medium text-emerald-300">
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                Acknowledged
              </span>
            ) : (
              <button
                type="button"
                disabled={acking}
                onClick={() => onAcknowledge(inc.incident_id, inc.latest_alert_change_id)}
                className="sentinel-btn-primary"
              >
                {acking ? "Saving…" : "Acknowledge alert"}
              </button>
            )}
          </div>
        )}
      </div>
    </Modal>
  );
}
