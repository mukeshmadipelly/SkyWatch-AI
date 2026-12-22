import type { IncidentItem, ZoneInfo } from "../types";

interface Props {
  zones: ZoneInfo[];
  activeZoneId: string | null;
  incidents: IncidentItem[];
  onSelectZone: (zoneId: string) => void;
}

export function SiteMap({ zones, activeZoneId, incidents, onSelectZone }: Props) {
  const activeIncZones = new Map<string, string>();
  for (const inc of incidents) {
    if (!inc.zone) continue;
    if (inc.observation_state === "active" || inc.review_state === "new") {
      const prev = activeIncZones.get(inc.zone);
      if (inc.current_severity === "critical" || prev !== "critical") {
        activeIncZones.set(inc.zone, inc.current_severity);
      }
    }
  }

  return (
    <div className="sentinel-card p-3">
      <div className="mb-2 flex items-center justify-between">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
          Schematic Site Map — ATLAS-01
        </h3>
        <span className="text-[11px] text-slate-400">Not to scale · Click zone to filter</span>
      </div>
      <svg
        viewBox="0 0 620 305"
        role="img"
        aria-label="Schematic site map of Atlas Logistics Hub zones Z01 through Z09"
        className="w-full rounded-lg border border-navy-700/80 bg-navy-950"
      >
        {/* Property boundary */}
        <rect x="10" y="12" width="600" height="284" rx="10" fill="#070f1d" stroke="#1b3050" strokeDasharray="5 4" />
        {zones.map((z) => {
          const isCam = activeZoneId === z.zone_id;
          const incSev = activeIncZones.get(z.zone_id);
          let fill = z.restricted ? "#1b1429" : "#0e1a2e";
          let stroke = z.restricted ? "#6b21a8" : "#243b5e";
          if (incSev === "critical") {
            fill = "#3b111b";
            stroke = "#f43f5e";
          } else if (incSev === "high") {
            fill = "#361f12";
            stroke = "#f59e0b";
          } else if (isCam) {
            fill = "#0c2b3a";
            stroke = "#22d3ee";
          }
          return (
            <g
              key={z.zone_id}
              onClick={() => onSelectZone(z.zone_id)}
              className="cursor-pointer transition"
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") {
                  e.preventDefault();
                  onSelectZone(z.zone_id);
                }
              }}
              aria-label={`${z.zone_id} ${z.name}${z.restricted ? " (restricted)" : ""}`}
            >
              <rect
                x={z.x}
                y={z.y}
                width={z.w}
                height={z.h}
                rx="6"
                fill={fill}
                stroke={stroke}
                strokeWidth={isCam || incSev ? 2 : 1.2}
              />
              <text x={z.x + 8} y={z.y + 18} fill="#22d3ee" fontSize="11" fontWeight="700" fontFamily="monospace">
                {z.zone_id}
              </text>
              {z.restricted && (
                <text x={z.x + z.w - 8} y={z.y + 18} fill="#c084fc" fontSize="9" fontWeight="600" textAnchor="end">
                  RESTRICTED
                </text>
              )}
              <text x={z.x + 8} y={z.y + 34} fill="#e2e8f0" fontSize="11" fontWeight="500">
                {z.name.length > 22 ? z.name.slice(0, 21) + "…" : z.name}
              </text>
              {isCam && (
                <text x={z.x + 8} y={z.y + z.h - 10} fill="#67e8f9" fontSize="9.5" fontWeight="600">
                  ● CAMERA VIEW
                </text>
              )}
              {incSev && (
                <text x={z.x + z.w - 8} y={z.y + z.h - 10} fill={incSev === "critical" ? "#fda4af" : "#fcd34d"} fontSize="9.5" fontWeight="700" textAnchor="end">
                  ! {incSev.toUpperCase()}
                </text>
              )}
            </g>
          );
        })}
      </svg>
    </div>
  );
}
