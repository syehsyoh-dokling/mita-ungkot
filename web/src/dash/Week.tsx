/* The seven days: weather strip, what each day is good for, and the route of the chosen day. */
import { AddPoint } from "../AddPoint";
import { Icon } from "../brand";
import { bearingDeg, compassPoint, NM_KM } from "../geo";
import { HomeMap } from "../HomeMap";
import { riskMarks } from "../PointLists";
import { useI18n } from "../i18n";
import { code, compass, fishList, locale, num } from "../names";
import { fishOf, sky } from "../outlook";
import type { GeoJSON, Outlook, OutlookDay, Position } from "../types";
import { dayLabel, VERDICT } from "./format";
import { Warnings, WhyDetails, WhyLine } from "./Why";

interface Picked { outlook: Outlook; day: OutlookDay; onDay: (date: string) => void }

export function Weather({ outlook, day, onDay }: Picked) {
  const { t, lang } = useI18n();
  const n = (v: number | null | undefined, digits = 1) => (v === null || v === undefined ? "–" : num(v, lang, digits));
  const w = day.weather;
  const kind = sky(w?.weather_code);
  return (
    <>
      <div className="d-strip" role="group" aria-label={t("weatherTitle")}>
        {outlook.days.map((d) => {
          const s = sky(d.weather?.weather_code);
          return (
            <button key={d.date} type="button" className={`d-day ${d.date === day.date ? "on" : ""}`} aria-pressed={d.date === day.date} onClick={() => onDay(d.date)}>
              <b>{dayLabel(d.date, lang)}</b>
              <Icon name={s ?? "cloud"} size={28} />
              <span className="h-sr">{s ? t(`wx_${s}`) : t("wx_none")}</span>
              <span title={t("waves")}><Icon name="waves" size={13} />{n(d.weather?.max_wave_m)} m</span>
              <span title={t("wind")}><Icon name="wind" size={13} />{n(d.weather?.max_wind_ms, 0)} m/s</span>
              <span title={t("rainWord")}><Icon name="drop" size={13} />{n(d.weather?.rain_mm, 0)} mm</span>
              <i className={`d-dot ${d.verdict}`} title={t(VERDICT[d.verdict])} />
            </button>
          );
        })}
      </div>
      <p className="d-detail" role="status">
        <b>{dayLabel(day.date, lang, true)}</b>
        {w ? (
          <span>{[kind ? t(`wx_${kind}`) : null, `${t("waves")} ${n(w.max_wave_m)} m`, `${t("wind")} ${n(w.max_wind_ms)} m/s`, w.max_gust_ms === null ? null : `${t("gustWord")} ${n(w.max_gust_ms)} m/s`, w.rain_mm === null ? null : `${t("rainWord")} ${n(w.rain_mm)} mm`].filter(Boolean).join(" · ")}</span>
        ) : <span>{t("noForecast")}</span>}
        {day.heavy_rain && <span className="pill warn">{t("heavyRain")}</span>}
        {day.storm && <span className="pill warn">{t("stormWarn")}</span>}
      </p>
    </>
  );
}

