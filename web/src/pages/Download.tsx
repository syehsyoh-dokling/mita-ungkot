import { Link } from "react-router-dom";
import { Icon, IconTile, Screen } from "../brand";
import { useI18n } from "../i18n";
import { MODELS, modelUrl } from "../localmodel";
import { num } from "../names";

export const REPO = "https://github.com/syehsyoh-dokling/mita-ungkot";
export const APK_URL = `${REPO}/releases/latest/download/mita-ungkot-debug.apk`;
/** Inside the Android app itself there is nothing to download. */
export const isNativeApp = () => Boolean((window as unknown as { Capacitor?: { isNativePlatform?: () => boolean } }).Capacitor?.isNativePlatform?.());

export function Download() {
  const { t, lang } = useI18n();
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
        <h3><Icon name="spark" size={20} /> {t("dlModels")}</h3>
        <p className="muted small">{t("dlModelsLead")}</p>
        <div className="s-table" role="region" tabIndex={0}>
          <table>
            <thead><tr><th>{t("dlFile")}</th><th>{t("dlSize")}</th><th>{t("dlNeeds")}</th><th /></tr></thead>
            <tbody>
              <tr><td><b>{t("dlTheApp")}</b></td><td>65 MB</td><td>Android 8+</td><td><a href={APK_URL} download>{t("dlGetShort")}</a></td></tr>
              {MODELS.map((m) => (
                <tr key={m.file}>
                  <td><b>{t(m.id === "small" ? "modelSmall" : "modelLarge")}</b><br /><small>{m.name} · {m.licence}</small></td>
                  <td>{m.sizeMb >= 1000 ? `${num(m.sizeMb / 1000, lang, 1)} GB` : `${m.sizeMb} MB`}</td>
                  <td>{t("dlNeedSpec", { ram: Math.ceil(m.minRamMb / 1000), free: num(m.minFreeMb / 1000, lang, 1) })}</td>
                  <td><a href={modelUrl(m)}>{t("dlGetShort")}</a></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <p className="muted small"><Icon name="info" size={15} /> {t("dlModelsNote")}</p>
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
