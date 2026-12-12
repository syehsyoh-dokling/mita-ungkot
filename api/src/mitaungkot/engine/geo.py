"""Spherical-earth geodesy helpers (well under 1% error at fishing-trip ranges)."""

from __future__ import annotations

import numpy as np
from numpy.typing import ArrayLike, NDArray

EARTH_KM = 6371.0088
NM_KM = 1.852
KM_PER_DEG = 111.195
MS_TO_KN = 1.943844


def haversine_km(lat1: ArrayLike, lon1: ArrayLike, lat2: ArrayLike, lon2: ArrayLike) -> NDArray[np.float64]:
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dlmb = np.radians(np.asarray(lon2, dtype=float) - np.asarray(lon1, dtype=float))
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlmb / 2) ** 2
    return 2 * EARTH_KM * np.arcsin(np.sqrt(np.clip(a, 0.0, 1.0)))


def bearing_deg(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dlmb = np.radians(lon2 - lon1)
    y = np.sin(dlmb) * np.cos(p2)
    x = np.cos(p1) * np.sin(p2) - np.sin(p1) * np.cos(p2) * np.cos(dlmb)
    return float((np.degrees(np.arctan2(y, x)) + 360.0) % 360.0)


def nearest_index(axis: ArrayLike, value: float) -> int:
    return int(np.abs(np.asarray(axis) - value).argmin())


def nearest_valid_index(
    valid: NDArray[np.bool_], lats: ArrayLike, lons: ArrayLike, lat: float, lon: float, max_km: float | None = None
) -> tuple[int, int] | None:
    """Index (i, j) of the closest True cell of ``valid`` within ``max_km``, or None."""
    if not valid.any():
        return None
    ii, jj = np.nonzero(valid)
    dist = haversine_km(lat, lon, np.asarray(lats)[ii], np.asarray(lons)[jj])
    k = int(dist.argmin())
    if max_km is not None and dist[k] > max_km:
        return None
    return int(ii[k]), int(jj[k])
