import { useState } from "react";
import { Check, ChevronRight, Film, FlaskConical, PlayCircle } from "lucide-react";
import type { ScenarioTemplate } from "../types";
import { VideoUploadAnalyzer } from "./VideoUploadAnalyzer";

interface Props {
  templates: ScenarioTemplate[];
  busy: boolean;
  onLaunch: (templateId: string, params: Record<string, unknown>, autoPlay: boolean) => void;
}

export function ScenarioLabView({ templates, busy, onLaunch }: Props) {
  const [selectedId, setSelectedId] = useState(templates[0]?.template_id || "gate_wait");
  const selected = templates.find((t) => t.template_id === selectedId) || templates[0];

  const [values, setValues] = useState<Record<string, Record<string, unknown>>>(() => {
    const init: Record<string, Record<string, unknown>> = {};
    for (const t of templates) {
      init[t.template_id] = {};
      for (const p of t.parameters) {
        init[t.template_id][p.name] = p.default;
      }
    }
    return init;
  });

  if (!selected) return null;
  const curParams = values[selected.template_id] || {};

  function setParam(name: string, val: unknown) {
    setValues((prev) => ({
      ...prev,
      [selected.template_id]: { ...(prev[selected.template_id] || {}), [name]: val },
    }));
  }

  return (
    <div className="space-y-5">
      <div className="grid items-start gap-5 lg:grid-cols-12">
        <label className="text-sm text-slate-300 lg:hidden">
          Scenario
          <select className="field mt-2" value={selectedId} onChange={(e) => setSelectedId(e.target.value)}>
            {templates.map((t) => (
              <option key={t.template_id} value={t.template_id}>
                {t.name}
              </option>
            ))}
          </select>
        </label>
        <div className="sentinel-card hidden divide-y divide-navy-700 overflow-hidden lg:col-span-5 lg:block">
          <div className="panel-title">
            <h2>
              <FlaskConical />
              Scenarios
            </h2>
            <span className="eyebrow">{templates.length} available</span>
          </div>
          {templates.map((t) => (
            <button
              key={t.template_id}
              type="button"
              onClick={() => setSelectedId(t.template_id)}
              aria-pressed={t.template_id === selectedId}
              className={`flex w-full items-center gap-3 border-l-2 px-4 py-3 text-left transition focus-visible:!outline-offset-[-3px] ${
                t.template_id === selectedId
                  ? "border-l-cyan-300 bg-cyan-400/[.07] text-cyan-200"
                  : "border-l-transparent text-slate-300 hover:bg-navy-850"
              }`}
            >
              {t.mode === "recorded" ? <Film size={17} /> : <FlaskConical size={17} />}
              <span className="flex-1 text-[13px] font-medium">{t.name}</span>
              {t.template_id === selectedId ? (
                <Check size={16} />
              ) : (
                <ChevronRight className="text-slate-500" size={15} />
              )}
            </button>
          ))}
        </div>

        <div className="min-w-0 space-y-5 lg:col-span-7">
          <form
            className="sentinel-card p-5"
            onSubmit={(e) => {
              e.preventDefault();
              onLaunch(
                selected.template_id,
                curParams,
                (e.nativeEvent as SubmitEvent).submitter?.getAttribute("value") === "play",
              );
            }}
          >
            <div className="space-y-4">
              <div className="flex items-start gap-3 border-b border-navy-700 pb-4">
                <FlaskConical className="h-5 w-5 text-cyan-300" aria-hidden="true" />
                <div>
                  <p className="eyebrow mb-1">
                    {selected.mode === "recorded" ? "Recorded replay" : "Simulation"}
                  </p>
                  <h2 className="mb-2 text-lg font-semibold text-slate-50">{selected.name}</h2>
                  <p className="text-xs text-slate-400">{selected.summary}</p>
                </div>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                {selected.parameters.map((p) => {
                  const v = curParams[p.name] ?? p.default;
                  return (
                    <label key={p.name} className="block space-y-1.5 text-xs">
                      <span className="font-medium text-slate-300">{p.label}</span>
                      {p.type === "int" && (
                        <input
                          required
                          type="number"
                          min={p.min}
                          max={p.max}
                          value={Number(v)}
                          onChange={(e) => setParam(p.name, Number(e.target.value))}
                          className="w-full rounded-lg border border-navy-600 bg-navy-950 px-3 py-2 text-sm text-slate-100 focus:border-cyan-400 focus:outline-none"
                        />
                      )}
                      {p.type === "date" && (
                        <input
                          required
                          type="date"
                          value={String(v)}
                          onChange={(e) => setParam(p.name, e.target.value)}
                          className="w-full rounded-lg border border-navy-600 bg-navy-950 px-3 py-2 text-sm text-slate-100 focus:border-cyan-400 focus:outline-none"
                        />
                      )}
                      {p.type === "select" && (
                        <select
                          value={String(v)}
                          onChange={(e) => setParam(p.name, e.target.value)}
                          className="w-full rounded-lg border border-navy-600 bg-navy-950 px-3 py-2 text-sm text-slate-100 focus:border-cyan-400 focus:outline-none"
                        >
                          {(p.options || []).map((opt) => (
                            <option key={opt} value={opt}>
                              {opt}
                            </option>
                          ))}
                        </select>
                      )}
                      {p.type === "bool" && (
                        <div className="flex items-center gap-2 pt-1">
                          <input
                            type="checkbox"
                            checked={Boolean(v)}
                            onChange={(e) => setParam(p.name, e.target.checked)}
                            className="h-4 w-4 rounded border-navy-600 bg-navy-950 text-cyan-400 focus:ring-cyan-400"
                          />
                          <span className="text-slate-300">{Boolean(v) ? "Enabled" : "Disabled"}</span>
                        </div>
                      )}
                    </label>
                  );
                })}
              </div>
            </div>

            <div className="mt-6 flex flex-wrap gap-2 border-t border-navy-700 pt-4">
              <button type="submit" value="ready" disabled={busy} className="sentinel-btn">
                Create ready run
              </button>
              <button type="submit" value="play" disabled={busy} className="sentinel-btn-primary">
                <PlayCircle className="h-4 w-4" aria-hidden="true" />
                Launch & play
              </button>
            </div>
            <p className="mt-3 text-xs text-slate-400">
              Each launch starts a separate run. Switch runs in the header to compare results.
            </p>
          </form>
          <VideoUploadAnalyzer />
        </div>
      </div>
    </div>
  );
}
