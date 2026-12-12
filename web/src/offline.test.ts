import { beforeEach, describe, expect, it } from "vitest";

const store = new Map<string, string>();
Object.assign(globalThis, {
  localStorage: {
    getItem: (k: string) => store.get(k) ?? null,
    setItem: (k: string, v: string) => void store.set(k, v),
    removeItem: (k: string) => void store.delete(k),
  },
});

const { enqueue, loadQueue, removeFromQueue, packageExpired } = await import("./offline");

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
