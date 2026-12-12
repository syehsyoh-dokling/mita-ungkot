/* Days and verdicts as the home screen writes them. */
import { locale } from "../names";
import type { Lang } from "../types";

/** "2026-12-14" as "Sen 14/12"; noon keeps the calendar day whatever the phone's timezone. */
export const dayLabel = (date: string, lang: Lang, long = false) =>
  new Date(`${date}T12:00:00`).toLocaleDateString(locale(lang), long ? { weekday: "long", day: "numeric", month: "short" } : { weekday: "short", day: "numeric", month: "numeric" });

export const VERDICT = { go: "v_go", no_go: "v_nogo", unknown: "v_unknown" } as const;
