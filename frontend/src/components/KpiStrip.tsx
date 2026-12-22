import { AlertTriangle, BatteryCharging, BellRing, Film, GitCommitHorizontal } from "lucide-react";
import type { RunSnapshot } from "../types";

interface Props {
  snapshot: RunSnapshot;
  onJump: (tab: "evidence" | "incidents", filter?: string) => void;
}

export function KpiStrip({ snapshot, onJump }: Props) {
  const tel = snapshot.latest_telemetry;
  const battVal = tel && typeof tel.battery_pct === "number" ? `${tel.battery_pct.toFixed(1)}%` : "Missing";
  const battTone =
    !tel || tel.quality === "missing"
      ? "text-amber-300"
      : (tel.battery_pct ?? 100) < 10
        ? "text-rose-300"
        : (tel.battery_pct ?? 100) < 20
          ? "text-amber-300"
          : "text-emerald-300";

  const cards = [
    {
      label: "Indexed frames",
      value: snapshot.counts.indexed_frames,
      sub: `${snapshot.cursor}/${snapshot.total_batches} ticks`,
      icon: Film,
      tone: "text-cyan-300",
      onClick: () => onJump("evidence", "frames"),
    },
    {
      label: "Unique tracks",
      value: snapshot.counts.unique_tracks,
      sub: `${snapshot.counts.total_entries} gate entries`,
      icon: GitCommitHorizontal,
      tone: "text-slate-100",
      onClick: () => onJump("evidence", "entries"),
    },
    {
      label: "Active incidents",
      value: snapshot.counts.active_incidents,
      sub: `${snapshot.counts.unobserved_incidents} unobserved`,
      icon: AlertTriangle,
      tone: snapshot.counts.active_incidents > 0 ? "text-rose-300" : "text-slate-100",
      onClick: () => onJump("incidents", "active"),
    },
    {
      label: "New reviews",
      value: snapshot.counts.new_reviews,
      sub: "Awaiting operator ack",
      icon: BellRing,
      tone: snapshot.counts.new_reviews > 0 ? "text-amber-300" : "text-slate-100",
      onClick: () => onJump("incidents", "new"),
    },
    {
      label: "Drone battery",
      value: battVal,
      sub: tel ? `${tel.quality} · ${Math.round((tel.age_ms ?? 0) / 1000)}s age` : "No telemetry yet",
      icon: BatteryCharging,
      tone: battTone,
      onClick: () => onJump("evidence", "frames"),
    },
  ];

  return (
    <section aria-label="Key monitoring metrics" className="grid grid-cols-2 gap-3 lg:grid-cols-5">
      {cards.map((c) => {
        const Icon = c.icon;
        return (
          <button
            key={c.label}
            type="button"
            onClick={c.onClick}
            className="sentinel-card group flex flex-col justify-between p-3.5 text-left transition hover:border-cyan-400/50 hover:bg-navy-850 focus-visible:outline focus-visible:outline-2 focus-visible:outline-cyan-400"
          >
            <div className="flex items-center justify-between text-xs font-medium text-slate-400">
              <span>{c.label}</span>
              <Icon className="h-4 w-4 text-slate-500 transition group-hover:text-cyan-300" aria-hidden="true" />
            </div>
            <div className={`mt-2 text-2xl font-semibold tabular ${c.tone}`}>{c.value}</div>
            <div className="mt-0.5 text-[11px] text-slate-400">{c.sub}</div>
          </button>
        );
      })}
    </section>
  );
}
