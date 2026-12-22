import { useId, useState } from "react";
import { List, Map, Maximize2, Minimize2, LockKeyhole } from "lucide-react";
import type { IncidentItem, ZoneInfo } from "../types";
import { Modal } from "./Modal";

interface Props {
  zones: ZoneInfo[];
  activeZoneId: string | null;
  incidents: IncidentItem[];
  onSelectZone: (zoneId: string) => void;
}

// Oblique projection of the catalog's 620 x 305 site. Height is illustrative.
const point = (x: number, y: number, z = 0) => `${222 + 0.96 * x - 0.56 * y},${24 + 0.2 * x + 0.77 * y - z}`;
const plane = (x: number, y: number, z = 0) =>
  `matrix(.96 .2 -.56 .77 ${222 + 0.96 * x - 0.56 * y} ${24 + 0.2 * x + 0.77 * y - z})`;
const repeat = (n: number) => Array.from({ length: n }, (_, i) => i);
const names = [
  "Main gate",
  "Parking",
  "Office",
  "Warehouse",
  "Loading bays",
  "Storage yard",
  "Utilities",
  "Drone dock",
  "Perimeter",
];

function Block({
  x,
  y,
  w,
  d,
  h,
  roof = "#466782",
  siding = "#203b56",
}: {
  x: number;
  y: number;
  w: number;
  d: number;
  h: number;
  roof?: string;
  siding?: string;
}) {
  return (
    <g stroke="#688ba4" strokeWidth=".65" strokeLinejoin="round">
      <rect
        transform={plane(x + 3, y + 2)}
        width={w + 7}
        height={d + 6}
        fill="#030d1d"
        opacity=".55"
        stroke="none"
      />
      <polygon
        fill="#142b44"
        points={[point(x, y), point(x, y, h), point(x, y + d, h), point(x, y + d)].join(" ")}
      />
      <polygon
        fill={siding}
        points={[point(x, y + d), point(x, y + d, h), point(x + w, y + d, h), point(x + w, y + d)].join(" ")}
      />
      <rect transform={plane(x, y, h)} width={w} height={d} fill={roof} stroke="#94b7cf" />
    </g>
  );
}

