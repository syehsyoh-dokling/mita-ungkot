"""A long-history reference ("what is normal here, this week") built from free public archives.

Only the variables the engines use are copied, only for the pack's bounding box, at 0.25 degrees (a 4 km chlorophyll grid
is thinned to match). Two layers:

* **raw**: one compressed NetCDF per variable and year under ``baseline_dir`` (re-downloadable, safe to lose);
* **statistics**: per cell and per week of the year, the mean, standard deviation, 10/50/90th percentiles and the sample
  count, stored in the database. This is what calculations read, in microseconds, with no network.

Every statistic is computed from the raw years by this module, so a fix never needs a new download. Weeks are smoothed
over the neighbouring weeks (a +/-1 week window, circular) so each estimate has enough years behind it.
Chlorophyll is skewed, so its statistics are on log10 values (``log10: true`` in the metadata).
"""

from __future__ import annotations

import asyncio
import functools
import hashlib
import io
import logging
import tempfile
import threading
import time
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import httpx
import numpy as np
import xarray as xr
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import Settings, get_settings
from .connectors.erddap import ERDDAP, ConnectorError
from .db import BaselineMeta, BaselineStat, session_scope

log = logging.getLogger("mitaungkot.baseline")
WEEKS = 52
STRIDE_DEG = 0.25
_lock = threading.Lock()
status: dict[str, Any] = {"running": False, "pack": None, "variable": None, "done": [], "errors": []}


@dataclass(frozen=True)
class Segment:
    dataset: str
    start: date
    end: date | None = None  # None = open-ended


@dataclass(frozen=True)
class BaselineSpec:
    key: str
    src_var: str
    units: str
    long_name: str
    segments: tuple[Segment, ...]
    provider: str
    license: str
    extra_dims: str = ""  # e.g. a fixed depth index the dataset carries
    stride: int = 1
    log10: bool = False
    om_api: str = ""  # Open-Meteo history endpoint, for variables with no gridded ERDDAP archive
    om_var: str = ""
    step: float = 0.0  # grid step in degrees for point-sampled sources (they are fetched point by point)


SPECS: dict[str, BaselineSpec] = {
    "sst": BaselineSpec(
        "sst", "sst", "degree_C", "Sea surface temperature, daily OI AVHRR-only v2.1",
        (Segment("ncdcOisst21Agg_LonPM180", date(1981, 9, 1)),),
        "NOAA NCEI OISST v2.1, served by NOAA CoastWatch", "NOAA public data, free to use and redistribute", extra_dims="[(0.0):1:(0.0)]",
    ),
    "chlorophyll": BaselineSpec(
        "chlorophyll", "chlorophyll", "mg m-3", "Chlorophyll-a, Aqua MODIS 8-day composite (log10 statistics)",
        (Segment("erdMH1chla8day", date(2003, 1, 5), date(2022, 3, 1)), Segment("erdMH1chla8day_R2022NRT", date(2022, 3, 2))),
        "NASA OBPG Aqua MODIS, served by NOAA CoastWatch", "NASA data policy, free to use and redistribute", stride=6, log10=True,
    ),
    "sea_level": BaselineSpec(
        "sea_level", "sla", "m", "Sea level anomaly from altimetry (only from 2017 in this source)",
        (Segment("nesdisSSH1day", date(2017, 2, 13)),),
        "NOAA CoastWatch / NESDIS STAR", "NOAA public data, free to use and redistribute",
    ),
    "wind": BaselineSpec(
        "wind", "", "m s-1", "Daily maximum 10 m wind speed, ERA5 reanalysis via Open-Meteo (1 degree grid)",
        (Segment("open-meteo-archive", date(1990, 1, 1)),),
        "Copernicus ERA5 reanalysis, served by Open-Meteo", "Open-Meteo free tier for non-commercial use (CC BY 4.0 data); attribution required",
        om_api="https://archive-api.open-meteo.com/v1/archive", om_var="wind_speed_10m_max", step=1.0,
    ),
    "rain": BaselineSpec(
        "rain", "", "mm", "Daily precipitation, ERA5 reanalysis via Open-Meteo (1 degree grid)",
        (Segment("open-meteo-archive", date(1990, 1, 1)),),
        "Copernicus ERA5 reanalysis, served by Open-Meteo", "Open-Meteo free tier for non-commercial use (CC BY 4.0 data); attribution required",
        om_api="https://archive-api.open-meteo.com/v1/archive", om_var="precipitation_sum", step=1.0,
    ),
    "wave_height": BaselineSpec(
        "wave_height", "", "m", "Daily maximum significant wave height, ocean model reanalysis via Open-Meteo (1 degree grid, sea points only)",
        (Segment("open-meteo-marine", date(1990, 1, 1)),),
        "Open-Meteo marine archive (ECMWF wave reanalysis)", "Open-Meteo free tier for non-commercial use (CC BY 4.0 data); attribution required",
        om_api="https://marine-api.open-meteo.com/v1/marine", om_var="wave_height_max", step=1.0,
    ),
}


