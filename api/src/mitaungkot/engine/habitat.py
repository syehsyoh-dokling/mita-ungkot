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
#: chlorophyll fronts shallower than this are left out: coastal sediment, not plankton
SHALLOW_CHL_M = 30.0
#: the score is smoothed over about this distance before places are picked; finer detail is below what the data resolve
SMOOTH_KM = 8.0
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
    chl_filled: Array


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
    chl_all = pack.grid("chlorophyll")["chlor_a"]
    chl_seen = _recent_mean(chl_all, days)  # observed pixels only: a cloud gap stays empty
    chl_window = chl_all.mean("time", skipna=True) if "time" in chl_all.dims else chl_all
    chl_da = chl_seen.fillna(chl_window)  # a gap borrows the longer window, and is marked as borrowed
    if pack.has("chlorophyll_month"):  # a week under cloud: the latest monthly composite of the same sensor
        month = pack.grid("chlorophyll_month")["chlor_a"]
        if "time" in month.dims:  # the newest month, older one where the newest has no value
            month = month.isel(time=-1).fillna(month.isel(time=0))
        chl_da = chl_da.fillna(month.interp(lat=chl_da["lat"], lon=chl_da["lon"], method="nearest"))
    chl = chl_da.interp(lat=lats, lon=lons, method="nearest").values
    chl_filled = chl_seen.copy(data=np.where(np.isfinite(chl_seen.values), 0.0, 1.0)).interp(lat=lats, lon=lons, method="nearest").values > 0.5
    # chlorophyll boundaries on observed pixels only (Belkin & O'Reilly 2009, log10 scale), and not over shallow
    # turbid water, where satellite chlorophyll mostly measures sediment
    clat, clon = chl_seen["lat"].values, chl_seen["lon"].values
    shallow = (pack.grid("bathymetry")["elevation"].interp(lat=clat, lon=clon, method="nearest").values > -SHALLOW_CHL_M)
    seen = np.where(shallow, np.nan, chl_seen.values)
    chl_fronts = detect_fronts(np.log10(np.clip(seen, 0.01, None)), clat, clon, min_gradient=0.01)
    chl_front_km = chl_seen.copy(data=chl_fronts.distance_km).interp(lat=lats, lon=lons, method="nearest").values
    elevation = pack.grid("bathymetry")["elevation"].interp(lat=lats, lon=lons, method="nearest").values
    fronts = detect_fronts(sst_da.values, lats, lons)
    fields = Fields(lats, lons, sst_da.values, chl, -elevation, fronts.distance_km, chl_front_km, chl_filled)
    pack.cache[key] = fields
    return fields


def score_species(fields: Fields, profile: dict[str, Any]) -> dict[str, Array]:
    s_sst = trapezoid(fields.sst, *profile["sst_c"])
    s_chl = trapezoid(fields.chl, *profile["chl_mg_m3"])
    s_depth = trapezoid(fields.depth, *profile["depth_m"])
    # full marks only where a temperature boundary and a chlorophyll boundary meet
    s_sst_front = np.exp(-fields.front_km / FRONT_SCALE_KM)
    if np.isfinite(fields.chl_front_km).any():
        s_front = 0.5 * (s_sst_front + np.exp(-np.nan_to_num(fields.chl_front_km, nan=np.inf) / FRONT_SCALE_KM))
    else:  # clouds hid the chlorophyll everywhere this week: temperature boundaries alone
        s_front = s_sst_front
    affinity = float(profile.get("front_affinity", 0.0))
    score = np.cbrt(s_sst * s_chl * s_depth) * (1.0 - affinity * (1.0 - s_front))
    score = np.where(fields.depth > 0, score, np.nan)  # open water only
    return {"score": score, "sst": s_sst, "chl": s_chl, "depth": s_depth, "front": s_front}


def _smooth(score: Array, fields: Fields) -> Array:
    """Mean over about ``SMOOTH_KM``, ignoring land; a place is an area the data can resolve, not a single pixel."""
    from scipy import ndimage

    cell_km = float(abs(fields.lats[1] - fields.lats[0])) * 111.2
    size = max(1, int(round(SMOOTH_KM / max(cell_km, 1e-6))) | 1)
    if size == 1:
        return score
    water = np.isfinite(score)
    total = ndimage.uniform_filter(np.where(water, score, 0.0), size=size, mode="nearest")
    weight = ndimage.uniform_filter(water.astype(float), size=size, mode="nearest")
    return np.where(water & (weight > 0), total / np.maximum(weight, 1e-9), np.nan)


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
    score = _smooth(parts["score"], fields)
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
                    "chl_front_distance_km": round(float(fields.chl_front_km[i, j]), 1) if np.isfinite(fields.chl_front_km[i, j]) else None,
                    "chl_borrowed": bool(fields.chl_filled[i, j]),
                    "area_radius_km": SMOOTH_KM / 2,
                    "sst_score": round(float(parts["sst"][i, j]), 2),
                    "chl_score": round(float(parts["chl"][i, j]), 2),
                    "depth_score": round(float(parts["depth"][i, j]), 2),
                },
            }
        )
        if len(chosen) >= top_k:
            break
    return chosen