export function Advice({ outlook, day, onDay, origin }: Picked & { origin: Position }) {
  const { t, lang } = useI18n();
  return (
    <>
      <p className="h-hint">{t("habitatNoteWeek")}</p>
      <ul className="d-week">
        {outlook.days.map((d) => {
          const open = d.date === day.date;
          const fish = fishList(fishOf(d), t, outlook.species_names);
          return (
            <li key={d.date} className={`${d.verdict} ${open ? "on" : ""} ${d.date === outlook.best_date ? "best" : ""}`}>
              <button type="button" aria-expanded={open} onClick={() => onDay(d.date)}>
                <span className="d-when">
                  <b>{dayLabel(d.date, lang)}</b>
                  {d.date === outlook.best_date && <em><Icon name="spark" size={12} />{t("bestDay")}</em>}
                </span>
                <span className="d-fish">{d.verdict === "go" ? fish : d.why ? <WhyLine why={d.why} /> : d.blockers[0] ? code(t, "why", d.blockers[0]) : t("noForecast")}</span>
                <span className={`d-verdict ${d.storm && d.verdict === "go" ? "unknown" : d.verdict}`}>{t(d.storm && d.verdict === "go" ? "goStorm" : VERDICT[d.verdict])}</span>
              </button>
              {open && (
                <div className="d-spots">
                  {d.verdict === "go" && <Warnings list={d.warnings} />}
                  {d.verdict !== "go" && (d.why ? <WhyDetails why={d.why} /> : d.blockers.slice(1).map((b) => <p key={b}>{code(t, "why", b)}</p>))}
                  {d.spots.map((s, i) => (
                    <p key={`${s.lat},${s.lon}`}>
                      <b>{t("fishPoint", { n: i + 1 })}</b> {fishList(s.species, t, outlook.species_names)} · {t("spotWhere", { km: num(s.distance_km, lang, 0), dir: compass(compassPoint(bearingDeg(origin.lat, origin.lon, s.lat, s.lon)), t) })}
                      {" · "}{t("spotTrip", { h: num(s.hours_total, lang, 1), l: num(s.fuel_required_l, lang, 0) })}
                      <AddPoint point={s} pack={outlook.pack} />
                    </p>
                  ))}
                </div>
              )}
            </li>
          );
        })}
      </ul>
      <p className="h-hint">{t("weekNote")}</p>
    </>
  );
}

interface RouteProps extends Picked { origin: Position; originName: string; originIsPort: boolean; land: GeoJSON | null; radiusKm: number; onPlan: (date: string) => void }

export function SafeRoute({ outlook, day, onDay, origin, originName, originIsPort, land, radiusKm, onPlan }: RouteProps) {
  const { t, lang } = useI18n();
  const n = (v: number | null | undefined, digits = 1) => (v === null || v === undefined ? "–" : v.toLocaleString(locale(lang), { maximumFractionDigits: digits }));
  const route = day.route;
  if (!route) {
    const best = outlook.days.find((d) => d.date === outlook.best_date);
    return (
      <div className="d-empty">
        <Icon name="shield" size={34} />
        <b>{best ? t("noRouteDay", { d: dayLabel(day.date, lang, true) }) : t("noRouteWeek")}</b>
        <p>{t(best ? "noRouteDayHint" : "noRouteWeekHint")}</p>
        {best && <button type="button" className="h-again" onClick={() => onDay(best.date)}>{t("showBest", { d: dayLabel(best.date, lang) })}<Icon name="arrow" /></button>}
      </div>
    );
  }
  const stats = [
    [t("distance"), `${n(route.distance_nm)} nm (${n(route.distance_nm * NM_KM, 0)} km)`],
    [t("hoursOut"), `${n(route.hours_out)} ${t("hours")}`],
    [t("timeTotal"), `${n(route.hours_total)} ${t("hours")}`],
    [t("fuel"), `${n(route.fuel_required_l, 0)} L`],
    [t("waveMax"), `${n(route.max_wave_m)} m`],
    [t("windMax"), `${n(route.max_wind_ms)} m/s`],
  ];
  const pins = day.spots.map((s, i) => ({ lat: s.lat, lon: s.lon, ok: true, main: i === 0, n: i + 1, label: t("fishPoint", { n: i + 1 }), title: fishList(s.species, t, outlook.species_names) }));
  return (
    <>
      <p className="h-hint"><b>{dayLabel(day.date, lang, true)}</b> · {t("routeFrom", { p: originName })}{route.method === "around_land" ? ` · ${t("routeAround")}` : ""}</p>
      <div className="h-mapbox">
        <HomeMap land={land} center={origin} centerLabel={originName} centerIsPort={originIsPort} radiusKm={radiusKm} radiusText={t("radiusBadge", { r: radiusKm })} pins={pins} route={route.waypoints}
          risks={riskMarks(day.risks, t, lang)} riskText={t("riskLegend")} />
      </div>
      <dl className="d-stats">
        {stats.map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
      </dl>
      {!pins.length && <p className="h-box h-empty"><Icon name="info" /><span>{t("noFishPoints")}</span></p>}
      <p className="h-warn">{t("notNavigation")}</p>
      <button type="button" className="h-again" onClick={() => onPlan(day.date)}>{t("planThisDay")}<Icon name="arrow" /></button>
    </>
  );
}
