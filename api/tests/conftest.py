from __future__ import annotations

import os

os.environ.setdefault("MITA_ALLOW_AS_OF", "1")  # the tests pin the clock to a moment when the bundled pack is fresh
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Fixed instant at which the bundled pack is fresh enough to produce a recommendation.
AS_OF = datetime(2026, 12, 12, 2, 0, tzinfo=UTC)
LAMPULO = {"lat": 5.578, "lon": 95.323}


@pytest.fixture()
def client(tmp_path: Path) -> Iterator[TestClient]:
    os.environ["MITA_DATABASE_URL"] = f"sqlite:///{tmp_path / 'test.sqlite'}"
    os.environ["MITA_STORM_FEED_URL"] = ""
    os.environ["MITA_SECRET_KEY"] = "test-secret-test-secret-test-secret-1234"
    os.environ["MITA_PACKAGES_DIR"] = str(tmp_path / "packages")
    os.environ["MITA_BASELINE_DIR"] = str(tmp_path / "baseline")
    from mitaungkot.config import get_settings

    get_settings.cache_clear()
    from mitaungkot import baseline

    baseline.clear_caches()
    from mitaungkot.web_api.deps import _registry

    _registry.cache_clear()
    from mitaungkot.web_api import create_app

    with TestClient(create_app()) as c:
        yield c
    get_settings.cache_clear()


@pytest.fixture()
def advice_body() -> dict:
    return {
        "origin": LAMPULO,
        "vessel": "perahu_5gt",
        "depart_time": "2026-12-13T21:00:00Z",
        "as_of": AS_OF.isoformat(),
        "lang": "en",
    }


@pytest.fixture()
def admin_headers(client: TestClient) -> dict[str, str]:
    from mitaungkot.db import User, session_scope
    from mitaungkot.security import hash_password

    s = session_scope()
    s.add(User(email="admin@t.example", name="Admin", password_hash=hash_password("correct-horse-1"), role="superadmin"))
    s.commit()
    s.close()
    r = client.post("/api/v1/auth/login", json={"email": "admin@t.example", "password": "correct-horse-1"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def auth_headers(client: TestClient) -> dict[str, str]:
    r = client.post("/api/v1/auth/register", json={"email": "nelayan@example.com", "password": "correct-horse-1", "name": "Pak Ali"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
