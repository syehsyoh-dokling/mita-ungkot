import { useCallback, useEffect, useState, type ReactNode } from "react";
import { api, ApiError } from "../api";
import { ErrorNote } from "../components";
import { useI18n, type Key } from "../i18n";
import { code, num, providerName, regionName, when, zoneName } from "../names";
import { useSession } from "../state";
import type { AdminUser, ApiKeyRow, ArchiveStats, BackupRow, BaselineState, HistoryItem, Country, IntegrationsView, Lang, LlmTestResult, LlmView, Overview, Provider } from "../types";

/** Sign-in for root and superadmin accounts (end users sign in from the regular app). */
export function AdminLogin() {
  const { t } = useI18n();
  const { signIn } = useSession();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const res = await api.login(email, password);
      if (res.user.role === "enduser") { setError("notAdmin"); return; }
      signIn(res.access_token, res.user);
    } catch (err) {
      setError(err instanceof ApiError && err.status === 401 ? "badLogin" : err);
    }
  };
  return (
    <div className="shell wide">
      <header><h1>{t("appName")}</h1><p>{t("adminLoginHelp")}</p></header>
      <main>
        <form className="card narrow" onSubmit={submit}>
          <h2>{t("adminLogin")}</h2>
          <label>{t("email")}<input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="username" /></label>
          <label>{t("password")}<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required autoComplete="current-password" /></label>
          <button className="primary">{t("signIn")}</button>
          <ErrorNote error={error} />
        </form>
      </main>
    </div>
  );
}

function LangPicker() {
  const { t, lang, languages, setLang } = useI18n();
  return (
    <label className="lang-pick">{t("interfaceLanguage")}
      <select value={lang} onChange={(e) => setLang(e.target.value as Lang)}>
        {languages.map((l) => <option key={l} value={l}>{t(`langName_${l}` as Key)}</option>)}
      </select>
    </label>
  );
}

interface Tab { id: string; label: Key; body: ReactNode }

function Shell({ title, tabs }: { title: Key; tabs: Tab[] }) {
  const { t } = useI18n();
  const { user, signOut } = useSession();
  const [tab, setTab] = useState(tabs[0].id);
  const role = user?.role === "root" ? "roleRoot" : "roleSuperadmin";
  return (
    <div className="shell wide" data-role={user?.role}>
      <header>
        <h1>{t(title)}</h1>
        <p>{t(role)}{user?.country ? ` · ${user.country}` : ""} · {user?.name}</p>
        <div className="head-tools"><LangPicker /><button className="secondary" onClick={signOut}>{t("signOut")}</button></div>
      </header>
      <div className="tabs" role="tablist">
        {tabs.map((x) => (
          <button key={x.id} role="tab" aria-selected={tab === x.id} className={tab === x.id ? "on" : ""} onClick={() => setTab(x.id)}>{t(x.label)}</button>
        ))}
      </div>
      <main>{tabs.find((x) => x.id === tab)?.body}</main>
    </div>
  );
}

