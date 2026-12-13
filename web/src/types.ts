export type Lang = "id" | "en";
export type Decision = "go" | "no_go";

export interface Position { lat: number; lon: number }

export interface Vessel {
  id: string; name_id: string; speed_kn: number; cruise_lph: number; idle_lph: number; tank_l: number;
  reserve_frac: number; max_wave_m: number; max_wind_ms: number; draft_m: number; gears: string[];
}
export type BoatSpecs = Partial<Pick<Vessel, "speed_kn" | "cruise_lph" | "tank_l" | "max_wave_m" | "max_wind_ms">>;
export interface Species { id: string; name_id: string; name_en: string; gears: string[]; calibration?: { label: string } }
export interface Port { id: string; name: string; lat: number; lon: number; kind_name?: string; district?: string }

export interface LayerInfo { status: string; time_end?: string; age_days?: number; provider?: string }
export interface PackSummary { id: string; name: string; bbox: number[]; timezone: string; built_at: string; ports: Port[]; ports_source?: string; layers: Record<string, LayerInfo> }

export interface RegionAt { status: "ready" | "building" | "unavailable"; pack?: string; reason?: string; launch?: { lat: number; lon: number; km: number } | null }

export interface Route { method: "direct" | "around_land"; waypoints: [number, number][]; distance_nm: number }
export interface FuelPlan {
  distance_one_way_nm: number; hours_out: number; hours_back: number; hours_total: number; fuel_required_l: number;
  fuel_reserve_l: number; tank_l: number; return_time: string;
}
export interface SeaState { status: string; max_wave_m?: number; max_wind_ms?: number; effective_limit_wave_m?: number }
export interface Candidate {
  id: string; species: string[]; lat: number; lon: number; habitat_score: number; feasible: boolean;
  blockers: string[]; route: Route | null; fuel: FuelPlan | null; safety: SeaState | null;
  drivers: Record<string, number | null> & { chl_borrowed?: boolean; chl_front_distance_km?: number | null; area_radius_km?: number };
  season_rate?: number;
  species_scores?: Record<string, number>;
  climate?: Record<string, SeasonCompare>;
}
export interface SeasonCompare {
  forecast_max?: number; observed?: number; normal_median: number; normal_p90?: number; years: number[]; above_p90?: boolean; rule_triggered?: boolean; z?: number; band?: string;
}
export interface Blocker { code: string; message: string }
export interface DataState { status: string; age_days?: number; time_end?: string | null }
export interface Receipt { id: string; quantity: string; unit: string; primary: { engine: string; value: unknown }; secondary: { engine: string; value: unknown } | null; difference: number | null; status: string; extra?: { sandbox_id?: string } }
export interface Evidence {
  radius_km?: number; itinerary?: Itinerary; region_limited?: unknown; season?: { rates: Record<string, number>; years: [number, number]; source: string };
  hazard_points?: { lat: number; lon: number; distance_km: number; risks: { kind: string; value: number; unit: string; limit: number }[] }[];
  recommended_id: string | null; candidates: Candidate[]; blockers: Blocker[]; confidence: "high" | "medium" | "low";
  data: Record<string, DataState>; species_names: Record<string, string>; origin: Position; depart_time: string; timezone: string;
  verification?: { status: string; counts: { agree: number; disagree: number; unavailable: number }; receipts: Receipt[]; engines: { primary: string; secondary: string[] }; sandbox?: { status: string; reason?: string; sandbox_id?: string; provider?: string } };
}
export interface Itinerary {
  requested: number; achieved: number;
  stops: { id: string; lat: number; lon: number; species: string[]; habitat_score: number; species_scores: Record<string, number>; straight_leg_nm: number }[];
  waypoints: [number, number][]; stop_waypoint_index: number[];
  fuel: FuelPlan & { hours_fishing?: number; fits_tank?: boolean }; safety: SeaState; not_possible: { id?: string; reason: string }[];
}
export interface Answer {
  decision: Decision; zone_id: string | null; target_lat: number | null; target_lon: number | null; species: string[];
  gear: string[]; distance_one_way_nm: number | null; fuel_required_l: number | null; steps: string[]; reasons: string[]; caveats: string[];
}
export interface Outcome {
  departure_choice?: { chosen: string; considered: number; safe_zone: boolean };
  status: "answered" | "refused"; answer: Answer | null; refusal: { message: string; reasons: string[] } | null;
  evidence: Evidence; attempts: { attempt: number; failures: { check: string; message: string }[] }[];
  model: string; warnings: { text: string; issuer: string; severity: string }[]; pack: string;
  trace?: TraceStep[]; registry?: { status: string; needs: Record<string, { status: string; recommendation: { agent: string; endpoint: string | null; basis: string } | null }> };
}
export interface TraceStep { step: string; phase: "reason" | "connect" | "act" | "prove"; tool: string; status: string; ms: number; detail: string }
export interface AdviceBody {
  origin: Position; vessel: string; boat?: BoatSpecs; fuel_l?: number; gears?: string[]; species?: string[]; depart_time?: string; depart_candidates?: string[]; fishing_hours: number; radius_km?: number; stops?: number; pack?: string; lang: Lang;
}
export interface OutlookWeather { max_wave_m: number | null; max_wind_ms: number | null; max_gust_ms: number | null; rain_mm: number | null; weather_code: number | null }
export interface OutlookSpot { lat: number; lon: number; species: string[]; habitat_score: number; distance_km: number; hours_total: number; fuel_required_l: number }
export interface OutlookRoute {
  waypoints: [number, number][]; method: "direct" | "around_land"; distance_nm: number; hours_out: number; hours_total: number;
  fuel_required_l: number; max_wave_m: number | null; max_wind_ms: number | null;
}
export interface DayWhy {
  kind: "start_on_land" | "no_route" | "hazard" | "out_of_reach" | "no_fish" | "storm";
  boat: { id: string | null; range_km: number; max_wave_m: number; max_wind_ms: number; fuel_l?: number; full_tank_l?: number; full_range_km?: number };
  radius_km: number; layers: { layer: string; time_end: string | null; age_days: number | null }[];
  fish_places?: number; fish_km?: number; water_km?: number; draft_m?: number;
  wave_m?: number | null; wind_ms?: number | null; wave_over?: boolean; wind_over?: boolean; season?: boolean; official_warning?: boolean; routes_unsafe?: number;
  boats?: { id: string; range_km: number; max_wave_m: number; max_wind_ms: number }[];
  name?: string | null; storm_km?: number | null;
}
export type DayWarning =
  | { kind: "rough_for_season" }
  | { kind: "storm_far"; name: string | null; km: number | null }
  | { kind: "near_route"; km: number; bearing: number; risk: { kind: string; value: number; unit: string; limit: number }[] };
