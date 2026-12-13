"""Which fish were caught in which month near each coast: IOTC catch-and-effort, 1-degree cells, 2008-2024.

Input: the IOTC public CE dataset reduced to one row per fished cell-month (lat, lon, year, month and the
catch of each species). For every bundled pack, the cells within 150 km of its box are written to
``reference/seasonal_catch.json``: for each cell and calendar month, in how many years it was fished and
in what share of those years each species was caught. Coasts outside the Indian Ocean get no file.

    python deploy/build_seasonal.py path/to/cells.csv
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SPECIES = ["cakalang", "madidihang", "tongkol", "tenggiri"]
MARGIN_DEG = 1.4  # about 150 km


def main(cells_csv: str) -> None:
    rows = pd.read_csv(cells_csv)
    for name in SPECIES:
        rows[name] = rows[name] > 0
    per = rows.groupby(["lat", "lon", "month"]).agg(years=("year", "nunique"), **{n: (n, "mean") for n in SPECIES}).reset_index()
    for pack in sorted((ROOT / "data" / "packs").iterdir()):
        manifest_path = pack / "manifest.json"
        if pack.name.startswith(("auto-", ".")) or not manifest_path.exists():
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        west, south, east, north = manifest["region"]["bbox"]
        near = per[per.lat.between(south - MARGIN_DEG, north + MARGIN_DEG) & per.lon.between(west - MARGIN_DEG, east + MARGIN_DEG)]
        target = pack / "reference" / "seasonal_catch.json"
        files = [f for f in manifest["layers"]["reference"]["files"] if not f["path"].endswith("seasonal_catch.json")]
        if near.empty:
            target.unlink(missing_ok=True)
        else:
            body = {
                "source": "IOTC catch-and-effort, public dataset 2026-11-24 (CC BY 4.0), 1-degree cells",
                "years": [int(rows.year.min()), int(rows.year.max())],
                "species": SPECIES,
                "cells": [
                    {"lat": r.lat, "lon": r.lon, "month": int(r.month), "years": int(r.years), "rate": {n: round(float(getattr(r, n)), 2) for n in SPECIES}}
                    for r in near.itertuples()
                ],
            }
            target.write_text(json.dumps(body, separators=(",", ":")), encoding="utf-8")
            data = target.read_bytes()
            files.append({"path": "reference/seasonal_catch.json", "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
        manifest["layers"]["reference"]["files"] = files
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        print(pack.name, len(near), "cell-months")


if __name__ == "__main__":
    main(sys.argv[1])
