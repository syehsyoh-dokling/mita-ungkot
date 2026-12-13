"""The week ahead from one position: weather per day, whether the boat can go, where which fish, and the safe route.

Everything comes from the same engine as the advice. Fish habitat rests on the latest satellite observation and does
not change day by day; what changes is the sea, so which of those places can be reached safely.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta, timezone, tzinfo
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np

from .. import baseline
from ..engine.advisor import build_evidence, resolve_vessel
from ..engine.geo import haversine_km, nearest_valid_index
from ..engine.pack import Pack, PackError
from ..engine.route import NoRouteError, RouteGrid, usable_ports
from .schemas import AdviceRequest
from .why import explain

DAYS = 7
DEPART_HOUR = 5
MAX_SNAP_KM = 80.0
#: what makes a day worth a warning even before looking at the boat's own limits
HEAVY_RAIN_MM = 20.0
THUNDER_CODE = 95  # WMO weather codes 95 and up are thunderstorms
#: small-boat fishers ride to a landing site nearby; farther ones are not a realistic start
PORT_REACH_KM = 50.0


def on_land(pack: Pack, req: AdviceRequest) -> dict[str, Any] | None:
    """When the start is not on navigable water: how far the sea is and the landing sites to pick from.

    Nobody puts to sea from a house or a road, and which landing site a fisher rides to is the fisher's choice, so
    the week is not worked out from such a start: the app asks for a landing site instead. None when the start is fine.
    """
    try:
        vessel = resolve_vessel(pack, req.engine_request())
    except (KeyError, TypeError, PackError):
        return None
    grid = RouteGrid.from_pack(pack, draft_m=float(vessel.get("draft_m", 1.5)))
    lat, lon = req.origin.lat, req.origin.lon
    try:
        grid.snap(lat, lon, 10.0)
        return None
    except NoRouteError:
        pass
    try:
        water_km = round(grid.snap(lat, lon, 150.0)[1], 1)
    except NoRouteError:
        water_km = None
    near = sorted(
        ({"id": s["id"], "name": s["name"], "lat": s["lat"], "lon": s["lon"], "km": round(float(haversine_km(lat, lon, s["lat"], s["lon"])), 1)}
         for s in usable_ports(pack)),
        key=lambda s: s["km"],
    )
    return {"water_km": water_km, "ports": [s for s in near if s["km"] <= PORT_REACH_KM][:5]}


def local_zone(pack: Pack, lon: float) -> tzinfo:
    """The pack's timezone; packs built on demand only know UTC, so fall back to the longitude."""
    name = pack.region.get("timezone", "UTC")
    return ZoneInfo(name) if name != "UTC" else timezone(timedelta(hours=round(lon / 15)))


def _day_weather(pack: Pack, lat: float, lon: float, day: date, zone: tzinfo) -> dict[str, Any] | None:
    """Worst waves and wind, total rain and the severest weather code of one local day near the position."""
    if not pack.has("marine_forecast"):
        return None
    ds = pack.grid("marine_forecast")
    start = datetime(day.year, day.month, day.day, tzinfo=zone).astimezone(UTC).replace(tzinfo=None)
    times = ds["time"].values.astype("datetime64[s]")
    selected = (times >= np.datetime64(start, "s")) & (times < np.datetime64(start + timedelta(days=1), "s"))
    if selected.sum() < 12:  # less than half a day of forecast says too little about the day
        return None

    def series(var: str) -> np.ndarray | None:
        if var not in ds:
            return None
        data = ds[var].values[selected]
        idx = nearest_valid_index(np.isfinite(data).any(axis=0), ds["lat"].values, ds["lon"].values, lat, lon, MAX_SNAP_KM)
        if idx is None:
            return None
        values = data[:, idx[0], idx[1]]
        return values[np.isfinite(values)]

    def pick(var: str, how: Any, digits: int = 1) -> float | None:
        values = series(var)
        return None if values is None or not len(values) else round(float(how(values)), digits)

    out = {
        "max_wave_m": pick("wave_height", np.max, 2),
        "max_wind_ms": pick("wind_speed", np.max),
        "max_gust_ms": pick("wind_gust", np.max),
        "rain_mm": pick("rain", np.sum),
        "weather_code": pick("weather_code", np.max, 0),
    }
    return None if out["max_wave_m"] is None and out["max_wind_ms"] is None else out


