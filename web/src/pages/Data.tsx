import { useEffect, useState } from "react";
import { api } from "../api";
import { Icon, IconTile } from "../brand";
import { useI18n, type Key } from "../i18n";
import { SeaMap } from "../SeaMap";
import { useSession } from "../state";
import type { GeoJSON, PackSummary } from "../types";

/** "Peta": the sea map of the region with the last recommendation, and how old every data layer is. */
export function Data() {
  const { t } = useI18n();
  const { last } = useSession();
  const [packs, setPacks] = useState<PackSummary[]>([]);
  const [land, setLand] = useState<GeoJSON | null>(null);
  useEffect(() => { api.packs().then((all) => setPacks([...all].sort((a, b) => Number(b.id === "id-aceh") - Number(a.id === "id-aceh")))).catch(() => undefined); }, []);
  useEffect(() => { if (packs[0]) api.basemap(packs[0].id).then(setLand).catch(() => undefined); }, [packs]);
  const first = packs[0];
  return (
    <section className="screen">
      <div className="screen-head"><IconTile name="map" tone="navy" /><div><h2>{t("mapTitle")}</h2><p className="lead">{t("dataHelp")}</p></div></div>
      <div className="grid-2">
        {first && (
          <div className="card">
            <h3>{first.name}</h3>
            <SeaMap bbox={first.bbox} land={land} origin={last?.outcome.evidence.origin} candidates={last?.outcome.evidence.candidates} recommendedId={last?.outcome.evidence.recommended_id} />
            <p className="muted small"><Icon name="info" size={15} /> {t("mapNote")}</p>
          </div>
        )}
        <div style={{ display: "grid", gap: 14 }}>
          {packs.map((p) => (
            <section className="card" key={p.id}>
              <h3><Icon name="layers" size={18} /> {t("pack")}: {p.id}</h3>
              <p className="muted small">{new Date(p.built_at).toLocaleString()}</p>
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
        </div>
      </div>
    </section>
  );
}
