"""Why a day is not a fishing day, with the numbers behind it.

The engine gives each place a list of reason codes. A fisher needs the one cause that matters and the data that
shows it: no fish habitat found (and from which observation), fish found but the sea on the way is unsafe (how high,
against which limit), fish found but beyond the boat's reach (how far, and which boat class would reach it), or a
start that is not on navigable water at all.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

from ..engine import fuel as fuel_engine
from ..engine.advisor import MIN_HABITAT_SCORE, resolve_vessel
from ..engine.geo import NM_KM, haversine_km
from ..engine.habitat import find_zones, habitat_fields
from ..engine.pack import Pack, PackError
from ..engine.route import NoRouteError, RouteGrid

#: how far from the start to look for navigable water when the start itself is not on it
WATER_SEARCH_KM = 150.0
#: the observation layers fish habitat is read from
HABITAT_LAYERS = ("chlorophyll", "sst")


def _layers(evidence: dict[str, Any]) -> list[dict[str, Any]]:
    data = evidence.get("data") or {}
    return [
        {"layer": name, "time_end": data[name].get("time_end"), "age_days": data[name].get("age_days")}
        for name in HABITAT_LAYERS if name in data and data[name].get("status") != "missing"
    ]


def _range_km(vessel: dict[str, Any], fishing_hours: float) -> float:
    return round(fuel_engine.max_one_way_range_nm(vessel, fishing_hours) * NM_KM, 1)


def _bigger_boats(pack: Pack, current: dict[str, Any], need_km: float, fishing_hours: float) -> list[dict[str, Any]]:
    """Boat classes from the region's table whose full tank reaches the place and back."""
    out = []
    try:
        table = pack.reference("vessel_profiles.json")["vessels"]
    except (PackError, KeyError, FileNotFoundError):
        return out
    for v in table:
        if v["id"] == current.get("id"):
            continue
        reach = _range_km(v, fishing_hours)
        if reach >= need_km:
            out.append({"id": v["id"], "range_km": reach, "max_wave_m": v["max_wave_m"], "max_wind_ms": v["max_wind_ms"]})
    return out


def _start_water_km(pack: Pack, vessel: dict[str, Any], origin: tuple[float, float]) -> float | None:
    """Distance from the start to water deep enough for the boat, or None when the start is fine."""
    grid = RouteGrid.from_pack(pack, draft_m=float(vessel.get("draft_m", 1.5)))
    try:
        grid.snap(*origin, 10.0)
        return None
    except NoRouteError:
        pass
    try:
        return round(grid.snap(*origin, WATER_SEARCH_KM)[1], 1)
    except NoRouteError:
        return WATER_SEARCH_KM


def explain(pack: Pack, request: dict[str, Any], evidence: dict[str, Any], codes: list[str]) -> dict[str, Any] | None:
    """The main cause of a no-go day, as a kind plus the numbers a sentence needs."""
    vessel = evidence.get("vessel")
    if vessel is None:
        try:
            vessel = resolve_vessel(pack, request)
        except (KeyError, TypeError, PackError):
            return None
    origin = (float(request["origin"]["lat"]), float(request["origin"]["lon"]))
    hours = float(request.get("fishing_hours", 4.0))
    radius = float(evidence.get("radius_km") or request.get("radius_km") or 100.0)
    boat = {"id": vessel.get("id"), "range_km": _range_km(vessel, hours), "max_wave_m": vessel["max_wave_m"], "max_wind_ms": vessel["max_wind_ms"]}
    full = vessel.get("tank_capacity_l")
    if full and float(full) > float(vessel["tank_l"]):
        # the fuel aboard limits the reach; say what a full tank would do
        boat["fuel_l"] = vessel["tank_l"]
        boat["full_tank_l"] = full
        boat["full_range_km"] = _range_km({**vessel, "tank_l": full}, hours)
    base = {"boat": boat, "radius_km": radius, "layers": _layers(evidence)}
    candidates = evidence.get("candidates") or []

    if "tropical_storm" in codes:
        storm = evidence.get("storm") or {}
        return {**base, "kind": "storm", "name": storm.get("name"), "storm_km": storm.get("distance_km")}

    if not candidates:
        if "out_of_fuel_range" in codes:
            # habitat exists inside the radius, past what the fuel aboard reaches
            fields = habitat_fields(pack)
            profiles = pack.reference("species_profiles.json")["species"]
            wanted = set(request.get("species") or [p["id"] for p in profiles])
            zones = [z for p in profiles if p["id"] in wanted for z in find_zones(fields, p, origin, radius / NM_KM, 1, MIN_HABITAT_SCORE)]
            near = min((float(haversine_km(*origin, z["lat"], z["lon"])) for z in zones), default=None)
            if near is not None:
                return {**base, "kind": "out_of_reach", "fish_km": round(near, 1), "boats": _bigger_boats(pack, vessel, near, hours)}
        if "no_suitable_habitat" in codes or "out_of_fuel_range" in codes:
            return {**base, "kind": "no_fish", "species": request.get("species") or []}
        return None

    # fish places were found; say what stands between the boat and them
    reasons = Counter(r for c in candidates for r in c.get("blockers") or [])
    fish_km = round(min(float(haversine_km(*origin, c["lat"], c["lon"])) for c in candidates), 1)
    found = {**base, "fish_places": len(candidates), "fish_km": fish_km}
    if reasons.get("no_route", 0) == len(candidates):
        water = _start_water_km(pack, vessel, origin)
        if water is not None:
            return {**found, "kind": "start_on_land", "water_km": water}
        return {**found, "kind": "no_route", "draft_m": vessel.get("draft_m")}
    unsafe = [c.get("safety") or {} for c in candidates if {"wave_above_limit", "wind_above_limit", "rough_for_season"} & set(c.get("blockers") or [])]
    if unsafe or "official_warning" in reasons:
        waves = [s["max_wave_m"] for s in unsafe if s.get("max_wave_m") is not None]
        winds = [s["max_wind_ms"] for s in unsafe if s.get("max_wind_ms") is not None]
        return {
            **found, "kind": "hazard", "routes_unsafe": len(unsafe),
            "wave_m": min(waves) if waves else None, "wind_ms": min(winds) if winds else None,
            "wave_over": bool(reasons.get("wave_above_limit")), "wind_over": bool(reasons.get("wind_above_limit")),
            "season": bool(reasons.get("rough_for_season")), "official_warning": bool(reasons.get("official_warning")),
        }
    if reasons.get("fuel_exceeds_tank"):
        return {**found, "kind": "out_of_reach", "boats": _bigger_boats(pack, vessel, fish_km, hours)}
    return None
