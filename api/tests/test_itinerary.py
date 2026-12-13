"""Radius, several stops in one trip, and per-species suitability in the alternatives."""

from __future__ import annotations

import pytest
from conftest import AS_OF, LAMPULO

from mitaungkot.config import get_settings
from mitaungkot.engine.advisor import build_evidence
from mitaungkot.engine.geo import NM_KM, haversine_km
from mitaungkot.engine.pack import Pack

BASE = {"origin": LAMPULO, "vessel": "kapal_20gt", "depart_time": "2026-12-13T21:00:00Z", "fishing_hours": 3}


@pytest.fixture(scope="module")
def pack() -> Pack:
    return Pack(get_settings().packs_dir / "id-aceh")


def far(ev, origin):
    return max(float(haversine_km(origin["lat"], origin["lon"], c["lat"], c["lon"])) for c in ev["candidates"]) if ev["candidates"] else 0.0


def test_radius_limits_how_far_zones_may_be(pack):
    wide = build_evidence(pack, {**BASE, "radius_km": 300}, AS_OF, lang="en")
    narrow = build_evidence(pack, {**BASE, "radius_km": 40}, AS_OF, lang="en")
    assert narrow["radius_km"] == 40 and wide["radius_km"] == 300
    assert far(narrow, LAMPULO) <= 40 * 1.02  # grid snapping tolerance
    assert far(wide, LAMPULO) > far(narrow, LAMPULO)


def test_default_radius_is_100_km(pack):
    ev = build_evidence(pack, BASE, AS_OF, lang="en")
    assert ev["radius_km"] == 100.0 and far(ev, LAMPULO) <= 100 * 1.02


def test_alternatives_carry_a_score_per_requested_species(pack):
    ev = build_evidence(pack, BASE, AS_OF, lang="en")
    assert ev["candidates"] and all(set(c["species_scores"]) >= set(c["species"]) for c in ev["candidates"])
    assert all(0 <= v <= 1 for c in ev["candidates"] for v in c["species_scores"].values())


def test_one_stop_is_the_recommended_zone(pack):
    ev = build_evidence(pack, {**BASE, "stops": 1}, AS_OF, lang="en")
    it = ev["itinerary"]
    assert it["achieved"] == 1 and it["stops"][0]["id"] == ev["recommended_id"]
    assert it["stop_waypoint_index"] == [len(it["waypoints"]) - 1]


def test_several_stops_are_ordered_routed_and_fuelled_for_the_whole_trip(pack):
    ev = build_evidence(pack, {**BASE, "stops": 3}, AS_OF, lang="en")
    it = ev["itinerary"]
    one = build_evidence(pack, {**BASE, "stops": 1}, AS_OF, lang="en")["itinerary"]
    assert 1 <= it["achieved"] <= 3 and it["requested"] == 3
    assert len(it["stops"]) == it["achieved"] == len(it["stop_waypoint_index"])
    # the route starts at the water next to the given origin (the official harbour position, KKP PIPP)
    assert float(haversine_km(LAMPULO["lat"], LAMPULO["lon"], *it["waypoints"][0])) < 3
    for stop, idx in zip(it["stops"], it["stop_waypoint_index"], strict=True):
        assert it["waypoints"][idx] == [stop["lat"], stop["lon"]]
    assert it["fuel"]["fits_tank"] and it["safety"]["status"] == "ok"
    if it["achieved"] > 1:
        assert it["fuel"]["fuel_required_l"] > one["fuel"]["fuel_required_l"]  # more stops cost more fuel
        assert it["fuel"]["hours_fishing"] == pytest.approx(3 * it["achieved"], abs=0.1)
        assert all(s["straight_leg_nm"] > 0 for s in it["stops"])


def test_stops_are_dropped_with_a_reason_when_the_tank_cannot_cover_them(pack):
    ev = build_evidence(pack, {**BASE, "vessel": "perahu_5gt", "stops": 5, "radius_km": 250, "fishing_hours": 8}, AS_OF, lang="en")
    it = ev["itinerary"] if ev.get("itinerary") else None
    if it is None:  # a trip that cannot be made at all is also an honest outcome
        assert ev["recommended_id"] is None
        return
    assert it["achieved"] < 5 and it["not_possible"], "fewer stops than requested must say why"
    assert it["fuel"]["fits_tank"]


def test_nm_km_constant_is_the_engines():
    assert NM_KM == 1.852
