/* "Peta": the chosen target locations first; one tap shows the sea route to that target, like road directions on land. */
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../api";
import { Icon } from "../brand";
import { dateOf } from "../departure";
import { useI18n } from "../i18n";
import { coords, errorText, fishList, portName, when } from "../names";
import { amount, clockAt, Departure, RouteState, SeaAlong } from "../PlanParts";
import { storedLand, usePlanRoute } from "../planRoute";
import { FishPoints, fishPlaces } from "../PointLists";
import { useSession } from "../state";
import { samePlace, setPlan, trip } from "../trip";
import { haversineKm } from "../geo";
import { PORT_REACH_KM } from "../place";
import { contains } from "../region";
import { Legend, RouteMap } from "../RouteMap";
import type { Evidence, Outcome } from "../types";
import { DataLayers } from "./Data";

export function MapPage() {
  const { t, lang } = useI18n();
  const current = usePlanRoute(lang);
  const { plan, spot, from, route, body } = current;
  const [layers, setLayers] = useState(false);
  const { online } = useSession();
  // the phone can say "online" while nothing gets through: a request that cannot reach the server also means offline
  const offline = !online || (current.error instanceof ApiError && current.error.status === 0);
  // the connection came back: compute the route again so the page leaves offline mode by itself
  useEffect(() => { if (online && current.error instanceof ApiError && current.error.status === 0) current.retry(); }, [online]); // eslint-disable-line react-hooks/exhaustive-deps
  const [picked, setPicked] = useState(0);
  const [fishOpen, setFishOpen] = useState(false);
  const [fishPick, setFishPick] = useState<number | null>(null);
  const [leg, setLeg] = useState<{ key: string; waypoints: [number, number][]; km: number; around: boolean } | { key: string; error: unknown } | null>(null);
  const [fish, setFish] = useState<{ evidence: Evidence | null; error: unknown; loading: boolean }>({ evidence: null, error: null, loading: false });
  const homeName = from ? portName(from, lang) : t(spot.fix && current.origin && samePlace(spot.fix, current.origin) ? "myPosition" : "departPoint");
  const origin = route?.origin ?? current.origin;
  const land = !plan.points.length || spot.pack?.id === plan.pack ? spot.land : storedLand(plan.pack);
  const targets = plan.points;
  const chosen = Math.min(picked, Math.max(0, targets.length - 1));
  // the plan's date when one was picked, otherwise today
  const day = plan.day === "today" || plan.day === "tomorrow" || plan.date ? dateOf(plan.day, plan.date) : dateOf("today", "");

  // the legs are in visiting order: leg k ends at target k, the last one goes home
  const legsTo = (i: number) => route?.legs.slice(0, i + 1) ?? [];
  const lineTo = (i: number): [number, number][][] => {
    const legs = legsTo(i);
    if (legs.length === i + 1) return legs.map((l) => l.waypoints);
    return origin ? [[[origin.lat, origin.lon], [targets[i].lat, targets[i].lon]]] : []; // not computed yet: a straight hint
  };
  const sum = (i: number, f: (l: NonNullable<typeof route>["legs"][number]) => number) => legsTo(i).reduce((s, l) => s + f(l), 0);

  // the fish places are searched around the fisher (GPS) so they stay put when another landing site is chosen
  const fishAt = body ? { ...body, origin: current.me && spot.pack && contains(spot.pack, current.me) ? current.me : body.origin } : null;
  const fishKey = fishAt ? JSON.stringify([fishAt.origin, fishAt.pack, fishAt.radius_km, fishAt.vessel, fishAt.depart_time]) : "";
  useEffect(() => {
    if (!fishOpen || !fishAt) return;
    let live = true;
    setFish({ evidence: null, error: null, loading: true });
    // the engine numbers alone (about a second): every predicted place in the radius, each with its own trip check
    api.evidence(fishAt!).then((evidence) => live && setFish({ evidence, error: null, loading: false }), (error) => live && setFish({ evidence: null, error, loading: false }));
    return () => { live = false; };
  }, [fishOpen, fishKey]); // eslint-disable-line react-hooks/exhaustive-deps

  const tpi = from && from.id !== "launch" ? from : undefined;
  const fromId = tpi?.id;
  useEffect(() => {
    if (fishPick === null || !fromId || !fish.evidence || !origin || !spot.pack || !tpi) return;
    const goal = fishPlaces(fish.evidence, origin)[fishPick];
    if (!goal) return;
    const k = `${fromId}>${goal.lat},${goal.lon}`;
    if (leg?.key === k) return;
    let live = true;
    api.seaRoute(spot.pack.id, { lat: tpi.lat, lon: tpi.lon }, { lat: goal.lat, lon: goal.lon }).then(
      (r) => live && setLeg({ key: k, waypoints: r.waypoints, km: r.distance_nm * 1.852, around: r.method === "around_land" }),
      (error) => live && setLeg({ key: k, error }),
    );
    return () => { live = false; };
  }, [fromId, fishPick, fish.evidence]); // eslint-disable-line react-hooks/exhaustive-deps

  const fishPanel = (
    <>
      <button type="button" className={fishOpen ? "secondary p-button" : "primary p-button"} aria-expanded={fishOpen} disabled={offline && !fishOpen} onClick={() => setFishOpen(!fishOpen)}>
        <Icon name="fish" size={18} />{t(fishOpen ? "hideFishPoints" : "showFishPoints")}
      </button>
      {fishOpen && (
        <div className="p-fish">
          <p className="h-hint">{t("fishForDay", { d: new Date(`${day}T12:00:00`).toLocaleDateString(lang === "id" ? "id-ID" : "en-GB", { weekday: "long", day: "numeric", month: "long" }) })}</p>
          {!body && (
            <div className="h-box">
              <Icon name="pin" />
              <div>
                <span>{t(spot.gps === "denied" ? "gpsDenied" : "mapNeedsPosition")}</span>
                <button type="button" className="d-gps" onClick={() => spot.startGps(true)} disabled={spot.gps === "wait"}><Icon name="gps" />{t(spot.gps === "wait" ? "gpsWaiting" : "useGpsPhone")}</button>
                <Link to="/search">{t("actFind")}</Link>
              </div>
            </div>
          )}
          {fish.loading && <div className="d-wait" role="status"><div className="spinner" /><b>{t("checking")}</b></div>}
          {!!fish.error && <div className="h-warn" role="alert">{errorText(fish.error, t)}</div>}
          {fish.evidence && origin && (
            <>
              {(() => {
                // the landing site with the shortest average run to the predicted places (those fit for today first)
                const places = fishPlaces(fish.evidence, origin);
                const aim = places.some((c) => c.feasible) ? places.filter((c) => c.feasible) : places;
                // a small boat leaves from close to home: only landing sites within PORT_REACH_KM of the fisher
                const home = current.me ?? origin;
                const reach = Math.min(trip.radius, PORT_REACH_KM);
                const best = aim.length ? spot.ranked
                  .filter((p) => p.id !== "launch" && haversineKm(home.lat, home.lon, p.lat, p.lon) <= reach)
                  .map((p) => ({ p, avg: aim.reduce((s, c) => s + haversineKm(p.lat, p.lon, c.lat, c.lon), 0) / aim.length }))
                  .sort((a, b) => a.avg - b.avg)[0] : undefined;
                if (!best) return null;
                const already = from?.id === best.p.id;
                return (
                  <div className="h-box p-bestport">
                    <Icon name="port" />
                    <div>
                      <b>{t("bestPort", { p: portName(best.p, lang) })}</b>
                      <p>{t("bestPortWhy", { km: amount(best.avg, lang, 0), n: aim.length, r: reach })}</p>
                      {already ? <small>{t("bestPortUsed")}</small> : (
                        <button type="button" className="h-again" onClick={() => { const c = { kind: "port" as const, id: best.p.id }; trip.choice = c; setPlan({ from: c }); }}>
                          {t("bestPortUse")}<Icon name="arrow" />
                        </button>
                      )}
                    </div>
                  </div>
                );
              })()}
              {(() => {
                const places = fishPlaces(fish.evidence, origin);
                const target = fishPick !== null ? places[fishPick] : undefined;
                const key = target && tpi ? `${tpi.id}>${target.lat},${target.lon}` : "";
                const shown = leg && leg.key === key ? leg : null;
                // the route follows from the effect above; without a landing site the fisher is asked for one below
                const pick = (i: number) => setFishPick(i);
                return (
                  <>
                    <div className="h-card">
                      <p className="h-hint">{t("tapPointHint")}</p>
                      <RouteMap land={land} home={origin} homeLabel={homeName} onPoint={pick}
                        routes={shown && "waypoints" in shown ? [shown.waypoints] : []}
                        points={places.map((c, i) => ({ lat: c.lat, lon: c.lon, label: String(i + 1), done: !c.feasible, next: i === fishPick }))} />
                      {target && !tpi && (
                        <label className="d-pick p-askport">
                          <span>{t("pickStartTpi", { n: fishPick! + 1 })}</span>
                          <select value="" onChange={(e) => { const c = { kind: "port" as const, id: e.target.value }; trip.choice = c; setPlan({ from: c }); }}>
                            <option value="" disabled>{t("chooseTpi")}</option>
                            {spot.ranked.filter((p) => p.id !== "launch").slice(0, 15).map((p) => <option key={p.id} value={p.id}>{portName(p, lang)}{p.km === null ? "" : ` · ${amount(p.km, lang)} km`}</option>)}
                          </select>
                        </label>
                      )}
                      {target && tpi && (
                        <div className="h-box p-leg-box" role="status">
                          <Icon name="navigate" />
                          <div>
                            <b>{t("routeFromTo", { p: portName(tpi, lang), n: fishPick! + 1 })}</b>
                            {!shown && <span>{t("checking")}</span>}
                            {shown && "km" in shown && <span>{t("routeLegKm", { km: amount(shown.km, lang), d: coords(target, lang) })}{shown.around ? ` · ${t("routeAround")}` : ""}</span>}
                            {shown && "error" in shown && <span className="h-why">{errorText(shown.error, t)}</span>}
                          </div>
                        </div>
                      )}
                    </div>
                    <FishPoints early outcome={{ evidence: fish.evidence, status: "answered", answer: null } as unknown as Outcome} origin={origin} pack={spot.pack?.id ?? ""} onPick={(i) => { pick(i); document.querySelector(".p-fish .r-map")?.scrollIntoView({ behavior: "smooth", block: "center" }); }} picked={fishPick} />
                  </>
                );
              })()}
            </>
          )}
        </div>
      )}
    </>
  );

  return (
    <section className="screen p-screen">
      <div className="p-head">
        <h2>{t("tripMapTitle")}</h2>
        <span className={`pill ${offline ? "off" : "on"}`} role="status"><Icon name={offline ? "wifioff" : "wifi"} size={15} />{t(offline ? "offlineMode" : "online")}</span>
      </div>
      {offline && (
        <div className="h-box bad p-offline" role="alert">
          <Icon name="wifioff" />
          <div>
            <b>{t("offlineMapTitle")}</b>
            <p>{route ? t("offlineMapRoute", { when: current.savedAt ? when(current.savedAt, lang) : t("dayToday") }) : t("offlineMapNoRoute")}</p>
            <p className="small">{t("offlineMapLimits")}</p>
            {online && <button type="button" className="h-again" onClick={current.retry}>{t("retry")}<Icon name="sync" /></button>}
          </div>
        </div>
      )}
      {!targets.length ? (
        <div className="card tint">
          <p className="lead"><b>{t("noTargetTitle")}</b></p>
          <p>{t("noTargetText")}</p>
          {fishPanel}
          <Link to="/missions" className="secondary p-button"><Icon name="pin" size={18} />{t("choosePoint")}</Link>
        </div>
      ) : (
        <>
          <div className="p-targets" role="list">
            {targets.map((p, i) => (
              <button key={`${p.lat},${p.lon}`} type="button" role="listitem" className={`p-target ${i === chosen ? "on" : ""}`} aria-pressed={i === chosen} onClick={() => setPicked(i)}>
                <span className="p-thumb" aria-hidden="true">
                  {origin && <RouteMap land={land} home={origin} routes={lineTo(i)} points={[{ lat: p.lat, lon: p.lon, label: String(i + 1), next: true }]} />}
                </span>
                <b>{t("targetN", { n: i + 1 })}</b>
                <small>{fishList(p.species, t) || t("fishingZone")}</small>
                <small>{legsTo(i).length === i + 1 ? `${amount(sum(i, (l) => l.distance_km), lang)} km · ${clockAt(legsTo(i)[i].arrive, lang, route!.timezone)}` : coords(p, lang)}</small>
              </button>
            ))}
          </div>
          <div className="p-grid">
            <div className="p-col">
              {origin && (
                <div className="h-card">
                  <h3><Icon name="navigate" />{t("routeToTarget", { n: chosen + 1 })}</h3>
                  <RouteMap land={land} home={origin} homeLabel={homeName} hazards={route?.hazards} routes={lineTo(chosen)}
                    points={targets.map((p, i) => ({ lat: p.lat, lon: p.lon, label: String(i + 1), next: i === chosen, done: i < chosen || !!p.state }))} />
                  <Legend hazards={route?.hazards} />
                  {current.savedAt && <p className="h-hint">{t("savedRoute", { when: when(current.savedAt, lang) })}</p>}
                  <p className="h-warn">{t("notChart")}</p>
                </div>
              )}
            </div>
            <div className="p-col">
              <div className="h-card">
                <h3><Icon name="fish" />{t("targetN", { n: chosen + 1 })}</h3>
                <p className="p-place"><b>{fishList(targets[chosen].species, t) || t("fishingZone")}</b><span>{coords(targets[chosen], lang)}</span></p>
                {route && legsTo(chosen).length === chosen + 1 && (
                  <dl className="d-stats">
                    <div><dt>{t("distance")}</dt><dd>{amount(sum(chosen, (l) => l.distance_km), lang)} km</dd></div>
                    <div><dt>{t("timeTotal")}</dt><dd>{amount(sum(chosen, (l) => l.hours), lang)} {t("hours")}</dd></div>
                    <div><dt>{t("arriveAt")}</dt><dd>{clockAt(legsTo(chosen)[chosen].arrive, lang, route.timezone)}</dd></div>
                    <div><dt>{t("fuelNeed")}</dt><dd>{amount(sum(chosen, (l) => l.fuel_l), lang, 0)} L</dd></div>
                  </dl>
                )}
              </div>
              <div className="h-card">
                <h3><Icon name="port" />{t("departure")}</h3>
                <Departure route={current} />
              </div>
              <RouteState route={current} />
              {route && <SeaAlong sea={route.sea} />}
              {route && <Link to="/move" className="primary p-button"><Icon name="navigate" size={18} />{t("menuMove")}</Link>}
              <Link to="/missions" className="secondary p-button"><Icon name="calendar" size={18} />{t("seeOrder")}</Link>
              {fishPanel}
            </div>
          </div>
        </>
      )}
      <details className="p-layers" onToggle={(e) => setLayers((e.target as HTMLDetailsElement).open)}>
        <summary><Icon name="layers" size={18} />{t("layersTitle")}</summary>
        {layers && <DataLayers />}
      </details>
    </section>
  );
}
