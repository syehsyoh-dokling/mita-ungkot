/* The notification bell: a count and the list behind it. */
import { useEffect, useState } from "react";
import { Icon } from "../brand";
import { useI18n } from "../i18n";
import { locale, num } from "../names";
import type { Alert } from "../outlook";
import { dayLabel } from "./format";

export function Bell({ alerts, checking }: { alerts: Alert[]; checking: boolean }) {
  const { t, lang } = useI18n();
  const [open, setOpen] = useState(false);
  useEffect(() => {
    if (!open) return;
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("keydown", esc);
    return () => document.removeEventListener("keydown", esc);
  }, [open]);
  const whole = (v: number) => v.toLocaleString(locale(lang), { maximumFractionDigits: 0 });
  const line = (a: Alert) =>
    a.kind === "warning" ? <><b>{t("alertWarning", { issuer: a.issuer })}</b><span>{a.text}</span></>
      : a.kind === "rain" ? <><b>{dayLabel(a.date, lang)}</b><span>{t("alertRain", { mm: num(a.mm, lang, 0) })}</span></>
        : a.kind === "weather" ? <><b>{dayLabel(a.date, lang)}</b><span>{t("alertWeather")}</span></>
          : <><b>{t("alertFuelTitle")}</b><span>{t("alertFuel", { l: whole(a.litres), km: whole(a.km), r: whole(a.radius) })}</span></>;
  return (
    <div className="bell">
      <button type="button" className="bell-btn" aria-expanded={open} aria-label={`${t("alerts")}: ${alerts.length}`} onClick={() => setOpen(!open)}>
        <Icon name="bell" />
        {alerts.length > 0 && <span className="bell-count">{alerts.length}</span>}
      </button>
      {open && (
        <div className="bell-panel" role="dialog" aria-label={t("alerts")}>
          <div className="bell-head"><b>{t("alerts")}</b><button type="button" onClick={() => setOpen(false)}>{t("close")}</button></div>
          {checking && <p className="h-hint">{t("alertsChecking")}</p>}
          {!checking && alerts.length === 0 && <p className="h-hint">{t("alertsNone")}</p>}
          <ul>
            {alerts.map((a, i) => <li key={i} className={a.kind}><Icon name={a.kind === "fuel" ? "boat" : a.kind === "rain" ? "rain" : "warn"} size={20} /><div>{line(a)}</div></li>)}
          </ul>
        </div>
      )}
    </div>
  );
}
