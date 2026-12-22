import { useState } from "react";
import {
  AlertTriangle,
  Bell,
  CalendarCheck,
  ChevronDown,
  Database,
  FastForward,
  FileText,
  FlaskConical,
  LayoutDashboard,
  Menu,
  Pause,
  Play,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  StepForward,
  X,
} from "lucide-react";
import type { RunListItem, RunSnapshot, ScenarioTemplate } from "../types";

const views = [
  ["monitor", "Monitor", LayoutDashboard],
  ["incidents", "Incidents", AlertTriangle],
  ["evidence", "Evidence", Database],
  ["visits", "Visits & policies", CalendarCheck],
  ["reports", "Reports", FileText],
  ["lab", "Scenario lab", FlaskConical],
  ["analyst", "AI analyst", Sparkles],
] as const;
export type TabId = (typeof views)[number][0];

interface Props {
  snapshot: RunSnapshot;
  runs: RunListItem[];
  templates: ScenarioTemplate[];
  tab: TabId;
  onNavigate: (tab: TabId) => void;
  unread: number;
  outboxOpen: boolean;
  onOutbox: () => void;
  sseConnected: boolean;
  busy: boolean;
  onSelectRun: (runId: string) => void;
  onPlay: () => void;
  onPause: () => void;
  onReplay: () => void;
  onStep: (n: number) => void;
  onSpeed: (s: 1 | 10 | 30) => void;
  onOpenAnalyst: () => void;
}

