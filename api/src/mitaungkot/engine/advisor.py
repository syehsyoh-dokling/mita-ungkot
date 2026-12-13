"""The evidence engine: turns a trip request plus a data pack into a verifiable evidence record.

Everything a final answer may claim (where, how far, how much fuel, which fish, which gear, is it
safe) is computed here, deterministically. A language model never computes; it only words an answer
that the harness checks against this record.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any

from ..i18n import DEFAULT_LANG, Lang, blocker_text
from . import fuel as fuel_engine
from . import hazards, seastate, sky
from . import season as season_table
from .geo import NM_KM, haversine_km
from .habitat import find_zones, habitat_fields, score_species
from .pack import Pack, PackError, parse_time
from .route import NoRouteError, RouteGrid, plan_route

#: layer -> (days after which confidence drops, days after which the layer is unusable).
#: SST: a 45-day Aceh test showed zones chosen from 1-day-old SST already lose ~20% of the fresh
#: habitat score, 3 days ~33%, and from 7 days on look like random zones. Chlorophyll changes slowly
#: (rank correlation 0.77 at 7 days) and its science-quality product lags about two weeks anyway.
#: Tuple = (aging after, degraded after, unusable after). Between "degraded" and "unusable" the layer is
#: still used but confidence drops to "low" and a caveat is mandatory. SST is fast and decides the zone,
#: so it has no degraded band. Chlorophyll has one because the public NRT feed lagged by weeks in Nov-Dec
#: 2026 (last scene 3 Nov) and the field persists slowly; 90 days is a hard stop.
FRESHNESS_DAYS: dict[str, tuple[float, float, float]] = {"sst": (2.0, 4.0, 4.0), "chlorophyll": (16.0, 30.0, 90.0)}
REQUIRED_STATIC = ("bathymetry", "reference")
MIN_HABITAT_SCORE = 0.5
ZONES_PER_SPECIES = 3
DEFAULT_RADIUS_KM = 100.0
MIN_STOP_SEPARATION_KM = 3.0  # two candidates closer than this are the same place for a multi-stop trip

#: candidate-level reason -> trip-level blocker code
CANDIDATE_TO_BLOCKER = {
    "fuel_exceeds_tank": "out_of_fuel_range",
    "wave_above_limit": "unsafe_weather",
    "wind_above_limit": "unsafe_weather",
    "rough_for_season": "unsafe_weather",
    "forecast_not_covering": "forecast_not_covering",
    "forecast_missing": "forecast_not_covering",
    "forecast_no_data_near_route": "forecast_not_covering",
    "no_route": "no_route",
    "official_warning": "official_warning",
    "tropical_storm": "tropical_storm",
}

#: A long-history reference: ``climate(variable, lat, lon, day, value=None)`` returns a baseline lookup or None.
Climate = Callable[..., dict[str, Any] | None]

#: A forecast that is both unusual for the season (above the 90th percentile of what that week has produced in
#: 20+ years) and already a large share of the vessel's limit is treated as unsafe, even though it is below the limit.
#: The forecast model runs low on waves (see seastate.WAVE_MARGIN), and a forecast this far into the tail is the case
#: where that error matters most. The shares are conservative starting values, not validated against Aceh records.
#: a tropical cyclone this close stops a trip; farther away (up to the feed's search radius) it is only a warning
STORM_THREAT_KM = 200.0
SEASON_TAIL_SHARE = {"wave_height": ("max_wave_m", "limit_wave_m", 0.6), "wind": ("max_wind_ms", "limit_wind_ms", 0.75)}

Evidence = dict[str, Any]


def iso(dt: datetime) -> str:
    return dt.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _blocker(code: str, lang: Lang, **fmt: object) -> dict[str, str]:
    return {"code": code, "message": blocker_text(code, lang, **fmt)}


def _region_limit(bbox: list[float], origin: tuple[float, float], reach_nm: float) -> dict[str, Any] | None:
    """Edges of the downloaded region that lie closer than the boat's reach, or None."""
    west, south, east, north = bbox
    lat, lon = origin
    scale = 60.0 * math.cos(math.radians(lat))
    edges = {
        "south": (lat - south) * 60.0,
        "north": (north - lat) * 60.0,
        "west": (lon - west) * scale,
        "east": (east - lon) * scale,
    }
    near = {k: round(v, 1) for k, v in edges.items() if v < reach_nm}
    return {"reach_nm": round(reach_nm, 1), "edges_within_reach_nm": near} if near else None


