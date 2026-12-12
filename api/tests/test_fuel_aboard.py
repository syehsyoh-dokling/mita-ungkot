"""The fuel aboard and the fisher's own boat figures."""

from __future__ import annotations

from conftest import LAMPULO

API = "/api/v1"


def _advise(client, **extra):
    body = {"origin": LAMPULO, "vessel": "perahu_5gt", "lang": "en", **extra}
    response = client.post(f"{API}/advice", json=body)
    assert response.status_code == 200, response.text
    return response.json()["evidence"]


def test_fuel_aboard_replaces_the_full_tank(client):
    evidence = _advise(client, fuel_l=30)
    assert evidence["vessel"]["tank_l"] == 30 and evidence["vessel"]["tank_capacity_l"] == 120
    assert all(c["fuel"]["tank_l"] == 30 for c in evidence["candidates"])


def test_an_almost_empty_tank_is_a_fuel_problem_not_a_lack_of_fish(client):
    evidence = _advise(client, fuel_l=1)
    codes = [b["code"] for b in evidence["blockers"]]
    assert "out_of_fuel_range" in codes and "no_suitable_habitat" not in codes


def test_safety_limits_can_only_be_lowered(client):
    vessel = _advise(client, boat={"max_wave_m": 9, "max_wind_ms": 4, "tank_l": 200})["vessel"]
    assert (vessel["max_wave_m"], vessel["max_wind_ms"], vessel["tank_l"]) == (1.25, 4, 200)
