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


def test_mcp_applies_the_same_safety_inputs_as_the_rest_api(monkeypatch):
    """An official warning in force and a cyclone close by must stop a trip over MCP too."""
    from mitaungkot.marine import cyclones, service

    warning = {"issuer": "BMKG", "severity": "danger", "text": "test input", "valid_from": "2026-01-01T00:00:00Z",
               "valid_until": "2030-01-01T00:00:00Z"}
    monkeypatch.setattr(service, "active_warnings", lambda session, region, now=None: [warning])
    out = mcp_server.plan_trip(5.6036, 95.3139)
    assert out["answer"]["decision"] == "no_go" and "official_warning" in out["answer"]["reasons"]

    monkeypatch.setattr(service, "active_warnings", lambda session, region, now=None: [])

    class Settings:
        storm_feed_url, storm_radius_km = "http://feed.test", 400.0

    monkeypatch.setattr(cyclones, "get_settings", lambda: Settings())
    monkeypatch.setattr(cyclones, "current", lambda url, at: [{"name": "X", "lat": 5.9, "lon": 95.6}])
    risks = mcp_server.risk_points(5.6036, 95.3139)
    assert risks["storm"]["status"] == "storm"
