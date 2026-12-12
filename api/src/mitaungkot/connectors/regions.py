"""Asia-Pacific fishing regions the connector can build a data pack for.

Only the environment (sea temperature, chlorophyll, currents, depth, forecast) is fetched for a
region. Species and vessel profiles are starter values copied from a template pack and are marked
as not validated for the region; the advice says so.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Port:
    id: str
    name: str
    lat: float
    lon: float


@dataclass(frozen=True)
class Region:
    id: str
    name: str
    bbox: tuple[float, float, float, float]  # west, south, east, north
    timezone: str
    ports: tuple[Port, ...]


REGIONS: dict[str, Region] = {
    r.id: r
    for r in (
        Region("id-aceh", "Aceh waters (northern Malacca Strait and Indian Ocean)", (92.0, 2.0, 99.0, 7.5), "Asia/Jakarta",
               (Port("lampulo", "PPS Lampulo, Banda Aceh", 5.578, 95.323), Port("meulaboh", "PPI Meulaboh", 4.135, 96.125))),
        Region("id-south-java", "South Java coast (Indian Ocean)", (104.0, -10.5, 110.0, -5.5), "Asia/Jakarta",
               (Port("pelabuhan-ratu", "Pelabuhan Ratu", -7.0, 106.55),)),
        Region("id-north-sulawesi", "North Sulawesi and Maluku Sea", (123.0, -1.0, 128.0, 4.5), "Asia/Makassar",
               (Port("bitung", "Bitung", 1.44, 125.19),)),
        Region("ph-visayas", "Visayas, Philippines", (121.0, 8.0, 126.0, 13.0), "Asia/Manila",
               (Port("cebu", "Cebu", 10.31, 123.89),)),
        Region("vn-south-central", "South-central Vietnam coast", (107.0, 9.0, 112.0, 14.5), "Asia/Ho_Chi_Minh",
               (Port("nha-trang", "Nha Trang", 12.25, 109.2),)),
        Region("th-andaman", "Andaman Sea, Thailand", (96.0, 6.0, 100.0, 10.0), "Asia/Bangkok",
               (Port("phuket", "Phuket", 7.83, 98.4),)),
        Region("lk-south", "Southern Sri Lanka", (78.0, 4.5, 83.0, 9.0), "Asia/Colombo",
               (Port("galle", "Galle", 6.03, 80.22),)),
    )
}