def _spots(evidence: dict[str, Any], lat: float, lon: float) -> list[dict[str, Any]]:
    """Reachable places, best first, one entry per place with every species that fits it."""
    ranked = sorted(
        (c for c in evidence["candidates"] if c["feasible"]),
        key=lambda c: (c["id"] != evidence.get("recommended_id"), -c["habitat_score"]),
    )
    places: list[dict[str, Any]] = []
    for c in ranked:
        if any(float(haversine_km(p["lat"], p["lon"], c["lat"], c["lon"])) < 3 for p in places):
            continue
        places.append({
            "lat": c["lat"], "lon": c["lon"], "species": c["species"], "habitat_score": c["habitat_score"],
            "distance_km": round(float(haversine_km(lat, lon, c["lat"], c["lon"])), 1),
            "hours_total": c["fuel"]["hours_total"], "fuel_required_l": c["fuel"]["fuel_required_l"],
        })
        if len(places) == 3:
            break
    return places


#: a risk this close to the route is worth a warning; on the route itself the sea check already decided
WARN_NEAR_ROUTE_KM = 60.0


def _bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    y = np.sin(np.radians(lon2 - lon1)) * np.cos(np.radians(lat2))
    x = np.cos(np.radians(lat1)) * np.sin(np.radians(lat2)) - np.sin(np.radians(lat1)) * np.cos(np.radians(lat2)) * np.cos(np.radians(lon2 - lon1))
    return float((np.degrees(np.arctan2(y, x)) + 360) % 360)


def _warnings(evidence: dict[str, Any], storm: dict[str, Any] | None) -> list[dict[str, Any]]:
    """What to watch out for on a day that is still a go: nothing here stops the trip."""
    out: list[dict[str, Any]] = []
    best = next((c for c in evidence["candidates"] if c["id"] == evidence.get("recommended_id")), None)
    if best and "rough_for_season" in (best.get("warnings") or []):
        out.append({"kind": "rough_for_season"})
    if storm and storm.get("status") == "storm" and not any(b["code"] == "tropical_storm" for b in evidence["blockers"]):
        out.append({"kind": "storm_far", "name": storm.get("name"), "km": storm.get("distance_km")})
    route = best.get("route") if best else None
    if route:
        # sample the route every few km so a risk is measured against the line, not only its corners
        line: list[tuple[float, float]] = []
        pts = route["waypoints"]
        for (a, b), (c, e) in zip(pts, pts[1:], strict=False):
            steps = max(1, int(float(haversine_km(a, b, c, e)) / 3))
            line += [(a + (c - a) * k / steps, b + (e - b) * k / steps) for k in range(steps + 1)]
        near = []
        for risk in evidence.get("hazard_points") or []:
            km, at = min((float(haversine_km(risk["lat"], risk["lon"], la, lo)), (la, lo)) for la, lo in line)
            if km <= WARN_NEAR_ROUTE_KM:
                kinds = risk.get("risks") or []
                near.append({"kind": "near_route", "km": round(km, 1), "bearing": round(_bearing(at[0], at[1], risk["lat"], risk["lon"])), "risk": kinds[:2]})
        out += sorted(near, key=lambda w: w["km"])[:2]
    return out


def _route(evidence: dict[str, Any]) -> dict[str, Any] | None:
    best = next((c for c in evidence["candidates"] if c["id"] == evidence.get("recommended_id")), None)
    if not best or not best.get("route"):
        return None
    sea, trip = best.get("safety") or {}, best["fuel"]
    return {
        "waypoints": best["route"]["waypoints"], "method": best["route"]["method"],
        "distance_nm": best["route"]["distance_nm"], "hours_out": trip["hours_out"], "hours_total": trip["hours_total"],
        "fuel_required_l": trip["fuel_required_l"], "max_wave_m": sea.get("max_wave_m"), "max_wind_ms": sea.get("max_wind_ms"),
    }


