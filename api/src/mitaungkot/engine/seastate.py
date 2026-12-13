"""Sea-state check for a trip window, from the pack's marine forecast."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any

import numpy as np
from numpy.typing import NDArray

from .geo import nearest_valid_index
from .pack import Pack

#: Forecast waves and wind must stay below these shares of the vessel's limits. Chosen on 2024 and judged once
#: on 2025-2026 (18 ports, 12,700 trip days, day-ahead wind and short-lead wave forecasts against ERA5
#: reanalysis): 96.4% of days above a 5 GT boat's limits were warned, and 98.3% of the days left open stayed
#: inside them. The earlier 0.8 / 1.0 caught 92.1%. Reanalysis is a model, not a buoy record.
WAVE_MARGIN = 0.7
WIND_MARGIN = 0.95

MAX_SNAP_KM = 80.0

Point = tuple[float, float]


def _naive_utc(dt: datetime) -> np.datetime64:
    return np.datetime64(dt.replace(tzinfo=None), "s")


def _window(ds: Any, start: datetime, end: datetime) -> tuple[bool, NDArray[np.bool_]]:
    times = ds["time"].values.astype("datetime64[s]")
    covered = bool(times[0] <= _naive_utc(start + timedelta(hours=1)) and times[-1] >= _naive_utc(end))
    selected = (times >= _naive_utc(start - timedelta(hours=1))) & (times <= _naive_utc(end + timedelta(hours=1)))
    return covered, selected


def _series(ds: Any, var: str, selected: NDArray[np.bool_], lat: float, lon: float) -> NDArray[np.float64] | None:
    data = ds[var].values[selected]
    if data.shape[0] == 0:
        return None
    valid = np.isfinite(data).any(axis=0)
    idx = nearest_valid_index(valid, ds["lat"].values, ds["lon"].values, lat, lon, MAX_SNAP_KM)
    return None if idx is None else data[:, idx[0], idx[1]]


def assess(
    pack: Pack,
    points: Sequence[Point],
    start: datetime,
    end: datetime,
    vessel: dict[str, Any],
    wave_margin: float = WAVE_MARGIN,
) -> dict[str, Any]:
    """Worst waves and wind along ``points`` during [start, end].

    status is ``ok``, ``unsafe`` or ``unknown`` (forecast does not cover the trip). Unknown
    must be treated as no-go.
    """
    if not pack.has("marine_forecast"):
        return {"status": "unknown", "reasons": ["forecast_missing"]}
    ds = pack.grid("marine_forecast")
    covered, selected = _window(ds, start, end)
    if not covered:
        return {
            "status": "unknown",
            "reasons": ["forecast_not_covering"],
            "forecast_start": f"{ds['time'].values[0].astype('datetime64[s]')}Z",
            "forecast_end": f"{ds['time'].values[-1].astype('datetime64[s]')}Z",
        }
    worst: dict[str, float | None] = {}
    for var in ("wave_height", "wind_speed", "wind_gust"):
        peaks = []
        for lat, lon in points:
            series = _series(ds, var, selected, lat, lon)
            if series is not None and np.isfinite(series).any():
                peaks.append(float(np.nanmax(series)))
        worst[var] = max(peaks) if peaks else None
    wave, wind, gust = worst["wave_height"], worst["wind_speed"], worst["wind_gust"]
    if wave is None or wind is None:
        return {"status": "unknown", "reasons": ["forecast_no_data_near_route"]}
    limit = float(vessel["max_wave_m"]) * wave_margin
    reasons = []
    if wave > limit:
        reasons.append("wave_above_limit")
    if wind > float(vessel["max_wind_ms"]) * WIND_MARGIN:
        reasons.append("wind_above_limit")
    return {
        "status": "unsafe" if reasons else "ok",
        "reasons": reasons,
        "max_wave_m": round(wave, 2),
        "max_wind_ms": round(wind, 1),
        "max_gust_ms": None if gust is None else round(gust, 1),
        "limit_wave_m": float(vessel["max_wave_m"]),
        "effective_limit_wave_m": round(limit, 2),
        "wave_margin": wave_margin,
        "limit_wind_ms": float(vessel["max_wind_ms"]),
    }


def mean_current(pack: Pack, points: Sequence[Point], start: datetime, end: datetime) -> Point | None:
    """Mean surface current (east, north) in m/s over the window, or None when unavailable."""
    if not pack.has("marine_forecast"):
        return None
    ds = pack.grid("marine_forecast")
    covered, selected = _window(ds, start, end)
    if not covered:
        return None
    us: list[float] = []
    vs: list[float] = []
    for lat, lon in points:
        u = _series(ds, "current_u", selected, lat, lon)
        v = _series(ds, "current_v", selected, lat, lon)
        if u is not None and v is not None and np.isfinite(u).any():
            us.append(float(np.nanmean(u)))
            vs.append(float(np.nanmean(v)))
    return (float(np.mean(us)), float(np.mean(vs))) if us else None