# --------------------------------------------------------------------------- paths
def baseline_dir(settings: Settings | None = None) -> Path:
    settings = settings or get_settings()
    return settings.baseline_dir or settings.packs_dir.parent / "baseline"


def _bbox(pack_id: str, settings: Settings) -> list[float]:
    import json

    manifest = json.loads((settings.packs_dir / pack_id / "manifest.json").read_text(encoding="utf-8"))
    bbox = manifest["region"]["bbox"]
    return [float(x) for x in bbox]


# --------------------------------------------------------------------------- download
def _query(spec: BaselineSpec, seg: Segment, t0: date, t1: date, bbox: list[float], flip: bool) -> str:
    west, south, east, north = bbox
    s = spec.stride
    lat = f"[({north}):{s}:({south})]" if flip else f"[({south}):{s}:({north})]"
    lon = f"[({west}):{s}:({east})]"
    end = "last" if t1 >= date.today() - timedelta(days=1) else f"({t1.isoformat()})"  # the newest day a dataset holds lags today
    return f"{spec.src_var}[({t0.isoformat()}):1:{end}]{spec.extra_dims}{lat}{lon}"


def fetch_openmeteo(client: httpx.Client, spec: BaselineSpec, t0: date, t1: date, bbox: list[float]) -> xr.DataArray:
    """Daily values on a coarse lat/lon grid, one batched request per few points. Sea-only variables are NaN on land."""
    west, south, east, north = bbox
    lats = np.arange(south, north + 1e-9, spec.step)
    lons = np.arange(west, east + 1e-9, spec.step)
    points = [(float(la), float(lo)) for la in lats for lo in lons]
    days = np.arange(t0.isoformat(), (np.datetime64(t1.isoformat()) + 1), dtype="datetime64[D]").astype("datetime64[ns]")
    data = np.full((len(days), len(lats), len(lons)), np.nan, dtype="float32")
    batch = 16
    for b in range(0, len(points), batch):
        chunk = points[b : b + batch]
        params = {
            "latitude": ",".join(f"{la:.3f}" for la, _ in chunk), "longitude": ",".join(f"{lo:.3f}" for _, lo in chunk),
            "start_date": t0.isoformat(), "end_date": t1.isoformat(), "daily": spec.om_var, "timezone": "UTC", "wind_speed_unit": "ms",
        }
        body: Any = None
        for attempt in range(6):
            try:
                res = client.get(spec.om_api, params=params)
            except httpx.HTTPError as exc:
                last = f"could not reach Open-Meteo: {exc}"
                time.sleep(5)
                continue
            if res.status_code == 200:
                body = res.json()
                break
            last = f"HTTP {res.status_code} from Open-Meteo: {res.text[:120]}"
            time.sleep(20 * (attempt + 1) if res.status_code == 429 else 5)
        if body is None:
            raise ConnectorError(last if "last" in locals() else "Open-Meteo gave no answer")
        for k, item in enumerate(body if isinstance(body, list) else [body]):
            la, lo = chunk[k]
            values = item["daily"][spec.om_var]
            arr = np.array([np.nan if v is None else v for v in values], dtype="float32")
            data[: len(arr), int(round((la - south) / spec.step)), int(round((lo - west) / spec.step))] = arr[: len(days)]
        time.sleep(0.5)
    return xr.DataArray(data, coords={"time": days, "lat": lats, "lon": lons}, dims=("time", "lat", "lon"))


