import { useEffect, useState, useSyncExternalStore, type ReactNode } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { Icon, Logo } from "../brand";
import { ErrorNote } from "../components";
import { hasToken } from "../api";
import { useI18n, type Key } from "../i18n";
import type { Lang } from "../types";
import { PasswordField, useAuthForm } from "./Account";
import { isNativeApp, APK_URL } from "./Download";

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

/* ---------- artwork: the mark and line icons of the front page (the photographs are image files) ---------- */

/** The mark as it appears on the front page: ring with two pointers, signal arcs, map pin, boat with flag, wave. */
export function GateMark({ tone }: { tone: "light" | "dark" }) {
  const main = tone === "light" ? "#fff" : "#0b3a66";
  return (
    <svg className="g-mark" viewBox="6 8 130 102" aria-hidden>
      <path d="M43 96a42 42 0 1157 0" fill="none" stroke={main} strokeWidth="7" />
      <path d="M8 64l17-9v18zM135 64l-17-9v18z" fill={main} />
      <path d="M51 23q20-14 42 0M60 33q12-7 24 0" fill="none" stroke="#10cdbd" strokeWidth="6" strokeLinecap="round" />
      <circle cx="71.5" cy="44" r="7" fill="none" stroke={tone === "light" ? "#e6fbff" : "#10b8b0"} strokeWidth="6" />
      <path d="M68 68h6v6h5v8H63v-8h5zM52 81h39l-6 13H58z" fill={main} />
      <path d="M82 72V56" stroke={main} strokeWidth="1.8" />
      <path d="M82 55l11 3-11 4z" fill="#e8747c" />
      <path d="M40 108c8-13 18-12 28-9s20-5 36-5c-6 12-14 11-24 9s-22 8-40 5z" fill="#10cdbd" />
    </svg>
  );
}

const line = { fill: "none", stroke: "currentColor", strokeWidth: 2.6, strokeLinecap: "round", strokeLinejoin: "round" } as const;
const Art = ({ children }: { children: ReactNode }) => <svg viewBox="0 0 48 48" aria-hidden>{children}</svg>;

const WIDE_ART = [
  <Art key="f"><path d="M5 24c6-9 16-11 25-4l12-8v24l-12-8c-9 7-19 5-25-4z" {...line} /><circle cx="14" cy="22" r="2" fill="currentColor" /></Art>,
  <Art key="w"><path d="M7 16c6-6 11 4 17 0s11-6 17 0M7 25c6-6 11 4 17 0s11-6 17 0M7 34c6-6 11 4 17 0s11-6 17 0" {...line} /></Art>,
  <Art key="p"><path d="M24 36s11-10 11-19a11 11 0 10-22 0c0 9 11 19 11 19z" {...line} /><circle cx="24" cy="17" r="3.5" {...line} /><path d="M14 36c-10 4 3 8 10 8s20-4 10-8" {...line} /></Art>,
];
const PHONE_ART = [
  <Art key="f"><path d="M6 31c6-9 17-10 25-4l10-6-3 10 3 10-10-6c-8 6-19 5-25-4z" {...line} /><circle cx="14" cy="30" r="1.8" fill="currentColor" /><path d="M16 14c5-5 13-5 18 0M21 19c2-2 6-2 8 0M26 29q3 3 0 6" {...line} /></Art>,
  <Art key="h"><path d="M32 5l9 16H23z" fill="currentColor" stroke="currentColor" strokeWidth="2" strokeLinejoin="round" /><path d="M32 11v4M32 18.5v.1" stroke="#0d5471" strokeWidth="2.4" strokeLinecap="round" /><path d="M6 27c4-4 8 3 12 0s8 4 12 0 8 3 12 0M6 34c4-4 8 3 12 0s8 4 12 0 8 3 12 0M6 41c4-4 8 3 12 0s8 4 12 0 8 3 12 0" {...line} /></Art>,
  <Art key="s"><path d="M17 16l8-8 8 8-8 8zM7 15l5-5 8 8-5 5zM29 27l5-5 8 8-5 5zM20 21l5 5M12 36l7-7M8 30c0 6 4 10 10 10" {...line} /><path d="M31 41c6 0 11-4 11-10M31 36c3 0 6-2 6-5" {...line} /></Art>,
];

