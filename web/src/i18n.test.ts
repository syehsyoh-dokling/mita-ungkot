import { describe, expect, it } from "vitest";
import { EN_KEYS, ID_TABLE, translate } from "./i18n";

describe("i18n", () => {
  it("has the same keys in both languages", () => expect(Object.keys(ID_TABLE).sort()).toEqual([...EN_KEYS].sort()));
  it("fills variables", () => expect(translate("en", "syncOk", { n: 2, d: 1 })).toBe("Sent 2, duplicates 1"));
  it("never leaves a placeholder unfilled when given values", () => expect(translate("id", "packageOld", { layer: "sst" })).not.toContain("{"));
});