def fetch_range(client: httpx.Client, spec: BaselineSpec, seg: Segment, t0: date, t1: date, bbox: list[float]) -> xr.DataArray:
    if spec.om_api:
        return fetch_openmeteo(client, spec, t0, t1, bbox)
    last = "no attempt"
    for flip in (False, True):
        url = f"{ERDDAP}/{seg.dataset}.nc?{_query(spec, seg, t0, t1, bbox, flip)}"
        for _ in range(3):
            try:
                res = client.get(url)
            except httpx.HTTPError as exc:
                last = f"could not reach ERDDAP: {exc}"
                continue
            if res.status_code == 200:
                return _read(res.content, spec)
            last = f"HTTP {res.status_code} from {seg.dataset}"
            if res.status_code in (400, 404):
                break
    raise ConnectorError(last)


def _read(raw: bytes, spec: BaselineSpec) -> xr.DataArray:
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "x.nc"
        path.write_bytes(raw)
        with xr.open_dataset(path) as ds:
            da = ds[spec.src_var].load()
    for extra in ("zlev", "altitude", "depth"):
        if extra in da.dims:
            da = da.isel({extra: 0}, drop=True)
    da = da.rename({"latitude": "lat", "longitude": "lon"}).astype("float32").sortby("lat").sortby("lon")
    return da.drop_vars([c for c in da.coords if c not in ("time", "lat", "lon")])


def _year_file(settings: Settings, pack_id: str, key: str, year: int) -> Path:
    return baseline_dir(settings) / pack_id / key / f"{year}.nc"


