/* "Rencana" top: the coming seven days with the sea for each and the plans on them, then the boat and logistics checks. */
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import { Icon } from "../brand";
import { VERDICT } from "../dash/format";
import { dateOf } from "../departure";
import { gearFor, loadTicks, saveTicks } from "../gear";
import { useI18n, type Key } from "../i18n";
import { code, fishList, locale, missionName } from "../names";
import { useOutlook } from "../outlook";
import { amount } from "../PlanParts";
import { usePlanRoute } from "../planRoute";
import { useSession } from "../state";
import { trip } from "../trip";
import type { Mission, OutlookDay } from "../types";

const isoLocal = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

interface DayPlan { kind: "current" | "saved"; name: string; fish: string[]; points: number; id?: string }

export function WeekPlan() {
  const { t, lang } = useI18n();
  const go = useNavigate();
  const { user } = useSession();
  const current = usePlanRoute(lang);
  const { plan, body, route, boat, spot } = current;
  const [missions, setMissions] = useState<Mission[]>([]);
  useEffect(() => { if (user) api.missions().then(setMissions).catch(() => undefined); }, [user]);
  // the same week the home screen shows, so it is fetched once
  const week = useOutlook(body ? {
    origin: body.origin, vessel: body.vessel, boat: body.boat, fuel_l: body.fuel_l, species: trip.species.length ? trip.species : undefined,
    fishing_hours: body.fishing_hours, radius_km: trip.radius, pack: body.pack, lang,
  } : null);

  // seven days from today, on the phone's calendar
  const days = Array.from({ length: 7 }, (_, i) => { const d = new Date(); d.setDate(d.getDate() + i); return isoLocal(d); });
  const plansOn = (date: string): DayPlan[] => {
    const out: DayPlan[] = [];
    if (plan.points.length && dateOf(plan.day, plan.date) === date) {
      out.push({ kind: "current", name: t("currentPlanName"), fish: [...new Set(plan.points.flatMap((p) => p.species))], points: plan.points.length });
    }
    for (const m of missions) {
      const at = m.request.depart_time ? isoLocal(new Date(m.request.depart_time)) : null;
      if (at === date) {
        const rec = m.outcome?.evidence.candidates.find((c) => c.id === m.outcome?.evidence.recommended_id);
        out.push({ kind: "saved", name: missionName(m.name, t), fish: rec?.species ?? [], points: rec ? 1 : 0, id: m.id });
      }
    }
    return out;
  };
  const any = days.some((d) => plansOn(d).length);
  const firstPlanned = days.find((d) => plansOn(d).length);
  const [picked, setPicked] = useState<string>("");
  const chosen = picked || firstPlanned || days[0];
  const sea = (d: string): OutlookDay | undefined => week.data?.days.find((x) => x.date === d);
  const label = (d: string, opts: Intl.DateTimeFormatOptions) => new Date(`${d}T12:00:00`).toLocaleDateString(locale(lang), opts);
  const planDay = (d: string) => {
    Object.assign(trip, d === days[0] ? { day: "today" } : d === days[1] ? { day: "tomorrow" } : { day: "date", date: d }, { time: "auto" });
    go("/search");
  };
  const tone = (s: OutlookDay | undefined) => (!s ? "none" : s.storm && s.verdict === "go" ? "unknown" : s.verdict);
  const chosenPlans = plansOn(chosen);
  const chosenSea = sea(chosen);

  return (
    <>
      <div className="w-head">
        <h2><Icon name="calendar" />{t("weekPlanTitle")}</h2>
        <p className="muted small">{t("weekPlanLead")}</p>
      </div>
      {!any && (
        <div className="card tint w-empty">
          <Icon name="calendar" size={30} />
          <div>
            <b>{t("weekPlanEmpty")}</b>
            <p>{t("weekPlanEmptyHint")}</p>
            <div className="w-actions">
              <Link to="/search" className="primary p-button"><Icon name="fish" size={18} />{t("actFind")}</Link>
              <Link to="/data" className="secondary p-button"><Icon name="map" size={18} />{t("showFishPoints")}</Link>
            </div>
          </div>
        </div>
      )}
      <div className="w-strip" role="tablist" aria-label={t("weekPlanTitle")}>
        {days.map((d, i) => {
          const s = sea(d);
          const n = plansOn(d).length;
          return (
            <button key={d} type="button" role="tab" aria-selected={d === chosen} className={`w-day ${d === chosen ? "on" : ""}`} onClick={() => setPicked(d)}>
              <small>{i === 0 ? t("dayToday") : i === 1 ? t("dayTomorrow") : label(d, { weekday: "short" })}</small>
              <b>{label(d, { day: "numeric" })}</b>
              <i className={`d-dot ${tone(s)}`} title={s ? t(VERDICT[s.verdict]) : t("weekNoSea")} />
              {n > 0 ? <span className="w-count">{n}</span> : <span className="w-none" aria-hidden="true">·</span>}
            </button>
          );
        })}
      </div>
      <div className="h-card w-detail" role="tabpanel">
        <div className="w-detail-head">
          <b>{label(chosen, { weekday: "long", day: "numeric", month: "long" })}</b>
          {chosenSea ? (
            <span className={`d-verdict ${tone(chosenSea)}`}>{t(chosenSea.storm && chosenSea.verdict === "go" ? "goStorm" : VERDICT[chosenSea.verdict])}</span>
          ) : <span className="muted small">{week.loading ? t("checking") : t("weekNoSea")}</span>}
        </div>
        {chosenSea?.weather && (
          <p className="muted small">{t("weekSeaLine", { w: amount(chosenSea.weather.max_wave_m ?? 0, lang), v: amount(chosenSea.weather.max_wind_ms ?? 0, lang) })}</p>
        )}
        {chosenPlans.length ? (
          <ul className="w-plans">
            {chosenPlans.map((p, i) => (
              <li key={i}>
                <span className="tile teal"><Icon name={p.kind === "current" ? "navigate" : "fish"} size={22} /></span>
                <div>
                  <b>{p.name}</b>
                  <small>{p.fish.length ? fishList(p.fish, t) : t("fishingZone")} · {t("waypointsLabel", { n: p.points })}</small>
                  {p.kind === "current" && route && <small>{t("weekPlanTotals", { km: amount(route.totals.distance_km, lang), h: amount(route.totals.hours, lang), l: amount(route.totals.fuel_required_l, lang, 0) })}</small>}
                </div>
                {p.kind === "current"
                  ? <a href="#current" className="h-more">{t("openPlan")}<Icon name="chevron" size={16} /></a>
                  : <Link to="/missions#saved" className="h-more">{t("openPlan")}<Icon name="chevron" size={16} /></Link>}
              </li>
            ))}
          </ul>
        ) : (
          <div className="w-noday">
            <p>{t("weekDayEmpty")}</p>
            <button type="button" className="h-again" onClick={() => planDay(chosen)}>{t("planThisDay")}<Icon name="arrow" /></button>
          </div>
        )}
      </div>

      <Readiness hoursTotal={route?.totals.hours} fuelNeed={route?.totals.fuel_required_l} fits={route?.totals.fits_fuel}
        sea={plan.points.length ? sea(dateOf(plan.day, plan.date)) : sea(days[0])} fish={[...new Set(plan.points.flatMap((p) => p.species))]}
        species={spot.ref?.species ?? []} boatInfo={boat.boat} />
    </>
  );
}

