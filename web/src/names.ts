/* Everything the server, a stored package or a data file names with a code or in one language, said in the language on screen. */
import { ApiError } from "./api";
import { ID_TABLE, translate, type I18n, type Key } from "./i18n";
import type { Lang, Outcome } from "./types";

type T = I18n["t"];

export const has = (key: string): key is Key => Object.prototype.hasOwnProperty.call(ID_TABLE, key);

/** `prefix_value` from the dictionary; an unknown code is at least shown without underscores. */
export const code = (t: T, prefix: string, value: string): string => {
  const key = `${prefix}_${value}`;
  return has(key) ? t(key) : value.replace(/_/g, " ");
};

export const locale = (lang: Lang) => (lang === "id" ? "id-ID" : "en-GB");
export const num = (v: number, lang: Lang, digits = 2) => v.toLocaleString(locale(lang), { maximumFractionDigits: digits });
export const when = (iso: string | number | Date, lang: Lang, timeZone?: string) =>
  new Date(iso).toLocaleString(locale(lang), { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZone });

export const fishName = (id: string, t: T, fallback?: string) => {
  const key = `fish_${id}`;
  return has(key) ? t(key) : fallback ?? id;
};
export const fishList = (ids: string[], t: T, names?: Record<string, string>) => ids.map((id) => fishName(id, t, names?.[id])).join(", ");

/** "tongkol-2" is the second kawakawa zone. */
export const zoneName = (id: string, t: T) => {
  const [, fish, n] = /^(.*)-(\d+)$/.exec(id) ?? [];
  return fish ? `${fishName(fish, t)} ${n}` : id;
};

export const vesselName = (v: { id: string; name_id: string }, t: T) => {
  const key = `vessel_${v.id}`;
  return has(key) ? t(key) : v.name_id;
};

export function regionName(pack: { id: string; name?: string; bbox?: number[] }, t: T, lang: Lang): string {
  const key = `region_${pack.id.replace(/-/g, "_")}`;
  if (has(key)) return t(key);
  const auto = /^auto-(-?\d+)_(-?\d+)$/.exec(pack.id);
  const box = pack.bbox ?? (auto ? [+auto[2], +auto[1], +auto[2] + 5, +auto[1] + 5] : null);
  if (!box) return pack.id;
  const lat = (box[1] + box[3]) / 2, lon = (box[0] + box[2]) / 2;
  const [north, south, east, west] = lang === "id" ? ["LU", "LS", "BT", "BB"] : ["N", "S", "E", "W"];
  return t("regionAround", { p: `${Math.round(Math.abs(lat))}° ${lat >= 0 ? north : south}, ${Math.round(Math.abs(lon))}° ${lon >= 0 ? east : west}` });
}

/** Harbour names are proper names; only the generic words in them are translated. */
export function portName(p: { name: string }, lang: Lang): string {
  const name = p.name.split(",")[0];
  const harbour = /^(.*) Fishing Harbour$/.exec(name);
  return harbour && lang === "id" ? `Pelabuhan Perikanan ${harbour[1]}` : name;
}

export const providerName = (s: string, lang: Lang) =>
  lang === "en" ? s : s.replace(", served by ", ", disajikan oleh ").replace("oceanpack reference tables", "tabel acuan oceanpack").replace("(marine + weather forecast APIs)", "(API prakiraan laut dan cuaca)");

export function coords(p: { lat: number; lon: number }, lang: Lang) {
  const n = (v: number) => Math.abs(v).toLocaleString(locale(lang), { minimumFractionDigits: 3, maximumFractionDigits: 3 });
  const [north, south, east, west] = lang === "id" ? ["LU", "LS", "BT", "BB"] : ["N", "S", "E", "W"];
  return `${n(p.lat)}° ${p.lat >= 0 ? north : south}, ${n(p.lon)}° ${p.lon >= 0 ? east : west}`;
}

export const compass = (point: string, t: T) => code(t, "dir", point);

/** Mission names are made by the app as "<fish or trip> <date>": the first part follows the language. */
export function missionName(name: string, t: T): string {
  const fish = Object.keys(ID_TABLE).filter((k) => k.startsWith("fish_")) as Key[];
  for (const key of [...fish, "tripWord" as Key]) {
    for (const said of [translate("id", key), translate("en", key), ...(key === "tripWord" ? ["Trip"] : []), ...(key === "fish_madidihang" ? ["Madidihang (tuna sirip kuning)"] : [])]) {
      if (name.startsWith(`${said} `)) return `${t(key)}${name.slice(said.length)}`;
    }
  }
  return name;
}

