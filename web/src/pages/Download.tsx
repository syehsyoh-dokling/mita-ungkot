import { Link } from "react-router-dom";
import { Icon, IconTile, Screen } from "../brand";
import { useI18n } from "../i18n";

export const REPO = "https://github.com/syehsyoh-dokling/mita-ungkot";
export const APK_URL = `${REPO}/releases/latest/download/mita-ungkot-debug.apk`;
/** Inside the Android app itself there is nothing to download. */
export const isNativeApp = () => Boolean((window as unknown as { Capacitor?: { isNativePlatform?: () => boolean } }).Capacitor?.isNativePlatform?.());

export function Download() {
  const { t } = useI18n();
  return (
    <Screen title={t("dlTitle")} lead={t("dlLead")}>
      <div className="grid-2">
        <div className="card">
          <div className="item" style={{ borderBottom: 0 }}>
            <IconTile name="download" tone="navy" />
            <div className="grow"><h3>{t("dlDirect")}</h3><span className="muted small">{t("dlDirectNote")}</span></div>
          </div>
          <a className="primary wide" href={APK_URL} style={{ textDecoration: "none", padding: "14px 18px", display: "flex" }} download>
            <Icon name="download" /> {t("dlButton")}
          </a>
          <p className="muted small">{t("dlSource")} <a href={`${REPO}/releases`} target="_blank" rel="noreferrer">GitHub Releases</a></p>
        </div>
        <div className="card">
          <div className="item" style={{ borderBottom: 0 }}>
            <IconTile name="shield" />
            <div className="grow"><h3>Google Play</h3><span className="pill warn">{t("dlSoon")}</span></div>
          </div>
          <p className="muted">{t("dlPlayNote")}</p>
        </div>
      </div>
      <div className="card">
        <h3>{t("dlHow")}</h3>
        <ol><li>{t("dlStep1")}</li><li>{t("dlStep2")}</li><li>{t("dlStep3")}</li></ol>
        <p className="muted small"><Icon name="info" size={15} /> {t("dlSame")}</p>
        <Link to="/account">{t("goBack")}</Link>
      </div>
    </Screen>
  );
}
