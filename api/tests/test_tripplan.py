"""Trips through the chosen points."""

from __future__ import annotations

from conftest import LAMPULO

API = "/api/v1"
TRIP = {"origin": LAMPULO, "vessel": "perahu_5gt", "lang": "en"}


def _spots(client, count):
    ev = client.post(f"{API}/evidence", json=TRIP).json()
    seen = []
    for c in ev["candidates"]:
        if c["route"] and all(abs(c["lat"] - s["lat"]) + abs(c["lon"] - s["lon"]) > 0.1 for s in seen):
            seen.append({"lat": c["lat"], "lon": c["lon"]})
    return seen[:count]


def test_legs_arrive_in_order_and_come_home(client):
    points = _spots(client, 3)
    body = client.post(f"{API}/trip-plan", json={"trip": TRIP, "points": points}).json()
    legs = body["legs"]
    assert len(legs) == len(points) + 1 and legs[0]["from"] == -1 and legs[-1]["to"] == -1
    assert sorted(body["order"]) == list(range(len(points)))
    assert all(a["arrive"] < b["arrive"] for a, b in zip(legs[:-1], legs[1:], strict=True))
    assert body["totals"]["distance_km"] > 0 and body["totals"]["return_time"] == legs[-1]["arrive"]


def test_too_little_fuel_and_points_outside_are_said_plainly(client):
    points = _spots(client, 1)
    body = client.post(f"{API}/trip-plan", json={"trip": {**TRIP, "fuel_l": 1}, "points": points}).json()
    assert body["totals"]["fits_fuel"] is False
    far = client.post(f"{API}/trip-plan", json={"trip": TRIP, "points": [{"lat": 30, "lon": 130}]})
    assert far.status_code == 422 and far.json()["detail"]["code"] == "outside_region"
