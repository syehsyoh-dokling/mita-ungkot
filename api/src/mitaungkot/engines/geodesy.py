"""Distance and bearing on the WGS84 ellipsoid (GeographicLib algorithms via pyproj).

The engine itself uses a sphere, which is fast and good to well under 1 % at fishing-trip ranges.
This module is the independent second opinion.
"""

from __future__ import annotations

from collections.abc import Sequence

import pyproj

from ..units import nm_from_m

GEOD = pyproj.Geod(ellps="WGS84")
ENGINE = "pyproj Geod (GeographicLib, WGS84)"
VERSION = pyproj.__version__


def path_length_nm(points: Sequence[tuple[float, float]]) -> float:
    """Length of a polyline of (lat, lon) points in nautical miles."""
    total_m = 0.0
    for (la1, lo1), (la2, lo2) in zip(points[:-1], points[1:], strict=True):
        _, _, dist = GEOD.inv(lo1, la1, lo2, la2)
        total_m += dist
    return nm_from_m(total_m)


def bearing_deg(a: tuple[float, float], b: tuple[float, float]) -> float:
    az, _, _ = GEOD.inv(a[1], a[0], b[1], b[0])
    return float(az % 360.0)
