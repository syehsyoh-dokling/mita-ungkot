import { useEffect, useState } from "react";
import { api, ApiError, hasToken } from "../api";
import { Icon } from "../brand";
import { Banner, DataChips, ErrorNote, Proof } from "../components";
import { useI18n } from "../i18n";
import { useNavigate } from "react-router-dom";
import { SeaMap } from "../SeaMap";
import { useSession } from "../state";
import type { AdviceBody, GeoJSON, Outcome, PackSummary } from "../types";

export function Result({ pack, outcome, request, hideMap = false }: { pack: PackSummary; outcome: Outcome; request: AdviceBody; hideMap?: boolean }) {
  const { t } = useI18n();
  const { user } = useSession();
  const go = useNavigate();
  const [land, setLand] = useState<GeoJSON | null>(null);
  const [note, setNote] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const ev = outcome.evidence;
  const ans = outcome.answer;
  const rec = ev.candidates.find((c) => c.id === ev.recommended_id);

  useEffect(() => {
    api.basemap(pack.id).then(setLand).catch(() => undefined);
  }, [pack.id]);

  const saveAndPackage = async () => {
    setBusy(true);
    setError(null);
    setNote(null);
    try {
      const mission = await api.createMission(`${rec ? ev.species_names[rec.species[0]] : "Trip"} ${new Date().toLocaleDateString()}`, request);
      go(`/offline?m=${mission.id}`);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  };

  const kind = outcome.status === "refused" ? "refused" : ans?.decision === "go" ? "go" : "nogo";
  const label = kind === "refused" ? t("refused") : kind === "go" ? t("go") : t("noGo");

  return (
    <section className="card result" aria-live="polite">
      <Banner kind={kind}>
        <strong>{label}</strong>
        {outcome.status === "answered" && <small>{t("verified")}{outcome.model === "template_fallback" ? ` · ${t("fallbackModel")}` : ""}</small>}
      </Banner>

      {outcome.warnings.length > 0 && (
        <Banner kind="warn"><strong>{t("warnings")}</strong>{outcome.warnings.map((w, i) => <small key={i}>{w.issuer}: {w.text}</small>)}</Banner>
      )}

      <DataChips data={ev.data} />
      <p className="muted">{t("confidence")}: <b>{t(`conf_${ev.confidence}` as never)}</b></p>

      {!hideMap && <SeaMap bbox={pack.bbox} land={land} origin={ev.origin} candidates={ev.candidates} recommendedId={ev.recommended_id} />}

      {ans && ans.decision === "go" && rec?.fuel && (
        <dl className="facts">
          <div><dt>{t("distance")}</dt><dd>{rec.fuel.distance_one_way_nm} nm</dd></div>
          <div><dt>{t("fuel")}</dt><dd>{rec.fuel.fuel_required_l} / {rec.fuel.tank_l} L</dd></div>
          <div><dt>{t("totalTime")}</dt><dd>{rec.fuel.hours_total}</dd></div>
          {rec.safety?.max_wave_m !== undefined && <div><dt>{t("waves")}</dt><dd>{rec.safety.max_wave_m} m</dd></div>}
          {rec.safety?.max_wind_ms !== undefined && <div><dt>{t("wind")}</dt><dd>{rec.safety.max_wind_ms} m/s</dd></div>}
          <div><dt>{t("habitat")}</dt><dd>{Math.round(rec.habitat_score * 100)}%</dd></div>
        </dl>
      )}

      {ev.itinerary && ev.itinerary.stops.length > 0 && ans?.decision === "go" && (
        <div className="card tint">
          <h3>{t("itineraryTitle", { n: ev.itinerary.achieved, r: ev.itinerary.requested })}</h3>
          <ol>
            {ev.itinerary.stops.map((s) => (
              <li key={s.id}>{s.species.map((x) => ev.species_names[x] ?? x).join(", ")} · {Math.round(s.habitat_score * 100)}% · {s.straight_leg_nm} nm</li>
            ))}
          </ol>
          <dl className="facts">
            <div><dt>{t("fuel")}</dt><dd>{ev.itinerary.fuel.fuel_required_l} / {ev.itinerary.fuel.tank_l} L</dd></div>
            <div><dt>{t("totalTime")}</dt><dd>{ev.itinerary.fuel.hours_total}</dd></div>
            <div><dt>{t("radiusLabel")}</dt><dd>{ev.radius_km} km</dd></div>
          </dl>
          {ev.itinerary.not_possible.length > 0 && (
            <p className="muted small">{t("fewerStops")}: {ev.itinerary.not_possible.map((x) => `${x.id ? x.id + " " : ""}${x.reason}`).join("; ")}</p>
          )}
        </div>
      )}

      {ans && (
        <>
          <h3>{t("steps")}</h3>
          <ol>{ans.steps.map((s, i) => <li key={i}>{s}</li>)}</ol>
          {ans.decision === "no_go" && <p className="muted">{t("reasons")}: {ans.reasons.join(", ")}</p>}
          {ans.caveats.length > 0 && <><h3>{t("caveats")}</h3><ul className="caveats">{ans.caveats.map((c, i) => <li key={i}>{c}</li>)}</ul></>}
        </>
      )}

      {outcome.refusal && (
        <>
          <p>{outcome.refusal.message}</p>
          <ul>{outcome.refusal.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
        </>
      )}

      {ev.candidates.length > 0 && (
        <details>
          <summary>{t("zones")} ({ev.candidates.filter((c) => c.feasible).length}/{ev.candidates.length} {t("feasible")})</summary>
          <p className="muted">{t("habitatNote")}</p>
          <table>
            <tbody>
              {ev.candidates.map((c) => (
                <tr key={c.id} className={c.feasible ? "" : "dim"}>
                  <td>{c.id}</td><td>{Math.round(c.habitat_score * 100)}%{c.species_scores && <small className="muted"> · {Object.entries(c.species_scores).map(([k, v]) => `${(ev.species_names[k] ?? k).split(" (")[0]} ${Math.round(v * 100)}%`).join(", ")}</small>}</td>
                  <td>{c.feasible ? t("feasible") : c.blockers.join(", ")}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </details>
      )}

      {ans?.decision === "go" && (
        <div className="actions">
          {user || hasToken() ? (
            <button className="primary" onClick={saveAndPackage} disabled={busy}><Icon name="download" /> {t("saveMission")} + {t("downloadPkg")}</button>
          ) : <p className="muted">{t("signInNeeded")}</p>}
        </div>
      )}
      {note && <p className="ok-note">{note}</p>}
      <ErrorNote error={error} />
      {rec?.climate && Object.keys(rec.climate).length > 0 && (
        <div className="card tint">
          <h3>{t("seasonTitle")}</h3>
          <p className="muted small">{t("seasonLead")}</p>
          {Object.entries(rec.climate).map(([k, c]) => (
            <p key={k} className={c.rule_triggered ? "error" : "small"}>
              <b>{t(({ wave_height: "season_wave_height", wind: "season_wind", sst: "season_sst", chlorophyll: "season_chlorophyll" } as const)[k as "sst"] ?? "seasonNormal")}</b>: {c.forecast_max ?? c.observed} · {t("seasonNormal")} {c.normal_median}
              {c.normal_p90 !== undefined && ` (P90 ${c.normal_p90})`} · {c.years[0]}–{c.years[1]}
              {c.band && ` · ${t((`band_${c.band}`) as "band_normal")}`}{c.above_p90 && ` · ${t("seasonAbove")}`}{c.rule_triggered && ` · ${t("seasonBlocked")}`}
            </p>
          ))}
        </div>
      )}
      <Proof trace={outcome.trace} verification={ev.verification} registry={outcome.registry} />
      <p className="muted small">{t("notForNav")}</p>
    </section>
  );
}
