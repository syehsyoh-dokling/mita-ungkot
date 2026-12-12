/* Everything the app needs when the network is gone: the saved plan and a queue of trip events. */
import type { OfflinePackage, TripEvent } from "./types";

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

/** Waypoints of the recommended route, ending at the fishing zone. Read only from the stored package. */
export function waypointsOf(pkg: OfflinePackage): [number, number][] {
  const ev = pkg.outcome.evidence;
  const rec = ev.candidates.find((c) => c.id === ev.recommended_id);
  return rec?.route?.waypoints.slice(1) ?? [];
}

const DONE = "mita.done";
export const doneIds = (): string[] => read<string[]>(DONE, []);
export const markDone = (id: string) => localStorage.setItem(DONE, JSON.stringify([...new Set([...doneIds(), id])]));
