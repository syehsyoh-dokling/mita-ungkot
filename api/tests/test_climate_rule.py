"""The long-history baseline as an engine input: a forecast far into the seasonal tail blocks a trip."""

from __future__ import annotations

import pytest
from conftest import AS_OF, LAMPULO

from mitaungkot.config import get_settings
from mitaungkot.engine import advisor
from mitaungkot.engine.advisor import build_evidence
from mitaungkot.engine.pack import Pack
from mitaungkot.harness import template_model, verify

REQ = {"origin": LAMPULO, "vessel": "perahu_5gt", "depart_time": "2026-12-13T21:00:00Z"}


@pytest.fixture(scope="module")
def pack() -> Pack:
    return Pack(get_settings().packs_dir / "id-aceh")


def stub(p90_wave: float, p90_wind: float = 99.0):
    def climate(variable, lat, lon, day, value=None):
        if variable in ("sst", "chlorophyll"):
            return {"status": "ok", "years": [2003, 2026], "normal": {"median": 28.0, "mean": 28.0, "p10": 27.0, "p90": 29.0},
                    "value": {"observed": value, "z": 0.5, "band": "normal"}} if value is not None else None
        p90 = p90_wave if variable == "wave_height" else p90_wind
        return {"status": "ok", "years": [2003, 2026], "normal": {"median": p90 / 2, "mean": p90 / 2, "p10": 0.0, "p90": p90}}

    return climate


def test_no_baseline_changes_nothing(pack):
    plain = build_evidence(pack, REQ, AS_OF, lang="en")
    assert plain["climate_used"] is False and all(c["climate"] == {} for c in plain["candidates"])


def test_normal_season_keeps_the_trip_and_records_the_comparison(pack):
    ev = build_evidence(pack, REQ, AS_OF, lang="en", climate=stub(p90_wave=99.0))
    assert ev["climate_used"] is True and ev["recommended_id"]
    clim = _best(ev)["climate"]
    assert clim["wave_height"]["above_p90"] is False and clim["sst"]["band"] == "normal"
    answer, failures = verify(template_model(REQ, ev, []), ev)
    assert answer is not None and answer.decision == "go" and failures == []


def test_exceptional_forecast_below_the_vessel_limit_is_a_warning_not_a_no_go(pack, monkeypatch):
    """Go or not rests on the sea on the route against the boat's limits; a season-rough sea below them only warns."""
    base = build_evidence(pack, REQ, AS_OF, lang="en")
    wave = _best(base)["safety"]["max_wave_m"]
    limit = _best(base)["safety"]["limit_wave_m"]
    assert wave < 0.7 * limit
    monkeypatch.setitem(advisor.SEASON_TAIL_SHARE, "wave_height", ("max_wave_m", "limit_wave_m", wave / limit - 0.01))
    ev = build_evidence(pack, REQ, AS_OF, lang="en", climate=stub(p90_wave=wave / 2))
    flagged = next(c for c in ev["candidates"] if c["id"] == base["recommended_id"])
    assert "rough_for_season" in flagged["warnings"] and "rough_for_season" not in flagged["blockers"]
    assert flagged["feasible"] is True
    answer, failures = verify(template_model(REQ, ev, []), ev)
    assert answer is not None and failures == []


def test_unusual_but_far_from_the_limit_is_not_blocked(pack, monkeypatch):
    base = build_evidence(pack, REQ, AS_OF, lang="en")
    wave = _best(base)["safety"]["max_wave_m"]
    limit = _best(base)["safety"]["limit_wave_m"]
    monkeypatch.setitem(advisor.SEASON_TAIL_SHARE, "wave_height", ("max_wave_m", "limit_wave_m", wave / limit + 0.2))
    ev = build_evidence(pack, REQ, AS_OF, lang="en", climate=stub(p90_wave=wave / 2))
    assert ev["recommended_id"] == base["recommended_id"]
    assert _best(ev)["climate"]["wave_height"]["above_p90"] is True


def _best(ev):
    return next(c for c in ev["candidates"] if c["id"] == ev["recommended_id"])
