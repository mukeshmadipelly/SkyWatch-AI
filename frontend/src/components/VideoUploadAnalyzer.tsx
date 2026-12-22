import { useState } from "react";
import { Sparkles, UploadCloud } from "lucide-react";
import { analyzeUploadedFrames } from "../api";

interface SampledFrame {
  offset_s: number;
  data_url: string;
}

const MAX_FILE_BYTES = 50 * 1024 * 1024; // 50 MB client-side guard
const SAMPLE_COUNT = 4;

async function sampleVideoFrames(file: File): Promise<SampledFrame[]> {
  const url = URL.createObjectURL(file);
  try {
    const video = document.createElement("video");
    video.src = url;
    video.muted = true;
    video.playsInline = true;
    video.preload = "auto";

    await new Promise<void>((resolve, reject) => {
      video.onloadedmetadata = () => resolve();
      video.onerror = () => reject(new Error("Could not decode video in this browser (use H.264 MP4 or WebM)."));
    });

    const duration = Number.isFinite(video.duration) && video.duration > 0 ? video.duration : 1;
    const count = Math.min(SAMPLE_COUNT, Math.max(1, Math.floor(duration) || 1));
    const maxW = 640;
    const scale = video.videoWidth > maxW ? maxW / video.videoWidth : 1;
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(160, Math.round(video.videoWidth * scale));
    canvas.height = Math.max(90, Math.round(video.videoHeight * scale));
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("Canvas context unavailable.");

    const out: SampledFrame[] = [];
    for (let i = 0; i < count; i++) {
      const target = count === 1 ? Math.min(0.5, duration * 0.5) : (duration * (i + 0.5)) / count;
      await new Promise<void>((resolve, reject) => {
        const onSeeked = () => {
          video.removeEventListener("seeked", onSeeked);
          video.removeEventListener("error", onErr);
          resolve();
        };
        const onErr = () => {
          video.removeEventListener("seeked", onSeeked);
          video.removeEventListener("error", onErr);
          reject(new Error("Failed while seeking video frame."));
        };
        video.addEventListener("seeked", onSeeked);
        video.addEventListener("error", onErr);
        video.currentTime = Math.min(Math.max(0, target), Math.max(0, duration - 0.05));
      });
      ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
      out.push({ offset_s: Number(target.toFixed(1)), data_url: canvas.toDataURL("image/jpeg", 0.72) });
    }
    return out;
  } finally {
    URL.revokeObjectURL(url);
  }
}

export function VideoUploadAnalyzer() {
  const [filename, setFilename] = useState("");
  const [frames, setFrames] = useState<SampledFrame[]>([]);
  const [question, setQuestion] = useState("What objects, people, vehicles, or security risks are visible?");
  const [sampling, setSampling] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<{
    mode: string;
    blocked: boolean;
    analysis: string;
    limitations: string;
  } | null>(null);

  async function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setError(null);
    setResult(null);
    setFrames([]);
    setFilename("");
    if (file.size > MAX_FILE_BYTES) {
      setError("Video exceeds 50 MB limit. Choose a shorter clip.");
      return;
    }
    setSampling(true);
    setFilename(file.name);
    try {
      const sampled = await sampleVideoFrames(file);
      setFrames(sampled);
    } catch (err) {
      setFrames([]);
      setError(err instanceof Error ? err.message : "Failed to sample video frames.");
    } finally {
      setSampling(false);
    }
  }

  async function handleAnalyze() {
    if (!frames.length) return;
    setAnalyzing(true);
    setError(null);
    try {
      const res = await analyzeUploadedFrames({ filename, question, frames });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Analysis request failed.");
    } finally {
      setAnalyzing(false);
    }
  }

  return (
    <section className="sentinel-card space-y-4 p-5">
      <div className="flex flex-wrap items-start justify-between gap-2 border-b border-navy-700 pb-3">
        <div className="flex items-center gap-2">
          <UploadCloud className="h-5 w-5 text-cyan-300" aria-hidden="true" />
          <div>
            <h2 className="text-sm font-semibold text-slate-50">Analyze a video sample</h2>
            <p className="mt-1 text-xs leading-relaxed text-slate-400">
              Selecting a file previews stills locally. Analyze frames sends the samples, filename and question to the server and may share them with the configured AI provider. Use only footage you have permission to share.
            </p>
          </div>
        </div>
        <span className="rounded border border-navy-600 bg-navy-800 px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide text-slate-300">
          Up to 4 stills · 50 MB max
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <label className="sentinel-btn max-w-full cursor-pointer focus-within:ring-2 focus-within:ring-cyan-300">
          <UploadCloud className="h-4 w-4 text-cyan-300" aria-hidden="true" />
          <span className="truncate">{filename ? `Change video (${filename})` : "Choose MP4 / WebM"}</span>
          <input disabled={sampling || analyzing} type="file" accept="video/mp4,video/webm,video/quicktime" onChange={handleFileChange} className="sr-only" />
        </label>
        {sampling && <span className="text-xs text-cyan-300">Sampling keyframes in browser…</span>}
      </div>

      {frames.length > 0 && (
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
            {frames.map((f, i) => (
              <div key={i} className="overflow-hidden rounded-lg border border-navy-700 bg-navy-950">
                <img src={f.data_url} alt={`Sampled frame ${i + 1} at ${f.offset_s}s`} className="aspect-video w-full object-cover" />
                <div className="px-2 py-1 font-mono text-[10px] text-cyan-300">Frame {i + 1} · t={f.offset_s}s</div>
              </div>
            ))}
          </div>

          <div className="flex flex-col gap-2 sm:flex-row">
            <input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              maxLength={300}
              aria-label="Question about video samples" placeholder="Ask about the sampled frames…"
              className="flex-1 rounded-lg border border-navy-600 bg-navy-950 px-3 py-2 text-xs text-slate-100 placeholder:text-slate-500 focus:border-cyan-400 focus:outline-none"
            />
            <button type="button" onClick={handleAnalyze} disabled={analyzing} className="sentinel-btn-primary">
              <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
              {analyzing ? "Analyzing…" : "Analyze frames"}
            </button>
          </div>
        </div>
      )}

      {error && (
        <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">{error}</div>
      )}

      {result && (
        <div className="space-y-2 rounded-lg border border-navy-600 bg-navy-950 p-4 text-xs">
          <div className="flex items-center gap-2">
            <span
              className={`rounded border px-1.5 py-0.5 font-mono text-[10px] uppercase ${
                result.blocked
                  ? "border-rose-500/50 bg-rose-500/15 text-rose-300"
                  : result.mode === "ai"
                    ? "border-emerald-500/40 bg-emerald-500/15 text-emerald-300"
                    : "border-amber-500/40 bg-amber-500/15 text-amber-200"
              }`}
            >
              {result.blocked ? "blocked" : result.mode}
            </span>
            <span className="font-medium text-slate-300">{filename}</span>
          </div>
          <p className="whitespace-pre-line text-sm leading-relaxed text-slate-100">{result.analysis}</p>
          <p className="text-[11px] text-slate-500">{result.limitations}</p>
        </div>
      )}
    </section>
  );
}