const KNOWN_DETAILS: [RegExp, Key][] = [
  [/email already registered/, "emailTaken"],
  [/email or password does not match/, "badLogin"],
  [/is not open for sign-up/, "errCountry"],
  [/sign in required/, "errSignIn"],
  [/plan the mission before packaging/, "errPlanFirst"],
];
const BY_STATUS: Record<number, Key> = { 0: "noteApi", 401: "errSignIn", 403: "errForbidden", 404: "errNotFound", 409: "errConflict", 422: "errInvalid", 429: "errRate" };

/** A failure as a sentence in the screen's language. A string that is a dictionary key is one of the app's own messages. */
export function errorText(error: unknown, t: T): string {
  if (typeof error === "string" && has(error)) return t(error);
  if (error instanceof ApiError) {
    const known = KNOWN_DETAILS.find(([pattern]) => pattern.test(error.message));
    return t(known?.[1] ?? BY_STATUS[error.status] ?? (error.status >= 500 ? "errServer" : "errGeneric"));
  }
  return t(error instanceof Error && error.name === "QuotaExceededError" ? "errStorage" : "errGeneric");
}

const BLOCKER_ORDER = ["tropical_storm", "official_warning", "unsafe_weather", "out_of_fuel_range", "forecast_not_covering", "data_stale"];
export const blockerCodes = (outcome: Outcome) => {
  const rank = (c: string) => (BLOCKER_ORDER.includes(c) ? BLOCKER_ORDER.indexOf(c) : BLOCKER_ORDER.length);
  return (outcome.evidence.blockers ?? []).map((b) => b.code).sort((a, b) => rank(a) - rank(b));
};

/**
 * Steps and limits of an answer. The server words them in the language the question was asked in; when the screen
 * has since changed language they are worded again here from the same numbers, so nothing stays in the other one.
 */
export function wording(outcome: Outcome, askedIn: Lang, lang: Lang, t: T): { steps: string[]; caveats: string[] } {
  const answer = outcome.answer;
  if (!answer) return { steps: [], caveats: [] };
  if (askedIn === lang) return { steps: answer.steps, caveats: answer.caveats };
  const ev = outcome.evidence;
  const rec = ev.candidates.find((c) => c.id === ev.recommended_id);
  if (answer.decision !== "go" || !rec) {
    return { steps: [t("w_noGo"), ...blockerCodes(outcome).map((c) => code(t, "why", c))], caveats: [] };
  }
  const n = (v: number) => num(v, lang);
  const steps = [t("w_depart", { when: when(ev.depart_time, lang, ev.timezone), p: `${rec.lat.toFixed(4)}, ${rec.lon.toFixed(4)}` })];
  if (rec.route?.method === "around_land") steps.push(t("w_around", { points: rec.route.waypoints.slice(1, -1).map((p) => `${p[0].toFixed(4)}, ${p[1].toFixed(4)}`).join("; ") }));
  if (rec.fuel) {
    steps.push(t("w_distance", { nm: n(rec.fuel.distance_one_way_nm), out: n(rec.fuel.hours_out), back: n(rec.fuel.hours_back) }));
    steps.push(t("w_fuel", { req: n(rec.fuel.fuel_required_l), reserve: n(rec.fuel.fuel_reserve_l) }));
  }
  if (answer.gear.length) steps.push(t("w_gear", { gear: answer.gear.map((g) => code(t, "gear", g)).join(", "), species: fishList(answer.species, t, ev.species_names) }));
  if (rec.safety?.max_wave_m !== undefined && rec.safety.max_wind_ms !== undefined) steps.push(t("w_sea", { wave: n(rec.safety.max_wave_m), wind: n(rec.safety.max_wind_ms) }));
  if (rec.fuel) steps.push(t("w_back", { when: when(rec.fuel.return_time, lang, ev.timezone) }));
  const caveats = [t("c_habitat"), t("c_navigation"), t("c_wave")];
  if (ev.region_limited) caveats.push(t("c_region"));
  for (const [layer, d] of Object.entries(ev.data)) {
    if (d.status === "aging" || d.status === "degraded") caveats.push(t(d.status === "aging" ? "c_aging" : "c_degraded", { layer: code(t, "layer", layer), age: n(d.age_days ?? 0) }));
  }
  return { steps, caveats };
}
