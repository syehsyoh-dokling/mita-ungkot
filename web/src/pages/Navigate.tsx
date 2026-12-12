import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { Icon, IconTile, Screen } from "../brand";
import { ErrorNote } from "../components";
import { bearingDeg, compassPoint, haversineKm } from "../geo";
import { useI18n, type Key } from "../i18n";
import { code, compass, fishList, fishName, locale, missionName, wording } from "../names";
import { enqueue, loadPackage, loadQueue, markDone, packageExpired, removeFromQueue, stopsOf, waypointsOf } from "../offline";
import { SeaMap } from "../SeaMap";
import { useSession } from "../state";
import type { OfflinePackage, Position, TripEvent } from "../types";

type View = "start" | "active" | "pick" | "arrive" | "catch" | "sync";
const KNOT = 1.943844;

export function Navigate() {
  const { t, lang } = useI18n();
  const { online, user } = useSession();
  const go = useNavigate();
  const [pkg] = useState<OfflinePackage | null>(loadPackage);
  const [view, setView] = useState<View>("start");
  const [fix, setFix] = useState<Position | null>(null);
  const [speed, setSpeed] = useState<number | null>(null);
  const [index, setIndex] = useState(0);
  const [pickIndex, setPickIndex] = useState(0);
  const [queue, setQueue] = useState(loadQueue);
  const [kg, setKg] = useState("");
  const [fish, setFish] = useState("");
  const [notes, setNotes] = useState("");
  const [arrivedAt, setArrivedAt] = useState<Date | null>(null);
  const [done, setMsg] = useState<[Key, Record<string, number>?] | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [ack, setAck] = useState<Record<number, boolean>>({});
  const [decisionNote, setDecisionNote] = useState("");
  const watch = useRef<number | null>(null);

  useEffect(() => {
    if (!navigator.geolocation) return;
    watch.current = navigator.geolocation.watchPosition(
      (p) => { setFix({ lat: p.coords.latitude, lon: p.coords.longitude }); setSpeed(p.coords.speed); },
      () => { setFix(null); setSpeed(null); },
      { enableHighAccuracy: true, maximumAge: 5000 },
    );
    return () => { if (watch.current !== null) navigator.geolocation.clearWatch(watch.current); };
  }, []);

  const msg = done && t(done[0], done[1]);
  const points = useMemo(() => (pkg ? waypointsOf(pkg) : []), [pkg]);
  const expired = pkg ? packageExpired(pkg) : null;

  if (!pkg || points.length === 0) {
    return (
      <Screen title={t("startNavTitle")}>
        <div className="card tint"><p className="lead">{t("noPackage")}</p><button className="primary" onClick={() => go("/missions")}>{t("navPlans")}</button></div>
      </Screen>
    );
  }

  const ev = pkg.outcome.evidence;
  const rec = ev.candidates.find((c) => c.id === ev.recommended_id);
  const zoneFish = rec ? fishList(rec.species, t, ev.species_names) : "";
  const n = points.length;
  const last = index >= n - 1;
  const from: Position = fix ?? ev.origin;
  const stopAt = stopsOf(pkg);
  const labelOf = (i: number) => {
    const s = stopAt.get(i);
    if (!s) return `${t("pointWord")} ${i + 1} — ${t("viaPoint")}`;
    const names = (ev.itinerary?.stops.find((x) => x.id === s.id)?.species ?? rec?.species ?? []);
    const fishNames = fishList(names, t, ev.species_names);
    return s.of > 1 ? `${t("pointWord")} ${i + 1} — ${t("stopLabel", { n: s.n, of: s.of })} ${fishNames}` : `${t("pointWord")} ${i + 1} — ${zoneFish || t("fishingZone")}`;
  };
  const dist = (i: number, base: Position = from) => haversineKm(base.lat, base.lon, points[i][0], points[i][1]);
  const bearing = (i: number) => bearingDeg(from.lat, from.lon, points[i][0], points[i][1]);
  const target = points[index];
  const km = dist(index);
  const brg = bearing(index);
  const refresh = () => setQueue(loadQueue());
  const fmt = (x: number) => x.toFixed(1).replace(".", lang === "id" ? "," : ".");
  const clock = (d: Date) => d.toLocaleTimeString(locale(lang), { hour: "2-digit", minute: "2-digit" });

  const map = (
    <SeaMap bbox={pkg.pack.bbox} land={pkg.basemap} origin={ev.origin} candidates={ev.candidates} recommendedId={ev.recommended_id} vessel={fix} next={target ?? null} />
  );
  const status = (
    <div className="chips">
      <span className={`pill ${online ? "on" : "off"}`}><Icon name={online ? "wifi" : "wifioff"} size={15} />{online ? t("online") : t("offline")}</span>
      <span className={`pill ${fix ? "on" : "warn"}`}><Icon name="pin" size={15} />{fix ? t("gpsActive") : t("noGpsFix")}</span>
    </div>
  );

  const { caveats } = wording(pkg.outcome, pkg.mission.request.lang, lang, t);
  const planSaysGo = pkg.outcome.answer?.decision === "go";
  const allAcknowledged = caveats.every((_, i) => ack[i]);
  const record = (approved: boolean) => enqueue({
    kind: approved ? "departure" : "note", mission_id: pkg.mission.id,
    payload: { approved, package_sha256: pkg.sha256, zone_id: pkg.outcome.answer?.zone_id ?? null, plan_decision: pkg.outcome.answer?.decision ?? null, caveats_acknowledged: caveats.filter((_, i) => ack[i]), note: decisionNote || undefined, fix },
  });
  const decideToGo = () => { record(true); refresh(); setView("active"); };
  const decideNotToGo = () => { record(false); refresh(); go("/missions"); };
  const markArrival = () => {
    enqueue({ kind: "arrival", mission_id: pkg.mission.id, payload: { point: index, lat: target[0], lon: target[1], fix } });
    refresh();
    if (last) setView("sync");
    else { setIndex(index + 1); setView("active"); }
  };
  const logCatch = (e: React.FormEvent) => {
    e.preventDefault();
    const weight = parseFloat(kg.replace(",", "."));
    if (!(weight > 0)) { setError("enterWeight"); return; }
    setError(null);
    enqueue({ kind: "catch", mission_id: pkg.mission.id, payload: { weight_kg: weight, species: fish || undefined, notes: notes || undefined, point: index, fix } });
    setKg(""); setFish(""); setNotes(""); refresh(); setMsg(["savedOffline"]);
  };
  const sync = async () => {
    setError(null); setMsg(null);
    try {
      const res = await api.syncTrips(queue);
      removeFromQueue(queue.map((q) => q.id));
      markDone(pkg.mission.id);
      setMsg(["syncOk", { n: res.received, d: res.duplicates }]);
      refresh();
    } catch (e) {
      setError(e);
    }
  };
  const kindLabel = (k: TripEvent["kind"]) => (k === "catch" ? t("kindCatch") : k === "arrival" ? t("kindArrival") : k === "departure" ? t("kindDeparture") : k === "return" ? t("kindReturn") : t("kindNote"));
  const kindIcon = (k: TripEvent["kind"]) => (k === "catch" ? "fish" : k === "arrival" ? "pin" : "boat");

  // ---- 1. start
  if (view === "start") {
    return (
      <Screen title={t("startNavTitle")} back={() => go("/missions")}>
        {expired && <p className="error" role="alert">{t("packageOld", { layer: code(t, "layer", expired) })}</p>}
        <div className="grid-2">
          <div className="card">{map}</div>
          <div className="card">
            <div className="item" style={{ borderBottom: 0 }}>
              <IconTile name="fish" />
              <div className="grow"><h3>{missionName(pkg.mission.name, t)}</h3>{status}</div>
            </div>
            <div className="pick-row on" onClick={() => setView("active")}>
              <IconTile name="gps" />
              <div className="grow"><b>{labelOf(index)}</b><span className="muted small"><Icon name="pin" size={14} /> {fmt(km)} km · {t("bearing")} {Math.round(brg)}° ({compass(compassPoint(brg), t)})</span></div>
              <Icon name="chevron" />
            </div>
            <button className="secondary" onClick={() => { setPickIndex(index); setView("pick"); }}><Icon name="layers" size={18} /> {t("chooseOther")}</button>
            <div className="card tint" style={{ marginTop: 8 }}>
              <h3>{t("consentTitle")}</h3>
              <p className="muted small">{planSaysGo ? t("consentLead") : t("consentNoGo")}</p>
              {planSaysGo && caveats.map((c, i) => (
                <label key={i} className="check"><input type="checkbox" checked={!!ack[i]} onChange={(e) => setAck({ ...ack, [i]: e.target.checked })} /><span>{c}</span></label>
              ))}
              <input value={decisionNote} onChange={(e) => setDecisionNote(e.target.value)} placeholder={t("consentNote")} aria-label={t("consentNote")} />
              <button className="primary teal wide" disabled={!planSaysGo || !allAcknowledged} onClick={decideToGo}>{t("consentGo", { n: index + 1 })} <Icon name="arrow" /></button>
              {planSaysGo && !allAcknowledged && <p className="muted small">{t("consentMustAck")}</p>}
              <button className="secondary" onClick={decideNotToGo}>{t("consentStay")}</button>
            </div>
            <p className="muted small">{t("straightLine")}</p>
          </div>
        </div>
      </Screen>
    );
  }

  // ---- 2. active navigation
  if (view === "active") {
    const near = fix !== null && km < 0.5;
    return (
      <Screen title={t("gpsNavTitle")}>
        {status}
        {expired && <p className="error" role="alert">{t("packageOld", { layer: code(t, "layer", expired) })}</p>}
        <div className="grid-2">
          <div className="card">{map}</div>
          <div className="card" style={{ background: "transparent", border: 0, boxShadow: "none", padding: 0 }}>
            <p style={{ textAlign: "center", margin: 0 }}><span className="pill teal">{t("pointOf", { i: index + 1, n })}</span></p>
            <div className="metrics">
              <div><small><Icon name="pin" size={14} /> {t("distLabel")}</small><b>{fmt(km)}</b> <small>km</small></div>
              <div><small><Icon name="navigate" size={14} /> {t("bearing")}</small><b>{Math.round(brg)}°</b> <small>{compass(compassPoint(brg), t)}</small></div>
              <div><small><Icon name="gps" size={14} /> {t("speedLabel")}</small><b>{speed !== null && speed >= 0 ? fmt(speed * KNOT) : "—"}</b> <small>{t("knots")}</small></div>
            </div>
            {!fix && <p className="muted small" style={{ textAlign: "center" }}>{t("distanceFromOrigin")}</p>}
            {near && <div className="banner go"><strong>{t("nearPoint")}</strong></div>}
            <div className="nav-actions">
              <button className="btn-teal" onClick={() => { setPickIndex(index); setView("pick"); }}><Icon name="navigate" size={20} />{t("nextPointBtn")}</button>
              <button className="btn-white" onClick={() => setView("catch")}><Icon name="note" size={20} />{t("logResult")}</button>
              <button className="btn-red" onClick={() => setView("sync")}><Icon name="stop" size={20} />{t("endTrip")}</button>
            </div>
            <button className="link" onClick={() => { setArrivedAt(new Date()); setView("arrive"); }}>{t("arrived")}</button>
          </div>
        </div>
      </Screen>
    );
  }

  // ---- 3. pick the next point
  if (view === "pick") {
    return (
      <Screen title={t("pickNextTitle")} lead={t("pickNextLead")} back={() => setView("active")}>
        <div className="card">
          {points.map((_p, i) => (
            <label key={i} className={`pick-row ${pickIndex === i ? "on" : ""}`}>
              <IconTile name="pin" />
              <div className="grow">
                <b>{labelOf(i)}</b>
                {i === index ? <span className="pill teal">{t("currentTarget")}</span> : i === index + 1 ? <span className="pill teal">{t("recommendedNext")}</span> : <span className="pill">{t("alternative")}</span>}
                <div className="muted small"><Icon name="navigate" size={14} /> ≈ {fmt(dist(i))} km</div>
              </div>
              <input type="radio" name="pt" checked={pickIndex === i} onChange={() => setPickIndex(i)} />
            </label>
          ))}
          <p className="muted small"><Icon name="info" size={16} /> {t("recalcNote")}</p>
          <button className="primary wide" onClick={() => { setIndex(pickIndex); setView("active"); }}><Icon name="navigate" size={18} /> {t("navToPoint")}</button>
          <button className="link" onClick={() => setView("active")}>{t("cancel")}</button>
        </div>
      </Screen>
    );
  }

  // ---- 4. arrived
  if (view === "arrive") {
    return (
      <Screen title={t("arrivedTitle")} lead={t("arrivedLead")} back={() => setView("active")}>
        <div className="card tint item" style={{ borderBottom: 0 }}>
          <IconTile name="pin" />
          <div><span className="muted small">{t("youArrivedAt")}</span><h3>{labelOf(index)}</h3></div>
        </div>
        <div className="grid-2">
          <div className="card">{map}</div>
          <div className="card">
            <div className="item"><IconTile name="clock" /><div className="grow"><span className="muted small">{t("arrivalTime")}</span><b>{clock(arrivedAt ?? new Date())}</b></div></div>
            <div className="item"><IconTile name="pin" /><div className="grow"><span className="muted small">{t("locationLabel")}</span><b>{labelOf(index)}</b><span className="muted small">{target[0].toFixed(4)}, {target[1].toFixed(4)}</span></div></div>
            <button className="primary wide" onClick={markArrival}><Icon name="check" size={18} /> {t("markArrived")}</button>
            {!last && <button className="secondary" onClick={() => { setPickIndex(index + 1); setView("pick"); }}>{t("toNextPoint")}</button>}
            <button className="link" onClick={() => setView("active")}>{t("backToNav")}</button>
          </div>
        </div>
      </Screen>
    );
  }

  // ---- 5. log a catch
  if (view === "catch") {
    const options = [...new Set([...Object.values(ev.species_names), ...(fish && !Object.values(ev.species_names).includes(fish) ? [fish] : [])])];
    return (
      <Screen title={t("catchTitle")} lead={t("catchLead")} back={() => setView("active")}>
        <form className="card" onSubmit={logCatch}>
          <div className="chips">
            <span className={`pill ${online ? "on" : "off"}`}><Icon name={online ? "wifi" : "wifioff"} size={15} />{online ? t("online") : t("offline")}</span>
            <span className="pill teal"><Icon name="clock" size={15} />{clock(new Date())}</span>
          </div>
          <label>{t("activeWaypoint")}
            <div className="field"><Icon name="pin" /><input readOnly value={`${labelOf(index)}  ·  ${target[0].toFixed(4)}, ${target[1].toFixed(4)}`} /></div>
          </label>
          <label>{t("fishType")}
            <div className="field"><Icon name="fish" /><select value={fish} onChange={(e) => setFish(e.target.value)}><option value="">{t("chooseFish")}</option>{options.map((o) => <option key={o} value={o}>{fishName(Object.keys(ev.species_names).find((id) => ev.species_names[id] === o) ?? "", t, o)}</option>)}</select></div>
          </label>
          <label>{t("weightKg")}
            <div className="field"><Icon name="scale" /><input inputMode="decimal" value={kg} onChange={(e) => setKg(e.target.value)} placeholder={t("enterWeight")} /></div>
          </label>
          <label>{t("conditionNotes")}<textarea value={notes} onChange={(e) => setNotes(e.target.value)} placeholder={t("notesPlaceholder")} /></label>
          <button className="primary wide"><Icon name="download" size={18} /> {t("saveOffline")}</button>
          <button type="button" className="secondary" onClick={() => setView("active")}><Icon name="navigate" size={18} /> {t("continueNav")}</button>
          {msg && <p className="ok-note">{msg}</p>}
          <ErrorNote error={error} />
        </form>
      </Screen>
    );
  }

  // ---- 6. sync
  return (
    <Screen title={t("syncTitle")} lead={t("syncLead")} back={() => setView("active")}>
      <div className="card tint item" style={{ borderBottom: 0 }}>
        <IconTile name="note" />
        <div><h3>{t("recordsReady", { n: queue.length })}</h3><span className="muted small">{t("missionLabel")}: {missionName(pkg.mission.name, t)}</span></div>
      </div>
      <div className="card">
        <h3>{t("recordList")}</h3>
        {queue.length === 0 && <p className="muted">{t("empty")}</p>}
        {queue.map((q, i) => (
          <div className="item" key={q.id}>
            <IconTile name={kindIcon(q.kind)} />
            <div className="grow"><b>{t("setWord")} {i + 1} — {kindLabel(q.kind)}</b>
              <span className="muted small"><Icon name="calendar" size={13} /> {new Date(q.recorded_at).toLocaleString(locale(lang))}</span></div>
            <span className="pill on"><span className="dot" />{t("readyToSend")}</span>
          </div>
        ))}
      </div>
      <div className="card">
        <div className="item" style={{ borderBottom: 0 }}><IconTile name="shield" /><div className="grow"><b>{t("readyToSync")}</b><span className="muted small">{t("secureNote")}</span></div></div>
        <button className="primary wide" onClick={sync} disabled={!queue.length || !online || !user}><Icon name="sync" size={18} /> {t("syncNowBtn")}</button>
        <button className="secondary" onClick={() => go("/missions")}>{t("saveForLater")}</button>
        {!user && queue.length > 0 && <p className="muted small">{t("signInNeeded")}</p>}
        {msg && <p className="ok-note">{msg}</p>}
        <ErrorNote error={error} />
      </div>
    </Screen>
  );
}
