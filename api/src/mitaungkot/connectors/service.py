"""Run connectors against the live pack directory, record provenance in the database, schedule refreshes."""

from __future__ import annotations

import asyncio
import json
import logging
import shutil
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from ..config import REPO_ROOT, Settings, get_settings
from ..db import log, session_scope
from ..marine.service import store_snapshot
from .builder import REFRESHABLE, build_pack, refresh_pack
from .erddap import ConnectorError
from .regions import REGIONS

logger = logging.getLogger("mitaungkot.connectors")
_lock = threading.Lock()  # one connector run at a time: upstream APIs are rate limited
SEED_DIR = REPO_ROOT / "data" / "packs"


def _fetched_at(pack_dir: Path) -> str:
    """When the pack's sea forecast was fetched (ISO text, so it sorts by time); empty if unknown."""
    try:
        manifest = json.loads((pack_dir / "manifest.json").read_text(encoding="utf-8"))
        return str(manifest["layers"]["marine_forecast"]["fetched_at"])
    except (OSError, KeyError, ValueError):
        return ""


def _static(pack_dir: Path) -> str:
    """The parts the server never refreshes itself: the region (ports included) and the reference tables."""
    try:
        manifest = json.loads((pack_dir / "manifest.json").read_text(encoding="utf-8"))
        return json.dumps([manifest.get("region"), manifest["layers"].get("reference", {}).get("files")], sort_keys=True)
    except (OSError, KeyError, ValueError):
        return ""


def seed_packs(settings: Settings | None = None) -> list[str]:
    """Copy bundled packs into the writable packs dir when it does not have them yet."""
    settings = settings or get_settings()
    target = settings.packs_dir
    if target.resolve() == SEED_DIR.resolve() or not SEED_DIR.is_dir():
        return []
    target.mkdir(parents=True, exist_ok=True)
    copied = []
    for src in sorted(SEED_DIR.iterdir()):
        if not (src / "manifest.json").is_file():
            continue
        dest = target / src.name
        if (dest / "manifest.json").is_file() and _fetched_at(src) <= _fetched_at(dest) and _static(src) == _static(dest):
            continue
        shutil.copytree(src, dest, dirs_exist_ok=True)
        copied.append(src.name)
    return copied


def _record(session: Session, pack_id: str, layer: str, entry: dict[str, Any]) -> None:
    """One snapshot row per fetched layer: where it came from, its hash and its time range."""
    file = entry["files"][0]
    payload = {
        "layer": layer,
        "source": entry["source"],
        "time_start": entry.get("time_start"),
        "time_end": entry.get("time_end"),
        "shape": entry.get("shape"),
        "valid_fraction": entry.get("valid_fraction"),
        "file": file,
    }
    store_snapshot(session, entry["source"]["provider"].split(" ")[0].lower(), f"layer:{layer}", pack_id, payload, entry["source"]["url"])


def _record_all(pack_id: str, entries: dict[str, dict[str, Any]], note: str) -> None:
    with session_scope() as session:
        for layer, entry in entries.items():
            _record(session, pack_id, layer, entry)
        log(session, "connector_run", f"{pack_id}: {note}")
        session.commit()


def refresh(pack_id: str, layers: tuple[str, ...] = REFRESHABLE) -> dict[str, Any]:
    """Refresh a pack in place. Failed layers keep their previous file; the report says which."""
    settings = get_settings()
    pack_dir = settings.packs_dir / pack_id
    if not (pack_dir / "manifest.json").is_file():
        raise ConnectorError(f"unknown pack {pack_id!r}")
    got: dict[str, dict[str, Any]] = {}
    with _lock:
        report = refresh_pack(pack_dir, layers, on_layer=lambda name, entry: got.__setitem__(name, entry))
    if got:
        _record_all(pack_id, got, f"refreshed {', '.join(got)}")
    return {"pack": pack_id, "layers": report}


def build(region_id: str) -> dict[str, Any]:
    settings = get_settings()
    region = REGIONS.get(region_id)
    if region is None:
        raise ConnectorError(f"unknown region {region_id!r}; choose one of {sorted(REGIONS)}")
    template = settings.packs_dir / settings.default_pack
    got: dict[str, dict[str, Any]] = {}
    with _lock:
        result = build_pack(region, settings.packs_dir, template, on_layer=lambda name, entry: got.__setitem__(name, entry))
    _record_all(region_id, got, f"built from {len(got)} layers")
    return result


def regions_status() -> list[dict[str, Any]]:
    settings = get_settings()
    out = []
    for region in REGIONS.values():
        manifest_path = settings.packs_dir / region.id / "manifest.json"
        built = manifest_path.is_file()
        entry: dict[str, Any] = {
            "id": region.id,
            "name": region.name,
            "bbox": list(region.bbox),
            "timezone": region.timezone,
            "built": built,
        }
        if built:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            entry["built_at"] = manifest.get("built_at")
            entry["profile_status"] = manifest["region"].get("profile_status", "validated")
            entry["layers"] = {k: v.get("time_end") or v.get("fetched_at") for k, v in manifest["layers"].items()}
        out.append(entry)
    return out


async def scheduler(on_reload: Any) -> None:
    """Refresh every installed pack on an interval; one pack failing never stops the loop."""
    settings = get_settings()
    interval = settings.refresh_interval_sec
    if interval <= 0:
        return
    await asyncio.sleep(settings.refresh_first_delay_sec)
    while True:
        from .ondemand import recently_used  # imported here: ondemand builds on this module

        wanted = recently_used() | {settings.default_pack}
        for pack_dir in sorted(Path(settings.packs_dir).iterdir()):
            if not (pack_dir / "manifest.json").is_file() or pack_dir.name not in wanted:
                continue
            if _fetched_at(pack_dir) > f"{datetime.now(UTC) - timedelta(seconds=interval):%Y-%m-%dT%H:%M:%SZ}":
                continue
            try:
                result = await asyncio.to_thread(refresh, pack_dir.name)
                ok = [k for k, v in result["layers"].items() if v["status"] == "ok"]
                bad = {k: v["error"] for k, v in result["layers"].items() if v["status"] != "ok"}
                logger.info("refresh %s ok=%s failed=%s", pack_dir.name, ok, bad)
                if ok:
                    on_reload(pack_dir.name)
            except Exception:  # noqa: BLE001
                logger.exception("refresh %s crashed", pack_dir.name)
        await asyncio.sleep(interval)
