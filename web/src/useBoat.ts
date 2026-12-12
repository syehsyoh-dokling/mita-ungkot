/* The chosen vessel with the fisher's own figures and the fuel aboard. */
import { useState } from "react";
import type { Reference } from "./api";
import { cleanSpecs, loadBoat, saveBoat, type BoatMemo } from "./boat";
import type { BoatSpecs } from "./types";

export function useBoat(ref: Reference | null) {
  const [mine, setMine] = useState(loadBoat);
  const keep = (next: BoatMemo) => { setMine(next); saveBoat(next); };
  const wanted = mine.vessel ?? "perahu_5gt";
  const base = ref?.vessels.find((v) => v.id === wanted) ?? ref?.vessels[0];
  const vessel = base?.id ?? wanted;
  const specs = base ? cleanSpecs(base, mine.specs[vessel]) : {};
  const boat = base ? { ...base, ...specs } : undefined;
  const fuel = boat ? Math.min(mine.fuel[vessel] ?? boat.tank_l, boat.tank_l) : undefined;
  return {
    vessel, base, boat, fuel,
    specs: Object.keys(specs).length ? specs : undefined,
    typed: mine.specs[vessel] ?? {},
    setVessel: (id: string) => keep({ ...mine, vessel: id }),
    setFuel: (litres: number) => keep({ ...mine, fuel: { ...mine.fuel, [vessel]: litres } }),
    setSpec: (key: keyof BoatSpecs, text: string) => keep({ ...mine, specs: { ...mine.specs, [vessel]: { ...mine.specs[vessel], [key]: text === "" ? undefined : +text } } }),
  };
}
