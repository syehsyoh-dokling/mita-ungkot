/* Which data region the screen uses: the one the user picked, else the one the phone is in. */
import type { PackSummary, Position } from "./types";

export const contains = (pack: PackSummary, p: Position) => {
  const [w, s, e, n] = pack.bbox;
  return p.lat >= s && p.lat <= n && p.lon >= w && p.lon <= e;
};

export function regionFor(packs: PackSummary[], picked: string, fix: Position | null, served?: string): PackSummary | null {
  const chosen = packs.find((p) => p.id === picked) ?? packs.find((p) => p.id === served); // the server knows which data reaches around the phone
  if (chosen) return chosen;
  return (fix && packs.find((p) => contains(p, fix))) || packs.find((p) => p.id === "id-aceh") || packs[0] || null;
}
