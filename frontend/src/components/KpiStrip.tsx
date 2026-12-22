import { ArrowUpRight, Battery, BellRing, Box, ScanLine, ShieldAlert } from "lucide-react";
import type { RunSnapshot } from "../types";

export type Metric = "frames" | "tracks" | "active" | "new";

export function KpiStrip({ snapshot, onJump }: { snapshot: RunSnapshot; onJump: (metric: Metric) => void }) {
  const { counts, latest_telemetry: tel } = snapshot;
  const battery = tel?.battery_pct;
  const cards = [
    {
      id: "frames",
      name: "Indexed frames",
      value: counts.indexed_frames,
      icon: ScanLine,
      tone: "text-cyan-300 bg-cyan-400/10",
    },
    {
      id: "tracks",
      name: "Unique tracks",
      value: counts.unique_tracks,
      icon: Box,
      tone: "text-violet-300 bg-violet-400/10",
    },
    {
      id: "active",
      name: "Active incidents",
      value: counts.active_incidents,
      icon: ShieldAlert,
      tone: "text-rose-300 bg-rose-400/10",
    },
    {
      id: "new",
      name: "New reviews",
      value: counts.new_reviews,
      icon: BellRing,
      tone: "text-amber-300 bg-amber-400/10",
    },
  ] as const;
  return (
    <section
      aria-label="Monitoring metrics"
      className="sentinel-card grid grid-cols-2 overflow-hidden sm:grid-cols-4 lg:grid-cols-5"
    >
      {cards.map(({ id, name, value, icon: Icon, tone }) => (
        <button
          key={id}
          type="button"
          onClick={() => onJump(id)}
          className="group relative flex items-center gap-2 border-navy-700 p-3 text-left hover:bg-navy-850 focus-visible:!outline-offset-[-3px] max-sm:first:border-b max-sm:[&:nth-child(2)]:border-b odd:border-r sm:border-r sm:py-4 xl:gap-4 xl:px-5"
        >
          <span className={`grid h-8 w-8 shrink-0 place-items-center rounded-[10px] xl:h-10 xl:w-10 ${tone}`}>
            <Icon size={19} />
          </span>
          <span className="flex flex-col gap-0.5">
            <span className="text-[11px] font-medium text-slate-400 sm:text-xs xl:text-[13px]">{name}</span>
            <span className="text-[22px] font-semibold leading-tight tracking-tight text-white sm:text-2xl">
              {value.toLocaleString()}
            </span>
          </span>
          <ArrowUpRight
            size={15}
            className="absolute right-3 top-3 hidden text-slate-500 group-hover:text-cyan-300 xl:block"
          />
        </button>
      ))}
      <div className="hidden items-center gap-3 p-3 lg:flex xl:gap-4 xl:px-5">
        <span
          className={`grid h-10 w-10 place-items-center rounded-[10px] ${battery != null && battery < 20 ? "bg-amber-400/10 text-amber-300" : "bg-emerald-400/10 text-emerald-300"}`}
        >
          <Battery size={21} />
        </span>
        <div>
          <div className="text-[13px] font-medium text-slate-400">Drone battery</div>
          <div className="flex flex-wrap items-baseline gap-2">
            <span className="text-2xl font-semibold leading-tight tracking-tight text-white">
              {battery == null ? "—" : `${+battery.toFixed(1)}%`}
            </span>
            <span className={`text-[11px] ${tel?.quality === "stale" ? "text-amber-300" : "text-slate-400"}`}>
              {tel ? `${tel.quality} · ${Math.round((tel.age_ms ?? 0) / 1000)}s` : "No sample"}
            </span>
          </div>
        </div>
      </div>
    </section>
  );
}