// ------------------------------------------------------------------ overview
function OverviewPanel({ country }: { country?: string }) {
  const { t, lang } = useI18n();
  const [data, setData] = useState<Overview | null>(null);
  const [error, setError] = useState<unknown>(null);
  useEffect(() => { api.admin.overview(country).then(setData).catch(setError); }, [country]);
  if (!data) return <ErrorNote error={error} />;
  return (
    <>
      <section className="card">
        <h3>{t("scope")}: {data.scope === "all" ? t("allCountries") : data.scope}</h3>
        <dl className="facts">
          <div><dt>{t("statEndusers")}</dt><dd>{data.users.enduser}</dd></div>
          <div><dt>{t("statSupers")}</dt><dd>{data.users.superadmin}</dd></div>
          <div><dt>{t("statMissions")}</dt><dd>{data.missions}</dd></div>
          <div><dt>{t("statTrips")}</dt><dd>{data.trip_events}</dd></div>
        </dl>
      </section>
      {data.role === "root" && (
        <section className="card">
          <h3>{t("llmState")}</h3>
          {data.llm.configured
            ? <p>{data.llm.provider} · {data.llm.model} · <span className={`pill ${data.llm.test_ok ? "on" : "off"}`}>{data.llm.test_ok === null || data.llm.test_ok === undefined ? t("notTested") : data.llm.test_ok ? t("testOk") : t("testFail")}</span></p>
            : <p className="muted">{t("llmNone")}</p>}
        </section>
      )}
      <section className="card">
        <h3>{t("dataPacks")}</h3>
        {data.packs.map((p) => (
          <div key={p.pack}><b>{regionName({ id: p.pack }, t, lang)}</b> <span className="muted small">{p.built_at?.slice(0, 10)}</span>
            <div className="chips">{Object.entries(p.layers).map(([k, v]) => <span key={k} className={`chip ${v}`}>{code(t, "layer", k)} · {v === "ok" || v === "missing" ? t(v) : code(t, "st", v)}</span>)}</div>
          </div>
        ))}
      </section>
      <section className="card">
        <h3>{t("recentActivity")}</h3>
        {data.recent.length === 0 ? <p className="muted">{t("empty")}</p> : (
          <table><tbody>{data.recent.map((r, i) => <tr key={i}><td>{r.at.slice(0, 16).replace("T", " ")}</td><td>{code(t, "act", r.action)}</td><td className="muted" title={t("systemSaid")}><bdi lang="en">{r.detail}</bdi></td></tr>)}</tbody></table>
        )}
      </section>
    </>
  );
}

// ------------------------------------------------------------------ root: AI provider
function LlmPanel() {
  const { t } = useI18n();
  const [providers, setProviders] = useState<Provider[]>([]);
  const [saved, setSaved] = useState<LlmView | null>(null);
  const [provider, setProvider] = useState("openai");
  const [baseUrl, setBaseUrl] = useState("");
  const [model, setModel] = useState("");
  const [apiKey, setApiKey] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<LlmTestResult | null>(null);
  const [note, setNote] = useState<Key | null>(null);
  const [error, setError] = useState<unknown>(null);
  const current = providers.find((p) => p.id === provider);

  const load = useCallback(async () => {
    const [list, view] = await Promise.all([api.admin.providers(), api.admin.llm()]);
    setProviders(list);
    setSaved(view);
    if (view.configured && view.provider) {
      setProvider(view.provider); setBaseUrl(view.base_url ?? ""); setModel(view.model ?? "");
    } else {
      setBaseUrl(list[0]?.base_url ?? ""); setModel(list[0]?.models[0] ?? "");
    }
  }, []);
  useEffect(() => { load().catch(setError); }, [load]);

  const choose = (id: string) => {
    const p = providers.find((x) => x.id === id);
    setProvider(id); setBaseUrl(p?.base_url ?? ""); setModel(p?.models[0] ?? ""); setResult(null); setNote(null);
  };
  const run = async (fn: () => Promise<void>) => {
    setBusy(true); setError(null); setNote(null);
    try { await fn(); } catch (e) { setError(e); } finally { setBusy(false); }
  };
  const form = () => ({ provider, base_url: baseUrl, model, ...(apiKey ? { api_key: apiKey } : {}) });
  const save = () => run(async () => {
    setSaved(await api.admin.saveLlm(form()));
    setApiKey(""); setNote("saveFirst");
  });
  const test = () => run(async () => setResult(await api.admin.testLlm(form())));
  const remove = () => run(async () => { await api.admin.deleteLlm(); setResult(null); await load(); });

  return (
    <section className="card">
      <h3>{t("tabLlm")}</h3>
      <p className="muted small">{t("llmNote")}</p>
      <label>{t("provider")}
        <select value={provider} onChange={(e) => choose(e.target.value)} aria-label={t("provider")}>
          {providers.map((p) => <option key={p.id} value={p.id}>{p.id === "custom" || p.id === "ollama" ? code(t, "prov", p.id) : p.name}</option>)}
        </select>
      </label>
      {(current?.id === "anthropic" || current?.id === "custom") && <p className="muted small">{code(t, "note", current.id)}</p>}
      <label>{t("baseUrl")}<input value={baseUrl} onChange={(e) => setBaseUrl(e.target.value)} placeholder="https://…/v1" /></label>
      <label>{t("model")}
        <input list="models" value={model} onChange={(e) => setModel(e.target.value)} />
        <datalist id="models">{[...(result?.models ?? []), ...(current?.models ?? [])].map((m) => <option key={m} value={m} />)}</datalist>
      </label>
      {current?.needs_key !== false && (
        <label>{t("apiKey")}
          <input type="password" value={apiKey} onChange={(e) => setApiKey(e.target.value)} autoComplete="off"
            placeholder={saved?.has_key && saved.provider === provider ? `${saved.api_key_hint} — ${t("apiKeyKeep")}` : "sk-…"} />
          <span className="small muted">{t("apiKeyHint")}</span>
        </label>
      )}
      <div className="row">
        <button className="primary" disabled={busy} onClick={save}>{t("save")}</button>
        <button className="secondary" disabled={busy} onClick={test}>{busy ? t("testing") : t("testConn")}</button>
        {saved?.configured && <button className="danger" disabled={busy} onClick={remove}>{t("removeLlm")}</button>}
      </div>
      {note && <p className="ok-note">{t(note)}</p>}
      {result && <p className={result.ok ? "ok-note" : "error"} role="status">{result.ok ? t("testOk") : t("testFail")}. {!result.ok && <>{t("providerSaid")}: <q lang="en">{result.message}</q></>}</p>}
      {saved?.configured && (
        <p className="small muted">
          {saved.provider} · {saved.model} · {saved.test_ok == null ? t("notTested") : saved.test_ok ? t("testOk") : <>{t("testFail")}. {t("providerSaid")}: <q lang="en">{saved.test_message}</q></>}
        </p>
      )}
      <ErrorNote error={error} />
    </section>
  );
}