function Campus() {
  const id = useId();
  return (
    <>
      <defs>
        <pattern id={id} patternUnits="userSpaceOnUse" width="26" height="26">
          <path d="M26 0H0V26" stroke="#335574" fill="none" strokeWidth=".6" />
          <circle r="1.4" fill="#4a7391" />
        </pattern>
        <linearGradient id={id + "asphalt"} x2=".2" y2="1">
          <stop stopColor="#203b52" />
          <stop offset="1" stopColor="#172a40" />
        </linearGradient>
      </defs>
      <g transform={plane(0, 0)}>
        <rect x="-500" y="-500" width="1600" height="1400" fill={`url(#${id})`} opacity=".55" />
        <g stroke="#244058" fill="none" opacity=".5">
          <path d="M-170 176H-28V-18H735M-90 334H650V-210M-65 232V310H-195M650 267H850" strokeWidth="24" />
          <path d="M-170 176H-28V-18H735M-90 334H650V-210" stroke="#51738a" strokeDasharray="10 8" />
        </g>
        <rect x="5" y="6" width="610" height="294" rx="9" fill="#040c1a" stroke="#203b50" strokeWidth="5" />
        <rect
          x="5"
          width="610"
          height="294"
          rx="9"
          fill={`url(#${id}asphalt)`}
          stroke="#4d7391"
          strokeWidth="1.3"
        />
        <path
          d="M-135 208H137V49H459V257M137 188H461M294 51V258M140 49H566Q581 49 581 68V77"
          fill="none"
          stroke="#0f1f32"
          strokeWidth="24"
        />
        <path
          d="M-135 208H137V49H459V257M137 188H461M294 51V258M140 49H566Q581 49 581 68V77"
          fill="none"
          stroke="#66849c"
          strokeDasharray="9 8"
          strokeWidth="1.25"
        />
        <path d="M10 193V9H610V287H10V223" fill="none" stroke="#75abc4" strokeWidth="1.4" />
        <path
          d="M10 193V9H610V287H10V223"
          fill="none"
          stroke="#75abc4"
          strokeDasharray="2 16"
          strokeWidth="5"
        />
        <g stroke="#839db2" strokeWidth="1" opacity=".85">
          {repeat(11).map((i) => (
            <path key={i} d={`M${157 + i * 11} 212v22m0 19v22`} />
          ))}
          <path d="M157 212h110M157 275h110" />
          {repeat(7).map((i) => (
            <path key={i} d={`M${318 + i * 19} 207v50`} />
          ))}
        </g>
        <g fill="none" stroke="#47dbf7">
          <circle cx="72" cy="83" r="42" fill="#0e4054" strokeOpacity=".45" />
          <circle cx="72" cy="83" r="35" strokeDasharray="3 5" opacity=".65" />
          <circle cx="72" cy="83" r="25" strokeWidth="2.5" />
          <path d="M63 70v26M81 70v26M63 83h18" strokeWidth="5" />
        </g>
        <path
          d="M480 95h112v82H480zM480 204h113v66H480z"
          stroke="#e9ac60"
          strokeDasharray="5 4"
          strokeWidth="1.5"
          fill="#b47c44"
          fillOpacity=".1"
        />
        <path d="M20 179h72M20 234h72" stroke="#8da9bb" strokeWidth="4" />
        {repeat(8).map((i) => (
          <path key={i} stroke="#c6d3db" opacity=".65" strokeWidth="3.5" d={`M111 ${191 + i * 4.5}h10`} />
        ))}
      </g>
      {repeat(17).map((i) => {
        const x = 156 + i * 25;
        return (
          <g key={i} transform={`translate(${point(x, 25)})`}>
            <ellipse cy="1" rx="10" ry="4" fill="#071423" opacity=".6" />
            <path d="M-6 -4L0 -18L6 -4L0 -1Z" fill="#255464" stroke="#3a6c7d" strokeWidth=".7" />
            <path d="M0 -18L6 -4L0 -1Z" fill="#163946" />
          </g>
        );
      })}
      <Block x={163} y={85} w={105} d={70} h={29} />
      <g transform={plane(163, 85, 30)} fill="#27415a" stroke="#7494a9">
        <rect x="6" y="5" width="93" height="58" />
        {repeat(4).map((i) => (
          <rect key={i} x={14 + i * 20} y="13" width="15" height="15" rx="1" />
        ))}
      </g>
      {repeat(9).map((i) => (
        <path key={i} d={`M${point(168 + i * 11, 155, 21)}l6 1v6l-6 -1z`} fill="#79c1de" />
      ))}
      <Block x={313} y={81} w={133} d={94} h={41} roof="#537793" />
      <g transform={plane(313, 81, 42)} stroke="#93b0c7" strokeWidth=".95">
        {repeat(21).map((i) => (
          <path key={i} d={`M${6 + i * 6} 1v92`} opacity=".55" />
        ))}
        {repeat(3).map((i) => (
          <rect key={i} x="10" y={11 + i * 26} width="110" height="10" fill="#254a69" />
        ))}
      </g>
      {repeat(6).map((i) => (
        <g key={i} transform={`translate(${point(321 + i * 20, 175)}) skewY(11.75)`}>
          <rect y="-24" width="13" height="24" fill="#0d1c30" stroke="#5e7e99" />
          <path d="M0 -27h13" stroke="#69e0f3" strokeWidth="2" />
          <path d="M2 -21h9M2 -18h9M2 -15h9" stroke="#35526f" />
        </g>
      ))}
      {repeat(3).map((i) =>
        repeat(2).map((j) => (
          <Block
            key={i * 2 + j}
            x={488 + j * 49}
            y={106 + i * 21}
            w={42}
            d={15}
            h={13}
            roof={j === i ? "#ad8356" : "#475d77"}
          />
        )),
      )}
      {repeat(3).map((i) => (
        <Block key={i} x={490 + i * 32} y={215} w={23} d={38} h={18} />
      ))}
      <Block x={34} y={147} w={42} d={26} h={17} />
      <path d={`M${point(52, 181, 7)}L${point(52, 234, 7)}`} stroke="#d7a462" strokeWidth="4" />
      <path
        d={`M${point(52, 181, 7)}L${point(52, 234, 7)}`}
        stroke="#fff4d4"
        strokeWidth="4"
        strokeDasharray="4 5"
      />
    </>
  );
}

