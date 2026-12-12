/* Everything the app needs when the network is gone: the saved plan and a queue of trip events. */
import type { GeoJSON, OfflinePackage, TripEvent } from "./types";

const PKG = "mita.package";
const QUEUE = "mita.queue";

const read = <T,>(key: string, fallback: T): T => {
  try {
    const raw = localStorage.getItem(key);
    return raw ? (JSON.parse(raw) as T) : fallback;
  } catch {
    return fallback;
  }
};

export const savePackage = (pkg: OfflinePackage) => localStorage.setItem(PKG, JSON.stringify(pkg));
export const loadPackage = (): OfflinePackage | null => read<OfflinePackage | null>(PKG, null);
export const clearPackage = () => localStorage.removeItem(PKG);

export const loadQueue = (): TripEvent[] => read<TripEvent[]>(QUEUE, []);
export const saveQueue = (q: TripEvent[]) => localStorage.setItem(QUEUE, JSON.stringify(q));

let counter = 0;
/** Stable client-side id so a re-sent event is recognised by the server. */
export function newEventId(): string {
  const device = (localStorage.getItem("mita.device") ?? (() => {
    const id = Math.random().toString(36).slice(2, 8);
    localStorage.setItem("mita.device", id);
    return id;
  })());
  counter += 1;
  return `${device}-${Date.now().toString(36)}-${counter}`;
}

export function enqueue(event: Omit<TripEvent, "id" | "recorded_at">): TripEvent {
  const full: TripEvent = { ...event, id: newEventId(), recorded_at: new Date().toISOString() };
  saveQueue([...loadQueue(), full]);
  return full;
}

export const removeFromQueue = (ids: string[]) => saveQueue(loadQueue().filter((e) => !ids.includes(e.id)));

/** Has the plan outlived the data it was built from? Uses the earliest layer limit. */
export function packageExpired(pkg: OfflinePackage, now = new Date()): string | null {
  for (const [layer, d] of Object.entries(pkg.outcome.evidence.data)) {
    if (d.status === "stale") return layer;
  }
  const sst = pkg.outcome.evidence.data.sst;
  if (sst?.time_end) {
    const ageDays = (now.getTime() - new Date(sst.time_end).getTime()) / 86_400_000;
    if (ageDays > 4) return "sst";
  }
  return null;
}

/** Waypoints of the trip (every stop in order, ending at the last fishing zone). Read only from the stored package. */
export function waypointsOf(pkg: OfflinePackage): [number, number][] {
  const ev = pkg.outcome.evidence;
  if (ev.itinerary && ev.itinerary.waypoints.length > 1) return ev.itinerary.waypoints.slice(1);
  const rec = ev.candidates.find((c) => c.id === ev.recommended_id);
  return rec?.route?.waypoints.slice(1) ?? [];
}

/** Which waypoint numbers (0-based, as returned by waypointsOf) are fishing stops, and which stop each one is. */
export function stopsOf(pkg: OfflinePackage): Map<number, { n: number; of: number; id: string }> {
  const it = pkg.outcome.evidence.itinerary;
  const out = new Map<number, { n: number; of: number; id: string }>();
  if (it && it.stops.length > 0) {
    it.stop_waypoint_index.forEach((idx, k) => out.set(idx - 1, { n: k + 1, of: it.stops.length, id: it.stops[k].id }));
  } else {
    const n = waypointsOf(pkg).length;
    if (n > 0) out.set(n - 1, { n: 1, of: 1, id: pkg.outcome.evidence.recommended_id ?? "" });
  }
  return out;
}

const BASEMAP = "mita.basemap";
/** The base map is large and changes only when the data pack is rebuilt: keep one copy per pack with its hash. */
export const loadBasemapCache = (pack: string): { sha: string; geojson: GeoJSON } | null => read<Record<string, { sha: string; geojson: GeoJSON }>>(BASEMAP, {})[pack] ?? null;
export function saveBasemapCache(pack: string, sha: string, geojson: GeoJSON) {
  try {
    localStorage.setItem(BASEMAP, JSON.stringify({ ...read<Record<string, unknown>>(BASEMAP, {}), [pack]: { sha, geojson } }));
  } catch {
    /* storage full: the package still carries its own copy */
  }
}

export interface UpdateReport {
  basemapReused: boolean;
  layers: { name: string; before: string | null; after: string | null; changed: boolean }[];
  zoneBefore: string | null; zoneAfter: string | null;
  stopsBefore: number; stopsAfter: number; stopsRequested: number;
  fuelBefore: number | null; fuelAfter: number | null;
  movedKm: number | null;
  first: boolean;
}

/** What changed between the package that was on the device and the one just built. */
export function compareUpdate(before: OfflinePackage | null, after: OfflinePackage, reused: boolean): UpdateReport {
  const stops = (p: OfflinePackage | null) => p?.outcome.evidence.itinerary?.achieved ?? (p?.outcome.evidence.recommended_id ? 1 : 0);
  const names = Object.keys(after.pack.layers);
  const t = (p: OfflinePackage | null, n: string) => p?.pack.layers[n]?.time_end ?? null;
  const o = before?.outcome.evidence.origin;
  const a = after.outcome.evidence.origin;
  const rad = Math.PI / 180;
  const km = o ? 6371 * 2 * Math.asin(Math.sqrt(Math.sin(((a.lat - o.lat) * rad) / 2) ** 2 + Math.cos(o.lat * rad) * Math.cos(a.lat * rad) * Math.sin(((a.lon - o.lon) * rad) / 2) ** 2)) : null;
  return {
    basemapReused: reused,
    layers: names.map((n) => ({ name: n, before: t(before, n), after: t(after, n), changed: !before || t(before, n) !== t(after, n) })),
    zoneBefore: before?.outcome.evidence.recommended_id ?? null, zoneAfter: after.outcome.evidence.recommended_id ?? null,
    stopsBefore: stops(before), stopsAfter: stops(after), stopsRequested: after.mission.request.stops ?? 1,
    fuelBefore: before?.outcome.evidence.itinerary?.fuel.fuel_required_l ?? null, fuelAfter: after.outcome.evidence.itinerary?.fuel.fuel_required_l ?? null,
    movedKm: km, first: before === null,
  };
}

const DONE = "mita.done";
export const doneIds = (): string[] => read<string[]>(DONE, []);
export const markDone = (id: string) => localStorage.setItem(DONE, JSON.stringify([...new Set([...doneIds(), id])]));