// ------------------------------------------------------------------ languages (superadmin of a country; also used by root per country)
function LanguageEditor({ country, onSaved }: { country: Country; onSaved: () => void }) {
  const { t } = useI18n();
  const [langs, setLangs] = useState<Lang[]>(country.languages);
  const [def, setDef] = useState<Lang>(country.default_lang);
  const [note, setNote] = useState<Key | null>(null);
  const [error, setError] = useState<unknown>(null);
  const toggle = (l: Lang) => {
    const next = langs.includes(l) ? langs.filter((x) => x !== l) : [...langs, l];
    if (next.length === 0) return;
    setLangs(next);
    if (!next.includes(def)) setDef(next[0]);
  };
  const save = async () => {
    setError(null); setNote(null);
    try { await api.admin.patchCountry(country.code, { languages: langs, default_lang: def }); setNote("updated"); onSaved(); } catch (e) { setError(e); }
  };
  return (
    <section className="card">
      <h3>{country.name} ({country.code})</h3>
      <fieldset><legend>{t("languagesEnabled")}</legend>
        {(["id", "en"] as Lang[]).map((l) => (
          <label key={l} className="check"><input type="checkbox" checked={langs.includes(l)} onChange={() => toggle(l)} />{t(`langName_${l}` as Key)}</label>
        ))}
      </fieldset>
      <label>{t("defaultLang")}
        <select value={def} onChange={(e) => setDef(e.target.value as Lang)}>{langs.map((l) => <option key={l} value={l}>{t(`langName_${l}` as Key)}</option>)}</select>
      </label>
      <div className="row"><button className="primary" onClick={save}>{t("saveLanguages")}</button></div>
      <p className="small muted">{t("statEndusers")}: {country.endusers} · {t("statSupers")}: {country.superadmins}</p>
      {note && <p className="ok-note">{t(note)}</p>}
      <ErrorNote error={error} />
    </section>
  );
}

