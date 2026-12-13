/* One predicted fish point: from which landing site, how far, how long, how much fuel, and the sea on the way. */
import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { AddPoint } from "../AddPoint";
import { Icon } from "../brand";
import { useI18n } from "../i18n";
import { coords, errorText, fishList, portName } from "../names";
import { amount, clockAt, SeaAlong } from "../PlanParts";
import { departurePoint, usePlace } from "../place";
import { contains } from "../region";
import { Legend, RouteMap } from "../RouteMap";
import { trip, type Choice } from "../trip";
import { departAt, placeError, requestFor, useTrip } from "./../tripplan";
import type { AdviceBody } from "../types";
import { useBoat } from "../useBoat";
import { haversineKm } from "../geo";

export function PointRoute() {
  const { t, lang } = useI18n();
  const go = useNavigate();
  const [params] = useSearchParams();
  const goal = { lat: Number(params.get("lat")), lon: Number(params.get("lon")) };
  const species = (params.get("fish") ?? "").split(",").filter(Boolean);
  const n = params.get("n") ?? "";
  const valid = Number.isFinite(goal.lat) && Number.isFinite(goal.lon) && Math.abs(goal.lat) <= 90 && Math.abs(goal.lon) <= 180 && params.has("lat");

  // the point's own data region, so the page also works without GPS or from a shared link
  const spot = usePlace(trip.radius, { region: params.get("pack") || undefined });
  const boat = useBoat(spot.ref);
  const [choice, setChoice] = useState<Choice | null>(trip.choice);
  const [changing, setChanging] = useState(false);
  const { from } = departurePoint(spot, choice);
  // landing sites nearest to the point itself (the distance from the phone when GPS is on)
  const ports = spot.ranked.filter((p) => p.id !== "launch")
    .map((p) => ({ ...p, km: p.km ?? haversineKm(goal.lat, goal.lon, p.lat, p.lon) }))
    .sort((a, b) => a.km - b.km).slice(0, 15);
  const picked = choice?.kind === "port" ? spot.ranked.find((p) => p.id === choice.id) : undefined;
  // the start must be a landing site (open water near the phone is not one); without GPS, the one nearest the point
  const start = picked ?? (spot.fix ? from : ports[0]);
  const tpi = start && start.id !== "launch" ? start : undefined;
  const pick = (id: string) => { const c: Choice = { kind: "port", id }; trip.choice = c; setChoice(c); setChanging(false); };

  const ready = valid && !!tpi && !!spot.pack && !!spot.ref && contains(spot.pack, goal);
  const body: AdviceBody | null = ready ? {
    origin: { lat: tpi!.lat, lon: tpi!.lon }, vessel: boat.vessel, boat: boat.specs, fuel_l: boat.fuel,
    fishing_hours: trip.hours, radius_km: trip.radius, pack: spot.pack!.id, lang, depart_time: departAt(trip.day, trip.date, trip.time),
  } : null;
  const computed = useTrip(body ? requestFor(body, [{ ...goal, species }], false) : null);
  const plan = computed.data;
  const leg = plan?.legs[0];
  const back = plan?.legs[plan.legs.length - 1];
  const refused = placeError(computed.error);

  const portPicker = (
    <label className="d-pick">
      <span>{t("pickStartTpi", { n })}</span>
      <select value={tpi && !changing ? tpi.id : ""} onChange={(e) => pick(e.target.value)}>
        <option value="" disabled>{t("chooseTpi")}</option>
        {ports.map((p) => <option key={p.id} value={p.id}>{portName(p, lang)} · {amount(p.km, lang)} km</option>)}
      </select>
    </label>
  );

  return (
    <section className="screen p-screen">
      <button type="button" className="p-back" onClick={() => go(-1)}><Icon name="chevron" size={16} />{t("backToMap")}</button>
      <h2>{t("pointRouteTitle", { n })}</h2>
      {!valid ? (
        <div className="card tint"><p>{t("pointMissing")}</p><Link to="/data" className="primary p-button">{t("backToMap")}</Link></div>
      ) : (
        <div className="p-grid">
          <div className="p-col">
            <div className="h-card p-ends">
              <div>
                <small>{t("startPoint")}</small>
                <b><Icon name="port" size={18} />{tpi ? portName(tpi, lang) : t("notChosen")}</b>
                {tpi && <span>{coords(tpi, lang)}</span>}
                {tpi && !changing && <button type="button" className="h-more" onClick={() => setChanging(true)}>{t("changeStart")}<Icon name="chevron" size={16} /></button>}
              </div>
              <div>
                <small>{t("endPoint")}</small>
                <b><Icon name="fish" size={18} />{t("fishPoint", { n })}</b>
                <span>{fishList(species, t) || t("fishingZone")} · {coords(goal, lang)}</span>
              </div>
              {(!tpi || changing) && portPicker}
              {!spot.ref && !spot.loadError && <p className="muted">{t("loading")}</p>}
              {spot.pack && !contains(spot.pack, goal) && <p className="h-warn">{t("routeOutside")}</p>}
            </div>

            {computed.loading && <div className="d-wait" role="status"><div className="spinner" /><b>{t("checking")}</b></div>}
            {!!computed.error && (
              <div className="h-warn" role="alert">
                {refused?.code === "no_route" ? t("routeNoPath") : errorText(computed.error, t)}
                <button type="button" onClick={computed.retry}>{t("retry")}</button>
              </div>
            )}
            {plan && leg && (
              <div className="h-card">
                <h3><Icon name="navigate" />{t("tripEstimate")}</h3>
                <dl className="d-stats">
                  <div><dt>{t("oneWay")}</dt><dd>{amount(leg.distance_km, lang)} km</dd></div>
                  <div><dt>{t("travelTime")}</dt><dd>{amount(leg.hours, lang)} {t("hours")}</dd></div>
                  <div><dt>{t("departAt")}</dt><dd>{clockAt(leg.depart, lang, plan.timezone)}</dd></div>
                  <div><dt>{t("arriveAt")}</dt><dd>{clockAt(leg.arrive, lang, plan.timezone)}</dd></div>
                  <div><dt>{t("fishingHours")}</dt><dd>{amount(trip.hours, lang)} {t("hours")}</dd></div>
                  <div><dt>{t("returnLeg")}</dt><dd>{back ? `${amount(back.distance_km, lang)} km · ${amount(back.hours, lang)} ${t("hours")}` : "–"}</dd></div>
                  <div><dt>{t("totalDistance")}</dt><dd>{amount(plan.totals.distance_km, lang)} km</dd></div>
                  <div><dt>{t("timeTotal")}</dt><dd>{amount(plan.totals.hours, lang)} {t("hours")}</dd></div>
                  <div><dt>{t("returnAt")}</dt><dd>{clockAt(plan.totals.return_time, lang, plan.timezone)}</dd></div>
                  <div><dt>{t("fuelNeed")}</dt><dd>{amount(plan.totals.fuel_required_l, lang, 0)} L</dd></div>
                </dl>
                <p className={plan.totals.fits_fuel ? "h-hint" : "h-warn"} role="status">
                  {t(plan.totals.fits_fuel ? "fuelFits" : "fuelShortPlan", { a: amount(plan.totals.fuel_aboard_l, lang, 0), l: amount(Math.max(0, plan.totals.fuel_required_l - plan.totals.fuel_aboard_l), lang, 0) })}
                </p>
                <SeaAlong sea={plan.sea} />
              </div>
            )}
          </div>
          <div className="p-col">
            {tpi && (
              <div className="h-card">
                <RouteMap land={spot.land} home={tpi} homeLabel={portName(tpi, lang)} hazards={plan?.hazards}
                  routes={plan ? plan.legs.map((l) => l.waypoints) : [[[tpi.lat, tpi.lon], [goal.lat, goal.lon]]]}
                  points={[{ ...goal, label: n, next: true }]} />
                <Legend hazards={plan?.hazards} />
                <p className="h-warn">{t("notChart")}</p>
              </div>
            )}
            {spot.pack && plan && (
              // adding the point keeps this start, so the plan's route leaves from the same landing site
              <div className="p-actions" onClickCapture={() => { if (tpi) trip.choice = { kind: "port", id: tpi.id }; }}>
                <AddPoint pack={spot.pack.id} point={{ ...goal, species }} />
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
