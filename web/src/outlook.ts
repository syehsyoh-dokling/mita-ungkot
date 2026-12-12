/* The week ahead: fetched once per question, and what the screen reads out of it. */
import { useEffect, useState } from "react";
import { api } from "./api";
import { rangeKm } from "./boat";
import type { AdviceBody, Outlook, OutlookDay, Vessel } from "./types";

const FRESH_MS = 10 * 60_000;
/* the engine runs seven times for one answer: the same question is asked once, and typing is waited out */
const cache = new Map<string, { at: number; flight: Promise<Outlook> }>();

export function fetchOutlook(body: AdviceBody): Promise<Outlook> {
  const key = JSON.stringify(body);
  const hit = cache.get(key);
  if (hit && Date.now() - hit.at < FRESH_MS) return hit.flight;
  const flight = api.outlook(body);
  cache.set(key, { at: Date.now(), flight });
  flight.catch(() => cache.delete(key));
  return flight;
}

export function useOutlook(body: AdviceBody | null) {
  const key = body ? JSON.stringify(body) : "";
  const [state, setState] = useState<{ key: string; data: Outlook | null; error: unknown }>({ key: "", data: null, error: null });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    if (!key) return;
    let live = true;
    const run = () => fetchOutlook(JSON.parse(key) as AdviceBody).then(
      (data) => live && setState({ key, data, error: null }),
      (error) => live && setState({ key, data: null, error }),
    );
    const timer = setTimeout(run, cache.has(key) ? 0 : 700);
    return () => { live = false; clearTimeout(timer); };
  }, [key, attempt]);
  const current = !!key && state.key === key;
  return {
    data: current ? state.data : null,
    error: current ? state.error : null,
    loading: !!key && !current,
    retry: () => { cache.delete(key); setState({ key: "", data: null, error: null }); setAttempt((a) => a + 1); },
  };
}

/** WMO weather code to the few pictures the screen draws. */
export function sky(code: number | null | undefined): "sun" | "partly" | "cloud" | "fog" | "rain" | "storm" | null {
  if (code === null || code === undefined) return null;
  if (code <= 1) return "sun";
  if (code === 2) return "partly";
  if (code === 45 || code === 48) return "fog";
  if (code >= 95) return "storm";
  if ((code >= 51 && code <= 67) || (code >= 80 && code <= 82)) return "rain";
  return "cloud";
}

export type Alert =
  | { kind: "warning"; issuer: string; text: string }
  | { kind: "rain"; date: string; mm: number }
  | { kind: "weather"; date: string }
  | { kind: "fuel"; litres: number; km: number; radius: number };

/** What the bell lists: official warnings, days spoiled by weather, and fuel that cannot cover the radius. */
export function alertsOf(outlook: Outlook | null, boat: Vessel | undefined, fuel: number | undefined, hours: number, radius: number): Alert[] {
  const out: Alert[] = (outlook?.warnings ?? []).map((w) => ({ kind: "warning", issuer: w.issuer, text: w.text }));
  for (const day of outlook?.days ?? []) {
    if (day.verdict === "no_go" && day.blockers.includes("unsafe_weather")) out.push({ kind: "weather", date: day.date });
    else if (day.heavy_rain) out.push({ kind: "rain", date: day.date, mm: day.weather?.rain_mm ?? 0 });
  }
  if (boat && fuel !== undefined) {
    const km = rangeKm(boat, fuel, hours);
    if (km < radius) out.push({ kind: "fuel", litres: fuel, km, radius });
  }
  return out;
}

export const fishOf = (day: OutlookDay) => [...new Set(day.spots.flatMap((s) => s.species))];
