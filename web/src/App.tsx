import { useState } from "react";
import { Link, NavLink, Route, Routes, useLocation } from "react-router-dom";
import { Icon, SeaFooter } from "./brand";
import { useI18n, type Key } from "./i18n";
import { hasToken } from "./api";
import { Account, Privacy } from "./pages/Account";
import { AdminLogin, RootApp, SuperadminApp } from "./pages/Admin";
import { Dashboard } from "./pages/Dashboard";
import { Gear } from "./pages/Gear";
import { MapPage } from "./pages/MapPage";
import { PointRoute } from "./pages/PointRoute";
import { Compass } from "./pages/Compass";
import { Sea } from "./pages/Sea";
import { checkedBefore, FirstCheck, Models } from "./pages/Models";
import { isNativeApp } from "./pages/Download";
import { Move } from "./pages/Move";
import { Download } from "./pages/Download";
import { Help } from "./pages/Help";
import { History } from "./pages/History";
import { Missions } from "./pages/Missions";
import { Navigate } from "./pages/Navigate";
import { Offline } from "./pages/Offline";
import { Plan } from "./pages/Plan";
import { Settings } from "./pages/Settings";
import { GateMark, Splash, Welcome } from "./pages/Welcome";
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
  const { online, user } = useSession();
  const { pathname } = useLocation();
  const [splash, setSplash] = useState(() => sessionStorage.getItem("mita.splash") !== "1");
  const [seen, setSeen] = useState(() => sessionStorage.getItem("mita.seen") === "1");
  const [checked, setChecked] = useState(() => !isNativeApp() || checkedBefore());

  if (splash) return <Splash onDone={() => { sessionStorage.setItem("mita.splash", "1"); setSplash(false); }} />;
  // the Android app checks the phone once before anything else; an unsuitable phone stops there
  if (!checked) return <FirstCheck onDone={() => setChecked(true)} />;
  // the front page greets every new visit of someone not signed in; a stored token means signed in, even before the server answers.
  // Without a signal (at sea) it stays out of the way.
  if (pathname === "/welcome") return <Welcome onSeen={() => { sessionStorage.setItem("mita.seen", "1"); setSeen(true); }} />;
  if (!seen && !user && !hasToken() && pathname !== "/download" && navigator.onLine) {
    return <Welcome onSeen={() => { sessionStorage.setItem("mita.seen", "1"); setSeen(true); }} />;
  }

  const tabs = [["/", "navHome", "home"], ["/data", "navMap", "map"], ["/missions", "navPlans", "calendar"], ["/account", "navAccount", "user"]] as const;
  return (
    <div className={`app ${pathname === "/" ? "at-dash" : pathname === "/search" ? "at-home" : ""}`}>
      <div className="brandbar">
        <Link to={isNativeApp() ? "/" : "/welcome"} className="b-logo" aria-label={t("landingLink")}><GateMark tone="dark" /><span>MITAUNGKOT{pathname === "/" && <small>{t("brandLine")}</small>}</span></Link>
        <div className="status">
          {!online && <span className="pill off"><Icon name="wifioff" size={14} />{t("offline")}</span>}
          {languages.length > 1 && (
            <select className="lang-mini" aria-label={t("interfaceLanguage")} value={lang} onChange={(e) => setLang(e.target.value as typeof lang)}>
              {languages.map((l) => <option key={l} value={l}>{t(`langName_${l}` as Key)}</option>)}
            </select>
          )}
          <span id="bell-slot" />
        </div>
      </div>
      <main>
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/search" element={<Plan />} />
          <Route path="/settings" element={<Settings />} />
          <Route path="/help" element={<Help />} />
          <Route path="/data" element={<MapPage />} />
          <Route path="/point" element={<PointRoute />} />
          <Route path="/compass" element={<Compass />} />
          <Route path="/sea" element={<Sea />} />
          <Route path="/models" element={<Models />} />
          <Route path="/move" element={<Move />} />
          <Route path="/gear" element={<Gear />} />
          <Route path="/missions" element={<Missions />} />
          <Route path="/offline" element={<Offline />} />
          <Route path="/navigate" element={<Navigate />} />
          <Route path="/account" element={<Account />} />
          <Route path="/privacy" element={<Privacy />} />
          <Route path="/download" element={<Download />} />
          <Route path="/history" element={<History />} />
        </Routes>
        {pathname !== "/search" && <SeaFooter />}
      </main>
      <nav className="tabbar" aria-label={t("navMain")}>
        {tabs.map(([to, key, icon]) => (
          <NavLink key={to} to={to} end={to === "/"}><Icon name={icon} size={22} />{t(key)}</NavLink>
        ))}
      </nav>
    </div>
  );
}
