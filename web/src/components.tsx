import { useI18n, type Key } from "./i18n";
import type { DataState, Evidence } from "./types";

export function DataChips({ data }: { data: Evidence["data"] }) {
  const { t } = useI18n();
  return (
    <div className="chips">
      {Object.entries(data).map(([layer, d]: [string, DataState]) => (
        <span key={layer} className={`chip ${d.status}`}>
          {layer} · {t(d.status as Key)}
          {d.age_days !== undefined && ` · ${d.age_days} ${t("days")}`}
        </span>
      ))}
    </div>
  );
}

export function Banner({ kind, children }: { kind: "go" | "nogo" | "refused" | "warn"; children: React.ReactNode }) {
  return <div className={`banner ${kind}`}>{children}</div>;
}

export function ErrorNote({ error }: { error: string | null }) {
  return error ? <p className="error" role="alert">{error}</p> : null;
}
