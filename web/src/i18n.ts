import { createContext, useContext } from "react";
import type { Lang } from "./types";

const ID = {
  appName: "Mita Ungkot",
  tagline: "Saran melaut yang diperiksa, tetap jalan tanpa sinyal",
  navPlan: "Rencana", navData: "Data", navMissions: "Tersimpan", navGo: "Navigasi", navAccount: "Akun",
  position: "Posisi berangkat", useGps: "Pakai GPS", gpsWaiting: "Mencari GPS…", gpsDenied: "GPS tidak diizinkan atau tidak tersedia",
  orPort: "atau pilih pelabuhan", lat: "Lintang", lon: "Bujur",
  vessel: "Kapal", species: "Ikan sasaran (kosong = semua)", departAt: "Waktu berangkat", fishingHours: "Jam memancing",
  language: "Bahasa", findTrip: "Cari saran", finding: "Memeriksa…", pack: "Paket data",
  go: "BERANGKAT", noGo: "JANGAN BERANGKAT", refused: "TIDAK BISA DIPASTIKAN",
  verified: "Lolos pemeriksaan", fallbackModel: "Dijawab ulang oleh pemeriksa baku",
  steps: "Langkah", caveats: "Batasan saran", reasons: "Sebabnya", zones: "Zona kandidat", feasible: "layak", blocked: "tidak layak",
  habitat: "Kecocokan habitat", habitatNote: "Skor ini kecocokan kondisi air dengan kesukaan ikan, bukan peluang menangkap.",
  confidence: "Keyakinan", conf_high: "tinggi", conf_medium: "sedang", conf_low: "rendah",
  fuel: "BBM", totalTime: "Total waktu (jam)", distance: "Jarak sekali jalan", hours: "jam", back: "Pulang", waves: "Gelombang", wind: "Angin",
  saveMission: "Simpan rencana", saved: "Tersimpan", downloadPkg: "Unduh untuk offline", pkgSaved: "Tersimpan di perangkat, siap offline",
  signInNeeded: "Masuk dulu untuk menyimpan", warnings: "Peringatan resmi aktif",
  dataTitle: "Umur data", dataHelp: "Saran ditolak bila data terlalu tua. Ini ditampilkan apa adanya.",
  layer: "Lapisan", age: "Umur", days: "hari", status: "Status",
  fresh: "segar", aging: "menua", degraded: "menurun", stale: "kadaluarsa", missing: "tidak ada", ok: "ok",
  missionsTitle: "Rencana tersimpan", empty: "Belum ada.", plan: "Hitung ulang", delete: "Hapus", makeOffline: "Siapkan offline",
  navTitle: "Navigasi offline", noPackage: "Belum ada paket offline. Simpan rencana lalu unduh.", packageOld: "Paket sudah kadaluarsa karena data {layer} terlalu tua. Buat ulang saat ada sinyal.",
  nextPoint: "Titik berikutnya", bearing: "Arah", toGo: "Sisa", arrived: "Tiba di titik", markArrival: "Tandai tiba", logCatch: "Catat tangkapan",
  weightKg: "Berat (kg)", speciesCaught: "Jenis ikan", queue: "Antrean sinkron", syncNow: "Sinkronkan", syncOk: "Terkirim {n}, duplikat {d}",
  offline: "Offline", online: "Online", noGpsFix: "Belum ada posisi GPS", straightLine: "Garis lurus ke titik berikutnya; ikuti rute titik demi titik dan jangan memotong daratan.",
  email: "Surel", password: "Kata sandi (min. 8)", name: "Nama", signIn: "Masuk", signUp: "Daftar", signOut: "Keluar", hello: "Halo",
  noteApi: "Tidak ada koneksi ke server", add: "Tambah", notForNav: "Bukan alat navigasi resmi. Peta kedalaman kasar.",
} as const;

export type Key = keyof typeof ID;

const EN: Record<Key, string> = {
  appName: "Mita Ungkot",
  tagline: "Verified fishing-trip advice that keeps working without signal",
  navPlan: "Plan", navData: "Data", navMissions: "Saved", navGo: "Navigate", navAccount: "Account",
  position: "Departure position", useGps: "Use GPS", gpsWaiting: "Finding GPS…", gpsDenied: "GPS not allowed or unavailable",
  orPort: "or pick a port", lat: "Latitude", lon: "Longitude",
  vessel: "Vessel", species: "Target species (empty = all)", departAt: "Departure time", fishingHours: "Fishing hours",
  language: "Language", findTrip: "Get advice", finding: "Checking…", pack: "Data pack",
  go: "GO", noGo: "DO NOT GO", refused: "CANNOT BE CONFIRMED",
  verified: "Passed verification", fallbackModel: "Re-answered by the standard verifier",
  steps: "Steps", caveats: "Limits of this advice", reasons: "Why", zones: "Candidate zones", feasible: "feasible", blocked: "blocked",
  habitat: "Habitat match", habitatNote: "This score is how well the water matches what the fish prefer, not a catch probability.",
  confidence: "Confidence", conf_high: "high", conf_medium: "medium", conf_low: "low",
  fuel: "Fuel", totalTime: "Total time (h)", distance: "One-way distance", hours: "h", back: "Return", waves: "Waves", wind: "Wind",
  saveMission: "Save plan", saved: "Saved", downloadPkg: "Download for offline", pkgSaved: "Stored on this device, ready offline",
  signInNeeded: "Sign in to save", warnings: "Active official warnings",
  dataTitle: "Data age", dataHelp: "Advice is refused when data is too old. This is shown as it is.",
  layer: "Layer", age: "Age", days: "days", status: "Status",
  fresh: "fresh", aging: "aging", degraded: "degraded", stale: "stale", missing: "missing", ok: "ok",
  missionsTitle: "Saved plans", empty: "Nothing yet.", plan: "Recompute", delete: "Delete", makeOffline: "Prepare offline",
  navTitle: "Offline navigation", noPackage: "No offline package yet. Save a plan, then download it.", packageOld: "The package expired because the {layer} data is too old. Rebuild it when you have signal.",
  nextPoint: "Next point", bearing: "Bearing", toGo: "To go", arrived: "Arrived at point", markArrival: "Mark arrival", logCatch: "Log catch",
  weightKg: "Weight (kg)", speciesCaught: "Species", queue: "Sync queue", syncNow: "Sync now", syncOk: "Sent {n}, duplicates {d}",
  offline: "Offline", online: "Online", noGpsFix: "No GPS fix yet", straightLine: "Straight line to the next point; follow the waypoints in order and never cut across land.",
  email: "Email", password: "Password (min. 8)", name: "Name", signIn: "Sign in", signUp: "Sign up", signOut: "Sign out", hello: "Hello",
  noteApi: "Cannot reach the server", add: "Add", notForNav: "Not an official navigation tool. The depth map is coarse.",
};

const TABLES: Record<Lang, Record<Key, string>> = { id: ID, en: EN };

export const translate = (lang: Lang, key: Key, vars?: Record<string, string | number>): string => {
  let s = TABLES[lang][key];
  for (const [k, v] of Object.entries(vars ?? {})) s = s.replace(`{${k}}`, String(v));
  return s;
};

export interface I18n { lang: Lang; setLang: (l: Lang) => void; t: (key: Key, vars?: Record<string, string | number>) => string }
export const I18nContext = createContext<I18n>({ lang: "id", setLang: () => {}, t: (k) => k });
export const useI18n = () => useContext(I18nContext);
export const EN_KEYS = Object.keys(EN) as Key[];
export const ID_TABLE = ID;
