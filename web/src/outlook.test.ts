import { describe, expect, it, vi } from "vitest";
// the API client reads the stored token when it is loaded; tests run without a browser
vi.hoisted(() => { globalThis.localStorage ??= { getItem: () => null } as unknown as Storage; globalThis.sessionStorage ??= localStorage; });
import { alertsOf, fishOf, sky } from "./outlook";
import type { Outlook, OutlookDay, Vessel } from "./types";

const day = (over: Partial<OutlookDay>): OutlookDay => ({ date: "2026-12-13", depart: "", verdict: "go", blockers: [], weather: null, heavy_rain: false, spots: [], route: null, ...over });
const boat: Vessel = { id: "perahu_5gt", name_id: "Perahu", speed_kn: 7, cruise_lph: 6, idle_lph: 1, tank_l: 100, reserve_frac: 0.3, max_wave_m: 1.25, max_wind_ms: 8, draft_m: 1, gears: [] };

describe("alerts", () => {
  it("lists warnings, spoiled days and low fuel", () => {
    const outlook = {
      warnings: [{ issuer: "BMKG", text: "Gelombang tinggi" }],
      days: [day({}), day({ date: "2026-12-14", verdict: "no_go", blockers: ["unsafe_weather"] }), day({ date: "2026-12-15", heavy_rain: true })],
    } as unknown as Outlook;
    expect(alertsOf(outlook, boat, 10, 4, 100).map((a) => a.kind)).toEqual(["warning", "weather", "rain", "fuel"]);
  });
  it("says nothing when all is well", () => expect(alertsOf({ warnings: [], days: [day({})] } as unknown as Outlook, boat, 100, 4, 10)).toEqual([]));
});

describe("the week on screen", () => {
  it("draws the severity of the day", () => expect([0, 2, 3, 48, 63, 81, 95, null].map(sky)).toEqual(["sun", "partly", "cloud", "fog", "rain", "rain", "storm", null]));
  it("names each fish once", () => expect(fishOf(day({ spots: [{ species: ["a", "b"] }, { species: ["b"] }] as OutlookDay["spots"] }))).toEqual(["a", "b"]));
});
