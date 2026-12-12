import { describe, expect, it } from "vitest";
import { regionFor } from "./region";
import type { PackSummary } from "./types";

const pack = (id: string, bbox: number[]) => ({ id, bbox }) as PackSummary;
const packs = [pack("id-aceh", [92, 2, 99, 7.5]), pack("in-kerala", [73.5, 8, 77.5, 12.5])];

describe("region", () => {
  it("follows the GPS position, and a picked region wins", () => {
    expect(regionFor(packs, "", { lat: 9.9, lon: 76.3 })?.id).toBe("in-kerala");
    expect(regionFor(packs, "id-aceh", { lat: 9.9, lon: 76.3 })?.id).toBe("id-aceh");
  });
  it("falls back to Aceh when the position is in no region", () => {
    expect(regionFor(packs, "", { lat: 28.6, lon: 77.2 })?.id).toBe("id-aceh");
    expect(regionFor([], "", null)).toBeNull();
  });
});
