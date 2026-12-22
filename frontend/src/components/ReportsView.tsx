import { useEffect, useState } from "react";
import { Download, FileText, Truck } from "lucide-react";
import { fetchReport } from "../api";
import type { RunReport } from "../types";

interface Props {
  runId: string;
  revision: number;
  onOpenIncident: (incidentId: string) => void;
  onOpenFrame: (frameId: string) => void;
}

export function ReportsView({ runId, revision, onOpenIncident, onOpenFrame }: Props) {
  const [report, setReport] = useState<RunReport | null>(null);
  const [selectedDate, setSelectedDate] = useState<string>("");
  const [loading, setLoading] = useState(false);

  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let current = true;
    setLoading(true);
    fetchReport(runId, selectedDate || undefined)
      .then(data => { if (current) { setReport(data); setFailed(false); } })
      .catch(() => { if (current) { setReport(null); setFailed(true); } })
      .finally(() => { if (current) setLoading(false); });
    return () => { current = false; };
  }, [runId, revision, selectedDate]);

  function downloadMarkdown() {
    if (!report) return;
    const lines: string[] = [
      `# SkyeWatch Security Report (${report.scope.toUpperCase()})`,
      `- Days covered: ${report.total_days}`,
      `- Indexed frames: ${report.total_frames}`,
      `- Gate entries: ${report.total_entries}`,
      `- Incidents raised: ${report.total_incidents}`,
      `- Feed gaps: ${report.total_gaps}`,
      "",
    ];
    for (const d of report.days) {
      lines.push(`## ${d.date} (${d.frame_count} frames, ${d.entry_count} entries, ${d.incident_count} incidents)`);
      if (d.vehicles_seen.length) {
        lines.push(`### Vehicles Identified`);
        d.vehicles_seen.forEach((v) => lines.push(`- ${v.description} (frame ${v.frame_id})`));
      }
      lines.push(`### Unusual / Security Incidents`);
      if (!d.unusual_incidents.length) {
        lines.push(`- None (routine day)`);
      } else {
        d.unusual_incidents.forEach((u) =>
          lines.push(`- **${u.rule_id} (${u.severity.toUpperCase()})** — ${u.reason} [${u.zone_name}, ${u.at_local}] (frames: ${u.frame_ids.join(", ") || "telemetry/gap"})`)
        );
      }
      lines.push("");
    }
    const blob = new Blob([lines.join("\n")], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `skyewatch-report-${selectedDate || "week"}.md`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="space-y-4">
      <div className="sentinel-card flex flex-wrap items-center justify-between gap-3 p-4">
        <div className="flex items-center gap-2">
          <FileText className="h-5 w-5 text-cyan-300" aria-hidden="true" />
          <div>
            <h2 className="text-sm font-semibold text-slate-100">Daily & Weekly Security Report</h2>
            <p className="text-xs text-slate-400">
              Grounded summary of usual vs. unusual activity, vehicle attributes/cargo, and cited frames.
            </p>
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <input
            type="date"
            value={selectedDate}
            onChange={(e) => { setReport(null); setSelectedDate(e.target.value); }}
            aria-label="Filter report by date"
            className="rounded-lg border border-navy-600 bg-navy-950 px-2.5 py-1.5 text-xs text-slate-100 focus:border-cyan-400 focus:outline-none"
          />
          {selectedDate && (
            <button type="button" onClick={() => { setReport(null); setSelectedDate(""); }} className="sentinel-btn text-xs">
              All days
            </button>
          )}
          <button type="button" onClick={downloadMarkdown} disabled={!report} className="sentinel-btn-primary text-xs">
            <Download className="h-3.5 w-3.5" aria-hidden="true" />
            Export .md
          </button>
        </div>
      </div>

      {failed && <p role="alert" className="text-sm text-amber-300">Report unavailable. Please retry when connected.</p>}
      {loading && !report && <p className="p-6 text-center text-sm text-slate-400">Generating report…</p>}

      {report && (
        <>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
            <div className="sentinel-card p-3">
              <div className="text-[11px] text-slate-400">Days covered</div>
              <div className="mt-1 text-xl font-semibold text-cyan-300 tabular">{report.total_days}</div>
            </div>
            <div className="sentinel-card p-3">
              <div className="text-[11px] text-slate-400">Indexed frames</div>
              <div className="mt-1 text-xl font-semibold text-slate-100 tabular">{report.total_frames}</div>
            </div>
            <div className="sentinel-card p-3">
              <div className="text-[11px] text-slate-400">Gate entries</div>
              <div className="mt-1 text-xl font-semibold text-slate-100 tabular">{report.total_entries}</div>
            </div>
            <div className="sentinel-card p-3">
              <div className="text-[11px] text-slate-400">Incidents raised</div>
              <div className="mt-1 text-xl font-semibold text-amber-300 tabular">{report.total_incidents}</div>
            </div>
            <div className="sentinel-card p-3">
              <div className="text-[11px] text-slate-400">Feed gaps</div>
              <div className="mt-1 text-xl font-semibold text-slate-200 tabular">{report.total_gaps}</div>
            </div>
          </div>

          <div className="space-y-3">
            {report.days.length === 0 ? (
              <div className="sentinel-card p-6 text-center text-xs text-slate-400">
                No observations recorded for this filter yet. Run the simulation first.
              </div>
            ) : (
              report.days.map((d) => (
                <section key={d.date} className="sentinel-card space-y-3 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-navy-700 pb-2">
                    <h3 className="font-mono text-sm font-semibold text-cyan-200">{d.date}</h3>
                    <div className="flex flex-wrap gap-3 text-[11px] text-slate-400 tabular">
                      <span>{d.frame_count} frames</span>
                      <span>{d.entry_count} entries</span>
                      <span className={d.incident_count > 0 ? "text-amber-300" : "text-emerald-300"}>
                        {d.incident_count} incident(s)
                      </span>
                      {d.gap_count > 0 && <span className="text-rose-300">{d.gap_count} gap(s)</span>}
                    </div>
                  </div>

                  {d.vehicles_seen.length > 0 && (
                    <div className="space-y-1">
                      <div className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                        <Truck className="h-3.5 w-3.5" aria-hidden="true" />
                        Vehicles & Visible Cargo
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {d.vehicles_seen.map((v, i) => (
                          <button
                            key={`${v.frame_id}-${i}`}
                            type="button"
                            onClick={() => onOpenFrame(v.frame_id)}
                            className="rounded border border-navy-600 bg-navy-950 px-2 py-1 text-[11px] text-slate-200 hover:border-cyan-400/60"
                          >
                            {v.description} <span className="font-mono text-cyan-300">({v.frame_id})</span>
                          </button>
                        ))}
                      </div>
                    </div>
                  )}

                  {d.unusual_incidents.length === 0 ? (
                    <p className="text-xs text-emerald-300/90">Routine day — no unusual or security incidents triggered.</p>
                  ) : (
                    <ul className="space-y-2">
                      {d.unusual_incidents.map((u) => (
                        <li
                          key={u.incident_id}
                          className="rounded-lg border border-navy-700 bg-navy-950 p-3 text-xs"
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <button
                              type="button"
                              onClick={() => onOpenIncident(u.incident_id)}
                              className="flex items-center gap-1.5 font-semibold text-slate-100 hover:text-cyan-300"
                            >
                              <span className="rounded bg-rose-500/20 px-1.5 py-0.5 font-mono text-[10px] uppercase text-rose-200">
                                {u.severity}
                              </span>
                              <span className="font-mono text-cyan-300">{u.rule_id}</span>
                              <span>{u.title}</span>
                            </button>
                            <span className="tabular text-[11px] text-slate-400">{u.at_local}</span>
                          </div>
                          <p className="mt-1 text-slate-300">{u.reason}</p>
                          <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[11px] text-slate-400">
                            <span>Zone: {u.zone_name}</span>
                            {u.frame_ids.map((fid) => (
                              <button
                                key={fid}
                                type="button"
                                onClick={() => onOpenFrame(fid)}
                                className="rounded border border-cyan-500/30 bg-cyan-500/10 px-1.5 py-0.5 font-mono text-[10px] text-cyan-200 hover:bg-cyan-500/20"
                              >
                                Frame {fid}
                              </button>
                            ))}
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </section>
              ))
            )}
          </div>
        </>
      )}
    </div>
  );
}
