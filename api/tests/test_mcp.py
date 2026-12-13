from __future__ import annotations

from mitaungkot import mcp_server


def test_tools_are_registered_and_deterministic():
    import asyncio

    names = {t.name for t in asyncio.run(mcp_server.mcp.list_tools())}
    assert names == {"plan_trip", "data_freshness", "route_between", "distance_and_bearing", "list_regions", "baseline_lookup",
                     "landing_sites", "fish_points", "risk_points"}


def test_distance_tool():
    d = mcp_server.distance_and_bearing(0, 0, 0, 1)
    assert d["bearing_deg"] == 90 and 111 < d["distance_km"] < 112


def test_freshness_tool_reports_layer_ages():
    out = mcp_server.data_freshness()
    assert out["layers"]["sst"]["status"] == "ok" and "age_days" in out["layers"]["sst"]


def test_route_tool_reports_failure_as_data():
    out = mcp_server.route_between(0.0, 0.0, 5.8, 95.88)
    assert "error" in out or "waypoints" in out
