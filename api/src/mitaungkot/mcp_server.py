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
    body = orchestrate(request, chosen, template_model, lang=lang, climate=baseline.provider(chosen.id))
    _archive(request, body)
    body["evidence"] = {k: v for k, v in body["evidence"].items() if k != "candidates"} | {
        "candidates": [{k: v for k, v in c.items() if k != "sky"} for c in body["evidence"]["candidates"]]
    }
    return body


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
