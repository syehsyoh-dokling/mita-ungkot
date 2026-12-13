"""Which fish were reported caught near a place in this calendar month, from the pack's seasonal table (IOTC).

The table counts reported catch by industrial and semi-industrial fleets in 1-degree cells, so it says where
those fleets found a species, not where small boats will. Rates are shrunk toward even odds with a Beta(1, 1)
prior, (caught + 1) / (fished + 2), so a cell fished in one or two years cannot claim certainty.
"""

from __future__ import annotations

from typing import Any

from .geo import haversine_km
from .pack import Pack

RADIUS_KM = 80.0  # the 1-degree cell around a place, and its neighbours' centres when close
NEUTRAL = 0.5


def _table(pack: Pack) -> dict[str, Any] | None:
    key = ("seasonal_catch",)
    if key not in pack.cache:
        try:
            pack.cache[key] = pack.reference("seasonal_catch.json")
        except (FileNotFoundError, KeyError):
            pack.cache[key] = None
    return pack.cache[key]


def rates(pack: Pack, lat: float, lon: float, month: int) -> dict[str, Any] | None:
    """Shrunk catch rate per species near (lat, lon) this month; None when the pack has no table or no cell nearby."""
    table = _table(pack)
    if not table:
        return None
    near = [c for c in table["cells"] if c["month"] == month and float(haversine_km(lat, lon, c["lat"], c["lon"])) <= RADIUS_KM]
    if not near:
        return None
    fished = sum(c["years"] for c in near)
    out = {name: round((sum(c["rate"][name] * c["years"] for c in near) + 1) / (fished + 2), 2) for name in table["species"]}
    return {"rates": out, "fished_years": fished, "cells": len(near), "years": table["years"], "source": table["source"]}


def rate_for(pack: Pack, lat: float, lon: float, month: int, species: str) -> float | None:
    found = rates(pack, lat, lon, month)
    if found is None:
        return None
    return found["rates"].get(species, NEUTRAL)
