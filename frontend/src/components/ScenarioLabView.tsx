import { useState } from "react";
import { FlaskConical, PlayCircle } from "lucide-react";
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
      <div className="grid gap-4 lg:grid-cols-12">
      <div className="space-y-2.5 lg:col-span-5">
        {templates.map((t) => (
          <button
            key={t.template_id}
            type="button"
            onClick={() => setSelectedId(t.template_id)}
            className={`sentinel-card w-full p-4 text-left transition ${
              t.template_id === selectedId
                ? "border-cyan-400/70 bg-navy-850"
                : "hover:border-navy-600 hover:bg-navy-900"
            }`}
          >
            <div className="flex items-center justify-between">
              <span className="text-sm font-semibold text-slate-100">{t.name}</span>
              <span className="font-mono text-[10px] text-cyan-300">{t.template_id}</span>
            </div>
            <p className="mt-1 text-xs leading-relaxed text-slate-400">{t.summary}</p>
          </button>
        ))}
      </div>

      <div className="sentinel-card flex flex-col justify-between p-5 lg:col-span-7">
        <div className="space-y-4">
          <div className="flex items-center gap-2 border-b border-navy-700 pb-3">
            <FlaskConical className="h-5 w-5 text-cyan-300" aria-hidden="true" />
            <div>
              <h2 className="text-sm font-semibold text-slate-50">{selected.name}</h2>
              <p className="text-xs text-slate-400">
                Launches a fresh, isolated run — earlier runs remain untouched for comparison.
              </p>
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
                        <option key={opt} value={opt}>{opt}</option>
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
          <button
            type="button"
            disabled={busy}
            onClick={() => onLaunch(selected.template_id, curParams, false)}
            className="sentinel-btn"
          >
            Create ready run
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => onLaunch(selected.template_id, curParams, true)}
            className="sentinel-btn-primary"
          >
            <PlayCircle className="h-4 w-4" aria-hidden="true" />
            Launch & play immediately
          </button>
        </div>
      </div>
      </div>

      <VideoUploadAnalyzer />
    </div>
  );
}
