/* The trip the fisher is putting together, shared by the home screen and the search screen while the app is open. */
import type { Day } from "./departure";

export type Choice = { kind: "port"; id: string } | { kind: "custom"; lat: number; lon: number };

export const trip = {
  choice: null as Choice | null,
  species: [] as string[],
  day: "today" as Day,
  date: "",
  time: "auto",
  hours: 4,
  radius: 100,
  stops: 1,
};
