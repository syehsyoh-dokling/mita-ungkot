"""Regions built on request, without touching the network."""

from __future__ import annotations

from conftest import LAMPULO

from mitaungkot.config import get_settings
from mitaungkot.connectors import ondemand
from mitaungkot.engine.pack import Pack

API = "/api/v1"


def test_box_surrounds_the_point_and_coverage_is_asia_pacific():
    region = ondemand.region_for(9.93, 76.26)
    west, south, east, north = region.bbox
    assert south <= 9.93 <= north and west <= 76.26 <= east and region.ports == ()
    assert ondemand.in_coverage(35.6, 139.7) and ondemand.in_coverage(-17.7, -149.4)
    assert not ondemand.in_coverage(51.5, -0.1) and not ondemand.in_coverage(40.7, -74.0)


def test_nearest_sea_from_the_harbour_is_close():
    pack = Pack(get_settings().packs_dir / "id-aceh")
    launch = ondemand.nearest_sea(pack, LAMPULO["lat"], LAMPULO["lon"])
    assert launch and launch["km"] < 20 and pack.contains(launch["lat"], launch["lon"])


def test_a_point_near_the_edge_of_a_pack_is_not_served_by_it():
    pack = Pack(get_settings().packs_dir / "id-aceh")
    west, south, east, north = pack.region["bbox"]
    assert ondemand.serves(pack, LAMPULO["lat"], LAMPULO["lon"])
    assert not ondemand.serves(pack, north - 0.3, (west + east) / 2)


def test_route_answers_ready_inside_a_pack_and_refuses_far_away(client):
    ready = client.post(f"{API}/regions/at", json=LAMPULO).json()
    assert ready["status"] == "ready" and ready["pack"] == "id-aceh" and ready["launch"]["km"] < 20
    far = client.post(f"{API}/regions/at", json={"lat": 51.5, "lon": -0.1}).json()
    assert far == {"status": "unavailable", "reason": "outside_asia_pacific"}
