import type { ReactNode } from "react";
import { useI18n } from "./i18n";

/** The Mitaungkot mark: compass ring, boat with flag, signal arcs over a map pin, waves. Drawn here so it scales and works offline. */
export function LogoMark({ size = 72 }: { size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 200 200" role="img" aria-label="Mitaungkot" className="logo-mark">
      <path d="M100 8l10 22H90z" fill="#0b3a66" />
      <path d="M8 100l22-10v20zM192 100l-22-10v20z" fill="#0b3a66" />
      <path d="M52 150a64 64 0 1196 0" fill="none" stroke="#0b3a66" strokeWidth="9" strokeLinecap="round" />
      <path d="M80 52a30 30 0 0140 0M70 42a45 45 0 0160 0" fill="none" stroke="#19c3b1" strokeWidth="6" strokeLinecap="round" />
      <path d="M100 82c-9 0-15-6-15-14s6-14 15-14 15 6 15 14-6 14-15 14z" fill="#19c3b1" />
      <circle cx="100" cy="68" r="5" fill="#fff" />
      <path d="M118 100v-14M118 86l14 3-14 4" stroke="#0b3a66" strokeWidth="3" fill="#e0373c" />
      <path d="M70 120h58l-8 22H78z" fill="#0b3a66" />
      <path d="M84 120v-14h24v14M92 106v-8h8v8" fill="#0b3a66" />
      <path d="M62 150c14-10 28 8 44-2s28 4 40-4l-6 14c-14 8-30-6-44 2s-28-2-40 4z" fill="#19c3b1" />
    </svg>
  );
}

export function Logo({ size = 64, stacked = false }: { size?: number; stacked?: boolean }) {
  return (
    <div className={`logo ${stacked ? "stacked" : ""}`}>
      <LogoMark size={size} />
      <div className="logo-text">
        <span className="wordmark">MITAUNGKOT</span>
      </div>
    </div>
  );
}

/** Waves, a small boat and a headland: the footer picture used on every screen. */
export function SeaFooter() {
  return (
    <div className="sea-footer" aria-hidden>
      <svg viewBox="0 0 800 200" preserveAspectRatio="xMidYMax slice">
        <defs>
          <linearGradient id="sf-sea" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#4fc3e8" />
            <stop offset="1" stopColor="#0b4f86" />
          </linearGradient>
          <linearGradient id="sf-sky" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#bfe9f7" stopOpacity="0" />
            <stop offset="1" stopColor="#bfe9f7" />
          </linearGradient>
        </defs>
        <rect width="800" height="200" fill="url(#sf-sky)" />
        <ellipse cx="600" cy="92" rx="70" ry="10" fill="#fff" opacity=".7" />
        <ellipse cx="660" cy="84" rx="50" ry="8" fill="#fff" opacity=".6" />
        <path d="M470 120c60-36 110-44 150-26 40-26 110-14 180 22v40H470z" fill="#4f8f7a" />
        <path d="M0 138c120-20 220 14 340-4s300-10 460 8v58H0z" fill="url(#sf-sea)" />
        <path d="M0 158c110-14 210 12 330-2s320 0 470 12v32H0z" fill="#1fb3c9" opacity=".55" />
        <g transform="translate(120 96)">
          <path d="M0 40h118l-14 30H18z" fill="#1d4f91" />
          <path d="M10 40h104l-4 8H14z" fill="#e0373c" />
          <path d="M26 40V16h54v24M40 16V4h24v12" fill="#fff" />
          <path d="M30 22h46M34 30h38" stroke="#0b3a66" strokeWidth="3" />
          <path d="M96 40V6M96 6l22 6-22 6" stroke="#0b3a66" strokeWidth="2.5" fill="#e0373c" />
          <path d="M-8 74c20-6 40 6 62-2s46 2 70-4" stroke="#fff" strokeWidth="4" fill="none" strokeLinecap="round" opacity=".85" />
        </g>
        <path d="M0 176c120-12 220 8 340-2s300-6 460 6v20H0z" fill="#0b3a66" />
      </svg>
    </div>
  );
}

