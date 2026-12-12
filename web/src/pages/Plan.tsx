import { useEffect, useMemo, useState } from "react";
import { api, type Reference } from "../api";
import { Icon, IconTile } from "../brand";
import { ErrorNote } from "../components";
import { useI18n } from "../i18n";
import { useSession } from "../state";
import type { AdviceBody, PackSummary, Position } from "../types";
import { Result } from "./Result";

const defaultDeparture = () => {
  const d = new Date(Date.now() + 6 * 3600_000);
  d.setMinutes(0, 0, 0);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
};

export function Plan() {
  const { t, lang } = useI18n();
  const { last, setLast, online } = useSession();
  const [pack, setPack] = useState<PackSummary | null>(null);
  const [ref, setRef] = useState<Reference | null>(null);
  const [pos, setPos] = useState<Position>({ lat: 5.578, lon: 95.323 });
  const [vessel, setVessel] = useState("perahu_5gt");
  const [species, setSpecies] = useState<string[]>([]);
  const [depart, setDepart] = useState(defaultDeparture);
  const [hours, setHours] = useState(4);
  const [radius, setRadius] = useState(100);
  const [stops, setStops] = useState(1);
  const [busy, setBusy] = useState(false);
  const [gps, setGps] = useState<"idle" | "wait" | "denied">("idle");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.packs().then((p) => setPack(p[0] ?? null)).catch(() => setError(t("noteApi")));
  }, [t]);
  useEffect(() => {
    if (pack) api.reference(pack.id).then(setRef).catch(() => undefined);
  }, [pack]);

  const outside = useMemo(() => {
    if (!pack) return false;
    const [w, s, e, n] = pack.bbox;
    return pos.lat < s || pos.lat > n || pos.lon < w || pos.lon > e;
  }, [pack, pos]);

  const useGps = () => {
    setGps("wait");
    navigator.geolocation.getCurrentPosition(
      (p) => { setPos({ lat: +p.coords.latitude.toFixed(5), lon: +p.coords.longitude.toFixed(5) }); setGps("idle"); },
      () => setGps("denied"),
      { enableHighAccuracy: true, timeout: 15_000 },
    );
  };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    const body: AdviceBody = {
      origin: pos, vessel, species: species.length ? species : undefined, fishing_hours: hours, radius_km: radius, stops, lang,
      depart_time: new Date(depart).toISOString(), pack: pack?.id,
    };
    try {
      setLast({ outcome: await api.advice(body), request: body });
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
    } finally {
      setBusy(false);
    }
  };

  const toggle = (id: string) => setSpecies((s) => (s.includes(id) ? s.filter((x) => x !== id) : [...s, id]));

  return (
    <section className="screen">
      <div className="screen-head">
        <IconTile name="fish" tone="navy" />
        <div><h2>{t("homeTitle")}</h2><p className="lead">{t("homeLead")}</p></div>
      </div>
      <div className="grid-2">
        <form className="card" onSubmit={submit}>
          <h3><Icon name="pin" size={18} /> {t("position")}</h3>
          <div className="row">
            <label>{t("lat")}<input type="number" step="0.0001" value={pos.lat} min={-90} max={90} onChange={(e) => setPos({ ...pos, lat: +e.target.value })} /></label>
            <label>{t("lon")}<input type="number" step="0.0001" value={pos.lon} min={-180} max={180} onChange={(e) => setPos({ ...pos, lon: +e.target.value })} /></label>
          </div>
          <div className="chips">
            <button type="button" className="chip pick" onClick={useGps} disabled={gps === "wait"}><Icon name="gps" size={16} /> {gps === "wait" ? t("gpsWaiting") : t("useGps")}</button>
            {ref?.ports.map((p) => (
              <button key={p.id} type="button" className="chip pick" onClick={() => setPos({ lat: p.lat, lon: p.lon })}>{p.name.split(",")[0]}</button>
            ))}
          </div>
          {gps === "denied" && <p className="error">{t("gpsDenied")}</p>}
          {outside && <p className="error">{pack?.name}</p>}

          <label>{t("vessel")}
            <div className="field"><Icon name="boat" />
              <select value={vessel} onChange={(e) => setVessel(e.target.value)}>
                {(ref?.vessels ?? []).map((v) => <option key={v.id} value={v.id}>{v.name_id} · {v.tank_l} L</option>)}
              </select>
            </div>
          </label>
          <fieldset><legend>{t("species")}</legend>
            <div className="chips">
              {(ref?.species ?? []).map((s) => (
                <button key={s.id} type="button" className={`chip pick ${species.includes(s.id) ? "on" : ""}`} aria-pressed={species.includes(s.id)} onClick={() => toggle(s.id)}>
                  {lang === "id" ? s.name_id.split(" (")[0] : s.name_en}
                </button>
              ))}
            </div>
          </fieldset>
          <div className="row">
            <label>{t("departAt")}<input type="datetime-local" value={depart} onChange={(e) => setDepart(e.target.value)} /></label>
            <label>{t("fishingHours")}<input type="number" min={0} max={24} step={0.5} value={hours} onChange={(e) => setHours(+e.target.value)} /></label>
          </div>
          <div className="row">
            <label>{t("radiusLabel")}<input type="number" min={5} max={500} step={5} value={radius} onChange={(e) => setRadius(Math.min(500, Math.max(5, +e.target.value || 100)))} /></label>
            <label>{t("stopsLabel")}
              <select value={stops} onChange={(e) => setStops(+e.target.value)}>
                {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}
              </select>
            </label>
          </div>
          <p className="muted small">{t("radiusHint")}</p>
          <div className="row" style={{ justifyContent: "space-between", alignItems: "center" }}>
            <span className={`pill ${online ? "on" : "off"}`}><span className="dot" />{online ? t("online") : t("offline")}</span>
          </div>
          <button className="primary wide" disabled={busy || !pack || outside}>{busy ? t("finding") : t("findTrip")} <Icon name="arrow" /></button>
          <ErrorNote error={error} />
        </form>
        <div>{last && pack ? <Result pack={pack} outcome={last.outcome} request={last.request} /> : <div className="card tint"><p className="lead">{t("homeEmpty")}</p></div>}</div>
      </div>
    </section>
  );
}
