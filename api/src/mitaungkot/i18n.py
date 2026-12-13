"""User-facing text in Indonesian (default) and English. Engine codes stay language-neutral."""

from __future__ import annotations

from typing import Literal

Lang = Literal["id", "en"]
DEFAULT_LANG: Lang = "id"

BLOCKERS: dict[str, dict[Lang, str]] = {
    "origin_outside_region": {
        "id": "Posisi Anda berada di luar wilayah paket data ini.",
        "en": "Your position is outside the region covered by this data pack.",
    },
    "layer_missing": {
        "id": "Data {layer} tidak ada di paket data.",
        "en": "The {layer} layer is missing from the data pack.",
    },
    "data_stale": {
        "id": "Data {layer} sudah berumur {age} hari, melewati batas {limit} hari. Perbarui paket saat ada sinyal.",
        "en": "The {layer} data is {age} days old, past the {limit}-day limit. Refresh the pack when you have signal.",
    },
    "unknown_vessel": {"id": "Profil kapal tidak dikenali.", "en": "The vessel profile is not recognised."},
    "no_gear_match": {
        "id": "Alat tangkap di kapal tidak cocok dengan jenis ikan yang ada di data.",
        "en": "The gear on board does not match any species in the data.",
    },
    "no_suitable_habitat": {
        "id": "Hari ini tidak ada perairan dalam jangkauan kapal yang cocok dengan habitat ikan sasaran.",
        "en": "No water within the boat's range matches the target species' habitat today.",
    },
    "region_too_small": {
        "id": "Wilayah data yang diunduh terlalu sempit untuk jangkauan kapal, jadi tidak bisa dipastikan ada zona yang cocok. Perbesar wilayah saat ada sinyal.",
        "en": "The downloaded region is too small for the boat's reach, so a suitable zone cannot be ruled out. Enlarge the region when you have signal.",
    },
    "out_of_fuel_range": {
        "id": "Zona yang cocok memerlukan BBM lebih banyak dari yang ada di kapal.",
        "en": "The suitable zones need more fuel than is aboard.",
    },
    "unsafe_weather": {
        "id": "Gelombang atau angin di rute melebihi batas aman kapal.",
        "en": "Waves or wind along the route exceed the vessel's safe limit.",
    },
    "forecast_not_covering": {
        "id": "Prakiraan cuaca di paket tidak mencakup waktu perjalanan. Perbarui paket saat ada sinyal.",
        "en": "The pack's weather forecast does not cover the trip time. Refresh the pack when you have signal.",
    },
    "no_route": {
        "id": "Tidak ditemukan rute laut menuju zona yang cocok.",
        "en": "No sea route to the suitable zones was found.",
    },
    "tropical_storm": {
        "id": "Siklon tropis {name} berada {km} km dari sini. Jangan melaut dan ikuti peringatan resmi.",
        "en": "Tropical cyclone {name} is {km} km away. Do not go out and follow the official warnings.",
    },
    "official_warning": {
        "id": "BMKG mengeluarkan peringatan gelombang tinggi untuk perairan ini. Ikuti peringatan resmi.",
        "en": "BMKG has issued a high-wave warning for these waters. Follow the official warning.",
    },
}

TEXT: dict[str, dict[Lang, str]] = {
    "depart": {
        "id": "Berangkat {when} menuju titik {lat:.4f}, {lon:.4f}.",
        "en": "Depart {when} for point {lat:.4f}, {lon:.4f}.",
    },
    "around_land": {"id": "Rute memutari daratan lewat titik: {points}.", "en": "The route goes around land via: {points}."},
    "distance": {
        "id": "Jarak sekali jalan {nm} mil laut, sekitar {out} jam berangkat dan {back} jam pulang.",
        "en": "One way is {nm} nautical miles, about {out} h out and {back} h back.",
    },
    "fuel": {
        "id": "Siapkan BBM minimal {req} liter, sudah termasuk cadangan {reserve} liter.",
        "en": "Carry at least {req} litres of fuel, including a {reserve} litre reserve.",
    },
    "gear": {
        "id": "Bawa alat tangkap: {gear}. Ikan sasaran: {species}.",
        "en": "Bring gear: {gear}. Target species: {species}.",
    },
    "sea": {
        "id": "Gelombang tertinggi di rute {wave} m dan angin {wind} m/s, masih di bawah batas aman kapal (gelombang dibatasi {limit} m).",
        "en": "Highest waves on the route are {wave} m and wind {wind} m/s, within the vessel's safe limits (wave limit {limit} m).",
    },
    "back": {"id": "Perkiraan tiba kembali {when}.", "en": "Expected back at {when}."},
    "no_go": {"id": "Jangan berangkat dulu.", "en": "Do not go out yet."},
    "caveat_habitat": {
        "id": "Skor zona adalah kecocokan habitat dari data satelit, bukan pengamatan kawanan ikan secara langsung.",
        "en": "The zone score is a habitat match from satellite data, not a direct sighting of fish.",
    },
    "caveat_navigation": {
        "id": "Peta kedalaman kasar; tetap gunakan pengamatan sendiri dan alat navigasi kapal.",
        "en": "The depth map is coarse; keep using your own observation and the boat's navigation tools.",
    },
    "caveat_wave": {
        "id": "Prakiraan gelombang model cenderung lebih rendah dari kenyataan (uji pelampung), jadi batas kapal dipakai 80%; lihat langsung kondisi laut sebelum berangkat.",
        "en": "Model wave forecasts tend to run lower than reality (buoy test), so 80% of the vessel limit is used; check the sea yourself before leaving.",
    },
    "caveat_region": {
        "id": "Jangkauan kapal melewati batas wilayah data yang diunduh; zona yang lebih baik mungkin ada di luar wilayah ini.",
        "en": "The boat's reach crosses the edge of the downloaded region; better zones may lie outside this region.",
    },
    "caveat_aging": {
        "id": "Data {layer} sudah berumur {age} hari; keyakinan saran menurun.",
        "en": "The {layer} data is {age} days old; confidence in this advice is reduced.",
    },
    "caveat_degraded": {
        "id": "Data {layer} sudah berumur {age} hari dan tidak lagi terbarui; zona ini hanya perkiraan kasar, keyakinan rendah.",
        "en": "The {layer} data is {age} days old and no longer updating; this zone is only a rough estimate, low confidence.",
    },
    "refused": {
        "id": "Saya tidak bisa memberi saran yang terverifikasi saat ini.",
        "en": "I cannot give verified advice right now.",
    },
    "refused_attempts": {
        "id": "Jawaban tidak lolos pemeriksaan setelah {n} kali percobaan: {checks}.",
        "en": "The answer failed verification after {n} attempts: {checks}.",
    },
}

