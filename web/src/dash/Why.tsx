/* Why a day is not a fishing day: the main cause in one line, then the numbers behind it. */
import { useI18n } from "../i18n";
import { Icon } from "../brand";
import { compassPoint } from "../geo";
import { code, num } from "../names";
import type { DayWarning, DayWhy } from "../types";

function useWhy() {
  const { t, lang } = useI18n();
  const n = (v: number | null | undefined, d = 1) => num(v ?? 0, lang, d);
  const date = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString(lang === "id" ? "id-ID" : "en-GB", { day: "numeric", month: "short" }) : "—");
  const boatName = (id: string | null) => (id ? code(t, "vessel", id) : t("yourBoat"));

  const headline = (w: DayWhy): string => {
    switch (w.kind) {
      case "start_on_land": return t("whyStartOnLand", { n: w.fish_places ?? 0, w: n(w.water_km) });
      case "no_route": return t("whyBlockedWater", { n: w.fish_places ?? 0 });
      case "hazard": {
        const parts = [
          w.wave_over && w.wave_m !== null ? t("whyWave", { w: n(w.wave_m), l: n(w.boat.max_wave_m, 2) }) : null,
          w.wind_over && w.wind_ms !== null ? t("whyWind", { v: n(w.wind_ms), l: n(w.boat.max_wind_ms) }) : null,
          w.season ? t("whySeason") : null,
          w.official_warning ? t("whyWarning") : null,
        ].filter(Boolean);
        return t("whyHazard", { n: w.fish_places ?? 0, what: parts.join(", ") || t("whyRough") });
      }
      case "out_of_reach": return t("whyOutOfReach", { f: n(w.fish_km), r: n(w.boat.range_km) });
      case "no_fish": return t("whyNoFish", { r: n(w.radius_km, 0) });
      case "storm": return t("whyStorm", { name: w.name ?? "", km: n(w.storm_km, 0) });
    }
  };

  const details = (w: DayWhy): string[] => {
    const out: string[] = [];
    const sat = w.layers.map((l) => t(l.layer === "sst" ? "whyLayerSst" : "whyLayerChl", { d: date(l.time_end) })).join(" & ");
    if (w.kind === "start_on_land") {
      out.push(t("whyNearestFish", { f: n(w.fish_km) }));
      out.push(t("whyPickTpi"));
    } else if (w.kind === "no_route") {
      out.push(t("whyDraft", { d: n(w.draft_m), f: n(w.fish_km) }));
      out.push(t("whyPickTpi"));
    } else if (w.kind === "hazard") {
      out.push(t("whyHazardLimits", { w: n(w.boat.max_wave_m, 2), v: n(w.boat.max_wind_ms) }));
      out.push(t("whyWaitCalm"));
    } else if (w.kind === "out_of_reach") {
      if (w.boat.full_range_km) out.push(t(w.boat.full_range_km >= (w.fish_km ?? 0) ? "whyFullTankOk" : "whyFullTankShort", { l: n(w.boat.full_tank_l, 0), r: n(w.boat.full_range_km) }));
      for (const b of w.boats ?? []) out.push(t("whyBiggerBoat", { b: boatName(b.id), r: n(b.range_km, 0), w: n(b.max_wave_m, 2) }));
      if (!w.boat.full_range_km && !(w.boats ?? []).length) out.push(t("whyNoBoatReaches"));
    } else if (w.kind === "no_fish") {
      if (sat) out.push(t("whyNoFishData", { s: sat }));
      out.push(t("whyNoFishTry"));
    }
    if (w.kind !== "no_fish" && w.kind !== "storm" && sat) out.push(t("whyFishFrom", { s: sat }));
    return out;
  };
  return { headline, details };
}

export function WhyLine({ why }: { why: DayWhy }) {
  return <>{useWhy().headline(why)}</>;
}

export function WhyDetails({ why }: { why: DayWhy }) {
  const { details } = useWhy();
  return <ul className="d-why">{details(why).map((s) => <li key={s}>{s}</li>)}</ul>;
}

/** What to watch on a go day: none of it stops the trip. */
export function Warnings({ list }: { list?: DayWarning[] }) {
  const { t, lang } = useI18n();
  if (!list?.length) return null;
  const n = (v: number | null | undefined, d = 1) => num(v ?? 0, lang, d);
  const text = (w: DayWarning) => {
    if (w.kind === "rough_for_season") return t("warnSeason");
    if (w.kind === "storm_far") return t("warnStormFar", { name: w.name ?? "", km: n(w.km, 0) });
    const what = w.risk.map((r) => t(r.kind === "high_waves" ? "riskWaves" : r.kind === "strong_wind" ? "riskWind" : "riskCurrent", { v: n(r.value) })).join(", ");
    return t("warnNearRoute", { km: n(w.km, 0), dir: code(t, "dirl", compassPoint(w.bearing)), what });
  };
  return (
    <ul className="d-warn">
      {list.map((w, i) => <li key={i}><Icon name="warn" size={16} /><span>{text(w)}</span></li>)}
    </ul>
  );
}
