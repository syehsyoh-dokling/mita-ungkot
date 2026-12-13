"""Fish landing sites for every bundled pack.

Indonesia: the official list of fishing ports of the Ministry of Marine Affairs and Fisheries (KKP, PIPP:
PPS, PPN, PPP, PP and landing points), published with coordinates at pipp.kkp.go.id.
Elsewhere: OpenStreetMap (ODbL) through the public Overpass API. Google Maps data may not be copied into
other products, so it is not used. Each site keeps its source so anyone can check it.

    python deploy/landing_sites.py            # all packs
    python deploy/landing_sites.py id-jakarta # one pack
"""

from __future__ import annotations

import json
import math
import re
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
PIPP = "https://pipp.kkp.go.id/profil-pelabuhan/peta-sebaran-pelabuhan-perikanan"
OVERPASS = "https://overpass-api.de/api/interpreter"
NAMES = (r"Pelelangan Ikan|Pelabuhan Perikanan|Pendaratan Ikan|Fishing Harbou?r|Fisheries Harbou?r|Fish(ing)? Landing|"
         r"Fishing Port|Fish Market Jetty|Bến cá|Cảng cá|Pantalan|Fish Port")
SKIP = re.compile(r"kantor|office|dinas|masjid|mosque|school|sekolah|bank|toko|shop|warung|restaurant|rumah makan|perpustakaan|smk", re.I)
KIND = {"PPS": "Pelabuhan Perikanan Samudera", "PPN": "Pelabuhan Perikanan Nusantara", "PPP": "Pelabuhan Perikanan Pantai",
        "PP": "Pelabuhan Perikanan", "PPI": "Pangkalan Pendaratan Ikan", "CP": "Pendaratan ikan (calon pelabuhan)"}


def km(a: float, b: float, c: float, d: float) -> float:
    p, q = math.radians(a), math.radians(c)
    h = math.sin((q - p) / 2) ** 2 + math.cos(p) * math.cos(q) * math.sin(math.radians(d - b) / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))


def official() -> list[dict]:
    rows = httpx.get(PIPP, timeout=120, headers={"User-Agent": "MitaUngkot/1.0"}).json()["peta_sebaran_pelabuhan_perikanan"]
    out = []
    for r in rows:
        try:
            lat, lon = float(r["lintang"]), float(r["bujur"])
        except (TypeError, ValueError):
            continue
        if not (-12 < lat < 7 and 94 < lon < 142):
            continue  # a mistyped coordinate
        out.append({"id": f"kkp-{r['kode_pelabuhan']}", "name": r["nama_pelabuhan"].strip(), "lat": round(lat, 5), "lon": round(lon, 5),
                    "position": "official", "kind": r["jenis_pelabuhan"], "kind_name": KIND.get(r["jenis_pelabuhan"], r["jenis_pelabuhan"]),
                    "district": r.get("kab_kota"), "source": f"KKP PIPP {r['kode_pelabuhan']}"})
    return out


def osm(bbox: list[float]) -> list[dict]:
    west, south, east, north = bbox
    box = f"({south},{west},{north},{east})"
    body = (f'[out:json][timeout:120];(nwr["name"~"{NAMES}",i]{box};nwr["seamark:harbour:category"="fishing"]{box};'
            f'nwr["harbour:category"="fishing"]{box};);out center tags;')
    for attempt in range(5):
        try:
            response = httpx.post(OVERPASS, data={"data": body}, timeout=180, headers={"User-Agent": "MitaUngkot/1.0 (landing sites)"})
            if response.status_code == 200:
                break
        except httpx.HTTPError:
            pass
        time.sleep(20 * (attempt + 1))
    else:
        raise RuntimeError("Overpass did not answer")
    found: list[dict] = []
    for e in response.json()["elements"]:
        tags = e.get("tags", {})
        name = tags.get("name:en") or tags.get("name")
        lat, lon = (e.get("lat"), e.get("lon")) if "lat" in e else (e.get("center", {}).get("lat"), e.get("center", {}).get("lon"))
        if not name or lat is None or SKIP.search(name) or any(km(lat, lon, f["lat"], f["lon"]) < 0.5 for f in found):
            continue
        found.append({"id": f"osm-{e['type'][0]}{e['id']}", "name": name.strip(), "lat": round(lat, 5), "lon": round(lon, 5),
                      "position": "mapped", "source": f"OpenStreetMap {e['type']}/{e['id']}"})
    return found


def main(only: str | None) -> None:
    kkp = None
    for pack in sorted((ROOT / "data" / "packs").iterdir()):
        manifest_path = pack / "manifest.json"
        if pack.name.startswith(("auto-", ".")) or not manifest_path.exists() or (only and pack.name != only):
            continue
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        region = manifest["region"]
        west, south, east, north = region["bbox"]
        if pack.name.startswith("id-"):
            kkp = kkp or official()
            sites = [s for s in kkp if south <= s["lat"] <= north and west <= s["lon"] <= east]
            region["ports_source"] = "KKP, Pusat Informasi Pelabuhan Perikanan (pipp.kkp.go.id)"
        else:
            sites = osm(region["bbox"])
            region["ports_source"] = "OpenStreetMap contributors (ODbL), via Overpass API"
            time.sleep(5)
        old = [p for p in region.get("ports", []) if p.get("position") == "approximate"]
        kept = [p for p in old if not any(km(p["lat"], p["lon"], s["lat"], s["lon"]) < 3 for s in sites)]
        region["ports"] = kept + sorted(sites, key=lambda p: (-p["lat"], p["lon"]))
        manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
        print(pack.name, len(sites), "sites +", len(kept), "kept", flush=True)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
