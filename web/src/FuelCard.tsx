/* How much fuel is aboard today: asked before the search so no spot beyond its reach is recommended. */
import { rangeKm } from "./boat";
import { Icon } from "./brand";
import { useI18n } from "./i18n";
import { locale, vesselName } from "./names";
import type { Vessel } from "./types";

const PARTS = [[0.25, "¼"], [0.5, "½"], [0.75, "¾"]] as const;

interface Props { boat: Vessel; fuel: number; hours: number; radiusKm: number; onFuel: (litres: number) => void }

export function FuelCard({ boat, fuel, hours, radiusKm, onFuel }: Props) {
  const { t, lang } = useI18n();
  const n = (v: number) => v.toLocaleString(locale(lang), { maximumFractionDigits: 0 });
  const reach = rangeKm(boat, fuel, hours);
  return (
    <div className="h-card h-fuel" id="fuel">
      <h2><Icon name="boat" />{t("fuelTitle")}</h2>
      <p className="h-hint">{vesselName(boat, t)} · {t("fuelTank", { l: n(boat.tank_l) })}</p>
      <label className="h-litres">
        <span className="h-sr">{t("fuelTitle")}</span>
        <input type="number" inputMode="numeric" min={0} max={boat.tank_l} step={1} value={fuel}
          onChange={(e) => onFuel(Math.max(0, Math.min(boat.tank_l, Math.round(+e.target.value || 0))))} />
        <b>{t("litres")}</b>
      </label>
      <input type="range" min={0} max={boat.tank_l} step={1} value={fuel} aria-label={t("fuelTitle")} onChange={(e) => onFuel(+e.target.value)} />
      <div className="h-days">
        {PARTS.map(([part, label]) => (
          <button key={label} type="button" className={fuel === Math.round(boat.tank_l * part) ? "on" : ""} onClick={() => onFuel(Math.round(boat.tank_l * part))}>{label}</button>
        ))}
        <button type="button" className={fuel === boat.tank_l ? "on" : ""} onClick={() => onFuel(boat.tank_l)}>{t("fuelFull")}</button>
      </div>
      <p className={reach < radiusKm ? "h-warn" : "h-hint"} role="status">
        {reach <= 0 ? t("fuelNone") : reach < radiusKm ? t("fuelShort", { km: n(reach), r: n(radiusKm) }) : t("fuelEnough", { r: n(radiusKm) })}
      </p>
    </div>
  );
}
