import { useState } from "react";
import { Link } from "react-router-dom";
import { api, ApiError } from "../api";
import { Icon } from "../brand";
import { isNativeApp } from "./Download";
import { ErrorNote } from "../components";
import { useI18n, type Key } from "../i18n";
import { useSession } from "../state";
import type { Lang } from "../types";

function GetApp() {
  const { t } = useI18n();
  if (isNativeApp()) return null;
  return (
    <Link to="/download" className="card tint item" style={{ textDecoration: "none", borderBottom: 0 }}>
      <span className="tile navy"><Icon name="download" size={26} /></span>
      <div className="grow"><b>{t("dlMenu")}</b><span className="muted small">{t("dlMenuNote")}</span></div>
      <Icon name="chevron" />
    </Link>
  );
}

export function PasswordField({ value, onChange, placeholder, autoComplete, id, slashWhenHidden = false }: { value: string; onChange: (v: string) => void; placeholder: string; autoComplete: string; id: string; slashWhenHidden?: boolean }) {
  const [shown, setShown] = useState(false);
  const { t } = useI18n();
  return (
    <div className="field">
      <Icon name="lock" />
      <input id={id} type={shown ? "text" : "password"} minLength={8} value={value} onChange={(e) => onChange(e.target.value)} required placeholder={placeholder} autoComplete={autoComplete} aria-label={placeholder} />
      <button type="button" onClick={() => setShown(!shown)} aria-label={shown ? t("hidePassword") : t("showPassword")}><Icon name={shown !== slashWhenHidden ? "eyeoff" : "eye"} /></button>
    </div>
  );
}

/** Sign-in and registration state, shared by the account page and the front page. */
export function useAuthForm({ remember = true, onDone }: { remember?: boolean; onDone?: () => void } = {}) {
  const { t } = useI18n();
  const { signIn } = useSession();
  const [mode, setMode] = useState<"in" | "up">("in");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [agree, setAgree] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const switchMode = (m: "in" | "up") => { setMode(m); setError(null); };

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (mode === "up") {
      if (password !== confirm) { setError(t("passwordMismatch")); return; }
      if (!agree) { setError(t("mustAgree")); return; }
    }
    setBusy(true);
    try {
      const res = mode === "in" ? await api.login(email, password) : await api.register(name, email, password);
      signIn(res.access_token, res.user, remember);
      onDone?.();
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err);
      const status = err instanceof ApiError ? err.status : -1;
      setError(status === 0 ? t("noteApi") : status === 401 ? t("badLogin") : status === 409 ? t("emailTaken") : message);
    } finally {
      setBusy(false);
    }
  };

  return { mode, switchMode, name, setName, email, setEmail, password, setPassword, confirm, setConfirm, agree, setAgree, error, busy, submit };
}

export function Account() {
  const { t, lang, languages, setLang } = useI18n();
  const { user, signOut } = useSession();
  const { mode, switchMode, name, setName, email, setEmail, password, setPassword, confirm, setConfirm, agree, setAgree, error, busy, submit } = useAuthForm();

  if (user) {
    return (
      <section className="screen">
        <GetApp />
        <div className="card">
          <div className="item">
            <span className="tile navy"><Icon name="user" size={26} /></span>
            <div className="grow"><b>{t("hello")}, {user.name}</b><span className="muted small">{user.email}</span></div>
          </div>
          <Link to="/history" className="item" style={{ textDecoration: "none", borderBottom: 0 }}>
            <span className="tile navy"><Icon name="calendar" size={26} /></span>
            <div className="grow"><b>{t("historyTitle")}</b><span className="muted small">{t("ctxTitle")}</span></div>
            <Icon name="chevron" />
          </Link>
          <label>{t("interfaceLanguage")}
            <div className="field"><Icon name="globe" />
              <select value={lang} onChange={(e) => setLang(e.target.value as Lang)}>{languages.map((l) => <option key={l} value={l}>{t(`langName_${l}` as Key)}</option>)}</select>
            </div>
          </label>
          <button className="secondary" onClick={signOut}>{t("signOut")}</button>
          <Link to="/privacy" className="small">{t("privacyPolicy")}</Link>
        </div>
      </section>
    );
  }

  return (
    <section className="screen">
      <GetApp />
      <form className="card narrow" onSubmit={submit} style={{ margin: "8px auto" }}>
        <div style={{ textAlign: "center" }}>
          <h2>{mode === "in" ? t("welcomeBack") : t("createAccount")}</h2>
          <p className="lead">{mode === "in" ? t("loginLead") : t("registerLead")}</p>
        </div>
        {mode === "up" && (
          <div className="field"><Icon name="user" /><input value={name} onChange={(e) => setName(e.target.value)} required placeholder={t("fullName")} aria-label={t("fullName")} autoComplete="name" /></div>
        )}
        <div className="field"><Icon name="mail" /><input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required placeholder={mode === "in" ? t("enterEmail") : t("email")} aria-label={t("email")} autoComplete="email" /></div>
        <PasswordField id="pw" value={password} onChange={setPassword} placeholder={mode === "in" ? t("enterPassword") : t("password")} autoComplete={mode === "in" ? "current-password" : "new-password"} />
        {mode === "up" && (
          <>
            <PasswordField id="pw2" value={confirm} onChange={setConfirm} placeholder={t("confirmPassword")} autoComplete="new-password" />
            <label>{t("language")}
              <div className="field"><Icon name="globe" />
                <select value={lang} onChange={(e) => setLang(e.target.value as Lang)}>{languages.map((l) => <option key={l} value={l}>{t(`langName_${l}` as Key)}</option>)}</select>
              </div>
            </label>
            <label className="check"><input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} />
              <span>{t("agreePrivacy")} <Link to="/privacy">{t("privacyPolicy")}</Link></span></label>
          </>
        )}
        <button className="primary wide" disabled={busy}>{mode === "in" ? t("signIn") : t("signUp")} <Icon name="arrow" /></button>
        <ErrorNote error={error} />
        <p style={{ textAlign: "center", margin: 0 }} className="muted">
          {mode === "in" ? t("noAccount") : t("haveAccount")}{" "}
          <button type="button" className="link" onClick={() => switchMode(mode === "in" ? "up" : "in")}>{mode === "in" ? t("signUpNow") : t("signIn")}</button>
        </p>
      </form>
    </section>
  );
}

export function Privacy() {
  const { t } = useI18n();
  return (
    <section className="screen">
      <div className="card">
        <h2>{t("privacyPolicy")}</h2>
        <p>{t("privacy1")}</p>
        <p>{t("privacy2")}</p>
        <p>{t("privacy3")}</p>
        <Link to="/account">{t("goBack")}</Link>
      </div>
    </section>
  );
}
