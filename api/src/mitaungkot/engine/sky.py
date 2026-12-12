"""Moon and daylight at the fishing spot, computed locally (no data needed)."""

from __future__ import annotations

import math
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

from astral import Observer, moon
from astral.sun import sun

SYNODIC_DAYS = 29.53
ASTRAL_CYCLE = 27.99  # astral reports moon phase on a 0..27.99 scale


def sky(lat: float, lon: float, when: datetime, tz: str = "UTC") -> dict[str, Any]:
    """Moon age/illumination plus sunrise and sunset on the local calendar day of the spot."""
    zone = ZoneInfo(tz)
    local = when.astimezone(zone)
    age = float(moon.phase(local.date()))
    illumination = (1 - math.cos(2 * math.pi * age / ASTRAL_CYCLE)) / 2
    out: dict[str, Any] = {
        "moon_age_days": round(age * SYNODIC_DAYS / ASTRAL_CYCLE, 1),
        "moon_illumination": round(illumination, 2),
        "dark_night": illumination < 0.35,
        "timezone": tz,
    }
    try:
        times = sun(Observer(latitude=lat, longitude=lon), date=local.date(), tzinfo=zone)
        out["sunrise_local"] = times["sunrise"].strftime("%Y-%m-%d %H:%M")
        out["sunset_local"] = times["sunset"].strftime("%Y-%m-%d %H:%M")
    except ValueError:  # polar day or night
        out["sunrise_local"] = out["sunset_local"] = None
    return out
