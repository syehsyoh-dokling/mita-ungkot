/* "Navigasi Melaut": a compass that works offline. On land it points to the landing site, at sea to the next
   target. The target bearing stays locked to the map while the phone turns, so the fisher sees whether the boat
   is cutting west or south-west of the line. */
import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Icon } from "../brand";
import { bearingDeg, compassPoint, haversineKm } from "../geo";
import { useI18n } from "../i18n";
import { code, num, portName } from "../names";
import { departurePoint, usePlace } from "../place";
import { trip, usePlan } from "../trip";
import type { GeoJSON, Position } from "../types";
import { HOME } from "../paths";

const KEY = "mitaungkot.compass";
/** this close to a target counts as arrived */
const ARRIVED_KM = 0.3;

interface Target { id: string; label: string; lat: number; lon: number; kind: "tpi" | "point" }
interface Memo { tpi: Target | null; points: Target[]; reached: string[] }

const loadMemo = (): Memo => {
  try { return { tpi: null, points: [], reached: [], ...JSON.parse(localStorage.getItem(KEY) ?? "{}") }; } catch { return { tpi: null, points: [], reached: [] }; }
};
const saveMemo = (m: Memo) => { try { localStorage.setItem(KEY, JSON.stringify(m)); } catch { /* storage full */ } };

/** ray casting over the pack's land polygons ([lon, lat] rings) */
function onLand(land: GeoJSON | null, p: Position): boolean | null {
  if (!land) return null;
  const inRing = (ring: number[][]) => {
    let inside = false;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const [xi, yi] = ring[i], [xj, yj] = ring[j];
      if (yi > p.lat !== yj > p.lat && p.lon < ((xj - xi) * (p.lat - yi)) / (yj - yi) + xi) inside = !inside;
    }
    return inside;
  };
  const poly = (rings: number[][][]) => rings.length > 0 && inRing(rings[0]) && !rings.slice(1).some(inRing);
  return land.features.some((f) => {
    const g = f.geometry as { type: string; coordinates: unknown };
    if (g.type === "Polygon") return poly(g.coordinates as number[][][]);
    if (g.type === "MultiPolygon") return (g.coordinates as number[][][][]).some(poly);
    return false;
  });
}