CHECKS: dict[str, dict[Lang, str]] = {
    "schema": {"id": "format jawaban tidak sesuai", "en": "answer format mismatch"},
    "decision": {"id": "keputusan bertentangan dengan hitungan engine", "en": "decision contradicts the engine"},
    "reasons": {"id": "alasan tidak didukung data", "en": "reasons not supported by the data"},
    "zone": {"id": "lokasi tujuan tidak cocok dengan zona", "en": "target does not match the zone"},
    "distance": {"id": "jarak tidak cocok dengan rute", "en": "distance does not match the route"},
    "fuel": {"id": "kebutuhan BBM tidak cocok", "en": "fuel need does not match"},
    "species": {"id": "jenis ikan tidak didukung data", "en": "species not supported by the data"},
    "gear": {"id": "alat tangkap tidak cocok", "en": "gear does not match"},
    "caveats": {"id": "batasan saran tidak dicantumkan", "en": "advice limits not stated"},
    "crosscheck": {"id": "mesin independen tidak membenarkan hitungan", "en": "an independent engine does not confirm the calculation"},
    "numbers_in_text": {"id": "ada angka yang bukan dari engine", "en": "a number in the text is not from the engine"},
    "model_error": {"id": "model gagal menjawab", "en": "the model failed to answer"},
}


#: data layer and gear ids -> words a person reads, so that no code or other language leaks into a sentence
LAYERS: dict[str, dict[Lang, str]] = {
    "sst": {"id": "suhu permukaan laut", "en": "sea surface temperature"},
    "chlorophyll": {"id": "klorofil", "en": "chlorophyll"},
    "bathymetry": {"id": "kedalaman laut", "en": "sea depth"},
    "reference": {"id": "tabel acuan", "en": "reference tables"},
    "marine_forecast": {"id": "prakiraan cuaca laut", "en": "marine forecast"},
}

GEARS: dict[str, dict[Lang, str]] = {
    "pancing_ulur": {"id": "pancing ulur", "en": "handline"},
    "pancing_tonda": {"id": "pancing tonda", "en": "troll line"},
    "jaring_insang": {"id": "jaring insang", "en": "gillnet"},
    "pukat_cincin": {"id": "pukat cincin", "en": "purse seine"},
    "rawai_tuna": {"id": "rawai tuna", "en": "tuna longline"},
    "huhate": {"id": "huhate", "en": "pole and line"},
    "bagan": {"id": "bagan", "en": "lift net"},
}


def gear_text(gear: str, lang: Lang = DEFAULT_LANG) -> str:
    return GEARS.get(gear, {}).get(lang, gear.replace("_", " "))


def _named(fmt: dict[str, object], lang: Lang) -> dict[str, object]:
    layer = fmt.get("layer")
    return {**fmt, "layer": LAYERS.get(layer, {}).get(lang, layer)} if isinstance(layer, str) else fmt


def blocker_text(code: str, lang: Lang = DEFAULT_LANG, **fmt: object) -> str:
    return BLOCKERS[code][lang].format(**_named(fmt, lang))


def text(key: str, lang: Lang = DEFAULT_LANG, **fmt: object) -> str:
    return TEXT[key][lang].format(**_named(fmt, lang))


def check_text(check: str, lang: Lang = DEFAULT_LANG) -> str:
    return CHECKS.get(check, {}).get(lang, check)
