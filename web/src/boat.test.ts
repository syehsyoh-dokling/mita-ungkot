import { describe, expect, it } from "vitest";
import { cleanSpecs, rangeKm } from "./boat";
import type { Vessel } from "./types";

const BOAT: Vessel = { id: "perahu_5gt", name_id: "Perahu", speed_kn: 7, cruise_lph: 5, idle_lph: 1, tank_l: 120, reserve_frac: 0.25, max_wave_m: 1.25, max_wind_ms: 10, draft_m: 1, gears: ["pancing_ulur"] };

describe("boat figures", () => {
  it("gives the reach of the fuel aboard with the reserve kept", () => {
    expect(rangeKm(BOAT, 120, 4)).toBeCloseTo(119.2, 0); // (120/1.25 - 4) / 5 * 7 / 2 nm
    expect(rangeKm(BOAT, 5, 4)).toBe(0);
  });
  it("lets safety limits go down but never up, and drops empty entries", () => {
    expect(cleanSpecs(BOAT, { max_wave_m: 3, max_wind_ms: 6, tank_l: 200, cruise_lph: 0 })).toEqual({ max_wave_m: 1.25, max_wind_ms: 6, tank_l: 200 });
  });
});
