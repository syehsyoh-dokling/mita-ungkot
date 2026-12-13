"""Every sea and weather figure the data pack holds, for one landing site and the water around it.

The fisher's "how is the sea" screen: hourly forecast at the start (waves with direction and period, wind and
gusts, surface current, rain, thunderstorms), daily highs, the worst of each figure anywhere within the radius
with where it is, and the latest satellite observation (sea temperature, chlorophyll-a, sea level). Nothing here
decides a trip; the advice does that.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import numpy as np

from ..engine.geo import haversine_km, nearest_valid_index
from ..engine.pack import Pack
from .outlook import THUNDER_CODE, local_zone

MAX_SNAP_KM = 80.0
#: hourly rows are thinned to every few hours so a week fits a phone screen and a slow link
STEP_HOURS = 3
FORECAST = ("wave_height", "wave_direction", "wave_period", "wind_speed", "wind_direction", "wind_gust", "rain", "weather_code")


def _bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    y = np.sin(np.radians(lon2 - lon1)) * np.cos(np.radians(lat2))
    x = np.cos(np.radians(lat1)) * np.sin(np.radians(lat2)) - np.sin(np.radians(lat1)) * np.cos(np.radians(lat2)) * np.cos(np.radians(lon2 - lon1))
    return float((np.degrees(np.arctan2(y, x)) + 360) % 360)


def _r(v: Any, digits: int = 1) -> float | None:
    return None if v is None or not np.isfinite(v) else round(float(v), digits)


def _observed(pack: Pack, layer: str, var: str, lat: float, lon: float, now: datetime) -> dict[str, Any] | None:
    """Latest valid satellite value near the point, with its date and age."""
    if not pack.has(layer):
        return None
    ds = pack.grid(layer)
    if var not in ds:
        return None
    data = ds[var].values
    for k in range(data.shape[0] - 1, -1, -1):
        idx = nearest_valid_index(np.isfinite(data[k]), ds["lat"].values, ds["lon"].values, lat, lon, 60.0)
        if idx is not None:
            when = ds["time"].values[k].astype("datetime64[s]").astype(datetime).replace(tzinfo=UTC)
            return {"value": _r(data[k][idx], 2), "time": when.isoformat(), "age_days": round((now - when).total_seconds() / 86400, 1)}
    return None


def build_conditions(pack: Pack, lat: float, lon: float, radius_km: float, now: datetime) -> dict[str, Any]:
    zone = local_zone(pack, lon)
    out: dict[str, Any] = {"pack": pack.id, "timezone": str(pack.region.get("timezone", "UTC")), "origin": {"lat": lat, "lon": lon}, "radius_km": radius_km,
                           "generated_at": now.astimezone(UTC).isoformat(), "hours": [], "days": [], "observed": {}}
    out["observed"] = {
        "sst_c": _observed(pack, "sst", "sst", lat, lon, now),
        "chlorophyll_mg_m3": _observed(pack, "chlorophyll", "chlor_a", lat, lon, now),
        "sea_level_m": _observed(pack, "sea_level_currents", "sla", lat, lon, now),
    }
    if not pack.has("marine_forecast"):
        return out
    ds = pack.grid("marine_forecast")
    lats, lons = ds["lat"].values, ds["lon"].values
    times = ds["time"].values.astype("datetime64[s]")
    start = np.datetime64((now - timedelta(hours=1)).astimezone(UTC).replace(tzinfo=None), "s")
    keep = times >= start
    waves = ds["wave_height"].values if "wave_height" in ds else None
    sea_cell = nearest_valid_index(np.isfinite(waves).any(axis=0), lats, lons, lat, lon, MAX_SNAP_KM) if waves is not None else None
    any_var = next((ds[v].values for v in ("wind_speed", "rain") if v in ds), None)
    air_cell = nearest_valid_index(np.isfinite(any_var).any(axis=0), lats, lons, lat, lon, MAX_SNAP_KM) if any_var is not None else None

    def at(var: str, k: int) -> float | None:
        if var not in ds:
            return None
        cell = sea_cell if var.startswith(("wave", "current")) else air_cell
        return None if cell is None else _r(ds[var].values[k][cell], 2)

    def current(k: int, cell: tuple[int, int] | None) -> tuple[float | None, float | None]:
        if cell is None or "current_u" not in ds:
            return None, None
        u, v = float(ds["current_u"].values[k][cell]), float(ds["current_v"].values[k][cell])
        if not (np.isfinite(u) and np.isfinite(v)):
            return None, None
        return round(float(np.hypot(u, v)), 2), round(float((np.degrees(np.arctan2(u, v)) + 360) % 360))  # toward

    for k in np.flatnonzero(keep):
        t = times[k].astype(datetime).replace(tzinfo=UTC)
        if t.hour % STEP_HOURS:
            continue
        speed, heading = current(k, sea_cell)
        out["hours"].append({
            "time": t.astimezone(zone).isoformat(), **{v: at(v, k) for v in FORECAST},
            "current_ms": speed, "current_toward": heading,
        })

    # the whole area within the radius: the worst of each figure per local day, and where it is
    dist = np.asarray(haversine_km(lat, lon, lats[:, None], lons[None, :]))
    inside = dist <= radius_km
    speed_all = np.hypot(ds["current_u"].values, ds["current_v"].values) if "current_u" in ds else None
    today = now.astimezone(zone).date()
    for offset in range(7):
        day = today + timedelta(days=offset)
        lo = datetime(day.year, day.month, day.day, tzinfo=zone).astimezone(UTC).replace(tzinfo=None)
        sel = (times >= np.datetime64(lo, "s")) & (times < np.datetime64(lo + timedelta(days=1), "s"))
        if sel.sum() < 6:
            continue
        entry: dict[str, Any] = {"date": day.isoformat(), "here": {}, "area": {}}
        for name, values, how in (
            ("wave_height", waves, np.nanmax), ("wind_speed", ds["wind_speed"].values if "wind_speed" in ds else None, np.nanmax),
            ("wind_gust", ds["wind_gust"].values if "wind_gust" in ds else None, np.nanmax), ("current_ms", speed_all, np.nanmax),
            ("rain", ds["rain"].values if "rain" in ds else None, np.nansum), ("weather_code", ds["weather_code"].values if "weather_code" in ds else None, np.nanmax),
        ):
            if values is None:
                continue
            with np.errstate(all="ignore"), __import__("warnings").catch_warnings():
                __import__("warnings").simplefilter("ignore")
                per_cell = how(values[sel], axis=0)
            cell = sea_cell if name in ("wave_height", "current_ms") else air_cell
            entry["here"][name] = None if cell is None else _r(per_cell[cell], 2)
            area = np.where(inside & np.isfinite(per_cell), per_cell, np.nan)
            if np.isfinite(area).any():
                i, j = np.unravel_index(np.nanargmax(area), area.shape)
                entry["area"][name] = {"value": _r(area[i, j], 2), "lat": float(lats[i]), "lon": float(lons[j]),
                                       "km": round(float(dist[i, j]), 1), "bearing": round(_bearing(lat, lon, float(lats[i]), float(lons[j])))}
        codes = ds["weather_code"].values[sel] if "weather_code" in ds else None
        if codes is not None:
            entry["thunder_here"] = bool(air_cell is not None and np.nanmax(codes[:, air_cell[0], air_cell[1]]) >= THUNDER_CODE)
            entry["thunder_cells"] = int(((np.nanmax(np.where(np.isfinite(codes), codes, 0), axis=0) >= THUNDER_CODE) & inside).sum())
        out["days"].append(entry)
    return out
