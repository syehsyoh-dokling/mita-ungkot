import { useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api } from "../api";
import { Icon, IconTile, Screen } from "../brand";
import { ErrorNote } from "../components";
import { useI18n } from "../i18n";
import { code, missionName, when, zoneName } from "../names";
import { compareUpdate, loadBasemapCache, loadPackage, packageExpired, saveBasemapCache, savePackage, waypointsOf, type UpdateReport } from "../offline";
import type { Mission, OfflinePackage, PackSummary } from "../types";
import { HOME } from "../paths";

const kb = (v: unknown) => `${Math.max(1, Math.round(JSON.stringify(v ?? null).length / 1024))} KB`;

/** Prepare the offline package for one saved plan: choose, build with real progress, then verify what is on the device. */
export function Offline() {
  const { t, lang } = useI18n();
  const go = useNavigate();
  const [params] = useSearchParams();
  const id = params.get("m");
  const [mission, setMission] = useState<Mission | null>(null);
  const [stage, setStage] = useState<"choose" | "build" | "verify">(id ? "choose" : "verify");
  const [step, setStep] = useState(0);
  const [pkg, setPkg] = useState<OfflinePackage | null>(loadPackage);
  const [error, setError] = useState<unknown>(null);
  const [gps, setGps] = useState<"ready" | "test" | "denied">("test");
  const [latest, setLatest] = useState<PackSummary | null>(null);
  const [report, setReport] = useState<UpdateReport | null>(null);
  const [movedKm, setMovedKm] = useState<number | null>(null);

  useEffect(() => {
    if (id) api.missions().then((all) => setMission(all.find((m) => m.id === id) ?? null)).catch(setError);
  }, [id]);
  useEffect(() => {
    api.packs().then((p) => setLatest(p[0] ?? null)).catch(() => undefined);
  }, []);
  useEffect(() => {
    // If the phone is already allowed to share its position, see how far it is from where this plan starts.
    const o = mission?.request.origin;
    if (!o || !navigator.geolocation) return;
    navigator.permissions?.query({ name: "geolocation" }).then((perm) => {
      if (perm.state !== "granted") return;
      navigator.geolocation.getCurrentPosition((p) => {
        const r = Math.PI / 180;
        const a = p.coords.latitude, b = p.coords.longitude;
        setMovedKm(6371 * 2 * Math.asin(Math.sqrt(Math.sin(((a - o.lat) * r) / 2) ** 2 + Math.cos(o.lat * r) * Math.cos(a * r) * Math.sin(((b - o.lon) * r) / 2) ** 2)));
      }, () => undefined, { maximumAge: 60_000, timeout: 8_000 });
    }).catch(() => undefined);
  }, [mission]);
  useEffect(() => {
    navigator.permissions?.query({ name: "geolocation" }).then((p) => setGps(p.state === "granted" ? "ready" : p.state === "denied" ? "denied" : "test")).catch(() => undefined);
  }, []);

  const build = async () => {
    if (!id) return;
    setStage("build"); setError(null); setStep(0);
    try {
      const before = pkg && pkg.mission.id === id ? pkg : null;
      const cached = mission ? loadBasemapCache(mission.pack) : null;
      await api.planMission(id); setStep(1);
      let built = await api.makePackage(id, cached ? { basemap_sha256: cached.sha } : undefined); setStep(2);
      let reused = false;
      if (built.basemap === null && built.reused?.basemap && cached && cached.sha === built.basemap_sha256) {
        built = { ...built, basemap: cached.geojson };  // the phone's own copy goes back in; the server never re-sent it
        reused = true;
      } else if (built.basemap === null && built.reused?.basemap) {
        built = await api.makePackage(id);  // the claimed copy is not here after all: ask for the full package
      }
      if (mission && built.basemap && built.basemap_sha256) saveBasemapCache(mission.pack, built.basemap_sha256, built.basemap);
      savePackage(built); setPkg(built); setReport(compareUpdate(before, built, reused)); setStep(3);
      setTimeout(() => setStage("verify"), 500);
    } catch (e) {
      setError(e); setStage("choose");
    }
  };

  const points = mission?.outcome?.evidence.candidates.find((c) => c.id === mission.outcome?.evidence.recommended_id)?.route?.waypoints.length ?? 0;

  const parts = useMemo(() => pkg && ([
    { icon: "map", label: t("incMap"), size: kb(pkg.basemap) },
    { icon: "layers", label: t("incHabitat"), size: kb(pkg.outcome.evidence.candidates) },
    { icon: "cloud", label: t("incWeather"), size: kb(pkg.outcome.evidence.data) },
    { icon: "pin", label: t("incWaypoints"), size: kb([pkg.mission, pkg.pack]) },
  ]), [pkg, t]);

  const included = ["map", "layers", "cloud", "pin"] as const;
  const labels = { map: t("incMap"), layers: t("incHabitat"), cloud: t("incWeather"), pin: t("incWaypoints") };
  const steps = [t("stepRecompute"), t("stepBuild"), t("stepStore")];
  const pct = Math.round((step / 3) * 100);

  if (stage === "choose") {
    return (
      <Screen title={t("prepTitle")} lead={t("prepLead")} back={() => go("/missions")}>
        <div className="card tint item" style={{ borderBottom: 0 }}>
          <IconTile name="fish" tone="navy" />
          <div className="grow"><b>{mission ? missionName(mission.name, t) : "…"}</b>{points > 0 && <span className="muted small">{t("waypointsLabel", { n: points })}</span>}</div>
        </div>
        <div className="card">
          <h3>{t("includedData")}</h3>
          {included.map((k) => (
            <div className="check-row" key={k}><Icon name="check" className="" /><IconTile name={k} /><span className="grow">{labels[k]}</span></div>
          ))}
          <p className="muted small"><Icon name="info" size={16} /> {t("prepNote")}</p>
          {pkg && pkg.mission.id === id && (
            <p className="muted small"><Icon name="check" size={16} /> {t("haveForPlace", { when: when(pkg.created_at, lang) })}{latest && Object.entries(latest.layers).every(([k, l]) => pkg.pack.layers[k]?.time_end === l.time_end) ? ` ${t("upToDate")}` : ""}</p>
          )}
          {movedKm !== null && movedKm > 5 && (
            <div className="card tint">
              <p className="error">{t("moveWarn", { km: Math.round(movedKm) })}</p>
              <button className="secondary" onClick={() => go("/search")}>{t("moveNew")}</button>
            </div>
          )}
          <button className="primary wide" onClick={build} disabled={!mission}>{pkg && pkg.mission.id === id ? t("updateBtn") : t("prepare2")} <Icon name="arrow" /></button>
          <button className="link" onClick={() => go("/missions")}>{t("goBack")}</button>
          <ErrorNote error={error} />
        </div>
      </Screen>
    );
  }

  if (stage === "build") {
    return (
      <Screen title={t("downloading")} back={() => go("/missions")}>
        <div className="card">
          <div className="item" style={{ borderBottom: 0 }}>
            <div className="ring" style={{ ["--p" as string]: pct }}><span>{pct}%</span></div>
            <div className="grow"><b>{mission && missionName(mission.name, t)}</b><span className="muted small">{steps[Math.min(step, 2)]}</span></div>
          </div>
          {steps.map((label, i) => (
            <div className="item" key={label}>
              <IconTile name={i < step ? "check" : "sync"} tone={i < step ? "teal" : "navy"} />
              <div className="grow"><b>{label}</b><div className="progress"><span style={{ width: i < step ? "100%" : i === step ? "55%" : "0" }} /></div></div>
            </div>
          ))}
          <ErrorNote error={error} />
        </div>
      </Screen>
    );
  }

  // verify: read what is really on this device
  const expired = pkg ? packageExpired(pkg) : null;
  const rows: { icon: string; label: string; ok: boolean | "info"; text: string; note?: string }[] = pkg ? [
    { icon: "map", label: t("vMap"), ok: pkg.basemap !== null, text: pkg.basemap ? t("ready") : t("notReady") },
    { icon: "layers", label: t("vSea"), ok: Object.keys(pkg.outcome.evidence.data).length > 0, text: Object.keys(pkg.outcome.evidence.data).length > 0 ? t("ready") : t("notReady") },
    { icon: "clock", label: t("vFresh"), ok: !expired, text: expired ? t("expiredLayer", { layer: code(t, "layer", expired) }) : t("ready") },
    { icon: "pin", label: t("vWay"), ok: waypointsOf(pkg).length > 0, text: waypointsOf(pkg).length > 0 ? t("ready") : t("notReady") },
    { icon: "gps", label: t("vGps"), ok: gps === "ready" ? true : gps === "test" ? "info" : false, text: gps === "ready" ? t("ready") : gps === "test" ? t("readyToTest") : t("denied") },
    { icon: "download", label: t("vShell"), ok: !!navigator.serviceWorker?.controller, text: navigator.serviceWorker?.controller ? t("ready") : t("shellNotActive") },
    { icon: "note", label: t("vAi"), ok: "info", text: t("standardWording") },
  ] : [];

  return (
    <Screen title={t(pkg ? "verifyTitle" : "menuOffline")} lead={pkg ? t("verifyLead") : undefined} back={() => go(pkg ? "/missions" : HOME)}>
      {!pkg && (
        <div className="card tint">
          <p className="lead">{t("offlineEmpty")}</p>
          <button className="primary" onClick={() => go("/missions")}>{t("menuPlans")}</button>
          <button className="secondary" onClick={() => go("/search")}>{t("actFind")}</button>
        </div>
      )}
      {pkg && (
        <div className="card">
          {rows.map((r) => (
            <div className="check-row" key={r.label}>
              <IconTile name={r.icon} tone={r.ok === false ? "red" : "teal"} />
              <span className="grow">{r.label}</span>
              <span className={`pill ${r.ok === true ? "on" : r.ok === "info" ? "teal" : "off"}`}>{r.ok === true && <Icon name="check" size={14} />}{r.text}</span>
            </div>
          ))}
          <div className="card tint">
            <b><Icon name="wifioff" size={18} /> {t("testOfflineTitle")}</b>
            <span className="muted small">{t("testOfflineBody")}</span>
          </div>
          {report && (
            <div className="card tint">
              <h3>{t("updReport")}</h3>
              <ul className="caveats">
                <li>{report.first ? t("updFirst") : report.basemapReused ? t("updReused") : t("updDownloaded")}</li>
                {report.layers.map((l) => <li key={l.name}>{t("updLayer", { name: code(t, "layer", l.name), state: l.changed ? t("updNew") : t("updSame") })}</li>)}
                {!report.first && report.zoneBefore !== report.zoneAfter && <li>{t("updZone", { a: report.zoneBefore ? zoneName(report.zoneBefore, t) : "-", b: report.zoneAfter ? zoneName(report.zoneAfter, t) : "-" })}</li>}
                <li>{t("updStops", { a: report.stopsBefore, b: report.stopsAfter, r: report.stopsRequested })}</li>
                {report.fuelAfter !== null && <li>{t("updFuel", { a: report.fuelBefore ?? "-", b: report.fuelAfter })}</li>}
                {report.movedKm !== null && report.movedKm > 1 && <li>{t("updMoved", { km: Math.round(report.movedKm) })}</li>}
              </ul>
            </div>
          )}
          {parts && <p className="muted small">{parts.map((p) => `${p.label} ${p.size}`).join(" · ")} · sha256 {pkg.sha256.slice(0, 10)}…</p>}
          <button className="primary wide" onClick={() => go("/missions")}>{t("saveToToday")} <Icon name="arrow" /></button>
          <button className="link" onClick={() => go("/navigate")}>{t("testOffline")}</button>
        </div>
      )}
    </Screen>
  );
}
