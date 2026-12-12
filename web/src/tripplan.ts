/* Asking the server for the route through the chosen points, and reading its answer. */
import { useEffect, useState } from "react";
import { api, ApiError } from "./api";
import { dateOf, departureFields, type Day } from "./departure";
import type { AdviceBody, TripPlan } from "./types";
import type { PlanPoint } from "./trip";

const FRESH_MS = 10 * 60_000;
const cache = new Map<string, { at: number; flight: Promise<TripPlan> }>();

export interface TripRequest { trip: AdviceBody; points: { lat: number; lon: number; species: string[] }[]; optimize: boolean }

export const requestFor = (trip: AdviceBody, points: PlanPoint[], optimize: boolean): TripRequest =>
  ({ trip, points: points.map(({ lat, lon, species }) => ({ lat, lon, species })), optimize });

export function fetchTrip(request: TripRequest): Promise<TripPlan> {
  const key = JSON.stringify(request);
  const hit = cache.get(key);
  if (hit && Date.now() - hit.at < FRESH_MS) return hit.flight;
  const flight = api.tripPlan(request);
  cache.set(key, { at: Date.now(), flight });
  flight.catch(() => cache.delete(key));
  return flight;
}

/** The same answer with the points renamed to their visiting order, so it can be kept without asking again. */
export function inVisitingOrder(data: TripPlan): TripPlan {
  const place = (i: number) => (i < 0 ? -1 : data.order.indexOf(i));
  return { ...data, order: data.order.map((_, i) => i), legs: data.legs.map((l) => ({ ...l, from: place(l.from), to: place(l.to) })) };
}
export const remember = (request: TripRequest, data: TripPlan) => cache.set(JSON.stringify(request), { at: Date.now(), flight: Promise.resolve(data) });

export function useTrip(request: TripRequest | null, delay = 500) {
  const key = request ? JSON.stringify(request) : "";
  const [state, setState] = useState<{ key: string; data: TripPlan | null; error: unknown }>({ key: "", data: null, error: null });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    if (!key) return;
    let live = true;
    const run = () => fetchTrip(JSON.parse(key) as TripRequest).then(
      (data) => live && setState({ key, data, error: null }),
      (error) => live && setState({ key, data: null, error }),
    );
    const timer = setTimeout(run, cache.has(key) ? 0 : delay);
    return () => { live = false; clearTimeout(timer); };
  }, [key, attempt, delay]);
  const current = !!key && state.key === key;
  return {
    data: current ? state.data : null,
    error: current ? state.error : null,
    loading: !!key && !current,
    retry: () => { cache.delete(key); setState({ key: "", data: null, error: null }); setAttempt((a) => a + 1); },
  };
}

/** The server's refusal of a place: which one, and why. */
export function placeError(error: unknown): { code: "outside_region" | "no_route"; point: number } | null {
  if (!(error instanceof ApiError) || error.status !== 422) return null;
  try {
    const d = JSON.parse(error.message);
    return d.code === "outside_region" || d.code === "no_route" ? d : null;
  } catch {
    return null;
  }
}

/** When the boat leaves. "today, any time" is left to the server (the next full hour); another day defaults to 05:00. */
export function departAt(day: Day, date: string, time: string, now = new Date()): string | undefined {
  const picked = dateOf(day, date, now);
  const past = picked < dateOf("today", "", now);
  if (time === "auto") return past || picked === dateOf("today", "", now) ? undefined : departureFields(picked, "5", now).depart_time;
  const at = departureFields(picked, time, now).depart_time!;
  return new Date(at).getTime() > now.getTime() ? at : undefined;
}
