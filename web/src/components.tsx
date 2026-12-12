import { useI18n, type Key } from "./i18n";
import { code, errorText, num } from "./names";
import type { DataState, Evidence, Outcome, TraceStep } from "./types";

export function DataChips({ data }: { data: Evidence["data"] }) {
  const { t, lang } = useI18n();
  return (
    <div className="chips">
      {Object.entries(data).map(([layer, d]: [string, DataState]) => (
        <span key={layer} className={`chip ${d.status}`}>
          {code(t, "layer", layer)} · {t(d.status as Key)}
          {d.age_days !== undefined && ` · ${num(d.age_days, lang, 1)} ${t("days")}`}
        </span>
      ))}
    </div>
  );
}

export function Banner({ kind, children }: { kind: "go" | "nogo" | "refused" | "warn"; children: React.ReactNode }) {
  return <div className={`banner ${kind}`}>{children}</div>;
}

/** `error` is whatever was caught, or the key of one of the app's own messages; it is worded when shown. */
export function ErrorNote({ error }: { error: unknown }) {
  const { t } = useI18n();
  return error ? <p className="error" role="alert">{errorText(error, t)}</p> : null;
}

const PHASES = ["reason", "connect", "act", "prove"] as const;
const PHASE_KEY = { reason: "phaseReason", connect: "phaseConnect", act: "phaseAct", prove: "phaseProve" } as const;

/** How this answer was checked: the four phases, the independent engines and, when present, the sandbox that re-derived the numbers. */
export function Proof({ trace, verification, registry }: { trace?: TraceStep[]; verification?: Evidence["verification"]; registry?: Outcome["registry"] }) {
  const { t, lang } = useI18n();
  if (!trace?.length) return null;
  const v = verification;
  return (
    <details className="proof">
      <summary>{t("proofTitle")}{v?.receipts.length ? ` · ${t("proofAgree", { a: v.counts.agree, n: v.receipts.length })}` : ""}</summary>
      {PHASES.map((p) => {
        const steps = trace.filter((s) => s.phase === p);
        return steps.length === 0 ? null : (
          <div className="phase" key={p}>
            <h4>{t(PHASE_KEY[p])}</h4>
            {steps.map((s) => (
              <p key={s.step} className="small"><span className={`chip ${s.status === "ok" || s.status === "answered" ? "fresh" : s.status === "unavailable" ? "aging" : "degraded"}`}>{s.status === "ok" ? t("ok") : code(t, "st", s.status)}</span> <b>{code(t, "step", s.step)}</b> <span className="muted">{num(s.ms, lang)} ms</span></p>
            ))}
          </div>
        );
      })}
      {v?.sandbox && (
        <p className="small">{v.sandbox.status === "ran" ? t("sandboxRan", { id: v.sandbox.sandbox_id ?? "", p: v.sandbox.provider ?? "—" }) : `${t("sandboxOff")} (${code(t, "st", v.sandbox.status)})`}</p>
      )}
      {registry && (
        <div className="small">
          <b>{t("registryTitle")}</b>
          {Object.entries(registry.needs).map(([need, r]) => <div key={need} className="muted">{code(t, "need", need)}: {r.recommendation ? r.recommendation.agent : t("registryNone")}</div>)}
          <div className="muted">{t("registryNote")}</div>
        </div>
      )}
    </details>
  );
}
