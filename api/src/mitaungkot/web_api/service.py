"""Application services shared by REST routes, the MCP server and tests."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from ..engine.pack import Pack
from ..harness import loop, template_model
from ..harness.models import Model
from ..marine.service import active_warnings
from .schemas import AdviceRequest


def advise(
    session: Session | None,
    pack: Pack,
    req: AdviceRequest,
    model: Model,
    now: datetime,
) -> dict[str, Any]:
    """Run the verified loop. If a configured LLM cannot pass verification, fall back to the template.

    The fallback is itself verified, and the response says which model produced the answer.
    """
    warnings = active_warnings(session, pack.id, now) if session is not None else []
    engine_request = req.engine_request()
    args = {"now": now, "lang": req.lang, "official_warning": bool(warnings)}
    outcome = loop.run(engine_request, pack, model, **args)
    used = "llm" if model is not template_model else "template"
    if outcome.status == "refused" and model is not template_model:
        fallback = loop.run(engine_request, pack, template_model, **args)
        fallback.attempts = [*outcome.attempts, *fallback.attempts]
        outcome, used = fallback, "template_fallback"
    body = outcome.as_dict()
    body["model"] = used
    body["warnings"] = warnings
    body["pack"] = pack.id
    return body


def canonical_sha256(payload: Any) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def build_package(mission_id: str, name: str, pack: Pack, request: dict[str, Any], outcome: dict[str, Any], now: datetime) -> dict[str, Any]:
    """Self-contained offline package: the plan, its evidence, data provenance and the land basemap."""
    body: dict[str, Any] = {
        "format": "mitaungkot-package-v1",
        "created_at": now.isoformat(timespec="seconds"),
        "mission": {"id": mission_id, "name": name, "request": request},
        "outcome": outcome,
        "pack": pack.summary(now),
        "basemap": pack.geojson("basemap") if pack.has("basemap") else None,
        "offline_rules": {
            "navigation": "haversine distance and initial bearing to the next waypoint from the device GPS",
            "not_for_navigation": "coarse bathymetry; not a nautical chart; no autopilot",
            "expires_when": "the earliest layer limit in outcome.evidence.data is exceeded",
        },
    }
    body["sha256"] = canonical_sha256({k: v for k, v in body.items() if k != "sha256"})
    return body