const UserPlus = () => (
  <svg viewBox="0 0 32 28" aria-hidden><path d="M12 13a6 6 0 100-12 6 6 0 000 12zM2 26c0-13 20-13 20 0zM26 8v10M21 13h10" {...line} strokeWidth="2.2" /></svg>
);
const UserSolid = () => (
  <svg viewBox="0 0 24 28" aria-hidden><circle cx="12" cy="7" r="6.5" fill="currentColor" /><path d="M1 27c0-16 22-16 22 0z" fill="currentColor" /></svg>
);
const SailBoat = () => (
  <svg viewBox="0 0 40 36" aria-hidden><path d="M19 2v23H6zM22 8l11 17H22zM3 28h34l-6 7H9z" fill="currentColor" /></svg>
);

/** The teal ribbon under the photograph. It is traced from the design, in two halves so that wide screens stretch only the right one. */
function Wave() {
  return (
    <div className="g-wave" aria-hidden>
      <svg className="g-wave-l" viewBox="0 870 866 154" preserveAspectRatio="none">
        <defs>
          <linearGradient id="gw-l" x1="0" x2="1"><stop offset="0" stopColor="#0d9fae" /><stop offset=".55" stopColor="#1fe0d6" /><stop offset="1" stopColor="#10a9ad" /></linearGradient>
        </defs>
        <path className="g-sea" d="M0 935C200 975 300 992 420 989S640 970 768 953L866 941V1024H0Z" />
        <path fill="url(#gw-l)" d="M0 915C80 927 180 960 300 971S520 981 640 963S780 940 866 927V942C820 946 790 950 768 953C640 972 540 990 420 989S200 975 0 935Z" />
      </svg>
      <svg className="g-wave-r" viewBox="865 870 671 154" preserveAspectRatio="none">
        <defs>
          <linearGradient id="gw-r" x1="0" x2="1"><stop offset="0" stopColor="#10a9ad" /><stop offset=".62" stopColor="#22eadc" /><stop offset="1" stopColor="#0c8b9c" /></linearGradient>
        </defs>
        <path className="g-sea" d="M865 942C990 920 1100 907 1200 908S1420 925 1536 960V1024H865Z" />
        <path fill="url(#gw-r)" d="M865 927C1000 912 1180 888 1330 888S1480 900 1536 912V960C1440 928 1340 908 1220 908S990 920 865 942Z" />
      </svg>
    </div>
  );
}

function GetApp() {
  const { t } = useI18n();
  const go = useNavigate();
  if (isNativeApp()) return null;
  return (
    <div className="g-get">
      <button type="button" onClick={() => go("/download")}><Icon name="download" size={16} />{t("getApp")}</button>
      <small>{t("getAppNote")}</small>
    </div>
  );
}

