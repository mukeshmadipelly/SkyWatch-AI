import { useState } from "react";
import { Bot, Send, Sparkles, X } from "lucide-react";
import { askQuestion, requestSummary } from "../api";
import { Modal } from "./Modal";
import type { AnalystAnswer } from "../types";

interface Props {
  runId: string;
  analystMode?: string;
  analystModel?: string;
  isDrawer?: boolean;
  summary: AnalystAnswer | null;
  messages: AnalystAnswer[];
  priorId?: string;
  onSummaryChange: (s: AnalystAnswer | null) => void;
  onMessagesChange: (updater: (prev: AnalystAnswer[]) => AnalystAnswer[]) => void;
  onPriorIdChange: (id: string | undefined) => void;
  onClose?: () => void;
  onOpenIncident: (incidentId: string) => void;
  onOpenFrame: (frameId: string) => void;
}

const SUGGESTIONS = [
  "What objects were in the video?",
  "How many blue truck entries happened?",
  "Any suspicious alerts?",
  "Battery level and coverage gaps?",
  "Check contractor permissions",
];

export function AnalystPanel({
  runId,
  analystMode = "template",
  analystModel,
  isDrawer = false,
  summary,
  messages,
  priorId,
  onSummaryChange,
  onMessagesChange,
  onPriorIdChange,
  onClose,
  onOpenIncident,
  onOpenFrame,
}: Props) {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSummary() {
    setLoading(true);
    setError(null);
    try {
      const res = await requestSummary(runId);
      onSummaryChange(res);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Summary failed");
    } finally {
      setLoading(false);
    }
  }

  async function handleAsk(text: string) {
    const q = text.trim();
    if (!q) return;
    setLoading(true);
    setError(null);
    try {
      const res = await askQuestion(runId, q, priorId);
      onMessagesChange((prev) => [...prev, res]);
      onPriorIdChange(res.answer_id);
      setQuestion("");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Question failed");
    } finally {
      setLoading(false);
    }
  }

  const content = (
    <div className="flex h-full flex-col gap-4">
      <div className="flex items-center justify-between border-b border-navy-700 pb-3">
        <div className="flex items-center gap-2">
          <Bot className="h-5 w-5 text-cyan-300" aria-hidden="true" />
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-sm font-semibold text-slate-100">Grounded Security Analyst</h2>
              <span
                className={`rounded border px-1.5 py-0.5 font-mono text-[10px] uppercase ${
                  analystMode === "ai"
                    ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                    : "border-navy-600 bg-navy-800 text-slate-300"
                }`}
              >
                {analystMode === "ai" ? `AI · ${analystModel || "live"}` : "Template mode"}
              </span>
            </div>
            <p className="text-[11px] text-slate-400">Read-only · Answers use evidence from the selected run</p>
          </div>
        </div>
        {isDrawer && onClose && (
          <button type="button" onClick={onClose} className="sentinel-btn px-2 py-1" aria-label="Close analyst panel">
            <X className="h-4 w-4" />
          </button>
        )}
      </div>

      <div className="flex items-center justify-between gap-2 rounded-lg border border-navy-700/80 bg-navy-900/70 px-3 py-2">
        {summary ? (
          <div className="min-w-0 flex-1 space-y-1 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="font-semibold uppercase tracking-wider text-slate-400 text-[10px]">
                Summary · {summary.mode}{summary.is_partial ? " (partial)" : ""}
              </span>
              <button type="button" onClick={handleSummary} disabled={loading} className="text-[11px] font-medium text-cyan-300 hover:underline">
                Refresh
              </button>
            </div>
            <p className="text-slate-100 leading-snug">{summary.summary}</p>
            <div className="flex flex-wrap gap-2">
              {summary.citations.map(c=><button className="link" key={c.id} onClick={()=>c.type==="incident" ? onOpenIncident(c.id) : onOpenFrame(c.id)}>{c.label}</button>)}
            </div>
            {summary.as_of && <p className="text-slate-400">Through {new Date(summary.as_of).toLocaleString("en-IN",{timeZone:"Asia/Kolkata"})} IST</p>}
          </div>
        ) : (
          <>
            <span className="text-xs text-slate-400">One-sentence run summary</span>
            <button type="button" onClick={handleSummary} disabled={loading} className="sentinel-btn-primary px-2.5 py-1 text-xs">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              Summarize
            </button>
          </>
        )}
      </div>

      {messages.length === 0 && (
        <div className="flex flex-wrap gap-1.5">
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => handleAsk(s)}
              disabled={loading}
              className="rounded-full border border-navy-600 bg-navy-900 px-2.5 py-1 text-[11px] text-slate-300 transition hover:border-cyan-400/60 hover:text-cyan-200"
            >
              {s}
            </button>
          ))}
        </div>
      )}

      <div className="flex-1 space-y-3 overflow-y-auto pr-1">
        {messages.length === 0 && (
          <div className="rounded-lg border border-dashed border-navy-700 p-4 text-center text-xs text-slate-400">
            Choose a question above or ask about a specific object, visit or incident.
          </div>
        )}
        {messages.map((m) => (
          <div key={m.answer_id} className="space-y-2 rounded-lg border border-navy-700 bg-navy-900 p-3 text-xs">
            <div className="font-medium text-cyan-200">Q: {m.question}</div>
            <p className="whitespace-pre-line text-sm leading-relaxed text-slate-100">{m.answer}</p>
            {m.frames && m.frames.length > 0 && (
              <div className="grid grid-cols-3 gap-2 pt-1">
                {m.frames.map((fr) => (
                  <button
                    key={fr.frame_id}
                    type="button"
                    onClick={() => onOpenFrame(fr.frame_id)}
                    className="group overflow-hidden rounded-lg border border-navy-600 bg-navy-950 text-left transition hover:border-cyan-400/70"
                    title={`Open frame ${fr.frame_id}`}
                  >
                    <img
                      src={fr.image_url}
                      alt={`Retrieved frame ${fr.frame_id}`}
                      className="aspect-video w-full object-cover"
                    />
                    <div className="truncate px-1.5 py-1 font-mono text-[10px] text-cyan-300 group-hover:text-cyan-200">
                      {fr.frame_id}
                    </div>
                  </button>
                ))}
              </div>
            )}
            <div className="flex flex-wrap items-center gap-1.5 pt-1">
              <span
                className={`rounded border px-1.5 py-0.5 font-mono text-[10px] uppercase ${
                  m.blocked
                    ? "border-rose-500/50 bg-rose-500/15 text-rose-300"
                    : "border-navy-600 bg-navy-800 text-slate-300"
                }`}
              >
                {m.blocked ? "blocked" : m.mode}
              </span>
              {m.citations.map((c) => (
                <button
                  key={`${c.type}-${c.id}`}
                  type="button"
                  onClick={() => (c.type === "incident" ? onOpenIncident(c.id) : onOpenFrame(c.id))}
                  className="rounded border border-cyan-500/40 bg-cyan-500/10 px-2 py-0.5 text-[11px] text-cyan-200 hover:bg-cyan-500/20"
                >
                  Open {c.label}
                </button>
              ))}
            </div>
            <p className="text-[10px] text-slate-500">{m.coverage_note} · {m.limitations}</p>
          </div>
        ))}
        {error && (
          <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-2.5 text-xs text-rose-200">{error}</div>
        )}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          handleAsk(question);
        }}
        className="flex gap-2 border-t border-navy-700 pt-3"
      >
        <input
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about frames, entries, alerts, or visits…"
          aria-label="Question about this run" maxLength={500}
          className="flex-1 rounded-lg border border-navy-600 bg-navy-900 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-cyan-400 focus:outline-none"
        />
        <button type="submit" disabled={loading || !question.trim()} className="sentinel-btn-primary">
          <Send className="h-4 w-4" aria-hidden="true" />
          Ask
        </button>
      </form>
    </div>
  );

  if (isDrawer && onClose) {
    return (
      <Modal label="Ask analyst" onClose={onClose} drawer>
        <div className="h-full w-full overflow-y-auto border-l border-navy-600 bg-navy-950 p-4 shadow-2xl">
          {content}
        </div>
      </Modal>
    );
  }

  return <div className="sentinel-card mx-auto h-[max(560px,68dvh)] max-w-4xl p-4 sm:p-6">{content}</div>;
}
