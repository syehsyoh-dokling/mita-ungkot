/* "Perlengkapan Melaut": what to load before leaving, ticked off on this device. */
import { useState } from "react";
import { Link } from "react-router-dom";
import { Screen } from "../brand";
import { CATCH, gearFor, loadTicks, SAFETY, saveTicks, SUPPLIES } from "../gear";
import { useI18n } from "../i18n";
import { code, fishList, vesselName } from "../names";
import { amount } from "../PlanParts";
import { usePlace } from "../place";
import { trip, usePlan } from "../trip";
import { useBoat } from "../useBoat";

export function Gear() {
  const { t, lang } = useI18n();
  const plan = usePlan();
  const spot = usePlace(trip.radius, { locate: false, region: plan.points.length ? plan.pack : undefined });
  const { boat } = useBoat(spot.ref);
  const [ticks, setTicks] = useState(loadTicks);
  const keep = (next: string[]) => { setTicks(next); saveTicks(next); };
  const fish = [...new Set(plan.points.length ? plan.points.flatMap((p) => p.species) : trip.species)];
  const gear = gearFor(fish, spot.ref?.species ?? [], boat);
  const gearName = (g: string) => code(t, "gear", g);
  const totals = plan.result?.data.totals;

  const box = (id: string, label: string, note?: string) => (
    <label key={id} className="p-tick">
      <input type="checkbox" checked={ticks.includes(id)} onChange={(e) => keep(e.target.checked ? [...ticks, id] : ticks.filter((x) => x !== id))} />
      <span>{label}{note && <small>{note}</small>}</span>
    </label>
  );

  return (
    <Screen title={t("menuGear")}>
      <p className="lead">{fish.length ? t("gearFor", { f: fishList(fish, t) }) : t("gearNoFish")}</p>
      {!fish.length && <Link to="/missions" className="secondary p-button">{t("choosePoint")}</Link>}
      <div className="p-grid">
        <div className="p-col">
          {fish.length > 0 && (
            <div className="card">
              <h3>{t("gearFishing")}</h3>
              {boat && <p className="h-hint">{vesselName(boat, t)}</p>}
              {!spot.ref && <p className="muted">{t(spot.loadError ? "noteApi" : "loading")}</p>}
              {gear.onBoat.map((g) => box(`gear_${g.gear}`, gearName(g.gear), fishList(g.fish, t)))}
              {gear.without.map((w) => <p className="h-warn" key={w.fish}>{t("gearMissing", { f: fishList([w.fish], t), g: w.usual.map(gearName).join(", ") })}</p>)}
            </div>
          )}
          <div className="card">
            <h3>{t("gearFuel")}</h3>
            {totals
              ? <>
                {box("fuel", t("fuelTake", { l: amount(totals.fuel_required_l, lang, 0) }), t("fuelTakeNote"))}
                {!totals.fits_fuel && <p className="h-warn">{t("fuelShortPlan", { a: amount(totals.fuel_aboard_l, lang, 0), l: amount(totals.fuel_required_l - totals.fuel_aboard_l, lang, 0) })}</p>}
              </>
              : <p className="muted">{t("fuelNoPlan")} <Link to="/missions">{t("choosePoint")}</Link></p>}
          </div>
          <div className="card">
            <h3>{t("gearCatch")}</h3>
            {CATCH.map((id) => box(id, t(`g_${id}`)))}
          </div>
        </div>
        <div className="p-col">
          <div className="card">
            <h3>{t("gearSafety")}</h3>
            {SAFETY.map((id) => box(id, t(`g_${id}`)))}
          </div>
          <div className="card">
            <h3>{t("gearSupplies")}</h3>
            {SUPPLIES.map((id) => box(id, t(`g_${id}`)))}
          </div>
        </div>
      </div>
      <button type="button" className="secondary" onClick={() => keep([])} disabled={!ticks.length}>{t("gearReset")}</button>
    </Screen>
  );
}
