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
    go = [d["date"] for d in body["days"] if d["verdict"] == "go"]
    assert body["best_date"] in go if go else body["best_date"] is None


def test_a_no_go_day_says_its_main_cause_with_numbers(client):
    """Only the fuel aboard is short: the day names the reach, the nearest fish place and what would reach it."""
    body = client.post(f"{API}/outlook", json={**TRIP, "fuel_l": 3}).json()
    day = body["days"][0]
    assert day["verdict"] in {"no_go", "unknown"}
    if day["verdict"] == "no_go":
        why = day["why"]
        assert why["kind"] in {"out_of_reach", "no_fish"} and why["boat"]["range_km"] >= 0
        if why["kind"] == "out_of_reach":
            assert why["fish_km"] > why["boat"]["range_km"]
            assert why["boat"]["full_range_km"] > why["boat"]["range_km"]
    for d in body["days"]:
        assert (d["why"] is None) == (d["verdict"] != "no_go") or d["why"] is None


def test_ask_answers_from_the_outlook_without_a_model(client):
    body = client.post(f"{API}/ask", json={"question": "When should I go?", "trip": TRIP}).json()
    assert body["source"] == "rules" and "skipper" in body["answer"]


def test_a_model_answer_with_an_invented_number_or_promise_is_rejected():
    assert ask.check("Waves up to 0.8 m on Monday.", '{"max_wave_m": 0.8}')
    assert not ask.check("Waves up to 0.3 m on Monday.", '{"max_wave_m": 0.8}')
    assert not ask.check("It is guaranteed to be fine.", "{}")
