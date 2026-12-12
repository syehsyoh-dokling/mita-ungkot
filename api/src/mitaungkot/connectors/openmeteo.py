"""Hourly marine and wind forecast on a regular grid from the Open-Meteo APIs.

Open-Meteo accepts many coordinates per request and answers with one record per coordinate, in
the order asked, so a region is filled with a handful of calls. Land cells come back empty and stay
NaN: the engine already snaps to the nearest valid cell.
"""

from __future__ import annotations

import time
from typing import Any

import httpx
import numpy as np
import xarray as xr

from .erddap import CONVENTION, ConnectorError

MARINE_URL = "https://marine-api.open-meteo.com/v1/marine"
WIND_URL = "https://api.open-meteo.com/v1/forecast"
BATCH = 50
STEP_DEG = 0.5

MARINE_VARS = ["wave_height", "wave_direction", "wave_period", "ocean_current_velocity", "ocean_current_direction"]
WIND_VARS = ["wind_speed_10m", "wind_direction_10m", "wind_gusts_10m", "rain", "weather_code"]

VARIABLES = {
    "wave_height": ("m", "Significant wave height"),
    "wave_direction": ("degree", "Mean wave direction (coming from)"),
    "wave_period": ("s", "Mean wave period"),
    "current_u": ("m s-1", "Surface current, eastward (flowing toward)"),
    "current_v": ("m s-1", "Surface current, northward (flowing toward)"),
    "wind_speed": ("m s-1", "Wind speed at 10 m"),
    "wind_direction": ("degree", "Wind direction at 10 m (coming from)"),
    "wind_gust": ("m s-1", "Wind gust at 10 m"),
    "rain": ("mm", "Rain in the hour"),
    "weather_code": ("1", "WMO weather code"),
}


def grid_axes(bbox: list[float], step: float = STEP_DEG) -> tuple[np.ndarray, np.ndarray]:
    west, south, east, north = bbox
    lats = np.round(np.arange(south, north + 1e-9, step), 4)
    lons = np.round(np.arange(west, east + 1e-9, step), 4)
    return lats, lons


def _get(client: httpx.Client, url: str, params: dict[str, Any]) -> list[dict[str, Any]]:
    for attempt in range(4):
        try:
            response = client.get(url, params=params)
        except httpx.HTTPError as exc:
            if attempt == 3:
                raise ConnectorError(f"could not reach Open-Meteo: {exc}") from exc
            time.sleep(2 * (attempt + 1))
            continue
        if response.status_code == 429:
            time.sleep(15 * (attempt + 1))  # polite back-off on the free tier's rate limit
            continue
        if response.status_code != 200:
            raise ConnectorError(f"Open-Meteo answered HTTP {response.status_code}: {response.text[:160]}")
        body = response.json()
        return body if isinstance(body, list) else [body]
    raise ConnectorError("Open-Meteo rate limit: gave up after several back-offs")


def fetch_forecast(bbox: list[float], client: httpx.Client, days: int = 8, step: float = STEP_DEG) -> xr.Dataset:
    lats, lons = grid_axes(bbox, step)
    points = [(float(la), float(lo)) for la in lats for lo in lons]
    marine: list[dict[str, Any]] = []
    wind: list[dict[str, Any]] = []
    for start in range(0, len(points), BATCH):
        chunk = points[start : start + BATCH]
        common = {
            "latitude": ",".join(str(p[0]) for p in chunk),
            "longitude": ",".join(str(p[1]) for p in chunk),
            "forecast_days": days,
            "timezone": "GMT",
        }
        marine += _get(client, MARINE_URL, {**common, "hourly": ",".join(MARINE_VARS)})
        wind += _get(client, WIND_URL, {**common, "hourly": ",".join(WIND_VARS), "wind_speed_unit": "ms"})
    if len(marine) != len(points) or len(wind) != len(points):
        raise ConnectorError("Open-Meteo returned a different number of locations than requested")

    times = np.array(marine[0]["hourly"]["time"], dtype="datetime64[s]")
    shape = (len(times), len(lats), len(lons))
    cube = {name: np.full(shape, np.nan, dtype="float32") for name in VARIABLES}

    def column(record: dict[str, Any], key: str) -> np.ndarray:
        values = record["hourly"].get(key)
        if values is None or len(values) != len(times):
            return np.full(len(times), np.nan, dtype="float32")
        return np.array([np.nan if v is None else v for v in values], dtype="float32")

    for index in range(len(points)):
        i, j = divmod(index, len(lons))
        cube["wave_height"][:, i, j] = column(marine[index], "wave_height")
        cube["wave_direction"][:, i, j] = column(marine[index], "wave_direction")
        cube["wave_period"][:, i, j] = column(marine[index], "wave_period")
        speed = column(marine[index], "ocean_current_velocity") / 3.6  # km/h -> m/s
        heading = np.radians(column(marine[index], "ocean_current_direction"))
        cube["current_u"][:, i, j] = speed * np.sin(heading)
        cube["current_v"][:, i, j] = speed * np.cos(heading)
        cube["wind_speed"][:, i, j] = column(wind[index], "wind_speed_10m")
        cube["wind_direction"][:, i, j] = column(wind[index], "wind_direction_10m")
        cube["wind_gust"][:, i, j] = column(wind[index], "wind_gusts_10m")
        cube["rain"][:, i, j] = column(wind[index], "rain")
        cube["weather_code"][:, i, j] = column(wind[index], "weather_code")

    ds = xr.Dataset(
        {
            name: (("time", "lat", "lon"), data, {"units": VARIABLES[name][0], "long_name": VARIABLES[name][1]})
            for name, data in cube.items()
        },
        coords={"time": times.astype("datetime64[ns]"), "lat": lats, "lon": lons},
        attrs={"convention": CONVENTION},
    )
    if not np.isfinite(ds["wave_height"].values).any() and not np.isfinite(ds["wind_speed"].values).any():
        raise ConnectorError("Open-Meteo returned no usable values for this region")
    return ds
