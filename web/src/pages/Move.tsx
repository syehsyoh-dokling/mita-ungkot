/* "Pindah Lokasi": from where the boat is now to the next place of the plan, and home from there. */
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { Icon, Screen } from "../brand";
import { bearingDeg, compassPoint, haversineKm, NM_KM } from "../geo";
import { useI18n } from "../i18n";
import { compass, coords, fishList, when } from "../names";
import { amount, clockAt, SeaAlong } from "../PlanParts";
import { keepLand, storedLand } from "../planRoute";
import { Legend, RouteMap } from "../RouteMap";
import { markPoint, nextIndex, setPlan, usePlan } from "../trip";
import { useTrip, type TripRequest } from "../tripplan";
import type { GeoJSON, Position } from "../types";

export function Move() {
  const { t, lang } = useI18n();
  const plan = usePlan();
  const saved = plan.result;
  const target = nextIndex(plan.points);
  const next = target >= 0 ? plan.points[target] : null;
  const home = saved?.request.origin ?? null;
  const single = plan.points.length === 1 && !!next;

  const [fix, setFix] = useState<Position | null>(null);
  const [denied, setDenied] = useState(false);
  /* a new route is asked only after the boat has moved on, not at every GPS tick */
  const [from, setFrom] = useState<{ at: Position; time: string } | null>(null);
  useEffect(() => {
    if (!navigator.geolocation) { setDenied(true); return; }
    const watch = navigator.geolocation.watchPosition(
      (p) => {
        const at = { lat: +p.coords.latitude.toFixed(4), lon: +p.coords.longitude.toFixed(4) };
        setDenied(false);
        setFix(at);
        setFrom((old) => (old && haversineKm(old.at.lat, old.at.lon, at.lat, at.lon) < 2 ? old : { at, time: new Date().toISOString() }));
      },
      (e) => { if (e.code === 1) setDenied(true); },
      { enableHighAccuracy: true, maximumAge: 10_000, timeout: 20_000 },
    );
    return () => navigator.geolocation.clearWatch(watch);
  }, []);

  const [land, setLand] = useState<GeoJSON | null>(() => storedLand(plan.pack));
  useEffect(() => {
    if (plan.pack) api.basemap(plan.pack).then((l) => { setLand(l); keepLand(plan.pack, l); }).catch(() => undefined);
  }, [plan.pack]);

  // the next place first, then home: the first two legs of that answer are what is needed
  const goingHome = !next;
  const request: TripRequest | null = saved && home && from && plan.points.length && !single ? {
    trip: { ...saved.request, origin: from.at, depart_time: from.time, fishing_hours: 0 },
    points: [...(next ? [{ lat: next.lat, lon: next.lon, species: next.species }] : []), { ...home, species: [] }],
    optimize: false,
  } : null;
  const live = useTrip(request, 0);

  if (!plan.points.length) {
    return (
      <Screen title={t("menuMove")}>
        <div className="card tint"><p className="lead">{t("moveNoPlan")}</p><Link to="/missions" className="primary p-button">{t("choosePoint")}</Link></div>
      </Screen>
    );
  }
  if (single) {
    return (
      <Screen title={t("menuMove")}>
        <div className="card tint">
          <p className="lead">{t("moveOnlyOne")}</p>
          <Link to="/missions" className="primary p-button">{t("addPoint")}</Link>
          <Link to="/data" className="secondary p-button">{t("seeOnMap")}</Link>
        </div>
      </Screen>
    );
  }
  if (!saved || !home) {
    return (
      <Screen title={t("menuMove")}>
        <div className="card tint"><p className="lead">{t("moveNoRoute")}</p><Link to="/data" className="primary p-button">{t("seeOnMap")}</Link></div>
      </Screen>
    );
  }

  const goal: Position = next ?? home;
  const goalName = next ? t("pointN", { n: target + 1 }) : t("departPoint");
  const back = !goingHome ? live.data?.legs[1] : undefined;
  const vessel = saved.data.vessel;
  // without a computed route: the straight line, clearly said to be one
  const straightKm = fix ? haversineKm(fix.lat, fix.lon, goal.lat, goal.lon) : null;
  const straightHours = straightKm === null ? null : straightKm / (vessel.speed_kn * NM_KM);
  // very close, both ends snap to the same spot of the water grid: a route shorter than the straight line says nothing
  const water = live.data?.legs[0];
  const leg = water && (straightKm === null || water.distance_km >= straightKm * 0.9) ? water : undefined;
  const km = leg?.distance_km ?? straightKm;
  const hours = leg?.hours ?? straightHours;
  const eta = leg?.arrive ?? (straightHours === null ? null : Date.now() + straightHours * 3600_000);
  const fuel = leg?.fuel_l ?? (straightHours === null ? null : straightHours * vessel.cruise_lph);
  const aheadOn = leg?.waypoints.find((w) => fix && haversineKm(fix.lat, fix.lon, w[0], w[1]) > 0.3);
  const there = straightKm !== null && straightKm < 0.3;
  const heading = fix && !there ? bearingDeg(fix.lat, fix.lon, aheadOn?.[0] ?? goal.lat, aheadOn?.[1] ?? goal.lon) : null;
  const aboard = saved.request.fuel_l ?? vessel.tank_l;
  const need = fuel === null ? null : (fuel + (back?.fuel_l ?? 0)) * 1.25;
  const hazards = live.data?.hazards ?? saved.data.hazards;
  const routes = live.data ? live.data.legs.slice(0, goingHome ? 1 : 2).map((l) => l.waypoints) : saved.data.legs.map((l) => l.waypoints);
  const finished = plan.points.filter((p) => p.state).length;

  return (
    <Screen title={t("menuMove")}>
      <div className="p-grid">
        <div className="p-col">
          <div className="h-card">
            <h3><Icon name={goingHome ? "home" : "fish"} />{goingHome ? t("goHomeTitle") : t("nextTarget", { n: target + 1, total: plan.points.length })}</h3>
            <p className="p-place">
              <b>{next ? fishList(next.species, t) || t("fishingZone") : t("departPoint")}</b>
              <span>{coords(goal, lang)}</span>
            </p>
            {!fix && <p className="h-box" role="status"><Icon name="gps" /><span>{t(denied ? "gpsDenied" : "gpsWaiting")}</span></p>}
            {fix && (
              <>
                <div className="p-big">
                  <div><small>{t("distLabel")}</small><b>{km === null ? "–" : amount(km, lang)}</b> km</div>
                  <div><small>{t("headFirst")}</small><b>{heading === null ? "–" : `${Math.round(heading)}°`}</b> {heading === null ? "" : compass(compassPoint(heading), t)}</div>
                </div>
                <dl className="d-stats">
                  <div><dt>{t("arriveAt")}</dt><dd>{eta === null ? "–" : clockAt(eta, lang, saved.data.timezone)}</dd></div>
                  <div><dt>{t("timeTotal")}</dt><dd>{hours === null ? "–" : `${amount(hours, lang)} ${t("hours")}`}</dd></div>
                  <div><dt>{t("fuelLeg")}</dt><dd>{fuel === null ? "–" : `${amount(fuel, lang)} L`}</dd></div>
                  {!goingHome && <div><dt>{t("fuelHome")}</dt><dd>{back ? `${amount(back.fuel_l, lang)} L` : "–"}</dd></div>}
                </dl>
                {there && <p className="h-hint" role="status">{t("youAreThere")}</p>}
                {live.loading && <p className="h-hint" role="status">{t("routeLoading")}</p>}
                {!!live.error && <p className="h-warn" role="alert">{t("straightOnly")}</p>}
                {need !== null && need > aboard && <p className="h-warn" role="alert">{t("moveFuelShort", { n: amount(need, lang, 0), a: amount(aboard, lang, 0) })}</p>}
                {next && !live.loading && target === plan.points.length - 1 && <p className="h-hint">{t("lastPoint")}</p>}
              </>
            )}
            {next && (
              <div className="h-two">
                <button type="button" className="h-again" onClick={() => markPoint(target, "done")}>{t("arrived")}</button>
                <button type="button" className="secondary" onClick={() => markPoint(target, "skipped")}>{t("skip")}</button>
              </div>
            )}
            {finished > 0 && <button type="button" className="link" onClick={() => setPlan({ points: plan.points.map((p) => ({ lat: p.lat, lon: p.lon, species: p.species })) })}>{t("restart")}</button>}
          </div>
        </div>
        <div className="p-col">
          <div className="h-card">
            <RouteMap land={land} home={home} hazards={hazards} routes={routes} vessel={fix}
              points={plan.points.map((p, i) => ({ lat: p.lat, lon: p.lon, label: String(i + 1), next: i === target, done: !!p.state }))} />
            <Legend hazards={hazards} />
            {!live.data && <p className="h-hint">{t("savedRoute", { when: when(saved.at, lang) })}</p>}
            {live.data && <SeaAlong sea={live.data.sea} />}
            <p className="h-warn">{t("notChart")}</p>
            <p className="h-hint">{goalName} · <Link to="/missions">{t("seeOrder")}</Link></p>
          </div>
        </div>
      </div>
    </Screen>
  );
}