/** Sign-in and sign-up on a glass card. */
function AuthCard({ onDone, onGuest }: { onDone: () => void; onGuest: () => void }) {
  const { t, lang, languages, setLang } = useI18n();
  const [remember, setRemember] = useState(true);
  const [note, setNote] = useState<"forgot" | "privacy" | null>(null);
  const f = useAuthForm({ remember, onDone });
  const signingIn = f.mode === "in";

  return (
    <div className="g-card">
      <div className="g-tabs" role="tablist">
        <button type="button" role="tab" aria-selected={signingIn} onClick={() => f.switchMode("in")}><UserSolid />{t("signIn")}</button>
        <button type="button" role="tab" aria-selected={!signingIn} onClick={() => f.switchMode("up")}><UserPlus />{t("signUp")}</button>
      </div>
      <h2>{t(signingIn ? "gateLoginTitle" : "gateRegisterTitle")}</h2>
      <p className="g-lead">{t(signingIn ? "gateLoginLead" : "registerLead")}</p>
      <form className={signingIn ? "" : "g-register"} onSubmit={f.submit}>
        {!signingIn && (
          <div className="field"><Icon name="user" /><input value={f.name} onChange={(e) => f.setName(e.target.value)} required placeholder={t("fullName")} aria-label={t("fullName")} autoComplete="name" /></div>
        )}
        <div className="field"><Icon name="mail" /><input type="email" value={f.email} onChange={(e) => f.setEmail(e.target.value)} required placeholder={t("gateEmail")} aria-label={t("gateEmail")} autoComplete="email" /></div>
        <PasswordField id="g-pw" value={f.password} onChange={f.setPassword} placeholder={t("gatePassword")} autoComplete={signingIn ? "current-password" : "new-password"} slashWhenHidden />
        {signingIn ? (
          <div className="g-row">
            <label><input type="checkbox" checked={remember} onChange={(e) => setRemember(e.target.checked)} />{t("rememberMe")}</label>
            <button type="button" onClick={() => setNote("forgot")}>{t("forgotPassword")}</button>
          </div>
        ) : (
          <>
            <PasswordField id="g-pw2" value={f.confirm} onChange={f.setConfirm} placeholder={t("confirmPassword")} autoComplete="new-password" slashWhenHidden />
            <div className="field"><Icon name="globe" />
              <select aria-label={t("language")} value={lang} onChange={(e) => setLang(e.target.value as Lang)}>{languages.map((l) => <option key={l} value={l}>{t(`langName_${l}` as Key)}</option>)}</select>
            </div>
            <div className="g-row">
              <label><input type="checkbox" checked={f.agree} onChange={(e) => f.setAgree(e.target.checked)} />{t("agreePrivacy")}</label>
              <button type="button" onClick={() => setNote("privacy")}>{t("privacyPolicy")}</button>
            </div>
          </>
        )}
        <ErrorNote error={f.error} />
        <button className="g-main" disabled={f.busy}>{t(signingIn ? "signIn" : "signUp")}<Icon name="arrow" /></button>
      </form>
      {signingIn && (
        <>
          <div className="g-or"><span>{t("orWord")}</span></div>
          <button type="button" className="g-new" onClick={() => f.switchMode("up")}>{t("newAccount")}</button>
        </>
      )}
      <button type="button" className="g-try" onClick={onGuest}><SailBoat />{t("tryFree")}</button>
      {note && (
        <div className="g-note" role="dialog" aria-modal="true">
          <div>
            {note === "forgot" ? <p>{t("forgotNote")}</p> : <><h3>{t("privacyPolicy")}</h3><p>{t("privacy1")}</p><p>{t("privacy2")}</p><p>{t("privacy3")}</p></>}
            <button type="button" autoFocus onClick={() => setNote(null)}>{t("closeNote")}</button>
          </div>
        </div>
      )}
    </div>
  );
}

const WIDE = "(min-width: 900px)";
const useWide = () =>
  useSyncExternalStore(
    (changed) => {
      const q = window.matchMedia(WIDE);
      q.addEventListener("change", changed);
      return () => q.removeEventListener("change", changed);
    },
    () => window.matchMedia(WIDE).matches,
  );

const FEATURES = ["landF1", "landF2", "landF3"] as const;

function Features({ art }: { art: ReactNode[] }) {
  const { t } = useI18n();
  return (
    <ul className="g-feat">
      {FEATURES.map((key, i) => {
        const [first, second] = splitLabel(t(key));
        return <li key={key}><span>{art[i]}</span><b>{first}<br />{second}</b></li>;
      })}
    </ul>
  );
}

/** Two balanced lines, as in the design: "Arus Laut & / Potensi Bahaya". */
function splitLabel(text: string): [string, string] {
  const words = text.split(" ");
  let cut = 1;
  for (let i = 2; i < words.length; i++) {
    const longest = (n: number) => Math.max(words.slice(0, n).join(" ").length, words.slice(n).join(" ").length);
    if (longest(i) < longest(cut)) cut = i;
  }
  return [words.slice(0, cut).join(" "), words.slice(cut).join(" ")];
}

