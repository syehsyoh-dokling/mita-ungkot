import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { Icon, IconTile, Logo, SeaFooter } from "../brand";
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

export function Welcome({ onSeen }: { onSeen: () => void }) {
  const { t } = useI18n();
  const go = useNavigate();
  const start = (to: string) => { onSeen(); go(to); };
  return (
    <div className="welcome">
      <div className="hero"><Logo size={110} stacked /></div>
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
        <SeaFooter />
      </div>
    </div>
  );
}