function LanguagesPanel() {
  const [countries, setCountries] = useState<Country[]>([]);
  const [error, setError] = useState<unknown>(null);
  const load = useCallback(() => api.admin.countries().then(setCountries).catch(setError), []);
  useEffect(() => { void load(); }, [load]);
  return <>{countries.map((c) => <LanguageEditor key={`${c.code}-${c.languages.join()}-${c.default_lang}`} country={c} onSaved={load} />)}<ErrorNote error={error} /></>;
}

// ------------------------------------------------------------------ root: countries
function CountriesPanel() {
  const { t } = useI18n();
  const [countries, setCountries] = useState<Country[]>([]);
  const [code, setCode] = useState("");
  const [name, setName] = useState("");
  const [adminName, setAdminName] = useState("");
  const [adminEmail, setAdminEmail] = useState("");
  const [adminPass, setAdminPass] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [note, setNote] = useState<Key | null>(null);
  const load = useCallback(() => api.admin.countries().then(setCountries).catch(setError), []);
  useEffect(() => { void load(); }, [load]);
  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null); setNote(null);
    try {
      await api.admin.createCountry({
        code, name, languages: ["en"], default_lang: "en",
        ...(adminEmail ? { superadmin: { name: adminName, email: adminEmail, password: adminPass } } : {}),
      });
      setCode(""); setName(""); setAdminName(""); setAdminEmail(""); setAdminPass(""); setNote("updated");
      await load();
    } catch (err) { setError(err); }
  };
  return (
    <>
      <LanguagesPanelList countries={countries} reload={load} />
      <form className="card" onSubmit={create}>
        <h3>{t("addCountry")}</h3>
        <div className="row">
          <label>{t("countryCode")}<input value={code} maxLength={2} onChange={(e) => setCode(e.target.value.toUpperCase())} required /></label>
          <label>{t("countryName")}<input value={name} onChange={(e) => setName(e.target.value)} required /></label>
        </div>
        <div className="row">
          <label>{t("superadminName")}<input value={adminName} onChange={(e) => setAdminName(e.target.value)} /></label>
          <label>{t("superadminEmail")}<input type="email" value={adminEmail} onChange={(e) => setAdminEmail(e.target.value)} autoComplete="off" /></label>
          <label>{t("superadminPassword")}<input type="password" minLength={8} value={adminPass} onChange={(e) => setAdminPass(e.target.value)} autoComplete="new-password" /></label>
        </div>
        <button className="primary">{t("createCountry")}</button>
        {note && <p className="ok-note">{t(note)}</p>}
        <ErrorNote error={error} />
      </form>
    </>
  );
}

function LanguagesPanelList({ countries, reload }: { countries: Country[]; reload: () => void }) {
  return <>{countries.map((c) => <LanguageEditor key={`${c.code}-${c.languages.join()}-${c.default_lang}`} country={c} onSaved={reload} />)}</>;
}

// ------------------------------------------------------------------ users
function UsersPanel() {
  const { t } = useI18n();
  const [rows, setRows] = useState<AdminUser[] | null>(null);
  const [error, setError] = useState<unknown>(null);
  useEffect(() => { api.admin.users().then(setRows).catch(setError); }, []);
  if (!rows) return <ErrorNote error={error} />;
  return (
    <section className="card">
      {rows.length === 0 ? <p className="muted">{t("noUsers")}</p> : (
        <table>
          <thead><tr><th>{t("userName")}</th><th>{t("email")}</th><th>{t("userRole")}</th><th>{t("userCountry")}</th><th>{t("userMissions")}</th><th>{t("userTrips")}</th></tr></thead>
          <tbody>{rows.map((u) => (
            <tr key={u.id}><td>{u.name}</td><td>{u.email}</td><td>{t(u.role === "root" ? "roleRoot" : u.role === "superadmin" ? "roleSuperadmin" : "roleEnduser")}</td><td>{u.country ?? "—"}</td><td>{u.missions}</td><td>{u.trip_events}</td></tr>
          ))}</tbody>
        </table>
      )}
    </section>
  );
}

