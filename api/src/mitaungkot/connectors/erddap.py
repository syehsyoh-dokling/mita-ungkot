"""Gridded satellite layers from NOAA CoastWatch ERDDAP, cut to a bounding box.

ERDDAP serves every dataset as NetCDF through one URL scheme, so the same few lines cover sea
temperature, chlorophyll, sea level / geostrophic currents and bathymetry anywhere in the world.
The result is normalised to the pack convention: dims ``(time,) lat lon``, ``lat`` ascending,
float32, and the variable names the engine reads.
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from typing import Any

import httpx
import numpy as np
import xarray as xr

ERDDAP = "https://coastwatch.pfeg.noaa.gov/erddap/griddap"
CONVENTION = "oceanpack-grid-1"


class ConnectorError(RuntimeError):
    """An upstream source could not be read, or returned data the engine cannot use."""


@dataclass(frozen=True)
class GridSpec:
    layer: str
    dataset: str
    #: source variable -> (pack variable, units, long name)
    variables: dict[str, tuple[str, str, str]]
    provider: str
    license: str
    steps: int | None = None  # last N time steps; None for a static grid
    stride: int = 1  # take every n-th grid cell
    fill_gaps_over_time: bool = False


SPECS: dict[str, GridSpec] = {
    "sst": GridSpec(
        "sst",
        "jplMURSST41",
        {"analysed_sst": ("sst", "degree_C", "Analysed sea surface temperature")},
        "NASA JPL PO.DAAC (MUR), served by NOAA CoastWatch",
        "JPL PO.DAAC data policy, free to use and redistribute",
        steps=4,  # habitat uses the last three; native 1 km keeps temperature boundaries sharp
    ),
    "chlorophyll": GridSpec(
        "chlorophyll",
        "erdMH1chla1day_R2022NRT",
        {"chlorophyll": ("chlor_a", "mg m-3", "Chlorophyll-a concentration as observed; cloud gaps left empty")},
        "NASA OBPG Aqua MODIS (R2022 NRT), served by NOAA CoastWatch",
        "NASA data policy, free to use and redistribute",
        steps=8,
    ),
    # monsoon cloud can hide a coast for a whole week: the same sensor's monthly composite fills what the days miss
    "chlorophyll_month": GridSpec(
        "chlorophyll_month",
        "erdMH1chlamday_R2022NRT",
        {"chlorophyll": ("chlor_a", "mg m-3", "Chlorophyll-a concentration, monthly composite")},
        "NASA OBPG Aqua MODIS (R2022 NRT, monthly), served by NOAA CoastWatch",
        "NASA data policy, free to use and redistribute",
        steps=2,
    ),
    "sea_level_currents": GridSpec(
        "sea_level_currents",
        "nesdisSSH1day",
        {
            "sla": ("sla", "m", "Sea level anomaly"),
            "ugos": ("ugos", "m s-1", "Geostrophic current, eastward"),
            "vgos": ("vgos", "m s-1", "Geostrophic current, northward"),
        },
        "NOAA CoastWatch / NESDIS STAR",
        "NOAA public data, free to use and redistribute",
        steps=5,
    ),
    "bathymetry": GridSpec(
        "bathymetry",
        "ETOPO_2022_v1_15s",
        {"z": ("elevation", "m", "Elevation, negative below sea level")},
        "NOAA NCEI ETOPO 2022",
        "NOAA public data, free to use and redistribute; not for navigation",
        stride=4,
    ),
}


def _query(spec: GridSpec, bbox: list[float], flip_lat: bool) -> str:
    west, south, east, north = bbox
    lat = f"[({north}):{spec.stride}:({south})]" if flip_lat else f"[({south}):{spec.stride}:({north})]"
    lon = f"[({west}):{spec.stride}:({east})]"
    time = f"[last-{spec.steps - 1}:1:last]" if spec.steps else ""
    return ",".join(f"{src}{time}{lat}{lon}" for src in spec.variables)


def source_url(spec: GridSpec, bbox: list[float]) -> str:
    return f"{ERDDAP}/{spec.dataset}.nc?{_query(spec, bbox, False)}"


def _download(client: httpx.Client, spec: GridSpec, bbox: list[float]) -> bytes:
    """GET the subset. Datasets with a descending latitude axis need the range written north to south."""
    last = "no attempt"
    for flip in (False, True):
        url = f"{ERDDAP}/{spec.dataset}.nc?{_query(spec, bbox, flip)}"
        for _ in range(3):
            try:
                response = client.get(url)
            except httpx.HTTPError as exc:
                last = f"could not reach ERDDAP: {exc}"
                continue
            if response.status_code == 200:
                return response.content
            last = f"ERDDAP answered HTTP {response.status_code} for {spec.dataset}"
            if response.status_code in (400, 404):
                break  # wrong axis order or empty selection: try the other order, do not retry
        else:
            continue
    raise ConnectorError(last)


def fetch_grid(spec: GridSpec, bbox: list[float], client: httpx.Client) -> xr.Dataset:
    raw = _download(client, spec, bbox)
    fd, name = tempfile.mkstemp(suffix=".nc")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(raw)
        with xr.open_dataset(name) as opened:
            ds = opened.load()
    except Exception as exc:  # noqa: BLE001 - unreadable NetCDF is a connector failure, whatever the cause
        raise ConnectorError(f"{spec.dataset}: response is not a readable NetCDF ({exc})") from exc
    finally:
        os.unlink(name)
    return _normalise(spec, ds)


def _normalise(spec: GridSpec, ds: xr.Dataset) -> xr.Dataset:
    ds = ds.rename({"latitude": "lat", "longitude": "lon"})
    keep = {}
    for src, (name, units, long_name) in spec.variables.items():
        if src not in ds:
            raise ConnectorError(f"{spec.dataset}: variable {src!r} missing from the response")
        for extra in ("altitude", "depth"):
            if extra in ds[src].dims:
                ds[src] = ds[src].isel({extra: 0}, drop=True)
        keep[name] = ds[src].astype("float32").assign_attrs(units=units, long_name=long_name)
    out = xr.Dataset(keep)
    out = out.sortby("lat").sortby("lon")
    if spec.fill_gaps_over_time and "time" in out.dims:
        for name in out.data_vars:
            window_mean = out[name].mean("time", skipna=True)
            out[name] = out[name].fillna(window_mean)
    for name in out.data_vars:
        values = out[name].values
        if not np.isfinite(values).any():
            raise ConnectorError(f"{spec.dataset}: no valid values inside the requested box")
    out.attrs["convention"] = CONVENTION
    return out


def describe(ds: xr.Dataset) -> dict[str, Any]:
    """Manifest fields derived from a normalised dataset."""
    info: dict[str, Any] = {
        "variables": {n: {"units": v.attrs.get("units", ""), "long_name": v.attrs.get("long_name", "")} for n, v in ds.data_vars.items()},
        "shape": {d: int(ds.sizes[d]) for d in ("time", "lat", "lon") if d in ds.sizes},
        "valid_fraction": {n: round(float(np.isfinite(v.values).mean()), 4) for n, v in ds.data_vars.items()},
        "resolution_deg": round(float(abs(np.diff(ds["lat"].values)).mean()), 5) if ds.sizes["lat"] > 1 else None,
    }
    if "time" in ds.dims:
        times = ds["time"].values.astype("datetime64[s]")
        info["time_start"] = f"{times.min()}Z"
        info["time_end"] = f"{times.max()}Z"
    return info
