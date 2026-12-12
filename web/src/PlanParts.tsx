/* Pieces the Map and Plans screens share: departure choice, why there is no route, the sea along it. */
import { dateOf, openHours } from "./departure";
import { Icon } from "./brand";
import { useI18n } from "./i18n";
import { code, errorText, locale, portName } from "./names";
import type { usePlanRoute } from "./planRoute";
import { setPlan } from "./trip";
import { placeError } from "./tripplan";
import type { Lang, TripPlan } from "./types";

type Route = ReturnType<typeof usePlanRoute>;

export const clockAt = (iso: string | number, lang: Lang, timeZone?: string) =>
  new Date(iso).toLocaleString(locale(lang), { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit", timeZone: timeZone && timeZone !== "UTC" ? timeZone : undefined });
export const amount = (v: number, lang: Lang, digits = 1) => v.toLocaleString(locale(lang), { maximumFractionDigits: digits });

export function Departure({ route }: { route: Route }) {
  const { t, lang } = useI18n();
  const { plan, spot, from, me } = route;
  const date = dateOf(plan.day, plan.date);
  return (
    <div className="p-depart">
      <label>
        <span>{t("departFrom")}</span>
        <select value={from ? from.id : "me"} onChange={(e) => setPlan({ from: e.target.value === "me" ? (me ? { kind: "custom", ...me } : null) : { kind: "port", id: e.target.value } })}>
          {!from && !spot.fix && <option value="me">{t("chosenPoint")}</option>}
          {spot.fix && <option value="me">{t("myPosition")}</option>}
          {spot.ranked.map((p) => <option key={p.id} value={p.id}>{portName(p, lang)}{p.km === null ? "" : ` · ${amount(p.km, lang)} km`}</option>)}
        </select>
      </label>
      {!spot.fix && (
        <button type="button" className="secondary" onClick={() => spot.startGps(true)} disabled={spot.gps === "wait"}>
          <Icon name="gps" size={18} />{t(spot.gps === "wait" ? "gpsWaiting" : "useGpsPhone")}
        </button>
      )}
      {spot.gps === "denied" && !spot.fix && <p className="h-hint">{t("gpsDenied")}</p>}
      <div className="h-two">
        <label>
          <span>{t("departPlan")}</span>
          <input type="date" value={date < dateOf("today", "") ? dateOf("today", "") : date} min={dateOf("today", "")} onChange={(e) => setPlan({ day: "date", date: e.target.value, time: "auto" })} />
        </label>
        <label>
          <span>{t("departAt")}</span>
          <select value={plan.time} onChange={(e) => setPlan({ time: e.target.value })}>
            <option value="auto">{t(date === dateOf("today", "") ? "departSoon" : "departDawn")}</option>
            {openHours(date).map((h) => <option key={h} value={String(h)}>{String(h).padStart(2, "0")}:00</option>)}
          </select>
        </label>
      </div>
    </div>
  );
}

/** Says why the route is not (yet) there. */
export function RouteState({ route }: { route: Route }) {
  const { t } = useI18n();
  const refused = placeError(route.error);
  if (route.loading) return <p className="h-box" role="status"><span className="spinner d-spin" />{t("routeLoading")}</p>;
  if (route.error) {
    return (
      <div className="h-box bad" role="alert">
        <Icon name="warn" />
        <div>
          <b>{refused ? t(refused.code === "no_route" ? (refused.point < 0 ? "originNoRoute" : "pointNoRoute") : (refused.point < 0 ? "originOutside" : "pointOutside"), { n: refused.point + 1 }) : errorText(route.error, t)}</b>
          {route.savedAt && <p>{t("usingSaved")}</p>}
          {!refused && <button type="button" className="h-again" onClick={route.retry}>{t("retry")}</button>}
        </div>
      </div>
    );
  }
  if (route.route) return null;
  if (route.spot.loadError) return <div className="h-warn">{t("noteApi")} <button type="button" onClick={route.spot.retry}>{t("retry")}</button></div>;
  return <p className="h-box"><Icon name="pin" /><span>{t(!route.origin ? (route.spot.gps === "wait" ? "gpsWaiting" : "needOrigin") : "weekPreparing")}</span></p>;
}

export function SeaAlong({ sea }: { sea: TripPlan["sea"] }) {
  const { t, lang } = useI18n();
  const figures = [
    sea.max_wave_m === undefined ? null : `${t("waves")} ${amount(sea.max_wave_m, lang)} m`,
    sea.max_wind_ms === undefined ? null : `${t("wind")} ${amount(sea.max_wind_ms, lang)} m/s`,
  ].filter(Boolean).join(" · ");
  return (
    <p className={sea.status === "unsafe" ? "h-box bad" : "h-box"} role={sea.status === "unsafe" ? "alert" : undefined}>
      <Icon name={sea.status === "ok" ? "check" : "warn"} />
      <span>
        <b>{t(sea.status === "ok" ? "seaOk" : sea.status === "unsafe" ? "seaUnsafe" : "seaUnknown")}</b>
        {figures && <> {figures}</>}
        {sea.status !== "ok" && sea.reasons?.length ? <> · {sea.reasons.map((r) => code(t, "np", r)).join(", ")}</> : null}
      </span>
    </p>
  );
}
