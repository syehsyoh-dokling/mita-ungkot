"""Independent confirmation of the engine's numbers, written as receipts into the evidence.

For every feasible candidate zone:

* route length and outbound bearing against a WGS84 geodesic (pyproj),
* sunrise, sunset and moon illumination against the JPL ephemeris (Skyfield),
* the fuel figure rebuilt from the engine's own hours and the vessel's burn rates (pint units),
  plus the accounting identity cruise + fishing + reserve = required.

A quantity that two engines disagree on is a "disagree" receipt; the harness then refuses to let a
"go" answer rely on that zone. A check that could not run is "unavailable" and is reported, not hidden.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from ..engine.geo import bearing_deg as sphere_bearing
from ..units import litres_from_rate
from . import astronomy, geodesy
from .receipts import AGREE, DISAGREE, UNAVAILABLE, Reading, Receipt, compare, inputs_hash

# route legs are straight lines on a sphere in the engine; WGS84 differs by up to ~0.5 % over long legs
DISTANCE_TOL = (0.15, 0.007)  # nm, relative
BEARING_TOL_DEG = 2.0
SUN_TOL_MIN = 4.0
MOON_TOL = 0.08
FUEL_REBUILD_TOL = (0.5, 0.03)  # litres, relative
SPHERE = "spherical haversine (engine)"
ENGINE_VERSION = "1"


def _minutes(stamp: str) -> float:
    h, m = stamp.split(" ")[1].split(":")
    return int(h) * 60 + int(m)


def _distance(cand: dict[str, Any]) -> list[Receipt]:
    points = [(p[0], p[1]) for p in cand["route"]["waypoints"]]
    mine = float(cand["fuel"]["distance_one_way_nm"])
    other = round(geodesy.path_length_nm(points), 2)
    diff, status = compare(mine, other, *DISTANCE_TOL)
    out = [
        Receipt(
            f"distance:{cand['id']}", "route length one way", "nm",
            Reading(SPHERE, ENGINE_VERSION, mine), Reading(geodesy.ENGINE, geodesy.VERSION, other),
            f"{DISTANCE_TOL[1] * 100:.1f} % or {DISTANCE_TOL[0]} nm", diff, status, inputs_hash({"route": points}),
        )
    ]
    if len(points) >= 2:
        straight_mine = sphere_bearing(*points[0], *points[1])
        theirs = round(geodesy.bearing_deg(points[0], points[1]), 1)
        gap = abs((float(straight_mine) - theirs + 180) % 360 - 180)
        out.append(
            Receipt(
                f"bearing:{cand['id']}", "first-leg bearing", "deg",
                Reading(SPHERE, ENGINE_VERSION, float(straight_mine)), Reading(geodesy.ENGINE, geodesy.VERSION, theirs),
                f"{BEARING_TOL_DEG} deg", round(gap, 2), AGREE if gap <= BEARING_TOL_DEG else DISAGREE, inputs_hash({"leg": points[:2]}),
            )
        )
    return out


def _sky(cand: dict[str, Any], depart: datetime, tz: str) -> list[Receipt]:
    sky = cand.get("sky") or {}
    base = {"lat": cand["lat"], "lon": cand["lon"], "depart": depart.isoformat(), "tz": tz}
    if not astronomy.available():
        return [
            Receipt(f"sky:{cand['id']}", "sun and moon", "-", Reading("astral", "-", None), None, "-", None, UNAVAILABLE,
                    inputs_hash(base), note="JPL ephemeris could not be loaded (offline first run?)")
        ]
    out: list[Receipt] = []
    theirs = astronomy.sun_times(cand["lat"], cand["lon"], depart, tz)
    for key, label in (("sunrise", "sunrise"), ("sunset", "sunset")):
        mine, other = sky.get(f"{key}_local"), theirs[key]
        if mine is None or other is None:
            continue
        gap = abs(_minutes(mine) - _minutes(other))
        out.append(
            Receipt(f"{key}:{cand['id']}", f"{label} (local)", "min",
                    Reading("astral", "-", mine), Reading(astronomy.ENGINE, astronomy.VERSION, other),
                    f"{SUN_TOL_MIN} min", round(gap, 1), AGREE if gap <= SUN_TOL_MIN else DISAGREE, inputs_hash(base))
        )
    if "moon_illumination" in sky:
        other_m = round(astronomy.moon_illumination(depart, tz), 3)
        diff, status = compare(float(sky["moon_illumination"]), other_m, MOON_TOL, 0.0)
        out.append(
            Receipt(f"moon:{cand['id']}", "moon illuminated fraction", "fraction",
                    Reading("astral (phase age)", "-", sky["moon_illumination"]), Reading(astronomy.ENGINE, astronomy.VERSION, other_m),
                    f"{MOON_TOL}", diff, status, inputs_hash(base))
        )
    return out


def _fuel(cand: dict[str, Any], vessel: dict[str, Any]) -> list[Receipt]:
    fuel = cand["fuel"]
    wave = float((cand.get("safety") or {}).get("max_wave_m") or 0.0)
    penalty = 1.0 + 0.10 * max(0.0, wave - 0.5)  # the same published assumption as engine/fuel.py
    rebuilt_cruise = litres_from_rate(float(vessel["cruise_lph"]), fuel["hours_out"] + fuel["hours_back"]) * penalty
    rebuilt_fishing = litres_from_rate(float(vessel["idle_lph"]), fuel["hours_fishing"])
    rebuilt = (rebuilt_cruise + rebuilt_fishing) * (1.0 + float(vessel["reserve_frac"]))
    shown = float(fuel["fuel_required_l"])
    diff, status = compare(shown, round(rebuilt, 1), *FUEL_REBUILD_TOL)
    inputs = {"hours": [fuel["hours_out"], fuel["hours_back"], fuel["hours_fishing"]], "vessel": vessel, "wave": wave}
    receipts = [
        Receipt(f"fuel:{cand['id']}", "fuel required (with reserve)", "l",
                Reading("engine/fuel.py", ENGINE_VERSION, shown), Reading("rebuilt from hours x burn rates (pint)", "1", round(rebuilt, 1)),
                f"{FUEL_REBUILD_TOL[1] * 100:.0f} % or {FUEL_REBUILD_TOL[0]} l", diff, status, inputs_hash(inputs))
    ]
    parts = fuel["fuel_cruise_l"] + fuel["fuel_fishing_l"] + fuel["fuel_reserve_l"]
    gap, ident = compare(shown, round(parts, 1), 0.35, 0.0)
    receipts.append(
        Receipt(f"fuel-sum:{cand['id']}", "cruise + fishing + reserve = required", "l",
                Reading("engine/fuel.py", ENGINE_VERSION, shown), Reading("sum of the three parts", "1", round(parts, 1)),
                "0.35 l (rounding)", gap, ident, inputs_hash(fuel))
    )
    return receipts


def run(evidence: dict[str, Any]) -> dict[str, Any]:
    """Receipts for every feasible candidate. ``status`` is confirmed, disagreement or partial."""
    receipts: list[Receipt] = []
    vessel = evidence.get("vessel")
    depart = datetime.fromisoformat(str(evidence["depart_time"]).replace("Z", "+00:00")) if evidence.get("depart_time") else None
    for cand in evidence.get("candidates", []):
        if not cand.get("feasible") or not cand.get("route") or not cand.get("fuel"):
            continue
        receipts += _distance(cand)
        if depart is not None:
            receipts += _sky(cand, depart, evidence.get("timezone", "UTC"))
        if vessel:
            receipts += _fuel(cand, vessel)
    statuses = {r.status for r in receipts}
    status = "disagreement" if DISAGREE in statuses else "partial" if UNAVAILABLE in statuses else "confirmed" if receipts else "none"
    return {
        "status": status,
        "engines": {
            "primary": "mitaungkot engine (spherical geometry, astral)",
            "secondary": [f"{geodesy.ENGINE} {geodesy.VERSION}", f"{astronomy.ENGINE} {astronomy.VERSION}", "pint (dimensional rebuild of fuel)"],
        },
        "counts": {s: sum(1 for r in receipts if r.status == s) for s in (AGREE, DISAGREE, UNAVAILABLE)},
        "receipts": [r.as_dict() for r in receipts],
    }