const PATHS: Record<string, string> = {
  spark: "M10 4l2 6 6 2-6 2-2 6-2-6-6-2 6-2zM18 3v4M16 5h4",
  home: "M3 11l9-8 9 8M5 10v10h14V10",
  map: "M9 4L3 6v14l6-2 6 2 6-2V4l-6 2-6-2zM9 4v14M15 6v14",
  calendar: "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4",
  user: "M12 12a4 4 0 100-8 4 4 0 000 8zM4 21a8 8 0 0116 0",
  port: "M3 9l9-5 9 5zM6 9v9M10 9v9M14 9v9M18 9v9M3 20h18",
  pin: "M12 21s7-6.2 7-11a7 7 0 10-14 0c0 4.8 7 11 7 11zM12 12a2.5 2.5 0 100-5 2.5 2.5 0 000 5z",
  fish: "M3 12c3-5 8-6 12-3l5-2-1.5 5L20 17l-5-2c-4 3-9 2-12-3z",
  mail: "M3 6h18v12H3zM3 7l9 7 9-7",
  lock: "M6 11h12v9H6zM8 11V8a4 4 0 018 0v3",
  eye: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 15a3 3 0 100-6 3 3 0 000 6z",
  eyeoff: "M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM3 3l18 18",
  wifi: "M2 9a15 15 0 0120 0M5 12.5a10 10 0 0114 0M8.5 16a5 5 0 017 0M12 19.5h.01",
  wifioff: "M2 9a15 15 0 0120 0M5 12.5a10 10 0 0114 0M8.5 16a5 5 0 017 0M3 3l18 18",
  download: "M12 3v12M7 11l5 5 5-5M4 21h16",
  sync: "M3 12a9 9 0 0115-6.7L21 8M21 3v5h-5M21 12a9 9 0 01-15 6.7L3 16M3 21v-5h5",
  check: "M5 12l5 5 9-10",
  navigate: "M3 11l18-8-8 18-2-8-8-2z",
  scale: "M6 20h12l-1.5-11h-9zM12 9a2 2 0 100-4 2 2 0 000 4z",
  note: "M8 4h8v3H8zM6 5H5v16h14V5h-1M9 12h6M9 16h6",
  shield: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6zM9 12l2 2 4-4",
  stop: "M6 6h12v12H6z",
  layers: "M12 3l9 5-9 5-9-5zM3 13l9 5 9-5",
  cloud: "M7 18a4 4 0 010-8 5.5 5.5 0 0110.5 1.5A3.5 3.5 0 0117 18z",
  arrow: "M5 12h14M13 6l6 6-6 6",
  chevron: "M9 6l6 6-6 6",
  info: "M12 8h.01M11 12h1v5h1M12 21a9 9 0 100-18 9 9 0 000 18z",
  gps: "M12 3v3M12 18v3M3 12h3M18 12h3M12 16a4 4 0 100-8 4 4 0 000 8z",
  globe: "M12 21a9 9 0 100-18 9 9 0 000 18zM3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18",
  clock: "M12 21a9 9 0 100-18 9 9 0 000 18zM12 7v5l3 2",
  boat: "M3 15h18l-3 5H6zM7 15V9h8v6M10 9V5h3v4",
  camera: "M4 8h4l2-3h4l2 3h4v12H4zM12 17a3.5 3.5 0 100-7 3.5 3.5 0 000 7z",
  warn: "M12 3l10 18H2zM12 10v5M12 18h.01",
  bell: "M6 16v-5a6 6 0 0112 0v5l2 2H4zM10 21h4",
  mic: "M12 3a3 3 0 00-3 3v5a3 3 0 006 0V6a3 3 0 00-3-3zM5 11a7 7 0 0014 0M12 18v3",
  compass: "M12 21a9 9 0 100-18 9 9 0 000 18zM15.5 8.5l-2 5-5 2 2-5z",
  waves: "M2 8c3-3 5 3 10 0s7-3 10 0M2 13c3-3 5 3 10 0s7-3 10 0M2 18c3-3 5 3 10 0s7-3 10 0",
  history: "M4 12a8 8 0 108-8 8 8 0 00-7 4M4 3v5h5M12 8v4l3 2",
  gear: "M12 9a3 3 0 100 6 3 3 0 000-6zM12 2v3M12 19v3M4.9 4.9L7 7M17 17l2.1 2.1M2 12h3M19 12h3M4.9 19.1L7 17M17 7l2.1-2.1",
  help: "M4 14v-2a8 8 0 0116 0v2M4 14h4v6H6a2 2 0 01-2-2zM20 14h-4v6h2a2 2 0 002-2z",
  sun: "M12 16a4 4 0 100-8 4 4 0 000 8zM12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2",
  partly: "M8 8a3 3 0 014-3M8 2v1M3 4l1 1M2 9h1M9 20a4 4 0 010-8 5 5 0 019.5 1.5A3.3 3.3 0 0118 20z",
  fog: "M7 12a5 5 0 019.6-2A3.5 3.5 0 0118 16M3 16h12M6 20h14",
  rain: "M7 15a4 4 0 010-8 5.5 5.5 0 0110.5 1.5A3.5 3.5 0 0117 15zM8 18l-1 3M13 18l-1 3M18 18l-1 3",
  storm: "M7 14a4 4 0 010-8 5.5 5.5 0 0110.5 1.5A3.5 3.5 0 0117 14M12 12l-3 5h4l-2 5",
  wind: "M3 9h11a3 3 0 10-3-3M3 14h15a3 3 0 11-3 3M3 19h6",
  drop: "M12 3c4 5 6 8 6 11a6 6 0 01-12 0c0-3 2-6 6-11z",
};

export function Icon({ name, size = 22, className = "" }: { name: keyof typeof PATHS | string; size?: number; className?: string }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className={`icon ${className}`} aria-hidden>
      <path d={PATHS[name] ?? PATHS.info} />
    </svg>
  );
}

/** A tile with an icon: the leading element of most cards. */
export function IconTile({ name, tone = "teal" }: { name: string; tone?: "teal" | "navy" | "amber" | "red" }) {
  return <span className={`tile ${tone}`}><Icon name={name} size={26} /></span>;
}

export function Screen({ title, lead, children, back }: { title?: string; lead?: string; children: ReactNode; back?: () => void }) {
  const { t } = useI18n();
  return (
    <section className="screen">
      {(title || back) && (
        <div className="screen-head">
          {back && <button className="round" onClick={back} aria-label={t("goBack")}><Icon name="arrow" className="flip" /></button>}
          <div>
            {title && <h2>{title}</h2>}
            {lead && <p className="lead">{lead}</p>}
          </div>
        </div>
      )}
      {children}
    </section>
  );
}
