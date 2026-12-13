"""Build and refresh a data pack from the connectors.

A refresh never makes a pack worse: each layer is fetched and checked first, then swapped in with an
atomic rename. A failed layer keeps its previous file and is reported, never replaced by a guess.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import xarray as xr
from contourpy import FillType, contour_generator

from . import openmeteo
from .erddap import SPECS, ConnectorError, describe, fetch_grid, source_url
from .regions import Region

SCHEMA_VERSION = 1
REFRESHABLE = ("sst", "chlorophyll", "sea_level_currents", "marine_forecast")
BUILD_ORDER = ("bathymetry", *REFRESHABLE)
REQUIRED_FOR_BUILD = ("bathymetry", "sst", "marine_forecast")
LICENSE_FORECAST = "CC BY 4.0; free API tier is for non-commercial use"
PROFILE_NOTE = (
    "Environmental data only. Species and vessel profiles are starter values copied from the Aceh pack "
    "and have not been validated for this region."
)


def now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_client() -> httpx.Client:
    return httpx.Client(
        timeout=httpx.Timeout(120.0, connect=15.0),
        follow_redirects=True,
        headers={"User-Agent": "MitaUngkot/1.0 (research prototype)"},
    )


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _write_manifest(pack_dir: Path, manifest: dict[str, Any]) -> None:
    tmp = pack_dir / "manifest.json.tmp"
    tmp.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, pack_dir / "manifest.json")


def _fetch_layer(layer: str, bbox: list[float], client: httpx.Client) -> tuple[xr.Dataset, dict[str, Any]]:
    """Return the dataset and the manifest ``source`` block for a layer."""
    if layer == "marine_forecast":
        ds = openmeteo.fetch_forecast(bbox, client)
        source = {
            "provider": "Open-Meteo (marine + weather forecast APIs)",
            "dataset": "marine-api.open-meteo.com/v1/marine + api.open-meteo.com/v1/forecast",
            "url": openmeteo.MARINE_URL,
            "license": LICENSE_FORECAST,
        }
        return ds, source
    spec = SPECS[layer]
    try:
        ds = fetch_grid(spec, bbox, client)
    except ConnectorError:
        if not (spec.fill_gaps_over_time and spec.steps):
            raise
        spec = replace(spec, steps=spec.steps * 4)
        ds = fetch_grid(spec, bbox, client)
    source = {"provider": spec.provider, "dataset": spec.dataset, "url": source_url(spec, bbox), "license": spec.license}
    return ds, source


def _install_layer(pack_dir: Path, layer: str, ds: xr.Dataset, source: dict[str, Any]) -> dict[str, Any]:
    target_dir = pack_dir / layer
    target_dir.mkdir(parents=True, exist_ok=True)
    final = target_dir / f"{layer}.nc"
    tmp = target_dir / f"{layer}.nc.tmp"
    ds.to_netcdf(tmp, encoding={name: {"zlib": True, "complevel": 5, "shuffle": True} for name in ds.data_vars})
    with xr.open_dataset(tmp) as check:  # read it back before it replaces anything
        if not check.sizes:
            raise ConnectorError(f"{layer}: written file is empty")
    os.replace(tmp, final)
    return {
        **describe(ds),
        "source": source,
        "status": "ok",
        "kind": "grid",
        "files": [{"path": f"{layer}/{layer}.nc", "bytes": final.stat().st_size, "sha256": _sha256(final)}],
        "fetched_at": now_iso(),
    }


def land_geojson(ds: xr.Dataset) -> dict[str, Any]:
    """Land polygons from elevation > 0, for the map. Rings are rounded and tiny islands dropped."""
    elevation = np.nan_to_num(ds["elevation"].values.astype(float), nan=-1.0)
    lats, lons = ds["lat"].values, ds["lon"].values
    generator = contour_generator(lons, lats, elevation, fill_type=FillType.OuterOffset)
    points, offsets = generator.filled(0.0, float("inf"))
    features = []
    for pts, offs in zip(points, offsets, strict=True):
        rings = []
        for a, b in zip(offs[:-1], offs[1:], strict=True):
            ring = [[round(float(x), 4), round(float(y), 4)] for x, y in pts[a:b]]
            if len(ring) >= 4:
                rings.append(ring)
        if rings and len(rings[0]) >= 6:
            features.append({"type": "Feature", "properties": {}, "geometry": {"type": "Polygon", "coordinates": rings}})
    return {"type": "FeatureCollection", "features": features}


def refresh_pack(
    pack_dir: Path,
    layers: tuple[str, ...] = REFRESHABLE,
    client: httpx.Client | None = None,
    on_layer: Callable[[str, dict[str, Any]], None] | None = None,
) -> dict[str, dict[str, Any]]:
    """Re-fetch ``layers`` for an existing pack. Returns ``{layer: {"status": "ok"|"error", ...}}``."""
    manifest = json.loads((pack_dir / "manifest.json").read_text(encoding="utf-8"))
    bbox = [float(v) for v in manifest["region"]["bbox"]]
    own = client is None
    client = client or make_client()
    report: dict[str, dict[str, Any]] = {}
    try:
        for layer in layers:
            try:
                ds, source = _fetch_layer(layer, bbox, client)
                entry = _install_layer(pack_dir, layer, ds, source)
            except Exception as exc:  # noqa: BLE001 - one layer failing must not stop the others
                report[layer] = {"status": "error", "error": str(exc)[:300]}
                continue
            manifest["layers"][layer] = entry
            report[layer] = {"status": "ok", "time_end": entry.get("time_end"), "sha256": entry["files"][0]["sha256"]}
            if on_layer:
                on_layer(layer, entry)
        if any(r["status"] == "ok" for r in report.values()):
            manifest["built_at"] = now_iso()
            _write_manifest(pack_dir, manifest)
    finally:
        if own:
            client.close()
    return report


def build_pack(
    region: Region,
    packs_dir: Path,
    template_dir: Path,
    client: httpx.Client | None = None,
    on_layer: Callable[[str, dict[str, Any]], None] | None = None,
) -> dict[str, Any]:
    """Create a pack for ``region`` from scratch. It appears in ``packs_dir`` only if the core layers worked."""
    final = packs_dir / region.id
    if final.exists():
        raise ConnectorError(f"pack {region.id!r} already exists; refresh it instead")
    work = packs_dir / f".building-{region.id}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    own = client is None
    client = client or make_client()
    try:
        manifest: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "format": "oceanpack",
            "region": {
                "id": region.id,
                "name": region.name,
                "bbox": list(region.bbox),
                "timezone": region.timezone,
                "ports": [{"id": p.id, "name": p.name, "lat": p.lat, "lon": p.lon, "position": "approximate"} for p in region.ports],
                "profile_status": "unvalidated",
                "notes": PROFILE_NOTE,
            },
            "layers": {},
        }
        # reference tables first: they decide nothing about data, only which species and boats exist
        reference_src = template_dir / "reference"
        shutil.copytree(reference_src, work / "reference")
        template = json.loads((template_dir / "manifest.json").read_text(encoding="utf-8"))
        manifest["layers"]["reference"] = {
            **template["layers"]["reference"],
            "source": {**template["layers"]["reference"]["source"], "dataset": "starter values copied from the Aceh pack; not validated here"},
        }
        _write_manifest(work, manifest)

        report: dict[str, dict[str, Any]] = {}
        for layer in BUILD_ORDER:
            partial = refresh_pack(work, (layer,), client, on_layer)
            report.update(partial)
            if layer == "bathymetry" and partial[layer]["status"] == "ok":
                manifest = json.loads((work / "manifest.json").read_text(encoding="utf-8"))
                with xr.open_dataset(work / "bathymetry" / "bathymetry.nc") as bathy:
                    land = land_geojson(bathy.load())
                (work / "basemap").mkdir(exist_ok=True)
                land_path = work / "basemap" / "land.geojson"
                land_path.write_text(json.dumps(land, separators=(",", ":")), encoding="utf-8")
                manifest["layers"]["basemap"] = {
                    "features": len(land["features"]),
                    "source": {
                        "provider": "NOAA NCEI ETOPO 2022",
                        "dataset": "land polygons traced from elevation > 0",
                        "url": manifest["layers"]["bathymetry"]["source"]["url"],
                        "license": "NOAA public data, free to use and redistribute; not for navigation",
                    },
                    "status": "ok",
                    "kind": "vector",
                    "files": [{"path": "basemap/land.geojson", "bytes": land_path.stat().st_size, "sha256": _sha256(land_path)}],
                    "fetched_at": now_iso(),
                }
                _write_manifest(work, manifest)
        failed = [layer for layer in REQUIRED_FOR_BUILD if report.get(layer, {}).get("status") != "ok"]
        if failed:
            raise ConnectorError(f"core layers failed: {', '.join(f'{k}: {report[k].get('error')}' for k in failed)}")
        os.replace(work, final)
        return {"region": region.id, "layers": report}
    finally:
        shutil.rmtree(work, ignore_errors=True)
        if own:
            client.close()
