import { describe, expect, it } from "vitest";
import { gearFor } from "./gear";
import type { Species, Vessel } from "./types";

const species = [{ id: "cakalang", gears: ["huhate", "pancing_tonda"] }, { id: "layang", gears: ["pukat_cincin"] }] as Species[];
const boat = { gears: ["pancing_tonda", "jaring_insang"] } as Vessel;

describe("gear for the target fish", () => {
  it("takes what the boat carries and names what it lacks", () => {
    expect(gearFor(["cakalang", "layang"], species, boat)).toEqual({ onBoat: [{ gear: "pancing_tonda", fish: ["cakalang"] }], without: [{ fish: "layang", usual: ["pukat_cincin"] }] });
  });
  it("asks for nothing without a target fish", () => expect(gearFor([], species, boat)).toEqual({ onBoat: [], without: [] }));
});
