import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "../api";
import { ErrorNote } from "../components";
import { bearingDeg, compassPoint, haversineKm, NM_KM } from "../geo";
import { useI18n } from "../i18n";
import { enqueue, loadPackage, loadQueue, packageExpired, removeFromQueue } from "../offline";
import { SeaMap } from "../SeaMap";
import { useSession } from "../state";
import type { OfflinePackage, Position } from "../types";

/** Waypoints of the recommended route, ending at the fishing zone. Read only from the stored package. */
function waypointsOf(pkg: OfflinePackage): [number, number][] {
  const ev = pkg.outcome.evidence;
  const rec = ev.candidates.find((c) => c.id === ev.recommended_id);
  return rec?.route?.waypoints.slice(1) ?? [];
}

export function Navigate() {
  const { t } = useI18n();
  const { online, user } = useSession();
  const [pkg] = useState<OfflinePackage | null>(loadPackage);
  const [fix, setFix] = useState<Position | null>(null);
  const [index, setIndex] = useState(0);
  const [queue, setQueue] = useState(loadQueue);
  const [kg, setKg] = useState("");
  const [fish, setFish] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const watch = useRef<number | null>(null);

  useEffect(() => {
    if (!navigator.geolocation) return;
    watch.current = navigator.geolocation.watchPosition(
      (p) => setFix({ lat: p.coords.latitude, lon: p.coords.longitude }),
      () => setFix(null),
      { enableHighAccuracy: true, maximumAge: 5000 },
    );
    return () => { if (watch.current !== null) navigator.geolocation.clearWatch(watch.current); };
  }, []);

  const points = useMemo(() => (pkg ? waypointsOf(pkg) : []), [pkg]);
  const target = points[Math.min(index, points.length - 1)];
  const expired = pkg ? packageExpired(pkg) : null;

  if (!pkg) return <p className="card">{t("noPackage")}</p>;

  const km = fix && target ? haversineKm(fix.lat, fix.lon, target[0], target[1]) : null;
  const brg = fix && target ? bearingDeg(fix.lat, fix.lon, target[0], target[1]) : null;
  const last = index >= points.length - 1;

  const refresh = () => setQueue(loadQueue());
  const markArrival = () => {
    enqueue({ kind: "arrival", mission_id: pkg.mission.id, payload: { point: index, lat: target?.[0], lon: target?.[1], fix } });
    if (!last) setIndex(index + 1);
    refresh();
  };
  const logCatch = (e: React.FormEvent) => {
    e.preventDefault();
    const weight = parseFloat(kg);
    if (!(weight > 0)) return;
    enqueue({ kind: "catch", mission_id: pkg.mission.id, payload: { weight_kg: weight, species: fish || undefined, fix } });
    setKg(""); setFish(""); refresh();
  };
  const sync = async () => {
    setError(null);
    try {
      const res = await api.syncTrips(queue);
      removeFromQueue(queue.map((q) => q.id));
      setMsg(t("syncOk", { n: res.received, d: res.duplicates }));
      refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  };

  return (
    <>
      <h2>{t("navTitle")}</h2>
      <p className="muted small">{pkg.mission.name} · sha256 {pkg.sha256.slice(0, 10)}…</p>
      {expired && <p className="error" role="alert">{t("packageOld", { layer: expired })}</p>}

      <section className="card">
        <SeaMap bbox={pkg.pack.bbox} land={pkg.basemap} origin={pkg.outcome.evidence.origin} candidates={pkg.outcome.evidence.candidates}
                recommendedId={pkg.outcome.evidence.recommended_id} vessel={fix} next={target ?? null} />
        {!fix ? <p className="muted">{t("noGpsFix")}</p> : target && (
          <div className="compass">
            <div className="arrow" style={{ transform: `rotate(${brg}deg)` }} aria-hidden>↑</div>
            <div>
              <div className="big">{Math.round(brg ?? 0)}° {compassPoint(brg ?? 0)}</div>
              <div>{t("toGo")}: {(km! / NM_KM).toFixed(1)} nm</div>
              <div className="muted small">{t("nextPoint")} {Math.min(index + 1, points.length)}/{points.length}</div>
            </div>
          </div>
        )}
        <p className="muted small">{t("straightLine")}</p>
        <button className="primary" onClick={markArrival}>{last ? t("arrived") : t("markArrival")}</button>
      </section>

      <form className="card" onSubmit={logCatch}>
        <h3>{t("logCatch")}</h3>
        <div className="row">
          <label>{t("weightKg")}<input inputMode="decimal" value={kg} onChange={(e) => setKg(e.target.value)} /></label>
          <label>{t("speciesCaught")}<input value={fish} onChange={(e) => setFish(e.target.value)} /></label>
        </div>
        <button className="secondary">{t("add")}</button>
      </form>

      <section className="card">
        <h3>{t("queue")}: {queue.length}</h3>
        <button className="secondary" onClick={sync} disabled={!queue.length || !online || !user}>{t("syncNow")}</button>
        {!user && queue.length > 0 && <p className="muted small">{t("signInNeeded")}</p>}
        {msg && <p className="ok-note">{msg}</p>}
        <ErrorNote error={error} />
      </section>
    </>
  );
}
