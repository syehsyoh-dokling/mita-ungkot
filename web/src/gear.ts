/* Which fishing gear on this boat suits the fish of the plan, and the general things worth taking. */
import type { Species, Vessel } from "./types";

export function gearFor(fish: string[], species: Species[], vessel: Vessel | undefined) {
  const onBoat = new Map<string, string[]>();
  const without: { fish: string; usual: string[] }[] = [];
  for (const id of fish) {
    const usual = species.find((s) => s.id === id)?.gears ?? [];
    const fits = usual.filter((g) => vessel?.gears.includes(g));
    for (const g of fits) onBoat.set(g, [...(onBoat.get(g) ?? []), id]);
    if (usual.length && !fits.length) without.push({ fish: id, usual });
  }
  return { onBoat: [...onBoat].map(([gear, forFish]) => ({ gear, fish: forFish })), without };
}

export const SAFETY = ["jacket", "whistle", "lights", "anchor", "aid", "radio", "tools", "bailer"] as const;
export const CATCH = ["ice", "box", "knife", "gloves", "bait"] as const;
export const SUPPLIES = ["water", "food", "raincoat", "torch"] as const;

const KEY = "mitaungkot.gear";
export const loadTicks = (): string[] => {
  try {
    const saved = JSON.parse(localStorage.getItem(KEY) ?? "[]");
    return Array.isArray(saved) ? saved : [];
  } catch {
    return [];
  }
};
export const saveTicks = (ticks: string[]) => {
  try {
    localStorage.setItem(KEY, JSON.stringify(ticks));
  } catch {
    /* private browsing: the ticks last for this visit only */
  }
};
