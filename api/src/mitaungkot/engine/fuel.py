"""Trip time and fuel for a round trip along a route."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

from .geo import MS_TO_KN, NM_KM, bearing_deg, haversine_km

MIN_SPEED_OVER_GROUND_KN = 1.0
CALM_WAVE_M = 0.5
WAVE_BURN_PER_M = 0.10  # extra cruise burn per metre of wave height above CALM_WAVE_M (assumption)

Point = tuple[float, float]


def trip_fuel(
    waypoints: Sequence[Point],
    vessel: dict[str, Any],
    current_uv: Point = (0.0, 0.0),
    wave_m: float = 0.0,
    fishing_hours: float = 4.0,
) -> dict[str, Any]:
    """Fuel to go out along ``waypoints``, fish, and return the same way, with reserve.

    ``current_uv`` is the mean surface current (east, north) in m/s: it helps one way and
    costs the other.
    """
    speed = float(vessel["speed_kn"])
    u_kn, v_kn = current_uv[0] * MS_TO_KN, current_uv[1] * MS_TO_KN
    hours_out = hours_back = distance_nm = 0.0
    for a, b in zip(waypoints[:-1], waypoints[1:], strict=True):
        leg_nm = float(haversine_km(*a, *b)) / NM_KM
        heading = math.radians(bearing_deg(*a, *b))
        along = u_kn * math.sin(heading) + v_kn * math.cos(heading)
        hours_out += leg_nm / max(MIN_SPEED_OVER_GROUND_KN, speed + along)
        hours_back += leg_nm / max(MIN_SPEED_OVER_GROUND_KN, speed - along)
        distance_nm += leg_nm
    penalty = 1.0 + WAVE_BURN_PER_M * max(0.0, wave_m - CALM_WAVE_M)
    cruise = (hours_out + hours_back) * float(vessel["cruise_lph"]) * penalty
    fishing = fishing_hours * float(vessel["idle_lph"])
    reserve = (cruise + fishing) * float(vessel["reserve_frac"])
    required = cruise + fishing + reserve
    tank = float(vessel["tank_l"])
    return {
        "distance_one_way_nm": round(distance_nm, 1),
        "distance_round_trip_nm": round(2 * distance_nm, 1),
        "hours_out": round(hours_out, 1),
        "hours_back": round(hours_back, 1),
        "hours_fishing": round(fishing_hours, 1),
        "hours_total": round(hours_out + hours_back + fishing_hours, 1),
        "fuel_cruise_l": round(cruise, 1),
        "fuel_fishing_l": round(fishing, 1),
        "fuel_reserve_l": round(reserve, 1),
        "fuel_required_l": round(required, 1),
        "tank_l": tank,
        "fits_tank": required <= tank,
    }


def max_one_way_range_nm(vessel: dict[str, Any], fishing_hours: float = 4.0) -> float:
    """Still-water one-way range that leaves the reserve untouched."""
    usable = float(vessel["tank_l"]) / (1.0 + float(vessel["reserve_frac"])) - fishing_hours * float(vessel["idle_lph"])
    if usable <= 0:
        return 0.0
    return usable / float(vessel["cruise_lph"]) * float(vessel["speed_kn"]) / 2.0
