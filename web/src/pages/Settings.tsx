/* Account, language, the boat and its engine, privacy: in one place. */
import { Link } from "react-router-dom";
import { BoatForm } from "../BoatForm";
import { Icon, Screen } from "../brand";
import { FuelCard } from "../FuelCard";
import { useI18n, type Key } from "../i18n";
import { vesselName } from "../names";
import { usePlace } from "../place";
import { useSession } from "../state";
import { trip } from "../trip";
import type { Lang } from "../types";
import { useBoat } from "../useBoat";

export function Settings() {
  const { t, lang, languages, setLang } = useI18n();
  const { user } = useSession();
  const spot = usePlace(trip.radius, { locate: false });
  const boat = useBoat(spot.ref);
  return (
    <Screen title={t("menuSettings")}>
      <Link to="/account" className="card d-link">
        <span className="tile navy"><Icon name="user" size={26} /></span>
        <span><b>{t("navAccount")}</b><small>{user ? `${user.name} · ${user.email}` : t("accountGuest")}</small></span>
        <Icon name="chevron" />
      </Link>
      <div className="card">
        <label>{t("interfaceLanguage")}
          <div className="field"><Icon name="globe" />
            <select value={lang} onChange={(e) => setLang(e.target.value as Lang)}>{languages.map((l) => <option key={l} value={l}>{t(`langName_${l}` as Key)}</option>)}</select>
          </div>
        </label>
      </div>
      <div className="card d-boat">
        {!spot.ref && !spot.loadError && <p className="muted">{t("loading")}</p>}
        {spot.loadError && <div className="h-warn">{t("noteApi")} <button type="button" onClick={spot.retry}>{t("retry")}</button></div>}
        {boat.base && (
          <>
            <label>{t("vessel")}
              <select value={boat.vessel} onChange={(e) => boat.setVessel(e.target.value)}>
                {spot.ref!.vessels.map((v) => <option key={v.id} value={v.id}>{vesselName(v, t)} · {v.tank_l} L</option>)}
              </select>
            </label>
            <BoatForm base={boat.base} typed={boat.typed} onSpec={boat.setSpec} />
          </>
        )}
      </div>
      {boat.boat && boat.fuel !== undefined && <FuelCard boat={boat.boat} fuel={boat.fuel} hours={trip.hours} radiusKm={trip.radius} onFuel={boat.setFuel} />}
      <Link to="/privacy" className="card d-link">
        <span className="tile navy"><Icon name="lock" size={26} /></span>
        <span><b>{t("privacyPolicy")}</b></span>
        <Icon name="chevron" />
      </Link>
    </Screen>
  );
}
