"""The week ahead and the questions about it."""

from __future__ import annotations

from conftest import LAMPULO

from mitaungkot.web_api import ask

API = "/api/v1"
TRIP = {"origin": LAMPULO, "vessel": "perahu_5gt", "lang": "en"}


def test_outlook_covers_a_week_and_only_offers_places_on_days_to_go(client):
    body = client.post(f"{API}/outlook", json=TRIP).json()
    assert len(body["days"]) == 7 and body["days"][0]["weather"]["max_wave_m"] is not None
    for day in body["days"]:
        assert day["verdict"] in {"go", "no_go", "unknown"}
        assert (day["route"] is not None) == (day["verdict"] == "go")
        # warnings only ever ride on a go day, and each says what and where
        assert isinstance(day["warnings"], list) and (day["verdict"] == "go" or not day["warnings"])
        for w in day["warnings"]:
            assert w["kind"] in {"rough_for_season", "storm_far", "near_route"}
            if w["kind"] == "near_route":
                assert 0 <= w["km"] <= 60 and 0 <= w["bearing"] < 360
    go = [d["date"] for d in body["days"] if d["verdict"] == "go"]
    assert body["best_date"] in go if go else body["best_date"] is None


def test_the_fuel_aboard_never_decides_whether_to_go(client):
    """Fuel is a checklist item before leaving; the week assumes a full tank."""
    full = client.post(f"{API}/outlook", json=TRIP).json()
    empty = client.post(f"{API}/outlook", json={**TRIP, "fuel_l": 1}).json()
    assert [d["verdict"] for d in empty["days"]] == [d["verdict"] for d in full["days"]]
    for d in empty["days"]:
        assert d["verdict"] != "no_go" or d["why"] is not None


def test_a_position_on_land_asks_for_a_landing_site_instead_of_advice(client):
    """Fishers ride to a landing site of their choice; from land there is no advice, only how far the sea is."""
    inland = {"lat": 5.45, "lon": 95.45}  # Aceh Besar, away from the sea
    body = client.post(f"{API}/outlook", json={**TRIP, "origin": inland}).json()
    land = body["on_land"]
    assert land is not None and land["water_km"] > 0 and land["ports"]
    assert all(p["km"] <= 50 for p in land["ports"])
    assert all(d["verdict"] == "unknown" and not d["spots"] for d in body["days"]) and body["best_date"] is None
    assert client.post(f"{API}/outlook", json=TRIP).json()["on_land"] is None


def test_ask_answers_from_the_outlook_without_a_model(client):
    body = client.post(f"{API}/ask", json={"question": "When should I go?", "trip": TRIP}).json()
    assert body["source"] == "rules" and "skipper" in body["answer"]


def test_a_model_answer_with_an_invented_number_or_promise_is_rejected():
    assert ask.check("Waves up to 0.8 m on Monday.", '{"max_wave_m": 0.8}')
    assert not ask.check("Waves up to 0.3 m on Monday.", '{"max_wave_m": 0.8}')
    assert not ask.check("It is guaranteed to be fine.", "{}")


def test_sea_conditions_cover_the_start_and_the_area_around_it(client):
    body = client.get(f"{API}/conditions", params={"lat": LAMPULO["lat"], "lon": LAMPULO["lon"], "radius_km": 100}).json()
    assert body["hours"] and body["days"]
    hour = body["hours"][0]
    for key in ("wave_height", "wind_speed", "wind_gust", "rain", "weather_code", "current_ms"):
        assert key in hour
    day = body["days"][0]
    assert "wave_height" in day["here"]
    for worst in day["area"].values():
        assert worst["km"] <= 100 and 0 <= worst["bearing"] < 360
    assert set(body["observed"]) == {"sst_c", "chlorophyll_mg_m3", "sea_level_m"}
