import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../api";
import { BoatForm } from "../BoatForm";
import { FuelCard } from "../FuelCard";
import { dateOf, departureFields, openHours } from "../departure";
import { Icon } from "../brand";
import { haversineKm } from "../geo";
import { HomeMap, type Pin } from "../HomeMap";
import { useI18n } from "../i18n";
import { coords, errorText, fishList, fishName, locale, portName, regionName, vesselName } from "../names";
import { usePlace } from "../place";
import { FishPoints, RiskPoints, riskMarks } from "../PointLists";
import { contains } from "../region";
import { useSession } from "../state";
import { trip, type Choice } from "../trip";
import type { AdviceBody, Lang, Outcome, Position } from "../types";
import { useBoat } from "../useBoat";
import { Result } from "./Result";

/* One request per question: asking the same thing again while it runs joins it, and only the latest answer is shown. */
const flights = new Map<string, Promise<Outcome>>();
let latest = 0;
let pending: AdviceBody | null = null;

function ask(body: AdviceBody): Promise<Outcome> {
  const key = JSON.stringify(body);
  let flight = flights.get(key);
  if (!flight) {
    flight = api.advice(body);
    flights.set(key, flight);
    const done = () => void flights.delete(key);
    flight.then(done, done);
  }
  return flight;
}

const kilometres = (km: number, lang: Lang) => `${km.toLocaleString(locale(lang), { maximumFractionDigits: km < 10 ? 1 : 0 })} km`;

/** Zones of several species can sit on the same water: show each place once. */
function pinsFrom(outcome: Outcome, label: (n: number) => string, fishOf: (ids: string[]) => string): Pin[] {
  const ev = outcome.evidence;
  const open = outcome.status === "answered" && outcome.answer?.decision === "go";
  const ranked = [...ev.candidates].sort((a, b) =>
    Number(b.id === ev.recommended_id) - Number(a.id === ev.recommended_id) || Number(b.feasible) - Number(a.feasible) || b.habitat_score - a.habitat_score);
  const places: typeof ranked = [];
  for (const c of ranked) if (!places.some((p) => haversineKm(p.lat, p.lon, c.lat, c.lon) < 3)) places.push(c);
  let n = 0;
  return places.map((c) => {
    const ok = open && c.feasible;
    const fish = fishOf(c.species);
    if (ok) n++;
    return { lat: c.lat, lon: c.lon, ok, main: ok && c.id === ev.recommended_id, n: ok ? n : undefined, label: ok ? label(n) : "", title: `${ok ? label(n) + ": " : ""}${fish}` };
  });
}

