"""Model Context Protocol server exposing the verified engine as tools for any MCP client.

Run over stdio:   ``uv run mita-mcp``
The tools are read-only and deterministic; ``plan_trip`` returns evidence plus a harness-verified
answer, so an agent that calls it cannot invent a zone, distance or fuel figure.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal

from mcp.server.mcpserver import MCPServer

from . import baseline
from .config import get_settings
from .engine.geo import NM_KM, bearing_deg, haversine_km
from .engine.pack import Pack
from .engine.route import NoRouteError, RouteGrid, plan_route
from .harness import template_model
from .orchestrator import orchestrate

mcp = MCPServer("Mita Ungkot")


def _pack(name: str | None = None) -> Pack:
    """Shared with the web API, so a refreshed pack is visible to MCP clients immediately."""
    from .web_api.deps import _registry

    settings = get_settings()
    return _registry(str(settings.packs_dir), settings.default_pack).get(name)


def _threats(pack: Pack, lat: float, lon: float, now: datetime) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """The same safety inputs the REST API uses: official warnings in force for these waters and a nearby cyclone."""
    from .db import session_scope
    from .marine import cyclones
    from .marine.service import active_warnings

    session = session_scope()
    try:
        warnings = active_warnings(session, pack.id, now)
    finally:
        session.close()
    return warnings, cyclones.nearby(lat, lon, now)


def _archive(request: dict[str, Any], body: dict[str, Any]) -> None:
    from . import archive
    from .db import session_scope

    session = session_scope()
    try:
        if archive.record(session, source="mcp", request=request, outcome=body):
            session.commit()
    finally:
        session.close()


@mcp.tool()
def baseline_lookup(
    variable: Literal["sst", "chlorophyll", "sea_level", "wind", "wave_height", "rain"],
    lat: float,
    lon: float,
    date: str,
    value: float | None = None,
    pack: str | None = None,
) -> dict[str, Any]:
    """What is normal at a point for the week of a date (ISO, YYYY-MM-DD), from the stored long history (mean, 10/50/90th
    percentile, years covered, source and licence). Give an observed value to also get its z-score and whether it is
    below, within or above the usual range. Chlorophyll statistics are on log10 values (see `log10`)."""
    from datetime import date as _date


    try:
        return baseline.lookup(_pack(pack).id, variable, lat, lon, _date.fromisoformat(date), value)
    except (KeyError, ValueError) as exc:
        return {"status": "unavailable", "reason": str(exc)}


@mcp.tool()
def plan_trip(
    lat: float,
    lon: float,
    vessel: str = "perahu_5gt",
    depart_time: str | None = None,
    species: list[str] | None = None,
    fishing_hours: float = 4.0,
    radius_km: float = 100.0,
    stops: int = 1,
    lang: Literal["id", "en"] = "en",
    pack: str | None = None,
) -> dict[str, Any]:
    """Plan a fishing trip from a position. Considers zones within radius_km (default 100) and can visit up to
    5 zones (stops) in one trip. Returns status (answered/refused), a verified answer or refusal with reasons,
    and the engine evidence (zones with per-species suitability, route, itinerary, fuel, sea state, data age)."""
    request: dict[str, Any] = {
        "origin": {"lat": lat, "lon": lon}, "vessel": vessel, "fishing_hours": fishing_hours,
        "radius_km": min(max(radius_km, 5.0), 500.0), "stops": min(max(stops, 1), 5),
    }
    if depart_time:
        request["depart_time"] = depart_time
    if species:
        request["species"] = species
    chosen = _pack(pack)
    now = datetime.now(UTC)
    warnings, storm = _threats(chosen, lat, lon, now)
    body = orchestrate(request, chosen, template_model, now=now, lang=lang, warnings=warnings, climate=baseline.provider(chosen.id), storm=storm)
    _archive(request, body)
    body["evidence"] = {k: v for k, v in body["evidence"].items() if k != "candidates"} | {
        "candidates": [{k: v for k, v in c.items() if k != "sky"} for c in body["evidence"]["candidates"]]
    }
    return body


def _evidence(lat: float, lon: float, radius_km: float, vessel: str, depart_time: str | None, pack: str | None) -> tuple[Pack, dict[str, Any]]:
    from .engine.advisor import build_evidence

    chosen = _pack(pack)
    request: dict[str, Any] = {"origin": {"lat": lat, "lon": lon}, "vessel": vessel, "radius_km": min(max(radius_km, 5.0), 500.0)}
    if depart_time:
        request["depart_time"] = depart_time
    now = datetime.now(UTC)
    warnings, storm = _threats(chosen, lat, lon, now)
    return chosen, build_evidence(chosen, request, now, lang="en", official_warning=bool(warnings), climate=baseline.provider(chosen.id), storm=storm)


@mcp.tool()
def landing_sites(lat: float, lon: float, radius_km: float = 100.0, limit: int = 20, pack: str | None = None) -> dict[str, Any]:
    """Fish landing sites and fishing ports near a position, nearest first. Indonesia: the official list of the Ministry
    of Marine Affairs and Fisheries (KKP, pipp.kkp.go.id); elsewhere OpenStreetMap. Each site carries its source."""
    chosen = _pack(pack)
    sites = []
    from .engine.route import usable_ports

    for p in usable_ports(chosen):
        km = float(haversine_km(lat, lon, p["lat"], p["lon"]))
        if km <= radius_km:
            sites.append({**p, "distance_km": round(km, 1)})
    sites.sort(key=lambda s: s["distance_km"])
    return {"pack": chosen.id, "source": chosen.region.get("ports_source"), "total": len(sites), "sites": sites[: max(1, min(limit, 200))]}


@mcp.tool()
def fish_points(
    lat: float, lon: float, radius_km: float = 100.0, vessel: str = "perahu_5gt", depart_time: str | None = None,
    limit: int = 10, pack: str | None = None,
) -> dict[str, Any]:
    """Predicted fish aggregation points within radius_km, nearest first: species, habitat match (sea temperature,
    chlorophyll-a, depth, temperature and chlorophyll fronts), seasonal catch rate where known, and whether the boat
    can reach and fish it safely. A scientific prediction, not a promise of a catch; each point is the centre of an
    area about 4 km in radius."""
    chosen, ev = _evidence(lat, lon, radius_km, vessel, depart_time, pack)
    points = []
    for c in ev["candidates"]:
        if any(float(haversine_km(c["lat"], c["lon"], p["lat"], p["lon"])) < 3 for p in points):
            continue
        points.append({
            "lat": c["lat"], "lon": c["lon"], "species": c["species"], "habitat_score": c["habitat_score"],
            "season_rate": c.get("season_rate"), "feasible_today": c["feasible"], "blockers": c["blockers"],
            "distance_km": round(float(haversine_km(lat, lon, c["lat"], c["lon"])), 1), "drivers": c["drivers"],
        })
    points.sort(key=lambda p: p["distance_km"])
    return {
        "pack": chosen.id, "radius_km": ev["radius_km"], "total": len(points), "points": points[: max(1, min(limit, 50))],
        "season_source": (ev.get("season") or {}).get("source"),
        "note": "Prediction from satellite sea temperature (MUR), chlorophyll-a (MODIS) and depth (ETOPO); not a guarantee of fish.",
    }


@mcp.tool()
def risk_points(
    lat: float, lon: float, radius_km: float = 100.0, vessel: str = "perahu_5gt", depart_time: str | None = None,
    limit: int = 10, pack: str | None = None,
) -> dict[str, Any]:
    """Places within radius_km where waves, wind or strong current (0.5 m/s or more) are a risk for the given boat during
    a 12-hour trip window, nearest first, plus any tropical cyclone warning in force. From the pack's marine forecast."""
    chosen, ev = _evidence(lat, lon, radius_km, vessel, depart_time, pack)
    found = ev.get("hazard_points") or []
    return {
        "pack": chosen.id, "radius_km": ev["radius_km"], "depart_time": ev.get("depart_time"), "total": len(found),
        "points": found[: max(1, min(limit, 50))], "storm": ev.get("storm"),
        "blockers": [b["code"] for b in ev.get("blockers", [])],
    }


