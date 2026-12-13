"""Which fish were caught near here in this calendar month, from the pack's seasonal catch table (IOTC)."""

from __future__ import annotations

from typing import Any

import numpy as np

from .geo import haversine_km
from .pack import Pack

RADIUS_KM = 150.0


def rates(pack: Pack, lat: float, lon: float, month: int) -> dict[str, Any] | None:
    """Share of fished years in which each species was caught this month within ``RADIUS_KM``.

    None when the pack has no table (coasts outside the Indian Ocean) or no cell nearby was fished in that month.
    """
    key = ("seasonal_catch",)
    if key not in pack.cache:
        try:
            pack.cache[key] = pack.reference("seasonal_catch.json")
        except (FileNotFoundError, KeyError):
            pack.cache[key] = None
    table = pack.cache[key]
    if not table:
        return None
    near = [c for c in table["cells"] if c["month"] == month and float(haversine_km(lat, lon, c["lat"], c["lon"])) <= RADIUS_KM]
    if not near:
        return None
    weights = np.array([c["years"] for c in near], dtype=float)
    out = {name: round(float(np.average([c["rate"][name] for c in near], weights=weights)), 2) for name in table["species"]}
    return {"rates": out, "fished_years": int(max(c["years"] for c in near)), "cells": len(near),
            "years": table["years"], "source": table["source"]}
