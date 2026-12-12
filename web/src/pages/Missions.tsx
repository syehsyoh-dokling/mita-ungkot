import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { ErrorNote } from "../components";
import { useI18n } from "../i18n";
import { savePackage } from "../offline";
import { useSession } from "../state";
import type { Mission } from "../types";

export function Missions() {
  const { t } = useI18n();
  const { user } = useSession();
  const [items, setItems] = useState<Mission[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);

  const load = useCallback(() => { api.missions().then(setItems).catch((e) => setError(String(e.message ?? e))); }, []);
  useEffect(() => { if (user) load(); }, [user, load]);

  if (!user) return <p className="card">{t("signInNeeded")} → <Link to="/account">{t("navAccount")}</Link></p>;

  const act = async (fn: () => Promise<unknown>, ok?: string) => {
    setError(null);
    try { await fn(); if (ok) setNote(ok); load(); } catch (e) { setError(e instanceof Error ? e.message : String(e)); }
  };

  return (
    <>
      <h2>{t("missionsTitle")}</h2>
      {items.length === 0 && <p className="muted">{t("empty")}</p>}
      {items.map((m) => (
        <section className="card" key={m.id}>
          <h3>{m.name}</h3>
          <p className="muted small">{m.outcome?.answer?.decision === "go" ? t("go") : m.outcome ? t("noGo") : "—"} · {new Date(m.updated_at).toLocaleString()}</p>
          <div className="row">
            <button className="secondary" onClick={() => act(() => api.planMission(m.id))}>{t("plan")}</button>
            <button className="secondary" disabled={!m.outcome} onClick={() => act(async () => savePackage(await api.makePackage(m.id)), t("pkgSaved"))}>{t("makeOffline")}</button>
            <button className="danger" onClick={() => act(() => api.deleteMission(m.id))}>{t("delete")}</button>
          </div>
        </section>
      ))}
      {note && <p className="ok-note">{note}</p>}
      <ErrorNote error={error} />
    </>
  );
}
