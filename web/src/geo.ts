const EARTH_KM = 6371.0088;
export const NM_KM = 1.852;
const rad = (d: number) => (d * Math.PI) / 180;

export function haversineKm(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const a = Math.sin(rad(lat2 - lat1) / 2) ** 2 + Math.cos(rad(lat1)) * Math.cos(rad(lat2)) * Math.sin(rad(lon2 - lon1) / 2) ** 2;
  return 2 * EARTH_KM * Math.asin(Math.min(1, Math.sqrt(a)));
}

export function bearingDeg(lat1: number, lon1: number, lat2: number, lon2: number): number {
  const dl = rad(lon2 - lon1);
  const y = Math.sin(dl) * Math.cos(rad(lat2));
  const x = Math.cos(rad(lat1)) * Math.sin(rad(lat2)) - Math.sin(rad(lat1)) * Math.cos(rad(lat2)) * Math.cos(dl);
  return ((Math.atan2(y, x) * 180) / Math.PI + 360) % 360;
}

const POINTS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
export const compassPoint = (deg: number): string => POINTS[Math.round(deg / 45) % 8];

/** Equirectangular projection into a viewBox; fine at the scale of a fishing region. */
export function makeProjector(bbox: [number, number, number, number], width: number) {
  const [west, south, east, north] = bbox;
  const k = Math.cos(rad((south + north) / 2));
  const height = ((north - south) / ((east - west) * k)) * width;
  return {
    width,
    height,
    x: (lon: number) => ((lon - west) / (east - west)) * width,
    y: (lat: number) => ((north - lat) / (north - south)) * height,
  };
}
