"""Application services shared by REST routes, the MCP server and tests."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from .. import archive, baseline
from ..config import get_settings
from ..db import User
from ..engine.advisor import build_evidence
from ..engine.pack import Pack
from ..harness.models import Model
from ..integrations import from_settings
from ..marine import cyclones
from ..marine.service import trip_warnings
from ..orchestrator import orchestrate
from .schemas import AdviceRequest


def choose_departure(pack: Pack, req: AdviceRequest, now: datetime, official_warning: bool) -> tuple[AdviceRequest, dict[str, Any]]:
    """Pick the departure time among the candidates from the forecast: rules on engine evidence, no language model.

    Prefers a time with a recommended zone, then more feasible zones, then lower waves and wind; ties go to the earliest.
    """
    scored: list[tuple[tuple[float, ...], datetime]] = []
    for when in sorted(req.depart_candidates or []):
        request = {**req.engine_request(), "depart_time": when.isoformat(), "stops": 1}
        ev = build_evidence(pack, request, now, lang=req.lang, official_warning=official_warning, climate=baseline.provider(pack.id))
        best = next((c for c in ev["candidates"] if c["id"] == ev.get("recommended_id")), None)
        sea = (best or {}).get("safety") or {}
        score = (
            float(best is not None),
            float(sum(bool(c["feasible"]) for c in ev["candidates"])),
            -float(sea.get("max_wave_m") or 0.0),
            -float(sea.get("max_wind_ms") or 0.0),
        )
        scored.append((score, when))
    top = max(scored, key=lambda item: item[0])  # max keeps the first, i.e. earliest, of equals
    chosen = req.model_copy(update={"depart_time": top[1], "depart_candidates": None})
    return chosen, {"chosen": top[1].isoformat(), "considered": len(scored), "safe_zone": bool(top[0][0])}


def advise(
    session: Session | None,
    pack: Pack,
    req: AdviceRequest,
    model: Model,
    now: datetime,
    *,
    source: str = "web",
    user: User | None = None,
    api_key_id: str | None = None,
) -> dict[str, Any]:
    """Run the verified loop. If a configured LLM cannot pass verification, fall back to the template.

    The fallback is itself verified, and the response says which model produced the answer.
    """
    warnings = trip_warnings(session, pack.id, now, req.depart_time) if session is not None else []
    wellknown, sandbox = from_settings(get_settings())  # both None unless the operator switched them on
    choice = None
    if req.depart_candidates:
        req, choice = choose_departure(pack, req, now, bool(warnings))
    body = orchestrate(req.engine_request(), pack, model, now=now, lang=req.lang, warnings=warnings, wellknown=wellknown, sandbox=sandbox, climate=baseline.provider(pack.id), storm=cyclones.nearby(req.origin.lat, req.origin.lon, now))
    normal = baseline.context(pack.id, req.origin.lat, req.origin.lon, (req.depart_time or now).date())
    if normal:  # what is usual here that week, from the stored long history; kept outside the verified evidence
        body["baseline"] = normal
    if choice:
        body["departure_choice"] = choice
    if session is not None:
        body["archive_id"] = archive.record(session, source=source, request=req.engine_request(), outcome=body, user=user, api_key_id=api_key_id) or None
    return body


def canonical_sha256(payload: Any) -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()


def build_package(
    mission_id: str, name: str, pack: Pack, request: dict[str, Any], outcome: dict[str, Any], now: datetime, have: dict[str, str] | None = None
) -> dict[str, Any]:
    """Self-contained offline package: the plan, its evidence, data provenance and the land basemap.

    ``have`` is what the device already stores (``{"basemap_sha256": ...}``). The base map is large and changes only when the
    pack is rebuilt, so when the device already has this exact one it is left out and ``reused.basemap`` says so; the device
    puts its stored copy back. ``sha256`` always covers the base map by its hash, so it is the same either way.
    """
    basemap = pack.geojson("basemap") if pack.has("basemap") else None
    basemap_sha = canonical_sha256(basemap) if basemap is not None else None
    reuse = basemap is not None and bool(have) and have.get("basemap_sha256") == basemap_sha
    body: dict[str, Any] = {
        "format": "mitaungkot-package-v1",
        "created_at": now.isoformat(timespec="seconds"),
        "mission": {"id": mission_id, "name": name, "request": request},
        "outcome": outcome,
        "pack": pack.summary(now),
        "basemap_sha256": basemap_sha,
        "basemap": None if reuse else basemap,
        "reused": {"basemap": reuse},
        "offline_rules": {
            "navigation": "haversine distance and initial bearing to the next waypoint from the device GPS",
            "not_for_navigation": "coarse bathymetry; not a nautical chart; no autopilot",
            "expires_when": "the earliest layer limit in outcome.evidence.data is exceeded",
        },
    }
    body["sha256"] = canonical_sha256({k: v for k, v in body.items() if k not in ("sha256", "basemap", "reused")})
    return body