export function SiteMap({ zones, activeZoneId, incidents, onSelectZone }: Props) {
  const [list, setList] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [hover, setHover] = useState<string>();
  const selected = zones.find((z) => z.zone_id === hover);
  const panel = (
    <div className="overflow-hidden bg-navy-900">
      <div className="panel-title">
        <h2>
          <Map />
          Site overview
        </h2>
        <div className="flex items-center gap-2">
          <button type="button" className="link" onClick={() => setList(!list)}>
            {list ? <Map size={14} /> : <List size={15} />}
            {list ? "Map" : "Zone list"}
          </button>
          <button
            type="button"
            className="icon-button h-7 w-7"
            aria-label={expanded ? "Close map" : "Expand map"}
            onClick={() => setExpanded(!expanded)}
          >
            {expanded ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
          </button>
        </div>
      </div>
      {list ? (
        <div className="grid gap-2 p-4 sm:grid-cols-2 xl:grid-cols-3">
          {zones.map((z) => (
            <button
              type="button"
              key={z.zone_id}
              onClick={() => onSelectZone(z.zone_id)}
              className="rounded-lg border border-navy-700 p-3 text-left text-xs hover:border-cyan-300"
            >
              <span className="flex items-center gap-2 text-sm font-medium">
                <span className="font-mono text-cyan-300">{z.zone_id}</span>
                {z.name}
                {z.restricted && <LockKeyhole size={13} className="text-amber-300" aria-label="Restricted" />}
              </span>
              <span className="mt-1 block text-slate-400">{z.normal_use}</span>
              {z.zone_id === activeZoneId && <span className="text-cyan-300">Camera view</span>}
            </button>
          ))}
        </div>
      ) : (
        <div className="relative bg-[radial-gradient(ellipse_at_center,#182f46,#0a1524_80%)]">
          <svg
            viewBox="0 0 860 398"
            role="group"
            aria-label="Atlas site schematic. Choose a zone to filter evidence."
            className="site-map block max-h-[54vh] min-h-[190px] w-full"
          >
            <Campus />
            {zones.map((z) => {
              const active = z.zone_id === activeZoneId;
              const alert = incidents.find(
                (i) => i.zone === z.zone_id && (i.observation_state === "active" || i.review_state === "new"),
              );
              const highlight = hover === z.zone_id;
              const color =
                highlight || active ? "#55e6ff" : alert ? "#ff997d" : z.restricted ? "#f3c17e" : "#adc4db";
              const name = names[Number(z.zone_id.slice(1)) - 1] || z.name;
              const width = 52 + name.length * 7.3;
              const [cx, cy] = point(z.x + z.w / 2, z.y + z.h / 2)
                .split(",")
                .map(Number);
              return (
                <g
                  key={z.zone_id}
                  role="button"
                  tabIndex={0}
                  className="group cursor-pointer focus-visible:!outline-none"
                  aria-label={`${z.zone_id} ${z.name}${z.restricted ? ", restricted" : ""}${active ? ", camera" : ""}${alert ? ", " + alert.current_severity + " incident" : ""}`}
                  onMouseEnter={() => setHover(z.zone_id)}
                  onMouseLeave={() => setHover(undefined)}
                  onFocus={() => setHover(z.zone_id)}
                  onBlur={() => setHover(undefined)}
                  onClick={() => onSelectZone(z.zone_id)}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      onSelectZone(z.zone_id);
                    }
                  }}
                >
                  <rect
                    transform={plane(z.x, z.y)}
                    width={z.w}
                    height={z.h}
                    rx="5"
                    fill={color}
                    fillOpacity={active || highlight ? 0.17 : 0}
                    stroke={color}
                    strokeWidth="2"
                    strokeOpacity={active || highlight || alert ? 1 : 0}
                  />
                  <g transform={`translate(${cx} ${cy - 14})`}>
                    <g className="zone-label">
                      <path d="M0 0V17" stroke={color} strokeWidth="1.4" />
                      <circle cy="17" r={active ? 6 : 3.3} fill={color} stroke="#0c1926" strokeWidth="1.5" />
                      <rect
                        x={-width / 2}
                        y="-14"
                        width={width}
                        height="27"
                        rx="6"
                        fill="#091725"
                        fillOpacity=".96"
                        stroke={color}
                        strokeOpacity={active || highlight || alert ? 1 : 0.55}
                      />
                      <text textAnchor="middle" y="4.5" fontSize="12.5" fontWeight="550" fill="#edf6ff">
                        <tspan fill={color} fontFamily="IBM Plex Mono">
                          {z.zone_id}
                        </tspan>{" "}
                        {name}
                      </text>
                    </g>
                    <g className="zone-number">
                      <rect
                        x="-38"
                        y="-23"
                        width="76"
                        height="48"
                        rx="10"
                        stroke={color}
                        strokeWidth="2"
                        fill="#091725"
                      />
                      <text fill={color} fontFamily="IBM Plex Mono" fontSize="31" y="11" textAnchor="middle">
                        {z.zone_id}
                      </text>
                    </g>
                    {alert && (
                      <g transform={`translate(${width / 2},-12)`}>
                        <circle r="9" fill="#ff9277" />
                        <text fill="#161521" textAnchor="middle" fontSize="13" y="5" fontWeight="bold">
                          !
                        </text>
                      </g>
                    )}
                  </g>
                </g>
              );
            })}
          </svg>
          <div className="pointer-events-none absolute left-4 top-3 hidden sm:block">
            <span className="eyebrow">ATLAS-01 · Schematic</span>
          </div>
        </div>
      )}
      <div className="flex min-h-10 flex-wrap items-center justify-between gap-2 border-t border-navy-700 px-4 py-2 text-[11px] text-slate-400">
        <span className="sm:hidden">Schematic · Tap a zone</span>
        <span className="hidden sm:inline">
          {selected ? `${selected.name} · View evidence` : "Select a zone to view evidence"}
        </span>
        <div className="flex gap-4">
          <span className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-full bg-cyan-300" />
            Camera
          </span>
          <span className="flex items-center gap-1.5">
            <span className="h-2 w-2 rounded-sm border border-dashed border-amber-300" />
            Restricted
          </span>
        </div>
      </div>
    </div>
  );
  return expanded ? (
    <Modal label="Expanded site map" onClose={() => setExpanded(false)}>
      <div className="sentinel-card max-h-[92dvh] w-[92vw] max-w-7xl overflow-y-auto">{panel}</div>
    </Modal>
  ) : (
    panel
  );
}
