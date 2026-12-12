import { describe, expect, it } from "vitest";
import { bearingDeg, compassPoint, haversineKm, makeProjector } from "./geo";

describe("geo", () => {
  it("measures one degree of latitude", () => expect(haversineKm(0, 0, 1, 0)).toBeCloseTo(111.19, 1));
  it("bearings", () => {
    expect(bearingDeg(0, 0, 1, 0)).toBeCloseTo(0, 1);
    expect(bearingDeg(0, 0, 0, 1)).toBeCloseTo(90, 1);
    expect(bearingDeg(0, 0, -1, 0)).toBeCloseTo(180, 1);
  });
  it("compass points", () => {
    expect(compassPoint(0)).toBe("N");
    expect(compassPoint(359)).toBe("N");
    expect(compassPoint(93)).toBe("E");
  });
  it("projects the bbox corners to the viewBox corners", () => {
    const p = makeProjector([92, 2, 99, 7.5], 700);
    expect([p.x(92), p.y(7.5)]).toEqual([0, 0]);
    expect(p.x(99)).toBe(700);
    expect(p.y(2)).toBeCloseTo(p.height, 5);
  });
});
