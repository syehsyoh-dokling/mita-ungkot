import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { Icon, Logo, LogoMark } from "../brand";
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

const stroke = { fill: "none", stroke: "#e8fbff", strokeWidth: 2.4, strokeLinecap: "round", strokeLinejoin: "round" } as const;

function FishIcon() {
  return (
    <svg viewBox="0 0 48 48" width="34" height="34" aria-hidden>
      <path d="M8 30c5-8 14-10 22-6 3 1.5 5 3.5 8 6-3 2.5-5 4.5-8 6-8 4-17 2-22-6z" {...stroke} />
      <path d="M38 30l5-5v10z" {...stroke} /><circle cx="17" cy="29" r="1.4" fill="#e8fbff" />
      <path d="M16 15c3-3 8-3 11 0M19 18.5c2-1.8 5-1.8 7 0" {...stroke} />
    </svg>
  );
}
function HazardIcon() {
  return (
    <svg viewBox="0 0 48 48" width="34" height="34" aria-hidden>
      <path d="M31 6l8 14H23z" {...stroke} /><path d="M31 11v4.5M31 18v.1" {...stroke} />
      <path d="M5 28c4-4 8 4 12 0s8 4 12 0 8 4 12 0M5 37c4-4 8 4 12 0s8 4 12 0 8 4 12 0" {...stroke} />
    </svg>
  );
}
function SatelliteIcon() {
  return (
    <svg viewBox="0 0 48 48" width="34" height="34" aria-hidden>
      <rect x="17" y="17" width="14" height="14" rx="2" transform="rotate(45 24 24)" {...stroke} />
      <path d="M12 12l8 8M28 28l8 8M9 21l-3 3 6 6 3-3M39 27l3-3-6-6-3 3" {...stroke} />
      <path d="M30 40c4 0 8-4 8-8M30 44c7 0 12-5 12-12" {...stroke} />
    </svg>
  );
}