def build_outlook(
    pack: Pack, req: AdviceRequest, now: datetime, *, official_warning: bool = False, warnings: list[dict[str, Any]] | None = None,
    storm: dict[str, Any] | None = None, days: int = DAYS,
) -> dict[str, Any]:
    """``warnings`` are the official warnings in force at any time in the week; each day is stopped by those that
    overlap its own trip. ``official_warning`` (a warning in force now) stops today only."""
    from ..marine.service import TRIP_WINDOW_H, warning_covers

    # whether to go never depends on the fuel aboard (that is a checklist item before leaving): a full tank is assumed
    req = req.model_copy(update={"fuel_l": None})
    # a start on land gets no advice until a landing site is picked; the weather is still shown
    land = on_land(pack, req)
    zone = local_zone(pack, req.origin.lon)
    today = now.astimezone(zone).date()
    normal = baseline.provider(pack.id)
    out: list[dict[str, Any]] = []
    species_names: dict[str, str] = {}
    for offset in range(days):
        day = today + timedelta(days=offset)
        depart = datetime(day.year, day.month, day.day, DEPART_HOUR, tzinfo=zone)
        if depart <= now:
            depart = (now + timedelta(hours=1)).astimezone(zone).replace(minute=0, second=0, microsecond=0)
        weather = _day_weather(pack, req.origin.lat, req.origin.lon, day, zone)
        if land is not None:
            out.append({
                "date": day.isoformat(), "depart": depart.isoformat(), "verdict": "unknown", "blockers": ["start_on_land"],
                "weather": weather, "heavy_rain": bool(weather and (weather["rain_mm"] or 0) >= HEAVY_RAIN_MM),
                "storm": bool(weather and (weather["weather_code"] or 0) >= THUNDER_CODE),
                "spots": [], "route": None, "risks": [], "why": None, "warnings": [],
            })
            continue
        request = {**req.engine_request(), "depart_time": depart.astimezone(UTC).isoformat(), "stops": 1}
        warned = (official_warning and offset == 0) or any(
            warning_covers(w, depart, depart + timedelta(hours=TRIP_WINDOW_H)) for w in warnings or []
        )
        evidence = build_evidence(pack, request, now, lang=req.lang, official_warning=warned, climate=normal, storm=storm if offset <= 1 else None)
        species_names.update(evidence.get("species_names") or {})
        codes = [b["code"] for b in evidence["blockers"]]
        spots = _spots(evidence, req.origin.lat, req.origin.lon)
        if weather is None or "forecast_not_covering" in codes:
            verdict = "unknown"
        elif spots and evidence.get("recommended_id"):
            verdict = "go"
        elif any(c in codes for c in ("data_stale", "layer_missing", "region_too_small", "origin_outside_region")):
            verdict = "unknown"
        else:
            verdict = "no_go"
        out.append({
            "date": day.isoformat(), "depart": depart.isoformat(), "verdict": verdict, "blockers": codes,
            "weather": weather, "heavy_rain": bool(weather and (weather["rain_mm"] or 0) >= HEAVY_RAIN_MM),
            "storm": bool(weather and (weather["weather_code"] or 0) >= THUNDER_CODE),
            "spots": spots, "route": _route(evidence) if verdict == "go" else None,
            "risks": (evidence.get("hazard_points") or [])[:10],  # nearest first, drawn red on the map
            # the main cause behind a no-go day, with its numbers
            "why": explain(pack, request, evidence, codes) if verdict == "no_go" else None,
            # what to watch on a go day, never a reason to stay ashore
            "warnings": _warnings(evidence, storm if offset <= 1 else None) if verdict == "go" else [],
        })
    # the calmest of the days that can be taken, with the most places to choose from
    open_days = [d for d in out if d["verdict"] == "go"]
    best = max(open_days, key=lambda d: (not d["storm"], len(d["spots"]), -(d["weather"]["max_wave_m"] or 0))) if open_days else None
    return {
        "pack": pack.id, "timezone": str(pack.region.get("timezone", "UTC")), "origin": req.origin.model_dump(),
        "generated_at": now.astimezone(UTC).isoformat(), "days": out, "best_date": best["date"] if best else None,
        "species_names": species_names, "on_land": land,
    }
