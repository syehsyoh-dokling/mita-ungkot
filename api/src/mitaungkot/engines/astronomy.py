"""Sunrise, sunset and moon illumination from the JPL DE421 ephemeris (Skyfield).

The ephemeris kernel (17 MB) is fetched once from NASA NAIF into ``MITA_EPHEMERIS_DIR``. When it cannot
be fetched the check reports "unavailable"; it never passes silently.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from functools import lru_cache
from typing import Any
from zoneinfo import ZoneInfo

import skyfield
from skyfield import almanac
from skyfield.api import Loader, wgs84

from ..config import get_settings

ENGINE = "Skyfield + JPL DE421"
VERSION = skyfield.__version__


@lru_cache
def _kit() -> tuple[Any, Any]:
    directory = get_settings().ephemeris_dir
    directory.mkdir(parents=True, exist_ok=True)
    loader = Loader(str(directory), verbose=False)
    return loader.timescale(), loader("de421.bsp")


def available() -> bool:
    try:
        _kit()
    except Exception:  # noqa: BLE001 - offline, read-only disk, anything: the check is then unavailable
        return False
    return True


def sun_times(lat: float, lon: float, when: datetime, tz: str) -> dict[str, str | None]:
    """Local sunrise and sunset ("YYYY-MM-DD HH:MM") on the local calendar day of ``when``."""
    ts, eph = _kit()
    zone = ZoneInfo(tz)
    day = when.astimezone(zone).date()
    start = datetime(day.year, day.month, day.day, tzinfo=zone)
    times, events = almanac.find_discrete(
        ts.from_datetime(start), ts.from_datetime(start + timedelta(days=1)), almanac.sunrise_sunset(eph, wgs84.latlon(lat, lon))
    )
    out: dict[str, str | None] = {"sunrise": None, "sunset": None}
    for t, rising in zip(times, events, strict=True):
        out["sunrise" if rising else "sunset"] = t.astimezone(zone).strftime("%Y-%m-%d %H:%M")
    return out


def moon_illumination(when: datetime, tz: str) -> float:
    """Illuminated fraction of the moon at local noon of the day of ``when``."""
    ts, eph = _kit()
    zone = ZoneInfo(tz)
    day = when.astimezone(zone).date()
    noon = datetime(day.year, day.month, day.day, 12, tzinfo=zone)
    return float(almanac.fraction_illuminated(eph, "moon", ts.from_datetime(noon)))