/** Calm daytime sea with a fishing boat under the Indonesian flag, drawn in SVG so it is sharp everywhere and works offline. */
function SeaScene() {
  return (
    <svg className="sea-scene" viewBox="0 0 400 300" preserveAspectRatio="xMidYMax meet" role="img" aria-label="Fishing boat at sea">
      <defs>
        <linearGradient id="ls-sky" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#0a3459" /><stop offset=".3" stopColor="#2f78b0" /><stop offset=".7" stopColor="#a9d9ee" /><stop offset="1" stopColor="#d6eef7" />
        </linearGradient>
        <linearGradient id="ls-sea" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#3b9cc4" /><stop offset=".35" stopColor="#176a9c" /><stop offset="1" stopColor="#0a3a66" /></linearGradient>
        <linearGradient id="ls-glint" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor="#fff" stopOpacity=".9" /><stop offset="1" stopColor="#fff" stopOpacity="0" /></linearGradient>
      </defs>
      <rect width="400" height="300" fill="url(#ls-sky)" />
      <g fill="#fff">
        <ellipse cx="38" cy="126" rx="42" ry="14" opacity=".9" /><ellipse cx="66" cy="114" rx="26" ry="13" opacity=".95" /><ellipse cx="20" cy="118" rx="22" ry="12" />
        <ellipse cx="372" cy="122" rx="40" ry="13" opacity=".9" /><ellipse cx="350" cy="110" rx="24" ry="12" opacity=".95" /><ellipse cx="392" cy="116" rx="20" ry="11" />
      </g>
      <path d="M0 160 L40 146 L90 158 L140 144 L190 160 V170 H0Z" fill="#5f97c0" opacity=".75" />
      <path d="M200 164 L250 148 L300 160 L350 142 L400 156 V170 H200Z" fill="#4c86b2" opacity=".8" />
      <rect y="158" width="400" height="142" fill="url(#ls-sea)" />
      <path d="M60 160 H190 L150 300 H20 Z" fill="url(#ls-glint)" opacity=".5" />
      <g stroke="#cdeefa" strokeWidth="1.4" strokeLinecap="round" opacity=".55" fill="none">
        <path d="M30 190h14M70 204h22M120 182h12M16 226h26M96 244h18M150 216h20M60 268h30M20 282h18M330 210h20M300 270h26" />
      </g>
      <g>
        <path d="M232 218 L242 244 Q300 252 352 236 L366 214 Z" fill="#12385f" />
        <path d="M232 218 H366 L364 224 H234 Z" fill="#c63a35" />
        <rect x="270" y="190" width="54" height="28" rx="3" fill="#e9eef2" />
        <rect x="278" y="197" width="11" height="9" rx="1.5" fill="#12385f" /><rect x="295" y="197" width="11" height="9" rx="1.5" fill="#12385f" /><rect x="311" y="197" width="9" height="9" rx="1.5" fill="#12385f" />
        <rect x="266" y="184" width="62" height="7" rx="2" fill="#c63a35" />
        <path d="M298 184 V150" stroke="#12385f" strokeWidth="2.6" />
        <rect x="298" y="150" width="26" height="8" fill="#e8312f" /><rect x="298" y="158" width="26" height="8" fill="#fff" />
        <path d="M248 222 V168 M248 172 L226 214 M248 172 L276 214" stroke="#12385f" strokeWidth="2" fill="none" />
        <path d="M228 246 Q290 258 360 240" stroke="#e8fbff" strokeWidth="2.4" fill="none" opacity=".8" />
        <path d="M222 250 q-12 4 -22 10 M370 244 q14 3 26 9" stroke="#e8fbff" strokeWidth="2" fill="none" opacity=".6" strokeLinecap="round" />
      </g>
      <path d="M0 262 q50 -14 100 0 t100 0 t100 0 t100 0 V300 H0Z" fill="#0f5d93" opacity=".6" />
      <path d="M0 278 q50 -12 100 0 t100 0 t100 0 t100 0 V300 H0Z" fill="#0a3a66" opacity=".85" />
    </svg>
  );
}

export function Welcome({ onSeen }: { onSeen: () => void }) {
  const { t } = useI18n();
  const go = useNavigate();
  const start = (to: string) => { onSeen(); go(to); };
  return (
    <div className="landing">
      <header className="l-brand">
        <LogoMark size={86} />
        <span className="wordmark">MITAUNGKOT</span>
        <div className="l-tag"><i /><span>{t("landTag")}</span><i /></div>
      </header>

      <main className="l-card">
        <div className="l-copy">
          <h1>{t("landTitle1")}<em>{t("landTitle2")}</em></h1>
          <svg className="l-underline" viewBox="0 0 260 14" aria-hidden><path d="M4 9c50-9 150-9 252-2" fill="none" stroke="#2fd8c8" strokeWidth="3.5" strokeLinecap="round" /></svg>
          <p>{t("landBody")}</p>
          <button className="primary teal wide l-cta" onClick={() => start("/account")}>{t("landStart")} <Icon name="arrow" /></button>
          <button className="l-demo" onClick={() => start("/")}>{t("landDemo")}</button>
          <div className="l-feat">
            <div><span className="l-ico"><FishIcon /></span><b>{t("landF1")}</b></div>
            <div><span className="l-ico"><HazardIcon /></span><b>{t("landF2")}</b></div>
            <div><span className="l-ico"><SatelliteIcon /></span><b>{t("landF3")}</b></div>
          </div>
          <button className="get-app" onClick={() => start("/download")}><Icon name="download" size={18} /> {t("getApp")}</button>
          <small className="get-app-note">{t("getAppNote")}</small>
        </div>
        <div className="l-scene">
          <SeaScene />
          <p className="l-slogan"><i /><span>{t("welcomeTag")}</span><i /></p>
        </div>
      </main>
    </div>
  );
}
