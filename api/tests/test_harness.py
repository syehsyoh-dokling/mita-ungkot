from __future__ import annotations

import copy
from datetime import UTC, datetime

import pytest
from conftest import AS_OF, LAMPULO

from mitaungkot.config import get_settings
from mitaungkot.engine.advisor import build_evidence
from mitaungkot.engine.pack import Pack
from mitaungkot.harness import loop, template_model, verify


@pytest.fixture(scope="module")
def pack() -> Pack:
    return Pack(get_settings().packs_dir / "id-aceh")


REQ = {"origin": LAMPULO, "vessel": "perahu_5gt", "depart_time": "2026-12-13T21:00:00Z"}


@pytest.fixture(scope="module")
def evidence(pack):
    return build_evidence(pack, REQ, AS_OF, lang="en")


def test_template_answer_passes_every_check(evidence):
    answer, failures = verify(template_model(REQ, evidence, []), evidence)
    assert answer is not None and answer.decision == "go" and failures == []


@pytest.fixture()
def degraded_evidence(tmp_path):
    """The bundled pack is refreshed daily, so age its chlorophyll layer on a copy instead of relying on its date."""
    import json
    import shutil

    source = get_settings().packs_dir / "id-aceh"
    copy_dir = tmp_path / "id-aceh"
    shutil.copytree(source, copy_dir)
    manifest = json.loads((copy_dir / "manifest.json").read_text(encoding="utf-8"))
    manifest["layers"]["chlorophyll"]["time_end"] = "2026-10-25T12:00:00Z"  # 48 days before AS_OF: degraded (30-90 d)
    (copy_dir / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return build_evidence(Pack(copy_dir), REQ, AS_OF, lang="en")


def test_degraded_chlorophyll_lowers_confidence_and_demands_a_caveat(degraded_evidence):
    evidence = degraded_evidence
    assert evidence["data"]["chlorophyll"]["status"] == "degraded"
    assert evidence["confidence"] == "low"
    raw = template_model(REQ, evidence, [])
    raw["caveats"] = raw["caveats"][:1]
    _, failures = verify(raw, evidence)
    assert [f.check for f in failures] == ["caveats"]


@pytest.mark.parametrize(
    ("mutate", "expected"),
    [
        (lambda a: a.update(fuel_required_l=a["fuel_required_l"] / 2), "fuel"),
        (lambda a: a.update(distance_one_way_nm=1.0), "distance"),
        (lambda a: a.update(target_lat=a["target_lat"] + 1), "zone"),
        (lambda a: a.update(zone_id="nonexistent-9"), "zone"),
        (lambda a: a.update(gear=["pukat_cincin"]), "gear"),
        (lambda a: a.update(species=["paus_biru"]), "species"),
        (lambda a: a.update(decision="no_go", zone_id=None, reasons=["unsafe_weather"]), "decision"),
        (lambda a: a["steps"].append("Carry 999 litres of fuel."), "numbers_in_text"),
        (lambda a: a.update(unexpected="x"), "schema"),
    ],
)
def test_wrong_answers_are_caught(evidence, mutate, expected):
    raw = copy.deepcopy(template_model(REQ, evidence, []))
    mutate(raw)
    _, failures = verify(raw, evidence)
    assert expected in {f.check for f in failures}


def test_loop_retries_with_feedback_then_succeeds(pack):
    calls = []

    def flaky(request, evidence, feedback):
        calls.append(feedback)
        raw = template_model(request, evidence, feedback)
        if not feedback:
            raw["fuel_required_l"] = 5.0
        return raw

    out = loop.run(REQ, pack, flaky, now=AS_OF, lang="en")
    assert out.status == "answered" and len(out.attempts) == 2
    assert calls[1] and calls[1][0]["check"] == "fuel"


def test_loop_refuses_after_bounded_retries_and_never_shows_model_text(pack):
    def liar(request, evidence, feedback):
        raw = template_model(request, evidence, feedback)
        raw["fuel_required_l"] = 1.0
        return raw

    out = loop.run(REQ, pack, liar, now=AS_OF, lang="en")
    assert out.status == "refused" and out.answer is None and len(out.attempts) == 3
    assert "fuel" in out.refusal["failed_checks"]


def test_crashing_model_is_a_failed_attempt_not_a_crash(pack):
    def broken(*_):
        raise RuntimeError("boom")

    out = loop.run(REQ, pack, broken, now=AS_OF)
    assert out.attempts[0]["failures"][0]["check"] == "model_error"
    # the fixed template words the same verified numbers instead of making the fisher wait for another try
    assert len(out.attempts) == 2 and out.attempts[1]["failures"] == [] and out.status == "answered"


def test_stale_sst_blocks_everything(pack):
    late = datetime(2026, 12, 20, tzinfo=UTC)
    out = loop.run(REQ, pack, template_model, now=late, lang="en")
    assert out.status == "answered" and out.answer["decision"] == "no_go"
    assert "data_stale" in out.answer["reasons"]


def test_outside_region_is_no_go(pack):
    req = {**REQ, "origin": {"lat": -6.2, "lon": 106.8}}
    out = loop.run(req, pack, template_model, now=AS_OF)
    assert out.answer["decision"] == "no_go" and out.answer["reasons"] == ["origin_outside_region"]


def test_unsafe_sea_blocks_a_small_boat_but_not_a_big_one(pack):
    req = {**REQ, "vessel": {"speed_kn": 7, "cruise_lph": 5, "idle_lph": 1, "tank_l": 120, "reserve_frac": 0.25,
                             "max_wave_m": 0.3, "max_wind_ms": 10, "draft_m": 1.0, "gears": ["pancing_tonda"]}}
    ev = build_evidence(pack, req, AS_OF)
    assert ev["recommended_id"] is None and "unsafe_weather" in {b["code"] for b in ev["blockers"]}


def test_official_warning_turns_zones_infeasible(pack):
    ev = build_evidence(pack, REQ, AS_OF, official_warning=True)
    assert ev["recommended_id"] is None and "official_warning" in {b["code"] for b in ev["blockers"]}


def test_prompt_carries_the_template_draft_and_repeats_are_dropped(evidence):
    from mitaungkot.harness.models import _tidy, build_prompt

    assert "DRAFT:" in build_prompt(REQ, evidence, [])
    tidy = _tidy({"steps": ["a", "a", " ", "b"], "caveats": ["x", "x"], "reasons": []})
    assert tidy["steps"] == ["a", "b"] and tidy["caveats"] == ["x"]