export function Compass() {
  const { t, lang } = useI18n();
  const spot = usePlace(trip.radius, { locate: false });
  const plan = usePlan();
  const { from } = departurePoint(spot, trip.choice);
  const [memo, setMemo] = useState<Memo>(loadMemo);
  const [fix, setFix] = useState<Position | null>(null);
  const [gpsHeading, setGpsHeading] = useState<number | null>(null);
  const [heading, setHeading] = useState<number | null>(null);
  const [sensor, setSensor] = useState<"wait" | "on" | "none" | "ask">("wait");
  const [picked, setPicked] = useState<string | null>(null);
  const watch = useRef<number | null>(null);

  // what is known online is kept, so the compass still knows its targets without signal
  useEffect(() => {
    const tpi = from && from.id !== "launch" ? { id: from.id, label: portName(from, lang), lat: from.lat, lon: from.lon, kind: "tpi" as const } : memo.tpi;
    const points = plan.points.length
      ? plan.points.map((p, i) => ({ id: `p${i}`, label: t("fishPoint", { n: i + 1 }), lat: p.lat, lon: p.lon, kind: "point" as const }))
      : memo.points;
    const same = JSON.stringify(tpi) === JSON.stringify(memo.tpi) && JSON.stringify(points) === JSON.stringify(memo.points);
    if (!same) { const next = { ...memo, tpi, points }; setMemo(next); saveMemo(next); }
  }, [from?.id, plan.points.length, lang]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!navigator.geolocation) return;
    watch.current = navigator.geolocation.watchPosition(
      (p) => {
        setFix({ lat: p.coords.latitude, lon: p.coords.longitude });
        if (p.coords.heading !== null && !Number.isNaN(p.coords.heading) && (p.coords.speed ?? 0) > 0.8) setGpsHeading(p.coords.heading);
      },
      () => setFix(null),
      { enableHighAccuracy: true, maximumAge: 3000 },
    );
    return () => { if (watch.current !== null) navigator.geolocation.clearWatch(watch.current); };
  }, []);

  const listen = () => {
    const onTurn = (e: DeviceOrientationEvent & { webkitCompassHeading?: number }) => {
      const h = typeof e.webkitCompassHeading === "number" ? e.webkitCompassHeading : e.absolute && e.alpha !== null ? 360 - e.alpha : null;
      if (h !== null) { setHeading((h + 360) % 360); setSensor("on"); }
    };
    window.addEventListener("deviceorientationabsolute", onTurn as EventListener, true);
    window.addEventListener("deviceorientation", onTurn as EventListener, true);
    setTimeout(() => setSensor((s) => (s === "on" ? s : "none")), 2500);
    return () => {
      window.removeEventListener("deviceorientationabsolute", onTurn as EventListener, true);
      window.removeEventListener("deviceorientation", onTurn as EventListener, true);
    };
  };
  useEffect(() => {
    const D = window.DeviceOrientationEvent as unknown as { requestPermission?: () => Promise<string> } | undefined;
    if (D?.requestPermission) { setSensor("ask"); return; }  // iOS asks on a tap
    return listen();
  }, []);
  const askSensor = async () => {
    const D = window.DeviceOrientationEvent as unknown as { requestPermission?: () => Promise<string> };
    try { if ((await D.requestPermission?.()) === "granted") listen(); else setSensor("none"); } catch { setSensor("none"); }
  };

  // mark targets reached as the boat passes them
  useEffect(() => {
    if (!fix) return;
    const hit = memo.points.filter((p) => !memo.reached.includes(p.id) && haversineKm(fix.lat, fix.lon, p.lat, p.lon) <= ARRIVED_KM).map((p) => p.id);
    if (hit.length) { const next = { ...memo, reached: [...memo.reached, ...hit] }; setMemo(next); saveMemo(next); }
  }, [fix?.lat, fix?.lon]); // eslint-disable-line react-hooks/exhaustive-deps

  const land = fix ? onLand(spot.land, fix) : null;
  const atTpi = !!(fix && memo.tpi && haversineKm(fix.lat, fix.lon, memo.tpi.lat, memo.tpi.lon) <= ARRIVED_KM);
  const nextPoint = memo.points.find((p) => !memo.reached.includes(p.id)) ?? null;
  // on land: the landing site; at sea (or at the landing site): the next target
  const auto: Target | null = land === true && !atTpi ? memo.tpi ?? nextPoint : nextPoint ?? memo.tpi;
  const all = useMemo(() => [...(memo.tpi ? [memo.tpi] : []), ...memo.points], [memo]);
  const target = (picked && all.find((x) => x.id === picked)) || auto;

  const course = fix && target ? bearingDeg(fix.lat, fix.lon, target.lat, target.lon) : null;
  const km = fix && target ? haversineKm(fix.lat, fix.lon, target.lat, target.lon) : null;
  const facing = heading ?? gpsHeading;
  const off = course !== null && facing !== null ? ((course - facing + 540) % 360) - 180 : null;
  const dirName = (deg: number) => code(t, "dirl", compassPoint(deg));
  const n = (v: number, d = 1) => num(v, lang, d);
  const rose = facing ?? 0;

  return (
    <section className="screen c-compass">
      <h2><Icon name="compass" />{t("compassTitle")}</h2>
      <p className="muted small">{t("compassLead")}</p>

      <div className="c-targets" role="tablist" aria-label={t("compassTarget")}>
        {all.map((x) => (
          <button key={x.id} type="button" role="tab" aria-selected={target?.id === x.id} className={`chip ${target?.id === x.id ? "on" : ""} ${memo.reached.includes(x.id) ? "done" : ""}`}
            onClick={() => setPicked(picked === x.id ? null : x.id)}>
            <Icon name={x.kind === "tpi" ? "port" : "fish"} size={16} />{x.label}
          </button>
        ))}
      </div>
      {picked && <button type="button" className="h-link" onClick={() => setPicked(null)}>{t("compassAuto")}</button>}

      <div className="c-dial" aria-hidden="true">
        <svg viewBox="-110 -110 220 220">
          <g style={{ transform: `rotate(${-rose}deg)`, transition: "transform .2s linear" }}>
            <circle r="100" className="c-ring" />
            {Array.from({ length: 72 }, (_, i) => (
              <line key={i} x1="0" y1={-100} x2="0" y2={i % 9 === 0 ? -86 : -93} transform={`rotate(${i * 5})`} className={i % 18 === 0 ? "c-tick big" : "c-tick"} />
            ))}
            {(["N", "E", "S", "W"] as const).map((p, i) => (
              <text key={p} x="0" y="-70" transform={`rotate(${i * 90})`} className={p === "N" ? "c-n" : "c-l"}>{code(t, "dir", p)}</text>
            ))}
            {course !== null && (
              <g transform={`rotate(${course})`}>
                <line x1="0" y1="0" x2="0" y2="-96" className="c-line" />
                <path d="M0 -104 L9 -86 L-9 -86 Z" className="c-goal" />
              </g>
            )}
          </g>
          <path d="M0 -60 L10 -30 L0 -38 L-10 -30 Z" className="c-boat" />
          <circle r="4" className="c-hub" />
        </svg>
      </div>

      {!fix && <div className="card tint"><p>{t("compassNoGps")}</p></div>}
      {fix && !target && (
        <div className="card tint"><p>{t("compassNoTarget")}</p>
          <div className="w-actions"><Link to={HOME} className="secondary p-button">{t("chooseTpi")}</Link><Link to="/data" className="secondary p-button">{t("showFishPoints")}</Link></div>
        </div>
      )}
      {fix && target && course !== null && km !== null && (
        <div className="c-read">
          <div><small>{t("compassTo")}</small><b>{target.label}</b><span>{land === true && !atTpi && target.kind === "tpi" ? t("compassOnLand") : target.kind === "point" ? t("compassAtSea") : ""}</span></div>
          <div><small>{t("compassBearing")}</small><b>{Math.round(course)}°</b><span>{dirName(course)}</span></div>
          <div><small>{t("compassDistance")}</small><b>{km < 1 ? `${Math.round(km * 1000)} m` : `${n(km)} km`}</b></div>
          <div><small>{t("compassHeading")}</small><b>{facing === null ? "—" : `${Math.round(facing)}°`}</b><span>{facing === null ? "" : dirName(facing)}</span></div>
        </div>
      )}
      {off !== null && km !== null && km > ARRIVED_KM && (
        <p className={`c-steer ${Math.abs(off) <= 10 ? "ok" : "turn"}`}>
          {Math.abs(off) <= 10 ? t("compassOnCourse") : t(off > 0 ? "compassTurnRight" : "compassTurnLeft", { d: Math.round(Math.abs(off)) })}
        </p>
      )}
      {km !== null && km <= ARRIVED_KM && <p className="c-steer ok">{t("compassArrived")}</p>}
      {sensor === "ask" && <button type="button" className="primary" onClick={askSensor}>{t("compassEnable")}</button>}
      {sensor === "none" && <p className="muted small">{t(gpsHeading !== null ? "compassGpsHeading" : "compassNoSensor")}</p>}
      <p className="muted small">{t("compassOffline")}</p>
    </section>
  );
}
