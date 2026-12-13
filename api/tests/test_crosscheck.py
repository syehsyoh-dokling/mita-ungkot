"""Independent engines confirm (or contradict) the main engine; the harness acts on the verdict."""

from __future__ import annotations

import copy
import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from mitaungkot.config import get_settings
from mitaungkot.engine.pack import Pack
from mitaungkot.engines import astronomy, crosscheck, geodesy
from mitaungkot.harness import template_model
from mitaungkot.harness.checks import verify
from mitaungkot.orchestrator import orchestrate
from mitaungkot.units import litres_from_rate, nm_from

# the bundled pack is refreshed from time to time; ask about the start of its own forecast
_FORECAST = json.loads((Path(__file__).resolve().parents[2] / "data/packs/id-aceh/manifest.json").read_text(encoding="utf-8"))
NOW = datetime.fromisoformat(_FORECAST["layers"]["marine_forecast"]["time_start"].replace("Z", "+00:00")) + timedelta(hours=2)
REQUEST = {"origin": {"lat": 5.58, "lon": 95.28}, "vessel": "perahu_5gt", "fishing_hours": 4}


@pytest.fixture(scope="module")
def pack() -> Pack:
    return Pack(get_settings().packs_dir / "id-aceh")


@pytest.fixture(scope="module")
def answered(pack: Pack) -> dict:
    return orchestrate(REQUEST, pack, template_model, now=NOW, lang="en")


def test_geodesic_matches_known_distance():
    # one degree of latitude on the equator is 59.7 nm on WGS84
    assert geodesy.path_length_nm([(0.0, 100.0), (1.0, 100.0)]) == pytest.approx(59.7, abs=0.1)
    assert geodesy.bearing_deg((0.0, 0.0), (0.0, 1.0)) == pytest.approx(90.0)


def test_units_are_dimensional():
    assert nm_from(1.852, "kilometer") == pytest.approx(1.0, abs=1e-3)
    assert litres_from_rate(6.0, 2.5) == pytest.approx(15.0)


def test_orchestrated_answer_is_confirmed_by_independent_engines(answered):
    assert answered["status"] == "answered"
    verification = answered["evidence"]["verification"]
    assert verification["status"] in ("confirmed", "partial")  # partial only when the ephemeris is offline
    assert verification["counts"]["disagree"] == 0
    kinds = {r["id"].split(":")[0] for r in verification["receipts"]}
    assert {"distance", "bearing", "fuel", "fuel-sum"} <= kinds


def test_trace_lists_every_step_in_order(answered):
    names = [s["step"] for s in answered["trace"]]
    assert names == ["data_freshness", "official_warnings", "engine_evidence", "cross_check", "wording_and_verification"]
    assert all(s["status"] != "error" for s in answered["trace"])


def test_disagreement_stops_a_go_answer(answered):
    evidence = copy.deepcopy(answered["evidence"])
    zone = answered["answer"]["zone_id"]
    for receipt in evidence["verification"]["receipts"]:
        if receipt["id"] == f"distance:{zone}":
            receipt["status"], receipt["secondary"]["value"] = "disagree", receipt["primary"]["value"] * 1.2
    _, failures = verify(answered["answer"], evidence)
    assert any(f.check == "crosscheck" for f in failures)


def test_tampered_engine_distance_is_detected(answered):
    evidence = copy.deepcopy(answered["evidence"])
    cand = next(c for c in evidence["candidates"] if c["feasible"])
    cand["fuel"]["distance_one_way_nm"] *= 1.3
    verdict = crosscheck.run(evidence)
    assert verdict["status"] == "disagreement"
    assert any(r["id"] == f"distance:{cand['id']}" and r["status"] == "disagree" for r in verdict["receipts"])


def test_offline_ephemeris_is_reported_not_hidden(answered, monkeypatch):
    monkeypatch.setattr(astronomy, "available", lambda: False)
    verdict = crosscheck.run(answered["evidence"])
    assert verdict["status"] == "partial" and verdict["counts"]["unavailable"] >= 1
