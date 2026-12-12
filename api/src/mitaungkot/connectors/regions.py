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
               (Port("cebu", "Cebu", 10.25, 123.95),)),
        Region("vn-south-central", "South-central Vietnam coast", (107.0, 9.0, 112.0, 14.5), "Asia/Ho_Chi_Minh",
               (Port("nha-trang", "Nha Trang", 12.25, 109.2),)),
        Region("th-andaman", "Andaman Sea, Thailand", (96.0, 6.0, 100.0, 10.0), "Asia/Bangkok",
               (Port("phuket", "Phuket", 7.83, 98.4),)),
        Region("lk-south", "Southern Sri Lanka", (78.0, 4.5, 83.0, 9.0), "Asia/Colombo",
               (Port("galle", "Galle", 6.03, 80.22),)),
        Region("id-jakarta", "Java Sea off Jakarta", (104.5, -8.5, 109.5, -3.5), "Asia/Jakarta",
               (Port("muara-angke", "Muara Angke, Jakarta", -6.095, 106.77),)),
        Region("in-goa", "Goa coast, India (Arabian Sea)", (71.5, 13.0, 76.0, 17.5), "Asia/Kolkata",
               (Port("malim", "Malim Fishing Jetty, Goa", 15.505, 73.79),)),
        Region("in-mangalore", "Mangalore coast, India (Arabian Sea)", (72.5, 10.8, 76.5, 15.0), "Asia/Kolkata",
               (Port("mangalore", "Mangalore Fishing Harbour", 12.85, 74.82),)),
        Region("in-gujarat", "Gujarat coast, India (Arabian Sea)", (68.0, 19.0, 73.0, 23.0), "Asia/Kolkata",
               (Port("veraval", "Veraval Fishing Harbour", 20.89, 70.37),)),
        Region("in-kolkata", "West Bengal and Odisha coast, India", (85.5, 18.5, 90.0, 23.0), "Asia/Kolkata",
               (Port("digha", "Digha (Sankarpur) Harbour", 21.62, 87.55),)),
        Region("in-kerala", "Kerala coast, India (Arabian Sea)", (73.5, 8.0, 77.5, 12.5), "Asia/Kolkata",
               (Port("kochi", "Kochi Fishing Harbour", 9.965, 76.19),)),
        Region("in-mumbai", "Mumbai coast, India (Arabian Sea)", (69.5, 16.5, 74.0, 21.0), "Asia/Kolkata",
               (Port("sassoon-dock", "Sassoon Dock, Mumbai", 18.911, 72.828),)),
        Region("in-chennai", "Chennai coast, India (Bay of Bengal)", (79.5, 10.5, 84.0, 15.0), "Asia/Kolkata",
               (Port("kasimedu", "Kasimedu Fishing Harbour, Chennai", 13.125, 80.298),)),
        Region("in-vizag", "Visakhapatnam coast, India (Bay of Bengal)", (82.0, 15.5, 86.5, 19.5), "Asia/Kolkata",
               (Port("vizag", "Visakhapatnam Fishing Harbour", 17.695, 83.302),)),
    )
}
