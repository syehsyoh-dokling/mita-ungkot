import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { Icon, IconTile, Logo } from "../brand";
import { useI18n } from "../i18n";

/** Shown once per session while the app checks itself. */
export function Splash({ onDone }: { onDone: () => void }) {
  const { t } = useI18n();
  useEffect(() => {
    const id = setTimeout(onDone, 1200);
    return () => clearTimeout(id);
  }, [onDone]);
  return (
    <div className="splash" style={{ background: "linear-gradient(180deg,#cdeef8 0%,#eaf7fc 45%,#0b3a66 70%,#072b4d 100%)" }}>
      <Logo size={150} stacked />
      <div style={{ width: "100%" }}>
        <p style={{ margin: "0 0 14px", color: "#fff", fontWeight: 700 }}>{t("splashTag")}</p>
        <div className="loading"><div className="spinner" /><span>{t("checkingApp")}</span></div>
      </div>
    </div>
  );
}

/** A fishing boat at sunset, drawn in SVG so it is sharp at any size and works offline. */
function SunsetScene() {
  return (
    <svg className="scene" viewBox="0 0 400 250" role="img" aria-label="Fishing boat at sunset" preserveAspectRatio="xMidYMid slice">
      <defs>
        <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#7cc9e8" /><stop offset=".5" stopColor="#bfe3ef" /><stop offset=".78" stopColor="#ffd9a8" /><stop offset="1" stopColor="#ffb878" />
        </linearGradient>
        <radialGradient id="sun" cx=".5" cy=".5" r=".5"><stop offset="0" stopColor="#fff6d8" /><stop offset=".45" stopColor="#ffd27a" stopOpacity=".9" /><stop offset="1" stopColor="#ffb25a" stopOpacity="0" /></radialGradient>
        <linearGradient id="sea" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#1f9bb5" /><stop offset=".5" stopColor="#0e6f93" /><stop offset="1" stopColor="#0b4a78" /></linearGradient>
        <linearGradient id="glint" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#ffe3a8" stopOpacity=".85" /><stop offset="1" stopColor="#ffe3a8" stopOpacity="0" /></linearGradient>
      </defs>
      <rect width="400" height="250" fill="url(#sky)" />
      <circle cx="290" cy="140" r="70" fill="url(#sun)" />
      <g fill="#fff" opacity=".75">
        <ellipse cx="70" cy="60" rx="60" ry="9" /><ellipse cx="105" cy="52" rx="38" ry="8" /><ellipse cx="320" cy="46" rx="52" ry="7" /><ellipse cx="345" cy="38" rx="30" ry="6" />
      </g>
      <path d="M250 150 L292 126 L322 138 L346 128 L400 150 Z" fill="#4f7f86" opacity=".85" />
      <path d="M270 150 L304 134 L330 143 L360 134 L400 150 Z" fill="#2f6672" opacity=".9" />
      <rect y="148" width="400" height="102" fill="url(#sea)" />
      <path d="M262 150 H322 L336 250 H248 Z" fill="url(#glint)" />
      <g stroke="#bfeaf2" strokeWidth="1.3" fill="none" opacity=".55" strokeLinecap="round">
        <path d="M20 170 q10 -4 20 0 t20 0" /><path d="M300 176 q10 -4 20 0 t20 0" /><path d="M60 196 q12 -5 24 0 t24 0" /><path d="M250 206 q12 -5 24 0 t24 0" />
      </g>
      <g transform="translate(34 0)">
        <path d="M52 168 L58 190 Q120 202 214 190 L226 166 Z" fill="#0b3a66" />
        <path d="M52 168 L226 166 L224 172 L53 174 Z" fill="#d94a3d" />
        <path d="M60 160 H200 L214 166 H52 Z" fill="#f4f1e8" />
        <rect x="96" y="128" width="64" height="32" rx="3" fill="#f4f1e8" />
        <rect x="104" y="136" width="14" height="12" rx="2" fill="#0b3a66" /><rect x="124" y="136" width="14" height="12" rx="2" fill="#0b3a66" /><rect x="144" y="136" width="10" height="12" rx="2" fill="#0b3a66" />
        <rect x="92" y="122" width="72" height="8" rx="2" fill="#d94a3d" />
        <path d="M128 122 V92" stroke="#0b3a66" strokeWidth="3" /><path d="M128 94 L156 100 L128 106 Z" fill="#d94a3d" />
        <path d="M70 166 V112 M70 118 L28 160 M70 118 L108 160" stroke="#0b3a66" strokeWidth="2.2" fill="none" />
        <path d="M60 200 Q140 210 220 198" stroke="#bfeaf2" strokeWidth="2" fill="none" opacity=".7" />
      </g>
      <path d="M0 214 q50 -16 100 0 t100 0 t100 0 t100 0 V250 H0 Z" fill="#0f7f9c" opacity=".85" />
      <path d="M0 226 q50 -14 100 0 t100 0 t100 0 t100 0 V250 H0 Z" fill="#12a5b5" opacity=".9" />
      <path d="M0 238 q50 -12 100 0 t100 0 t100 0 t100 0 V250 H0 Z" fill="#0b4a78" />
    </svg>
  );
}

export function Welcome({ onSeen }: { onSeen: () => void }) {
  const { t } = useI18n();
  const go = useNavigate();
  const start = (to: string) => { onSeen(); go(to); };
  return (
    <div className="welcome">
      <svg className="swoosh" viewBox="0 0 400 90" preserveAspectRatio="none" aria-hidden="true">
        <path d="M0 0 H400 V30 Q300 80 190 40 Q90 8 0 60 Z" fill="#17b8b5" opacity=".55" />
        <path d="M0 0 H400 V12 Q290 62 180 24 Q90 0 0 38 Z" fill="#0f8fa8" opacity=".7" />
      </svg>
      <div className="hero"><Logo size={120} stacked /></div>
      <div className="scene-wrap"><SunsetScene /></div>
      <div className="copy">
        <h1>{t("welcomeTitle1")}<em>{t("welcomeTitle2")}</em></h1>
        <p>{t("welcomeBody")}</p>
        <div className="feat">
          <div><IconTile name="layers" /><span>{t("feat1")}</span></div>
          <div><IconTile name="download" /><span>{t("feat2")}</span></div>
          <div><IconTile name="gps" /><span>{t("feat3")}</span></div>
        </div>
        <button className="primary teal wide" onClick={() => start("/account")}>{t("startUsing")} <Icon name="arrow" /></button>
        <button className="btn-light-link" onClick={() => start("/")}>{t("exploreDemo")}</button>
        <p className="tagline">{t("welcomeTag")}</p>
        <button className="get-app" onClick={() => start("/download")}><Icon name="download" size={18} /> {t("getApp")}</button>
        <small className="get-app-note">{t("getAppNote")}</small>
      </div>
    </div>
  );
}
