"""Discovery files and the agent tools for landing sites, fish points and risk points."""

from __future__ import annotations

from conftest import LAMPULO

from mitaungkot import mcp_server


def test_discovery_files_describe_the_mcp_server(client):
    card = client.get("/.well-known/mcp.json").json()
    assert card["endpoints"][0]["url"].endswith("/mcp") and card["endpoints"][0]["auth"] == "none"
    assert {"plan_trip", "fish_points", "risk_points", "landing_sites"} <= set(card["tools"])
    agent = client.get("/.well-known/agent-card.json").json()
    assert agent["url"].endswith("/mcp") and {s["id"] for s in agent["skills"]} == set(card["tools"])
    catalog = client.get("/.well-known/api-catalog")
    assert catalog.headers["content-type"].startswith("application/linkset+json")
    assert catalog.json()["linkset"][0]["service-desc"][0]["href"].endswith("/openapi.json")
    assert "fish_points" in client.get("/llms.txt").text
    assert client.get("/.well-known/nothing-here").status_code == 404


def test_ownership_file_shipped_with_the_web_app_is_served(client):
    from mitaungkot.config import get_settings

    proof = get_settings().web_dist / ".well-known" / "wellknown-verify.txt"
    if proof.is_file():  # only when the web app has been built
        assert client.get("/.well-known/wellknown-verify.txt").text == proof.read_text()


def test_landing_sites_are_nearest_first_with_a_source():
    out = mcp_server.landing_sites(LAMPULO["lat"], LAMPULO["lon"], radius_km=50, pack="id-aceh")
    assert out["total"] >= 1 and "KKP" in out["source"]
    km = [s["distance_km"] for s in out["sites"]]
    assert km == sorted(km) and km[-1] <= 50 and all(s.get("source") for s in out["sites"])


def test_fish_and_risk_points_come_from_the_engine():
    fish = mcp_server.fish_points(LAMPULO["lat"], LAMPULO["lon"], radius_km=100, pack="id-aceh")
    km = [p["distance_km"] for p in fish["points"]]
    assert km == sorted(km) and all(k <= 100 for k in km) and "not a guarantee" in fish["note"]
    assert all(p["species"] and 0 <= p["habitat_score"] <= 1 for p in fish["points"])
    risk = mcp_server.risk_points(LAMPULO["lat"], LAMPULO["lon"], radius_km=100, pack="id-aceh")
    assert risk["total"] >= len(risk["points"])
    assert all(p["risks"] and p["distance_km"] <= 100 for p in risk["points"])
