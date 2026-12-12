/* Catches recorded on this phone, plus those already sent to the account. */
import { useEffect, useState } from "react";
import { api } from "./api";
import { useI18n } from "./i18n";
import { fishName, num, when } from "./names";
import { loadQueue } from "./offline";
import { useSession } from "./state";
import type { TripEvent } from "./types";

export function CatchLog() {
  const { t, lang } = useI18n();
  const { user } = useSession();
  const [sent, setSent] = useState<TripEvent[]>([]);
  useEffect(() => {
    if (user) api.trips().then(setSent).catch(() => undefined); // without signal the phone's own list still shows
  }, [user]);
  const waiting = loadQueue();
  const catches = [...waiting, ...sent.filter((s) => !waiting.some((w) => w.id === s.id))]
    .filter((e) => e.kind === "catch")
    .sort((a, b) => b.recorded_at.localeCompare(a.recorded_at));
  return (
    <div className="card">
      <h3>{t("logTitle")}</h3>
      {catches.length === 0 && <p className="muted">{t("catchNone")}</p>}
      {catches.map((c) => {
        const { weight_kg, species, notes } = c.payload as { weight_kg?: number; species?: string; notes?: string };
        return (
          <div className="item" key={c.id}>
            <div className="grow">
              <b>{[species ? fishName(species, t, species) : t("tripWord"), typeof weight_kg === "number" ? `${num(weight_kg, lang)} kg` : null].filter(Boolean).join(" · ")}</b>
              <span className="muted small">{when(c.recorded_at, lang)}{notes ? ` · ${notes}` : ""}</span>
            </div>
            {waiting.some((w) => w.id === c.id) && <span className="pill warn">{t("catchWaiting")}</span>}
          </div>
        );
      })}
    </div>
  );
}
