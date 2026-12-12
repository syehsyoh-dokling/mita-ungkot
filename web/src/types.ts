export type Lang = "id" | "en";
export type Decision = "go" | "no_go";

export interface Position { lat: number; lon: number }

export interface Vessel {
  id: string; name_id: string; speed_kn: number; cruise_lph: number; idle_lph: number; tank_l: number;
  reserve_frac: number; max_wave_m: number; max_wind_ms: number; draft_m: number; gears: string[];
}
export interface Species { id: string; name_id: string; name_en: string; gears: string[]; calibration?: { label: string } }
export interface Port { id: string; name: string; lat: number; lon: number }

export interface LayerInfo { status: string; time_end?: string; age_days?: number; provider?: string }
export interface PackSummary { id: string; name: string; bbox: number[]; timezone: string; built_at: string; ports: Port[]; layers: Record<string, LayerInfo> }

export interface Route { method: "direct" | "around_land"; waypoints: [number, number][]; distance_nm: number }
export interface FuelPlan {
  distance_one_way_nm: number; hours_out: number; hours_back: number; hours_total: number; fuel_required_l: number;
  fuel_reserve_l: number; tank_l: number; return_time: string;
}
export interface SeaState { status: string; max_wave_m?: number; max_wind_ms?: number; effective_limit_wave_m?: number }
export interface Candidate {
  id: string; species: string[]; lat: number; lon: number; habitat_score: number; feasible: boolean;
  blockers: string[]; route: Route | null; fuel: FuelPlan | null; safety: SeaState | null;
  drivers: Record<string, number>;
}
export interface Blocker { code: string; message: string }
export interface DataState { status: string; age_days?: number; time_end?: string | null }
export interface Evidence {
  recommended_id: string | null; candidates: Candidate[]; blockers: Blocker[]; confidence: "high" | "medium" | "low";
  data: Record<string, DataState>; species_names: Record<string, string>; origin: Position; depart_time: string; timezone: string;
}
export interface Answer {
  decision: Decision; zone_id: string | null; target_lat: number | null; target_lon: number | null; species: string[];
  gear: string[]; distance_one_way_nm: number | null; fuel_required_l: number | null; steps: string[]; reasons: string[]; caveats: string[];
}
export interface Outcome {
  status: "answered" | "refused"; answer: Answer | null; refusal: { message: string; reasons: string[] } | null;
  evidence: Evidence; attempts: { attempt: number; failures: { check: string; message: string }[] }[];
  model: string; warnings: { text: string; issuer: string; severity: string }[]; pack: string;
}
export interface AdviceBody {
  origin: Position; vessel: string; gears?: string[]; species?: string[]; depart_time?: string; fishing_hours: number; pack?: string; lang: Lang;
}
export interface User { id: string; email: string; name: string }
export interface Mission { id: string; name: string; pack: string; request: AdviceBody; outcome: Outcome | null; package_sha256: string | null; updated_at: string }
export interface OfflinePackage {
  format: string; sha256: string; created_at: string; mission: { id: string; name: string; request: AdviceBody };
  outcome: Outcome; pack: PackSummary; basemap: GeoJSON | null;
}
export interface GeoJSON { type: string; features: { geometry: { type: string; coordinates: unknown } }[] }
export interface TripEvent { id: string; kind: "catch" | "arrival" | "note" | "departure" | "return"; recorded_at: string; mission_id?: string; payload: Record<string, unknown> }
