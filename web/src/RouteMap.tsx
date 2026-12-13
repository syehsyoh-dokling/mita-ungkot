/* The route on the coarse coastline, with what to keep out of drawn in red. */
import { useMemo } from "react";
import { haversineKm } from "./geo";
import { useI18n } from "./i18n";
import { rings } from "./SeaMap";
import type { GeoJSON, Position, TripHazards } from "./types";

interface Props {
  land: GeoJSON | null;
  /** [lat, lon] lines, drawn as the sea route */
  routes: [number, number][][];
  home?: Position | null;
  homeLabel?: string;
  points: (Position & { label: string; next?: boolean; done?: boolean })[];
  vessel?: Position | null;
  hazards?: TripHazards | null;
  /** tapping a numbered point */
  onPoint?: (index: number) => void;
}

const W = 820, H = 620, KM_PER_DEG = 111.2;

export function RouteMap({ land, routes, home, homeLabel, points, vessel, hazards, onPoint }: Props) {
  const { t } = useI18n();
  const all: [number, number][] = [
    ...routes.flat(),
    ...points.map((p): [number, number] => [p.lat, p.lon]),
    ...(home ? [[home.lat, home.lon] as [number, number]] : []),
    ...(vessel ? [[vessel.lat, vessel.lon] as [number, number]] : []),
  ];
  if (!all.length) return null;
  const lats = all.map((p) => p[0]), lons = all.map((p) => p[1]);
  const midLat = (Math.min(...lats) + Math.max(...lats)) / 2, midLon = (Math.min(...lons) + Math.max(...lons)) / 2;
  const k = Math.cos((midLat * Math.PI) / 180);
  // the box around everything, with room at the edges and never closer than about 15 km
  const scale = Math.min(W / Math.max((Math.max(...lons) - Math.min(...lons)) * k * 1.3, 0.14), H / Math.max((Math.max(...lats) - Math.min(...lats)) * 1.3, 0.14));
  const x = (lon: number) => W / 2 + (lon - midLon) * k * scale;
  const y = (lat: number) => H / 2 - (lat - midLat) * scale;
  const line = (pts: [number, number][]) => pts.map(([la, lo]) => `${x(lo).toFixed(1)},${y(la).toFixed(1)}`).join(" ");
  const kmPx = scale / KM_PER_DEG;
  const bar = [1, 2, 5, 10, 20, 50, 100, 200].find((n) => n * kmPx >= 90) ?? 500;
  return <Drawing {...{ land, routes, home, homeLabel, points, vessel, hazards, onPoint, x, y, line, kmPx, bar, key: `${midLat},${midLon},${scale}` }} label={t("mapTitle")} />;
}

type DrawProps = Props & { x: (lon: number) => number; y: (lat: number) => number; line: (p: [number, number][]) => string; kmPx: number; bar: number; label: string };

function Drawing({ land, routes, home, homeLabel, points, vessel, hazards, onPoint, x, y, line, kmPx, bar, label }: DrawProps) {
  const path = useMemo(
    () => rings(land).map((r) => "M" + r.map(([lon, lat]) => `${x(lon).toFixed(1)},${y(lat).toFixed(1)}`).join("L") + "Z").join(""),
    // the projection only changes together with the key that remounts this drawing
    [land], // eslint-disable-line react-hooks/exhaustive-deps
  );
  const half = (hazards?.rough_size_deg ?? 0.5) / 2;
  return (
    <svg className="r-map" viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label}>
      <rect width={W} height={H} fill="#2a7fab" />
      <path d={path} fill="#58ab95" stroke="#bfe6e2" strokeWidth="3" strokeLinejoin="round" />
      {hazards?.rough.map((c) => (
        <rect key={`${c.lat},${c.lon}`} className="r-rough" x={x(c.lon - half)} y={y(c.lat + half)} width={x(c.lon + half) - x(c.lon - half)} height={y(c.lat - half) - y(c.lat + half)}>
          <title>{c.wave_m} m</title>
        </rect>
      ))}
      {routes.map((r, i) => <polyline key={i} className={`r-route ${i ? "later" : ""}`} points={line(r)} />)}
      {hazards?.no_straight_line.map((s, i) => <polyline key={i} className="r-cut" points={line(s)} />)}
      {hazards?.shallow.map(([lat, lon]) => <path key={`${lat},${lon}`} className="r-shallow" d={`M${x(lon) - 6} ${y(lat) - 6}l12 12m0-12l-12 12`} />)}
      {home && (
        <g transform={`translate(${x(home.lon)} ${y(home.lat)})`}>
          <circle r="15" fill="#063a63" stroke="#fff" strokeWidth="3" />
          <path d="M-8 1L0-7l8 8M-5 0v7h10V0" fill="none" stroke="#fff" strokeWidth="2.4" />
          {homeLabel && <text y="38" className="r-text">{homeLabel}</text>}
        </g>
      )}
      {points.map((p, i) => (
        <g key={`${p.lat},${p.lon}`} transform={`translate(${x(p.lon)} ${y(p.lat)})`}
          {...(onPoint ? { role: "button", tabIndex: 0, className: "r-tap", "aria-label": p.label, onClick: () => onPoint(i), onKeyDown: (e: React.KeyboardEvent) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onPoint(i); } } } : {})}>
          <circle r={p.next ? 19 : 15} className={`r-point ${p.next ? "next" : ""} ${p.done ? "done" : ""}`} />
          <text y="7" className="r-number">{p.label}</text>
        </g>
      ))}
      {vessel && (
        <g transform={`translate(${x(vessel.lon)} ${y(vessel.lat)})`}>
          <circle r="18" fill="#fff" opacity=".35" /><circle r="9" fill="#ffd54a" stroke="#063a63" strokeWidth="3" />
        </g>
      )}
      <g transform={`translate(20 ${H - 24})`}>
        <path d={`M0-6v12M0 0h${bar * kmPx}M${bar * kmPx}-6v12`} stroke="#fff" strokeWidth="3" fill="none" />
        <text x={(bar * kmPx) / 2} y="-12" className="r-text">{bar} km</text>
      </g>
    </svg>
  );
}

/** What the red marks mean, listing only those on this map. */
export function Legend({ hazards }: { hazards: TripHazards | null | undefined }) {
  const { t } = useI18n();
  return (
    <ul className="r-legend">
      <li><svg viewBox="0 0 26 12" aria-hidden><path d="M1 6h24" className="r-route" /></svg>{t("legRoute")}</li>
      {!!hazards?.no_straight_line.length && <li><svg viewBox="0 0 26 12" aria-hidden><path d="M1 6h24" className="r-cut" /></svg>{t("legCut")}</li>}
      {!!hazards?.shallow.length && <li><svg viewBox="0 0 26 12" aria-hidden><path d="M9 2l8 8m0-8l-8 8" className="r-shallow" /></svg>{t("legShallow")}</li>}
      {!!hazards?.rough.length && <li><svg viewBox="0 0 26 12" aria-hidden><rect x="5" y="1" width="16" height="10" className="r-rough" /></svg>{t("legRough")}</li>}
      {hazards && !hazards.no_straight_line.length && !hazards.shallow.length && !hazards.rough.length && <li>{t("legNone")}</li>}
    </ul>
  );
}

/** Straight distance along a line, for when no route can be asked. */
export const lineKm = (pts: [number, number][]) => pts.slice(1).reduce((sum, p, i) => sum + haversineKm(pts[i][0], pts[i][1], p[0], p[1]), 0);
