"""Account hierarchy: root, superadmin (one country), end user."""

from __future__ import annotations

import httpx
import pytest
from fastapi.testclient import TestClient

from mitaungkot import llm_settings
from mitaungkot.db import User, session_scope
from mitaungkot.security import hash_password

API = "/api/v1"
PASSWORD = "correct-horse-1"


def _make(email: str, role: str, country: str | None) -> None:
    session = session_scope()
    session.add(User(email=email, name=role, password_hash=hash_password(PASSWORD), role=role, country=country))
    session.commit()
    session.close()


def _login(client: TestClient, email: str) -> dict[str, str]:
    r = client.post(f"{API}/auth/login", json={"email": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def roles(client: TestClient) -> dict[str, dict[str, str]]:
    _make("root@t.example", "root", None)
    _make("admin.id@t.example", "superadmin", "ID")
    _make("admin.vn@t.example", "superadmin", "VN")
    r = client.post(f"{API}/auth/register", json={"email": "fisher@t.example", "password": PASSWORD, "name": "Pak Ali"})
    assert r.status_code == 201
    assert r.json()["user"]["role"] == "enduser" and r.json()["user"]["country"] == "ID"
    return {n: _login(client, f"{n}@t.example") for n in ("root", "admin.id", "admin.vn", "fisher")}


def test_signup_cannot_choose_a_role(client: TestClient):
    r = client.post(f"{API}/auth/register", json={"email": "x@t.example", "password": PASSWORD, "name": "X", "role": "root"})
    assert r.status_code == 201 and r.json()["user"]["role"] == "enduser"


def test_end_user_has_no_admin_access(client: TestClient, roles):
    for path in ("/admin/llm", "/admin/providers", "/admin/countries", "/admin/overview", "/admin/users"):
        assert client.get(API + path, headers=roles["fisher"]).status_code == 403, path
    assert client.get(API + "/admin/llm").status_code == 401


def test_superadmin_cannot_touch_the_model_provider(client: TestClient, roles):
    assert client.get(f"{API}/admin/llm", headers=roles["admin.id"]).status_code == 403
    assert client.put(f"{API}/admin/llm", headers=roles["admin.id"], json={"provider": "openai", "base_url": "https://x.example/v1", "model": "m", "api_key": "k"}).status_code == 403


def test_root_saves_a_provider_and_the_key_is_never_returned(client: TestClient, roles):
    catalogue = client.get(f"{API}/admin/providers", headers=roles["root"]).json()
    assert {"openai", "anthropic", "google", "custom"} <= {p["id"] for p in catalogue}
    assert client.get(f"{API}/admin/llm", headers=roles["root"]).json() == {"configured": False, "source": "none"}
    body = {"provider": "openai", "base_url": "https://api.openai.com/v1", "model": "gpt-4o-mini", "api_key": "sk-test-1234567890abcd"}
    saved = client.put(f"{API}/admin/llm", headers=roles["root"], json=body)
    assert saved.status_code == 200
    view = saved.json()
    assert view["api_key_hint"] == "…abcd" and "sk-test" not in str(view)
    assert client.get(f"{API}/admin/llm", headers=roles["root"]).json()["test_ok"] is None
    # saving again without a key keeps the stored one
    again = client.put(f"{API}/admin/llm", headers=roles["root"], json={**body, "api_key": "", "model": "gpt-4o"})
    assert again.json()["model"] == "gpt-4o" and again.json()["has_key"] is True


def test_provider_that_needs_a_key_is_refused_without_one(client: TestClient, roles):
    r = client.put(f"{API}/admin/llm", headers=roles["root"], json={"provider": "openai", "base_url": "https://api.openai.com/v1", "model": "m"})
    assert r.status_code == 422


def test_connection_test_reports_success_and_failure():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.headers.get("authorization") != "Bearer good":
            return httpx.Response(401, json={"error": {"message": "bad key"}})
        if request.url.path.endswith("/models"):
            return httpx.Response(200, json={"data": [{"id": "m-1"}, {"id": "models/m-2"}]})
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    ok = llm_settings.test_connection("openai", "https://p.example/v1", "good", "m-1", client)
    assert ok["ok"] and ok["models"] == ["m-1", "m-2"]
    bad = llm_settings.test_connection("openai", "https://p.example/v1", "wrong", "m-1", client)
    assert not bad["ok"] and "rejected" in bad["message"]
    assert not llm_settings.test_connection("openai", "ftp://p.example", "good", "m", client)["ok"]


def test_superadmin_sets_languages_for_their_own_country_only(client: TestClient, roles):
    ui = client.get(f"{API}/ui-config?country=ID").json()
    assert ui["languages"] == ["id", "en"] and ui["default_lang"] == "id"
    ok = client.patch(f"{API}/admin/countries/ID", headers=roles["admin.id"], json={"languages": ["id", "en"], "default_lang": "en"})
    assert ok.status_code == 200 and client.get(f"{API}/ui-config?country=ID").json()["default_lang"] == "en"
    bad = client.patch(f"{API}/admin/countries/ID", headers=roles["admin.id"], json={"languages": ["en"], "default_lang": "id"})
    assert bad.status_code == 422  # default must be enabled
    assert client.patch(f"{API}/admin/countries/ID", headers=roles["admin.id"], json={"languages": ["xx"], "default_lang": "xx"}).status_code == 422
    assert client.patch(f"{API}/admin/countries/ID", headers=roles["admin.id"], json={"name": "Elsewhere"}).status_code == 403
    root = client.patch(f"{API}/admin/countries/ID", headers=roles["root"], json={"default_lang": "id"})
    assert root.status_code == 200


def test_superadmin_sees_only_their_country(client: TestClient, roles):
    assert client.patch(f"{API}/admin/countries/VN", headers=roles["admin.id"], json={"default_lang": "en"}).status_code in (403, 404)
    countries = client.get(f"{API}/admin/countries", headers=roles["admin.id"]).json()
    assert [c["code"] for c in countries] == ["ID"]
    users = client.get(f"{API}/admin/users", headers=roles["admin.id"]).json()
    assert [u["email"] for u in users] == ["fisher@t.example"]  # end users of ID only
    overview = client.get(f"{API}/admin/overview", headers=roles["admin.id"]).json()
    assert overview["scope"] == "ID" and overview["users"]["enduser"] == 1 and overview["users"]["root"] == 0


def test_root_creates_a_country_with_its_superadmin(client: TestClient, roles):
    body = {"code": "vn", "name": "Vietnam", "languages": ["en"], "default_lang": "en",
            "superadmin": {"name": "Admin VN", "email": "new.vn@t.example", "password": PASSWORD}}
    r = client.post(f"{API}/admin/countries", headers=roles["root"], json=body)
    assert r.status_code == 201 and r.json()["code"] == "VN" and r.json()["superadmins"] == 2
    assert client.post(f"{API}/admin/countries", headers=roles["root"], json=body).status_code == 409
    assert client.post(f"{API}/auth/register", json={"email": "z@t.example", "password": PASSWORD, "name": "Z", "country": "VN"}).status_code == 201
    assert _login(client, "new.vn@t.example")
    everything = client.get(f"{API}/admin/overview", headers=roles["root"]).json()
    assert everything["scope"] == "all" and everything["users"]["root"] == 1
    assert client.get(f"{API}/admin/countries", headers=roles["fisher"]).status_code == 403


def test_signup_to_unknown_country_is_refused(client: TestClient):
    r = client.post(f"{API}/auth/register", json={"email": "q@t.example", "password": PASSWORD, "name": "Q", "country": "ZZ"})
    assert r.status_code == 422


def test_integrations_are_root_only_and_never_show_keys(client: TestClient, roles):
    for who in ("fisher", "admin.id"):
        assert client.get(f"{API}/admin/integrations", headers=roles[who]).status_code == 403
        assert client.post(f"{API}/admin/integrations/wellknown/publish", headers=roles[who]).status_code == 403
    view = client.get(f"{API}/admin/integrations", headers=roles["root"]).json()
    assert set(view) == {"wellknown", "sandcovery", "mcp_url"}
    assert all(isinstance(view[k]["configured"], bool) for k in ("wellknown", "sandcovery"))
    assert not any("wk_" in str(v) or "ak_" in str(v) for v in view.values())