export interface SeaHour {
  time: string; wave_height: number | null; wave_direction: number | null; wave_period: number | null; wind_speed: number | null;
  wind_direction: number | null; wind_gust: number | null; rain: number | null; weather_code: number | null; current_ms: number | null; current_toward: number | null;
}
interface SeaWorst { value: number | null; lat: number; lon: number; km: number; bearing: number }
type SeaKeys = "wave_height" | "wind_speed" | "wind_gust" | "current_ms" | "rain" | "weather_code";
export interface SeaConditions {
  pack: string; timezone: string; origin: Position; radius_km: number; generated_at: string; hours: SeaHour[];
  days: { date: string; here: Partial<Record<SeaKeys, number | null>>; area: Partial<Record<SeaKeys, SeaWorst>>; thunder_here?: boolean; thunder_cells?: number }[];
  observed: Record<"sst_c" | "chlorophyll_mg_m3" | "sea_level_m", { value: number | null; time: string; age_days: number } | null>;
}
export interface OutlookDay {
  date: string; depart: string; verdict: "go" | "no_go" | "unknown"; blockers: string[]; weather: OutlookWeather | null; heavy_rain: boolean; storm?: boolean;
  spots: OutlookSpot[]; route: OutlookRoute | null;
  risks?: NonNullable<Evidence["hazard_points"]>;
  why?: DayWhy | null;
  warnings?: DayWarning[];
}
export interface Outlook {
  pack: string; timezone: string; origin: Position; generated_at: string; best_date: string | null; days: OutlookDay[];
  species_names: Record<string, string>; warnings: { issuer: string; text: string }[];
  /** set when the start is on land: no advice until a landing site is picked */
  on_land?: { water_km: number | null; ports: { id: string; name: string; lat: number; lon: number; km: number }[] } | null;
}
export interface AskAnswer { answer: string; source: "model" | "rules"; model: string | null }
export interface TripLeg {
  /** input indices; -1 is the departure point */
  from: number; to: number; waypoints: [number, number][]; distance_km: number; hours: number; depart: string; arrive: string; leave: string | null; fuel_l: number;
}
export interface TripHazards {
  shallow: [number, number][]; rough: { lat: number; lon: number; wave_m: number }[]; rough_size_deg: number; no_straight_line: [number, number][][];
}
export interface TripPlan {
  pack: string; timezone: string; origin: Position; order: number[]; legs: TripLeg[];
  totals: { distance_km: number; hours: number; return_time: string; fuel_required_l: number; fuel_aboard_l: number; fits_fuel: boolean };
  sea: { status: "ok" | "unsafe" | "unknown"; max_wave_m?: number; max_wind_ms?: number; reasons?: string[] };
  hazards: TripHazards;
  vessel: { speed_kn: number; cruise_lph: number; max_wave_m: number; max_wind_ms: number; gears: string[]; tank_l: number };
}
export type Role = "root" | "superadmin" | "enduser";
export interface User { id: string; email: string; name: string; role: Role; country: string | null }
export interface UiConfig { code: string; name: string; languages: Lang[]; default_lang: Lang; available: Record<string, string> }
export interface Provider { id: string; name: string; base_url: string; models: string[]; needs_key: boolean; note: string }
export interface LlmView { configured: boolean; source: string; provider?: string; base_url?: string; model?: string; api_key_hint?: string; has_key?: boolean; tested_at?: string | null; test_ok?: boolean | null; test_message?: string | null }
export interface LlmTestResult { ok: boolean; message: string; models: string[] }
export interface Country { code: string; name: string; languages: Lang[]; default_lang: Lang; endusers: number; superadmins: number }
export interface AdminUser { id: string; name: string; email: string; role: Role; country: string | null; created_at: string; missions: number; trip_events: number }
export interface Overview {
  scope: string; role: Role; users: { enduser: number; superadmin: number; root: number }; missions: number; trip_events: number;
  recent: { at: string; action: string; detail: string }[]; packs: { pack: string; built_at: string | null; layers: Record<string, string> }[];
  llm: { configured: boolean; provider?: string; model?: string; test_ok?: boolean | null };
}
export interface Mission { id: string; name: string; pack: string; request: AdviceBody; outcome: Outcome | null; package_sha256: string | null; updated_at: string }
export interface OfflinePackage {
  format: string; sha256: string; created_at: string; basemap_sha256?: string | null; reused?: { basemap: boolean }; mission: { id: string; name: string; request: AdviceBody };
  outcome: Outcome; pack: PackSummary; basemap: GeoJSON | null;
}
export interface GeoJSON { type: string; features: { geometry: { type: string; coordinates: unknown } }[] }
export interface TripEvent { id: string; kind: "catch" | "arrival" | "note" | "departure" | "return"; recorded_at: string; mission_id?: string; payload: Record<string, unknown> }
export interface IntegrationsView { wellknown: { configured: boolean; in_every_question: boolean; role: string }; sandcovery: { configured: boolean; in_every_question: boolean; role: string }; mcp_url: string }

