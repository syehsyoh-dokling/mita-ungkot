import { NavLink, Route, Routes, useLocation } from "react-router-dom";
import { useI18n, type Key } from "./i18n";
import { Account } from "./pages/Account";
import { AdminLogin, RootApp, SuperadminApp } from "./pages/Admin";
import { Data } from "./pages/Data";
import { Missions } from "./pages/Missions";
import { Navigate } from "./pages/Navigate";
import { Plan } from "./pages/Plan";
import { useSession } from "./state";

/** Each role gets its own shell: root and superadmin see dashboards, everyone else the fishing app. */
export function App() {
  const { user } = useSession();
  const { pathname } = useLocation();
  if (user?.role === "root") return <RootApp />;
  if (user?.role === "superadmin") return <SuperadminApp />;
  if (pathname.startsWith("/admin")) return <AdminLogin />; // not signed in, or signed in as a fisher
  return <FisherApp />;
}

function FisherApp() {
  const { t, lang, languages, setLang } = useI18n();
  const { online } = useSession();
  const tabs = [
    ["/", "navPlan", "🎣"], ["/data", "navData", "🛰"], ["/missions", "navMissions", "📌"], ["/navigate", "navGo", "🧭"], ["/account", "navAccount", "👤"],
  ] as const;
  return (
    <div className="shell">
      <header>
        <h1>{t("appName")}</h1>
        <p>{t("tagline")}</p>
        {!online && <span className="pill off">{t("offline")}</span>}
        {languages.length > 1 && (
          <select className="lang-mini" aria-label={t("interfaceLanguage")} value={lang} onChange={(e) => setLang(e.target.value as typeof lang)}>
            {languages.map((l) => <option key={l} value={l}>{t(`langName_${l}` as Key)}</option>)}
          </select>
        )}
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Plan />} />
          <Route path="/data" element={<Data />} />
          <Route path="/missions" element={<Missions />} />
          <Route path="/navigate" element={<Navigate />} />
          <Route path="/account" element={<Account />} />
        </Routes>
      </main>
      <nav aria-label="main">
        {tabs.map(([to, key, icon]) => (
          <NavLink key={to} to={to} end={to === "/"}><span aria-hidden>{icon}</span>{t(key)}</NavLink>
        ))}
      </nav>
    </div>
  );
}
