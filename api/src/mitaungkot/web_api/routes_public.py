"""Public, no-account endpoints: health, packs, reference data, advice, evidence, route."""

from __future__ import annotations

from datetime import timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query

from .. import __version__
from ..connectors import ondemand
from ..db import User
from ..engine import advisor
from ..engine.geo import haversine_km
from ..engine.pack import PackError
from ..engine.route import NoRouteError, RouteGrid, plan_route, usable_ports
from ..engine.sky import sky
from ..marine import cyclones
from . import ask
from .conditions import build_conditions
from .deps import ModelDep, PacksDep, SessionDep, current_user_optional, utcnow
from .metering import CallerDep
from .outlook import build_outlook
from .schemas import AdviceRequest, AskRequest, Position, RouteRequest, TripPlanRequest
from .service import advise
from .tripplan import Unreachable, build_trip

router = APIRouter(tags=["public"])


def _build_info() -> dict[str, Any] | None:
    import json

    from ..config import REPO_ROOT

    path = REPO_ROOT / "BUILD.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


@router.get("/health")
def health(session: SessionDep, packs: PacksDep) -> dict[str, Any]:
    from sqlalchemy import text

    session.execute(text("SELECT 1"))
    return {"ok": True, "name": "Mita Ungkot", "version": __version__, "time": utcnow().isoformat(timespec="seconds"), "packs": packs.names(), "build": _build_info()}


@router.get("/packs")
def list_packs(packs: PacksDep) -> list[dict[str, Any]]:
    now = utcnow()
    return [packs.get(name).summary(now) for name in packs.names()]


@router.get("/packs/{name}")
def pack_detail(name: str, packs: PacksDep) -> dict[str, Any]:
    return packs.get(name).summary(utcnow())


@router.get("/packs/{name}/basemap")
def pack_basemap(name: str, packs: PacksDep) -> dict[str, Any]:
    pack = packs.get(name)
    try:
        return pack.geojson("basemap")
    except PackError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get("/packs/{name}/reference")
def pack_reference(name: str, packs: PacksDep) -> dict[str, Any]:
    pack = packs.get(name)
    try:
        return {
            "vessels": pack.reference("vessel_profiles.json")["vessels"],
            "species": pack.reference("species_profiles.json")["species"],
            "gears": pack.reference("gear_catalog.json"),
            "ports": usable_ports(pack),
        }
    except PackError as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post("/regions/at")
def region_at(body: Position, packs: PacksDep) -> dict[str, Any]:
    """Data for this position: an installed region, or one built now (poll until ``status`` is ready).

    ``launch`` is the nearest open water, for coasts where no harbour is listed.
    """
    names = packs.names()
    inside = [n for n in names if packs.get(n).contains(body.lat, body.lon)]
    inside.sort(key=lambda n: n.startswith(ondemand.PREFIX))  # installed regions first
    found = next((n for n in inside if ondemand.serves(packs.get(n), body.lat, body.lon)), None)
    if found:
        result: dict[str, Any] = {"status": "ready", "pack": found}
    else:
        # nothing reaches far enough around this point: fetch data centred on it
        result = ondemand.ensure(body.lat, body.lon, packs.reload)
        if result["status"] == "unavailable" and inside:
            result = {"status": "ready", "pack": inside[0]}
    if result["status"] == "ready":
        pack = packs.get(result["pack"])
        ondemand.refresh_if_stale(pack.id, packs.reload)
        result["launch"] = ondemand.nearest_sea(pack, body.lat, body.lon)
    return result


@router.post("/advice")
def advice(
    body: AdviceRequest,
    session: SessionDep,
    packs: PacksDep,
    model: ModelDep,
    user: Annotated[User | None, Depends(current_user_optional)],
    who: CallerDep,
) -> dict[str, Any]:
    """Verified go/no-go advice: engine evidence, a model-worded answer, harness verification."""
    now = body.as_of or utcnow()
    source = "api" if who.kind == "api_key" else "web"
    if body.pack and body.pack in packs.names():
        ondemand.refresh_if_stale(body.pack, packs.reload)
    return advise(session, packs.get(body.pack), body, model, now, source=source, user=user, api_key_id=who.key_id)


@router.get("/conditions")
def conditions(
    packs: PacksDep, _who: CallerDep, lat: float = Query(ge=-90, le=90), lon: float = Query(ge=-180, le=180),
    pack: str | None = None, radius_km: float = Query(100.0, gt=0, le=300),
) -> dict[str, Any]:
    """Every forecast and observed sea figure at a landing site and the worst of each within the radius."""
    chosen = packs.get(pack)
    ondemand.refresh_if_stale(chosen.id, packs.reload)
    return build_conditions(chosen, lat, lon, radius_km, utcnow())