@mcp.tool()
def data_freshness(pack: str | None = None) -> dict[str, Any]:
    """Age of every layer in the data pack. Advice is refused when a required layer is too old."""
    return _pack(pack).summary(datetime.now(UTC))


@mcp.tool()
def route_between(start_lat: float, start_lon: float, goal_lat: float, goal_lon: float, draft_m: float = 1.5, pack: str | None = None) -> dict[str, Any]:
    """Sea route between two points that avoids land and water shallower than the draft."""
    try:
        return plan_route(RouteGrid.from_pack(_pack(pack), draft_m), (start_lat, start_lon), (goal_lat, goal_lon))
    except NoRouteError as exc:
        return {"error": str(exc)}


@mcp.tool()
def distance_and_bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> dict[str, Any]:
    """Great-circle distance and initial bearing. A straight line, not a safe sailing route."""
    km = float(haversine_km(lat1, lon1, lat2, lon2))
    return {"distance_km": round(km, 2), "distance_nm": round(km / NM_KM, 2), "bearing_deg": round(bearing_deg(lat1, lon1, lat2, lon2), 1)}


@mcp.resource("mitaungkot://vessels")
def vessels() -> list[dict[str, Any]]:
    """Default vessel profiles (assumed figures: ask the fisher for the real ones)."""
    return _pack().reference("vessel_profiles.json")["vessels"]


@mcp.resource("mitaungkot://species")
def species() -> list[dict[str, Any]]:
    """Species habitat envelopes with their calibration status."""
    return _pack().reference("species_profiles.json")["species"]


@mcp.tool()
def list_regions() -> dict[str, Any]:
    """Installed data packs and the Asia-Pacific regions the connector can build."""
    from .connectors.service import regions_status

    return {"regions": regions_status()}


def http_app() -> Any:
    """Streamable-HTTP app for remote MCP clients (mounted by the web API at /mcp)."""
    from mcp.server.transport_security import TransportSecuritySettings

    return mcp.streamable_http_app(
        streamable_http_path="/mcp",
        stateless_http=True,
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )


def main() -> None:
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