export function Header({
  snapshot: run,
  runs,
  templates,
  tab,
  onNavigate,
  unread,
  outboxOpen,
  onOutbox,
  sseConnected,
  busy,
  onSelectRun,
  onPlay,
  onPause,
  onReplay,
  onStep,
  onSpeed,
  onOpenAnalyst,
}: Props) {
  const [menu, setMenu] = useState(false);
  const running = run.status === "running";
  const done = run.status === "completed";
  const failed = run.status === "failed";
  const PlayIcon = running ? Pause : done ? RotateCcw : Play;
  const template = (id: string) => templates.find((t) => t.template_id === id);
  const recorded = template(run.template_id)?.mode === "recorded" || run.mode === "recorded";
  const title = tab === "monitor" ? "Atlas Logistics Hub" : views.find((v) => v[0] === tab)?.[1];

  return (
    <header>
      <div className="border-b border-navy-700 bg-[#0d1521]">
        <div className="shell flex flex-wrap items-center gap-x-3 xl:gap-x-7">
          <button
            type="button"
            onClick={() => onNavigate("monitor")}
            className="flex h-16 items-center gap-2 text-[19px] font-bold tracking-[-.045em] text-white"
          >
            <ShieldCheck className="h-8 w-8 text-cyan-300" />
            SkyeWatch
          </button>
          <nav
            aria-label="Console views"
            className={`order-last w-full grid-cols-2 gap-1 pb-3 lg:order-none lg:flex lg:h-16 lg:w-auto lg:pb-0 ${menu ? "grid" : "hidden"}`}
          >
            {views.map(([id, label, Icon]) => (
              <button
                key={id}
                type="button"
                aria-current={tab === id ? "page" : undefined}
                onClick={() => {
                  onNavigate(id);
                  setMenu(false);
                }}
                className={`flex items-center gap-2 border-b-2 px-3 py-2 text-[13px] font-medium lg:px-2 xl:px-3 ${tab === id ? "border-cyan-300 bg-cyan-400/5 text-cyan-300" : "border-transparent text-slate-400 hover:bg-navy-850 hover:text-white"}`}
              >
                <Icon size={16} className="lg:hidden xl:block" />
                {label}
                {id === "incidents" && run.counts.new_reviews > 0 && (
                  <span className="rounded bg-amber-400/15 px-1.5 text-[11px] text-amber-200">
                    {run.counts.new_reviews}
                  </span>
                )}
              </button>
            ))}
          </nav>
          <div className="ml-auto flex items-center gap-1 sm:gap-3">
            <span
              className={`hidden items-center gap-2 text-xs sm:flex lg:hidden min-[1370px]:flex ${sseConnected ? "text-slate-300" : "text-amber-300"}`}
            >
              <span
                className={`h-2 w-2 rounded-full ${sseConnected ? "bg-emerald-400 shadow-[0_0_9px_#34d39965]" : "bg-amber-300"}`}
              />
              {sseConnected ? "Connected" : "Reconnecting"}
            </span>
            <button
              type="button"
              onClick={onOutbox}
              aria-expanded={outboxOpen}
              aria-label={`Alerts outbox, ${unread} unread`}
              title="Simulated alert outbox"
              className="icon-button"
            >
              <Bell size={19} />
              {unread > 0 && (
                <span className="absolute -right-1 top-0 rounded-full bg-rose-500 px-1 text-[10px] font-bold text-white">
                  {unread}
                </span>
              )}
            </button>
            <button
              type="button"
              onClick={onOpenAnalyst}
              className="sentinel-btn border-cyan-400/25 bg-cyan-400/[.07] text-cyan-200"
              aria-label="Ask analyst"
            >
              <Sparkles size={16} />
              <span className="hidden sm:inline">Ask analyst</span>
            </button>
            <button
              type="button"
              className="icon-button lg:hidden"
              aria-label="Toggle navigation"
              aria-expanded={menu}
              onClick={() => setMenu(!menu)}
            >
              {menu ? <X size={20} /> : <Menu size={20} />}
            </button>
          </div>
        </div>
      </div>
      <div className="shell flex flex-wrap items-center justify-between gap-4 py-5 md:py-6">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-[22px] font-semibold tracking-[-.04em] text-white md:text-[26px]">{title}</h1>
            <span className="rounded-md border border-cyan-400/20 bg-cyan-400/[.07] px-2 py-1 text-[11px] font-medium text-cyan-200">
              {recorded ? "Recorded replay" : "Simulation"}
            </span>
          </div>
          <p className="mt-1 flex flex-wrap items-center gap-x-2 text-xs text-slate-400">
            <span className="font-mono">{tab === "monitor" ? run.site_id : "Atlas Logistics Hub"}</span> ·{" "}
            <span className="font-mono">{run.drone_id}</span> ·{" "}
            {run.committed_at_local || run.local_date + " IST"}
            {!sseConnected && <span className="text-amber-300">Reconnecting</span>}
          </p>
        </div>
        <div className="flex w-full flex-wrap items-center gap-2 xl:w-auto">
          <label className="relative w-full sm:w-60">
            <select
              aria-label="Active run"
              value={run.run_id}
              disabled={busy}
              onChange={(e) => onSelectRun(e.target.value)}
              className="field cursor-pointer appearance-none truncate bg-navy-900 pr-9"
            >
              {runs.map((r) => (
                <option key={r.run_id} value={r.run_id}>
                  {template(r.template_id)?.name || r.template_id}
                  {runs.length > 1 ? ` · ${r.status} · ${r.run_id.slice(-5)}` : ""}
                </option>
              ))}
            </select>
            <ChevronDown className="pointer-events-none absolute right-3 top-3 text-slate-400" size={16} />
          </label>
          <div className="segments order-last sm:order-none" role="group" aria-label="Playback speed">
            {([1, 10, 30] as const).map((s) => (
              <button
                type="button"
                key={s}
                aria-pressed={run.speed === s}
                disabled={busy || done || failed}
                onClick={() => onSpeed(s)}
              >
                {s}×
              </button>
            ))}
          </div>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              className="sentinel-btn h-10 px-2.5"
              title="Advance one sample"
              aria-label="Advance one sample"
              disabled={busy || running || done || failed}
              onClick={() => onStep(1)}
            >
              <StepForward size={16} />
            </button>
            <button
              type="button"
              className="sentinel-btn h-10"
              disabled={busy || running || done || failed}
              onClick={() => onStep(run.total_batches - run.cursor)}
            >
              <FastForward size={15} />
              Run all
            </button>
            <button
              type="button"
              className="sentinel-btn-primary h-10 min-w-[98px]"
              disabled={busy || failed}
              onClick={running ? onPause : done ? onReplay : onPlay}
            >
              <PlayIcon size={15} fill={done ? "none" : "currentColor"} />
              {busy ? "Working…" : running ? "Pause" : done ? "Replay" : run.cursor ? "Resume" : "Play"}
            </button>
          </div>
        </div>
      </div>
    </header>
  );
}
