"""Operations: database backups and the long-history baseline.

* ``GET /baseline`` and ``GET /baseline/{pack}/{variable}``: what is normal here this week (public, metered).
* ``/admin/backups``: list, take one now, download one (root).
* ``/admin/baseline``: what is stored, start a download-and-build run, watch its progress (root).
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, status
from fastapi.responses import FileResponse

from .. import backup, baseline
from ..connectors.erddap import ConnectorError
from ..db import log
from .deps import RootDep, SessionDep
from .metering import CallerDep

router = APIRouter(prefix="/baseline", tags=["baseline"])
admin = APIRouter(prefix="/admin", tags=["admin"])


@router.get("")
def coverage(session: SessionDep, _who: CallerDep, pack: str | None = None) -> list[dict[str, Any]]:
    return baseline.coverage(session, pack)


@router.get("/{pack}/{variable}")
def lookup(
    pack: str, variable: str, lat: Annotated[float, Query(ge=-90, le=90)], lon: Annotated[float, Query(ge=-180, le=180)],
    _who: CallerDep, on: date | None = None, value: float | None = None,
) -> dict[str, Any]:
    """Normal range at a point for the week of ``on`` (default today); give ``value`` to get its z-score and band."""
    try:
        return baseline.lookup(pack, variable, lat, lon, on or datetime.now(UTC).date(), value)
    except KeyError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc).strip("'\"")) from exc


# ---------------------------------------------------------------- backups
@admin.get("/backups")
def backups(_: RootDep) -> list[dict[str, Any]]:
    try:
        return backup.list_backups()
    except backup.BackupError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc


@admin.post("/backups", status_code=status.HTTP_201_CREATED)
def backup_now(session: SessionDep, root: RootDep) -> dict[str, Any]:
    try:
        result = backup.create_backup()
    except backup.BackupError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    log(session, "backup_create", result["name"], root.id)
    return result


@admin.get("/backups/{name}")
def backup_download(name: str, session: SessionDep, root: RootDep) -> FileResponse:
    try:
        path = backup.backup_path(name)
    except backup.BackupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    log(session, "backup_download", name, root.id)
    return FileResponse(path, media_type="application/gzip", filename=name)


# ---------------------------------------------------------------- baseline build
@admin.get("/baseline")
def baseline_state(session: SessionDep, _: RootDep) -> dict[str, Any]:
    return {"stored": baseline.coverage(session), "run": dict(baseline.status), "available": {k: s.long_name for k, s in baseline.SPECS.items()}}


@admin.post("/baseline/{pack}/ingest", status_code=status.HTTP_202_ACCEPTED)
def baseline_ingest(
    pack: str, session: SessionDep, root: RootDep, variables: Annotated[list[str] | None, Query()] = None,
    years: Annotated[int, Query(ge=1, le=45)] = 20,
) -> dict[str, Any]:
    """Download the missing years and rebuild the statistics in the background; poll ``GET /admin/baseline``."""
    unknown = [v for v in (variables or []) if v not in baseline.SPECS]
    if unknown:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"unknown variable {unknown}; choose from {sorted(baseline.SPECS)}")
    try:
        started = baseline.run_in_background(pack, tuple(variables) if variables else None, years)
    except ConnectorError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    if not started:
        raise HTTPException(status.HTTP_409_CONFLICT, "a baseline run is already in progress")
    log(session, "baseline_ingest", f"{pack} years={years} vars={variables or 'all'}", root.id)
    return {"started": True, "pack": pack, "years": years}
