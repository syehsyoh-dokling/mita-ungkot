import type { AdviceBody, GeoJSON, Mission, OfflinePackage, Outcome, PackSummary, Port, Species, TripEvent, User, Vessel } from "./types";

// Empty in the browser build (same origin); the Android build sets VITE_API_BASE to the server URL.
const BASE = `${import.meta.env.VITE_API_BASE ?? ""}/api/v1`;
let token: string | null = localStorage.getItem("mita.token");

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export const setToken = (t: string | null) => {
  token = t;
  if (t) localStorage.setItem("mita.token", t);
  else localStorage.removeItem("mita.token");
};
export const hasToken = () => token !== null;

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  let res: Response;
  try {
    res = await fetch(BASE + path, { ...init, headers });
  } catch {
    throw new ApiError(0, "offline");
  }
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      const d = body.detail;
      if (typeof d === "string") detail = d;
      else if (Array.isArray(d)) detail = d.map((e: { loc?: unknown[]; msg?: string }) => `${(e.loc ?? []).slice(1).join(".")}: ${e.msg ?? ""}`).join("; ");
      else detail = d?.error ?? JSON.stringify(d);
    } catch {
      /* keep statusText */
    }
    throw new ApiError(res.status, detail);
  }
  return res.status === 204 ? (undefined as T) : ((await res.json()) as T);
}

const post = <T,>(path: string, body?: unknown) => call<T>(path, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) });

export interface Reference { vessels: Vessel[]; species: Species[]; ports: Port[] }

export const api = {
  packs: () => call<PackSummary[]>("/packs"),
  reference: (pack: string) => call<Reference>(`/packs/${pack}/reference`),
  basemap: (pack: string) => call<GeoJSON>(`/packs/${pack}/basemap`),
  advice: (body: AdviceBody) => post<Outcome>("/advice", body),
  register: (name: string, email: string, password: string) => post<{ access_token: string; user: User }>("/auth/register", { name, email, password }),
  login: (email: string, password: string) => post<{ access_token: string; user: User }>("/auth/login", { email, password }),
  me: () => call<User>("/auth/me"),
  missions: () => call<Mission[]>("/missions"),
  createMission: (name: string, request: AdviceBody) => post<Mission>("/missions", { name, request }),
  planMission: (id: string) => post<Mission>(`/missions/${id}/plan`),
  deleteMission: (id: string) => call<void>(`/missions/${id}`, { method: "DELETE" }),
  makePackage: (id: string) => post<OfflinePackage>(`/missions/${id}/package`),
  syncTrips: (logs: TripEvent[]) => post<{ received: number; duplicates: number; total_server_records: number }>("/trips/batch", { logs }),
  trips: () => call<TripEvent[]>("/trips"),
};