// ------------------------------------------------------------------ outside services
function IntegrationsPanel() {
  const { t } = useI18n();
  const [view, setView] = useState<IntegrationsView | null>(null);
  const [out, setOut] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  useEffect(() => { api.admin.integrations().then(setView).catch(setError); }, []);
  const run = async (fn: () => Promise<Record<string, unknown>>) => {
    setBusy(true); setError(null); setOut(null);
    try { setOut(JSON.stringify(await fn(), null, 2)); } catch (e) { setError(e); } finally { setBusy(false); }
  };
  const flag = (on: boolean, yes: Key, no: Key) => <span className={`pill ${on ? "on" : "off"}`}>{t(on ? yes : no)}</span>;
  return (
    <>
      <section className="card">
        <h3>Wellknown</h3>
        <p className="muted">{t("wkDesc")}</p>
        {view && <div className="chips">{flag(view.wellknown.configured, "configured", "notConfigured")}{flag(view.wellknown.in_every_question, "inEveryQuestion", "notInEveryQuestion")}</div>}
        <div className="row">
          <button className="secondary" disabled={busy} onClick={() => run(api.admin.wkDiscover)}>{t("wkDiscover")}</button>
          <button className="primary" disabled={busy || !view?.wellknown.configured} onClick={() => confirm(t("wkPublishConfirm", { url: view?.mcp_url ?? "" })) && run(api.admin.wkPublish)}>{t("wkPublish")}</button>
        </div>
        <p className="muted small">{t("wkPublishNote")} {view?.mcp_url}</p>
      </section>
      <section className="card">
        <h3>Sandcovery</h3>
        <p className="muted">{t("scDesc")}</p>
        {view && <div className="chips">{flag(view.sandcovery.configured, "configured", "notConfigured")}{flag(view.sandcovery.in_every_question, "inEveryQuestion", "notInEveryQuestion")}</div>}
        <button className="secondary" disabled={busy || !view?.sandcovery.configured} onClick={() => run(api.admin.scTest)}>{t("scTest")}</button>
        {!view?.sandcovery.configured && <p className="muted small">{t("scNeedKey")}</p>}
      </section>
      {out && <p className="muted small">{t("systemSaid")}:</p>}
      {out && <pre lang="en" className="card small" style={{ overflow: "auto", maxHeight: 320 }}>{out}</pre>}
      <ErrorNote error={error} />
    </>
  );
}

// ------------------------------------------------------------------ API keys
function KeysPanel() {
  const { t, lang } = useI18n();
  const [rows, setRows] = useState<ApiKeyRow[]>([]);
  const [name, setName] = useState("");
  const [rate, setRate] = useState(120);
  const [fresh, setFresh] = useState<ApiKeyRow | null>(null);
  const [error, setError] = useState<unknown>(null);
  const load = useCallback(() => { api.admin.apiKeys().then(setRows).catch(setError); }, []);
  useEffect(load, [load]);
  const create = async (e: React.FormEvent) => {
    e.preventDefault(); setError(null);
    try { setFresh(await api.admin.createKey(name, rate)); setName(""); load(); } catch (err) { setError(err); }
  };
  return (
    <>
      <form className="card" onSubmit={create}>
        <h3>{t("keysTitle")}</h3>
        <p className="muted">{t("keysNote")}</p>
        <div className="row">
          <label>{t("keyName")}<input value={name} minLength={2} onChange={(e) => setName(e.target.value)} required /></label>
          <label>{t("keyRate")}<input type="number" min={1} max={6000} value={rate} onChange={(e) => setRate(Number(e.target.value))} /></label>
        </div>
        <button className="primary">{t("keyCreate")}</button>
        {fresh?.key && <div className="banner"><b>{t("keyShownOnce")}</b><pre style={{ whiteSpace: "pre-wrap", wordBreak: "break-all" }}>{fresh.key}</pre></div>}
        <ErrorNote error={error} />
      </form>
      <section className="card">
        <table>
          <thead><tr><th>{t("keyName")}</th><th>{t("colKey")}</th><th>{t("keyRate")}</th><th>{t("keyCalls")}</th><th>{t("keyLastUsed")}</th><th /></tr></thead>
          <tbody>{rows.map((k) => (
            <tr key={k.id}>
              <td>{k.name}</td><td><code>{k.prefix}…</code></td><td>{k.rate_per_min}</td><td>{k.calls}</td>
              <td>{k.last_used_at ? when(k.last_used_at, lang) : t("keyNever")}</td>
              <td>{k.revoked ? <span className="pill off">{t("keyRevoked")}</span> : <button className="secondary" onClick={async () => { await api.admin.revokeKey(k.id); load(); }}>{t("keyRevoke")}</button>}</td>
            </tr>
          ))}</tbody>
        </table>
      </section>
    </>
  );
}