@router.post("/outlook")
def outlook(body: AdviceRequest, session: SessionDep, packs: PacksDep, _who: CallerDep) -> dict[str, Any]:
    """The week ahead from this position: weather, whether to go, where which fish, and the safe route."""
    from ..marine.service import active_warnings

    pack, now = packs.get(body.pack), body.as_of or utcnow()
    ondemand.refresh_if_stale(pack.id, packs.reload)
    warnings = active_warnings(session, pack.id, now, now + timedelta(days=8))  # everything in force during the week shown
    storm = cyclones.nearby(body.origin.lat, body.origin.lon, now)
    return {**build_outlook(pack, body, now, warnings=warnings, storm=storm), "warnings": warnings, "storm": storm}


@router.post("/trip-plan")
def trip_plan(body: TripPlanRequest, packs: PacksDep, _who: CallerDep) -> dict[str, Any]:
    """Route, arrival times, fuel and places to keep out of, for one or several chosen points."""
    pack = packs.get(body.trip.pack)
    points = [p.model_dump() for p in body.points]
    outside = next((i for i, p in enumerate(points) if not pack.contains(p["lat"], p["lon"])), None)
    if outside is not None or not pack.contains(body.trip.origin.lat, body.trip.origin.lon):
        raise HTTPException(422, {"code": "outside_region", "point": -1 if outside is None else outside})
    try:
        now = body.trip.as_of or utcnow()
        plan = build_trip(pack, body.trip, points, now, optimize=body.optimize)
    except Unreachable as exc:
        raise HTTPException(422, {"code": "no_route", "point": exc.index}) from exc
    storm = cyclones.nearby(body.trip.origin.lat, body.trip.origin.lon, now)
    if storm["status"] == "storm":  # a live cyclone outweighs calm waves on the route
        plan["sea"] = {**plan["sea"], "status": "unsafe", "reasons": ["tropical_storm", *plan["sea"].get("reasons", [])]}
    return {**plan, "storm": storm}


@router.post("/ask")
def ask_question(body: AskRequest, session: SessionDep, packs: PacksDep, model: ModelDep, _who: CallerDep) -> dict[str, Any]:
    """A question in plain words, answered from the computed outlook and checked against it."""
    from ..marine.service import active_warnings

    trip = body.trip
    pack, now = packs.get(trip.pack), trip.as_of or utcnow()
    storm = cyclones.nearby(trip.origin.lat, trip.origin.lon, now)
    week = build_outlook(pack, trip, now, warnings=active_warnings(session, pack.id, now, now + timedelta(days=8)), storm=storm)
    names = week["species_names"] if trip.lang == "id" else {s["id"]: s.get("name_en", s["id"]) for s in pack.reference("species_profiles.json")["species"]}
    return ask.answer(body.question, week, trip.lang, names, model)


@router.post("/evidence")
def evidence(body: AdviceRequest, session: SessionDep, packs: PacksDep, _who: CallerDep) -> dict[str, Any]:
    """Engine evidence only (no wording step): what the numbers say."""

    pack, now = packs.get(body.pack), body.as_of or utcnow()
    from ..marine.service import trip_warnings

    warned = bool(trip_warnings(session, pack.id, now, body.depart_time))
    storm = cyclones.nearby(body.origin.lat, body.origin.lon, now)
    return advisor.build_evidence(pack, body.engine_request(), now, lang=body.lang, official_warning=warned, storm=storm)


@router.post("/route")
def route(body: RouteRequest, packs: PacksDep, _who: CallerDep) -> dict[str, Any]:
    pack = packs.get(body.pack)
    if not (pack.contains(body.start.lat, body.start.lon) and pack.contains(body.goal.lat, body.goal.lon)):
        raise HTTPException(422, "both points must lie inside the pack region")
    grid = RouteGrid.from_pack(pack, body.draft_m)
    try:
        return plan_route(grid, (body.start.lat, body.start.lon), (body.goal.lat, body.goal.lon))
    except NoRouteError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/sky")
def sky_at(
    lat: Annotated[float, Query(ge=-90, le=90)],
    lon: Annotated[float, Query(ge=-180, le=180)],
    tz: str = "UTC",
) -> dict[str, Any]:
    try:
        return sky(lat, lon, utcnow(), tz)
    except Exception as exc:  # unknown tz
        raise HTTPException(422, f"invalid timezone: {tz}") from exc


@router.get("/distance")
def distance(
    lat1: Annotated[float, Query(ge=-90, le=90)],
    lon1: Annotated[float, Query(ge=-180, le=180)],
    lat2: Annotated[float, Query(ge=-90, le=90)],
    lon2: Annotated[float, Query(ge=-180, le=180)],
) -> dict[str, Any]:
    from ..engine.geo import NM_KM, bearing_deg

    km = float(haversine_km(lat1, lon1, lat2, lon2))
    return {"distance_km": round(km, 2), "distance_nm": round(km / NM_KM, 2), "bearing_deg": round(bearing_deg(lat1, lon1, lat2, lon2), 1), "straight_line": True}
