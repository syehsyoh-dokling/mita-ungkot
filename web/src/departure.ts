/* When to leave: a day the user picks, and either an hour or "let the system choose" from a few candidate hours. */
export type Day = "today" | "tomorrow" | "date";

const CANDIDATE_HOURS = [4, 5, 6, 7, 9, 12, 15, 18];
const LEAD_MS = 30 * 60_000;

const two = (n: number) => String(n).padStart(2, "0");
export const isoDate = (d: Date) => `${d.getFullYear()}-${two(d.getMonth() + 1)}-${two(d.getDate())}`;

export function dateOf(day: Day, picked: string, now = new Date()): string {
  if (day === "date" && picked) return picked;
  const d = new Date(now);
  if (day === "tomorrow") d.setDate(d.getDate() + 1);
  return isoDate(d);
}

const at = (date: string, hour: number) => new Date(`${date}T${two(hour)}:00:00`);

/** Hours of that day still ahead of now. */
export const openHours = (date: string, now = new Date()) =>
  Array.from({ length: 24 }, (_, h) => h).filter((h) => at(date, h).getTime() > now.getTime() + LEAD_MS);

/** The request fields for the choice. With "auto", late in the day the next hours are offered instead of past ones. */
export function departureFields(date: string, time: string, now = new Date()): { depart_time?: string; depart_candidates?: string[] } {
  if (time !== "auto") return { depart_time: at(date, Number(time)).toISOString() };
  const open = openHours(date, now);
  let hours = CANDIDATE_HOURS.filter((h) => open.includes(h));
  if (!hours.length) hours = open.slice(0, 3);
  if (!hours.length) {
    const next = new Date(now.getTime() + 3600_000);
    next.setMinutes(0, 0, 0);
    return { depart_time: next.toISOString() };
  }
  return { depart_candidates: hours.map((h) => at(date, h).toISOString()) };
}