export interface ContextNote { id: string; advice_id: string | null; mission_id: string | null; text: string; tags: string[]; created_at: string }
export interface HistoryItem {
  id: string; created_at: string; source: string; country: string | null; pack: string; request: { origin?: { lat: number; lon: number } } & Record<string, unknown>;
  status: string; decision: string | null; zone_id: string | null; model: string; confidence: string | null;
  verification: { status?: string | null; counts?: unknown; sandbox?: string | null }; data_state: Record<string, { status?: string; age_days?: number }>;
  evidence_sha256: string; notes?: ContextNote[];
}
export interface HistoryPage { total: number; items: HistoryItem[] }
export interface ArchiveStats {
  days: number; total: number; by_source: Record<string, number>; by_status: Record<string, number>; by_decision: Record<string, number>;
  by_zone: Record<string, number>; verification: Record<string, number>; stale_layer_mentions: Record<string, number>; per_day: Record<string, number>;
}
export interface ApiKeyRow { id: string; name: string; prefix: string; rate_per_min: number; calls: number; created_at: string; last_used_at: string | null; revoked: boolean; key?: string; note?: string }

export interface BackupRow { name: string; bytes: number; created_at: string }
export interface BaselineRow { pack: string; variable: string; long_name: string; units: string; years: [number, number]; year_count: number; steps: number; valid_cells: number; provider: string; license: string; built_at: string }
export interface BaselineState { stored: BaselineRow[]; run: { running: boolean; pack: string | null; variable: string | null; done: string[]; errors: string[] }; available: Record<string, string> }
