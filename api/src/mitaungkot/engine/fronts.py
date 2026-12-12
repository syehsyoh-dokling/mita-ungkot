"""Thermal-front detection from a sea-surface-temperature field.

Gradient based, in the spirit of Belkin and O'Reilly (2009): fill gaps, median smooth, take the
gradient magnitude in degC per km and keep the strongest cells of the scene.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray
from scipy import ndimage

from .geo import KM_PER_DEG


@dataclass(frozen=True)
class Fronts:
    gradient: NDArray[np.float64]
    mask: NDArray[np.bool_]
    distance_km: NDArray[np.float64]
    threshold: float


def _fill_gaps(field: NDArray[np.float64], passes: int = 3) -> NDArray[np.float64]:
    out = field.copy()
    for _ in range(passes):
        valid = np.isfinite(out)
        if valid.all():
            break
        total = ndimage.uniform_filter(np.where(valid, out, 0.0), size=3, mode="nearest")
        weight = ndimage.uniform_filter(valid.astype(float), size=3, mode="nearest")
        fill = np.where(weight > 0, total / np.maximum(weight, 1e-9), np.nan)
        out = np.where(valid, out, fill)
    return out


def gradient_magnitude(sst: NDArray[np.float64], lats: NDArray[np.float64], lons: NDArray[np.float64]) -> NDArray[np.float64]:
    valid = np.isfinite(sst)
    smooth = ndimage.median_filter(np.nan_to_num(_fill_gaps(sst), nan=0.0), size=3, mode="nearest")
    dy_km = np.gradient(lats) * KM_PER_DEG
    dx_km = np.gradient(lons)[None, :] * KM_PER_DEG * np.cos(np.radians(lats))[:, None]
    gy = np.gradient(smooth, axis=0) / dy_km[:, None]
    gx = np.gradient(smooth, axis=1) / dx_km
    interior = ndimage.binary_erosion(valid, structure=np.ones((3, 3)), border_value=1)
    return np.where(interior, np.hypot(gx, gy), np.nan)


def detect_fronts(
    sst: NDArray[np.float64],
    lats: NDArray[np.float64],
    lons: NDArray[np.float64],
    min_gradient: float = 0.02,
    percentile: float = 90.0,
) -> Fronts:
    """A cell is a front when its gradient is >= ``min_gradient`` degC/km and in the top decile."""
    lats, lons = np.asarray(lats, float), np.asarray(lons, float)
    mag = gradient_magnitude(np.asarray(sst, float), lats, lons)
    threshold = max(min_gradient, float(np.nanpercentile(mag, percentile))) if np.isfinite(mag).any() else min_gradient
    mask = np.nan_to_num(mag, nan=0.0) >= threshold
    if mask.any():
        dy = float(np.abs(np.gradient(lats)).mean() * KM_PER_DEG)
        dx = float(np.abs(np.gradient(lons)).mean() * KM_PER_DEG * np.cos(np.radians(lats.mean())))
        distance = ndimage.distance_transform_edt(~mask, sampling=(dy, dx))
    else:
        distance = np.full(mask.shape, np.inf)
    return Fronts(mag, mask, distance, threshold)
