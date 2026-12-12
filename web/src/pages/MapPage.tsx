/* "Peta": from the departure point to the first fishing place, with the arrival time and what to keep out of. */
import { useState } from "react";
import { Link } from "react-router-dom";
import { Icon } from "../brand";
import { useI18n } from "../i18n";
import { coords, fishList, portName, when } from "../names";
import { amount, clockAt, Departure, RouteState, SeaAlong } from "../PlanParts";
import { storedLand, usePlanRoute } from "../planRoute";
import { samePlace } from "../trip";
import { Legend, RouteMap } from "../RouteMap";
import { DataLayers } from "./Data";

export function MapPage() {
  const { t, lang } = useI18n();
  const current = usePlanRoute(lang);
  const { plan, spot, from, route } = current;
  const [layers, setLayers] = useState(false);
  const leg = route?.legs[0];
  const first = leg ? plan.points[leg.to] : plan.points[0];
  const homeName = from ? portName(from, lang) : t(spot.fix && current.origin && samePlace(spot.fix, current.origin) ? "myPosition" : "departPoint");
  const origin = route?.origin ?? current.origin;
  const land = spot.pack?.id === plan.pack ? spot.land : storedLand(plan.pack);

  return (
    <section className="screen p-screen">
      <h2>{t("tripMapTitle")}</h2>
      {!plan.points.length ? (
        <div className="card tint">
          <p className="lead">{t("noPlanMap")}</p>
          <Link to="/missions" className="primary p-button">{t("choosePoint")}</Link>
          <Link to="/search" className="secondary p-button">{t("actFind")}</Link>
        </div>
      ) : (
        <div className="p-grid">
          <div className="p-col">
            <div className="h-card">
              <h3><Icon name="port" />{t("departure")}</h3>
              <Departure route={current} />
            </div>
            <RouteState route={current} />
            {route && leg && first && (
              <div className="h-card">
                <h3><Icon name="fish" />{t("firstPoint")}</h3>
                <p className="p-place"><b>{fishList(first.species, t) || t("fishingZone")}</b><span>{coords(first, lang)}</span></p>
                <dl className="d-stats">
                  <div><dt>{t("distance")}</dt><dd>{amount(leg.distance_km, lang)} km</dd></div>
                  <div><dt>{t("arriveAt")}</dt><dd>{clockAt(leg.arrive, lang, route.timezone)}</dd></div>
                  <div><dt>{t("departAt")}</dt><dd>{clockAt(leg.depart, lang, route.timezone)}</dd></div>
                  <div><dt>{t("timeTotal")}</dt><dd>{amount(leg.hours, lang)} {t("hours")}</dd></div>
                </dl>
                {plan.points.length > 1 && <p className="h-hint">{t("morePoints", { n: plan.points.length - 1 })} <Link to="/missions">{t("seeOrder")}</Link></p>}
              </div>
            )}
          </div>
          <div className="p-col">
            {origin && (
              <div className="h-card">
                <RouteMap land={land} home={origin} homeLabel={homeName} hazards={route?.hazards} routes={route?.legs.map((l) => l.waypoints) ?? []}
                  points={plan.points.map((p, i) => ({ lat: p.lat, lon: p.lon, label: String(i + 1), next: i === leg?.to, done: !!p.state }))} />
                <Legend hazards={route?.hazards} />
                {current.savedAt && <p className="h-hint">{t("savedRoute", { when: when(current.savedAt, lang) })}</p>}
                {route && <SeaAlong sea={route.sea} />}
                <p className="h-warn">{t("notChart")}</p>
              </div>
            )}
            {route && <Link to="/move" className="primary p-button"><Icon name="navigate" size={18} />{t("menuMove")}</Link>}
          </div>
        </div>
      )}
      <details className="p-layers" onToggle={(e) => setLayers((e.target as HTMLDetailsElement).open)}>
        <summary><Icon name="layers" size={18} />{t("layersTitle")}</summary>
        {layers && <DataLayers />}
      </details>
    </section>
  );
}
