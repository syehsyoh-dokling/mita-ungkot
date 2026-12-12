import { beforeEach, describe, expect, it } from "vitest";

const store = new Map<string, string>();
Object.assign(globalThis, {
  localStorage: {
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => void store.set(k, v),
    removeItem: (k: string) => void store.delete(k),
  },
});

const { enqueue, loadQueue, removeFromQueue, packageExpired, waypointsOf, stopsOf, compareUpdate } = await import("./offline");

beforeEach(() => store.clear());

describe("trip queue", () => {
  it("keeps events until removed and gives unique ids", () => {
    const a = enqueue({ kind: "catch", payload: { kg: 2 } });
    const b = enqueue({ kind: "note", payload: {} });
    expect(a.id).not.toBe(b.id);
    expect(loadQueue()).toHaveLength(2);
    removeFromQueue([a.id]);
    expect(loadQueue().map((e) => e.id)).toEqual([b.id]);
  });
});

describe("package expiry", () => {
  const pkg = (sstEnd: string, status = "fresh") =>
    ({ outcome: { evidence: { data: { sst: { status, time_end: sstEnd } } } } }) as never;
  it("is fine while the sst is recent", () => expect(packageExpired(pkg("2026-12-10T09:00:00Z"), new Date("2026-12-11T09:00:00Z"))).toBeNull());
  it("expires after four days", () => expect(packageExpired(pkg("2026-12-10T09:00:00Z"), new Date("2026-12-15T09:00:00Z"))).toBe("sst"));
  it("expires on a stale layer", () => expect(packageExpired(pkg("2026-12-10T09:00:00Z", "stale"), new Date("2026-12-10T10:00:00Z"))).toBe("sst"));
});

describe("multi-stop itinerary", () => {
  const pkg = (stops: number, wp: number[][], idx: number[]) =>
    ({
      mission: { request: { stops } },
      pack: { layers: { sst: { time_end: "2026-12-12" } } },
      outcome: { evidence: { origin: { lat: 5, lon: 95 }, recommended_id: "a", candidates: [], itinerary: { achieved: idx.length, stops: idx.map((_, i) => ({ id: `z${i}` })), waypoints: wp, stop_waypoint_index: idx, fuel: { fuel_required_l: 50 } } } },
    }) as never;
  it("uses the itinerary waypoints and marks each stop", () => {
    const p = pkg(2, [[5, 95], [5.1, 95], [5.2, 95], [5.3, 95]], [1, 3]);
    expect(waypointsOf(p)).toHaveLength(3);
    const s = stopsOf(p);
    expect(s.get(0)?.n).toBe(1);
    expect(s.get(2)?.n).toBe(2);
    expect(s.has(1)).toBe(false);
  });
  it("reports what changed against the previous package", () => {
    const before = pkg(1, [[5, 95], [5.1, 95]], [1]);
    const after = pkg(2, [[5, 95], [5.1, 95], [5.2, 95]], [1, 2]);
    const r = compareUpdate(before, after, true);
    expect(r.basemapReused).toBe(true);
    expect(r.stopsBefore).toBe(1);
    expect(r.stopsAfter).toBe(2);
    expect(compareUpdate(null, after, false).first).toBe(true);
  });
});
