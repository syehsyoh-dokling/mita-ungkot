from __future__ import annotations

import numpy as np
import pytest

from mitaungkot.engine import fuel
from mitaungkot.engine.fronts import detect_fronts
from mitaungkot.engine.geo import NM_KM, bearing_deg, haversine_km
from mitaungkot.engine.habitat import trapezoid
from mitaungkot.engine.route import NoRouteError, RouteGrid, plan_route

VESSEL = {"speed_kn": 8.0, "cruise_lph": 10.0, "idle_lph": 2.0, "tank_l": 200.0, "reserve_frac": 0.25}


def test_haversine_one_degree_of_latitude():
    assert haversine_km(0, 0, 1, 0) == pytest.approx(111.195, rel=1e-3)


def test_bearing_cardinal_directions():
    assert bearing_deg(0, 0, 1, 0) == pytest.approx(0, abs=0.1)
    assert bearing_deg(0, 0, 0, 1) == pytest.approx(90, abs=0.1)
    assert bearing_deg(0, 0, -1, 0) == pytest.approx(180, abs=0.1)


def test_trapezoid_shape():
    x = np.array([0, 1, 2, 3, 4, 5, np.nan])
    out = trapezoid(x, 1, 2, 3, 4)
    assert out[:6].tolist() == [0, 0, 1, 1, 0, 0]
    assert np.isnan(out[6])


def test_fuel_round_trip_and_reserve():
    pts = [(0.0, 0.0), (0.0, 1.0)]
    nm = float(haversine_km(0, 0, 0, 1)) / NM_KM
    t = fuel.trip_fuel(pts, VESSEL, fishing_hours=4)
    hours = 2 * nm / 8.0
    assert t["fuel_cruise_l"] == pytest.approx(hours * 10, abs=0.1)
    assert t["fuel_required_l"] == pytest.approx((hours * 10 + 8) * 1.25, abs=0.1)
    assert t["fits_tank"]


def test_current_helps_one_way_costs_the_other():
    pts = [(0.0, 0.0), (0.0, 1.0)]  # heading east
    still = fuel.trip_fuel(pts, VESSEL)
    tail = fuel.trip_fuel(pts, VESSEL, current_uv=(1.0, 0.0))
    assert tail["hours_out"] < still["hours_out"] < tail["hours_back"]


def test_waves_raise_burn():
    pts = [(0.0, 0.0), (0.0, 1.0)]
    assert fuel.trip_fuel(pts, VESSEL, wave_m=2.0)["fuel_cruise_l"] > fuel.trip_fuel(pts, VESSEL, wave_m=0.2)["fuel_cruise_l"]


def test_max_range_leaves_reserve():
    r = fuel.max_one_way_range_nm(VESSEL, 4)
    needed = fuel.trip_fuel([(0.0, 0.0), (0.0, r / 60.0)], VESSEL, fishing_hours=4)["fuel_required_l"]
    assert needed == pytest.approx(200.0, rel=0.02)


def test_fronts_found_on_a_temperature_step():
    lats = np.linspace(0, 1, 40)
    lons = np.linspace(0, 1, 40)
    sst = np.where(lons[None, :] < 0.5, 27.0, 29.0) * np.ones((40, 1))
    fr = detect_fronts(sst, lats, lons)
    assert fr.mask.any()
    assert fr.distance_km[:, 0].min() > fr.distance_km[:, 20].min()


def _grid(land_rows: list[tuple[int, int, int]]) -> RouteGrid:
    elev = np.full((30, 30), -100.0)
    for row, c0, c1 in land_rows:
        elev[row, c0:c1] = 10.0
    return RouteGrid.build(elev, np.linspace(5.0, 5.29, 30), np.linspace(95.0, 95.29, 30), draft_m=1.5)


def test_route_direct_in_open_water():
    r = plan_route(_grid([]), (5.02, 95.02), (5.02, 95.25))
    assert r["method"] == "direct" and len(r["waypoints"]) == 2


def test_route_goes_around_a_wall():
    g = _grid([(r, 14, 16) for r in range(25)])  # a wall with a gap at the top rows 25..29
    r = plan_route(g, (5.10, 95.02), (5.10, 95.27))
    assert r["method"] == "around_land" and len(r["waypoints"]) >= 3
    direct = float(haversine_km(5.10, 95.02, 5.10, 95.27)) / NM_KM
    assert r["distance_nm"] > direct


def test_route_fails_when_sealed():
    g = _grid([(r, 14, 16) for r in range(30)])
    with pytest.raises(NoRouteError):
        plan_route(g, (5.10, 95.02), (5.10, 95.27))


def test_start_on_shore_snaps_to_water():
    elev = np.full((30, 30), -100.0)
    elev[:, :3] = 20.0
    g = RouteGrid.build(elev, np.linspace(5.0, 5.29, 30), np.linspace(95.0, 95.29, 30), 1.5)
    r = plan_route(g, (5.1, 95.005), (5.1, 95.25))
    assert r["origin_snapped_km"] > 0
