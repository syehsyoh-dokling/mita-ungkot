"""Habitat suitability scoring and candidate-zone selection.

The score says how well recent water matches a species' preferred envelope. It is a habitat
match between 0 and 1, NOT a probability that fish are present.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import xarray as xr
from numpy.typing import NDArray

from .fronts import detect_fronts
from .geo import NM_KM, haversine_km
from .pack import Pack

FRONT_SCALE_KM = 15.0
Array = NDArray[np.float64]


@dataclass(frozen=True)
class Fields:
    """Everything the scorer needs, on the SST grid."""

    lats: Array
    lons: Array
    sst: Array
    chl: Array
    depth: Array
    front_km: Array
    chl_front_km: Array


def trapezoid(x: Any, a: float, b: float, c: float, d: float) -> Array:
    """Membership 0 below ``a``, rising to 1 at ``b``, flat to ``c``, falling to 0 at ``d``."""
    x = np.asarray(x, dtype=float)
    rise = np.clip((x - a) / max(b - a, 1e-9), 0.0, 1.0)
    fall = np.clip((d - x) / max(d - c, 1e-9), 0.0, 1.0)
    return np.where(np.isfinite(x), np.minimum(rise, fall), np.nan)


def _recent_mean(da: xr.DataArray, days: int) -> xr.DataArray:
    if "time" not in da.dims:
        return da
    return da.isel(time=slice(-days, None)).mean("time", skipna=True)


def habitat_fields(pack: Pack, days: int = 3) -> Fields:
    key = ("habitat_fields", days)
    if key in pack.cache:
        return pack.cache[key]
    sst_da = _recent_mean(pack.grid("sst")["sst"], days)
    lats, lons = sst_da["lat"].values, sst_da["lon"].values
    chl_da = _recent_mean(pack.grid("chlorophyll")["chlor_a"], days)
    chl = chl_da.interp(lat=lats, lon=lons, method="nearest").values
    # chlorophyll boundaries, found on the data's own grid: a tenfold change every 100 km or sharper, strongest tenth
    chl_fronts = detect_fronts(np.log10(np.clip(chl_da.values, 0.01, None)), chl_da["lat"].values, chl_da["lon"].values, min_gradient=0.01)
    chl_front_km = chl_da.copy(data=chl_fronts.distance_km).interp(lat=lats, lon=lons, method="nearest").values
    elevation = pack.grid("bathymetry")["elevation"].interp(lat=lats, lon=lons, method="nearest").values
    fronts = detect_fronts(sst_da.values, lats, lons)
    fields = Fields(lats, lons, sst_da.values, chl, -elevation, fronts.distance_km, chl_front_km)
    pack.cache[key] = fields
    return fields


def score_species(fields: Fields, profile: dict[str, Any]) -> dict[str, Array]:
    s_sst = trapezoid(fields.sst, *profile["sst_c"])
    s_chl = trapezoid(fields.chl, *profile["chl_mg_m3"])
    s_depth = trapezoid(fields.depth, *profile["depth_m"])
    # full marks only where a temperature boundary and a chlorophyll boundary meet
    s_front = 0.5 * (np.exp(-fields.front_km / FRONT_SCALE_KM) + np.exp(-np.nan_to_num(fields.chl_front_km, nan=np.inf) / FRONT_SCALE_KM))
    affinity = float(profile.get("front_affinity", 0.0))
    score = np.cbrt(s_sst * s_chl * s_depth) * (1.0 - affinity * (1.0 - s_front))
    score = np.where(fields.depth > 0, score, np.nan)  # open water only
    return {"score": score, "sst": s_sst, "chl": s_chl, "depth": s_depth, "front": s_front}


def find_zones(
    fields: Fields,
    profile: dict[str, Any],
    origin: tuple[float, float],
    max_range_nm: float,
    top_k: int = 3,
    min_score: float = 0.5,
    min_separation_nm: float = 10.0,
) -> list[dict[str, Any]]:
    """Best cells for a species within range of ``origin``, spaced apart from each other."""
    parts = score_species(fields, profile)
    score = parts["score"]
    glon, glat = np.meshgrid(fields.lons, fields.lats)
    dist_nm = haversine_km(origin[0], origin[1], glat, glon) / NM_KM
    ok = np.isfinite(score) & (score >= min_score) & (dist_nm <= max_range_nm)
    ii, jj = np.nonzero(ok)
    if len(ii) == 0:
        return []
    order = np.lexsort((dist_nm[ii, jj], -np.round(score[ii, jj], 3)))  # best score, then nearest
    chosen: list[dict[str, Any]] = []
    for k in order:
        i, j = int(ii[k]), int(jj[k])
        lat, lon = float(fields.lats[i]), float(fields.lons[j])
        if any(float(haversine_km(lat, lon, c["lat"], c["lon"])) / NM_KM < min_separation_nm for c in chosen):
            continue
        chosen.append(
            {
                "lat": round(lat, 4),
                "lon": round(lon, 4),
                "habitat_score": round(float(score[i, j]), 3),
                "straight_distance_nm": round(float(dist_nm[i, j]), 1),
                "drivers": {
                    "sst_c": round(float(fields.sst[i, j]), 2),
                    "chl_mg_m3": round(float(fields.chl[i, j]), 3),
                    "depth_m": round(float(fields.depth[i, j])),
                    "front_distance_km": round(float(fields.front_km[i, j]), 1),
                    "chl_front_distance_km": round(float(fields.chl_front_km[i, j]), 1),
                    "sst_score": round(float(parts["sst"][i, j]), 2),
                    "chl_score": round(float(parts["chl"][i, j]), 2),
                    "depth_score": round(float(parts["depth"][i, j]), 2),
                },
            }
        )
        if len(chosen) >= top_k:
            break
    return chosen