export function Plan() {
  const { t, lang } = useI18n();
  const { last, setLast, online } = useSession();
  const [form, setForm] = useState({ ...trip });
  const [busy, setBusy] = useState(pending !== null);
  const [error, setError] = useState<unknown>(null);
  const [allPorts, setAllPorts] = useState(false);
  const [portsShown, setPortsShown] = useState(10);
  const { choice, species, day, date, time, hours, radius, stops } = form;
  const spot = usePlace(radius);
  const { packs, here, pack, ref, land, loadError, fix, region, manual, gps, startGps, ports, ranked, near, listed, showPorts, outside } = spot;
  const departDate = dateOf(day, date);
  const { vessel, base, boat, specs, fuel, typed: ownSpecs, setVessel, setFuel, setSpec } = useBoat(ref);
  const update = (patch: Partial<typeof trip>) => {
    Object.assign(trip, patch);
    setForm((f) => ({ ...f, ...patch }));
  };

  const run = useCallback((body: AdviceBody) => {
    const seq = ++latest;
    pending = body;
    setBusy(true);
    setError(null);
    setLast(null);
    ask(body).then(
      (outcome) => {
        if (seq !== latest) return;
        pending = null;
        setBusy(false);
        setLast({ outcome, request: body });
      },
      (err) => {
        if (seq !== latest) return;
        pending = null;
        setBusy(false);
        setError(err);
      },
    );
  }, [setLast]);
  useEffect(() => {
    if (pending) run(pending); // came back while the answer was still on its way
  }, [run]);

  const inside = (p: Position) => !pack || contains(pack, p);
  const originOf = (c: Choice | null): Position | null => {
    if (!c) return null;
    if (c.kind === "custom") return { lat: c.lat, lon: c.lon };
    const port = ports.find((p) => p.id === c.id);
    return port ? { lat: port.lat, lon: port.lon } : null;
  };
  const bodyFor = (c: Choice | null): AdviceBody | null => {
    const origin = originOf(c);
    return origin && {
      origin, vessel, boat: specs, fuel_l: fuel, species: species.length ? species : undefined, fishing_hours: hours, radius_km: radius, stops, lang,
      ...departureFields(departDate, time), pack: pack?.id,
    };
  };
  const search = (c: Choice) => {
    update({ choice: c });
    const body = bodyFor(c);
    if (body && !(busy && JSON.stringify(body) === JSON.stringify(pending))) run(body);
  };

  // another amount of fuel or another boat figure means another answer: ask again once the typing stops
  const asks = `${fuel}|${JSON.stringify(specs)}`;
  const asked_ = useRef(asks);
  useEffect(() => {
    if (asked_.current === asks) return;
    const timer = setTimeout(() => {
      asked_.current = asks;
      const body = choice && bodyFor(choice);
      if (body) run(body);
    }, 700);
    return () => clearTimeout(timer);
  }, [asks]); // eslint-disable-line react-hooks/exhaustive-deps

  const byHand = manual.lat.trim() !== "" && manual.lon.trim() !== "" && Math.abs(+manual.lat) <= 90 && Math.abs(+manual.lon) <= 180
    ? { lat: +manual.lat, lon: +manual.lon } : null;

  // the answer on screen belongs to the current choice; settings may have moved on since
  const origin = originOf(choice);
  const answer = last && origin && last.request.origin.lat === origin.lat && last.request.origin.lon === origin.lon ? last : null;
  const current = bodyFor(choice);
  // candidate hours drop out as the day goes by; only the last one tells which day was asked for
  const same = (b: AdviceBody) => JSON.stringify({ ...b, lang: undefined, depart_candidates: b.depart_candidates?.at(-1) });
  const changed = !!answer && !!current && same(current) !== same(answer.request);
  const picked = answer?.outcome.departure_choice;
  const asked: AdviceBody | null = answer && picked ? { ...answer.request, depart_time: picked.chosen, depart_candidates: undefined } : answer?.request ?? null;
  const clock = (iso: string) => new Date(iso).toLocaleString(locale(lang), { weekday: "long", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  const shownRadius = answer?.request.radius_km ?? radius;
  const pins = answer ? pinsFrom(answer.outcome, (n) => t("fishPoint", { n }), (ids) => fishList(ids, t, answer.outcome.evidence.species_names)) : [];
  const found = pins.filter((p) => p.ok).length;
  const offline = error instanceof ApiError && error.status === 0;
  const center = origin ?? (listed[0] ? { lat: listed[0].lat, lon: listed[0].lon } : null);
  const chosenPort = choice?.kind === "custom" ? null : ports.find((p) => p.id === choice?.id) ?? listed[0];
  const scrollTo = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
  const toggle = (id: string) => update({ species: species.includes(id) ? species.filter((s) => s !== id) : [...species, id] });

  return (
    <section className="home">
      <header className="h-hero">
        <span className="h-fish"><svg viewBox="0 0 48 48" aria-hidden><path d="M6 24c8-13 22-13 29-3l8-7v20l-8-7c-7 10-21 10-29-3z" fill="none" stroke="currentColor" strokeWidth="3.4" strokeLinejoin="round" /><circle cx="15" cy="22" r="2.4" fill="currentColor" /></svg></span>
        <div>
          <h1>{t("homeTitleA")} <em>{t("homeTitleB")}</em></h1>
          <p>{t("homeSub", { r: radius })}</p>
        </div>
        <img src="/home-lighthouse.webp" alt="" />
      </header>

      <div className="h-grid">
        <div className="h-col">
          <div className="h-when" id="when">
            <h2>{t("whenTitle")}</h2>
            <div className="h-card">
              <h3><Icon name="calendar" />{t("departPlan")}</h3>
              <div className="h-days" role="group" aria-label={t("departPlan")}>
                {(["today", "tomorrow", "date"] as const).map((d) => (
                  <button key={d} type="button" className={day === d ? "on" : ""} aria-pressed={day === d}
                    onClick={() => update({ day: d, time: "auto", ...(d === "date" && !date ? { date: dateOf("tomorrow", "") } : {}) })}>
                    {t(d === "today" ? "dayToday" : d === "tomorrow" ? "dayTomorrow" : "dayPick")}
                  </button>
                ))}
              </div>
              {day === "date" && <input type="date" className="h-date" aria-label={t("dayPick")} value={departDate} min={dateOf("today", "")} onChange={(e) => update({ date: e.target.value, time: "auto" })} />}
              <label className="h-time">
                <span><Icon name="clock" size={18} />{t("departAt")}</span>
                <select value={time} onChange={(e) => update({ time: e.target.value })}>
                  <option value="auto">{t("timeAuto")}</option>
                  {openHours(departDate).map((h) => <option key={h} value={String(h)}>{String(h).padStart(2, "0")}:00</option>)}
                </select>
              </label>
              {picked && asked?.depart_time && (
                <p className="h-hint" role="status">{t(picked.safe_zone ? "timePicked" : "timeNoneSafe", { at: clock(asked.depart_time), n: picked.considered })}</p>
              )}
              {changed && !busy && <button type="button" className="h-again h-changed" onClick={() => choice && search(choice)}>{t("changedAgain")}<Icon name="sync" /></button>}
            </div>
          </div>

          <div className="h-card h-where">
            <h2><Icon name="pin" />{t("yourLocation")}</h2>
            <button type="button" className="h-gps" onClick={() => startGps(true)} disabled={gps === "wait"}><Icon name="gps" size={24} />{gps === "wait" ? t("gpsWaiting") : t("useGpsPhone")}</button>
            <p className="h-detected" aria-live="polite">
              <Icon name="pin" size={16} />
              {fix ? t(fix.source === "gps" ? "detectedAt" : "manualAt", { p: coords(fix, lang) }) : t("notDetected")}
            </p>
            {gps === "denied" && <p className="h-warn" role="alert">{t("gpsDenied")}</p>}
            {here?.status === "building" && <p className="h-hint" role="status">{t("regionBuilding")}</p>}
            {here?.status === "unavailable" && here.reason && <p className="h-warn">{t(here.reason === "daily_limit" ? "regionLimit" : "regionNone")}</p>}
            {outside && pack && here?.status !== "building" && <p className="h-warn">{t("outsidePack", { name: regionName(pack, t, lang) })}</p>}
            {packs.length > 1 && (
              <label className="h-region">
                <span>{t("regionLabel")}</span>
                <select value={region} onChange={(e) => { latest++; pending = null; setBusy(false); setLast(null); spot.update({ region: e.target.value }); update({ choice: null, species: [] }); }}>
                  <option value="">{t("regionAuto")}</option>
                  {packs.map((p) => <option key={p.id} value={p.id}>{regionName(p, t, lang)}</option>)}
                </select>
              </label>
            )}
          </div>

          <fieldset className="h-card h-ports">
            <legend className="h-sr">{t("nearTpi", { r: radius })}</legend>
            <h2 aria-hidden><Icon name="port" />{t("nearTpi", { r: radius })}</h2>
            {fix && !near.length && ranked.length > 0 && <p className="h-warn">{t("noTpiInRadius", { r: radius })}</p>}
            {!showPorts && <p className="h-hint" role="status">{t(gps === "wait" ? "gpsWaiting" : "tpiNeedGps")}</p>}
            {showPorts && (choice?.kind === "port" && !allPorts ? listed.filter((p) => p.id === choice.id) : listed.slice(0, portsShown)).map((p) => (
              <label key={p.id} className={choice?.kind === "port" && choice.id === p.id ? "on" : ""}>
                <input type="radio" name="tpi" checked={choice?.kind === "port" && choice.id === p.id} onChange={() => { setAllPorts(false); search({ kind: "port", id: p.id }); }} />
                <span className="h-port"><b>{portName(p, lang)}</b>{p.kind_name && <small>{p.kind_name}{p.district ? ` · ${p.district}` : ""}</small>}</span>
                {p.km !== null && <span aria-live="polite">• {kilometres(p.km, lang)}</span>}
              </label>
            ))}
            {showPorts && choice?.kind === "port" && !allPorts && listed.length > 1 && (
              <button type="button" className="h-more" onClick={() => setAllPorts(true)}>{t("changeTpi", { n: listed.length - 1 })}<Icon name="chevron" size={16} /></button>
            )}
            {showPorts && (choice?.kind !== "port" || allPorts) && listed.length > portsShown && (
              <button type="button" className="h-more" onClick={() => setPortsShown((n) => n + 10)}>{t("seeMore", { n: listed.length - portsShown })}<Icon name="chevron" size={16} /></button>
            )}
            {showPorts && pack?.ports_source && <p className="h-hint">{t("portsSource", { s: pack.ports_source })}</p>}
            {loadError && (
              <div className="h-warn">{t("noteApi")} <button type="button" onClick={spot.retry}>{t("retry")}</button></div>
            )}
          </fieldset>

          {showPorts && boat && fuel !== undefined && (
            <FuelCard boat={boat} fuel={fuel} hours={hours} radiusKm={radius} onFuel={setFuel} />
          )}

        </div>

        <div className="h-col">
          {!choice && <p className="h-box h-wait">{t(fix ? "pickTpi" : "waitGpsFirst")}</p>}
          {choice && <div className="h-card h-zones" id="fishmap" aria-busy={busy}>
            <h2><Icon name="fish" />{t(choice?.kind === "custom" ? "zonesTitleCustom" : "zonesTitle")}</h2>
            <div className="h-mapbox">
              {center && (
                <HomeMap land={land} center={center} radiusKm={shownRadius} radiusText={t("radiusBadge", { r: shownRadius })} pins={pins}
                  risks={riskMarks(answer?.outcome.evidence.hazard_points, t, lang)} riskText={t("riskLegend")}
                  centerIsPort={choice?.kind !== "custom"} centerLabel={choice?.kind === "custom" ? t("chosenPoint") : chosenPort ? portName(chosenPort, lang) : ""} />
              )}
              {busy && (
                <div className="h-loading" role="status">
                  <div className="spinner" /><b>{t("searching")}</b><span>{t("searchingNote")}</span>
                </div>
              )}
            </div>
            {pins.length > 0 && <p className="h-hint">{t("mapHint")}{pack && pack.id !== "id-aceh" && ` ${t("mapHintNew")}`}</p>}

            {!busy && !!error && (
              <div className="h-box bad" role="alert">
                <Icon name={offline ? "wifioff" : "warn"} />
                <div>
                  <b>{errorText(error, t)}</b>
                  {(offline || !online) && <p>{t("offlineAdvice")} <Link to="/missions">{t("openSaved")}</Link></p>}
                </div>
              </div>
            )}
            {!busy && choice && !answer && <button type="button" className="h-again" onClick={() => search(choice)}>{t("again")}<Icon name="arrow" /></button>}
          </div>}

          {answer && (origin ?? center) && <FishPoints outcome={answer.outcome} origin={(origin ?? center)!} pack={answer.request.pack ?? answer.outcome.pack} />}
          {answer && <RiskPoints outcome={answer.outcome} />}

          {answer && (
            <Result outcome={answer.outcome} request={asked ?? answer.request} places={pins.length} visit={found} radiusKm={shownRadius}
              onOtherTime={() => { scrollTo("when"); document.querySelector<HTMLButtonElement>(".h-days button.on")?.focus({ preventScroll: true }); }}
              onSeeMap={() => scrollTo("fishmap")} onFuel={() => scrollTo("fuel")} />
          )}

          <details className="h-card h-settings">
            <summary>
              <Icon name="boat" />
              <span><b>{t("tripSettings")}</b><small>{[boat && vesselName(boat, t), t("radiusBadge", { r: radius }), t("stopsShort", { n: stops })].filter(Boolean).join(" · ")}</small></span>
              <Icon name="chevron" className="h-turn" />
            </summary>
            <form onSubmit={(e) => { e.preventDefault(); if (choice) search(choice); }}>
              <label>{t("vessel")}
                <select value={vessel} onChange={(e) => setVessel(e.target.value)}>
                  {(ref?.vessels ?? []).map((v) => <option key={v.id} value={v.id}>{vesselName(v, t)} · {v.tank_l} L</option>)}
                </select>
              </label>
              {base && <BoatForm base={base} typed={ownSpecs} onSpec={setSpec} />}
              <fieldset><legend>{t("species")}</legend>
                <div className="chips">
                  {(ref?.species ?? []).map((s) => (
                    <button key={s.id} type="button" className={`chip pick ${species.includes(s.id) ? "on" : ""}`} aria-pressed={species.includes(s.id)} onClick={() => toggle(s.id)}>
                      {fishName(s.id, t, lang === "id" ? s.name_id : s.name_en)}
                    </button>
                  ))}
                </div>
              </fieldset>
              <div className="h-three">
                <label>{t("fishingHours")}<input type="number" min={0} max={24} step={0.5} value={hours} onChange={(e) => update({ hours: +e.target.value })} /></label>
                <label>{t("radiusLabel")}<input type="number" min={5} max={500} step={5} defaultValue={radius}
                  onChange={(e) => { const km = +e.target.value; if (km >= 5 && km <= 500) update({ radius: km }); }}
                  onBlur={(e) => { e.target.value = String(radius); }} /></label>
                <label>{t("stopsLabel")}
                  <select value={stops} onChange={(e) => update({ stops: +e.target.value })}>
                    {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}
                  </select>
                </label>
              </div>
              <p className="h-hint">{t("radiusHint")}</p>
              <fieldset><legend>{t("manualTitle")}</legend>
                <div className="h-two">
                  <label>{t("lat")}<input type="number" step="any" min={-90} max={90} value={manual.lat} onChange={(e) => spot.update({ manual: { ...manual, lat: e.target.value } })} /></label>
                  <label>{t("lon")}<input type="number" step="any" min={-180} max={180} value={manual.lon} onChange={(e) => spot.update({ manual: { ...manual, lon: e.target.value } })} /></label>
                </div>
                <div className="h-two">
                  <button type="button" className="secondary" disabled={!byHand} onClick={() => byHand && spot.update({ fix: { ...byHand, source: "manual" } })}>{t("useAsMine")}</button>
                  <button type="button" className="secondary" disabled={!byHand || !pack || !inside(byHand)} onClick={() => byHand && search({ kind: "custom", ...byHand })}>{t("searchHere")}</button>
                </div>
              </fieldset>
              <button className="h-again" disabled={!choice || busy}>{t("again")}<Icon name="arrow" /></button>
            </form>
          </details>
        </div>
      </div>
    </section>
  );
}