// ------------------------------------------------------------------ archive
function ArchivePanel() {
  const { t, lang } = useI18n();
  const [stats, setStats] = useState<ArchiveStats | null>(null);
  const [recent, setRecent] = useState<HistoryItem[]>([]);
  const [error, setError] = useState<unknown>(null);
  useEffect(() => {
    api.admin.archiveStats().then(setStats).catch(setError);
    api.admin.archive(20).then((p) => setRecent(p.items)).catch(setError);
  }, []);
  const download = async (full: boolean) => {
    try {
      const url = URL.createObjectURL(await api.admin.exportArchive(full));
      const a = document.createElement("a"); a.href = url; a.download = "mitaungkot-archive.jsonl"; a.click(); URL.revokeObjectURL(url);
    } catch (e) { setError(e); }
  };
  const dist = (title: string, m: Record<string, number>, name: (k: string) => string) => (
    <div><b>{title}</b>{Object.keys(m).length === 0 ? <p className="muted small">—</p> : <ul className="small">{Object.entries(m).map(([k, v]) => <li key={k}>{name(k)}: {v}</li>)}</ul>}</div>
  );
  return (
    <>
      <section className="card">
        <h3>{t("archStats")}</h3>
        {stats && (
          <div className="row">
            <div><b>{t("archTotal")}</b><div className="metric">{stats.total}</div></div>
            {dist(t("archBySource"), stats.by_source, (k) => code(t, "src", k))}
            {dist(t("archByDecision"), stats.by_decision, (k) => code(t, "st", k))}
            {dist(t("archByZone"), stats.by_zone, (k) => zoneName(k, t))}
            {dist(t("archStale"), stats.stale_layer_mentions, (k) => code(t, "layer", k))}
          </div>
        )}
        <div className="row">
          <button className="secondary" onClick={() => download(false)}>{t("archExport")}</button>
          <button className="secondary" onClick={() => download(true)}>{t("archExportFull")}</button>
        </div>
        <ErrorNote error={error} />
      </section>
      <section className="card">
        <h3>{t("archRecent")}</h3>
        <table>
          <thead><tr><th>{t("colTime")}</th><th>{t("archBySource")}</th><th>{t("histDecision")}</th><th>{t("colZone")}</th><th>{t("histVerified")}</th></tr></thead>
          <tbody>{recent.map((r) => (
            <tr key={r.id}><td>{when(r.created_at, lang)}</td><td>{code(t, "src", r.source)}</td><td>{code(t, "st", r.decision ?? r.status)}</td><td>{r.zone_id ? zoneName(r.zone_id, t) : "—"}</td><td>{r.verification?.status ? code(t, "st", r.verification.status) : "—"}</td></tr>
          ))}</tbody>
        </table>
      </section>
    </>
  );
}

