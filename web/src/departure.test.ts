import { describe, expect, it } from "vitest";
import { dateOf, departureFields, openHours } from "./departure";

const now = new Date("2026-12-12T08:00:00");

describe("departure choice", () => {
  it("resolves today, tomorrow and a picked date", () => {
    expect(dateOf("today", "", now)).toBe("2026-12-12");
    expect(dateOf("tomorrow", "", now)).toBe("2026-12-13");
    expect(dateOf("date", "2026-12-20", now)).toBe("2026-12-20");
  });
  it("offers only hours still ahead", () => {
    expect(openHours("2026-12-12", now)[0]).toBe(9);
    expect(departureFields("2026-12-12", "auto", now).depart_candidates).toHaveLength(4);
    expect(departureFields("2026-12-13", "auto", now).depart_candidates).toHaveLength(8);
  });
  it("falls back to the next hours late at night, and respects a chosen hour", () => {
    expect(departureFields("2026-12-12", "auto", new Date("2026-12-12T20:00:00")).depart_candidates).toHaveLength(3);
    expect(departureFields("2026-12-12", "auto", new Date("2026-12-12T23:50:00")).depart_time).toBeDefined();
    expect(departureFields("2026-12-13", "5", now).depart_time).toBe(new Date("2026-12-13T05:00:00").toISOString());
  });
});
