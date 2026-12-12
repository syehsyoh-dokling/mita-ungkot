import { NavLink, Route, Routes } from "react-router-dom";
import { useI18n } from "./i18n";
import { Account } from "./pages/Account";
import { Data } from "./pages/Data";
import { Missions } from "./pages/Missions";
import { Navigate } from "./pages/Navigate";
import { Plan } from "./pages/Plan";
import { useSession } from "./state";

export function App() {
  const { t } = useI18n();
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
