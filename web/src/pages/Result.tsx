import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, hasToken } from "../api";
import { Icon } from "../brand";
import { DataChips, ErrorNote, Proof } from "../components";
import { isoDate } from "../departure";
import { useI18n, type Key } from "../i18n";
import { blockerCodes, code, fishList, fishName, num, wording, zoneName } from "../names";
import { useSession } from "../state";
import type { AdviceBody, Outcome } from "../types";

interface Props {
  outcome: Outcome;
  request: AdviceBody;
  /** distinct places on the map: with suitable habitat, and of those, worth visiting */
  places: number;
  visit: number;
  radiusKm: number;
  onOtherTime: () => void;
  onSeeMap: () => void;
  onFuel: () => void;
}

/** The answer in one card: the verdict, why, two numbers and one button. Everything behind it is folded away. */
export function Result({ outcome, request, places, visit, radiusKm, onOtherTime, onSeeMap, onFuel }: Props) {
  const { t, lang } = useI18n();
  const { user } = useSession();
  const go = useNavigate();
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const ev = outcome.evidence;
  const ans = outcome.answer;
  const rec = ev.candidates.find((c) => c.id === ev.recommended_id);
  const causes = blockerCodes(outcome);
  // missing data is not bad weather: say it could not be judged instead of telling them to postpone
  const noData = !ev.candidates.length && causes.some((c) => ["region_too_small", "layer_missing", "data_stale", "origin_outside_region"].includes(c));
  const kind = outcome.status === "refused" ? "refused" : ans?.decision === "go" ? "go" : noData ? "refused" : "nogo";
  const { steps, caveats } = wording(outcome, request.lang, lang, t);
  const n = (v: number | null | undefined) => (v == null ? "–" : num(v, lang));

  const reason = kind === "go" ? t("goReason") : causes.length ? code(t, "why", causes[0]) : t(kind === "refused" ? "refusedReason" : "sumOther");
  const summary = kind === "go"
    ? rec?.fuel ? t("sumGo", { fish: fishList(rec.species, t, ev.species_names), nm: n(rec.fuel.distance_one_way_nm) }) : ""
    : noData ? t("sumData")
    : kind === "refused" ? t("sumRefused")
    : !places ? (causes[0] === "out_of_fuel_range" ? t("sumFuelNone", { r: radiusKm }) : t("sumNone", { r: radiusKm }))
    : t(causes[0] === "unsafe_weather" || causes[0] === "official_warning" || causes[0] === "tropical_storm" ? "sumSea" : causes[0] === "out_of_fuel_range" ? "sumFuel" : causes[0] === "forecast_not_covering" ? "sumForecast" : "sumOther");

  const saveAndPackage = async () => {
    setBusy(true);
    setError(null);
    try {
      const name = `${rec ? fishName(rec.species[0], t, ev.species_names[rec.species[0]]) : t("tripWord")} ${isoDate(new Date())}`;
      const mission = await api.createMission(name, { ...request, lang });
      go(`/offline?m=${mission.id}`);
    } catch (e) {
      setError(e);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="h-card rec result" aria-live="polite">
      <h2><Icon name="spark" />{t("recTitle")}</h2>

      <div className={`rec-verdict ${kind}`} role="status">
        <b><Icon name={kind === "go" ? "check" : "warn"} size={24} />{t(kind === "go" ? "vGo" : kind === "refused" ? "vRefused" : "vNoGo")}</b>
        <p>{reason}</p>
      </div>

      {outcome.warnings.map((w, i) => (
        <blockquote className="rec-warning" key={i} role="alert">
          <b><Icon name="warn" size={18} />{t("officialQuote", { issuer: w.issuer })}</b>
          <p dir="auto">“{w.text}”</p>
        </blockquote>
      ))}

      <div className="rec-tiles">
        <div className={places ? "good" : "none"}><Icon name="fish" size={20} /><b>{places}</b><span>{t("tileHabitat")}</span></div>
        <div className={visit ? "good" : "bad"}><Icon name="shield" size={20} /><b>{visit}</b><span>{t("tileFeasible")}</span></div>
      </div>
      {summary && <p className="rec-summary">{summary}</p>}

      <dl className="rec-rows">
        <div><dt>{t("rowConfidence")}</dt><dd className={`conf ${ev.confidence}`}>{t(`conf_${ev.confidence}` as Key)}</dd></div>
        <div><dt>{t("rowZones")}</dt><dd>{t("zonesCount", { n: ev.candidates.length })}</dd></div>
      </dl>

      {kind !== "go" ? (
        <button type="button" className="rec-main" onClick={causes[0] === "out_of_fuel_range" ? onFuel : onOtherTime}><Icon name={causes[0] === "out_of_fuel_range" ? "boat" : "calendar"} size={18} />{t(causes[0] === "out_of_fuel_range" ? "addFuel" : "otherTime")}</button>
      ) : user || hasToken() ? (
        <button type="button" className="rec-main" onClick={saveAndPackage} disabled={busy}><Icon name="download" size={18} />{t("savePack")}</button>
      ) : (
        <p className="h-warn">{t("signInNeeded")}: <Link to="/account">{t("signIn")}</Link></p>
      )}
      <ErrorNote error={error} />
      <button type="button" className="rec-second" onClick={onSeeMap}><Icon name="map" size={18} />{t("seeMap")}</button>

      <details className="rec-details">
        <summary><Icon name="shield" size={18} /><span>{t("detailsTitle")}</span><Icon name="chevron" size={18} className="h-turn" /></summary>
        <div>
          <h3>{t("dataFresh")}</h3>
          <DataChips data={ev.data} />
          {outcome.status === "answered" && <p className="rec-note"><Icon name="check" size={14} /> {t("verified")}{outcome.model === "template_fallback" ? ` · ${t("fallbackModel")}` : ""}</p>}

          {kind === "nogo" && causes.length > 1 && (
            <>
              <h3>{t("reasons")}</h3>
              <ul>{causes.map((c) => <li key={c}>{code(t, "why", c)}</li>)}</ul>
            </>
          )}
          {kind === "refused" && (
            <ul>
              {causes.map((c) => <li key={c}>{code(t, "why", c)}</li>)}
              <li>{t("w_refusedChecks")}</li>
            </ul>
          )}

          {kind === "go" && rec?.fuel && (
            <>
              <h3>{t("tripFacts")}</h3>
              <dl className="facts">
                <div><dt>{t("distance")}</dt><dd>{n(rec.fuel.distance_one_way_nm)} {t("unitNm")}</dd></div>
                <div><dt>{t("fuel")}</dt><dd>{n(rec.fuel.fuel_required_l)} / {n(rec.fuel.tank_l)} L</dd></div>
                <div><dt>{t("totalTime")}</dt><dd>{n(rec.fuel.hours_total)}</dd></div>
                {rec.safety?.max_wave_m !== undefined && <div><dt>{t("waves")}</dt><dd>{n(rec.safety.max_wave_m)} m</dd></div>}
                {rec.safety?.max_wind_ms !== undefined && <div><dt>{t("wind")}</dt><dd>{n(rec.safety.max_wind_ms)} m/s</dd></div>}
                <div><dt>{t("habitat")}</dt><dd>{Math.round(rec.habitat_score * 100)}%</dd></div>
              </dl>
              <h3>{t("whyPoint")}</h3>
              <dl className="facts">
                <div><dt>{t("pointAt")}</dt><dd>{rec.lat.toFixed(3)}, {rec.lon.toFixed(3)} · ± {n(rec.drivers.area_radius_km ?? 4)} km</dd></div>
                <div><dt>{t("chlA")}</dt><dd>{n(rec.drivers.chl_mg_m3)} mg/m³{rec.drivers.chl_borrowed ? ` · ${t("chlBorrowed")}` : ""}</dd></div>
                <div><dt>{t("chlEdge")}</dt><dd>{rec.drivers.chl_front_distance_km == null ? t("chlCloud") : `${n(rec.drivers.chl_front_distance_km)} km`}</dd></div>
                <div><dt>{t("seaTemp")}</dt><dd>{n(rec.drivers.sst_c)} °C</dd></div>
                <div><dt>{t("tempEdge")}</dt><dd>{n(rec.drivers.front_distance_km)} km</dd></div>
                <div><dt>{t("waterDepth")}</dt><dd>{n(rec.drivers.depth_m)} m</dd></div>
                {rec.season_rate !== undefined && ev.season && <div><dt>{t("seasonCatch")}</dt><dd>{Math.round(rec.season_rate * 100)}% · {ev.season.years[0]}–{ev.season.years[1]}</dd></div>}
              </dl>
              <p className="rec-note">{t("pointLimits")}</p>
              <h3>{t("steps")}</h3>
              <ol>{steps.map((s, i) => <li key={i}>{s}</li>)}</ol>
            </>
          )}

          {kind === "go" && ev.itinerary && (ev.itinerary.stops.length > 1 || ev.itinerary.not_possible.length > 0) && (
            <>
              <h3>{t("itineraryTitle", { n: ev.itinerary.achieved, r: ev.itinerary.requested })}</h3>
              <ol>
                {ev.itinerary.stops.map((s) => (
                  <li key={s.id}>{fishList(s.species, t, ev.species_names)} · {Math.round(s.habitat_score * 100)}% · {n(s.straight_leg_nm)} {t("unitNm")}</li>
                ))}
              </ol>
              {ev.itinerary.stops.length > 1 && <p>{t("fuel")}: {n(ev.itinerary.fuel.fuel_required_l)} / {n(ev.itinerary.fuel.tank_l)} L · {t("totalTime")}: {n(ev.itinerary.fuel.hours_total)}</p>}
              {ev.itinerary.not_possible.length > 0 && (
                <p className="rec-note">{t("fewerStops")}: {ev.itinerary.not_possible.map((x) => `${x.id ? `${zoneName(x.id, t)}, ` : ""}${code(t, "np", x.reason)}`).join("; ")}</p>
              )}
            </>
          )}

          {caveats.length > 0 && <><h3>{t("caveats")}</h3><ul>{caveats.map((c, i) => <li key={i}>{c}</li>)}</ul></>}

          {ev.candidates.length > 0 && (
            <>
              <h3>{t("zones")} ({ev.candidates.filter((c) => c.feasible).length}/{ev.candidates.length} {t("feasible")})</h3>
              <table>
                <tbody>
                  {ev.candidates.map((c) => (
                    <tr key={c.id} className={c.feasible ? "" : "dim"}>
                      <td>{zoneName(c.id, t)}</td><td>{Math.round(c.habitat_score * 100)}%</td>
                      <td>{c.feasible ? t("feasible") : c.blockers.map((b) => code(t, "np", b)).join(", ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          )}

          {rec?.climate && Object.keys(rec.climate).length > 0 && (
            <>
              <h3>{t("seasonTitle")}</h3>
              <p className="rec-note">{t("seasonLead")}</p>
              {Object.entries(rec.climate).map(([k, c]) => (
                <p key={k} className={c.rule_triggered ? "error" : ""}>
                  <b>{code(t, "season", k)}</b>: {n((c.forecast_max ?? c.observed) as number)} · {t("seasonNormal")} {n(c.normal_median)}
                  {c.normal_p90 !== undefined && ` (P90 ${n(c.normal_p90)})`} · {c.years[0]}–{c.years[1]}
                  {c.band && ` · ${t(`band_${c.band}` as Key)}`}{c.above_p90 && ` · ${t("seasonAbove")}`}{c.rule_triggered && ` · ${t("seasonBlocked")}`}
                </p>
              ))}
            </>
          )}
          <Proof trace={outcome.trace} verification={ev.verification} registry={outcome.registry} />
        </div>
      </details>

      <p className="rec-disclaimer">{t("notForNav")}</p>
    </section>
  );
}
