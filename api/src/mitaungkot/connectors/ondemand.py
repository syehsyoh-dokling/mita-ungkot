"""Data for any point in Asia-Pacific, fetched when someone there asks, not stored for the whole ocean.

Covering every coast in advance would exceed the free forecast API's daily quota just keeping it fresh, so a
5 x 5 degree pack is built around the first position that needs one and reused after that. Packs are only
refreshed while somebody is using them.
"""

from __future__ import annotations

import json
import logging
import math
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import numpy as np

from ..config import get_settings
from ..engine.geo import haversine_km
from ..engine.pack import Pack
from . import service
from .builder import build_pack
from .regions import Region

logger = logging.getLogger("mitaungkot.ondemand")

PREFIX = "auto-"
BOX_DEG = 5
MAX_AUTO_PACKS = 30
MAX_BUILDS_PER_DAY = 12
RETRY_AFTER_SEC = 600
MIN_SEA_DEPTH_M = 5
EDGE_MARGIN_DEG = 1.0  # more than the default 100 km radius
HOME_PORT_KM = 25
STALE_AFTER_SEC = 6 * 3600
ACTIVE_FOR_SEC = 24 * 3600

_guard = threading.Lock()
_jobs: dict[str, dict[str, Any]] = {}
_starts: list[float] = []
_refreshing: set[str] = set()
_used: dict[str, float] = {}


def in_coverage(lat: float, lon: float) -> bool:
    """Asia and the Pacific: the Arabian Sea east to the Americas side of the date line."""
    return -50 <= lat <= 60 and (lon >= 30 or lon <= -130)


def region_for(lat: float, lon: float) -> Region:
    south = max(-50, min(60 - BOX_DEG, math.floor(lat - BOX_DEG / 2 + 0.5)))
    west = max(-180, min(180 - BOX_DEG, math.floor(lon - BOX_DEG / 2 + 0.5)))
    name = f"{abs(lat):.0f}°{'N' if lat >= 0 else 'S'} {abs(lon):.0f}°{'E' if lon >= 0 else 'W'}"
    return Region(f"{PREFIX}{south}_{west}", f"Waters around {name}", (west, south, west + BOX_DEG, south + BOX_DEG), "UTC", ())


def serves(pack: Pack, lat: float, lon: float) -> bool:
    """Whether an installed pack covers the surroundings of a point, not merely the point itself."""
    if not pack.contains(lat, lon):
        return False
    west, south, east, north = pack.region["bbox"]
    if min(lat - south, north - lat, lon - west, east - lon) >= EDGE_MARGIN_DEG:
        return True
    return any(float(haversine_km(lat, lon, p["lat"], p["lon"])) <= HOME_PORT_KM for p in pack.region.get("ports", []))


def nearest_sea(pack: Pack, lat: float, lon: float) -> dict[str, float] | None:
    """The closest water deep enough for a small boat, as a starting point where the pack knows no harbour."""
    if not pack.has("bathymetry"):
        return None
    ds = pack.grid("bathymetry")
    lats, lons = ds["lat"].values, ds["lon"].values
    elevation = np.asarray(ds["elevation"].values, dtype=float)
    la, lo = np.meshgrid(lats, lons, indexing="ij")
    km = np.where(elevation <= -MIN_SEA_DEPTH_M, haversine_km(lat, lon, la, lo), np.inf)
    i, j = np.unravel_index(int(np.argmin(km)), km.shape)
    if not np.isfinite(km[i, j]):
        return None
    return {"lat": round(float(lats[i]), 4), "lon": round(float(lons[j]), 4), "km": round(float(km[i, j]), 1)}


def _build(region: Region, on_ready: Callable[[str], None]) -> None:
    settings = get_settings()
    got: dict[str, dict[str, Any]] = {}
    try:
        with service._lock:
            build_pack(region, settings.packs_dir, settings.packs_dir / settings.default_pack, on_layer=lambda n, e: got.__setitem__(n, e))
        service._record_all(region.id, got, f"built on demand from {len(got)} layers")
        on_ready(region.id)
        _jobs.pop(region.id, None)
    except Exception as exc:  # noqa: BLE001 - report to the person waiting; a later request may try again
        logger.warning("on-demand build %s failed: %s", region.id, exc)
        reason = "daily_limit" if any(x in str(exc).lower() for x in ("rate limit", "429", "limit exceeded")) else "no_data_here"
        _jobs[region.id] = {"status": "failed", "reason": reason, "at": time.monotonic()}


def ensure(lat: float, lon: float, on_ready: Callable[[str], None]) -> dict[str, Any]:
    """Make sure a pack around the point exists or is being built. Call again until ``ready``."""
    if not in_coverage(lat, lon):
        return {"status": "unavailable", "reason": "outside_asia_pacific"}
    settings = get_settings()
    region = region_for(lat, lon)
    if (settings.packs_dir / region.id / "manifest.json").is_file():
        return {"status": "ready", "pack": region.id}
    with _guard:
        job = _jobs.get(region.id)
        if job and job["status"] == "building":
            return {"status": "building"}
        now = time.monotonic()
        if job and now - job["at"] < RETRY_AFTER_SEC:
            return {"status": "unavailable", "reason": job["reason"]}
        _starts[:] = [t for t in _starts if now - t < 86400]
        installed = sum(1 for p in settings.packs_dir.glob(f"{PREFIX}*") if (p / "manifest.json").is_file())
        if installed >= MAX_AUTO_PACKS or len(_starts) >= MAX_BUILDS_PER_DAY:
            return {"status": "unavailable", "reason": "daily_limit"}
        _starts.append(now)
        _jobs[region.id] = {"status": "building", "at": now}
    threading.Thread(target=_build, args=(region, on_ready), name=f"build-{region.id}", daemon=True).start()
    return {"status": "building"}


def recently_used() -> set[str]:
    now = time.monotonic()
    return {pack for pack, at in _used.items() if now - at < ACTIVE_FOR_SEC}


def refresh_if_stale(pack_id: str, on_reload: Callable[[str], None]) -> bool:
    """Note that a pack is in use and, when its data is old, renew it in the background."""
    _used[pack_id] = time.monotonic()
    settings = get_settings()
    if settings.refresh_interval_sec <= 0:  # refreshing is switched off (tests, offline use)
        return False
    try:
        manifest = json.loads((settings.packs_dir / pack_id / "manifest.json").read_text(encoding="utf-8"))
        fetched = datetime.strptime(manifest["layers"]["marine_forecast"]["fetched_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
    except (OSError, KeyError, ValueError):
        return False
    with _guard:
        if pack_id in _refreshing or (datetime.now(UTC) - fetched).total_seconds() < STALE_AFTER_SEC:
            return False
        _refreshing.add(pack_id)

    def run() -> None:
        try:
            result = service.refresh(pack_id)
            if any(v["status"] == "ok" for v in result["layers"].values()):
                on_reload(pack_id)
        except Exception:  # noqa: BLE001
            logger.exception("refresh-on-use %s failed", pack_id)
        finally:
            _refreshing.discard(pack_id)

    threading.Thread(target=run, name=f"refresh-{pack_id}", daemon=True).start()
    return True
