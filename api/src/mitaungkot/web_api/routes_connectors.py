"""Data connectors: which Asia-Pacific regions exist, build one, refresh a pack."""

from __future__ import annotations

import logging
import threading
from typing import Any

from fastapi import APIRouter, HTTPException, status

from ..config import get_settings
from ..connectors import service
from ..connectors.erddap import ConnectorError
from ..connectors.regions import REGIONS
from ..db import log
from .deps import AdminDep, PacksDep, SessionDep, UserDep, _registry

router = APIRouter(prefix="/connectors", tags=["connectors"])
logger = logging.getLogger("mitaungkot.connectors")
_job: dict[str, Any] = {"state": "idle"}


def reload_pack(name: str) -> None:
    """Swap in the refreshed files and rebuild the derived fields off the request path."""
    settings = get_settings()
    registry = _registry(str(settings.packs_dir), settings.default_pack)
    registry.reload(name)

    def warm() -> None:
        try:
            from ..engine.habitat import habitat_fields
            from ..engine.route import RouteGrid

            pack = registry.get(name)
            habitat_fields(pack)
            RouteGrid.from_pack(pack, 1.0)
        except Exception:
            logger.exception("warm-up after reload failed")

    threading.Thread(target=warm, name="warm-reload", daemon=True).start()


def _run(kind: str, target: str) -> None:
    _job.update(state="running", kind=kind, target=target, error=None, result=None)
    try:
        result = service.refresh(target) if kind == "refresh" else service.build(target)
        reload_pack(target)
        _job.update(state="done", result=result)
    except Exception as exc:  # noqa: BLE001 - surface the real reason through the status endpoint
        logger.exception("connector job failed")
        _job.update(state="failed", error=str(exc)[:400])


def _start(kind: str, target: str) -> dict[str, Any]:
    if _job.get("state") == "running":
        raise HTTPException(status.HTTP_409_CONFLICT, f"a connector job is already running: {_job.get('kind')} {_job.get('target')}")
    threading.Thread(target=_run, args=(kind, target), name=f"connector-{kind}", daemon=True).start()
    return {"started": kind, "target": target}


@router.get("/regions")
def regions() -> dict[str, Any]:
    return {"items": service.regions_status(), "job": _job}


@router.get("/job")
def job() -> dict[str, Any]:
    return _job


@router.post("/refresh", status_code=status.HTTP_202_ACCEPTED)
def refresh(session: SessionDep, packs: PacksDep, user: UserDep, pack: str | None = None) -> dict[str, Any]:
    name = packs.get(pack).id
    log(session, "connector_refresh", name, user.id)
    return _start("refresh", name)


@router.post("/regions/{region_id}/build", status_code=status.HTTP_202_ACCEPTED)
def build(region_id: str, session: SessionDep, user: AdminDep) -> dict[str, Any]:
    if region_id not in REGIONS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"unknown region {region_id!r}; choose one of {sorted(REGIONS)}")
    if (get_settings().packs_dir / region_id / "manifest.json").is_file():
        raise HTTPException(status.HTTP_409_CONFLICT, f"pack {region_id!r} already exists; refresh it instead")
    log(session, "connector_build", region_id, user.id)
    try:
        return _start("build", region_id)
    except ConnectorError as exc:  # pragma: no cover - defensive
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc
