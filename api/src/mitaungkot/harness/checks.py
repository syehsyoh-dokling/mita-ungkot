"""Checks that compare a model answer with the engine evidence.

Each check returns ``None`` when it passes or a :class:`Failure`. Messages are written for the
model (English, specific, with the expected value) so a retry can fix exactly what was wrong.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from pydantic import ValidationError

from ..engine.geo import NM_KM
from .schema import Answer

COORD_TOL_DEG = 0.01
DISTANCE_TOL = (0.2, 0.02)  # absolute nm, relative
FUEL_TOL = (1.0, 0.03)  # absolute litres, relative
QUANTITY = re.compile(r"(\d+(?:[.,]\d+)?)\s*(mil laut|nautical miles?|nm|liters?|litres?|km)\b", re.IGNORECASE)


@dataclass
class Failure:
    check: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return {"check": self.check, "message": self.message}


Evidence = dict[str, Any]
Check = Callable[[Answer, Evidence], Failure | None]


def _close(value: float, expected: float, tol: tuple[float, float]) -> bool:
    return abs(value - expected) <= max(tol[0], tol[1] * abs(expected))


def _candidate(evidence: Evidence, zone_id: str | None) -> dict[str, Any] | None:
    return next((c for c in evidence.get("candidates", []) if c["id"] == zone_id), None)


def _feasible(a: Answer, ev: Evidence) -> dict[str, Any] | None:
    if a.decision != "go":
        return None
    cand = _candidate(ev, a.zone_id)
    return cand if cand and cand["feasible"] else None


def check_decision(a: Answer, ev: Evidence) -> Failure | None:
    has_trip = ev.get("recommended_id") is not None
    if a.decision == "go" and not has_trip:
        codes = [b["code"] for b in ev.get("blockers", [])]
        return Failure("decision", f"decision must be no_go: the engine found no feasible trip (blockers: {codes})")
    if a.decision == "no_go" and has_trip:
        return Failure("decision", f"decision must be go: the engine found a feasible trip ({ev['recommended_id']})")
    return None


def check_no_go_reasons(a: Answer, ev: Evidence) -> Failure | None:
    if a.decision != "no_go":
        return None
    codes = [b["code"] for b in ev.get("blockers", [])]
    if not a.reasons:
        return Failure("reasons", f"a no_go answer must list reasons taken from the evidence blockers: {codes}")
    unknown = [r for r in a.reasons if r not in codes]
    if unknown:
        return Failure("reasons", f"reasons {unknown} are not evidence blockers; allowed: {codes}")
    if a.zone_id is not None:
        return Failure("reasons", "a no_go answer must not name a zone_id")
    return None


def check_zone(a: Answer, ev: Evidence) -> Failure | None:
    if a.decision != "go":
        return None
    cand = _candidate(ev, a.zone_id)
    feasible = [c["id"] for c in ev.get("candidates", []) if c["feasible"]]
    if cand is None:
        return Failure("zone", f"zone_id {a.zone_id!r} is not an evidence candidate; feasible ids: {feasible}")
    if not cand["feasible"]:
        return Failure("zone", f"zone {a.zone_id} is not feasible ({cand['blockers']}); feasible ids: {feasible}")
    if a.target_lat is None or a.target_lon is None:
        return Failure("zone", f"target_lat and target_lon are required: {cand['lat']}, {cand['lon']}")
    if abs(a.target_lat - cand["lat"]) > COORD_TOL_DEG or abs(a.target_lon - cand["lon"]) > COORD_TOL_DEG:
        return Failure("zone", f"target must be {cand['lat']}, {cand['lon']} for zone {a.zone_id}")
    return None


def check_distance(a: Answer, ev: Evidence) -> Failure | None:
    cand = _feasible(a, ev)
    if cand is None:
        return None
    expected = cand["fuel"]["distance_one_way_nm"]
    if a.distance_one_way_nm is None or not _close(a.distance_one_way_nm, expected, DISTANCE_TOL):
        return Failure("distance", f"distance_one_way_nm must be {expected} (engine route), got {a.distance_one_way_nm}")
    return None


def check_fuel(a: Answer, ev: Evidence) -> Failure | None:
    cand = _feasible(a, ev)
    if cand is None:
        return None
    expected = cand["fuel"]["fuel_required_l"]
    if a.fuel_required_l is None or not _close(a.fuel_required_l, expected, FUEL_TOL):
        return Failure("fuel", f"fuel_required_l must be {expected} (engine, includes reserve), got {a.fuel_required_l}")
    if a.fuel_required_l > cand["fuel"]["tank_l"]:
        return Failure("fuel", f"fuel_required_l exceeds the tank ({cand['fuel']['tank_l']} l)")
    return None


def check_species_and_gear(a: Answer, ev: Evidence) -> Failure | None:
    cand = _feasible(a, ev)
    if cand is None:
        return None
    if not a.species:
        return Failure("species", f"species must list at least one of {cand['species']}")
    extra = [s for s in a.species if s not in cand["species"]]
    if extra:
        return Failure("species", f"species {extra} are not supported at zone {cand['id']}; allowed: {cand['species']}")
    if not a.gear:
        return Failure("gear", f"gear must list what to bring; allowed per species: {cand['gear_by_species']}")
    onboard = set(ev["vessel"]["gears"])
    missing = [g for g in a.gear if g not in onboard]
    if missing:
        return Failure("gear", f"gear {missing} is not on this vessel; on board: {sorted(onboard)}")
    for sp in a.species:
        if not set(a.gear) & set(cand["gear_by_species"][sp]):
            return Failure("gear", f"no listed gear catches {sp}; use one of {cand['gear_by_species'][sp]}")
    return None


def check_caveats(a: Answer, ev: Evidence) -> Failure | None:
    if a.decision != "go":
        return None
    if not a.caveats:
        return Failure("caveats", "a go answer must carry at least one caveat (the score is a habitat match, not a sighting)")
    if ev.get("confidence") != "high" and len(a.caveats) < 2:
        aging = [k for k, d in ev["data"].items() if d["status"] in ("aging", "degraded")]
        return Failure("caveats", f"confidence is {ev.get('confidence')}: add a caveat about the age of {aging}")
    limited = ev.get("region_limited")
    if limited and not any("wilayah" in c.lower() or "region" in c.lower() for c in a.caveats):
        return Failure(
            "caveats",
            f"the boat's reach ({limited['reach_nm']} nm) crosses the edge of the downloaded region "
            f"(edges within reach: {limited['edges_within_reach_nm']}): add a caveat saying better zones may "
            "lie outside the downloaded region (use the word 'wilayah' or 'region')",
        )
    return None


def check_crosscheck(a: Answer, ev: Evidence) -> Failure | None:
    """A "go" must not rest on a figure that an independent engine contradicts."""
    cand = _feasible(a, ev)
    if cand is None:
        return None
    bad = [
        r for r in (ev.get("verification") or {}).get("receipts", [])
        if r["status"] == "disagree" and r["id"].endswith(f":{cand['id']}")
    ]
    if bad:
        names = [f"{r['quantity']} (engine {r['primary']['value']} vs {r['secondary']['value']} {r['unit']})" for r in bad]
        return Failure("crosscheck", f"an independent engine contradicts the numbers for zone {cand['id']}: {names}")
    return None


def _allowed_quantities(ev: Evidence, cand: dict[str, Any] | None) -> list[float]:
    values: list[float] = []
    if ev.get("vessel"):
        values.append(float(ev["vessel"]["tank_l"]))
    if cand:
        f = cand["fuel"]
        nm = [f["distance_one_way_nm"], f["distance_round_trip_nm"], cand["route"]["distance_nm"]]
        values += nm + [round(x * NM_KM, 1) for x in nm]
        values += [f["fuel_required_l"], f["fuel_cruise_l"], f["fuel_fishing_l"], f["fuel_reserve_l"]]
        values.append(cand["drivers"]["front_distance_km"])
        if cand["drivers"].get("chl_front_distance_km") is not None:
            values.append(cand["drivers"]["chl_front_distance_km"])
    return values


def check_numbers_in_text(a: Answer, ev: Evidence) -> Failure | None:
    """Every distance or fuel figure written in the free text must come from the engine."""
    allowed = _allowed_quantities(ev, _feasible(a, ev))
    for line in [*a.steps, *a.caveats]:
        for number, unit in QUANTITY.findall(line):
            value = float(number.replace(",", "."))
            if not any(abs(value - x) <= max(0.6, 0.03 * abs(x)) for x in allowed):
                return Failure(
                    "numbers_in_text", f"the text states '{number} {unit}', which is not an engine figure; allowed values: {allowed}"
                )
    return None


CHECKS: tuple[Check, ...] = (
    check_decision,
    check_no_go_reasons,
    check_zone,
    check_distance,
    check_fuel,
    check_species_and_gear,
    check_caveats,
    check_crosscheck,
    check_numbers_in_text,
)


def verify(raw: Any, evidence: Evidence) -> tuple[Answer | None, list[Failure]]:
    """Return ``(answer, failures)``. An empty failure list means the answer may be shown."""
    try:
        answer = raw if isinstance(raw, Answer) else Answer.model_validate(raw)
    except ValidationError as exc:
        problems = "; ".join(f"{'.'.join(str(p) for p in e['loc'])}: {e['msg']}" for e in exc.errors())
        return None, [Failure("schema", f"answer does not match the schema: {problems}")]
    return answer, [f for f in (check(answer, evidence) for check in CHECKS) if f is not None]