const BOAT = ["engine", "hull", "pump", "lights", "radio", "jackets", "docs"] as const;
const LOGISTIC = ["fuel", "water", "food", "ice", "bait", "gear", "power", "rain"] as const;

function Readiness({ hoursTotal, fuelNeed, fits, sea, fish, species, boatInfo }: {
  hoursTotal?: number; fuelNeed?: number; fits?: boolean; sea?: OutlookDay; fish: string[];
  species: Parameters<typeof gearFor>[1]; boatInfo: Parameters<typeof gearFor>[2];
}) {
  const { t, lang } = useI18n();
  const [ticks, setTicks] = useState(loadTicks);
  const toggle = (id: string) => { const next = ticks.includes(id) ? ticks.filter((x) => x !== id) : [...ticks, id]; setTicks(next); saveTicks(next); };
  const hours = hoursTotal ?? trip.hours + 4; // without a route: fishing hours plus a short run out and back
  const gear = gearFor(fish, species, boatInfo).onBoat.map((g) => code(t, "gear", g.gear)).join(", ");

  // what the app can tell by itself, next to what only the crew can check
  const auto = [
    { id: "fuel", ok: fits, text: fits === undefined ? t("chkFuelUnknown") : t(fits ? "chkFuelOk" : "chkFuelShort") },
    { id: "sea", ok: sea ? sea.verdict === "go" && !sea.storm : undefined, text: !sea ? t("chkSeaUnknown") : t(sea.verdict === "go" ? (sea.storm ? "chkSeaStorm" : "chkSeaOk") : "chkSeaBad") },
  ];
  const boatDone = BOAT.filter((b) => ticks.includes(`boat_${b}`)).length;
  const logNote: Record<(typeof LOGISTIC)[number], string> = {
    fuel: fuelNeed !== undefined ? t("logFuelNote", { l: amount(fuelNeed, lang, 0) }) : t("logFuelNoRoute"),
    water: t("logWaterNote", { l: amount(Math.ceil(hours * 0.5), lang, 0), h: amount(hours, lang) }),
    food: t("logFoodNote", { n: amount(Math.max(1, Math.ceil(hours / 6)), lang, 0) }),
    ice: t("logIceNote"),
    bait: t("logBaitNote"),
    gear: gear ? t("logGearNote", { g: gear }) : t("logGearNone"),
    power: t("logPowerNote"),
    rain: sea?.heavy_rain ? t("logRainHeavy") : t("logRainNote"),
  };
  const logDone = LOGISTIC.filter((l) => ticks.includes(`log_${l}`)).length;
  const bar = (done: number, all: number) => (
    <div className="w-bar" role="progressbar" aria-valuemin={0} aria-valuemax={all} aria-valuenow={done}><i style={{ width: `${(done / all) * 100}%` }} /></div>
  );

  return (
    <div className="w-ready">
      <h2><Icon name="shield" />{t("readyTitlePlan")}</h2>
      <details className="h-card w-check" open>
        <summary>
          <span className="tile navy"><Icon name="boat" size={22} /></span>
          <span><b>{t("boatCheckTitle")}</b><small>{t("checkProgress", { n: boatDone, m: BOAT.length })}</small>{bar(boatDone, BOAT.length)}</span>
          <Icon name="chevron" className="h-turn" />
        </summary>
        <ul className="w-auto">
          {auto.map((a) => (
            <li key={a.id} className={a.ok === undefined ? "wait" : a.ok ? "ok" : "bad"}>
              <Icon name={a.ok === undefined ? "info" : a.ok ? "check" : "warn"} size={18} /><span>{a.text}</span>
            </li>
          ))}
        </ul>
        {BOAT.map((b) => (
          <label key={b} className="p-tick">
            <input type="checkbox" checked={ticks.includes(`boat_${b}`)} onChange={() => toggle(`boat_${b}`)} />
            <span>{t(`boat_${b}` as Key)}<small>{t(`boat_${b}_note` as Key)}</small></span>
          </label>
        ))}
      </details>
      <details className="h-card w-check">
        <summary>
          <span className="tile teal"><Icon name="note" size={22} /></span>
          <span><b>{t("logCheckTitle")}</b><small>{t("checkProgress", { n: logDone, m: LOGISTIC.length })}</small>{bar(logDone, LOGISTIC.length)}</span>
          <Icon name="chevron" className="h-turn" />
        </summary>
        {LOGISTIC.map((l) => (
          <label key={l} className="p-tick">
            <input type="checkbox" checked={ticks.includes(`log_${l}`)} onChange={() => toggle(`log_${l}`)} />
            <span>{t(`log_${l}` as Key)}<small>{logNote[l]}</small></span>
          </label>
        ))}
        <Link to="/gear" className="h-more">{t("fullGearList")}<Icon name="chevron" size={16} /></Link>
      </details>
    </div>
  );
}
