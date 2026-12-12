"""Accounts, saved missions, offline packages and trip-log sync."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Response, status
from sqlalchemy import func, select

from ..db import Country, Mission, TripLog, User, log
from ..security import create_token, hash_password, verify_password
from .deps import ModelDep, PacksDep, SessionDep, UserDep, utcnow
from .schemas import (
    Credentials,
    MissionIn,
    MissionOut,
    MissionPatch,
    PackageHave,
    Registration,
    TokenOut,
    TripBatch,
    UserOut,
)
from .service import advise, build_package

auth = APIRouter(prefix="/auth", tags=["auth"])
missions = APIRouter(prefix="/missions", tags=["missions"])
trips = APIRouter(prefix="/trips", tags=["trips"])


def _token(user: User) -> TokenOut:
    return TokenOut(access_token=create_token(user.id), user=UserOut.model_validate(user))


@auth.post("/register", status_code=status.HTTP_201_CREATED)
def register(body: Registration, session: SessionDep) -> TokenOut:
    email = body.email.lower()
    if session.scalar(select(User).where(User.email == email)):
        raise HTTPException(status.HTTP_409_CONFLICT, "email already registered")
    country = body.country.upper()
    if session.get(Country, country) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"country {country} is not open for sign-up")
    user = User(email=email, name=body.name, password_hash=hash_password(body.password), role="enduser", country=country)  # sign-up is always end user
    session.add(user)
    session.flush()
    log(session, "register", email, user.id)
    return _token(user)


@auth.post("/login")
def login(body: Credentials, session: SessionDep) -> TokenOut:
    user = session.scalar(select(User).where(User.email == body.email.lower()))
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "email or password does not match")
    log(session, "login", user.email, user.id)
    return _token(user)


@auth.get("/me")
def me(user: UserDep) -> UserOut:
    return UserOut.model_validate(user)


def _mission(session: SessionDep, user: User, mission_id: str) -> Mission:
    mission = session.get(Mission, mission_id)
    if mission is None or mission.owner_id != user.id:  # same answer for "missing" and "not yours"
        raise HTTPException(status.HTTP_404_NOT_FOUND, "mission not found")
    return mission


def _out(m: Mission) -> MissionOut:
    return MissionOut(
        id=m.id, name=m.name, pack=m.pack, request=m.request, outcome=m.outcome,
        package_sha256=m.package_sha256, created_at=m.created_at, updated_at=m.updated_at,
    )


def _dump(req: Any) -> dict[str, Any]:
    return req.model_dump(mode="json", exclude_none=True)


@missions.get("")
def list_missions(session: SessionDep, user: UserDep) -> list[MissionOut]:
    rows = session.scalars(select(Mission).where(Mission.owner_id == user.id).order_by(Mission.updated_at.desc()))
    return [_out(m) for m in rows]


@missions.post("", status_code=status.HTTP_201_CREATED)
def create_mission(body: MissionIn, session: SessionDep, user: UserDep, packs: PacksDep) -> MissionOut:
    pack_name = body.request.pack or packs.settings.default_pack
    packs.get(pack_name)  # 404 when the pack does not exist
    mission = Mission(owner_id=user.id, name=body.name, pack=pack_name, request=_dump(body.request))
    session.add(mission)
    session.flush()
    log(session, "mission_create", mission.name, user.id)
    return _out(mission)


@missions.get("/{mission_id}")
def get_mission(mission_id: str, session: SessionDep, user: UserDep) -> MissionOut:
    return _out(_mission(session, user, mission_id))


@missions.patch("/{mission_id}")
def patch_mission(mission_id: str, body: MissionPatch, session: SessionDep, user: UserDep) -> MissionOut:
    mission = _mission(session, user, mission_id)
    if body.name is not None:
        mission.name = body.name
    if body.request is not None:
        mission.request = _dump(body.request)
        mission.pack = body.request.pack or mission.pack
        mission.outcome, mission.package_sha256 = None, None  # a changed plan invalidates old results
    log(session, "mission_update", mission.name, user.id)
    return _out(mission)


@missions.delete("/{mission_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_mission(mission_id: str, session: SessionDep, user: UserDep) -> Response:
    session.delete(_mission(session, user, mission_id))
    log(session, "mission_delete", mission_id, user.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@missions.post("/{mission_id}/plan")
def plan_mission(mission_id: str, session: SessionDep, user: UserDep, packs: PacksDep, model: ModelDep) -> MissionOut:
    """Re-run the verified advice for a saved mission and store the outcome."""
    from .schemas import AdviceRequest

    mission = _mission(session, user, mission_id)
    req = AdviceRequest.model_validate(mission.request)
    mission.outcome = advise(session, packs.get(mission.pack), req, model, req.as_of or utcnow(), source="mission", user=user)
    mission.package_sha256 = None
    log(session, "mission_plan", mission.name, user.id)
    return _out(mission)


def _package(mission: Mission, packs: PacksDep, have: dict[str, str] | None = None) -> dict[str, Any]:
    if mission.outcome is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "plan the mission before packaging it")
    return build_package(mission.id, mission.name, packs.get(mission.pack), mission.request, mission.outcome, datetime.now(UTC), have)


@missions.post("/{mission_id}/package")
def make_package(mission_id: str, session: SessionDep, user: UserDep, packs: PacksDep, have: PackageHave | None = None) -> dict[str, Any]:
    """Build the offline package. Send ``{"basemap_sha256": ...}`` of what the device already stores to skip re-sending the base map."""
    mission = _mission(session, user, mission_id)
    body = _package(mission, packs, have.model_dump() if have else None)
    mission.package_sha256 = body["sha256"]
    log(session, "package", mission.id, user.id)
    return body


@missions.get("/{mission_id}/package")
def download_package(mission_id: str, session: SessionDep, user: UserDep, packs: PacksDep, response: Response) -> dict[str, Any]:
    body = _package(_mission(session, user, mission_id), packs)
    response.headers["X-Content-SHA256"] = body["sha256"]
    response.headers["Content-Disposition"] = f'attachment; filename="mitaungkot_{mission_id}.json"'
    return body


@trips.post("/batch")
def sync_trips(body: TripBatch, session: SessionDep, user: UserDep) -> dict[str, int]:
    """Idempotent sync: an event id that already exists for this user is skipped, not duplicated."""
    ids = [e.id for e in body.logs]
    existing = set(session.scalars(select(TripLog.id).where(TripLog.id.in_(ids)))) if ids else set()
    received = 0
    for event in body.logs:
        if event.id in existing:
            continue
        existing.add(event.id)
        session.add(
            TripLog(id=event.id, owner_id=user.id, mission_id=event.mission_id, kind=event.kind,
                    payload=event.payload, recorded_at=event.recorded_at)
        )
        received += 1
    log(session, "trip_sync", f"{received} new of {len(ids)}", user.id)
    session.flush()
    total = session.scalar(select(func.count()).select_from(TripLog).where(TripLog.owner_id == user.id)) or 0
    return {"received": received, "duplicates": len(ids) - received, "total_server_records": total}


@trips.get("")
def list_trips(session: SessionDep, user: UserDep) -> list[dict[str, Any]]:
    rows = session.scalars(select(TripLog).where(TripLog.owner_id == user.id).order_by(TripLog.recorded_at.desc()).limit(500))
    return [
        {"id": t.id, "mission_id": t.mission_id, "kind": t.kind, "payload": t.payload,
         "recorded_at": t.recorded_at.isoformat(), "synced_at": t.synced_at.isoformat()}
        for t in rows
    ]