// ------------------------------------------------------------------ backups and baseline
function OpsPanel() {
  const { t, lang } = useI18n();
  const [backups, setBackups] = useState<BackupRow[]>([]);
  const [state, setState] = useState<BaselineState | null>(null);
  const [years, setYears] = useState(20);
  const [error, setError] = useState<unknown>(null);
  const load = useCallback(() => {
    api.admin.backups().then(setBackups).catch(setError);
    api.admin.baseline().then(setState).catch(setError);
  }, []);
  useEffect(load, [load]);
  useEffect(() => {
    if (!state?.run.running) return;
    const id = setInterval(load, 8000);
    return () => clearInterval(id);
  }, [state?.run.running, load]);
  const download = async (name: string) => {
    try {
      const url = URL.createObjectURL(await api.admin.downloadBackup(name));
      const a = document.createElement("a"); a.href = url; a.download = name; a.click(); URL.revokeObjectURL(url);
    } catch (e) { setError(e); }
  };
  const act = async (fn: () => Promise<unknown>) => { setError(null); try { await fn(); load(); } catch (e) { setError(e); } };
  return (
    <>
      <section className="card">
        <h3>{t("backupsTitle")}</h3>
        <p className="muted">{t("backupsNote")}</p>
        <button className="primary" onClick={() => act(api.admin.backupNow)}>{t("backupNow")}</button>
        <table>
          <tbody>{backups.map((b) => (
            <tr key={b.name}><td><code>{b.name}</code></td><td>{(b.bytes / 1024).toFixed(0)} KiB</td><td>{when(b.created_at, lang)}</td><td><button className="secondary" onClick={() => download(b.name)}>{t("backupDownload")}</button></td></tr>
          ))}</tbody>
        </table>
      </section>
      <section className="card">
        <h3>{t("baselineTitle")}</h3>
        <p className="muted">{t("baselineNote")}</p>
        {state && state.stored.length === 0 && <p className="muted small">{t("baselineNone")}</p>}
        {state && state.stored.length > 0 && (
          <table>
            <tbody>{state.stored.map((r) => (
              <tr key={`${r.pack}-${r.variable}`}><td>{regionName({ id: r.pack }, t, lang)}</td><td>{code(t, "layer", r.variable)}</td><td>{r.years[0]}–{r.years[1]} ({r.year_count})</td><td>{t("cellsCount", { n: num(r.valid_cells, lang) })}</td><td className="small">{providerName(r.provider, lang)}</td></tr>
            ))}</tbody>
          </table>
        )}
        <div className="row">
          <label>{t("baselineYears")}<input type="number" min={1} max={45} value={years} onChange={(e) => setYears(Number(e.target.value))} /></label>
          <button className="primary" disabled={state?.run.running} onClick={() => act(() => api.admin.baselineIngest("id-aceh", years))}>{t("baselineStart")}</button>
        </div>
        {state?.run.running && <p className="ok-note">{t("baselineRunning")}: {state.run.variable ? code(t, "layer", state.run.variable) : "…"} ({state.run.done.map((v) => code(t, "layer", v)).join(", ") || "—"})</p>}
        {state && state.run.errors.length > 0 && <p className="muted small">{t("systemSaid")}:</p>}
        {state && state.run.errors.length > 0 && <pre lang="en" className="small" style={{ overflow: "auto", maxHeight: 160 }}>{state.run.errors.join("\n")}</pre>}
        <ErrorNote error={error} />
      </section>
    </>
  );
}

// ------------------------------------------------------------------ the two dashboards
export function RootApp() {
  return (
    <Shell
      title="rootTitle"
      tabs={[
        { id: "overview", label: "tabOverview", body: <OverviewPanel /> },
        { id: "llm", label: "tabLlm", body: <LlmPanel /> },
        { id: "integrations", label: "tabIntegrations", body: <IntegrationsPanel /> },
        { id: "keys", label: "tabApiKeys", body: <KeysPanel /> },
        { id: "ops", label: "tabOps", body: <OpsPanel /> },
        { id: "archive", label: "tabArchive", body: <ArchivePanel /> },
        { id: "countries", label: "tabCountries", body: <CountriesPanel /> },
        { id: "users", label: "tabUsers", body: <UsersPanel /> },
      ]}
    />
  );
}

export function SuperadminApp() {
  return (
    <Shell
      title="superTitle"
      tabs={[
        { id: "overview", label: "tabOverview", body: <OverviewPanel /> },
        { id: "archive", label: "tabArchive", body: <ArchivePanel /> },
        { id: "languages", label: "tabLanguages", body: <LanguagesPanel /> },
        { id: "users", label: "tabUsers", body: <UsersPanel /> },
      ]}
    />
  );
}
