import { useEffect, useState } from "react";
import { api } from "../api";
import { useI18n, type Key } from "../i18n";
import type { PackSummary } from "../types";

export function Data() {
  const { t } = useI18n();
  const [packs, setPacks] = useState<PackSummary[]>([]);
  useEffect(() => { api.packs().then(setPacks).catch(() => undefined); }, []);
  return (
    <>
      <p className="muted">{t("dataHelp")}</p>
      {packs.map((p) => (
        <section className="card" key={p.id}>
          <h2>{p.name}</h2>
          <p className="muted small">{t("pack")}: {p.id} · {new Date(p.built_at).toLocaleString()}</p>
          <table>
            <thead><tr><th>{t("layer")}</th><th>{t("status")}</th><th>{t("age")}</th></tr></thead>
            <tbody>
              {Object.entries(p.layers).map(([name, l]) => (
                <tr key={name}>
                  <td>{name}<br /><small className="muted">{l.provider}</small></td>
                  <td><span className={`chip ${l.status === "ok" ? "fresh" : "missing"}`}>{l.status === "ok" ? t("ok") : l.status}</span></td>
                  <td>{l.age_days !== undefined ? `${l.age_days} ${t("days" as Key)}` : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      ))}
    </>
  );
}
