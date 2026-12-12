"""Public API keys, rate limits, and the advice archive with context notes."""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from mitaungkot.db import User, session_scope
from mitaungkot.web_api import metering
from mitaungkot.security import hash_password

API = "/api/v1"
PASSWORD = "correct-horse-1"


def _root(client: TestClient) -> dict[str, str]:
    s = session_scope()
    s.add(User(email="root@t.example", name="Root", password_hash=hash_password(PASSWORD), role="root"))
    s.commit()
    s.close()
    r = client.post(f"{API}/auth/login", json={"email": "root@t.example", "password": PASSWORD})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_advice_is_archived_and_owner_can_read_and_annotate(client: TestClient, auth_headers, advice_body):
    r = client.post(f"{API}/advice", json=advice_body, headers=auth_headers)
    assert r.status_code == 200
    aid = r.json()["archive_id"]
    assert aid

    hist = client.get(f"{API}/history", headers=auth_headers).json()
    assert hist["total"] == 1 and hist["items"][0]["id"] == aid
    assert hist["items"][0]["request"]["origin"]["lat"] == 5.578

    full = client.get(f"{API}/history/{aid}", headers=auth_headers).json()
    assert full["outcome"]["status"] == r.json()["status"]

    note = client.post(f"{API}/history/{aid}/context", headers=auth_headers, json={"text": "Rough sea near the reef", "tags": ["Reef"]})
    assert note.status_code == 201 and note.json()["tags"] == ["reef"]
    assert client.get(f"{API}/history", headers=auth_headers).json()["items"][0]["notes"][0]["text"].startswith("Rough")


def test_history_is_private(client: TestClient, auth_headers, advice_body):
    aid = client.post(f"{API}/advice", json=advice_body, headers=auth_headers).json()["archive_id"]
    other = client.post(f"{API}/auth/register", json={"email": "b@example.com", "password": PASSWORD, "name": "B"}).json()
    h2 = {"Authorization": f"Bearer {other['access_token']}"}
    assert client.get(f"{API}/history/{aid}", headers=h2).status_code == 404
    assert client.get(f"{API}/history", headers=h2).json()["total"] == 0
    assert client.get(f"{API}/history").status_code == 401


def test_root_sees_stats_and_exports_jsonl(client: TestClient, advice_body):
    client.post(f"{API}/advice", json=advice_body)
    root = _root(client)
    stats = client.get(f"{API}/admin/archive/stats", headers=root).json()
    assert stats["total"] == 1 and stats["by_source"] == {"web": 1}
    export = client.get(f"{API}/admin/archive/export.jsonl?full=true", headers=root)
    assert export.status_code == 200
    line = json.loads(export.text.strip().splitlines()[0])
    assert "outcome" in line and line["evidence_sha256"]


def test_api_key_lifecycle_and_rate_limit(client: TestClient, advice_body):
    root = _root(client)
    made = client.post(f"{API}/admin/api-keys", headers=root, json={"name": "Mobile app", "rate_per_min": 2}).json()
    key = made["key"]
    assert key.startswith("mk_") and "key" not in client.get(f"{API}/admin/api-keys", headers=root).json()[0]

    h = {"X-API-Key": key}
    assert client.post(f"{API}/advice", json=advice_body, headers=h).status_code == 200
    assert client.post(f"{API}/advice", json=advice_body, headers=h).status_code == 200
    limited = client.post(f"{API}/advice", json=advice_body, headers=h)
    assert limited.status_code == 429 and "Retry-After" in limited.headers

    items = client.get(f"{API}/admin/archive", headers=root).json()["items"]
    assert items and items[0]["source"] == "api"

    client.delete(f"{API}/admin/api-keys/{made['id']}", headers=root)
    metering._hits.clear()
    assert client.post(f"{API}/advice", json=advice_body, headers=h).status_code == 401
    assert client.post(f"{API}/advice", json=advice_body, headers={"X-API-Key": "mk_bogus"}).status_code == 401


def test_api_keys_are_root_only(client: TestClient, auth_headers):
    assert client.get(f"{API}/admin/api-keys", headers=auth_headers).status_code == 403