def resolve_vessel(pack: Pack, request: dict[str, Any]) -> dict[str, Any]:
    """Vessel from the request: an id from the pack's reference table, or an inline profile."""
    vessel = request.get("vessel")
    if isinstance(vessel, str):
        for candidate in pack.reference("vessel_profiles.json")["vessels"]:
            if candidate["id"] == vessel:
                vessel = dict(candidate)
                break
        else:
            raise KeyError(vessel)
    resolved = dict(vessel)
    for key, value in (request.get("boat") or {}).items():
        resolved[key] = min(value, resolved[key]) if key in ("max_wave_m", "max_wind_ms") else value
    if request.get("fuel_l") is not None:
        # every range and fuel check works on what is aboard, not on what the tank could hold
        resolved["tank_capacity_l"] = resolved["tank_l"]
        resolved["tank_l"] = min(float(request["fuel_l"]), float(resolved["tank_l"]))
    if request.get("gears"):
        resolved["gears"] = list(request["gears"])
    return resolved


def _data_status(pack: Pack, now: datetime, blockers: list[dict[str, str]], lang: Lang) -> dict[str, Any]:
    status: dict[str, Any] = {}
    for layer in REQUIRED_STATIC:
        if not pack.has(layer):
            blockers.append(_blocker("layer_missing", lang, layer=layer))
            status[layer] = {"status": "missing"}
    for layer, (warn, degraded, hard) in FRESHNESS_DAYS.items():
        if not pack.has(layer):
            blockers.append(_blocker("layer_missing", lang, layer=layer))
            status[layer] = {"status": "missing"}
            continue
        age = pack.age_days(layer, now)
        state = "fresh" if age <= warn else "aging" if age <= degraded else "degraded" if age <= hard else "stale"
        limit = hard
        end = pack.time_end(layer)
        status[layer] = {"status": state, "age_days": round(age, 1), "time_end": iso(end) if end else None}
        if state == "stale":
            blockers.append(_blocker("data_stale", lang, layer=layer, age=round(age, 1), limit=limit))
    return status


def _evaluate_candidate(
    pack: Pack,
    grid: RouteGrid,
    vessel: dict[str, Any],
    origin: tuple[float, float],
    zone: dict[str, Any],
    depart: datetime,
    fishing_hours: float,
    official_warning: bool,
    climate: Climate | None = None,
) -> dict[str, Any]:
    try:
        route = plan_route(grid, origin, (zone["lat"], zone["lon"]))
    except NoRouteError:
        return {"route": None, "fuel": None, "safety": None, "blockers": ["no_route"]}
    points = [(p[0], p[1]) for p in route["waypoints"]]
    still = fuel_engine.trip_fuel(points, vessel, fishing_hours=fishing_hours)
    back = depart + timedelta(hours=still["hours_total"])
    sea = seastate.assess(pack, points, depart, back, vessel)
    current = seastate.mean_current(pack, points, depart, back)
    trip = fuel_engine.trip_fuel(
        points, vessel, current or (0.0, 0.0), wave_m=sea.get("max_wave_m") or 0.0, fishing_hours=fishing_hours
    )
    trip["current_applied"] = current is not None
    trip["return_time"] = iso(depart + timedelta(hours=trip["hours_total"]))
    reasons: list[str] = []
    if not trip["fits_tank"]:
        reasons.append("fuel_exceeds_tank")
    if sea["status"] != "ok":
        reasons.extend(sea["reasons"])
    if official_warning:
        reasons.append("official_warning")
    context = _season_context(climate, sea, zone, depart.date())
    warns = ["rough_for_season"] if any(c.get("rule_triggered") for c in context.values()) else []
    return {"route": route, "fuel": trip, "safety": sea, "blockers": reasons, "warnings": warns, "climate": context}


