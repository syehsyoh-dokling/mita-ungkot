/* "Model AI di HP": checks the phone first, then offers only the models it can run, or says what it lacks. */
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Icon } from "../brand";
import { useI18n, type Key } from "../i18n";
import { fitFor, installedModels, MODELS, modelUrl, plugin, type DeviceSpec, type Fit } from "../localmodel";
import { num } from "../names";

export const CHECKED_KEY = "mitaungkot.devicecheck";

export function ModelsPanel({ first = false, onDone }: { first?: boolean; onDone?: () => void }) {
  const { t, lang } = useI18n();
  const p = plugin();
  const [spec, setSpec] = useState<DeviceSpec | null>(null);
  const [fit, setFit] = useState<Fit | null>(null);
  const [have, setHave] = useState<Record<string, number>>({});
  const [progress, setProgress] = useState<Record<string, number>>({});
  const [failed, setFailed] = useState<string | null>(null);

  const [checkFailed, setCheckFailed] = useState(false);

  const refresh = async () => {
    if (!p) return;
    try {
      const [d, h] = await Promise.all([p.device(), installedModels()]);
      setSpec(d); setHave(h); setFit(fitFor(d));
    } catch {
      setCheckFailed(true);
    }
  };
  useEffect(() => {
    refresh();
    let off: (() => void) | undefined;
    try {
      // Capacitor's native bridge hands the listener back directly; a registered plugin returns a promise
      Promise.resolve(p?.addListener("progress", (e) => setProgress((x) => ({ ...x, [e.name]: e.total > 0 ? e.done / e.total : 0 }))))
        .then((h) => { off = h?.remove; })
        .catch(() => undefined);
    } catch { /* progress is a nicety; the download still works */ }
    return () => off?.();
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  if (!p) {
    return <div className="card tint"><p>{t("modelsAppOnly")}</p><Link to="/download" className="primary p-button">{t("dlTitle")}</Link></div>;
  }
  if (checkFailed) {
    return (
      <div className="card tint"><p>{t("modelsCheckFailed")}</p>
        {first && <button type="button" className="primary wide" onClick={onDone}>{t("modelsContinue")}</button>}</div>
    );
  }
  if (!spec || !fit) return <div className="card tint"><p><span className="spinner d-spin" />{t("modelsChecking")}</p></div>;

  const get = async (file: string) => {
    const m = MODELS.find((x) => x.file === file)!;
    setFailed(null); setProgress((x) => ({ ...x, [file]: 0 }));
    try { await p.download({ url: modelUrl(m), name: m.file, sha256: m.sha256 }); } catch { setFailed(file); }
    setProgress((x) => { const n = { ...x }; delete n[file]; return n; });
    refresh();
  };
  const drop = async (file: string) => { await p.remove({ name: file }); refresh(); };
  const gb = (mb: number) => `${num(mb / 1024, lang, 1)} GB`;

  return (
    <div className="m-panel">
      <div className="card m-spec">
        <h3><Icon name="gear" size={20} />{t("modelsYourPhone")}</h3>
        <ul>
          <li><span>{t("modelsPhone")}</span><b>{spec.model}</b></li>
          <li><span>Android</span><b>{spec.android}{spec.abis.includes("arm64-v8a") ? " · 64-bit" : " · 32-bit"}</b></li>
          <li><span>RAM</span><b>{gb(spec.ramMb)}</b></li>
          <li><span>{t("modelsFree")}</span><b>{gb(spec.freeStorageMb)}</b></li>
          <li><span>{t("modelsCores")}</span><b>{spec.cores}</b></li>
        </ul>
      </div>

      {fit.kind === "none" ? (
        <div className="card m-none" role="alert">
          <Icon name="warn" size={28} />
          <p><b>{t("modelsUnsupported")}</b></p>
          <ul><li>{t("specAndroid")}</li><li>{t("specRam", { gb: Math.ceil(MODELS[0].minRamMb / 1000) })}</li><li>{t("specStorage", { gb: num(MODELS[0].minFreeMb / 1000, lang, 1) })}</li></ul>
          <p className="muted small">{t("modelsLacks", { what: fit.missing.map((k) => t(`lack_${k}` as Key)).join(", ") })}</p>
          {first && <button type="button" className="primary wide" onClick={onDone}>{t("modelsContinue")}</button>}
        </div>
      ) : (
        <>
          <p className={`d-note ok`}>{t(fit.kind === "all" ? "modelsFitAll" : "modelsFitSmall")}</p>
          <ul className="m-list">
            {fit.models.map((m) => {
              const got = have[m.file];
              const pr = progress[m.file];
              return (
                <li key={m.file} className="card">
                  <div><b>{t(m.id === "small" ? "modelSmall" : "modelLarge")}</b><small>{m.name} · {num(m.sizeMb, lang, 0)} MB · {m.licence}</small>
                    <span className="muted small">{t(m.id === "small" ? "modelSmallNote" : "modelLargeNote")}</span></div>
                  {pr !== undefined ? (
                    <div className="m-bar" role="progressbar" aria-valuenow={Math.round(pr * 100)}><i style={{ width: `${Math.round(pr * 100)}%` }} /><span>{Math.round(pr * 100)}%</span></div>
                  ) : got ? (
                    <div className="m-row"><span className="m-ok"><Icon name="check" size={16} />{t("modelReady")}</span><button type="button" className="secondary" onClick={() => drop(m.file)}>{t("modelRemove")}</button></div>
                  ) : (
                    <button type="button" className="primary" onClick={() => get(m.file)}><Icon name="download" size={18} />{t("modelGet", { mb: num(m.sizeMb, lang, 0) })}</button>
                  )}
                  {failed === m.file && <p className="h-warn" role="alert">{t("modelFailed")}</p>}
                </li>
              );
            })}
          </ul>
          <p className="muted small">{t("modelsWifi")}</p>
          {first && <button type="button" className="primary wide" onClick={onDone}>{t("modelsContinue")}</button>}
        </>
      )}
    </div>
  );
}

export function Models() {
  const { t } = useI18n();
  return (
    <section className="screen">
      <h2><Icon name="spark" />{t("modelsTitle")}</h2>
      <p className="muted small">{t("modelsLead")}</p>
      <ModelsPanel />
    </section>
  );
}

/** First start of the Android app: check the phone before anything else. An unsuitable phone stops here. */
export function FirstCheck({ onDone }: { onDone: () => void }) {
  const { t } = useI18n();
  return (
    <div className="app"><main><section className="screen">
      <h2><Icon name="shield" />{t("phoneCheckTitle")}</h2>
      <p className="muted small">{t("checkLead")}</p>
      <ModelsPanel first onDone={() => { localStorage.setItem(CHECKED_KEY, "1"); onDone(); }} />
    </section></main></div>
  );
}

/** true when the phone was checked before and passed; an unsuitable phone is checked again each start */
export const checkedBefore = () => localStorage.getItem(CHECKED_KEY) === "1";
