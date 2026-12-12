"""Third cross-check: re-derive route length and fuel inside an isolated Sandcovery sandbox.

The script below uses only the Python standard library and shares nothing with the engine: distance is the Vincenty
inverse formula on the WGS84 ellipsoid (the engine is spherical, the second engine is pyproj), fuel is plain arithmetic
from the vessel's burn rates. Its output is compared with the engine's figures and written as receipts that name the
sandbox. When no sandbox can be had the result is "unavailable", reported in the trace, and the answer is not changed.
"""

from __future__ import annotations

import base64
import hashlib
import json
from typing import Any

from ..integrations.sandcovery import SandboxError, Sandcovery
from .receipts import AGREE, Reading, Receipt, compare, inputs_hash

ENGINE = "stdlib Vincenty + arithmetic (Sandcovery sandbox)"
DISTANCE_TOL = (0.15, 0.007)
FUEL_TOL = (0.5, 0.03)

SCRIPT = r'''
import json, math
data = json.loads(INPUT)
A, F = 6378137.0, 1 / 298.257223563
B = (1 - F) * A
NM = 1852.0

def vincenty(p, q):
    (la1, lo1), (la2, lo2) = [(math.radians(x), math.radians(y)) for x, y in (p, q)]
    if la1 == la2 and lo1 == lo2:
        return 0.0
    U1, U2 = math.atan((1 - F) * math.tan(la1)), math.atan((1 - F) * math.tan(la2))
    L = lo2 - lo1
    lam = L
    for _ in range(200):
        sl, cl = math.sin(lam), math.cos(lam)
        ss = math.hypot(math.cos(U2) * sl, math.cos(U1) * math.sin(U2) - math.sin(U1) * math.cos(U2) * cl)
        cs = math.sin(U1) * math.sin(U2) + math.cos(U1) * math.cos(U2) * cl
        sig = math.atan2(ss, cs)
        sa = math.cos(U1) * math.cos(U2) * sl / ss
        c2a = 1 - sa * sa
        c2m = cs - 2 * math.sin(U1) * math.sin(U2) / c2a if c2a else 0.0
        C = F / 16 * c2a * (4 + F * (4 - 3 * c2a))
        new = L + (1 - C) * F * sa * (sig + C * ss * (c2m + C * cs * (-1 + 2 * c2m * c2m)))
        if abs(new - lam) < 1e-12:
            lam = new
            break
        lam = new
    u2 = c2a * (A * A - B * B) / (B * B)
    k1 = (math.sqrt(1 + u2) - 1) / (math.sqrt(1 + u2) + 1)
    a_ = (1 + k1 * k1 / 4) / (1 - k1)
    b_ = k1 * (1 - 3 * k1 * k1 / 8)
    ds = b_ * ss * (c2m + b_ / 4 * (cs * (-1 + 2 * c2m * c2m) - b_ / 6 * c2m * (-3 + 4 * ss * ss) * (-3 + 4 * c2m * c2m)))
    return B * a_ * (sig - ds)

out = {}
for c in data["candidates"]:
    pts = c["waypoints"]
    nm = sum(vincenty(pts[i], pts[i + 1]) for i in range(len(pts) - 1)) / NM
    v = data["vessel"]
    pen = 1.0 + 0.10 * max(0.0, c["wave_m"] - 0.5)
    fuel = (v["cruise_lph"] * (c["hours_out"] + c["hours_back"]) * pen + v["idle_lph"] * c["hours_fishing"]) * (1.0 + v["reserve_frac"])
    out[c["id"]] = {"distance_nm": round(nm, 2), "fuel_l": round(fuel, 1)}
print(json.dumps(out, sort_keys=True))
'''


def _payload(evidence: dict[str, Any]) -> dict[str, Any] | None:
    vessel = evidence.get("vessel")
    cands = []
    for c in evidence.get("candidates", []):
        if c.get("feasible") and c.get("route") and c.get("fuel"):
            f = c["fuel"]
            cands.append({
                "id": c["id"], "waypoints": [[p[0], p[1]] for p in c["route"]["waypoints"]],
                "hours_out": f["hours_out"], "hours_back": f["hours_back"], "hours_fishing": f["hours_fishing"],
                "wave_m": float((c.get("safety") or {}).get("max_wave_m") or 0.0),
            })
    if not vessel or not cands:
        return None
    return {"vessel": {k: vessel[k] for k in ("cruise_lph", "idle_lph", "reserve_frac")}, "candidates": cands}


