"""Reader for an ocean data pack: a portable folder with a manifest and per-layer files.

The engine depends only on this format, so a pack copied to a phone or a USB stick is all
that is needed to plan a trip without a network.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import xarray as xr

SUPPORTED_SCHEMA = 1


class PackError(Exception):
    """The pack is missing, malformed or lacks a requested layer."""


def parse_time(text: str) -> datetime:
    return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(UTC)


class Pack:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        manifest = self.path / "manifest.json"
        if not manifest.is_file():
            raise PackError(f"not a pack (manifest.json missing): {self.path}")
        self.manifest: dict[str, Any] = json.loads(manifest.read_text(encoding="utf-8"))
        if self.manifest.get("schema_version") != SUPPORTED_SCHEMA:
            raise PackError(f"unsupported pack schema: {self.manifest.get('schema_version')!r}")
        self._grids: dict[str, xr.Dataset] = {}
        self.cache: dict[Any, Any] = {}

    # -- region ---------------------------------------------------------------------------
    @property
    def region(self) -> dict[str, Any]:
        return self.manifest["region"]

    @property
    def id(self) -> str:
        return self.region["id"]

    def contains(self, lat: float, lon: float) -> bool:
        west, south, east, north = self.region["bbox"]
        return south <= lat <= north and west <= lon <= east

    # -- layers ---------------------------------------------------------------------------
    def has(self, name: str) -> bool:
        return self.manifest["layers"].get(name, {}).get("status") == "ok"

    def layer(self, name: str) -> dict[str, Any]:
        if not self.has(name):
            reason = self.manifest["layers"].get(name, {}).get("reason", "not in this pack")
            raise PackError(f"layer {name!r} is not available: {reason}")
        return self.manifest["layers"][name]

    def _file(self, name: str, suffix: str) -> Path:
        for entry in self.layer(name)["files"]:
            if entry["path"].endswith(suffix):
                return self.path / entry["path"]
        raise PackError(f"layer {name!r} has no {suffix} file")

    def grid(self, name: str) -> xr.Dataset:
        if name not in self._grids:
            with xr.open_dataset(self._file(name, ".nc")) as ds:
                self._grids[name] = ds.load()
        return self._grids[name]

    def reference(self, filename: str) -> dict[str, Any]:
        self.layer("reference")
        return json.loads((self.path / "reference" / filename).read_text(encoding="utf-8"))

    def geojson(self, name: str) -> dict[str, Any]:
        return json.loads(self._file(name, ".geojson").read_text(encoding="utf-8"))

    # -- time -----------------------------------------------------------------------------
    def time_end(self, name: str) -> datetime | None:
        layer = self.layer(name)
        return parse_time(layer["time_end"]) if "time_end" in layer else None

    def age_days(self, name: str, now: datetime) -> float:
        end = self.time_end(name)
        if end is None:
            raise PackError(f"layer {name!r} has no time axis")
        return (now - end).total_seconds() / 86400.0

    def summary(self, now: datetime) -> dict[str, Any]:
        layers = {}
        for name, info in self.manifest["layers"].items():
            item: dict[str, Any] = {"status": info.get("status")}
            if info.get("status") == "ok" and "time_end" in info:
                item["time_end"] = info["time_end"]
                item["age_days"] = round(self.age_days(name, now), 1)
            if info.get("source"):
                item["provider"] = info["source"].get("provider")
            layers[name] = item
        return {
            "id": self.id,
            "name": self.region["name"],
            "bbox": self.region["bbox"],
            "timezone": self.region.get("timezone", "UTC"),
            "built_at": self.manifest.get("built_at"),
            "ports": _usable_ports(self),
            "ports_source": self.region.get("ports_source"),
            "layers": layers,
        }


def _usable_ports(pack: Pack) -> list[dict[str, Any]]:
    from .route import usable_ports  # route imports this module

    return usable_ports(pack)
