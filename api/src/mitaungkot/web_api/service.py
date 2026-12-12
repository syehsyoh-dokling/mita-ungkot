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
from ..engine.pack import Pack
from ..harness.models import Model
from ..integrations import from_settings
from ..marine.service import active_warnings
from ..orchestrator import orchestrate
from .schemas import AdviceRequest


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
    warnings = active_warnings(session, pack.id, now) if session is not None else []
    wellknown, sandbox = from_settings(get_settings())  # both None unless the operator switched them on
    body = orchestrate(req.engine_request(), pack, model, now=now, lang=req.lang, warnings=warnings, wellknown=wellknown, sandbox=sandbox, climate=baseline.provider(pack.id))
    normal = baseline.context(pack.id, req.origin.lat, req.origin.lon, (req.depart_time or now).date())
    if normal:  # what is usual here that week, from the stored long history; kept outside the verified evidence
        body["baseline"] = normal
    if session is not None:
        body["archive_id"] = archive.record(session, source=source, request=req.engine_request(), outcome=body, user=user, api_key_id=api_key_id) or None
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
