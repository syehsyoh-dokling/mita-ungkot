import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { CatchLog } from "../CatchLog";
import { ErrorNote } from "../components";
import { useI18n } from "../i18n";
import { code, num, when, zoneName } from "../names";
import { useSession } from "../state";
import type { HistoryItem } from "../types";

function Entry({ item, onChanged }: { item: HistoryItem; onChanged: () => void }) {
  const { t, lang } = useI18n();
  const [open, setOpen] = useState(false);
  const [full, setFull] = useState<Record<string, unknown> | null>(null);
  const [text, setText] = useState("");
  const [tags, setTags] = useState("");
  const [error, setError] = useState<unknown>(null);
  const toggle = async () => {
    setOpen(!open);
    if (!open && !full) {
      try { setFull((await api.historyEntry(item.id)).outcome); } catch (e) { setError(e); }
    }
  };
  const add = async (e: React.FormEvent) => {
    e.preventDefault(); setError(null);
    try {
      await api.addContext(item.id, text, tags.split(",").map((x) => x.trim()).filter(Boolean));
      setText(""); setTags(""); onChanged();
    } catch (err) { setError(err); }
  };
  const o = item.request.origin;
  const stale = Object.entries(item.data_state).map(([k, v]) => `${code(t, "layer", k)}: ${v.age_days === undefined ? "?" : num(v.age_days, lang, 1)} ${t("days")}`).join(" · ");
  return (
    <div className="card">
      <div className="item">
        <div className="grow">
          <b>{when(item.created_at, lang)}</b>
          <span className="muted small"> {o ? `${o.lat.toFixed(3)}, ${o.lon.toFixed(3)}` : ""} · {code(t, "src", item.source)}</span>
          <div className="chips">
            <span className={`pill ${item.decision === "go" ? "on" : "off"}`}>{code(t, "st", item.decision ?? item.status)}</span>
            {item.zone_id && <span className="pill">{zoneName(item.zone_id, t)}</span>}
            {item.verification?.status && <span className="pill">{code(t, "st", item.verification.status)}</span>}
          </div>
        </div>
        <button className="secondary" onClick={toggle}>{open ? t("historyHide") : t("historyOpen")}</button>
      </div>
      {open && (
        <>
          <p className="small muted">{t("histData")}: {stale || "—"}</p>
          <p className="small muted">{t("histHash")}: <code>{item.evidence_sha256.slice(0, 16)}…</code></p>
          <h4>{t("ctxTitle")}</h4>
          {(item.notes ?? []).length === 0 && <p className="muted small">{t("ctxNone")}</p>}
          {(item.notes ?? []).map((n) => (
            <div key={n.id} className="item">
              <div className="grow"><span>{n.text}</span><div className="chips">{n.tags.map((g) => <span key={g} className="pill">{g}</span>)}</div></div>
              <button className="secondary" onClick={async () => { await api.deleteContext(n.id); onChanged(); }}>{t("ctxDelete")}</button>
            </div>
          ))}
          <form onSubmit={add}>
            <textarea value={text} maxLength={2000} onChange={(e) => setText(e.target.value)} placeholder={t("ctxPlaceholder")} required rows={3} style={{ width: "100%" }} />
            <input value={tags} onChange={(e) => setTags(e.target.value)} placeholder={t("ctxTags")} />
            <button className="primary">{t("ctxAdd")}</button>
          </form>
          {full && (
            <details>
              <summary>{t("histFull")}</summary>
              <pre className="small" style={{ overflow: "auto", maxHeight: 320 }}>{JSON.stringify(full, null, 2)}</pre>
            </details>
          )}
          <ErrorNote error={error} />
        </>
      )}
    </div>
  );
}

export function History() {
  const { t } = useI18n();
  const { user } = useSession();
  const [items, setItems] = useState<HistoryItem[] | null>(null);
  const [total, setTotal] = useState(0);
  const [error, setError] = useState<unknown>(null);
  const load = () => { api.history(50).then((p) => { setItems(p.items); setTotal(p.total); }).catch(setError); };
  useEffect(() => { if (user) load(); }, [user]);
  if (!user) return <section className="screen"><CatchLog /><div className="card"><p className="muted">{t("historySignIn")}</p><Link to="/account">{t("signIn")}</Link></div></section>;
  return (
    <section className="screen">
      <CatchLog />
      <div className="card">
        <h2>{t("historyTitle")}</h2>
        <p className="muted">{total} {t("historyTotal")}</p>
      </div>
      {items?.length === 0 && <div className="card"><p className="muted">{t("historyEmpty")}</p></div>}
      {items?.map((i) => <Entry key={i.id} item={i} onChanged={load} />)}
      <ErrorNote error={error} />
    </section>
  );
}
