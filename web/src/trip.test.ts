import { beforeEach, describe, expect, it, vi } from "vitest";
// the API client and the plan read the device storage; tests run without a browser
vi.hoisted(() => {
  const held = new Map<string, string>();
  globalThis.localStorage = { getItem: (k: string) => held.get(k) ?? null, setItem: (k: string, v: string) => void held.set(k, v), removeItem: (k: string) => void held.delete(k) } as unknown as Storage;
  globalThis.sessionStorage = globalThis.localStorage;
});
import { ApiError } from "./api";
import { addPoint, emptyPlan, getPlan, markPoint, movePoint, nextIndex, places, removePoint, setPlan } from "./trip";
import { departAt, inVisitingOrder, placeError } from "./tripplan";
import type { TripPlan } from "./types";

const at = (lat: number) => ({ lat, lon: 95, species: ["cakalang"] });

describe("the current plan", () => {
  beforeEach(() => setPlan(emptyPlan()));
  it("holds up to five places of one region, each once", () => {
    expect(addPoint(at(5), "id-aceh")).toBe("added");
    expect(addPoint(at(5.001), "id-aceh")).toBe("exists");
    expect(addPoint(at(6), "in-goa")).toBe("other_region");
    for (const lat of [5.1, 5.2, 5.3, 5.4]) addPoint(at(lat), "id-aceh");
    expect(addPoint(at(5.5), "id-aceh")).toBe("full");
    expect(getPlan().points).toHaveLength(5);
  });
  it("keeps a hand-made order, and walks it place by place", () => {
    addPoint(at(5), "id-aceh");
    addPoint(at(5.1), "id-aceh");
    movePoint(1, -1);
    expect(getPlan().points.map((p) => p.lat)).toEqual([5.1, 5]);
    expect(getPlan().ordered).toBe(true);
    addPoint(at(5.2), "id-aceh");
    expect(getPlan().ordered).toBe(true); // a later place joins the end of a hand-made order
    removePoint(2);
    markPoint(0, "done");
    expect(nextIndex(getPlan().points)).toBe(1);
    removePoint(1);
    expect(nextIndex(getPlan().points)).toBe(-1);
  });
});

describe("search results", () => {
  it("lists a place once with all its fish", () => {
    expect(places([at(5), { ...at(5.001), species: ["layang"] }, at(5.5)]).map((p) => p.species)).toEqual([["cakalang", "layang"], ["cakalang"]]);
  });
});

describe("reading the server", () => {
  it("renames places to their visiting order", () => {
    const out = inVisitingOrder({ order: [1, 0], legs: [{ from: -1, to: 1 }, { from: 1, to: 0 }, { from: 0, to: -1 }] } as unknown as TripPlan);
    expect(out.legs.map((l) => [l.from, l.to])).toEqual([[-1, 0], [0, 1], [1, -1]]);
  });
  it("finds which place was refused", () => {
    expect(placeError(new ApiError(422, '{"code":"no_route","point":2}'))).toEqual({ code: "no_route", point: 2 });
    expect(placeError(new ApiError(422, "fuel_l: too big"))).toBeNull();
  });
  it("asks for a departure time only when one is meant", () => {
    const now = new Date("2026-12-13T08:00:00");
    expect(departAt("today", "", "auto", now)).toBeUndefined();
    expect(departAt("tomorrow", "", "auto", now)).toBe(new Date("2026-12-14T05:00:00").toISOString());
    expect(departAt("today", "", "15", now)).toBe(new Date("2026-12-13T15:00:00").toISOString());
    expect(departAt("date", "2026-12-01", "6", now)).toBeUndefined(); // long gone
  });
});
