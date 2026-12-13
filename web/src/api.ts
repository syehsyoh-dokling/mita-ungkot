import type {
  AdminUser, AdviceBody, AskAnswer, Evidence, Outlook, TripPlan, Country, GeoJSON, ApiKeyRow, ArchiveStats, BackupRow, BaselineState, ContextNote, HistoryItem, HistoryPage, IntegrationsView, Lang, LlmTestResult, LlmView, Mission, OfflinePackage, Outcome, Overview, PackSummary, Port, Position, RegionAt,
  Provider, Species, TripEvent, UiConfig, User, Vessel, SeaConditions } from "./types";

// Empty in the browser build (same origin); the Android build sets VITE_API_BASE to the server URL.
const BASE = `${import.meta.env.VITE_API_BASE ?? ""}/api/v1`;
let token: string | null = localStorage.getItem("mita.token") ?? sessionStorage.getItem("mita.token");

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

/** `remember` keeps the token after the browser is closed; otherwise it lasts for this session only. */
export const setToken = (t: string | null, remember = true) => {
  token = t;
  localStorage.removeItem("mita.token");
  sessionStorage.removeItem("mita.token");
  if (t) (remember ? localStorage : sessionStorage).setItem("mita.token", t);
};
export const hasToken = () => token !== null;

async function call<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body) headers.set("Content-Type", "application/json");
  if (token) headers.set("Authorization", `Bearer ${token}`);
  let res: Response;
  try {
    // advice with the wording step can take a while; past 90 s the signal is treated as gone
    res = await fetch(BASE + path, { ...init, headers, signal: init.signal ?? AbortSignal.timeout(90_000) });
  } catch {
    throw new ApiError(0, "offline");
  }
  if (!res.ok) {
    if (res.status === 401 && token && !path.startsWith("/auth/")) setToken(null);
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
  /** the engine numbers alone, in about a second: shown while the worded advice is still being written */
  evidence: (body: AdviceBody) => post<Evidence>("/evidence", body),
  seaRoute: (pack: string, start: Position, goal: Position) =>
    post<{ method: "direct" | "around_land"; waypoints: [number, number][]; distance_nm: number }>("/route", { pack, start, goal }),
  outlook: (body: AdviceBody) => post<Outlook>("/outlook", body),
  conditions: (pack: string, lat: number, lon: number, radius = 100) =>
    call<SeaConditions>(`/conditions?pack=${encodeURIComponent(pack)}&lat=${lat}&lon=${lon}&radius_km=${radius}`),
  tripPlan: (body: { trip: AdviceBody; points: { lat: number; lon: number; species: string[] }[]; optimize: boolean }) => post<TripPlan>("/trip-plan", body),
  ask: (question: string, trip: AdviceBody) => post<AskAnswer>("/ask", { question, trip }),
  /** signed-in users only: ask the server to fetch fresh sea data for a region now */
  refreshPack: (pack: string) => post<{ started: string }>(`/connectors/refresh?pack=${encodeURIComponent(pack)}`),
  connectorJob: () => call<{ state?: string }>("/connectors/job"),
  register: (name: string, email: string, password: string) => post<{ access_token: string; user: User }>("/auth/register", { name, email, password }),
  login: (email: string, password: string) => post<{ access_token: string; user: User }>("/auth/login", { email, password }),
  me: () => call<User>("/auth/me"),
  missions: () => call<Mission[]>("/missions"),
  createMission: (name: string, request: AdviceBody) => post<Mission>("/missions", { name, request }),
  planMission: (id: string) => post<Mission>(`/missions/${id}/plan`),
  deleteMission: (id: string) => call<void>(`/missions/${id}`, { method: "DELETE" }),
  regionAt: (p: { lat: number; lon: number }) => post<RegionAt>(`/regions/at`, p),
  makePackage: (id: string, have?: { basemap_sha256: string }) => post<OfflinePackage>(`/missions/${id}/package`, have),
  syncTrips: (logs: TripEvent[]) => post<{ received: number; duplicates: number; total_server_records: number }>("/trips/batch", { logs }),
  trips: () => call<TripEvent[]>("/trips"),
  history: (limit = 50, offset = 0) => call<HistoryPage>(`/history?limit=${limit}&offset=${offset}`),
  historyEntry: (id: string) => call<HistoryItem & { outcome: Record<string, unknown> }>(`/history/${id}`),
  addContext: (id: string, text: string, tags: string[]) => post<ContextNote>(`/history/${id}/context`, { text, tags }),
  deleteContext: (noteId: string) => call<void>(`/history/context/${noteId}`, { method: "DELETE" }),
  uiConfig: (country: string) => call<UiConfig>(`/ui-config?country=${encodeURIComponent(country)}`),
  admin: {
    providers: () => call<Provider[]>("/admin/providers"),
    integrations: () => call<IntegrationsView>("/admin/integrations"),
    wkDiscover: () => post<Record<string, unknown>>("/admin/integrations/wellknown/discover"),
    wkPublish: () => post<Record<string, unknown>>("/admin/integrations/wellknown/publish"),
    scTest: () => post<Record<string, unknown>>("/admin/integrations/sandcovery/test"),
    llm: () => call<LlmView>("/admin/llm"),
    saveLlm: (b: { provider: string; base_url: string; model: string; api_key?: string }) => call<LlmView>("/admin/llm", { method: "PUT", body: JSON.stringify(b) }),
    testLlm: (b: { provider?: string; base_url?: string; model?: string; api_key?: string }) => post<LlmTestResult>("/admin/llm/test", b),
    deleteLlm: () => call<void>("/admin/llm", { method: "DELETE" }),
    countries: () => call<Country[]>("/admin/countries"),
    createCountry: (b: { code: string; name: string; languages: Lang[]; default_lang: Lang; superadmin?: { name: string; email: string; password: string } }) => post<Country>("/admin/countries", b),
    patchCountry: (code: string, b: { name?: string; languages?: Lang[]; default_lang?: Lang }) => call<Country>(`/admin/countries/${code}`, { method: "PATCH", body: JSON.stringify(b) }),
    users: (country?: string) => call<AdminUser[]>(`/admin/users${country ? `?country=${country}` : ""}`),
    archiveStats: (days = 30) => call<ArchiveStats>(`/admin/archive/stats?days=${days}`),
    archive: (limit = 20) => call<HistoryPage>(`/admin/archive?limit=${limit}`),
    exportArchive: async (full: boolean) => {
      const res = await fetch(`${BASE}/admin/archive/export.jsonl?full=${full}`, { headers: { Authorization: `Bearer ${token}` } });
      if (!res.ok) throw new ApiError(res.status, res.statusText);
      return res.blob();
    },
    backups: () => call<BackupRow[]>("/admin/backups"),
    backupNow: () => post<{ name: string }>("/admin/backups"),
    downloadBackup: async (name: string) => {
      const res = await fetch(`${BASE}/admin/backups/${encodeURIComponent(name)}`, { headers: { Authorization: `Bearer ${token}` } });
      if (!res.ok) throw new ApiError(res.status, res.statusText);
      return res.blob();
    },
    baseline: () => call<BaselineState>("/admin/baseline"),
    baselineIngest: (pack: string, years: number) => post<{ started: boolean }>(`/admin/baseline/${pack}/ingest?years=${years}`),
    apiKeys: () => call<ApiKeyRow[]>("/admin/api-keys"),
    createKey: (name: string, rate_per_min: number) => post<ApiKeyRow>("/admin/api-keys", { name, rate_per_min }),
    revokeKey: (id: string) => call<void>(`/admin/api-keys/${id}`, { method: "DELETE" }),
    overview: (country?: string) => call<Overview>(`/admin/overview${country ? `?country=${country}` : ""}`),
  },
};
