"""Official marine data: ingest with provenance, list snapshots, apply warnings."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query, status

from ..db import log
from ..marine.service import (
    SourceError,
    active_warnings,
    fetch_bmkg,
    list_snapshots,
    snapshot_meta,
    store_snapshot,
)
from .deps import AdminDep, PacksDep, SessionDep, utcnow
from .schemas import WarningIn

router = APIRouter(prefix="/marine", tags=["marine"])


@router.get("/snapshots")
def snapshots(session: SessionDep, source: str | None = None, limit: int = Query(30, ge=1, le=100)) -> dict[str, Any]:
    return {"items": [snapshot_meta(r) for r in list_snapshots(session, source, limit)], "data_kind": "INGESTED_VERBATIM"}


@router.post("/bmkg/sync")
def bmkg_sync(session: SessionDep, user: AdminDep, product: Literal["regions", "ports", "warnings"] = "warnings") -> dict[str, Any]:
    """Fetch one BMKG product. Reports the real failure (including bot blocking) instead of faking data."""
    try:
        payload, url = fetch_bmkg(product)
    except SourceError as exc:
        log(session, "bmkg_sync_failed", str(exc), user.id)
        session.commit()  # keep the audit row even though the request fails
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, {"source": "bmkg", "error": str(exc), "demo_fallback": False}) from exc
    row = store_snapshot(session, "bmkg", product, "all", payload, url)
    log(session, "bmkg_sync", f"{product} {row.sha256[:12]}", user.id)
    return snapshot_meta(row)


@router.get("/warnings")
def warnings(session: SessionDep, packs: PacksDep, pack: str | None = None) -> dict[str, Any]:
    pack_id = packs.get(pack).id
    return {"pack": pack_id, "active": active_warnings(session, pack_id, utcnow())}


@router.post("/warnings", status_code=status.HTTP_201_CREATED)
def add_warning(body: WarningIn, session: SessionDep, packs: PacksDep, user: AdminDep) -> dict[str, Any]:
    """Register an official warning for a pack's waters, with explicit validity. Administrators only: a warning
    stops every trip in the region.

    Used when the official page was read by a person (BMKG blocks automated clients): the issuer,
    source URL and validity window are stored with the text, and an active warning turns every
    candidate zone infeasible.
    """
    pack_id = packs.get(body.pack).id
    payload = body.model_dump(mode="json", exclude={"pack", "source_url"})
    row = store_snapshot(session, "manual-official", "warning", pack_id, payload, body.source_url)
    log(session, "warning_add", f"{body.issuer} {body.severity}", user.id)
    return snapshot_meta(row, with_payload=True)