def _season_context(climate: Climate | None, sea: dict[str, Any], zone: dict[str, Any], day: date) -> dict[str, Any]:
    """How the forecast and today's habitat drivers compare with the stored long history for this place and week."""
    if climate is None:
        return {}
    out: dict[str, Any] = {}
    for variable, (value_key, limit_key, share) in SEASON_TAIL_SHARE.items():
        value = sea.get(value_key)
        res = climate(variable, zone["lat"], zone["lon"], day) if value is not None else None
        if res and res.get("status") == "ok":
            p90 = res["normal"]["p90"]
            out[variable] = {
                "forecast_max": value, "normal_median": round(res["normal"]["median"], 2), "normal_p90": round(p90, 2),
                "years": res["years"], "above_p90": value > p90,
                "rule_triggered": bool(value > p90 and value >= share * float(sea[limit_key])),
            }
    for variable, driver in (("sst", "sst_c"), ("chlorophyll", "chl_mg_m3")):
        res = climate(variable, zone["lat"], zone["lon"], day, zone["drivers"][driver])
        if res and res.get("status") == "ok" and "value" in res:
            out[variable] = {"observed": zone["drivers"][driver], "z": res["value"]["z"], "band": res["value"]["band"], "normal_median": round(res["normal"]["median"], 3), "years": res["years"]}
    return out


def _plan_itinerary(
    pack: Pack,
    grid: RouteGrid,
    vessel: dict[str, Any],
    origin: tuple[float, float],
    feasible: list[dict[str, Any]],
    best: dict[str, Any],
    depart: datetime,
    fishing_hours: float,
    stops: int,
    official_warning: bool,
    climate: Climate | None,
) -> dict[str, Any]:
    """One trip that visits up to ``stops`` fishing zones and comes home, with fuel and sea state for the whole route.

    Zones are taken best habitat first, skipping any within MIN_STOP_SEPARATION_KM of one already taken, then visited
    nearest-first. If the whole trip does not fit the tank or the sea state, the last (lowest-scored) zone is dropped and
    the reason is recorded, so the answer says why fewer stops than requested were possible.
    """
    pool = [best] + sorted((c for c in feasible if c["id"] != best["id"]), key=lambda c: (-c["habitat_score"], c["fuel"]["fuel_required_l"]))
    zones: list[dict[str, Any]] = []
    for c in pool:
        if all(float(haversine_km(c["lat"], c["lon"], z["lat"], z["lon"])) >= MIN_STOP_SEPARATION_KM for z in zones):
            zones.append(c)
        if len(zones) == stops:
            break
    dropped: list[dict[str, str]] = []
    if len(zones) < stops:
        dropped.append({"reason": "too_few_zones"})

    def visit_order(chosen: list[dict[str, Any]]) -> list[dict[str, Any]]:
        left, here, out = list(chosen), origin, []
        while left:
            nxt = min(left, key=lambda z: float(haversine_km(here[0], here[1], z["lat"], z["lon"])))
            left.remove(nxt)
            out.append(nxt)
            here = (nxt["lat"], nxt["lon"])
        return out

    for k in range(len(zones), 0, -1):
        chosen = zones[:k]
        if k == 1:
            only = chosen[0]
            result = {"route": only["route"], "fuel": only["fuel"], "safety": only["safety"], "blockers": []}
            order = chosen
            waypoints = [tuple(p) for p in only["route"]["waypoints"]]
            stop_index = [len(waypoints) - 1]
        else:
            order = visit_order(chosen)
            waypoints = [origin]
            stop_index = []
            here, failed = origin, False
            for z in order:
                try:
                    leg = plan_route(grid, here, (z["lat"], z["lon"]))
                except NoRouteError:
                    failed = True
                    break
                waypoints += [tuple(p) for p in leg["waypoints"][1:]]
                stop_index.append(len(waypoints) - 1)
                here = (z["lat"], z["lon"])
            if failed:
                dropped.append({"id": zones[k - 1]["id"], "reason": "no_route"})
                continue
            still = fuel_engine.trip_fuel(waypoints, vessel, fishing_hours=fishing_hours * k)
            back = depart + timedelta(hours=still["hours_total"])
            sea = seastate.assess(pack, waypoints, depart, back, vessel)
            current = seastate.mean_current(pack, waypoints, depart, back)
            trip = fuel_engine.trip_fuel(waypoints, vessel, current or (0.0, 0.0), wave_m=sea.get("max_wave_m") or 0.0, fishing_hours=fishing_hours * k)
            trip["current_applied"] = current is not None
            trip["return_time"] = iso(depart + timedelta(hours=trip["hours_total"]))
            reasons: list[str] = []
            if not trip["fits_tank"]:
                reasons.append("fuel_exceeds_tank")
            if sea["status"] != "ok":
                reasons.extend(sea["reasons"])
            if official_warning:
                reasons.append("official_warning")
            if any(c.get("rule_triggered") for z in order for c in _season_context(climate, sea, z, depart.date()).values()):
                reasons.append("rough_for_season")
            if reasons:
                dropped.append({"id": zones[k - 1]["id"], "reason": reasons[0]})
                continue
            result = {"fuel": trip, "safety": sea}
        legs, prev = [], origin
        for z in order:
            legs.append(round(float(haversine_km(prev[0], prev[1], z["lat"], z["lon"])) / NM_KM, 1))
            prev = (z["lat"], z["lon"])
        return {
            "requested": stops,
            "achieved": k,
            "stops": [
                {"id": z["id"], "lat": z["lat"], "lon": z["lon"], "species": z["species"], "habitat_score": z["habitat_score"], "species_scores": z["species_scores"], "straight_leg_nm": leg}
                for z, leg in zip(order, legs, strict=True)
            ],
            "waypoints": [[p[0], p[1]] for p in waypoints],
            "stop_waypoint_index": stop_index,
            "fuel": result["fuel"],
            "safety": result["safety"],
            "not_possible": dropped,
        }
    return {"requested": stops, "achieved": 1, "stops": [], "waypoints": [], "stop_waypoint_index": [], "fuel": best["fuel"], "safety": best["safety"], "not_possible": dropped}


