/* "Add to plan" beside any fishing place. */
import { useState } from "react";
import { Link } from "react-router-dom";
import { Icon } from "./brand";
import { useI18n } from "./i18n";
import { addPoint, samePlace, usePlan, type Added, type PlanPoint } from "./trip";

export function AddPoint({ point, pack }: { point: PlanPoint; pack: string }) {
  const { t } = useI18n();
  const plan = usePlan();
  const [refused, setRefused] = useState<Added | null>(null);
  if (plan.points.some((p) => samePlace(p, point))) {
    return <Link to="/missions" className="p-added"><Icon name="check" size={16} />{t("inPlan")}</Link>;
  }
  return (
    <span className="p-add">
      <button type="button" onClick={() => setRefused(addPoint(point, pack))}><Icon name="pin" size={16} />{t("addToPlan")}</button>
      {refused && refused !== "added" && <span role="alert">{t(refused === "full" ? "planFull" : "planOtherRegion")}</span>}
    </span>
  );
}
