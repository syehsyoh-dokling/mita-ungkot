/* "Kondisi Laut": every forecast and observed sea figure at the landing site and within 100 km, kept for offline use. */
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { Icon } from "../brand";
import { compassPoint } from "../geo";
import { useI18n } from "../i18n";
import { code, locale, num, portName } from "../names";
import { departurePoint, usePlace } from "../place";
import { trip } from "../trip";
import type { SeaConditions } from "../types";
import { HOME } from "../paths";

const KEY = "mitaungkot.sea";
const RADIUS_KM = 100;
const THUNDER = 95;

const saved = (): SeaConditions | null => {
  try { return JSON.parse(localStorage.getItem(KEY) ?? "null"); } catch { return null; }
};

export function Sea() {
  const { t, lang } = useI18n();
  const go = useNavigate();
  const spot = usePlace(trip.radius);
  const { from, origin } = departurePoint(spot, trip.choice);
  const [data, setData] = useState<SeaConditions | null>(saved);
  const [error, setError] = useState(false);
  const [day, setDay] = useState(0);
  const place = from ? portName(from, lang) : t("myPosition");
  const pack = spot.pack?.id;

  useEffect(() => {
    if (!origin || !pack) return;
    let live = true;
    api.conditions(pack, origin.lat, origin.lon, RADIUS_KM)
      .then((d) => { if (!live) return; setData(d); setError(false); try { localStorage.setItem(KEY, JSON.stringify({ ...d, place })); } catch { /* storage full */ } })
      .catch(() => live && setError(true));
    return () => { live = false; };
  }, [origin?.lat, origin?.lon, pack]); // eslint-disable-line react-hooks/exhaustive-deps

  const n = (v: number | null | undefined, d = 1) => (v === null || v === undefined ? "—" : num(v, lang, d));
  const dir = (deg: number | null | undefined) => (deg === null || deg === undefined ? "" : code(t, "dirl", compassPoint(deg)));
  const time = (iso: string) => new Date(iso).toLocaleTimeString(locale(lang), { hour: "2-digit", minute: "2-digit" });
  const today = new Date().toLocaleDateString("en-CA"); // YYYY-MM-DD in the phone's own time zone
  const old = !!data && Date.now() - new Date(data.generated_at).getTime() > 3 * 3600_000; // a copy older than one forecast step
  const date = (iso: string, long = false) => new Date(`${iso}T12:00:00`).toLocaleDateString(locale(lang), long ? { weekday: "long", day: "numeric", month: "long" } : { weekday: "short", day: "numeric" });
  const shownPlace = data && !origin ? (data as SeaConditions & { place?: string }).place ?? place : place;

  if (!data) {
    return (
      <section className="screen s-sea">
        <h2><Icon name="waves" />{t("seaTitle")}</h2>
        <div className="card tint"><p>{error ? t("seaOfflineNone") : origin ? t("loading") : t("seaNeedStart")}</p>
          {!origin && <button type="button" className="primary" onClick={() => go(HOME)}>{t("chooseTpi")}</button>}</div>
      </section>
    );
  }
  const d = data.days[Math.min(day, data.days.length - 1)];
  const hours = data.hours.filter((h) => d && h.time.slice(0, 10) === d.date);
  const area = d?.area ?? {};
  const here = d?.here ?? {};
  const tile = (icon: string, label: string, value: string, sub?: string, warn?: boolean) => (
    <div className={`s-tile ${warn ? "warn" : ""}`}><Icon name={icon as never} size={22} /><small>{label}</small><b>{value}</b>{sub && <span>{sub}</span>}</div>
  );
  const worst = (key: keyof typeof area, label: string, unit: string, digits = 1) => {
    const w = area[key];
    return w ? <li key={key}><span>{label}</span><b>{n(w.value, digits)} {unit}</b><small>{t("seaWhere", { km: n(w.km, 0), dir: dir(w.bearing) })}</small></li> : null;
  };
  const firstHour = hours[0] ?? data.hours[0];

  return (
    <section className="screen s-sea">
      <div className="s-head">
        <h2><Icon name="waves" />{t("seaTitle")}</h2>
        <p className="muted small">{t("seaLead", { p: shownPlace, r: RADIUS_KM })}</p>
        {(error || old) && <p className="p-offline"><Icon name="wifioff" size={16} />{t("seaSavedCopy", { at: new Date(data.generated_at).toLocaleString(locale(lang)) })}</p>}
      </div>

      <div className="w-strip" role="tablist">
        {data.days.map((x, i) => (
          <button key={x.date} type="button" role="tab" aria-selected={i === day} className={`w-day ${i === day ? "on" : ""}`} onClick={() => setDay(i)}>
            <small>{x.date === today ? t("dayToday") : date(x.date)}</small>
            <b>{n(x.here.wave_height, 1)}<em>m</em></b>
            {x.thunder_here ? <Icon name="storm" size={16} /> : <Icon name="waves" size={16} />}
          </button>
        ))}
      </div>

      {d && (
        <>
          <h3 className="s-sub">{t("seaAtStart", { p: shownPlace })} · {date(d.date, true)}</h3>
          <div className="s-tiles">
            {tile("waves", t("waves"), `${n(here.wave_height, 2)} m`, firstHour ? t("seaWaveSub", { d: dir(firstHour.wave_direction), p: n(firstHour.wave_period, 0) }) : undefined)}
            {tile("wind", t("wind"), `${n(here.wind_speed)} m/s`, firstHour ? t("seaFrom", { d: dir(firstHour.wind_direction) }) : undefined)}
            {tile("wind", t("gustWord"), `${n(here.wind_gust)} m/s`)}
            {tile("navigate", t("seaCurrent"), `${n(here.current_ms, 2)} m/s`, firstHour?.current_toward != null ? t("seaToward", { d: dir(firstHour.current_toward) }) : undefined, (here.current_ms ?? 0) >= 0.5)}
            {tile("rain", t("rainWord"), `${n(here.rain)} mm`)}
            {tile("storm", t("seaThunder"), d.thunder_here ? t("seaThunderYes") : t("seaThunderNo"), undefined, d.thunder_here)}
          </div>

          <h3 className="s-sub">{t("seaAreaTitle", { r: RADIUS_KM })}</h3>
          <ul className="s-area">
            {worst("wave_height", t("seaMaxWave"), "m", 2)}
            {worst("wind_speed", t("seaMaxWind"), "m/s")}
            {worst("wind_gust", t("seaMaxGust"), "m/s")}
            {worst("current_ms", t("seaMaxCurrent"), "m/s", 2)}
            {worst("rain", t("seaMaxRain"), "mm")}
            <li><span>{t("seaThunder")}</span><b>{d.thunder_cells ? t("seaThunderCells", { n: d.thunder_cells }) : t("seaThunderNo")}</b>
              {area.weather_code && (area.weather_code.value ?? 0) >= THUNDER && <small>{t("seaWhere", { km: n(area.weather_code.km, 0), dir: dir(area.weather_code.bearing) })}</small>}</li>
          </ul>

          <h3 className="s-sub">{t("seaHourly")}</h3>
          <div className="s-table" role="region" tabIndex={0}>
            <table>
              <thead><tr><th>{t("seaHour")}</th><th>{t("waves")}</th><th>{t("wind")}</th><th>{t("gustWord")}</th><th>{t("seaCurrent")}</th><th>{t("rainWord")}</th><th /></tr></thead>
              <tbody>
                {hours.map((h) => (
                  <tr key={h.time}>
                    <td>{time(h.time)}</td>
                    <td>{n(h.wave_height, 1)} m</td>
                    <td>{n(h.wind_speed)} <small>{code(t, "dir", compassPoint(h.wind_direction ?? 0))}</small></td>
                    <td>{n(h.wind_gust)}</td>
                    <td>{n(h.current_ms, 2)}</td>
                    <td>{n(h.rain)}</td>
                    <td>{(h.weather_code ?? 0) >= THUNDER ? <Icon name="storm" size={16} /> : (h.rain ?? 0) > 0.5 ? <Icon name="rain" size={16} /> : null}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="muted small">{t("seaUnits")}</p>
        </>
      )}

      <h3 className="s-sub">{t("seaObserved")}</h3>
      <div className="s-tiles">
        {tile("sun", t("seaSst"), data.observed.sst_c ? `${n(data.observed.sst_c.value)} °C` : "—", data.observed.sst_c ? t("seaObservedAt", { d: new Date(data.observed.sst_c.time).toLocaleDateString(locale(lang), { day: "numeric", month: "short" }) }) : undefined)}
        {tile("drop", t("seaChl"), data.observed.chlorophyll_mg_m3 ? `${n(data.observed.chlorophyll_mg_m3.value, 2)} mg/m³` : "—", data.observed.chlorophyll_mg_m3 ? t("seaObservedAt", { d: new Date(data.observed.chlorophyll_mg_m3.time).toLocaleDateString(locale(lang), { day: "numeric", month: "short" }) }) : t("seaNoChl"))}
        {tile("waves", t("seaSla"), data.observed.sea_level_m ? `${n((data.observed.sea_level_m.value ?? 0) * 100, 0)} cm` : "—", data.observed.sea_level_m ? t("seaObservedAt", { d: new Date(data.observed.sea_level_m.time).toLocaleDateString(locale(lang), { day: "numeric", month: "short" }) }) : undefined)}
      </div>
      <p className="muted small">{t("seaSources")}</p>
    </section>
  );
}
