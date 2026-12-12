/* The fisher's own boat and engine figures. */
import { useI18n } from "./i18n";
import type { BoatSpecs, Vessel } from "./types";

const FIELDS = [["tank_l", "boatTank"], ["cruise_lph", "boatBurn"], ["speed_kn", "boatSpeed"], ["max_wave_m", "boatWave"], ["max_wind_ms", "boatWind"]] as const;

export function BoatForm({ base, typed, onSpec }: { base: Vessel; typed: BoatSpecs; onSpec: (key: keyof BoatSpecs, text: string) => void }) {
  const { t } = useI18n();
  return (
    <fieldset><legend>{t("boatTitle")}</legend>
      <div className="h-two">
        {FIELDS.map(([key, label]) => (
          <label key={key}>{t(label)}
            <input type="number" inputMode="decimal" step="any" min={0} max={key.startsWith("max_") ? base[key] : undefined}
              value={typed[key] ?? ""} placeholder={String(base[key])} onChange={(e) => onSpec(key, e.target.value)} />
          </label>
        ))}
      </div>
      <p className="h-hint">{t("boatHint")}</p>
    </fieldset>
  );
}