def command_for(payload: dict[str, Any]) -> str:
    """One shell line: decode a python program that has the input embedded, run it."""
    program = f"INPUT = {json.dumps(json.dumps(payload, sort_keys=True))}\n{SCRIPT}"
    b64 = base64.b64encode(program.encode()).decode()
    return f"(python3 -c 'import base64;exec(base64.b64decode(\"{b64}\"))' || python -c 'import base64;exec(base64.b64decode(\"{b64}\"))')"


def run(evidence: dict[str, Any], client: Sandcovery) -> dict[str, Any]:
    """Receipts from the sandbox, plus a ``status`` of ran, skipped or unavailable (with the reason)."""
    payload = _payload(evidence)
    if payload is None:
        return {"status": "skipped", "reason": "no feasible route to check", "receipts": []}
    if not client.configured:
        return {"status": "unavailable", "reason": "no Sandcovery API key configured", "receipts": []}
    try:
        res = client.run(command_for(payload))
    except SandboxError as exc:
        return {"status": "unavailable", "reason": str(exc), "receipts": []}
    if res.exit_code != 0:
        return {"status": "unavailable", "reason": f"script exited {res.exit_code}: {res.stderr.strip()[:160]}", "sandbox_id": res.sandbox_id, "receipts": []}
    try:
        theirs = json.loads(res.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"status": "unavailable", "reason": "sandbox output was not JSON", "sandbox_id": res.sandbox_id, "receipts": []}

    stdout_sha = hashlib.sha256(res.stdout.encode()).hexdigest()[:16]
    receipts: list[Receipt] = []
    for c in evidence["candidates"]:
        if c["id"] not in theirs:
            continue
        t = theirs[c["id"]]
        meta = {"sandbox_id": res.sandbox_id, "provider": res.provider, "stdout_sha": stdout_sha}
        mine_d = float(c["fuel"]["distance_one_way_nm"])
        diff, st = compare(mine_d, t["distance_nm"], *DISTANCE_TOL)
        receipts.append(Receipt(
            f"sandbox-distance:{c['id']}", "route length one way (sandbox)", "nm", Reading("spherical haversine (engine)", "1", mine_d),
            Reading(ENGINE, "1", t["distance_nm"]), f"{DISTANCE_TOL[1] * 100:.1f} % or {DISTANCE_TOL[0]} nm", diff, st,
            inputs_hash({"route": c["route"]["waypoints"]}), extra=meta,
        ))
        mine_f = float(c["fuel"]["fuel_required_l"])
        diff, st = compare(mine_f, t["fuel_l"], *FUEL_TOL)
        receipts.append(Receipt(
            f"sandbox-fuel:{c['id']}", "fuel required (sandbox)", "l", Reading("engine/fuel.py", "1", mine_f),
            Reading(ENGINE, "1", t["fuel_l"]), f"{FUEL_TOL[1] * 100:.0f} % or {FUEL_TOL[0]} l", diff, st,
            inputs_hash({"fuel": c["fuel"]}), extra=meta,
        ))
    return {
        "status": "ran", "sandbox_id": res.sandbox_id, "provider": res.provider, "stdout_sha": stdout_sha,
        "receipts": [r.as_dict() for r in receipts],
        "agree": sum(1 for r in receipts if r.status == AGREE), "total": len(receipts),
    }


def merge(verification: dict[str, Any], sandbox: dict[str, Any]) -> dict[str, Any]:
    """Add the sandbox receipts to the cross-check result and recompute its counts and status."""
    if not sandbox.get("receipts"):
        verification["sandbox"] = {k: sandbox[k] for k in sandbox if k != "receipts"}
        return verification
    receipts = [*verification["receipts"], *sandbox["receipts"]]
    counts = {s: sum(1 for r in receipts if r["status"] == s) for s in ("agree", "disagree", "unavailable")}
    verification.update(
        receipts=receipts, counts=counts,
        status="disagreement" if counts["disagree"] else "partial" if counts["unavailable"] else "confirmed",
        sandbox={k: sandbox[k] for k in sandbox if k != "receipts"},
    )
    verification["engines"]["secondary"] = [*verification["engines"]["secondary"], ENGINE]
    return verification
