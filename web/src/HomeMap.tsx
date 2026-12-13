import { useMemo } from "react";
import { rings } from "./SeaMap";
import type { GeoJSON, Position } from "./types";

export interface Pin extends Position {
  label: string;
  n?: number;
  /** false: the habitat fits but the zone cannot be visited */
  ok: boolean;
  main?: boolean;
  title?: string;
}

/** A place to keep clear of: waves, wind or current dangerous for this boat. */
export interface Risk extends Position { title: string }

interface Props {
  land: GeoJSON | null;
  center: Position;
  centerLabel: string;
  centerIsPort: boolean;
  radiusKm: number;
  radiusText: string;
  pins: Pin[];
  /** [lat, lon] points of the sea route, start first */
  route?: [number, number][];
  /** risk points, drawn as red warnings under the fish pins */
  risks?: Risk[];
  riskText?: string;
}

const W = 820, H = 520, CX = W / 2, CY = 268, R = 226, KM_PER_DEG = 111.2, FONT = 28;

type Box = [number, number, number, number];
const overlaps = (a: Box, b: Box) => a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3];
const textWidth = (s: string) => s.length * FONT * 0.56;

/** The pack's coastline around one point, with the search radius and the fishing points found inside it. */
export function HomeMap({ land, center, centerLabel, centerIsPort, radiusKm, radiusText, pins, route, risks = [], riskText }: Props) {
  const k = Math.cos((center.lat * Math.PI) / 180);
  const scale = R / radiusKm;
  const x = (lon: number) => CX + (lon - center.lon) * k * KM_PER_DEG * scale;
  const y = (lat: number) => CY - (lat - center.lat) * KM_PER_DEG * scale;

  const path = useMemo(
    () => rings(land).map((r) => "M" + r.map(([lon, lat]) => `${x(lon).toFixed(1)},${y(lat).toFixed(1)}`).join("L") + "Z").join(""),
    [land, center.lat, center.lon, radiusKm],
  );

  // names go below a pin, or above or beside it when that place is taken; a crowded pin goes without
  const labelWidth = textWidth(centerLabel) + 34;
  const taken: Box[] = [
    [CX - 34, CY - 80, CX + 34, CY + 8],
    [CX - labelWidth / 2, CY + 14, CX + labelWidth / 2, CY + 62],
    ...pins.map((p): Box => [x(p.lon) - 22, y(p.lat) - 54, x(p.lon) + 22, y(p.lat) + 2]),
  ];
  const labels = pins.map((p) => {
    if (!p.ok) return null;
    const px = x(p.lon), py = y(p.lat), w = textWidth(p.label);
    const side = 28 + w / 2;
    const spots: [number, number][] = [[px, py + 30], [px, py - 64], [px + side, py - 20], [px - side, py - 20], [px + side, py + 22], [px - side, py + 22], [px + side, py - 62], [px - side, py - 62], [px, py + 66], [px, py - 100]];
    for (const [sx, sy] of spots) {
      const box: Box = [sx - w / 2, sy - FONT + 4, sx + w / 2, sy + 6];
      if (box[0] < 4 || box[2] > W - 4 || box[1] < 4 || box[3] > H - 4 || taken.some((t) => overlaps(box, t))) continue;
      taken.push(box);
      return { x: sx, y: sy };
    }
    return null;
  });

  const badge = textWidth(radiusText) + 78;
  return (
    <svg className="h-map" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${centerLabel}, ${radiusText}`}>
      <rect width={W} height={H} fill="#2a7fab" />
      <path d="M60 90q18-10 36 0t36 0M110 250q18-10 36 0t36 0M40 390q18-10 36 0t36 0M660 150q18-10 36 0t36 0M180 470q18-10 36 0t36 0" fill="none" stroke="#7fc0da" strokeWidth="3" opacity=".35" />
      <path d={path} fill="#58ab95" stroke="#bfe6e2" strokeWidth="5" strokeLinejoin="round" />
      <circle cx={CX} cy={CY} r={R} fill="rgba(255,255,255,.06)" stroke="#fff" strokeWidth="3" strokeDasharray="10 10" opacity=".9" />

      {route && <polyline className="h-route" points={route.map(([lat, lon]) => `${x(lon).toFixed(1)},${y(lat).toFixed(1)}`).join(" ")} />}

      {risks.map((r) => (
        <g key={`r${r.lat},${r.lon}`} className="h-risk" transform={`translate(${x(r.lon)} ${y(r.lat)})`}>
          <title>{r.title}</title>
          <circle r="30" fill="rgba(214,48,39,.28)" />
          <path d="M0-17L16 12H-16z" fill="#d63027" stroke="#fff" strokeWidth="3" strokeLinejoin="round" />
          <path d="M0-6v8M0 6v1" stroke="#fff" strokeWidth="3.5" strokeLinecap="round" />
        </g>
      ))}

      {pins.map((p, i) => {
        const at = labels[i];
        return (
          <g key={`${p.lat},${p.lon}`}>
            <title>{p.title ?? p.label}</title>
            <g transform={`translate(${x(p.lon)} ${y(p.lat)}) scale(${p.main ? 1.18 : p.ok ? 1 : 0.7})`}>
              <path d="M0 0C-7-12-22-20-22-33a22 22 0 1144 0C22-20 7-12 0 0z" fill={p.ok ? "#0b8a80" : "#8fa3b3"} stroke="#fff" strokeWidth="3" />
              {p.ok && !at
                ? <text y="-23" className="h-pin-number">{p.n}</text> // no room for its name: the number stays on the pin
                : <path d="M-12-33c5-9 14-9 19-2l6-5v14l-6-5c-5 7-14 7-19-2z" fill="#fff" />}
            </g>
            {at && <text x={at.x} y={at.y} className="h-pin-text">{p.label}</text>}
          </g>
        );
      })}

      <g transform={`translate(${CX} ${CY})`}>
        <circle r="7" fill="#063a63" stroke="#fff" strokeWidth="3" />
        <path d="M0-10C-8-22-30-32-30-50a30 30 0 1160 0C30-32 8-22 0-10z" fill="#063a63" stroke="#fff" strokeWidth="3" />
        {centerIsPort
          ? <path d="M-16-55L0-66l16 11zM-13-52h5v13h-5zM-3-52h6v13h-6zM8-52h5v13H8zM-17-37h34v4h-34z" fill="#fff" />
          : <><circle cy="-52" r="10" fill="none" stroke="#fff" strokeWidth="4" /><path d="M0-70v8M0-42v8M-18-52h8M10-52h8" stroke="#fff" strokeWidth="4" /></>}
        <rect x={-labelWidth / 2} y="16" width={labelWidth} height="44" rx="14" fill="#063a63" stroke="#fff" strokeWidth="2.5" />
        <text y="47" className="h-pin-text">{centerLabel}</text>
      </g>

      {risks.length > 0 && riskText && (
        <g transform={`translate(18 ${H - 70})`}>
          <rect width={textWidth(riskText) + 70} height="52" rx="18" fill="#fff" />
          <path d="M32 12L48 40H16z" fill="#d63027" stroke="#fff" strokeWidth="2" strokeLinejoin="round" />
          <text x="58" y="36" className="h-badge-text">{riskText}</text>
        </g>
      )}

      <g transform={`translate(${W - badge - 18} 18)`}>
        <rect width={badge} height="52" rx="18" fill="#fff" />
        <circle cx="32" cy="26" r="14" fill="none" stroke="#2a7fab" strokeWidth="3" strokeDasharray="5 4" />
        <text x="58" y="36" className="h-badge-text">{radiusText}</text>
      </g>
    </svg>
  );
}
