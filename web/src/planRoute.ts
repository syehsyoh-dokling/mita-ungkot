/* The current plan's departure point, boat and computed route: shared by the Map and Plans screens. */
import { useEffect } from "react";
import { departurePoint, usePlace } from "./place";
import { contains } from "./region";
import { setPlan, trip, usePlan } from "./trip";
import { departAt, inVisitingOrder, remember, requestFor, useTrip } from "./tripplan";
import type { AdviceBody, GeoJSON, Lang, TripPlan } from "./types";
import { useBoat } from "./useBoat";

const LAND = "mitaungkot.planLand";
/** The coastline under the plan, kept on the device so the map still draws at sea. */
export const storedLand = (pack: string): GeoJSON | null => {
  try {
    const saved = JSON.parse(localStorage.getItem(LAND) ?? "null");
    return saved?.pack === pack ? saved.geojson : null;
  } catch {
    return null;
  }
};
export const keepLand = (pack: string, geojson: GeoJSON) => {
  try {
    localStorage.setItem(LAND, JSON.stringify({ pack, geojson }));
  } catch {
    /* storage full: the map draws without the coast when offline */
  }
};

export function usePlanRoute(lang: Lang) {
  const plan = usePlan();
  const spot = usePlace(trip.radius, { region: plan.points.length ? plan.pack : undefined });
  const boat = useBoat(spot.ref);
  const { from, origin, me } = departurePoint(spot, plan.from);
  const ready = !!origin && !!spot.pack && !!spot.ref && contains(spot.pack, origin) && (!plan.points.length || spot.pack.id === plan.pack);
  const body: AdviceBody | null = ready ? {
    origin, vessel: boat.vessel, boat: boat.specs, fuel_l: boat.fuel, fishing_hours: trip.hours, radius_km: trip.radius,
    pack: spot.pack!.id, lang, depart_time: departAt(plan.day, plan.date, plan.time),
  } : null;
  const request = body && plan.points.length ? requestFor(body, plan.points, !plan.ordered) : null;
  const computed = useTrip(request);

  useEffect(() => {
    if (spot.land && spot.pack && spot.pack.id === plan.pack) keepLand(plan.pack, spot.land);
  }, [spot.land, spot.pack, plan.pack]);

  // keep the answer with the plan, its places renamed to the order they are visited in
  const data = computed.data;
  useEffect(() => {
    if (!data || !request || !body) return;
    const ordered = inVisitingOrder(data);
    const points = data.order.map((i) => plan.points[i]);
    remember(requestFor(body, points, false), ordered);
    setPlan({ points, ordered: true, result: { request: body, data: ordered, at: Date.now() } });
  }, [data]); // eslint-disable-line react-hooks/exhaustive-deps

  // without signal the route computed earlier is still the best there is
  const fresh: TripPlan | null = data ? inVisitingOrder(data) : null;
  const kept = plan.result?.data.legs.length === plan.points.length + 1 ? plan.result : null;
  return {
    plan, spot, boat, from, origin, me, body,
    route: fresh ?? kept?.data ?? null,
    savedAt: !fresh && kept && (computed.error || spot.loadError) ? kept.at : null,
    loading: computed.loading,
    error: computed.error,
    retry: computed.retry,
  };
}
