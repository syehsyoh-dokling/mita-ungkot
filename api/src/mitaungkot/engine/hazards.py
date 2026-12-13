"""Places within the search radius where the sea is a risk for this boat during the trip window.

Each forecast grid cell (about 50 km) is checked for the highest waves, wind and surface current between
departure and return. A cell is listed when waves or wind pass the boat's working limit (the same margins as
the go / no-go check) or the current reaches ``STRONG_CURRENT_MS`` (about one knot, hard going for a small boat).
A cell whose centre is on land is shown at the nearest sea inside the cell, or left out when the cell has no sea.
"""

from __future__ import annotations

import warnings
from datetime import datetime
from typing import Any

import numpy as np

from .geo import haversine_km
from .pack import Pack
from .seastate import WAVE_MARGIN, WIND_MARGIN, _window

STRONG_CURRENT_MS = 0.5


def _at_sea(pack: Pack, lat: float, lon: float, half_deg: float) -> tuple[float, float] | None:
    """The cell centre when it is water, else the nearest water inside the cell, else None (all land)."""
    if not pack.has("bathymetry"):
        return lat, lon
    elev = pack.grid("bathymetry")["elevation"]
    box = elev.sel(lat=slice(lat - half_deg, lat + half_deg), lon=slice(lon - half_deg, lon + half_deg))
    if box.size == 0:
        return lat, lon
    values = box.values
    water = np.isfinite(values) & (values < 0)
    if not water.any():
        return None
    glat, glon = np.meshgrid(box["lat"].values, box["lon"].values, indexing="ij")
    dist = np.where(water, (glat - lat) ** 2 + ((glon - lon) * np.cos(np.radians(lat))) ** 2, np.inf)
    i, j = np.unravel_index(int(np.argmin(dist)), dist.shape)
    if dist[i, j] == 0 or float(haversine_km(lat, lon, glat[i, j], glon[i, j])) < 2:
        return lat, lon
    return float(glat[i, j]), float(glon[i, j])


def points(pack: Pack, origin: tuple[float, float], radius_km: float, start: datetime, end: datetime, vessel: dict[str, Any]) -> list[dict[str, Any]]:
    if not pack.has("marine_forecast"):
        return []
    ds = pack.grid("marine_forecast")
    covered, selected = _window(ds, start, end)
    if not covered or not selected.any():
        return []

    def peak(values: np.ndarray) -> np.ndarray:
        with warnings.catch_warnings():  # land cells have no sea values at all: they stay NaN and are skipped
            warnings.simplefilter("ignore", RuntimeWarning)
            return np.nanmax(values, axis=0)

    wave = peak(ds["wave_height"].values[selected]) if "wave_height" in ds else None
    wind = peak(ds["wind_speed"].values[selected]) if "wind_speed" in ds else None
    current = None
    if "current_u" in ds and "current_v" in ds:
        current = peak(np.hypot(ds["current_u"].values[selected], ds["current_v"].values[selected]))
    wave_limit = float(vessel["max_wave_m"]) * WAVE_MARGIN
    wind_limit = float(vessel["max_wind_ms"]) * WIND_MARGIN
    out: list[dict[str, Any]] = []
    lats, lons = ds["lat"].values, ds["lon"].values
    half = abs(float(lats[1] - lats[0])) / 2 if len(lats) > 1 else 0.25
    for i, lat in enumerate(lats):
        for j, lon in enumerate(lons):
            km = float(haversine_km(origin[0], origin[1], float(lat), float(lon)))
            if km > radius_km:
                continue
            found = []
            if wave is not None and np.isfinite(wave[i, j]) and wave[i, j] > wave_limit:
                found.append({"kind": "high_waves", "value": round(float(wave[i, j]), 2), "unit": "m", "limit": round(wave_limit, 2)})
            if wind is not None and np.isfinite(wind[i, j]) and wind[i, j] > wind_limit:
                found.append({"kind": "strong_wind", "value": round(float(wind[i, j]), 1), "unit": "m/s", "limit": round(wind_limit, 1)})
            if current is not None and np.isfinite(current[i, j]) and current[i, j] >= STRONG_CURRENT_MS:
                found.append({"kind": "strong_current", "value": round(float(current[i, j]), 2), "unit": "m/s", "limit": STRONG_CURRENT_MS})
            if not found:
                continue
            spot = _at_sea(pack, float(lat), float(lon), half)
            if spot is None:
                continue
            km = float(haversine_km(origin[0], origin[1], spot[0], spot[1]))
            out.append({"lat": round(spot[0], 4), "lon": round(spot[1], 4), "distance_km": round(km, 1), "risks": found})
    return sorted(out, key=lambda p: p["distance_km"])
