/* The trip the fisher is putting together: the search settings, and the current plan kept on this device. */
import { useSyncExternalStore } from "react";
import type { Day } from "./departure";
import type { AdviceBody, TripPlan } from "./types";

export type Choice = { kind: "port"; id: string } | { kind: "custom"; lat: number; lon: number };

/** Search settings, kept while the app is open. */
export const trip = {
  choice: null as Choice | null,
  species: [] as string[],
  day: "today" as Day,
  date: "",
  time: "auto",
  hours: 4,
  radius: 100,
  stops: 1,
};

export const MAX_POINTS = 5;
export interface PlanPoint { lat: number; lon: number; species: string[]; state?: "done" | "skipped" }
export interface CurrentPlan {
  pack: string;
  /** in visiting order once `ordered` */
  points: PlanPoint[];
  /** false: let the server find the shortest order */
  ordered: boolean;
  /** the fisher moved a place: new places go last instead of everything being reordered */
  byHand: boolean;
  from: Choice | null;
  day: Day;
  date: string;
  time: string;
  /** the fisher pressed Start for the first place: every figure is for that one goal */
  going?: boolean;
  /** the last computed route, so it can be read at sea without signal */
  result: { request: AdviceBody; data: TripPlan; at: number } | null;
}

const KEY = "mitaungkot.plan";
export const emptyPlan = (): CurrentPlan => ({ pack: "", points: [], ordered: false, byHand: false, from: null, day: "today", date: "", time: "auto", result: null });

function read(): CurrentPlan {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) ?? "null");
    return saved && Array.isArray(saved.points) ? { ...emptyPlan(), ...saved } : emptyPlan();
  } catch {
    return emptyPlan();
  }
}

let current: CurrentPlan | null = null;
const listeners = new Set<() => void>();
export const getPlan = () => (current ??= read());

export function setPlan(patch: Partial<CurrentPlan>) {
  current = { ...getPlan(), ...patch };
  try {
    localStorage.setItem(KEY, JSON.stringify(current));
  } catch {
    /* private browsing or full storage: the plan lasts for this visit only */
  }
  listeners.forEach((tell) => tell());
}

export const usePlan = () => useSyncExternalStore((tell) => { listeners.add(tell); return () => void listeners.delete(tell); }, getPlan);

/** Within about 300 m is the same place. */
export const samePlace = (a: { lat: number; lon: number }, b: { lat: number; lon: number }) => Math.abs(a.lat - b.lat) < 0.003 && Math.abs(a.lon - b.lon) < 0.003;

/** A search can name one place several times, once per fish: list it once. */
export function places<T extends { lat: number; lon: number; species: string[] }>(found: T[]): PlanPoint[] {
  const out: PlanPoint[] = [];
  for (const { lat, lon, species } of found) {
    const at = out.find((p) => samePlace(p, { lat, lon }));
    if (at) at.species = [...new Set([...at.species, ...species])];
    else out.push({ lat, lon, species: [...species] });
  }
  return out;
}

export type Added = "added" | "exists" | "full" | "other_region";

export function addPoint(point: PlanPoint, pack: string): Added {
  const plan = getPlan();
  if (plan.points.some((p) => samePlace(p, point))) return "exists";
  if (plan.points.length && plan.pack !== pack) return "other_region";
  if (plan.points.length >= MAX_POINTS) return "full";
  const fresh = plan.points.length ? plan : { ...emptyPlan(), from: trip.choice };
  setPlan({ ...fresh, pack, points: [...fresh.points, { lat: +point.lat.toFixed(5), lon: +point.lon.toFixed(5), species: point.species }], ordered: fresh.byHand, result: null });
  return "added";
}

export function removePoint(index: number) {
  const points = getPlan().points.filter((_, i) => i !== index);
  if (points.length) setPlan({ points, result: null, going: false });
  else setPlan(emptyPlan());
}

/** Start for one place: it becomes the first goal, so the route, distance, time and fuel are worked out straight to it. */
export function startAt(index: number) {
  const plan = getPlan();
  if (index < 0 || index >= plan.points.length) return;
  if (index === 0) return setPlan({ going: true });
  const points = [plan.points[index], ...plan.points.filter((_, i) => i !== index)];
  setPlan({ points, ordered: true, byHand: true, result: null, going: true });
}

export const stopGoing = () => setPlan({ going: false });

/** Moving a point by hand keeps the fisher's order from then on. */
export function movePoint(index: number, by: -1 | 1) {
  const points = [...getPlan().points];
  const to = index + by;
  if (to < 0 || to >= points.length) return;
  [points[index], points[to]] = [points[to], points[index]];
  setPlan({ points, ordered: true, byHand: true, result: null, going: false });
}

export const markPoint = (index: number, state: PlanPoint["state"]) => setPlan({ points: getPlan().points.map((p, i) => (i === index ? { ...p, state } : p)) });
export const nextIndex = (points: PlanPoint[]) => points.findIndex((p) => !p.state);
