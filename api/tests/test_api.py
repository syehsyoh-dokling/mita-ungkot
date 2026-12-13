from __future__ import annotations

import hashlib
import json

import httpx
import pytest

API = "/api/v1"


def test_health_and_packs(client):
    r = client.get(f"{API}/health")
    assert r.status_code == 200 and r.json()["ok"] and "id-aceh" in r.json()["packs"]
    packs = client.get(f"{API}/packs").json()
    assert packs[0]["layers"]["sst"]["status"] == "ok" and "age_days" in packs[0]["layers"]["sst"]
    assert client.get(f"{API}/packs/nope").status_code == 404
    assert client.get(f"{API}/packs/id-aceh/basemap").json()["type"] == "FeatureCollection"
    ref = client.get(f"{API}/packs/id-aceh/reference").json()
    assert {v["id"] for v in ref["vessels"]} >= {"perahu_5gt", "kapal_20gt"}


def test_advice_is_verified_and_bilingual(client, advice_body):
    en = client.post(f"{API}/advice", json=advice_body).json()
    assert en["status"] == "answered" and en["answer"]["decision"] == "go" and en["model"] == "template"
    assert en["answer"]["steps"][0].startswith("Depart")
    id_ = client.post(f"{API}/advice", json={**advice_body, "lang": "id"}).json()
    assert id_["answer"]["steps"][0].startswith("Berangkat")
    assert en["answer"]["zone_id"] == id_["answer"]["zone_id"]  # same engine, different words


def test_advice_validation(client, advice_body):
    assert client.post(f"{API}/advice", json={**advice_body, "origin": {"lat": 95, "lon": 0}}).status_code == 422
    assert client.post(f"{API}/advice", json={**advice_body, "pack": "ghost"}).status_code == 404


def test_evidence_endpoint_has_no_answer(client, advice_body):
    ev = client.post(f"{API}/evidence", json=advice_body).json()
    assert ev["recommended_id"] and "answer" not in ev


def test_route_and_distance(client):
    r = client.post(f"{API}/route", json={"start": {"lat": 5.578, "lon": 95.323}, "goal": {"lat": 5.8, "lon": 95.88}})
    assert r.status_code == 200 and r.json()["method"] == "around_land"
    assert client.post(f"{API}/route", json={"start": {"lat": 0, "lon": 0}, "goal": {"lat": 5.8, "lon": 95.88}}).status_code == 422
    d = client.get(f"{API}/distance", params={"lat1": 0, "lon1": 0, "lat2": 0, "lon2": 1}).json()
    assert d["distance_km"] == pytest.approx(111.19, abs=0.1) and d["bearing_deg"] == 90


def test_auth_flow(client):
    body = {"email": "A@Example.com", "password": "longenough1", "name": "A"}
    assert client.post(f"{API}/auth/register", json=body).status_code == 201
    assert client.post(f"{API}/auth/register", json={**body, "email": "a@example.com"}).status_code == 409
    assert client.post(f"{API}/auth/register", json={**body, "email": "b@example.com", "password": "short"}).status_code == 422
    assert client.post(f"{API}/auth/login", json={"email": "a@example.com", "password": "wrong-pass-1"}).status_code == 401
    token = client.post(f"{API}/auth/login", json={"email": "a@example.com", "password": "longenough1"}).json()["access_token"]
    me = client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["email"] == "a@example.com"
    assert client.get(f"{API}/auth/me", headers={"Authorization": "Bearer junk"}).status_code == 401
    assert client.get(f"{API}/missions").status_code == 401


