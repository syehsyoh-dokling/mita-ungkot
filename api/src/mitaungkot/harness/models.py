"""Model adapters for the harness loop.

``template_model`` needs no language model: it is the offline fallback and the reference for what a
correct answer looks like. ``OpenAICompatModel`` wraps any OpenAI-compatible chat endpoint (cloud
or on-device) behind the same ``(request, evidence, feedback) -> dict`` interface.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from ..i18n import gear_text, text

Model = Callable[[dict[str, Any], dict[str, Any], list[dict[str, str]]], dict[str, Any]]


def _local(iso_time: str, tz: str) -> str:
    dt = datetime.fromisoformat(iso_time.replace("Z", "+00:00")).astimezone(ZoneInfo(tz))
    return dt.strftime("%d-%m-%Y %H:%M")


def template_model(request: dict[str, Any], evidence: dict[str, Any], feedback: list[dict[str, str]]) -> dict[str, Any]:
    """Compose an answer straight from the evidence, in the evidence language."""
    lang = evidence.get("lang", "id")
    if evidence.get("recommended_id") is None:
        blockers = evidence.get("blockers", [])
        return {
            "decision": "no_go",
            "steps": [text("no_go", lang), *[b["message"] for b in blockers]],
            "reasons": [b["code"] for b in blockers],
        }
    cand = next(c for c in evidence["candidates"] if c["id"] == evidence["recommended_id"])
    names, fuel, sea, tz = evidence["species_names"], cand["fuel"], cand["safety"], evidence["timezone"]
    main = cand["species"][0]
    gear = cand["gear_by_species"][main]
    species = [s for s in cand["species"] if set(cand["gear_by_species"][s]) & set(gear)]
    steps = [
        text("depart", lang, when=_local(evidence["depart_time"], tz), lat=cand["lat"], lon=cand["lon"]),
        text("distance", lang, nm=fuel["distance_one_way_nm"], out=fuel["hours_out"], back=fuel["hours_back"]),
        text("fuel", lang, req=fuel["fuel_required_l"], reserve=fuel["fuel_reserve_l"]),
        text(
            "gear",
            lang,
            gear=", ".join(gear_text(g, lang) for g in gear),
            species=", ".join(names[s] for s in species),
        ),
        text("sea", lang, wave=sea["max_wave_m"], wind=sea["max_wind_ms"], limit=sea["effective_limit_wave_m"]),
        text("back", lang, when=_local(fuel["return_time"], tz)),
    ]
    if cand["route"]["method"] == "around_land":
        points = "; ".join(f"{p[0]:.4f}, {p[1]:.4f}" for p in cand["route"]["waypoints"][1:-1])
        steps.insert(1, text("around_land", lang, points=points))
    caveats = [text("caveat_habitat", lang), text("caveat_navigation", lang), text("caveat_wave", lang)]
    if evidence.get("region_limited"):
        caveats.append(text("caveat_region", lang))
    caveats += [
        text("caveat_aging" if state["status"] == "aging" else "caveat_degraded", lang, layer=layer, age=state["age_days"])
        for layer, state in evidence["data"].items()
        if state["status"] in ("aging", "degraded")
    ]
    return {
        "decision": "go",
        "zone_id": cand["id"],
        "target_lat": cand["lat"],
        "target_lon": cand["lon"],
        "species": species,
        "gear": gear,
        "distance_one_way_nm": fuel["distance_one_way_nm"],
        "fuel_required_l": fuel["fuel_required_l"],
        "steps": steps,
        "caveats": caveats,
    }


SYSTEM_PROMPT = """You write trip advice for a small-scale fisher.
You are given EVIDENCE computed by deterministic engines. Rules:
1. Use only facts and numbers that appear in EVIDENCE. Never compute or estimate a new number.
2. If EVIDENCE.recommended_id is null, the decision is "no_go" and "reasons" lists the codes in EVIDENCE.blockers.
3. Otherwise the decision is "go" for a candidate whose "feasible" is true, copying its id, lat, lon, distance and fuel exactly.
4. "steps" is a short ordered list of instructions in the language given by EVIDENCE.lang ("id" Indonesian, "en" English), plain words, one action per step.
5. A "go" answer needs at least one caveat saying the zone score is a habitat match from satellite data, not a sighting of fish. Add one more caveat for each data layer whose status is "aging".
6. If EVIDENCE.region_limited is not null, add a caveat saying better zones may lie outside the downloaded region (use the word "region" or "wilayah").
7. A DRAFT answer made by the deterministic template is given. Keep every fact and number of the DRAFT, keep one step per action in the same order, and rewrite the steps and caveats in warm, plain language a fisher would say aloud. Do not drop a step, do not repeat a caveat, do not add facts.
8. Reply with one JSON object and nothing else, with exactly these keys:
   decision, zone_id, target_lat, target_lon, species, gear, distance_one_way_nm, fuel_required_l, steps, reasons, caveats."""

_KEEP = ("depart_time", "timezone", "lang", "confidence", "data", "vessel", "species_names", "recommended_id", "blockers", "region_limited")
_CANDIDATE_KEEP = ("id", "feasible", "blockers", "species", "gear_by_species", "lat", "lon", "habitat_score", "drivers", "fuel", "safety", "sky")


def slim_evidence(evidence: dict[str, Any]) -> dict[str, Any]:
    """Evidence without bulky fields: small enough for an on-device model."""
    out = {k: evidence[k] for k in _KEEP if k in evidence}
    out["candidates"] = [
        {k: c[k] for k in _CANDIDATE_KEEP}
        | {"route": c["route"] and {key: c["route"][key] for key in ("method", "distance_nm", "waypoints")}}
        for c in evidence.get("candidates", [])
    ]
    return out


def build_prompt(request: dict[str, Any], evidence: dict[str, Any], feedback: list[dict[str, str]]) -> str:
    parts = [SYSTEM_PROMPT, "", "REQUEST:", json.dumps(request, ensure_ascii=False), "", "EVIDENCE:", json.dumps(slim_evidence(evidence), ensure_ascii=False)]
    parts += ["", "DRAFT:", json.dumps(template_model(request, evidence, []), ensure_ascii=False)]
    if feedback:
        parts += ["", "Your previous answer was rejected by the verifier. Fix exactly these problems:"]
        parts += [f"- [{f['check']}] {f['message']}" for f in feedback]
    return "\n".join(parts)


def parse_json_answer(reply: str) -> dict[str, Any]:
    """Extract the first JSON object from model text (tolerates code fences and chatter)."""
    start = reply.find("{")
    if start < 0:
        raise ValueError("model reply contains no JSON object")
    obj, _ = json.JSONDecoder().raw_decode(reply[start:])
    if not isinstance(obj, dict):
        raise ValueError("model reply is not a JSON object")
    return obj


def _tidy(answer: dict[str, Any]) -> dict[str, Any]:
    """Drop repeated or empty lines a model sometimes emits; nothing else is changed."""
    for key in ("steps", "reasons", "caveats"):
        if isinstance(answer.get(key), list):
            answer[key] = list(dict.fromkeys(x for x in answer[key] if isinstance(x, str) and x.strip()))
    return answer


class OpenAICompatModel:
    """Any OpenAI-compatible ``/chat/completions`` endpoint, behind the harness interface."""

    def __init__(
        self, base_url: str, api_key: str, model: str, timeout: float = 40.0, client: httpx.Client | None = None,
        extra_headers: dict[str, str] | None = None, fallbacks: tuple[str, ...] = (),
    ) -> None:
        self.endpoint = base_url.rstrip("/")
        if not self.endpoint.endswith("/chat/completions"):
            self.endpoint += "/chat/completions"
        self.api_key, self.model, self.timeout = api_key, model, timeout
        self._client = client
        self.extra_headers = extra_headers or {}
        #: tried in order when the provider cannot serve a model right now (taken down, degraded, empty reply)
        self.fallbacks = tuple(m for m in fallbacks if m and m != model)

    def __call__(self, request: dict[str, Any], evidence: dict[str, Any], feedback: list[dict[str, str]]) -> dict[str, Any]:
        prompt = build_prompt(request, evidence, feedback)
        headers = {"Authorization": f"Bearer {self.api_key}", **self.extra_headers}
        client = self._client or httpx.Client(timeout=self.timeout)
        try:
            for index, model in enumerate((self.model, *self.fallbacks)):
                body = {"model": model, "temperature": 0, "messages": [{"role": "user", "content": prompt}]}
                response = client.post(self.endpoint, json=body, headers=headers)
                content = response.json()["choices"][0]["message"].get("content") if response.status_code == 200 else None
                if content or index == len(self.fallbacks):
                    response.raise_for_status()
                    if not content:
                        raise ValueError(f"{model} returned an empty reply")
                    self.used = model
                    return _tidy(parse_json_answer(content))
            raise AssertionError("unreachable")
        finally:
            if self._client is None:
                client.close()
