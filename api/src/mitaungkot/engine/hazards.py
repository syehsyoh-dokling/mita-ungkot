"""Places within the search radius where the sea is a risk for this boat during the trip window.

Each forecast grid cell (about 50 km) is checked for the highest waves, wind and surface current between
departure and return. A cell is listed when waves or wind pass the boat's working limit (the same margins as
the go / no-go check) or the current reaches ``STRONG_CURRENT_MS`` (about one knot, hard going for a small boat).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import numpy as np

from .geo import haversine_km
from .pack import Pack
from .seastate import WAVE_MARGIN, WIND_MARGIN, _window

STRONG_CURRENT_MS = 0.5


def points(pack: Pack, origin: tuple[float, float], radius_km: float, start: datetime, end: datetime, vessel: dict[str, Any]) -> list[dict[str, Any]]:
    if not pack.has("marine_forecast"):
        return []
    ds = pack.grid("marine_forecast")
    covered, selected = _window(ds, start, end)
    if not covered or not selected.any():
        return []

    def peak(name: str) -> np.ndarray | None:
        return np.nanmax(ds[name].values[selected], axis=0) if name in ds else None

    wave, wind = peak("wave_height"), peak("wind_speed")
    current = None
    if "current_u" in ds and "current_v" in ds:
        current = np.nanmax(np.hypot(ds["current_u"].values[selected], ds["current_v"].values[selected]), axis=0)
    wave_limit = float(vessel["max_wave_m"]) * WAVE_MARGIN
    wind_limit = float(vessel["max_wind_ms"]) * WIND_MARGIN
    out: list[dict[str, Any]] = []
    lats, lons = ds["lat"].values, ds["lon"].values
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
            if found:
                out.append({"lat": round(float(lat), 4), "lon": round(float(lon), 4), "distance_km": round(km, 1), "risks": found})
    return sorted(out, key=lambda p: p["distance_km"])