/**
 * The front page. Wide screens show the pitch and the sign-in card together; phones show a landing page first
 * and the card after "Start". `onSeen` leaves the page.
 */
export function Welcome({ onSeen }: { onSeen: () => void }) {
  const { t } = useI18n();
  const go = useNavigate();
  const { state } = useLocation();
  const wide = useWide();
  const signing = (state as { gate?: string } | null)?.gate === "auth";
  const enter = () => { onSeen(); go("/", { replace: true }); };
  const card = hasToken()
    ? <div className="g-card g-in">
        <h2>{t("landSignedIn")}</h2>
        <button type="button" className="g-main" onClick={enter}>{t("landOpenApp")}<Icon name="arrow" /></button>
        {!isNativeApp() && <>
          <hr />
          <h3><Icon name="download" size={20} />{t("dlModels")}</h3>
          <p>{t("dlModelsLead")}</p>
          <a className="g-main g-dl" href={APK_URL} download><Icon name="download" />{t("dlButton")}</a>
          <button type="button" className="g-demo" onClick={() => go("/download")}>{t("landSeeModels")}</button>
        </>}
      </div>
    : <AuthCard onDone={enter} onGuest={enter} />;

  if (wide) {
    return (
      <div className="gate wide">
        <img className="g-photo" src="/gate-fisher.webp" alt="" />
        <Wave />
        <header className="g-brand">
          <GateMark tone="light" />
          <div><span>MITAUNGKOT</span><em>{t("landTag")}</em></div>
        </header>
        <main className="g-copy">
          <h1>{t("gateTitle1")}<em>{t("gateTitle2")}</em></h1>
          <p>{t("gateBody")}</p>
          <Features art={WIDE_ART} />
        </main>
        {card}
        <p className="g-slogan">{t("welcomeTag")}</p>
        <GetApp />
      </div>
    );
  }

  return (
    <div className={`gate phone ${signing ? "auth" : "home"}`}>
      {signing && <button type="button" className="g-back" onClick={() => go(-1)}><Icon name="arrow" size={18} className="flip" />{t("goBack")}</button>}
      <header className="g-brand">
        <GateMark tone="dark" />
        <span>MITAUNGKOT</span>
        <em>{t("landTag")}</em>
      </header>
      {signing ? card : (
        <main className="g-hero">
          <svg className="g-crest" viewBox="0 0 400 46" preserveAspectRatio="none" aria-hidden>
            <path d="M0 0H400V12C360 4 335 34 290 28S230 2 180 14S90 46 50 30S10 18 0 24Z" fill="#35b4cf" opacity=".45" />
            <path d="M0 0H400V6C350 2 330 20 290 16S220 -2 170 8S80 30 40 18S10 10 0 14Z" fill="#8fe4ee" opacity=".55" />
          </svg>
          <h1>{t("landTitle1")}<em>{t("landTitle2")}</em></h1>
          <svg className="g-swoosh" viewBox="0 0 120 14" aria-hidden><path d="M3 11c24-14 44-2 64-4s30-8 50-5c-22 2-30 9-52 9S30 5 3 11z" fill="#2fd8c8" /></svg>
          <p>{t("landBody")}</p>
          {hasToken() ? <button type="button" className="g-main" onClick={enter}>{t("landOpenApp")}<Icon name="arrow" /></button> : <>
            <button type="button" className="g-main" onClick={() => go("/", { state: { gate: "auth" } })}>{t("landStart")}<Icon name="arrow" /></button>
            <button type="button" className="g-demo" onClick={enter}>{t("landDemo")}</button></>}
          <Features art={PHONE_ART} />
          <div className="g-scene">
            <img src="/gate-boat.webp" alt="" />
            <p className="g-slogan">{t("welcomeTag")}</p>
          </div>
        </main>
      )}
      <GetApp />
    </div>
  );
}
