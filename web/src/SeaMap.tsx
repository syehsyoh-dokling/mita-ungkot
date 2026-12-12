import { useMemo } from "react";
import { makeProjector } from "./geo";
import { useI18n } from "./i18n";
import type { Candidate, GeoJSON, Position } from "./types";

interface Props {
  bbox: number[];
  land: GeoJSON | null;
  origin?: Position | null;
  candidates?: Candidate[];
  recommendedId?: string | null;
  vessel?: Position | null;
  next?: [number, number] | null;
}

type Ring = number[][];

export function rings(geo: GeoJSON | null): Ring[] {
  const out: Ring[] = [];
  for (const f of geo?.features ?? []) {
    const { type, coordinates } = f.geometry as { type: string; coordinates: Ring[] | Ring[][] };
    if (type === "Polygon") out.push(...(coordinates as Ring[]));
    else if (type === "MultiPolygon") for (const poly of coordinates as Ring[][]) out.push(...poly);
  }
  return out;
}

/** Offline-friendly sea map: land polygons from the pack, zones, route and the boat. No tiles needed. */
export function SeaMap({ bbox, land, origin, candidates = [], recommendedId, vessel, next }: Props) {
  const proj = useMemo(() => makeProjector(bbox as [number, number, number, number], 700), [bbox]);
  const landPath = useMemo(
    () => rings(land).map((r) => "M" + r.map(([lon, lat]) => `${proj.x(lon).toFixed(1)},${proj.y(lat).toFixed(1)}`).join("L") + "Z").join(""),
    [land, proj],
  );
  const { t } = useI18n();
  const best = candidates.find((c) => c.id === recommendedId);
  const line = (pts: [number, number][]) => pts.map(([la, lo]) => `${proj.x(lo).toFixed(1)},${proj.y(la).toFixed(1)}`).join(" ");

  return (
    <svg className="map" viewBox={`0 0 ${proj.width} ${proj.height.toFixed(0)}`} role="img" aria-label={t("mapTitle")}>
      <rect width={proj.width} height={proj.height} className="sea" />
      <path d={landPath} className="land" />
      {candidates.map((c) => (
        <circle key={c.id} cx={proj.x(c.lon)} cy={proj.y(c.lat)} r={c.id === recommendedId ? 9 : 5} className={c.feasible ? "zone ok" : "zone bad"} />
      ))}
      {best?.route && <polyline points={line(best.route.waypoints)} className="route" />}
      {next && <circle cx={proj.x(next[1])} cy={proj.y(next[0])} r={8} className="next" />}
      {origin && <circle cx={proj.x(origin.lon)} cy={proj.y(origin.lat)} r={6} className="origin" />}
      {vessel && <circle cx={proj.x(vessel.lon)} cy={proj.y(vessel.lat)} r={7} className="vessel" />}
    </svg>
  );
}
