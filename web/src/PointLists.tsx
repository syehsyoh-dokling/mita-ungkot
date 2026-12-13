import { useState } from "react";
import { AddPoint } from "./AddPoint";
import { Icon } from "./brand";
import { haversineKm } from "./geo";
import { useI18n, type Key } from "./i18n";
import { coords, fishList, locale } from "./names";
import type { Lang, Outcome, Position } from "./types";

const PAGE = 10;

type HazardPoint = NonNullable<Outcome["evidence"]["hazard_points"]>[number];
type T = ReturnType<typeof useI18n>["t"];

export const riskText = (p: HazardPoint, t: T, lang: Lang) =>
  p.risks.map((r) => `${t(`risk_${r.kind}` as Key)} ${r.value.toLocaleString(locale(lang))} ${r.unit}`).join(" · ");

/** Red warnings for the map: the same risk points as the list. */
export const riskMarks = (list: HazardPoint[] | undefined, t: T, lang: Lang) =>
  (list ?? []).map((p) => ({ lat: p.lat, lon: p.lon, title: riskText(p, t, lang) }));
const km = (v: number, lang: Lang) => `${v.toLocaleString(locale(lang), { maximumFractionDigits: v < 10 ? 1 : 0 })} km`;

function More({ shown, total, onMore }: { shown: number; total: number; onMore: () => void }) {
  const { t } = useI18n();
  if (shown >= total) return null;
  return <button type="button" className="h-more" onClick={onMore}>{t("seeMore", { n: total - shown })}<Icon name="chevron" size={16} /></button>;
}

/** One entry per place (zones of several species can share water: the best one is kept), nearest first. */
export function fishPlaces(ev: Outcome["evidence"], origin: Position) {
  const best = [...ev.candidates].sort((a, b) => Number(b.feasible) - Number(a.feasible) || b.habitat_score - a.habitat_score);
  const unique: typeof best = [];
  for (const c of best) if (!unique.some((u) => haversineKm(u.lat, u.lon, c.lat, c.lon) < 3)) unique.push(c);
  return unique.map((c) => ({ ...c, km: haversineKm(origin.lat, origin.lon, c.lat, c.lon) })).sort((a, b) => a.km - b.km);
}

/** Every predicted fish place within the radius, nearest first: which fish, how well the water matches, and whether it can be taken today. */
export function FishPoints({ outcome, origin, pack, early = false, onPick, picked }: { outcome: Outcome; origin: Position; pack: string; early?: boolean; onPick?: (index: number) => void; picked?: number | null }) {
  const { t, lang } = useI18n();
  const [shown, setShown] = useState(PAGE);
  const ev = outcome.evidence;
  // early: the engine numbers are in, the worded advice is not yet; the trip check per point already is
  const open = early || (outcome.status === "answered" && outcome.answer?.decision === "go");
  const list = fishPlaces(ev, origin);
  return (
    <div className="h-card h-list">
      <h2><Icon name="fish" />{t("fishPointsTitle", { n: list.length })}</h2>
      <p className="h-hint">{t("fishPointsLead")}</p>
      {!list.length && <p className="h-box h-empty"><Icon name="info" /><span>{t("noFishPoints")}</span></p>}
      <ol>
        {list.slice(0, shown).map((c, i) => (
          <li key={c.id} className={`${open && c.feasible ? "" : "dim"} ${picked === i ? "on" : ""}`}>
            {onPick ? <button type="button" className="h-no h-no-tap" aria-pressed={picked === i} aria-label={t("routeToPoint", { n: i + 1 })} onClick={() => onPick(i)}>{i + 1}</button> : <span className="h-no">{i + 1}</span>}
            <span>
              <b>{fishList(c.species, t, ev.species_names)}</b>
              <small>{km(c.km, lang)} · {t("habitat")} {Math.round(c.habitat_score * 100)}%{c.season_rate !== undefined ? ` · ${t("seasonShort")} ${Math.round(c.season_rate * 100)}%` : ""} · {coords(c, lang)}</small>
              {!(open && c.feasible) && <small className="h-why">{c.blockers.length ? t("notToday") : t("notTodayTrip")}</small>}
            </span>
            {open && c.feasible && <AddPoint pack={pack} point={{ lat: c.lat, lon: c.lon, species: c.species }} />}
          </li>
        ))}
      </ol>
      <More shown={shown} total={list.length} onMore={() => setShown((s) => s + PAGE)} />
    </div>
  );
}

/** Places within the radius where waves, wind or current are a risk for this boat during the trip window. */
export function RiskPoints({ outcome }: { outcome: Outcome }) {
  const { t, lang } = useI18n();
  const [shown, setShown] = useState(PAGE);
  const list = outcome.evidence.hazard_points;
  if (!list) return null;
  return (
    <div className="h-card h-list">
      <h2><Icon name="warn" />{t("riskPointsTitle", { n: list.length })}</h2>
      <p className="h-hint">{t("riskPointsLead")}</p>
      {!list.length && <p className="h-box">{t("noRiskPoints")}</p>}
      <ol>
        {list.slice(0, shown).map((p, i) => (
          <li key={`${p.lat},${p.lon}`}>
            <span className="h-no bad">{i + 1}</span>
            <span>
              <b>{riskText(p, t, lang)}</b>
              <small>{km(p.distance_km, lang)} · {coords(p, lang)}</small>
            </span>
          </li>
        ))}
      </ol>
      <More shown={shown} total={list.length} onMore={() => setShown((s) => s + PAGE)} />
    </div>
  );
}
