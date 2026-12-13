/* Everything a fisher needs before leaving, on one page. */
import { useEffect, useState, type ReactNode } from "react";
import { createPortal } from "react-dom";
import { Link, useNavigate } from "react-router-dom";
import { Icon } from "../brand";
import { AskPanel } from "../dash/AskPanel";
import { Bell } from "../dash/Bell";
import { VERDICT } from "../dash/format";
import { Advice, SafeRoute, Weather } from "../dash/Week";
import { dateOf } from "../departure";
import { api, hasToken } from "../api";
import { useI18n } from "../i18n";
import { code, errorText, fishList, locale, missionName, portName, regionName } from "../names";
import { Warnings, WhyLine } from "../dash/Why";

/** within this distance of a landing site the phone counts as being at it */
const AT_TPI_KM = 0.5;
import { loadPackage, packageExpired } from "../offline";
import { alertsOf, useOutlook } from "../outlook";
import { departurePoint, usePlace } from "../place";
import { contains } from "../region";
import { trip, type Choice } from "../trip";
import type { AdviceBody } from "../types";
import { useBoat } from "../useBoat";

const scrollTo = (id: string) => document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });

export function Dashboard() {
  const { t, lang } = useI18n();
  const go = useNavigate();
  const { radius, hours, species } = trip;
  const spot = usePlace(radius);
  const { fix, gps, pack, ref, ranked, showPorts, region } = spot;
  const boat = useBoat(ref);
  const [choice, setChoice] = useState<Choice | null>(trip.choice);
  const [syncing, setSyncing] = useState(false);
  const [askOpen, setAskOpen] = useState(false);
  const [date, setDate] = useState("");
  const [slot, setSlot] = useState<HTMLElement | null>(null);
  useEffect(() => setSlot(document.getElementById("bell-slot")), []);

  const { from, origin, me } = departurePoint(spot, choice);
  const originName = from ? portName(from, lang) : t(choice?.kind === "custom" && !(me && choice.lat === me.lat && choice.lon === me.lon) ? "chosenPoint" : "myPosition");
  const covered = !!origin && !!pack && contains(pack, origin);
  const body: AdviceBody | null = covered && spot.settled && ref ? {
    origin, vessel: boat.vessel, boat: boat.specs, species: species.length ? species : undefined,
    fishing_hours: hours, radius_km: radius, pack: pack.id, lang,
  } : null;
  const week = useOutlook(body);
  const outlook = week.data;
  const day = outlook?.days.find((d) => d.date === date) ?? outlook?.days.find((d) => d.date === outlook.best_date) ?? outlook?.days[0];
  const today = outlook?.days[0];
  const alerts = alertsOf(outlook, boat.boat, boat.fuel, hours, radius);

  const pkg = loadPackage();
  const nearest = ranked.find((p) => p.id !== "launch"); // open water is a start point, not a landing port
  const pick = (next: Choice | null) => { trip.choice = next; setChoice(next); setDate(""); };
  const planDay = (d: string) => {
    trip.choice = from ? { kind: "port", id: from.id } : origin ? { kind: "custom", ...origin } : null;
    Object.assign(trip, d === dateOf("today", "") ? { day: "today" } : d === dateOf("tomorrow", "") ? { day: "tomorrow" } : { day: "date", date: d }, { time: "auto" });
    go("/search");
  };
  const n = (v: number) => v.toLocaleString(locale(lang), { maximumFractionDigits: v < 10 ? 1 : 0 });
  const land = outlook?.on_land ?? null;
  // where the phone is against the nearest landing site, for the note above the week's advice
  const nearTpi = ranked.find((p) => p.id !== "launch");
  const atTpi = !!from || (!!nearTpi && nearTpi.km !== null && nearTpi.km <= AT_TPI_KM);
  const dayNote = (() => {
    if (!day || land || day.verdict === "unknown") return null;
    const meters = nearTpi?.km != null ? Math.round(nearTpi.km * 1000) : null;
    const distance = meters === null ? "" : meters < 1000 ? `${meters} m` : `${n(nearTpi!.km!)} km`;
    if (!atTpi && nearTpi) {
      const place = portName(nearTpi, lang);
      if (day.verdict === "no_go") {
        const cause = day.why ? <WhyLine why={day.why} /> : day.blockers[0] ? code(t, "why", day.blockers[0]) : t("whyRough");
        return <div className="d-note bad"><Icon name="warn" size={20} /><p>{t("noteFarNoGo", { d: distance, p: place })} <span>{cause}</span></p></div>;
      }
      return (
        <div className="d-note ok"><Icon name="pin" size={20} />
          <p>{t("noteFarGo", { d: distance, p: place })}{" "}
            <button type="button" className="h-link" onClick={() => spot.startGps(true)}>{t("refreshLocation")}</button></p>
        </div>
      );
    }
    if (day.verdict !== "go") return null;
    const best = day.spots[0];
    const w = day.weather;
    const reasons = [
      best ? t("goFish", { f: fishList(best.species, t, outlook?.species_names), km: n(best.distance_km) }) : null,
      w && w.max_wave_m !== null ? t("goSea", { w: n(w.max_wave_m), v: n(w.max_wind_ms ?? 0) }) : null,
      best ? t("goTrip", { h: n(best.hours_total), l: n(best.fuel_required_l) }) : null,
      day.spots.length > 1 ? t("goMore", { n: day.spots.length }) : null,
    ].filter(Boolean);
    return (
      <div className="d-note ok"><Icon name="fish" size={20} />
        <div>
          <p><b>{t(day.storm ? "goNowStorm" : "goNow")}</b></p>
          <ul>{reasons.map((r) => <li key={r as string}>{r}</li>)}</ul>
          <Warnings list={day.warnings} />
          <Link to="/data" className="h-more">{t("seeAllOnMap")}<Icon name="chevron" size={16} /></Link>
        </div>
      </div>
    );
  })();
  // on land there is no advice: say how far the sea is and let the fisher pick the landing site to ride to
  const landBox = land && (
    <div className="d-land" role="status">
      <p><b>{t("landNoAdvice", { km: land.water_km === null ? "—" : n(land.water_km) })}</b></p>
      {land.ports.length ? (
        <>
          <p className="muted small">{t("landPickTpi")}</p>
          <div className="d-land-ports">
            {land.ports.map((p) => (
              <button key={p.id} type="button" className="secondary" onClick={() => pick({ kind: "port", id: p.id })}>
                <Icon name="port" size={18} /><span>{p.name}</span><small>{n(p.km)} km</small>
              </button>
            ))}
          </div>
        </>
      ) : <p className="muted small">{t("landNoTpi")}</p>}
    </div>
  );

  // when the region's sea data was last brought up to date on the server, in the phone's own calendar
  const builtAt = pack?.built_at ? new Date(pack.built_at) : null;
  const ddmmyyyy = (d: Date) => `${String(d.getDate()).padStart(2, "0")}/${String(d.getMonth() + 1).padStart(2, "0")}/${d.getFullYear()}`;
  const syncedToday = !!builtAt && ddmmyyyy(builtAt) === ddmmyyyy(new Date());
  const syncedOn = builtAt ? ddmmyyyy(builtAt) : "–";
  const sync = async () => {
    if (!pack) return;
    setSyncing(true);
    try {
      if (hasToken()) {  // a signed-in user can ask the server to fetch the newest sea data first
        await api.refreshPack(pack.id).catch(() => undefined);
        for (let i = 0; i < 60; i++) {
          await new Promise((r) => setTimeout(r, 5000));
          const job = await api.connectorJob().catch(() => null);
          if (!job || job.state !== "running") break;
        }
      }
    } finally {
      spot.retry();
      week.retry();
      setSyncing(false);
    }
  };

  // why there is no week to show yet
  const waiting = week.error ? (
    <div className="h-box bad" role="alert">
      <Icon name="warn" />
      <div>
        <b>{errorText(week.error, t)}</b>
        <p>{t("offlineAdvice")} <Link to="/missions">{t("openSaved")}</Link></p>
        <button type="button" className="h-again" onClick={week.retry}>{t("retry")}<Icon name="sync" /></button>
      </div>
    </div>
  ) : week.loading ? (
    <div className="d-wait" role="status"><div className="spinner" /><b>{t("weekLoading")}</b><span>{t("weekLoadingNote")}</span></div>
  ) : spot.loadError ? (
    <div className="h-warn">{t("noteApi")} <button type="button" onClick={spot.retry}>{t("retry")}</button></div>
  ) : (
    <p className="h-box">
      <Icon name="pin" />
      <span>{t(spot.here?.status === "building" ? "regionBuilding" : !origin ? (gps === "wait" ? "gpsWaiting" : "weekNeedPlace") : spot.outside ? "weekNoData" : "weekPreparing")}</span>
    </p>
  );
  const section = (id: string, icon: string, title: string, content: ReactNode) => (
    <div className="h-card d-section" id={id} aria-busy={week.loading}>
      <h2><Icon name={icon} />{title}</h2>
      {content}
    </div>
  );

  return (
    <section className="dash">
      {slot && createPortal(<Bell alerts={alerts} checking={week.loading} />, slot)}
      <div className="d-col d-first">
        <div className="d-hero">
          {outlook?.warnings.map((w, i) => (
            <p className="d-warning" key={i} role="alert"><Icon name="warn" size={18} /><span><b>{t("alertWarning", { issuer: w.issuer })}</b> {w.text}</span></p>
          ))}
          <h1>{t("readyTitle")}</h1>
          <p className="d-sub">{t("readySub")}</p>
          <dl>
            <div><dt><Icon name="port" size={18} />{t(fix ? "nearestTpi" : "departPort")}</dt>
              <dd>{fix && nearest ? `${portName(nearest, lang)} · ${n(nearest.km!)} km` : !fix && from ? portName(from, lang) : t(gps === "wait" ? "gpsWaiting" : fix && ref ? "noTpiListed" : "notChosen")}</dd></div>
            <div><dt><Icon name="gps" size={18} />GPS</dt>
              <dd>{fix?.source === "gps" ? t("gpsOn") : fix ? t("gpsManual") : t(gps === "wait" ? "gpsWaiting" : "gpsOff")}</dd></div>
            <div><dt><Icon name="sync" size={18} />{t("lastSync")}</dt>
              <dd className="d-sync">{!pack ? "–" : syncedToday ? t("dayToday") : (
                <>
                  <span>{syncedOn}</span>
                  <button type="button" onClick={sync} disabled={syncing} aria-busy={syncing}>{t(syncing ? "syncing" : "syncNow")}</button>
                </>
              )}</dd></div>
            <div><dt><Icon name="calendar" size={18} />{t("todayAdvice")}</dt>
              <dd>{today ? <button type="button" className={`d-verdict ${today.storm && today.verdict === "go" ? "unknown" : today.verdict}`} onClick={() => { setDate(today.date); scrollTo("advice"); }}>{t(today.storm && today.verdict === "go" ? "goStorm" : VERDICT[today.verdict])}</button> : week.loading ? t("checking") : "–"}</dd></div>
          </dl>
          {!fix && <button type="button" className="d-gps" onClick={() => spot.startGps(true)} disabled={gps === "wait"}><Icon name="gps" />{t(gps === "wait" ? "gpsWaiting" : "useGpsPhone")}</button>}
          {gps === "denied" && !fix && <p className="d-note" role="alert">{t("gpsDenied")}</p>}
          {(!fix || spot.outside) && spot.packs.length > 0 && (
            <label className="d-pick">
              <span>{t("regionLabel")}</span>
              <select value={region} onChange={(e) => { pick(null); trip.species = []; spot.update({ region: e.target.value }); }}>
                <option value="">{t(fix ? "regionAuto" : "regionChoose")}</option>
                {spot.packs.map((p) => <option key={p.id} value={p.id}>{regionName(p, t, lang)}</option>)}
              </select>
            </label>
          )}
          {showPorts && ranked.length > 0 && (
            <label className="d-pick">
              <span>{t("departFrom")}</span>
              <select value={from ? from.id : "me"} onChange={(e) => pick(e.target.value === "me" ? (me ? { kind: "custom", ...me } : null) : { kind: "port", id: e.target.value })}>
                {!from && !fix && <option value="me">{t("chosenPoint")}</option>}
                {fix && <option value="me">{t("myPosition")}</option>}
                {(fix ? [...spot.listed, ...(from && !spot.listed.some((p) => p.id === from.id) ? ranked.filter((p) => p.id === from.id) : [])] : ranked).map((p) => <option key={p.id} value={p.id}>{portName(p, lang)}{p.km === null ? "" : ` · ${n(p.km)} km`}</option>)}
              </select>
            </label>
          )}
          {pkg && (
            <div className="d-plan">
              <div>
                <small>{t("savedPlan")}</small>
                <b>{missionName(pkg.mission.name, t)}</b>
                {packageExpired(pkg) && <span className="pill warn">{t("needsUpdate")}</span>}
              </div>
              <button type="button" onClick={() => go("/navigate")}><Icon name="navigate" size={18} />{t("startNav")}</button>
            </div>
          )}
        </div>

        <h2 className="d-label">{t("mainActions")}</h2>
        <Link to="/search" className="d-action d-fishing">
          <Icon name="fish" size={30} />
          <span><b>{t("actFind")}</b><small>{t("actFindNote")}</small></span>
          <Icon name="chevron" />
        </Link>
        <div className="d-two">
          <Link to={pkg ? "/navigate" : "/missions"} className="d-tile">
            <span className="tile teal"><Icon name="compass" size={26} /></span>
            <b>{t("actNav")}</b><small>{t("actNavNote")}</small>
          </Link>
          <button type="button" className="d-tile" onClick={() => scrollTo("sea")}>
            <span className="tile teal"><Icon name="waves" size={26} /></span>
            <b>{t("actSea")}</b><small>{t("actSeaNote")}</small>
          </button>
        </div>
        <button type="button" className="d-action d-askbtn" aria-expanded={askOpen} aria-controls="ask" onClick={() => setAskOpen(!askOpen)}>
          <Icon name="mic" size={28} />
          <span><b>{t("actAsk")}</b><small>{t("actAskNote")}</small></span>
          <Icon name="chevron" className={askOpen ? "d-open" : ""} />
        </button>
        {askOpen && <AskPanel trip={body} />}
      </div>

      <div className="d-col d-weekcol">
        {section("sea", "cloud", t("weatherTitle"), outlook && day ? <Weather outlook={outlook} day={day} onDay={setDate} /> : waiting)}
        {section("advice", "spark", t("adviceTitle"), landBox || (outlook && day && origin ? <>{dayNote}<Advice outlook={outlook} day={day} onDay={setDate} origin={origin} /></> : waiting))}
        {section("route", "shield", t("routeTitle"), land ? <p className="muted">{t("landRouteWait")}</p> : outlook && day && origin
          ? <SafeRoute outlook={outlook} day={day} onDay={setDate} origin={origin} originName={originName} originIsPort={!!from} land={spot.land} radiusKm={radius} onPlan={planDay} />
          : waiting)}
      </div>

      <div className="d-col d-last">
        <h2 className="d-label">{t("moreMenu")}</h2>
        <nav className="d-menu" aria-label={t("moreMenu")}>
          {([
            ["/history", "history", "menuLog", "menuLogNote"],
            ["/offline", "download", "menuOffline", "menuOfflineNote"],
            ["/missions#saved", "calendar", "menuPlans", "menuPlansNote"],
            ["/move", "navigate", "menuMove", "menuMoveNote"],
            ["/gear", "check", "menuGear", "menuGearNote"],
            ["/settings", "gear", "menuSettings", "menuSettingsNote"],
            ["/help", "help", "menuHelp", "menuHelpNote"],
          ] as const).map(([to, icon, title, note]) => (
            <Link key={to} to={to}>
              <span className="tile teal"><Icon name={icon} size={22} /></span>
              <span><b>{t(title)}</b><small>{t(note)}</small></span>
              <Icon name="chevron" />
            </Link>
          ))}
        </nav>
      </div>
    </section>
  );
}
