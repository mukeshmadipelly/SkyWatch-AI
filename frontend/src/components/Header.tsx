import { Activity, Bot, FastForward, Pause, Play, Radio, RotateCcw, ShieldCheck, StepForward } from "lucide-react";
import type { RunListItem, RunSnapshot } from "../types";

interface Props {
  snapshot: RunSnapshot | null;
  runs: RunListItem[];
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
  snapshot,
  runs,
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
  const statusColors: Record<string, string> = {
    ready: "border-slate-500/40 bg-slate-500/15 text-slate-200",
    running: "border-emerald-400/50 bg-emerald-500/15 text-emerald-300",
    paused: "border-amber-400/50 bg-amber-500/15 text-amber-200",
    completed: "border-cyan-400/50 bg-cyan-500/15 text-cyan-200",
    failed: "border-rose-500/50 bg-rose-500/15 text-rose-200",
  };

  return (
    <header className="sticky top-0 z-30 border-b border-navy-700/80 bg-navy-950/95 backdrop-blur">
      <div className="mx-auto flex max-w-[1480px] flex-wrap items-center justify-between gap-3 px-4 py-3">
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-cyan-400/40 bg-cyan-500/10 text-cyan-300">
            <ShieldCheck className="h-5 w-5" aria-hidden="true" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-base font-semibold tracking-tight text-slate-50">SkyeWatch</h1>
              <span className="rounded border border-navy-600 bg-navy-800 px-1.5 py-0.5 text-[11px] font-medium uppercase tracking-wide text-cyan-300">
                {snapshot?.mode === "recorded" ? "Recorded replay" : "Simulation"}
              </span>
              {snapshot && (
                <span
                  className={`rounded border px-1.5 py-0.5 text-[11px] font-medium capitalize ${statusColors[snapshot.status] || statusColors.ready}`}
                >
                  {snapshot.status}
                </span>
              )}
            </div>
            <p className="text-xs text-slate-400">
              Atlas Logistics Hub ({snapshot?.drone_id || "DRONE-01"}) ·{" "}
              <span className="tabular font-mono text-slate-300">
                {snapshot?.committed_at_local || "Ready (no frames committed)"}
              </span>
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <label className="sr-only" htmlFor="run-selector">Active run</label>
          <select
            id="run-selector"
            value={snapshot?.run_id || ""}
            onChange={(e) => onSelectRun(e.target.value)}
            className="rounded-lg border border-navy-600 bg-navy-900 px-2.5 py-1.5 text-xs text-slate-100 focus:border-cyan-400 focus:outline-none"
          >
            {runs.map((r) => (
              <option key={r.run_id} value={r.run_id}>
                {r.template_id} · {r.cursor}/{r.total_batches} ({r.status})
              </option>
            ))}
          </select>

          {snapshot?.status === "running" ? (
            <button type="button" onClick={onPause} disabled={busy} className="sentinel-btn-primary">
              <Pause className="h-3.5 w-3.5" aria-hidden="true" />
              Pause
            </button>
          ) : snapshot?.status === "completed" ? (
            <button type="button" onClick={onReplay} disabled={busy} className="sentinel-btn-primary" title="Create a fresh run of this scenario and start from 0">
              <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
              Replay
            </button>
          ) : (
            <button
              type="button"
              onClick={onPlay}
              disabled={busy || !snapshot}
              className="sentinel-btn-primary"
            >
              <Play className="h-3.5 w-3.5" aria-hidden="true" />
              {snapshot?.cursor ? "Resume" : "Play"}
            </button>
          )}

          <button
            type="button"
            onClick={() => onStep(1)}
            disabled={busy || !snapshot || snapshot.status === "completed" || snapshot.status === "running"}
            className="sentinel-btn"
            title="Advance 1 second"
          >
            <StepForward className="h-3.5 w-3.5" aria-hidden="true" />
            +1s
          </button>

          <button
            type="button"
            onClick={() => onStep(Math.max(1, (snapshot?.total_batches || 1) - (snapshot?.cursor || 0)))}
            disabled={busy || !snapshot || snapshot.status === "completed" || snapshot.status === "running"}
            className="sentinel-btn"
            title="Process remaining scenario"
          >
            <FastForward className="h-3.5 w-3.5" aria-hidden="true" />
            Run all
          </button>

          <div className="flex items-center rounded-lg border border-navy-600 bg-navy-900 p-0.5" role="group" aria-label="Playback speed">
            {([1, 10, 30] as const).map((spd) => (
              <button
                key={spd}
                type="button"
                onClick={() => onSpeed(spd)}
                className={`rounded-md px-2 py-1 text-xs font-medium tabular transition ${
                  snapshot?.speed === spd
                    ? "bg-cyan-500/25 text-cyan-200"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                {spd}x
              </button>
            ))}
          </div>

          <span
            className={`inline-flex items-center gap-1 rounded-lg border px-2 py-1.5 text-xs ${
              sseConnected
                ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                : "border-amber-500/30 bg-amber-500/10 text-amber-300"
            }`}
            title={sseConnected ? "Live SSE update channel connected" : "Reconnecting (polling fallback)"}
          >
            {sseConnected ? <Radio className="h-3 w-3" aria-hidden="true" /> : <Activity className="h-3 w-3" aria-hidden="true" />}
            {sseConnected ? "SSE Live" : "Syncing"}
          </span>

          <button type="button" onClick={onOpenAnalyst} className="sentinel-btn border-cyan-500/50 text-cyan-200">
            <Bot className="h-3.5 w-3.5" aria-hidden="true" />
            Ask analyst
          </button>
        </div>
      </div>
    </header>
  );
}
