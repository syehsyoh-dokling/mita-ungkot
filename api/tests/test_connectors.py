"""Connector tests run offline: the network layer is replaced by a fake that returns real-shaped data."""

from __future__ import annotations

import numpy as np
import pytest
import xarray as xr
from fastapi.testclient import TestClient

from mitaungkot.connectors import builder, erddap, openmeteo
from mitaungkot.connectors.regions import REGIONS


def _grid(variables: dict[str, str], with_time: bool) -> xr.Dataset:
    lat = np.linspace(2.0, 3.0, 6, dtype="float32")
    lon = np.linspace(96.0, 97.0, 6, dtype="float32")
    shape = (3, 6, 6) if with_time else (6, 6)
    dims = ("time", "latitude", "longitude") if with_time else ("latitude", "longitude")
    coords: dict[str, object] = {"latitude": lat, "longitude": lon}
    if with_time:
        coords["time"] = np.array(["2026-12-08", "2026-12-09", "2026-12-10"], dtype="datetime64[ns]")
    return xr.Dataset({v: (dims, np.full(shape, val, dtype="float32")) for v, val in variables.items()}, coords=coords)


def test_normalise_renames_axes_and_keeps_cloud_gaps():
    ds = _grid({"chlorophyll": 0.4}, True)
    ds["chlorophyll"][0, 0, 0] = np.nan
    out = erddap._normalise(erddap.SPECS["chlorophyll"], ds)
    assert set(out.dims) == {"time", "lat", "lon"}
    # a cloud gap stays a gap: the engine marks it as borrowed instead of treating a filled value as observed
    assert "chlor_a" in out and int(np.isnan(out["chlor_a"]).sum()) == 1
    assert out.attrs["convention"] == erddap.CONVENTION


def test_normalise_rejects_empty_box():
    ds = _grid({"analysed_sst": np.nan}, True)
    with pytest.raises(erddap.ConnectorError):
        erddap._normalise(erddap.SPECS["sst"], ds)


def test_land_polygons_follow_elevation():
    lat = np.linspace(0, 1, 20)
    lon = np.linspace(0, 1, 20)
    elevation = np.where(np.add.outer(lat, lon) > 1.0, 50.0, -200.0)
    ds = xr.Dataset({"elevation": (("lat", "lon"), elevation)}, coords={"lat": lat, "lon": lon})
    land = builder.land_geojson(ds)
    assert land["features"], "a land corner must produce a polygon"
    xs = [x for f in land["features"] for ring in f["geometry"]["coordinates"] for x, _ in ring]
    assert max(xs) <= 1.0 and min(xs) >= 0.0


def test_forecast_grid_has_pack_layout(monkeypatch):
    bbox = [96.0, 2.0, 96.5, 2.5]
    n_hours = 4
    hours = [f"2026-12-12T0{h}:00" for h in range(n_hours)]

    def fake_get(client, url, params):
        count = len(params["latitude"].split(","))
        if "marine" in url:
            hourly = {"time": hours, "wave_height": [1.0] * n_hours, "wave_direction": [90.0] * n_hours,
                      "wave_period": [6.0] * n_hours, "ocean_current_velocity": [3.6] * n_hours,
                      "ocean_current_direction": [90.0] * n_hours}
        else:
            hourly = {"time": hours, "wind_speed_10m": [5.0] * n_hours, "wind_direction_10m": [180.0] * n_hours,
                      "wind_gusts_10m": [8.0] * n_hours}
        return [{"hourly": hourly} for _ in range(count)]

    monkeypatch.setattr(openmeteo, "_get", fake_get)
    ds = openmeteo.fetch_forecast(bbox, client=None)  # type: ignore[arg-type]
    assert ds["wave_height"].dims == ("time", "lat", "lon") and ds.sizes["time"] == n_hours
    assert float(ds["current_u"].mean()) == pytest.approx(1.0, abs=1e-3)  # 3.6 km/h toward east = 1 m/s
    assert abs(float(ds["current_v"].mean())) < 1e-3


def test_failed_layer_keeps_previous_file(tmp_path, monkeypatch):
    import json
    import shutil

    from mitaungkot.config import REPO_ROOT

    pack = tmp_path / "id-aceh"
    shutil.copytree(REPO_ROOT / "data" / "packs" / "id-aceh", pack)
    before = (pack / "sst" / "sst.nc").read_bytes()

    def boom(layer, bbox, client):
        raise erddap.ConnectorError("upstream down")

    monkeypatch.setattr(builder, "_fetch_layer", boom)
    report = builder.refresh_pack(pack, ("sst",), client=object())  # type: ignore[arg-type]
    assert report["sst"]["status"] == "error" and "upstream down" in report["sst"]["error"]
    assert (pack / "sst" / "sst.nc").read_bytes() == before
    assert json.loads((pack / "manifest.json").read_text())["layers"]["sst"]["status"] == "ok"


def test_regions_cover_asia_pacific_with_valid_boxes():
    assert len(REGIONS) >= 6
    for region in REGIONS.values():
        west, south, east, north = region.bbox
        assert west < east and south < north
        for port in region.ports:
            assert west <= port.lon <= east and south <= port.lat <= north, port.id


def test_connector_endpoints_and_remote_mcp():
    from mitaungkot.web_api.app import create_app

    with TestClient(create_app()) as client:
        body = client.get("/api/v1/connectors/regions").json()
        assert any(r["id"] == "id-aceh" and r["built"] for r in body["items"])
        assert client.post("/api/v1/connectors/refresh").status_code == 401
        init = client.post(
            "/mcp",
            json={"jsonrpc": "2.0", "id": 1, "method": "initialize",
                  "params": {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "t", "version": "1"}}},
            headers={"Accept": "application/json, text/event-stream"},
        )
        assert init.status_code == 200 and "Mita Ungkot" in init.text
