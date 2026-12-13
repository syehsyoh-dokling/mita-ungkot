"""Tropical cyclones active right now, from the GDACS public feed (European Union, CC BY 4.0).

The waves along a short route can still look calm while a storm is a few hundred kilometres away and coming.
So a live storm within ``storm_radius_km`` stops a trip on its own. When the feed cannot be read the answer
says so in its trace; it is never reported as "no storm".
"""

from __future__ import annotations

import logging
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

from ..config import get_settings
from ..engine.geo import haversine_km

log = logging.getLogger(__name__)

NS = {"gdacs": "http://www.gdacs.org", "geo": "http://www.w3.org/2003/01/geo/wgs84_pos#"}
CACHE_SEC, RETRY_SEC, TIMEOUT_SEC = 1800, 300, 8.0
#: a storm whose position is older than this has ended or stopped being tracked
MAX_AGE = timedelta(hours=36)

_cache: dict[str, tuple[float, list[dict[str, Any]] | None]] = {}


def parse(xml: str, now: datetime) -> list[dict[str, Any]]:
    """Current storms in a GDACS RSS document."""
    storms = []
    for item in ET.fromstring(xml.lstrip("﻿")).iter("item"):
        if item.findtext("gdacs:eventtype", "", NS) != "TC" or item.findtext("gdacs:iscurrent", "", NS) != "true":
            continue
        lat, lon = item.findtext("geo:Point/geo:lat", None, NS), item.findtext("geo:Point/geo:long", None, NS)
        seen = item.findtext("gdacs:todate", None, NS)
        if lat is None or lon is None or seen is None or now - parsedate_to_datetime(seen) > MAX_AGE:
            continue
        storms.append({"name": item.findtext("gdacs:eventname", "?", NS), "lat": float(lat), "lon": float(lon), "seen": seen})
    return storms


def current(url: str, now: datetime) -> list[dict[str, Any]] | None:
    """Storms from the feed, cached. None when the feed cannot be read."""
    at, storms = _cache.get(url, (0.0, None))
    if time.monotonic() - at < (CACHE_SEC if storms is not None else RETRY_SEC) and at:
        return storms
    try:
        response = httpx.get(url, timeout=TIMEOUT_SEC, follow_redirects=True, headers={"User-Agent": "MitaUngkot/1.0"})
        response.raise_for_status()
        storms = parse(response.content.decode("utf-8-sig"), now)
    except (httpx.HTTPError, ET.ParseError, ValueError, TypeError) as exc:
        log.warning("cyclone feed unavailable: %s", exc)
        storms = None
    _cache[url] = (time.monotonic(), storms)
    return storms


def nearby(lat: float, lon: float, now: datetime) -> dict[str, Any]:
    """``status`` is "storm", "clear", "unavailable" or "off" (switched off, or a question about another day)."""
    settings = get_settings()
    if not settings.storm_feed_url or abs(datetime.now(UTC) - now) > timedelta(days=1):
        return {"status": "off"}
    storms = current(settings.storm_feed_url, now)
    if storms is None:
        return {"status": "unavailable"}
    close = sorted((float(haversine_km(lat, lon, s["lat"], s["lon"])), s["name"]) for s in storms)
    if close and close[0][0] <= settings.storm_radius_km:
        return {"status": "storm", "name": close[0][1], "distance_km": round(close[0][0])}
    return {"status": "clear"}