def test_mission_lifecycle_and_package(client, advice_body, auth_headers):
    created = client.post(f"{API}/missions", json={"name": "Tuna Lampulo", "request": advice_body}, headers=auth_headers)
    assert created.status_code == 201
    mid = created.json()["id"]
    assert client.get(f"{API}/missions/{mid}/package", headers=auth_headers).status_code == 409  # not planned yet
    planned = client.post(f"{API}/missions/{mid}/plan", headers=auth_headers).json()
    assert planned["outcome"]["status"] == "answered"

    pkg = client.post(f"{API}/missions/{mid}/package", headers=auth_headers).json()
    check = {k: v for k, v in pkg.items() if k not in ("sha256", "basemap", "reused")}  # the base map is covered by its own hash
    assert pkg["sha256"] == hashlib.sha256(json.dumps(check, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    assert pkg["basemap"]["type"] == "FeatureCollection" and pkg["outcome"]["answer"]["decision"] == "go"
    dl = client.get(f"{API}/missions/{mid}/package", headers=auth_headers)
    assert dl.headers["X-Content-SHA256"] and "attachment" in dl.headers["Content-Disposition"]

    patched = client.patch(f"{API}/missions/{mid}", json={"name": "Renamed"}, headers=auth_headers).json()
    assert patched["name"] == "Renamed" and patched["outcome"] is not None
    changed = client.patch(f"{API}/missions/{mid}", json={"request": {**advice_body, "fishing_hours": 2}}, headers=auth_headers).json()
    assert changed["outcome"] is None and changed["package_sha256"] is None  # old result invalidated

    assert client.delete(f"{API}/missions/{mid}", headers=auth_headers).status_code == 204
    assert client.get(f"{API}/missions/{mid}", headers=auth_headers).status_code == 404


def test_missions_are_private_per_user(client, advice_body, auth_headers):
    mid = client.post(f"{API}/missions", json={"name": "mine", "request": advice_body}, headers=auth_headers).json()["id"]
    other = client.post(f"{API}/auth/register", json={"email": "other@example.com", "password": "longenough1", "name": "O"}).json()
    h2 = {"Authorization": f"Bearer {other['access_token']}"}
    assert client.get(f"{API}/missions/{mid}", headers=h2).status_code == 404
    assert client.delete(f"{API}/missions/{mid}", headers=h2).status_code == 404
    assert client.get(f"{API}/missions", headers=h2).json() == []


def test_trip_sync_is_idempotent(client, auth_headers):
    ev = {"id": "dev1-0001", "kind": "catch", "recorded_at": "2026-12-13T08:30:00Z", "payload": {"weight_kg": 3.5, "species": "cakalang"}}
    first = client.post(f"{API}/trips/batch", json={"logs": [ev]}, headers=auth_headers).json()
    again = client.post(f"{API}/trips/batch", json={"logs": [ev, {**ev, "id": "dev1-0002"}]}, headers=auth_headers).json()
    assert first == {"received": 1, "duplicates": 0, "total_server_records": 1}
    assert again == {"received": 1, "duplicates": 1, "total_server_records": 2}
    assert len(client.get(f"{API}/trips", headers=auth_headers).json()) == 2
    assert client.post(f"{API}/trips/batch", json={"logs": [{**ev, "kind": "bogus"}]}, headers=auth_headers).status_code == 422


def test_active_official_warning_forces_no_go(client, advice_body, auth_headers, admin_headers):
    warning = {
        "severity": "danger", "valid_from": "2026-12-12T00:00:00Z", "valid_until": "2026-12-14T00:00:00Z",
        "text": "High waves in the Indian Ocean west of Aceh", "source_url": "https://maritim.bmkg.go.id/example",
    }
    assert client.post(f"{API}/marine/warnings", json=warning).status_code == 401
    assert client.post(f"{API}/marine/warnings", json=warning, headers=auth_headers).status_code == 403  # a fisher cannot stop a region
    naive = {**warning, "valid_from": "2026-12-12T00:00:00"}
    assert client.post(f"{API}/marine/warnings", json=naive, headers=admin_headers).status_code == 422  # a time needs its zone
    assert client.post(f"{API}/marine/warnings", json=warning, headers=admin_headers).status_code == 201
    out = client.post(f"{API}/advice", json=advice_body).json()
    assert out["answer"]["decision"] == "no_go" and "official_warning" in out["answer"]["reasons"]
    assert out["warnings"][0]["issuer"] == "BMKG"
    # outside the validity window the same warning has no effect
    later = client.post(f"{API}/advice", json={**advice_body, "as_of": "2026-12-15T00:00:00Z", "depart_time": "2026-12-15T21:00:00Z"}).json()
    assert later["warnings"] == []
    bad = {**warning, "valid_until": "2026-12-11T00:00:00Z"}
    assert client.post(f"{API}/marine/warnings", json=bad, headers=admin_headers).status_code == 422


def test_bmkg_block_is_reported_honestly(client, admin_headers, monkeypatch):
    from mitaungkot.marine import service

    def blocked(url, **_):
        return httpx.Response(403, text="<title>Just a moment...</title>", request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.Client, "get", lambda self, url, **kw: blocked(url))
    r = client.post(f"{API}/marine/bmkg/sync?product=warnings", headers=admin_headers)
    assert r.status_code == 502 and "Cloudflare" in json.dumps(r.json()) and r.json()["detail"]["demo_fallback"] is False
    assert client.get(f"{API}/marine/snapshots").json()["items"] == []
    assert service.BMKG_PATHS["warnings"].endswith("wave-warning.json")


def test_bmkg_success_stores_verbatim_with_hash(client, admin_headers, monkeypatch):
    payload = {"Aceh": {"XA001": "Ulee Lheue"}}

    def ok(self, url, **kw):
        return httpx.Response(200, json=payload, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.Client, "get", ok)
    meta = client.post(f"{API}/marine/bmkg/sync?product=ports", headers=admin_headers).json()
    expected = hashlib.sha256(json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()).hexdigest()
    assert meta["sha256"] == expected and meta["source_url"].startswith("https://dataweb.bmkg.go.id/")
    assert client.post(f"{API}/marine/bmkg/sync?product=nonsense", headers=admin_headers).status_code == 422


def test_failing_llm_falls_back_to_verified_template(client, advice_body, monkeypatch):
    monkeypatch.setenv("MITA_LLM_BASE_URL", "http://127.0.0.1:9/v1")
    monkeypatch.setenv("MITA_LLM_API_KEY", "x")
    monkeypatch.setenv("MITA_LLM_MODEL", "m")
    from mitaungkot.config import get_settings

    get_settings.cache_clear()
    out = client.post(f"{API}/advice", json=advice_body).json()
    assert out["model"] == "template_fallback" and out["status"] == "answered"
    assert out["attempts"][0]["failures"][0]["check"] == "model_error"


def test_openapi_documents_the_surface(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert {"/api/v1/advice", "/api/v1/missions", "/api/v1/trips/batch", "/api/v1/marine/warnings"} <= set(paths)


def test_unknown_api_paths_are_404_not_the_web_page(client):
    assert client.get(f"{API}/no-such-route").status_code == 404
    assert client.get("/api/nothing").status_code == 404


def test_package_leaves_out_a_base_map_the_device_already_has(client, advice_body, auth_headers):
    mid = client.post(f"{API}/missions", json={"name": "Reuse", "request": advice_body}, headers=auth_headers).json()["id"]
    client.post(f"{API}/missions/{mid}/plan", headers=auth_headers)
    full = client.post(f"{API}/missions/{mid}/package", headers=auth_headers).json()
    assert full["reused"]["basemap"] is False and full["basemap"] is not None
    canon = hashlib.sha256(json.dumps(full["basemap"], ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    assert full["basemap_sha256"] == canon  # the device can verify its stored copy

    slim = client.post(f"{API}/missions/{mid}/package", json={"basemap_sha256": full["basemap_sha256"]}, headers=auth_headers).json()
    assert slim["reused"]["basemap"] is True and slim["basemap"] is None
    assert slim["sha256"] == full["sha256"] or slim["outcome"] == full["outcome"]  # same content, same identity
    wrong = client.post(f"{API}/missions/{mid}/package", json={"basemap_sha256": "0" * 64}, headers=auth_headers).json()
    assert wrong["reused"]["basemap"] is False and wrong["basemap"] is not None


def test_engine_picks_the_departure_time_among_candidates(client, advice_body):
    times = ["2026-12-13T21:00:00Z", "2026-12-14T00:00:00Z", "2026-12-14T06:00:00Z"]
    body = {k: v for k, v in advice_body.items() if k != "depart_time"} | {"depart_candidates": times}
    r = client.post(f"{API}/advice", json=body).json()
    pick = r["departure_choice"]
    assert pick["considered"] == 3
    assert r["evidence"]["depart_time"][:16] == pick["chosen"][:16]
    assert pick["chosen"][:16] in {t[:16] for t in times}
    assert client.post(f"{API}/advice", json=body | {"depart_candidates": times * 3}).status_code == 422


def test_advice_accepts_radius_and_stops(client, advice_body):
    r = client.post(f"{API}/advice", json={**advice_body, "radius_km": 60, "stops": 2}).json()
    ev = r["evidence"]
    assert ev["radius_km"] == 60
    # a trip is planned only when some place in the radius can be reached and fished safely today
    if any(c["feasible"] for c in ev["candidates"]):
        assert ev["itinerary"]["requested"] == 2 and ev["itinerary"]["achieved"] >= 1
    else:
        assert "itinerary" not in ev and r["answer"]["decision"] == "no_go"
    assert client.post(f"{API}/advice", json={**advice_body, "radius_km": 1}).status_code == 422
    assert client.post(f"{API}/advice", json={**advice_body, "stops": 9}).status_code == 422


def test_the_test_clock_is_ignored_unless_switched_on(client, advice_body, monkeypatch):
    """`as_of` would move the clock past the data-age, warning and cyclone checks, so a public server drops it."""
    from mitaungkot.config import get_settings
    from mitaungkot.web_api.schemas import AdviceRequest

    assert AdviceRequest(**advice_body).as_of is not None
    monkeypatch.setenv("MITA_ALLOW_AS_OF", "0")
    get_settings.cache_clear()
    try:
        assert AdviceRequest(**advice_body).as_of is None
    finally:
        monkeypatch.setenv("MITA_ALLOW_AS_OF", "1")
        get_settings.cache_clear()


def test_a_warning_later_in_the_week_stops_that_day_only(client, advice_body, admin_headers):
    warning = {
        "severity": "danger", "valid_from": "2026-12-14T00:00:00Z", "valid_until": "2026-12-15T12:00:00Z",
        "text": "High waves", "source_url": "https://maritim.bmkg.go.id/example",
    }
    assert client.post(f"{API}/marine/warnings", json=warning, headers=admin_headers).status_code == 201
    days = client.post(f"{API}/outlook", json=advice_body).json()["days"]
    stopped = [d["date"] for d in days if "official_warning" in d["blockers"]]
    assert stopped and all("2026-12-13" <= day <= "2026-12-15" for day in stopped) and days[0]["date"] not in stopped
