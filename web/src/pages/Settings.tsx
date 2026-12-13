/* Account, language, the boat and its engine, privacy: in one place. */
import { useState } from "react";
import { Link } from "react-router-dom";
import { BoatForm } from "../BoatForm";
import { Icon, Screen } from "../brand";
import { FuelCard } from "../FuelCard";
import { useI18n, type Key } from "../i18n";
import { fishName, vesselName } from "../names";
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
  // the trip settings the fish search uses, kept in the shared trip state
  const [form, setForm] = useState({ species: trip.species, hours: trip.hours, radius: trip.radius, stops: trip.stops });
  const update = (patch: Partial<typeof form>) => { Object.assign(trip, patch); setForm((f) => ({ ...f, ...patch })); };
  const toggle = (id: string) => update({ species: form.species.includes(id) ? form.species.filter((s) => s !== id) : [...form.species, id] });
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
      {spot.ref && (
        <div className="card h-trip-settings">
          <h2><Icon name="boat" />{t("tripSettings")}</h2>
          <fieldset><legend>{t("species")}</legend>
            <div className="chips">
              {spot.ref.species.map((s) => (
                <button key={s.id} type="button" className={`chip pick ${form.species.includes(s.id) ? "on" : ""}`} aria-pressed={form.species.includes(s.id)} onClick={() => toggle(s.id)}>
                  {fishName(s.id, t, lang === "id" ? s.name_id : s.name_en)}
                </button>
              ))}
            </div>
          </fieldset>
          <div className="h-three">
            <label>{t("fishingHours")}<input type="number" min={0} max={24} step={0.5} value={form.hours} onChange={(e) => update({ hours: +e.target.value })} /></label>
            <label>{t("radiusLabel")}<input type="number" min={5} max={500} step={5} defaultValue={form.radius}
              onChange={(e) => { const km = +e.target.value; if (km >= 5 && km <= 500) update({ radius: km }); }}
              onBlur={(e) => { e.target.value = String(form.radius); }} /></label>
            <label>{t("stopsLabel")}
              <select value={form.stops} onChange={(e) => update({ stops: +e.target.value })}>
                {[1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n}</option>)}
              </select>
            </label>
          </div>
          <p className="h-hint">{t("radiusHint")}</p>
        </div>
      )}
      {boat.boat && boat.fuel !== undefined && <FuelCard boat={boat.boat} fuel={boat.fuel} hours={trip.hours} radiusKm={trip.radius} onFuel={boat.setFuel} />}
      <Link to="/privacy" className="card d-link">
        <span className="tile navy"><Icon name="lock" size={26} /></span>
        <span><b>{t("privacyPolicy")}</b></span>
        <Icon name="chevron" />
      </Link>
    </Screen>
  );
}
