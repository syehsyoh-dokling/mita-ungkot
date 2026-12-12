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
from ..engines import crosscheck
from ..harness import loop, template_model
from ..harness.models import Model
from ..i18n import Lang


class Trace:
    def __init__(self) -> None:
        self.steps: list[dict[str, Any]] = []

    def step(self, name: str, tool: str, fn: Callable[[], Any], summarize: Callable[[Any], tuple[str, str]]) -> Any:
        started = time.perf_counter()
        try:
            value = fn()
        except Exception as exc:  # noqa: BLE001 - a failed step is recorded, then re-raised for the caller
            self.steps.append({"step": name, "tool": tool, "status": "error", "ms": round((time.perf_counter() - started) * 1000), "detail": f"{type(exc).__name__}: {exc}"})
            raise
        status, detail = summarize(value)
        self.steps.append({"step": name, "tool": tool, "status": status, "ms": round((time.perf_counter() - started) * 1000), "detail": detail})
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


def orchestrate(
    request: dict[str, Any],
    pack: Pack,
    model: Model,
    now: datetime | None = None,
    lang: Lang = "id",
    warnings: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    warnings = warnings or []
    trace = Trace()
    trace.step("data_freshness", "freshness policy (pack ages)", lambda: _freshness_of(pack, now), _freshness)
    trace.step("official_warnings", "marine snapshots", lambda: warnings,
               lambda w: ("blocked" if w else "ok", f"{len(w)} active warning(s)" if w else "none active"))
    evidence = trace.step(
        "engine_evidence", "engine.advisor.build_evidence",
        lambda: build_evidence(pack, request, now, lang=lang, official_warning=bool(warnings)),
        lambda e: ("ok" if e.get("recommended_id") else "no_go", f"{len(e.get('candidates', []))} candidate zones, recommended={e.get('recommended_id')}"),
    )
    evidence["verification"] = trace.step(
        "cross_check", "pyproj + Skyfield + pint", lambda: crosscheck.run(evidence),
        lambda v: ("ok" if v["status"] in ("confirmed", "none") else v["status"], f"{v['counts']}"),
    )
    outcome = trace.step(
        "wording_and_verification", "model + harness checks",
        lambda: loop.run(request, pack, model, now=now, lang=lang, evidence=evidence),
        lambda o: (o.status, f"{len(o.attempts)} attempt(s)"),
    )
    used = "llm" if model is not template_model else "template"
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
    return body
