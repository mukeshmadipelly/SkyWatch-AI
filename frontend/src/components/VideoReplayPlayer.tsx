import { useEffect, useRef, useState } from "react";
import { Eye, EyeOff, Film } from "lucide-react";
import type { Detection } from "../types";

interface Props {
  mediaRef: string;
  offsetMs: number;
  detections: Detection[];
  compact?: boolean;
}

export function VideoReplayPlayer({ mediaRef, offsetMs, detections, compact = false }: Props) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const [showBoxes, setShowBoxes] = useState(true);

  const [aligned, setAligned] = useState(false);
  const [ratio, setRatio] = useState(16/9);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const el = videoRef.current;
    if (!el) return;
    const targetSec = Math.max(0, offsetMs / 1000);
    el.pause();
    setAligned(false);
    if (Math.abs(el.currentTime - targetSec) > 0.04) {
      el.currentTime = targetSec;
    } else if (el.readyState >= 2) setAligned(true);
  }, [offsetMs, mediaRef]);

  const boxes = detections.filter((d) => Array.isArray(d.bbox) && d.bbox.length === 4);

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
        <div className="flex items-center gap-1.5 text-cyan-300">
          <Film className="h-3.5 w-3.5" aria-hidden="true" />
          <span className="font-semibold uppercase tracking-wider">
            Recorded replay · offline samples
          </span>
          <span className="rounded border border-navy-600 bg-navy-800 px-1.5 py-0.5 font-mono text-slate-300">
            t={(offsetMs / 1000).toFixed(1)}s
          </span>
        </div>
        <button
          type="button"
          onClick={() => setShowBoxes((v) => !v)}
          className="inline-flex items-center gap-1 rounded border border-navy-600 bg-navy-850 px-2 py-0.5 text-slate-200 hover:border-cyan-400/60"
        >
          {showBoxes ? <Eye className="h-3 w-3 text-cyan-300" /> : <EyeOff className="h-3 w-3 text-slate-400" />}
          {showBoxes ? "Boxes on" : "Boxes off"}
        </button>
      </div>

      <div className="relative mx-auto overflow-hidden rounded-lg border border-navy-600 bg-black" style={{aspectRatio:ratio,maxWidth:`${ratio*(compact?40:52)}vh`}}>
        <video
          ref={videoRef}
          src={`/api/v1/media/${mediaRef}`}
          onLoadedMetadata={e => { setFailed(false); setRatio(e.currentTarget.videoWidth/e.currentTarget.videoHeight || 16/9); e.currentTarget.currentTime=offsetMs/1000; }}
          onError={()=>setFailed(true)}
          onPlay={()=>setAligned(false)}
          onSeeking={()=>setAligned(false)}
          onSeeked={e=>setAligned(e.currentTarget.paused && Math.abs(e.currentTarget.currentTime - offsetMs/1000)<0.04)}
          onLoadedData={e=>setAligned(e.currentTarget.paused && Math.abs(e.currentTarget.currentTime - offsetMs/1000)<0.04)}
          controls
          preload="metadata"
          playsInline
          className="h-full w-full object-contain"
          aria-label={`Recorded drone video replay for ${mediaRef}`}
        />
        {!failed && aligned && showBoxes && boxes.length > 0 && (
          <svg
            viewBox="0 0 1000 1000"
            preserveAspectRatio="none"
            className="pointer-events-none absolute inset-0 h-full w-full"
            aria-hidden="true"
          >
            {boxes.map((d) => {
              const [l, t, r, b] = d.bbox as number[];
              const x = l * 1000;
              const y = t * 1000;
              const w = Math.max(4, (r - l) * 1000);
              const h = Math.max(4, (b - t) * 1000);
              const color =
                d.object_type === "obstacle"
                  ? "#f59e0b"
                  : d.object_type === "person"
                    ? "#34d399"
                    : "#22d3ee";
              const label = `${d.source_phrase}${d.score !== null && d.score !== undefined ? ` ${Math.round(d.score * 100)}%` : ""}`;
              return (
                <g key={d.detection_id}>
                  <rect x={x} y={y} width={w} height={h} fill="none" stroke={color} strokeWidth="5" rx="6" />
                  <rect x={x} y={Math.max(0, y - 34)} width={Math.min(1000 - x, Math.max(120, label.length * 14))} height="32" fill={color} opacity="0.92" rx="4" />
                  <text x={x + 8} y={Math.max(22, y - 10)} fill="#04101c" fontSize="22" fontWeight="700" fontFamily="sans-serif">
                    {label}
                  </text>
                </g>
              );
            })}
          </svg>
        )}
      </div>
      {failed ? <p className="text-xs text-amber-300">Video unavailable. The indexed description is still available.</p> : !aligned &&
        <button type="button" className="link" onClick={()=>{const el=videoRef.current;if(el){el.pause();el.currentTime=offsetMs/1000;}}}>Return to indexed sample for overlays</button>}
      <p className="text-xs text-slate-400">Simulated telemetry · Boxes apply only to the indexed sample. Video controls preview the clip independently.</p>
    </div>
  );
}