def build_evidence(
    pack: Pack,
    request: dict[str, Any],
    now: datetime | None = None,
    lang: Lang = DEFAULT_LANG,
    official_warning: bool = False,
    climate: Climate | None = None,
    storm: dict[str, Any] | None = None,
) -> Evidence:
    """Compute the full evidence record for a request.

    ``official_warning`` is set by the caller when an ingested BMKG warning applies to these
    waters; it turns every candidate infeasible rather than being averaged away.
    """
    now = now or datetime.now(UTC)
    origin = (float(request["origin"]["lat"]), float(request["origin"]["lon"]))
    depart = parse_time(request["depart_time"]) if request.get("depart_time") else now
    fishing_hours = float(request.get("fishing_hours", 4.0))
    blockers: list[dict[str, str]] = []
    evidence: Evidence = {
        "generated_at": iso(now),
        "pack": {"region_id": pack.id, "built_at": pack.manifest.get("built_at")},
        "origin": {"lat": origin[0], "lon": origin[1]},
        "depart_time": iso(depart),
        "fishing_hours": fishing_hours,
        "timezone": pack.region.get("timezone", "UTC"),
        "lang": lang,
        "candidates": [],
        "recommended_id": None,
        "region_limited": None,
        "official_warning": official_warning,
        "climate_used": climate is not None,
    }
    if not pack.contains(*origin):
        blockers.append(_blocker("origin_outside_region", lang))
    evidence["data"] = _data_status(pack, now, blockers, lang)
    states = {d["status"] for d in evidence["data"].values()}
    evidence["confidence"] = "low" if "degraded" in states else "medium" if "aging" in states else "high"

    vessel: dict[str, Any] | None = None
    if pack.has("reference"):
        try:
            vessel = resolve_vessel(pack, request)
            evidence["vessel"] = vessel
        except (KeyError, TypeError, PackError):
            blockers.append(_blocker("unknown_vessel", lang))

    targets: list[dict[str, Any]] = []
    if vessel is not None:
        profiles = pack.reference("species_profiles.json")["species"]
        wanted = set(request.get("species") or [p["id"] for p in profiles])
        targets = [p for p in profiles if p["id"] in wanted and set(p["gears"]) & set(vessel["gears"])]
        if not targets:
            blockers.append(_blocker("no_gear_match", lang))
        evidence["species_names"] = {p["id"]: (p["name_id"] if lang == "id" else p["name_en"]) for p in profiles}

    # only a cyclone close enough to threaten the trip stops it; a far one is a warning
    stormy = bool(storm and storm.get("status") == "storm" and float(storm.get("distance_km", 0)) <= STORM_THREAT_KM)
    if storm and storm.get("status") != "off":
        evidence["storm"] = storm
    if stormy:
        blockers.insert(0, _blocker("tropical_storm", lang, name=storm["name"], km=storm["distance_km"]))
    if blockers and not (stormy and len(blockers) == 1):
        evidence["blockers"] = blockers
        return evidence

    assert vessel is not None
    fields = habitat_fields(pack)
    grid = RouteGrid.from_pack(pack, draft_m=float(vessel.get("draft_m", 1.5)))
    radius_km = float(request.get("radius_km", DEFAULT_RADIUS_KM))
    evidence["radius_km"] = radius_km
    # where the sea is a risk for this boat within the radius, from departure to a long day out
    evidence["hazard_points"] = hazards.points(pack, origin, radius_km, depart, depart + timedelta(hours=12), vessel)
    reach_nm = min(fuel_engine.max_one_way_range_nm(vessel, fishing_hours) * 1.15, radius_km / NM_KM)
    evidence["region_limited"] = _region_limit(pack.region["bbox"], origin, reach_nm)
    scores = {p["id"]: score_species(fields, p)["score"] for p in targets}
    # reported catch near the departure this calendar month, for the summary; each place gets its own below
    season = season_table.rates(pack, origin[0], origin[1], depart.month)
    if season:
        evidence["season"] = season

    for profile in targets:
        zones = find_zones(fields, profile, origin, reach_nm, ZONES_PER_SPECIES, MIN_HABITAT_SCORE)
        for rank, zone in enumerate(zones, 1):
            i = int(abs(fields.lats - zone["lat"]).argmin())
            j = int(abs(fields.lons - zone["lon"]).argmin())
            species = [profile["id"]] + [
                p["id"] for p in targets if p["id"] != profile["id"] and scores[p["id"]][i, j] >= MIN_HABITAT_SCORE
            ]
            candidate: dict[str, Any] = {
                "id": f"{profile['id']}-{rank}",
                "species": species,
                "gear_by_species": {
                    p["id"]: sorted(set(p["gears"]) & set(vessel["gears"])) for p in targets if p["id"] in species
                },
                "lat": zone["lat"],
                "lon": zone["lon"],
                "habitat_score": zone["habitat_score"],
                "species_scores": {p["id"]: round(float(scores[p["id"]][i, j]), 2) for p in targets},
                "drivers": zone["drivers"],
            }
            local = season_table.rate_for(pack, zone["lat"], zone["lon"], depart.month, profile["id"])
            if local is not None:
                candidate["season_rate"] = local
            candidate.update(
                _evaluate_candidate(pack, grid, vessel, origin, zone, depart, fishing_hours, official_warning, climate)
            )
            if stormy:
                candidate["blockers"].insert(0, "tropical_storm")
            candidate["feasible"] = not candidate["blockers"]
            candidate["sky"] = sky.sky(zone["lat"], zone["lon"], depart, evidence["timezone"])
            evidence["candidates"].append(candidate)

    feasible = [c for c in evidence["candidates"] if c["feasible"]]
    if feasible:
        best = min(feasible, key=lambda c: (-c["habitat_score"] * (0.5 + 0.5 * c.get("season_rate", season_table.NEUTRAL)), c["fuel"]["fuel_required_l"]))
        evidence["recommended_id"] = best["id"]
        evidence["itinerary"] = _plan_itinerary(pack, grid, vessel, origin, feasible, best, depart, fishing_hours, int(request.get("stops", 1)), official_warning, climate)
    elif not evidence["candidates"]:
        # a cut region may simply end before the boat's reach does
        code = "region_too_small" if evidence["region_limited"] else "no_suitable_habitat"
        radius_nm = radius_km / NM_KM
        if reach_nm < radius_nm and any(find_zones(fields, p, origin, radius_nm, 1, MIN_HABITAT_SCORE) for p in targets):
            code = "out_of_fuel_range"  # fish habitat is there, the fuel aboard does not reach it
        blockers.append(_blocker(code, lang))
    else:
        codes: list[str] = []
        for c in evidence["candidates"]:
            for reason in c["blockers"]:
                mapped = CANDIDATE_TO_BLOCKER[reason]
                if mapped not in codes:
                    codes.append(mapped)
        blockers.extend(_blocker(code, lang) for code in codes if not (stormy and code == "tropical_storm"))
    evidence["blockers"] = blockers
    return evidence
