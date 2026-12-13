"""Orchestration of one trip question: a fixed, inspectable sequence of tools with a trace.

    data freshness -> official warnings -> engine evidence -> independent cross-check
        -> wording model (verified, bounded retries) -> template fallback if the model cannot pass

The order is deterministic and each step records its tool, outcome and time, so a reader (or a judge)
can see which engine produced which number. The language model only words an answer; it never decides.
Nothing here is an agent loop that picks its own tools: that is what makes it checkable.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from ..engine.advisor import FRESHNESS_DAYS, build_evidence
from ..engine.pack import Pack
from ..engines import crosscheck, sandbox_check
from ..harness import loop, template_model
from ..harness.models import Model
from ..i18n import Lang
from ..integrations.sandcovery import Sandcovery
from ..integrations.wellknown import Wellknown

PHASE = {
    "data_freshness": "reason", "official_warnings": "reason", "cyclone_watch": "reason", "engine_evidence": "reason",
    "registry_discovery": "connect",
    "template_fallback": "act",
    "cross_check": "prove", "sandbox_verify": "prove", "wording_and_verification": "act",
}


class Trace:
    def __init__(self) -> None:
        self.steps: list[dict[str, Any]] = []

    def step(self, name: str, tool: str, fn: Callable[[], Any], summarize: Callable[[Any], tuple[str, str]]) -> Any:
        started = time.perf_counter()
        try:
            value = fn()
        except Exception as exc:  # noqa: BLE001 - a failed step is recorded, then re-raised for the caller
            self.steps.append({"step": name, "phase": PHASE.get(name, "act"), "tool": tool, "status": "error", "ms": round((time.perf_counter() - started) * 1000), "detail": f"{type(exc).__name__}: {exc}"})
            raise
        status, detail = summarize(value)
        self.steps.append({"step": name, "phase": PHASE.get(name, "act"), "tool": tool, "status": status, "ms": round((time.perf_counter() - started) * 1000), "detail": detail})
        return value


def _freshness_of(pack: Pack, now: datetime) -> dict[str, str]:
    states: dict[str, str] = {}
    for layer, (warn, degraded, hard) in FRESHNESS_DAYS.items():
        if not pack.has(layer):
            states[layer] = "missing"
            continue
        age = pack.age_days(layer, now)
        states[layer] = "fresh" if age <= warn else "aging" if age <= degraded else "degraded" if age <= hard else "stale"
    return states


def _freshness(states: dict[str, str]) -> tuple[str, str]:
    bad = [k for k, s in states.items() if s in ("stale", "missing")]
    return ("blocked" if bad else "ok"), (f"stale or missing: {bad}" if bad else f"layers: {states}")


def _registry_detail(r: dict[str, Any]) -> str:
    parts = []
    for need, res in r["needs"].items():
        rec = res.get("recommendation")
        parts.append(f"{need}: {rec['agent'] if rec else res.get('error', 'no live match')}")
    return "; ".join(parts)


def orchestrate(
    request: dict[str, Any],
    pack: Pack,
    model: Model,
    now: datetime | None = None,
    lang: Lang = "id",
    warnings: list[dict[str, Any]] | None = None,
    wellknown: Wellknown | None = None,
    sandbox: Sandcovery | None = None,
    climate: Any = None,
    storm: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """``wellknown`` and ``sandbox`` are optional: when given, a registry lookup and a sandboxed cross-check are added.

    Registry results stay in the response body, never in the evidence the wording model sees: text from a third-party
    registry must not be able to steer the answer.
    """
    now = now or datetime.now(UTC)
    warnings = warnings or []
    trace = Trace()
    trace.step("data_freshness", "freshness policy (pack ages)", lambda: _freshness_of(pack, now), _freshness)
    trace.step("official_warnings", "marine snapshots", lambda: warnings,
               lambda w: ("blocked" if w else "ok", f"{len(w)} active warning(s)" if w else "none active"))
    if storm and storm["status"] != "off":
        trace.step("cyclone_watch", "GDACS live cyclone feed", lambda: storm,
                   lambda s: ({"storm": "blocked", "clear": "ok"}.get(s["status"], s["status"]),
                              f"{s['name']} at {s['distance_km']} km" if s["status"] == "storm" else s["status"]))
    registry: dict[str, Any] | None = None
    if wellknown is not None:
        registry = trace.step(
            "registry_discovery", "Wellknown registry (find live data tools)", wellknown.discover,
            lambda r: ("ok" if r["status"] == "ok" else r["status"], _registry_detail(r)),
        )
    evidence = trace.step(
        "engine_evidence", "engine.advisor.build_evidence",
        lambda: build_evidence(pack, request, now, lang=lang, official_warning=bool(warnings), climate=climate, storm=storm),
        lambda e: ("ok" if e.get("recommended_id") else "no_go", f"{len(e.get('candidates', []))} candidate zones, recommended={e.get('recommended_id')}"),
    )
    evidence["verification"] = trace.step(
        "cross_check", "pyproj + Skyfield + pint", lambda: crosscheck.run(evidence),
        lambda v: ("ok" if v["status"] in ("confirmed", "none") else v["status"], f"{v['counts']}"),
    )
    if sandbox is not None:
        box = trace.step(
            "sandbox_verify", "Sandcovery sandbox (stdlib Vincenty + fuel arithmetic)", lambda: sandbox_check.run(evidence, sandbox),
            lambda b: ("ok" if b["status"] == "ran" and b.get("agree") == b.get("total") else b["status"] if b["status"] != "ran" else "disagree",
                       f"{b.get('agree')}/{b.get('total')} agree in {b.get('sandbox_id')}" if b["status"] == "ran" else b.get("reason", "")),
        )
        evidence["verification"] = sandbox_check.merge(evidence["verification"], box)
    outcome = trace.step(
        "wording_and_verification", "model + harness checks",
        lambda: loop.run(request, pack, model, now=now, lang=lang, evidence=evidence),
        lambda o: (o.status, f"{len(o.attempts)} attempt(s)"),
    )
    used = "llm" if model is not template_model else "template"
    # after a model error the loop words the answer with the template: say so
    if used == "llm" and any(f["check"] == "model_error" for a in outcome.attempts for f in a["failures"]):
        used = "template_fallback"
    if outcome.status == "refused" and model is not template_model:
        fallback = trace.step(
            "template_fallback", "template model + harness checks",
            lambda: loop.run(request, pack, template_model, now=now, lang=lang, evidence=evidence),
            lambda o: (o.status, f"{len(o.attempts)} attempt(s)"),
        )
        fallback.attempts = [*outcome.attempts, *fallback.attempts]
        outcome, used = fallback, "template_fallback"
    body = outcome.as_dict()
    body.update(model=used, warnings=warnings, pack=pack.id, trace=trace.steps)
    if registry is not None:
        body["registry"] = registry
    return body
