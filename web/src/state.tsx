import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api, hasToken, setToken } from "./api";
import { I18nContext, translate, type Key } from "./i18n";
import type { Lang, Outcome, AdviceBody, User } from "./types";

interface Session {
  user: User | null;
  signIn: (token: string, user: User, remember?: boolean) => void;
  signOut: () => void;
  last: { outcome: Outcome; request: AdviceBody } | null;
  setLast: (v: { outcome: Outcome; request: AdviceBody } | null) => void;
  online: boolean;
}
const SessionContext = createContext<Session | null>(null);
export const useSession = (): Session => {
  const s = useContext(SessionContext);
  if (!s) throw new Error("SessionContext missing");
  return s;
};

export function Providers({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(() => (localStorage.getItem("mita.lang") as Lang) || (navigator.language.startsWith("id") ? "id" : "en"));
  const [user, setUser] = useState<User | null>(null);
  const [last, setLast] = useState<Session["last"]>(null);
  const [online, setOnline] = useState(navigator.onLine);

  const setLang = useCallback((l: Lang) => {
    localStorage.setItem("mita.lang", l);
    setLangState(l);
  }, []);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  // the browser words its own "please fill in this field" bubbles in its own language: say them in the screen's
  useEffect(() => {
    const invalid = (e: Event) => {
      const field = e.target as HTMLInputElement;
      field.setCustomValidity("");
      const v = field.validity;
      if (!v.valid) field.setCustomValidity(translate(lang, v.valueMissing ? "valRequired" : v.typeMismatch ? "valEmail" : v.tooShort ? "valShort" : "valRange", { n: field.minLength }));
    };
    const reset = (e: Event) => (e.target as HTMLInputElement).setCustomValidity?.("");
    document.addEventListener("invalid", invalid, true);
    document.addEventListener("input", reset, true);
    return () => {
      document.removeEventListener("invalid", invalid, true);
      document.removeEventListener("input", reset, true);
      document.querySelectorAll<HTMLInputElement>("input, select, textarea").forEach((f) => f.setCustomValidity(""));
    };
  }, [lang]);

  useEffect(() => {
    const up = () => setOnline(true);
    const down = () => setOnline(false);
    window.addEventListener("online", up);
    window.addEventListener("offline", down);
    return () => {
      window.removeEventListener("online", up);
      window.removeEventListener("offline", down);
    };
  }, []);

  useEffect(() => {
    // read again when the signal returns: an app opened at sea must be able to sync once ashore
    const load = () => { if (hasToken()) api.me().then(setUser).catch(() => undefined); };
    load();
    window.addEventListener("online", load);
    return () => window.removeEventListener("online", load);
  }, []);

  // the country's superadmin decides which interface languages exist and which one starts
  const [languages, setLanguages] = useState<Lang[]>(["id", "en"]);
  useEffect(() => {
    api.uiConfig(user?.country ?? "ID").then((ui) => {
      setLanguages(ui.languages);
      const chosen = localStorage.getItem("mita.lang") as Lang | null;
      if (!chosen || !ui.languages.includes(chosen)) setLangState(ui.default_lang);
    }).catch(() => undefined);
  }, [user?.country]);

  const session = useMemo<Session>(
    () => ({
      user, online, last, setLast,
      signIn: (token, u, remember) => { setToken(token, remember); setUser(u); },
      signOut: () => { setToken(null); setUser(null); },
    }),
    [user, online, last],
  );
  const i18n = useMemo(() => ({ lang, languages, setLang, t: (k: Key, v?: Record<string, string | number>) => translate(lang, k, v) }), [lang, languages, setLang]);

  return (
    <I18nContext.Provider value={i18n}>
      <SessionContext.Provider value={session}>{children}</SessionContext.Provider>
    </I18nContext.Provider>
  );
}
