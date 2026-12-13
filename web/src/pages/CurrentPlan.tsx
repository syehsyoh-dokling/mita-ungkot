/* The plan in hand: its places in visiting order, the legs between them, and ways to add more. */
import { useState } from "react";
import { Link } from "react-router-dom";
import { AddPoint } from "../AddPoint";
import { Icon } from "../brand";
import { FuelCard } from "../FuelCard";
import { dayLabel } from "../dash/format";
import { useI18n } from "../i18n";
import { coords, fishList, fishName } from "../names";
import { useOutlook } from "../outlook";
import { amount, clockAt, Departure, RouteState, SeaAlong } from "../PlanParts";
import { usePlanRoute } from "../planRoute";
import { contains } from "../region";
import { useSession } from "../state";
import { addPoint, emptyPlan, MAX_POINTS, movePoint, places, removePoint, setPlan, trip, type Added } from "../trip";

type Source = "advice" | "search" | "manual" | null;

export function CurrentPlanSection() {
  const { t, lang } = useI18n();
  const { last } = useSession();
  const current = usePlanRoute(lang);
  const { plan, spot, route, body, boat } = current;
  const [source, setSource] = useState<Source>(null);
  const [typed, setTyped] = useState({ lat: "", lon: "" });
  const [fish, setFish] = useState<string[]>([]);
  const [refused, setRefused] = useState<Added | "outside" | null>(null);
  // the same question the home screen asks, so its answer is reused
  const week = useOutlook(source === "advice" && body ? {
    origin: body.origin, vessel: body.vessel, boat: body.boat, fuel_l: body.fuel_l, species: trip.species.length ? trip.species : undefined,
    fishing_hours: body.fishing_hours, radius_km: trip.radius, pack: body.pack, lang,
  } : null);
  const found = places(last?.outcome.evidence.candidates.filter((c) => c.feasible) ?? []);
  const foundPack = last?.request.pack ?? last?.outcome.pack ?? "";
  const point = typed.lat.trim() && typed.lon.trim() && Math.abs(+typed.lat) <= 90 && Math.abs(+typed.lon) <= 180 ? { lat: +typed.lat, lon: +typed.lon } : null;
  const homeName = t("departPoint");
  const name = (i: number) => (i < 0 ? homeName : t("pointN", { n: i + 1 }));
  const full = plan.points.length >= MAX_POINTS;

  const addTyped = (e: React.FormEvent) => {
    e.preventDefault();
    if (!point || !spot.pack) return;
    if (!contains(spot.pack, point)) { setRefused("outside"); return; }
    const result = addPoint({ ...point, species: fish }, spot.pack.id);
    setRefused(result === "added" ? null : result);
    if (result === "added") { setTyped({ lat: "", lon: "" }); setFish([]); }
  };

  return (
    <div className="p-screen" id="current">
      <h2>{t("planTitle")}</h2>
      {!plan.points.length && <p className="lead">{t("noPlan")}</p>}

      {plan.points.length > 0 && (
        <div className="h-card">
          <h3><Icon name="port" />{t("departure")}</h3>
          <Departure route={current} />
        </div>
      )}
      {plan.points.length > 0 && <RouteState route={current} />}

      {plan.points.length > 0 && (
        <ol className="p-list">
          {plan.points.map((p, i) => {
            const leg = route?.legs[i];
            return (
              <li key={`${p.lat},${p.lon}`} className={`h-card ${p.state ?? ""}`}>
                {leg && <p className="p-leg"><Icon name="navigate" size={15} />{t("legLine", { a: name(leg.from), km: amount(leg.distance_km, lang), h: amount(leg.hours, lang), l: amount(leg.fuel_l, lang) })}</p>}
                <div className="p-point">
                  <span className="p-number">{i + 1}</span>
                  <div>
                    <b>{fishList(p.species, t) || t("fishingZone")}</b>
                    <span>{coords(p, lang)}</span>
                    {leg && <span>{t("arriveLeave", { a: clockAt(leg.arrive, lang, route!.timezone), b: leg.leave ? clockAt(leg.leave, lang, route!.timezone) : "–" })}</span>}
                    {p.state && <span className="pill teal">{t(p.state === "done" ? "stateDone" : "stateSkipped")}</span>}
                  </div>
                </div>
                <div className="p-tools">
                  <button type="button" disabled={i === 0} onClick={() => movePoint(i, -1)} aria-label={t("moveUp", { n: i + 1 })}><Icon name="chevron" className="p-up" /></button>
                  <button type="button" disabled={i === plan.points.length - 1} onClick={() => movePoint(i, 1)} aria-label={t("moveDown", { n: i + 1 })}><Icon name="chevron" className="p-down" /></button>
                  <button type="button" className="p-remove" onClick={() => removePoint(i)}>{t("delete")}</button>
                </div>
              </li>
            );
          })}
        </ol>
      )}

      {/* the fuel on board is compared with what the whole planned trip needs */}
      {boat.boat && boat.fuel !== undefined && (
        <FuelCard boat={boat.boat} fuel={boat.fuel} hours={trip.hours} radiusKm={trip.radius} onFuel={boat.setFuel} />
      )}

      {route && (
        <div className="h-card">
          <h3><Icon name="note" />{t("totals")}</h3>
          <p className="p-leg"><Icon name="navigate" size={15} />{t("legHome", { km: amount(route.legs[route.legs.length - 1].distance_km, lang), l: amount(route.legs[route.legs.length - 1].fuel_l, lang) })}</p>
          <dl className="d-stats">
            <div><dt>{t("totalDistance")}</dt><dd>{amount(route.totals.distance_km, lang)} km</dd></div>
            <div><dt>{t("timeTotal")}</dt><dd>{amount(route.totals.hours, lang)} {t("hours")}</dd></div>
            <div><dt>{t("returnAt")}</dt><dd>{clockAt(route.totals.return_time, lang, route.timezone)}</dd></div>
            <div><dt>{t("fuelNeed")}</dt><dd>{amount(route.totals.fuel_required_l, lang, 0)} L</dd></div>
          </dl>
          <p className={route.totals.fits_fuel ? "h-hint" : "h-warn"} role="status">
            {t(route.totals.fits_fuel ? "fuelFits" : "fuelShortPlan", { a: amount(route.totals.fuel_aboard_l, lang, 0), l: amount(Math.max(0, route.totals.fuel_required_l - route.totals.fuel_aboard_l), lang, 0) })}
          </p>
          <SeaAlong sea={route.sea} />
          <Link to="/data" className="primary p-button"><Icon name="map" size={18} />{t("seeOnMap")}</Link>
          <Link to="/move" className="secondary p-button"><Icon name="navigate" size={18} />{t("menuMove")}</Link>
          <Link to="/gear" className="secondary p-button"><Icon name="check" size={18} />{t("menuGear")}</Link>
        </div>
      )}
      {plan.points.length > 1 && plan.byHand && <button type="button" className="secondary" onClick={() => setPlan({ ordered: false, byHand: false, result: null })}><Icon name="sync" size={18} />{t("autoOrder")}</button>}
      {plan.points.length > 0 && <button type="button" className="link" onClick={() => setPlan(emptyPlan())}>{t("clearPlan")}</button>}

      <div className="h-card">
        <h3><Icon name="pin" />{t("addPoint")}</h3>
        {full ? <p className="h-hint">{t("planFull")}</p> : (
          <>
            <div className="p-sources" role="group" aria-label={t("addPoint")}>
              {([["advice", "fromAdvice"], ["search", "fromSearch"], ["manual", "fromManual"]] as const).map(([id, label]) => (
                <button key={id} type="button" className={source === id ? "on" : ""} aria-expanded={source === id} onClick={() => { setSource(source === id ? null : id); setRefused(null); }}>{t(label)}</button>
              ))}
            </div>

            {source === "advice" && (
              <>
                {!body && <p className="h-hint">{t("needOrigin")}</p>}
                {!plan.points.length && body && <Departure route={current} />}
                {week.loading && <p className="h-hint" role="status"><span className="spinner d-spin" />{t("weekLoading")}</p>}
                {!!week.error && <p className="h-warn">{t("noteApi")} <button type="button" onClick={week.retry}>{t("retry")}</button></p>}
                {week.data && !week.data.days.some((d) => d.spots.length) && <p className="h-hint">{t("noRouteWeek")}</p>}
                {week.data?.days.filter((d) => d.spots.length).map((d) => (
                  <details key={d.date} className="p-day" open={d.date === week.data!.best_date}>
                    <summary><b>{dayLabel(d.date, lang, true)}</b>{d.date === week.data!.best_date && <span className="pill teal">{t("bestDay")}</span>}</summary>
                    {d.spots.map((s) => (
                      <div className="p-pick" key={`${s.lat},${s.lon}`}>
                        <span><b>{fishList(s.species, t, week.data!.species_names)}</b><small>{amount(s.distance_km, lang, 0)} km · {coords(s, lang)}</small></span>
                        <AddPoint point={s} pack={week.data!.pack} />
                      </div>
                    ))}
                  </details>
                ))}
              </>
            )}

            {source === "search" && (
              found.length ? found.slice(0, 10).map((c) => (
                <div className="p-pick" key={`${c.lat},${c.lon}`}>
                  <span><b>{fishList(c.species, t, last!.outcome.evidence.species_names)}</b><small>{coords(c, lang)}</small></span>
                  <AddPoint point={c} pack={foundPack} />
                </div>
              )) : <><p className="h-hint">{t("noSearch")}</p><Link to="/search" className="secondary p-button">{t("actFind")}</Link></>
            )}

            {source === "manual" && (
              <form onSubmit={addTyped} className="p-form">
                <div className="h-two">
                  <label>{t("lat")}<input type="number" step="any" min={-90} max={90} required value={typed.lat} onChange={(e) => setTyped({ ...typed, lat: e.target.value })} /></label>
                  <label>{t("lon")}<input type="number" step="any" min={-180} max={180} required value={typed.lon} onChange={(e) => setTyped({ ...typed, lon: e.target.value })} /></label>
                </div>
                <fieldset><legend>{t("targetFish")}</legend>
                  <div className="chips">
                    {(spot.ref?.species ?? []).map((s) => (
                      <button key={s.id} type="button" className={`chip pick ${fish.includes(s.id) ? "on" : ""}`} aria-pressed={fish.includes(s.id)}
                        onClick={() => setFish(fish.includes(s.id) ? fish.filter((x) => x !== s.id) : [...fish, s.id])}>
                        {fishName(s.id, t, lang === "id" ? s.name_id : s.name_en)}
                      </button>
                    ))}
                  </div>
                </fieldset>
                <button className="h-again" disabled={!point || !spot.pack}>{t("addToPlan")}</button>
                {refused && <p className="h-warn" role="alert">{t(refused === "outside" ? "pointOutsideRegion" : refused === "exists" ? "inPlan" : refused === "full" ? "planFull" : "planOtherRegion")}</p>}
              </form>
            )}
          </>
        )}
        <p className="h-hint">{t("planLocal")}</p>
      </div>
    </div>
  );
}
