/* Where the fisher is: live GPS, the data region that covers it, that region's ports and coastline. */
import { useCallback, useEffect, useRef, useState } from "react";
import { api, type Reference } from "./api";
import { haversineKm } from "./geo";
import { useI18n } from "./i18n";
import { contains, regionFor } from "./region";
import type { Choice } from "./trip";
import type { GeoJSON, PackSummary, Port, Position, RegionAt } from "./types";

export const PORT_REACH_KM = 50;

export type Fix = Position & { source: "gps" | "manual" };

/** Survives a visit to another screen. */
const place = { fix: null as Fix | null, region: "", manual: { lat: "", lon: "" } };

export function usePlace(radius: number, { locate = true, region: wanted }: { locate?: boolean; region?: string } = {}) {
  const { t } = useI18n();
  const [state, setState] = useState({ ...place });
  const [packs, setPacks] = useState<PackSummary[]>([]);
  const [here, setHere] = useState<RegionAt | null>(null);
  const [hereFailed, setHereFailed] = useState(false);
  const [ref, setRef] = useState<Reference | null>(null);
  const [land, setLand] = useState<GeoJSON | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [gps, setGps] = useState<"idle" | "wait" | "denied" | "nofix">("idle");
  const { fix, manual } = state;
  const region = wanted || state.region; // a plan keeps the region its places are in
  const pack = regionFor(packs, region, fix, here?.status === "ready" ? here.pack : undefined);

  const update = useCallback((patch: Partial<typeof place>) => {
    Object.assign(place, patch);
    setState((s) => ({ ...s, ...patch }));
  }, []);

  useEffect(() => {
    setLoadError(false);
    api.packs().then(setPacks).catch(() => setLoadError(true));
  }, [attempt]);
  // ask the server for data around the phone; where none is installed it is fetched now, so poll until it is ready
  const lat = fix?.lat, lon = fix?.lon;
  useEffect(() => {
    if (lat === undefined || lon === undefined) return;
    let live = true;
    let timer: ReturnType<typeof setTimeout>;
    setHereFailed(false);
    const check = () => api.regionAt({ lat, lon }).then(async (r) => {
      if (!live) return;
      setHere(r);
      if (r.status === "building") timer = setTimeout(check, 5000);
      else if (r.pack) {
        const list = await api.packs();
        if (live) setPacks(list);
      }
    }).catch(() => { if (live) setHereFailed(true); });
    check();
    return () => { live = false; clearTimeout(timer); };
  }, [lat, lon]);
  const packId = pack?.id;
  useEffect(() => {
    if (!packId) return;
    let live = true;
    setRef(null);
    setLand(null);
    api.reference(packId).then((r) => live && setRef(r)).catch(() => live && setLoadError(true));
    api.basemap(packId).then((l) => live && setLand(l)).catch(() => undefined);
    return () => { live = false; };
  }, [packId, attempt]);

  const watch = useRef<number | null>(null);
  const stopGps = useCallback(() => {
    if (watch.current !== null) navigator.geolocation.clearWatch(watch.current);
    watch.current = null;
  }, []);
  // follow the phone's position while the screen is open; a position typed by hand is left alone until GPS is asked for again
  const startGps = useCallback((asked: boolean) => {
    if (!("geolocation" in navigator)) { setGps("denied"); return; }
    stopGps();
    if (asked && place.fix?.source === "manual") place.fix = null;
    setState((s) => ({ ...s, fix: place.fix }));
    setGps(place.fix ? "idle" : "wait");
    const onPosition = (p: GeolocationPosition) => {
        setGps("idle");
        const found = { lat: +p.coords.latitude.toFixed(5), lon: +p.coords.longitude.toFixed(5) };
        const old = place.fix;
        if (old && (old.source === "manual" || haversineKm(old.lat, old.lon, found.lat, found.lon) < 0.05)) return;
        update({ fix: { ...found, source: "gps" }, manual: { lat: String(found.lat), lon: String(found.lon) } });
    };
    // a rough position first: it arrives in a second or two, then the precise one replaces it
    navigator.geolocation.getCurrentPosition(onPosition, () => undefined, { enableHighAccuracy: false, maximumAge: 600_000, timeout: 8_000 });
    // code 1 = the person or the phone refused; 2 and 3 = no fix yet (indoors, GPS off): keep listening
    const onError = (e: GeolocationPositionError) => setGps(place.fix ? "idle" : e.code === 1 ? "denied" : "nofix");
    watch.current = navigator.geolocation.watchPosition(onPosition, onError, { enableHighAccuracy: true, maximumAge: 10_000, timeout: 30_000 });
  }, [stopGps, update]);
  useEffect(() => {
    if (!locate) return;
    startGps(false);
    return stopGps;
  }, [locate, startGps, stopGps]);

  const listedPorts = ref?.ports ?? pack?.ports ?? [];
  const launch = here?.status === "ready" && here.pack === pack?.id ? here.launch : null;
  // the closest open water is always offered, so a coast without a listed harbour still has a starting point
  const ports: Port[] = launch && launch.km <= radius ? [...listedPorts, { id: "launch", name: t("launchName"), lat: launch.lat, lon: launch.lon }] : listedPorts;
  const ranked = ports
    .map((p) => ({ ...p, km: fix ? haversineKm(fix.lat, fix.lon, p.lat, p.lon) : null }))
    .sort((a, b) => (a.km ?? 0) - (b.km ?? 0));
  // a small boat leaves from a landing site close to home: only those within PORT_REACH_KM are offered
  const near = ranked.filter((p) => p.km === null || p.km <= Math.min(radius, PORT_REACH_KM));

  return {
    packs, here, pack, ref, land, loadError, retry: () => setAttempt((a) => a + 1),
    fix, region, manual, gps, startGps, update,
    ports, ranked, near,
    listed: near.length ? near : ranked.slice(0, 1),
    showPorts: !!fix || !!region, // a region picked by hand is a choice of its own
    outside: !!fix && !!pack && !contains(pack, fix),
    /** false while the server has not yet said which data covers the phone */
    settled: !fix || !!region || hereFailed || (!!here && here.status !== "building"),
  };
}

/** Where a trip starts: the port picked, else the nearest one, else the phone itself. */
export function departurePoint(spot: ReturnType<typeof usePlace>, choice: Choice | null) {
  const { fix, ranked, near, pack, region } = spot;
  const me: Position | null = fix ? { lat: +fix.lat.toFixed(3), lon: +fix.lon.toFixed(3) } : null;
  const inside = !!fix && !!pack && contains(pack, fix);
  const port = choice?.kind === "port" ? ranked.find((p) => p.id === choice.id) : undefined;
  const fallback = fix ? near[0] ?? (inside ? undefined : region ? ranked[0] : undefined) : region ? ranked[0] : undefined;
  const from = choice?.kind === "custom" ? undefined : port ?? fallback;
  const origin: Position | null = choice?.kind === "custom" ? { lat: choice.lat, lon: choice.lon } : from ? { lat: from.lat, lon: from.lon } : me;
  return { from, origin, me };
}
