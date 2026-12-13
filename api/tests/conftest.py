from __future__ import annotations

import os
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
def auth_headers(client: TestClient) -> dict[str, str]:
    r = client.post("/api/v1/auth/register", json={"email": "nelayan@example.com", "password": "correct-horse-1", "name": "Pak Ali"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
