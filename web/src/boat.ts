/* The fisher's own boat figures and the fuel aboard today, kept on this device. */
import type { BoatSpecs, Vessel } from "./types";

const KEY = "mitaungkot.boat";
const NM_KM = 1.852;

export interface BoatMemo { vessel?: string; fuel: Record<string, number>; specs: Record<string, BoatSpecs> }

export function loadBoat(): BoatMemo {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) ?? "{}");
    return { ...(saved.vessel ? { vessel: saved.vessel } : {}), fuel: saved.fuel ?? {}, specs: saved.specs ?? {} };
  } catch {
    return { fuel: {}, specs: {} };
  }
}

export function saveBoat(memo: BoatMemo) {
  try {
    localStorage.setItem(KEY, JSON.stringify(memo));
  } catch {
    /* private browsing: the figures last for this visit only */
  }
}

/** Only figures that are filled in and positive; safety limits may only be lowered. */
export function cleanSpecs(base: Vessel, specs: BoatSpecs = {}): BoatSpecs {
  const out: BoatSpecs = {};
  for (const [key, value] of Object.entries(specs) as [keyof BoatSpecs, number][]) {
    if (Number.isFinite(value) && value > 0) out[key] = key === "max_wave_m" || key === "max_wind_ms" ? Math.min(value, base[key]) : value;
  }
  return out;
}

/** One-way distance the fuel aboard allows, keeping the reserve for the way home. Same rule as the server. */
export function rangeKm(vessel: Vessel, fuelL: number, fishingHours: number): number {
  const usable = fuelL / (1 + vessel.reserve_frac) - fishingHours * vessel.idle_lph;
  return usable <= 0 ? 0 : (usable / vessel.cruise_lph) * vessel.speed_kn / 2 * NM_KM;
}
