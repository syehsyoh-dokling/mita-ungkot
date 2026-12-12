"""Database backups and the long-history baseline (synthetic data, no network)."""

from __future__ import annotations

import gzip
import os
import sqlite3
from datetime import date
from pathlib import Path

import numpy as np
import pytest
import xarray as xr
from fastapi.testclient import TestClient

from mitaungkot import backup, baseline
from mitaungkot.config import get_settings
from mitaungkot.db import User, session_scope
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


def test_backup_is_valid_restorable_and_pruned(client: TestClient, tmp_path: Path):
    _root(client)
    settings = get_settings()
    for _ in range(3):
        result = backup.create_backup(settings)
        assert result["integrity"] == "ok" and result["tables"] > 5
        os.utime(backup.backup_dir(settings) / result["name"], None)
    names = sorted(f.name for f in backup.backup_dir(settings).glob("*.sqlite.gz"))
    assert names
    assert backup.prune(backup.backup_dir(settings), keep=1) == names[:-1] or len(names) == 1

    restored = backup.restore_to(backup.backup_dir(settings) / backup.list_backups(settings)[0]["name"], tmp_path / "restored.sqlite")
    conn = sqlite3.connect(restored)
    assert conn.execute("SELECT email FROM users").fetchone()[0] == "root@t.example"
    conn.close()


def test_backup_rejects_damaged_and_odd_names(tmp_path: Path):
    bad = tmp_path / "mitaungkot-x.sqlite.gz"
    bad.write_bytes(gzip.compress(b"not a database"))
    with pytest.raises(Exception):  # noqa: B017 - sqlite raises DatabaseError or the integrity check fails
        backup.restore_to(bad, tmp_path / "out.sqlite")
    with pytest.raises(backup.BackupError):
        backup.backup_path("../secret.sqlite.gz")


def test_backup_endpoints_are_root_only(client: TestClient, auth_headers):
    assert client.get(f"{API}/admin/backups", headers=auth_headers).status_code == 403
    root = _root(client)
    made = client.post(f"{API}/admin/backups", headers=root)
    assert made.status_code == 201
    listed = client.get(f"{API}/admin/backups", headers=root).json()
    assert listed[0]["name"] == made.json()["name"]
    got = client.get(f"{API}/admin/backups/{made.json()['name']}", headers=root)
    assert got.status_code == 200 and gzip.decompress(got.content)[:15] == b"SQLite format 3"
    assert client.get(f"{API}/admin/backups/evil.txt", headers=root).status_code == 404


def _years(settings, pack: str, spec: baseline.BaselineSpec, first: int, last: int, offset: float = 0.0):
    lats, lons = np.array([4.0, 4.25, 4.5]), np.array([95.0, 95.25])
    for year in range(first, last + 1):
        times = np.arange(f"{year}-01-01", f"{year + 1}-01-01", dtype="datetime64[D]").astype("datetime64[ns]")
        seasonal = 28 + 2 * np.sin(2 * np.pi * np.arange(len(times)) / 365.0)
        data = np.broadcast_to(seasonal[:, None, None], (len(times), 3, 2)).astype("float32").copy()
        data += (year - first) * 0.05 + offset
        data[:, 0, 0] = np.nan  # a land cell
        path = baseline._year_file(settings, pack, spec.key, year)
        path.parent.mkdir(parents=True, exist_ok=True)
        xr.DataArray(data, coords={"time": times, "lat": lats, "lon": lons}, dims=("time", "lat", "lon")).to_dataset(name=spec.key).to_netcdf(path)


