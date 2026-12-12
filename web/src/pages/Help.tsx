/* How to use the app, what to check before leaving, what the answers mean and who to call. */
import { Icon, Screen } from "../brand";
import { VERDICT } from "../dash/format";
import { useI18n } from "../i18n";

export function Help() {
  const { t } = useI18n();
  return (
    <Screen title={t("menuHelp")}>
      <div className="card d-help d-sos">
        <h3><Icon name="warn" />{t("sosTitle")}</h3>
        <p>{t("sosVhf")}</p>
        <a href="tel:115"><b>115</b><span>{t("sosId")}</span></a>
        <a href="tel:1554"><b>1554</b><span>{t("sosIn")}</span></a>
      </div>
      <div className="card d-help">
        <h3><Icon name="info" />{t("howTitle")}</h3>
        <ol>{(["how1", "how2", "how3", "how4"] as const).map((k) => <li key={k}>{t(k)}</li>)}</ol>
      </div>
      <div className="card d-help">
        <h3><Icon name="shield" />{t("checkTitle")}</h3>
        <ul>{(["chk1", "chk2", "chk3", "chk4", "chk5", "chk6", "chk7", "chk8"] as const).map((k) => <li key={k}>{t(k)}</li>)}</ul>
      </div>
      <div className="card d-help">
        <h3><Icon name="check" />{t("verdictTitle")}</h3>
        {(["go", "no_go", "unknown"] as const).map((v) => (
          <p key={v}><span className={`d-verdict ${v}`}>{t(VERDICT[v])}</span> {t(v === "go" ? "meanGo" : v === "no_go" ? "meanNoGo" : "meanUnknown")}</p>
        ))}
      </div>
    </Screen>
  );
}
