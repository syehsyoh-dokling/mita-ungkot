import { describe, expect, it, vi } from "vitest";
// the API client reads the stored token when it is loaded; tests run without a browser
vi.hoisted(() => { globalThis.localStorage ??= { getItem: () => null } as unknown as Storage; globalThis.sessionStorage ??= localStorage; });
import { ApiError } from "./api";
import { EN_KEYS, ID_TABLE, translate, type I18n, type Key } from "./i18n";
import { code, errorText, fishName, has, missionName, portName, regionName, wording, zoneName } from "./names";
import type { Lang, Outcome } from "./types";

const tIn = (lang: Lang): I18n["t"] => (k, v) => translate(lang, k, v);
const id = tIn("id"), en = tIn("en");

/* Words that give away the other language. Proper names and abbreviations (GPS, AI, APK, MCP...) are not listed. */
const ENGLISH = /\b(the|your|you|with|of|and|not|is|are|download|offline|online|mobile|app|save|saved|plan|fish|fishing|weather|settings|search|sign|map|data pack|back|wind|wave)\b/i;
const INDONESIAN = /\b(yang|dan|dengan|tidak|anda|titik|ikan|laut|melaut|kapal|unduh|simpan|belum|akun|sinyal|untuk|peta|rencana|dari|pada)\b/i;
/* a language is named in its own words, and a code example stays as it is */
const OWN_WORDS = new Set<Key>(["langName_en", "langName_id"]);
const text = (lang: Lang, key: Key) => translate(lang, key).replace(/\{\w+\}|SANDCOVERY_API_KEY|\.env|\/chat\/completions|X-API-Key/g, "");

describe("i18n", () => {
  it("has the same keys in both languages", () => expect(Object.keys(ID_TABLE).sort()).toEqual([...EN_KEYS].sort()));
  it("fills variables", () => expect(translate("en", "syncOk", { n: 2, d: 1 })).toBe("Sent 2, duplicates 1"));
  it("never leaves a placeholder unfilled when given values", () => expect(translate("id", "packageOld", { layer: "sst" })).not.toContain("{"));
  it("has no English in the Indonesian strings and no Indonesian in the English ones", () => {
    const mixed = EN_KEYS.filter((k) => !OWN_WORDS.has(k)).flatMap((k) => [
      ...(ENGLISH.test(text("id", k)) ? [`id ${k}: ${translate("id", k)}`] : []),
      ...(INDONESIAN.test(text("en", k)) ? [`en ${k}: ${translate("en", k)}`] : []),
    ]);
    expect(mixed).toEqual([]);
  });
});

describe("codes are shown as words", () => {
  const BLOCKERS = ["origin_outside_region", "layer_missing", "data_stale", "unknown_vessel", "no_gear_match", "no_suitable_habitat", "region_too_small", "out_of_fuel_range", "unsafe_weather", "forecast_not_covering", "no_route", "official_warning", "tropical_storm"];
  const ZONE = ["too_few_zones", "fuel_exceeds_tank", "wave_above_limit", "wind_above_limit", "rough_for_season", "forecast_not_covering", "forecast_missing", "forecast_no_data_near_route", "no_route", "official_warning", "tropical_storm"];
  it("covers every reason the engine can give", () => {
    expect(BLOCKERS.filter((c) => !has(`why_${c}`))).toEqual([]);
    expect(ZONE.filter((c) => !has(`np_${c}`))).toEqual([]);
  });
  it("names zones, fish, regions and harbours in the screen language", () => {
    expect(zoneName("tongkol-2", en)).toBe("Kawakawa 2");
    expect(fishName("madidihang", id)).toBe("Madidihang");
    expect(code(id, "layer", "sst")).toBe("suhu permukaan laut");
    expect(regionName({ id: "id-aceh" }, en, "en")).toBe("Aceh waters");
    expect(regionName({ id: "auto--8_110" }, id, "id")).toBe("Perairan sekitar 6° LS, 113° BT");
    expect(portName({ name: "Kochi Fishing Harbour" }, "id")).toBe("Pelabuhan Perikanan Kochi");
    expect(missionName("Skipjack tuna 2026-12-12", id)).toBe("Cakalang 2026-12-12");
    expect(missionName("Trip 12/12/2026", id)).toBe("Perjalanan 12/12/2026");
  });
  it("words server errors itself", () => {
    expect(errorText(new ApiError(409, "email already registered"), id)).toBe("Email ini sudah terdaftar");
    expect(errorText(new ApiError(500, "Internal Server Error"), id)).toBe(translate("id", "errServer"));
    expect(errorText(new Error("boom"), en)).toBe("Something went wrong. Try again.");
  });
});

describe("an answer follows the language on screen", () => {
  const outcome = {
    answer: { decision: "no_go", steps: ["Jangan berangkat dulu."], caveats: [], reasons: ["unsafe_weather"], gear: [], species: [] },
    evidence: { blockers: [{ code: "unsafe_weather", message: "Gelombang" }], candidates: [], recommended_id: null, data: {}, species_names: {} },
  } as unknown as Outcome;
  it("keeps the server wording in the language it was asked in", () => expect(wording(outcome, "id", "id", id).steps).toEqual(["Jangan berangkat dulu."]));
  it("words it again after a switch", () => expect(wording(outcome, "id", "en", en).steps).toEqual(["Do not go out yet.", "Waves or wind exceed your boat's safe limit."]));
});
