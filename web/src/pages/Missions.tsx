import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import { Icon } from "../brand";
import { ErrorNote } from "../components";
import { useI18n } from "../i18n";
import { doneIds, loadPackage, packageExpired } from "../offline";
import { useSession } from "../state";
import type { Mission } from "../types";

type Tab = "active" | "saved" | "done";

export function Missions() {
  const { t, lang } = useI18n();
  const { user } = useSession();
  const go = useNavigate();
  const [items, setItems] = useState<Mission[]>([]);
  const [tab, setTab] = useState<Tab>("active");
  const [error, setError] = useState<string | null>(null);
  const pkg = loadPackage();
  const done = doneIds();

  const load = useCallback(() => { api.missions().then(setItems).catch((e) => setError(String(e.message ?? e))); }, []);
  useEffect(() => { if (user) load(); }, [user, load]);

  if (!user) return <div className="card tint">{t("signInNeeded")} → <Link to="/account">{t("navAccount")}</Link></div>;

  const isActive = (m: Mission) => pkg?.mission.id === m.id && !done.includes(m.id);
  const shown = items.filter((m) => (tab === "active" ? isActive(m) : tab === "done" ? done.includes(m.id) : !isActive(m) && !done.includes(m.id)));
  const remove = async (id: string) => {
    setError(null);
    try { await api.deleteMission(id); load(); } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
  };
  const today = new Date().toLocaleDateString(lang === "id" ? "id-ID" : "en-GB", { weekday: "long", day: "numeric", month: "short" });
  const waypoints = (m: Mission) => m.outcome?.evidence.candidates.find((c) => c.id === m.outcome?.evidence.recommended_id)?.route?.waypoints.length;

  return (
    <section className="screen">
      <div className="screen-head center" style={{ display: "block", textAlign: "center" }}>
        <h2 style={{ textAlign: "center" }}>{t("todayPlans")}</h2>
        <p className="lead"><Icon name="calendar" size={16} /> {today}</p>
      </div>
      <div className="seg" role="tablist">
        {(["active", "saved", "done"] as Tab[]).map((x) => (
          <button key={x} role="tab" aria-selected={tab === x} className={tab === x ? "on" : ""} onClick={() => setTab(x)}>
            {x === "active" ? t("tabActive") : x === "saved" ? t("tabSaved") : t("tabDone")}
          </button>
        ))}
      </div>
      {shown.length === 0 && <div className="card tint"><p className="lead">{t("empty")}</p></div>}
      <div className="grid-2" style={{ alignItems: "stretch" }}>
        {shown.map((m) => {
          const stored = pkg?.mission.id === m.id;
          const expired = stored && pkg ? packageExpired(pkg) : null;
          const rec = m.outcome?.evidence.candidates.find((c) => c.id === m.outcome?.evidence.recommended_id);
          const species = rec ? rec.species.map((s) => m.outcome?.evidence.species_names[s] ?? s).join(", ") : "—";
          return (
            <article className="card" key={m.id}>
              <div className="item" style={{ borderBottom: 0, alignItems: "flex-start" }}>
                <span className="tile teal"><Icon name="fish" size={30} /></span>
                <div className="grow">
                  <h3>{m.name}</h3>
                  <p className="muted small" style={{ margin: "2px 0" }}>{t("targetLabel")}: {species}</p>
                  <p className="muted small" style={{ margin: "2px 0" }}><Icon name="pin" size={14} /> {t("waypointsLabel", { n: waypoints(m) ?? 0 })}</p>
                  {stored && (expired
                    ? <span className="pill warn">{t("needsUpdate")}</span>
                    : <span className="pill on"><Icon name="download" size={14} /> {t("readyOffline")}</span>)}
                  {!stored && <span className="pill teal">{m.outcome?.answer?.decision === "go" ? t("go") : m.outcome ? t("noGo") : "—"}</span>}
                </div>
              </div>
              <div className="row">
                {stored && !done.includes(m.id) && <button className="primary" onClick={() => go("/navigate")}><Icon name="map" size={18} /> {t("openPlan")}</button>}
                <button className="secondary" onClick={() => go(`/offline?m=${m.id}`)}><Icon name="download" size={18} /> {stored ? t("redownload") : t("makeOffline")}</button>
                <button className="danger" onClick={() => remove(m.id)}>{t("delete")}</button>
              </div>
            </article>
          );
        })}
      </div>
      <ErrorNote error={error} />
    </section>
  );
}