def ingest_year(client: httpx.Client, spec: BaselineSpec, pack_id: str, year: int, settings: Settings, bbox: list[float]) -> dict[str, Any]:
    start, end = date(year, 1, 1), min(date(year, 12, 31), datetime.now(UTC).date())
    parts: list[xr.DataArray] = []
    for seg in spec.segments:
        lo, hi = max(start, seg.start), min(end, seg.end or end)
        if lo > hi:
            continue
        parts.append(fetch_range(client, spec, seg, lo, hi, bbox))
    if not parts:
        return {"year": year, "status": "outside the source's range"}
    da = xr.concat(parts, dim="time") if len(parts) > 1 else parts[0]
    da = da.sortby("time")
    path = _year_file(settings, pack_id, spec.key, year)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    da.to_dataset(name=spec.key).to_netcdf(tmp, encoding={spec.key: {"zlib": True, "complevel": 5, "dtype": "float32"}})
    tmp.replace(path)
    return {"year": year, "status": "ok", "steps": int(da.sizes["time"]), "bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


# --------------------------------------------------------------------------- statistics
def _load_years(settings: Settings, pack_id: str, spec: BaselineSpec) -> xr.DataArray:
    files = sorted((baseline_dir(settings) / pack_id / spec.key).glob("*.nc"))
    if not files:
        raise ConnectorError(f"no raw years stored for {pack_id}/{spec.key}")
    arrays = []
    for f in files:
        with xr.open_dataset(f) as ds:
            arrays.append(ds[spec.key].load())
    return xr.concat(arrays, dim="time").sortby("time")


def week_of_year(times: np.ndarray) -> np.ndarray:
    doy = (times.astype("datetime64[D]") - times.astype("datetime64[Y]").astype("datetime64[D]")).astype(int)
    return np.minimum(doy // 7, WEEKS - 1)


def compute_stats(da: xr.DataArray, log10: bool) -> dict[str, np.ndarray]:
    values = da.values.astype("float64")
    if log10:
        values = np.where(values > 0, np.log10(np.where(values > 0, values, 1.0)), np.nan)
    weeks = week_of_year(da["time"].values)
    out: dict[str, list[np.ndarray]] = {k: [] for k in ("mean", "std", "p10", "p50", "p90", "n")}
    for w in range(WEEKS):
        window = np.isin(weeks, [(w - 1) % WEEKS, w, (w + 1) % WEEKS])
        sample = values[window]
        n = np.isfinite(sample).sum(axis=0)
        with np.errstate(all="ignore"):
            enough = n >= 8
            mean = np.where(enough, np.nanmean(sample, axis=0), np.nan)
            std = np.where(enough, np.nanstd(sample, axis=0, ddof=1), np.nan)
            q = np.nanpercentile(sample, [10, 50, 90], axis=0)
        for name, arr in (("mean", mean), ("std", std), ("p10", np.where(enough, q[0], np.nan)), ("p50", np.where(enough, q[1], np.nan)), ("p90", np.where(enough, q[2], np.nan))):
            out[name].append(arr.astype("float32"))
        out["n"].append(n.astype("int32"))
    return {k: np.stack(v) for k, v in out.items()}  # each (WEEKS, lat, lon)


def _pack_blob(stats: dict[str, np.ndarray], week: int) -> bytes:
    buf = io.BytesIO()
    np.savez_compressed(buf, **{k: v[week] for k, v in stats.items()})
    return buf.getvalue()


def build_stats(session: Session, spec: BaselineSpec, pack_id: str, settings: Settings, files: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    da = _load_years(settings, pack_id, spec)
    stats = compute_stats(da, spec.log10)
    years = sorted({int(y) for y in da["time"].dt.year.values})
    meta = {
        "lats": [round(float(x), 4) for x in da["lat"].values], "lons": [round(float(x), 4) for x in da["lon"].values],
        "units": spec.units, "long_name": spec.long_name, "log10": spec.log10, "weeks": WEEKS,
        "years": [years[0], years[-1]], "year_count": len(years), "steps": int(da.sizes["time"]),
        "provider": spec.provider, "license": spec.license, "datasets": [s.dataset for s in spec.segments],
        "built_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "valid_cells": int(np.isfinite(stats["mean"][0]).sum()), "files": files or [],
    }
    for w in range(WEEKS):
        row = session.get(BaselineStat, (pack_id, spec.key, w))
        blob = _pack_blob(stats, w)
        if row is None:
            session.add(BaselineStat(pack=pack_id, variable=spec.key, week=w, data=blob))
        else:
            row.data = blob
    row_meta = session.get(BaselineMeta, (pack_id, spec.key))
    if row_meta is None:
        session.add(BaselineMeta(pack=pack_id, variable=spec.key, meta=meta))
    else:
        row_meta.meta = meta
    session.commit()
    clear_caches()
    return {k: meta[k] for k in ("years", "year_count", "steps", "valid_cells", "built_at")}


def run(pack_id: str, variables: tuple[str, ...] | None = None, years: int = 20, settings: Settings | None = None, refresh_current: bool = True) -> dict[str, Any]:
    """Download missing years (and refresh the current one), then rebuild the statistics. One run at a time."""
    settings = settings or get_settings()
    if not _lock.acquire(blocking=False):
        raise ConnectorError("a baseline run is already in progress")
    try:
        status.update(running=True, pack=pack_id, variable=None, done=[], errors=[])
        bbox = _bbox(pack_id, settings)
        this_year = datetime.now(UTC).year
        report: dict[str, Any] = {}
        with httpx.Client(timeout=httpx.Timeout(120.0, connect=20.0), follow_redirects=True) as client:
            for key in variables or tuple(SPECS):
                spec = SPECS[key]
                status["variable"] = key
                files: list[dict[str, Any]] = []
                for year in range(this_year - years + 1, this_year + 1):
                    path = _year_file(settings, pack_id, key, year)
                    if path.is_file() and not (refresh_current and year == this_year):
                        files.append({"year": year, "status": "kept", "bytes": path.stat().st_size})
                        continue
                    try:
                        files.append(ingest_year(client, spec, pack_id, year, settings, bbox))
                    except ConnectorError as exc:
                        files.append({"year": year, "status": "failed", "error": str(exc)})
                        status["errors"].append(f"{key} {year}: {exc}")
                try:
                    with session_scope() as session:
                        report[key] = build_stats(session, spec, pack_id, settings, files) | {"files_failed": sum(f["status"] == "failed" for f in files)}
                except ConnectorError as exc:
                    report[key] = {"status": "unavailable", "error": str(exc)}
                status["done"].append(key)
        return {"pack": pack_id, "variables": report}
    finally:
        status.update(running=False, variable=None)
        _lock.release()


def run_in_background(pack_id: str, variables: tuple[str, ...] | None, years: int) -> bool:
    if status["running"]:
        return False

    def target() -> None:
        try:
            run(pack_id, variables, years)
        except Exception:  # noqa: BLE001
            log.exception("baseline run crashed")
            status["errors"].append("run crashed; see the server log")

    threading.Thread(target=target, name="baseline", daemon=True).start()
    return True


# --------------------------------------------------------------------------- reading
@functools.lru_cache(maxsize=256)
def _week_cache(pack: str, variable: str, week: int) -> dict[str, np.ndarray]:  # a miss raises, so it is never cached
    with session_scope() as session:
        row = session.get(BaselineStat, (pack, variable, week))
        if row is None:
            raise KeyError("no statistics for that week")
        with np.load(io.BytesIO(row.data)) as z:
            return {k: z[k] for k in z.files}


@functools.lru_cache(maxsize=32)
def _meta(pack: str, variable: str) -> dict[str, Any]:
    with session_scope() as session:
        row = session.get(BaselineMeta, (pack, variable))
        if row is None:
            raise KeyError(f"no baseline stored for {pack}/{variable}")
        return dict(row.meta)


def clear_caches() -> None:
    _week_cache.cache_clear()
    _meta.cache_clear()


def coverage(session: Session, pack: str | None = None) -> list[dict[str, Any]]:
    q = select(BaselineMeta)
    if pack:
        q = q.where(BaselineMeta.pack == pack)
    out = []
    for row in session.scalars(q):
        m = row.meta
        out.append({"pack": row.pack, "variable": row.variable} | {k: m.get(k) for k in ("long_name", "units", "log10", "years", "year_count", "steps", "valid_cells", "provider", "license", "datasets", "built_at")})
    return out


def lookup(pack: str, variable: str, lat: float, lon: float, when: date, value: float | None = None) -> dict[str, Any]:
    """What is normal at this point and week, and (given a value) how unusual a value is. Raises KeyError when nothing is stored."""
    m = _meta(pack, variable)
    lats, lons = np.asarray(m["lats"]), np.asarray(m["lons"])
    step_lat = float(np.abs(np.diff(lats)).mean()) if len(lats) > 1 else STRIDE_DEG
    step_lon = float(np.abs(np.diff(lons)).mean()) if len(lons) > 1 else STRIDE_DEG
    if not (lats.min() - step_lat <= lat <= lats.max() + step_lat and lons.min() - step_lon <= lon <= lons.max() + step_lon):
        raise KeyError("position is outside the baseline area")
    i, j = int(np.abs(lats - lat).argmin()), int(np.abs(lons - lon).argmin())
    week = min((when.timetuple().tm_yday - 1) // 7, WEEKS - 1)
    arrays = _week_cache(pack, variable, week)

    def back(x: float) -> float:
        return float(10 ** x) if m["log10"] else float(x)

    moved = False
    if not np.isfinite(arrays["mean"][i, j]):  # a coastal or cloudy cell: use the nearest cell with enough data, within 0.5 degree or one grid step
        ok = np.argwhere(np.isfinite(arrays["mean"]))
        if len(ok):
            d = np.hypot((lats[ok[:, 0]] - lat), (lons[ok[:, 1]] - lon))
            k = int(d.argmin())
            if d[k] <= max(0.5, 1.01 * max(step_lat, step_lon)):
                i, j = int(ok[k, 0]), int(ok[k, 1])
                moved = True
    if not np.isfinite(arrays["mean"][i, j]):
        return {"pack": pack, "variable": variable, "week": week + 1, "cell": {"lat": float(lats[i]), "lon": float(lons[j])}, "status": "no_data", "reason": "land or too few observations in this cell"}
    out: dict[str, Any] = {
        "pack": pack, "variable": variable, "units": m["units"], "week": week + 1, "status": "ok", "cell": {"lat": float(lats[i]), "lon": float(lons[j])},
        "years": m["years"], "samples": int(arrays["n"][i, j]), "log10": m["log10"], "nearest_valid_cell": moved,
        "normal": {"mean": back(arrays["mean"][i, j]), "p10": back(arrays["p10"][i, j]), "median": back(arrays["p50"][i, j]), "p90": back(arrays["p90"][i, j])},
        "source": {"provider": m["provider"], "license": m["license"], "datasets": m["datasets"], "built_at": m["built_at"]},
    }
    if value is not None:
        x = float(np.log10(value)) if m["log10"] and value > 0 else float(value)
        sd = float(arrays["std"][i, j])
        z = (x - float(arrays["mean"][i, j])) / sd if sd > 0 else None
        band = "below_normal" if x < arrays["p10"][i, j] else "above_normal" if x > arrays["p90"][i, j] else "normal"
        out["value"] = {"observed": value, "z": None if z is None else round(z, 2), "band": band}
    return out


async def scheduler() -> None:
    settings = get_settings()
    if settings.baseline_refresh_interval_sec <= 0:
        return
    await asyncio.sleep(600)
    while True:
        for pack_dir in sorted(Path(settings.packs_dir).iterdir()):
            if (pack_dir / "manifest.json").is_file() and not pack_dir.name.startswith("."):
                try:
                    await asyncio.to_thread(run, pack_dir.name)
                except Exception:  # noqa: BLE001
                    log.exception("scheduled baseline run for %s failed", pack_dir.name)
        await asyncio.sleep(settings.baseline_refresh_interval_sec)


__all__ = ["SPECS", "lookup", "run", "run_in_background", "status"]


def context(pack: str, lat: float, lon: float, when: date) -> dict[str, Any]:
    """The normal range of every stored variable at a point for a date, for attaching to an answer. Empty when nothing is stored."""
    out: dict[str, Any] = {}
    for key in SPECS:
        try:
            res = lookup(pack, key, lat, lon, when)
        except KeyError:
            continue
        if res["status"] == "ok":
            out[key] = {"units": res["units"], "week": res["week"], "normal": res["normal"], "years": res["years"], "samples": res["samples"]}
    return out


def provider(pack: str) -> Any:
    """A ``climate(variable, lat, lon, day, value=None)`` callable for the engine; None when the pack has no baseline at all."""
    with session_scope() as session:
        if session.scalar(select(BaselineMeta.variable).where(BaselineMeta.pack == pack).limit(1)) is None:
            return None

    def climate(variable: str, lat: float, lon: float, day: date, value: float | None = None) -> dict[str, Any] | None:
        try:
            return lookup(pack, variable, lat, lon, day, value)
        except KeyError:
            return None

    return climate