def test_baseline_statistics_and_lookup(client: TestClient):
    settings = get_settings()
    spec = baseline.SPECS["sst"]
    _years(settings, "id-aceh", spec, 2000, 2019)
    with session_scope() as session:
        report = baseline.build_stats(session, spec, "id-aceh", settings)
    assert report["year_count"] == 20 and report["valid_cells"] == 5

    got = baseline.lookup("id-aceh", "sst", 4.5, 95.25, date(2010, 4, 1), value=31.5)
    assert got["status"] == "ok" and got["years"] == [2000, 2019] and got["samples"] >= 8 * 3
    assert 27 < got["normal"]["mean"] < 31 and got["normal"]["p10"] < got["normal"]["median"] < got["normal"]["p90"]
    assert got["value"]["band"] == "above_normal" and got["value"]["z"] > 1
    assert baseline.lookup("id-aceh", "sst", 4.5, 95.25, date(2010, 4, 1), value=got["normal"]["median"])["value"]["band"] == "normal"

    coastal = baseline.lookup("id-aceh", "sst", 4.0, 95.0, date(2010, 4, 1))  # a land cell borrows its nearest valid neighbour
    assert coastal["status"] == "ok" and coastal["nearest_valid_cell"] is True and coastal["cell"] != {"lat": 4.0, "lon": 95.0}
    with pytest.raises(KeyError):
        baseline.lookup("id-aceh", "sst", 40.0, 10.0, date(2010, 4, 1))
    with pytest.raises(KeyError):
        baseline.lookup("id-aceh", "chlorophyll", 4.5, 95.25, date(2010, 4, 1))


def test_baseline_over_http_and_in_advice(client: TestClient, advice_body):
    settings = get_settings()
    spec = baseline.SPECS["sst"]
    _years(settings, "id-aceh", spec, 2000, 2019)
    with session_scope() as session:
        baseline.build_stats(session, spec, "id-aceh", settings)
    cov = client.get(f"{API}/baseline?pack=id-aceh").json()
    assert cov[0]["variable"] == "sst" and cov[0]["year_count"] == 20
    r = client.get(f"{API}/baseline/id-aceh/sst", params={"lat": 4.5, "lon": 95.25, "on": "2026-12-13", "value": 29})
    assert r.status_code == 200 and r.json()["value"]["band"] in {"normal", "below_normal", "above_normal"}
    assert client.get(f"{API}/baseline/id-aceh/nothing", params={"lat": 4.5, "lon": 95.25}).status_code == 404
    # an answer for a position inside the stored area carries the usual range, outside the verified evidence
    body = dict(advice_body, origin={"lat": 4.5, "lon": 95.25})
    adv = client.post(f"{API}/advice", json=body).json()
    assert "baseline" in adv and "sst" in adv["baseline"] and "baseline" not in adv.get("evidence", {})



def test_ingest_downloads_missing_years_only(client: TestClient, monkeypatch):
    calls: list[tuple[date, date]] = []

    def fake(_client, sp, seg, t0, t1, bbox):
        calls.append((t0, t1))
        times = np.arange(t0.isoformat(), (np.datetime64(t1.isoformat()) + 1), dtype="datetime64[D]").astype("datetime64[ns]")
        data = np.full((len(times), 2, 2), 29.0, dtype="float32")
        return xr.DataArray(data, coords={"time": times, "lat": [4.0, 4.25], "lon": [95.0, 95.25]}, dims=("time", "lat", "lon"))

    monkeypatch.setattr(baseline, "fetch_range", fake)
    baseline.run("id-aceh", ("sst",), years=12)
    first = len(calls)
    assert first == 12 and baseline.lookup("id-aceh", "sst", 4.0, 95.0, date(2026, 6, 1))["status"] == "ok"
    baseline.run("id-aceh", ("sst",), years=12)
    assert len(calls) - first == 1  # only the current year is refreshed


def test_baseline_admin_endpoints(client: TestClient, auth_headers):
    assert client.post(f"{API}/admin/baseline/id-aceh/ingest", headers=auth_headers).status_code == 403
    root = _root(client)
    assert client.post(f"{API}/admin/baseline/id-aceh/ingest?variables=nope", headers=root).status_code == 422
    state = client.get(f"{API}/admin/baseline", headers=root).json()
    assert set(state["available"]) == {"sst", "chlorophyll", "sea_level", "wind", "rain", "wave_height"} and state["run"]["running"] is False
