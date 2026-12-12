"""A trip through the places the fisher picked: order, route per leg, arrival times, fuel, and where not to go.

The "avoid" marks come from the same coarse bathymetry and forecast as the advice. They are not a nautical chart.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from itertools import permutations
from typing import Any

import numpy as np

from ..engine import fuel as fuel_engine
from ..engine import seastate
from ..engine.advisor import resolve_vessel
from ..engine.geo import NM_KM, haversine_km
from ..engine.pack import Pack
from ..engine.route import NoRouteError, RouteGrid, plan_route
from .outlook import local_zone
from .schemas import AdviceRequest

#: water shallower than the draft plus this much is marked as a place to keep out of
SHALLOW_MARGIN_M = 4.0
NEAR_ROUTE_KM = 8.0
MAX_MARKS = 250

Point = tuple[float, float]


class Unreachable(ValueError):
    """A chosen point has no water route from the others."""

    def __init__(self, index: int) -> None:
        super().__init__(f"point {index} cannot be reached by water")
        self.index = index


def _length_km(waypoints: list[Point]) -> float:
    return float(sum(float(haversine_km(*waypoints[k], *waypoints[k + 1])) for k in range(len(waypoints) - 1)))


def _routes(grid: RouteGrid, nodes: list[Point]) -> dict[tuple[int, int], list[Point]]:
    """Water route for every ordered pair; node 0 is the departure point."""
    found: dict[tuple[int, int], list[Point]] = {}
    for a in range(len(nodes)):
        for b in range(a + 1, len(nodes)):
            try:
                path = [(p[0], p[1]) for p in plan_route(grid, nodes[a], nodes[b])["waypoints"]]
            except NoRouteError as exc:
                raise Unreachable(b - 1) from exc
            found[a, b], found[b, a] = path, path[::-1]
    return found


def _best_order(routes: dict[tuple[int, int], list[Point]], count: int) -> list[int]:
    """Shortest round trip through all points (at most five, so every order is tried)."""
    lengths = {pair: _length_km(path) for pair, path in routes.items()}

    def total(order: tuple[int, ...]) -> float:
        stops = [0, *order, 0]
        return sum(lengths[stops[k], stops[k + 1]] for k in range(len(stops) - 1))

    return list(min(permutations(range(1, count + 1)), key=total))


def _hazards(pack: Pack, vessel: dict[str, Any], grid: RouteGrid, nodes: list[Point], paths: list[list[Point]], start: datetime, end: datetime) -> dict[str, Any]:
    line = [p for path in paths for p in path]
    # sample the route every couple of kilometres so "near the route" means near the line, not only its corners
    samples: list[Point] = []
    for a, b in zip(line[:-1], line[1:], strict=True):
        steps = max(1, int(float(haversine_km(*a, *b)) // 2))
        samples += [(a[0] + (b[0] - a[0]) * t / steps, a[1] + (b[1] - a[1]) * t / steps) for t in range(steps + 1)]
    lats_s, lons_s = np.array([p[0] for p in samples]), np.array([p[1] for p in samples])

    ds = pack.grid("bathymetry")
    lats, lons = ds["lat"].values, ds["lon"].values
    elevation = np.asarray(ds["elevation"].values, float)
    in_lat = (lats >= lats_s.min() - 0.1) & (lats <= lats_s.max() + 0.1)
    in_lon = (lons >= lons_s.min() - 0.1) & (lons <= lons_s.max() + 0.1)
    box = elevation[np.ix_(in_lat, in_lon)]
    shallow = (box < 0) & (box > -(float(vessel.get("draft_m", 1.5)) + SHALLOW_MARGIN_M))
    marks: list[tuple[float, list[float]]] = []
    for i, j in zip(*np.nonzero(shallow), strict=True):
        lat, lon = float(lats[in_lat][i]), float(lons[in_lon][j])
        km = float(np.min(haversine_km(lat, lon, lats_s, lons_s)))
        if km <= NEAR_ROUTE_KM:
            marks.append((km, [round(lat, 4), round(lon, 4)]))
    marks.sort()

    rough: list[dict[str, float]] = []
    rough_size = 0.5
    if pack.has("marine_forecast"):
        sea = pack.grid("marine_forecast")
        times = sea["time"].values.astype("datetime64[s]")
        window = (times >= np.datetime64(start.replace(tzinfo=None), "s") - np.timedelta64(1, "h")) & (times <= np.datetime64(end.replace(tzinfo=None), "s") + np.timedelta64(1, "h"))
        if window.any():
            glat, glon = sea["lat"].values, sea["lon"].values
            rough_size = float(abs(glat[1] - glat[0])) if len(glat) > 1 else 0.5
            wave = sea["wave_height"].values[window]
            limit = float(vessel["max_wave_m"]) * seastate.WAVE_MARGIN
            for i, lat in enumerate(glat):
                for j, lon in enumerate(glon):
                    column = wave[:, i, j]
                    if not np.isfinite(column).any() or float(np.nanmax(column)) <= limit:
                        continue
                    if float(np.min(haversine_km(float(lat), float(lon), lats_s, lons_s))) <= 80:
                        rough.append({"lat": round(float(lat), 3), "lon": round(float(lon), 3), "wave_m": round(float(np.nanmax(column)), 2)})

    # the tempting straight line that would run over land or shallows
    cut = [
        [list(nodes[a]), list(nodes[b])]
        for a, b in zip(range(len(nodes)), [*range(1, len(nodes)), 0], strict=True)
        if a != b and not grid.line_clear(grid.snap(*nodes[a])[0], grid.snap(*nodes[b])[0])
    ]
    return {"shallow": [m for _, m in marks[:MAX_MARKS]], "rough": rough, "rough_size_deg": rough_size, "no_straight_line": cut}


def build_trip(pack: Pack, req: AdviceRequest, points: list[dict[str, Any]], now: datetime, *, optimize: bool = True) -> dict[str, Any]:
    vessel = resolve_vessel(pack, req.engine_request())
    grid = RouteGrid.from_pack(pack, draft_m=float(vessel.get("draft_m", 1.5)))
    origin = (req.origin.lat, req.origin.lon)
    nodes = [origin] + [(p["lat"], p["lon"]) for p in points]
    try:
        grid.snap(*origin)
    except NoRouteError as exc:
        raise Unreachable(-1) from exc
    routes = _routes(grid, nodes)
    order = _best_order(routes, len(points)) if optimize and len(points) > 1 else list(range(1, len(points) + 1))

    zone = local_zone(pack, req.origin.lon)
    depart = req.depart_time or (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
    depart = depart.astimezone(zone)
    visits = [0, *order, 0]
    paths = [routes[visits[k], visits[k + 1]] for k in range(len(visits) - 1)]
    speed, burn = float(vessel["speed_kn"]), float(vessel["cruise_lph"])
    rough_end = depart + timedelta(hours=sum(_length_km(p) for p in paths) / NM_KM / speed + req.fishing_hours * len(points))
    current = seastate.mean_current(pack, [p for path in paths for p in path], depart, rough_end)

    clock, cruise, legs = depart, 0.0, []
    for k, path in enumerate(paths):
        a, b = visits[k], visits[k + 1]
        trip = fuel_engine.trip_fuel(path, vessel, current or (0.0, 0.0), fishing_hours=0)
        arrive = clock + timedelta(hours=trip["hours_out"])
        leg_fuel = trip["hours_out"] * burn
        fishing = req.fishing_hours if b else 0.0
        legs.append({
            "from": a - 1, "to": b - 1,  # -1 is the departure point
            "waypoints": [[round(p[0], 4), round(p[1], 4)] for p in path],
            "distance_km": round(_length_km(path), 1), "hours": trip["hours_out"],
            "depart": clock.isoformat(timespec="minutes"), "arrive": arrive.isoformat(timespec="minutes"),
            "leave": (arrive + timedelta(hours=fishing)).isoformat(timespec="minutes") if b else None,
            "fuel_l": round(leg_fuel, 1),
        })
        cruise += leg_fuel
        clock = arrive + timedelta(hours=fishing)

    sea = seastate.assess(pack, [p for path in paths for p in path], depart, clock, vessel)
    penalty = 1.0 + fuel_engine.WAVE_BURN_PER_M * max(0.0, (sea.get("max_wave_m") or 0.0) - fuel_engine.CALM_WAVE_M)
    fishing_l = req.fishing_hours * len(points) * float(vessel["idle_lph"])
    needed = (cruise * penalty + fishing_l) * (1.0 + float(vessel["reserve_frac"]))
    aboard = float(vessel["tank_l"])
    return {
        "pack": pack.id, "timezone": str(pack.region.get("timezone", "UTC")), "origin": req.origin.model_dump(),
        "order": [i - 1 for i in order], "legs": legs,
        "totals": {
            "distance_km": round(sum(leg["distance_km"] for leg in legs), 1),
            "hours": round((clock - depart).total_seconds() / 3600, 1),
            "return_time": clock.isoformat(timespec="minutes"),
            "fuel_required_l": round(needed, 1), "fuel_aboard_l": aboard, "fits_fuel": needed <= aboard,
        },
        "sea": sea,
        "hazards": _hazards(pack, vessel, grid, [nodes[i] for i in visits[:-1]], paths, depart, clock),
        "vessel": {k: vessel[k] for k in ("speed_kn", "cruise_lph", "max_wave_m", "max_wind_ms", "gears", "tank_l")},
    }
