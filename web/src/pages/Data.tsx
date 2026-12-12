import { useEffect, useState } from "react";
import { api } from "../api";
import { Icon } from "../brand";
import { useI18n } from "../i18n";
import { code, num, providerName, regionName, when } from "../names";
import type { PackSummary } from "../types";

/** How old every data layer of every region is. */
export function DataLayers() {
  const { t, lang } = useI18n();
  const [packs, setPacks] = useState<PackSummary[]>([]);
  useEffect(() => { api.packs().then((all) => setPacks([...all].sort((a, b) => Number(b.id === "id-aceh") - Number(a.id === "id-aceh")))).catch(() => undefined); }, []);
  return (
    <div style={{ display: "grid", gap: 14 }}>
      <p className="muted small"><Icon name="info" size={15} /> {t("dataHelp")} {t("mapNote")}</p>
          {packs.map((p) => (
            <section className="card" key={p.id}>
              <h3><Icon name="layers" size={18} /> {t("pack")}: {regionName(p, t, lang)}</h3>
              <p className="muted small">{when(p.built_at, lang)}</p>
              <table>
                <thead><tr><th>{t("layer")}</th><th>{t("status")}</th><th>{t("age")}</th></tr></thead>
                <tbody>
                  {Object.entries(p.layers).map(([name, l]) => (
                    <tr key={name}>
                      <td>{code(t, "layer", name)}<br /><small className="muted">{l.provider && providerName(l.provider, lang)}</small></td>
                      <td><span className={`chip ${l.status === "ok" ? "fresh" : "missing"}`}>{l.status === "ok" ? t("ok") : code(t, "st", l.status)}</span></td>
                      <td>{l.age_days !== undefined ? `${num(l.age_days, lang, 1)} ${t("days")}` : "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          ))}
    </div>
  );
}
