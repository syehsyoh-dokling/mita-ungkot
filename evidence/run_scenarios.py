"""Run fixed inference scenarios through the orchestrator and save the full outputs.

    uv run --project api python evidence/run_scenarios.py evidence/2026-12-12

No model is trained anywhere in this project. "Inference" here means: the deterministic engine, the
independent cross-check, and the verified template wording (no language model is configured). Every
scenario is a fixed input; the saved JSON holds the request, the answer or refusal, the engine evidence,
the cross-check receipts and the orchestrator trace.

The ground-truth catch data is not used here and is not available to this script.
"""

from __future__ import annotations

import json
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from mitaungkot.config import REPO_ROOT
from mitaungkot.connectors.builder import build_pack
from mitaungkot.connectors.regions import REGIONS
from mitaungkot.engine.pack import Pack
from mitaungkot.harness import template_model
from mitaungkot.orchestrator import orchestrate

OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
NOW = datetime.now(UTC)
ACEH = Pack(REPO_ROOT / "data" / "packs" / "id-aceh")
LAMPULO = {"lat": 5.578, "lon": 95.323}
MEULABOH = {"lat": 4.135, "lon": 96.125}

SCENARIOS = [
    ("S1 Lampulo, 5 GT boat, now (English)", {"origin": LAMPULO, "vessel": "perahu_5gt", "fishing_hours": 4}, "en", NOW, None),
    ("S2 Lampulo, 5 GT boat, now (Indonesian)", {"origin": LAMPULO, "vessel": "perahu_5gt", "fishing_hours": 4}, "id", NOW, None),
    ("S3 Meulaboh, 20 GT boat, purse seine", {"origin": MEULABOH, "vessel": "kapal_20gt", "fishing_hours": 6}, "en", NOW, None),
    ("S4 Skipjack only, hand line", {"origin": LAMPULO, "vessel": "perahu_5gt", "species": ["cakalang"], "fishing_hours": 3}, "en", NOW, None),
    ("S5 Origin outside the region (must be no-go)", {"origin": {"lat": 20.0, "lon": 110.0}, "vessel": "perahu_5gt"}, "en", NOW, None),
    ("S6 Unknown vessel (must be no-go)", {"origin": LAMPULO, "vessel": "no_such_boat"}, "en", NOW, None),
    ("S7 Data too old: 8 days from now (must be no-go on stale SST)", {"origin": LAMPULO, "vessel": "perahu_5gt"}, "en", datetime(2026, 12, 20, tzinfo=UTC), None),
    (
        "S8 Official warning active (test input, must be no-go)",
        {"origin": LAMPULO, "vessel": "perahu_5gt"},
        "en",
        NOW,
        [{"issuer": "test input", "severity": "high", "valid_from": "2026-12-01T00:00:00Z", "valid_until": "2027-01-01T00:00:00Z"}],
    ),
]


def run(pack: Pack, request: dict, lang: str, now: datetime, warnings: list | None) -> dict:
    body = orchestrate(request, pack, template_model, now=now, lang=lang, warnings=warnings)  # type: ignore[arg-type]
    verification = body["evidence"].get("verification", {})
    return {
        "request": request,
        "as_of": now.isoformat(timespec="seconds"),
        "status": body["status"],
        "answer": body["answer"],
        "refusal": body["refusal"],
        "cross_check": {"status": verification.get("status"), "counts": verification.get("counts")},
        "trace": body["trace"],
        "evidence": body["evidence"],
    }


results = {}
for name, request, lang, now, warnings in SCENARIOS:
    results[name] = run(ACEH, request, lang, now, warnings)
    print(f"{name}: {results[name]['status']}, cross-check {results[name]['cross_check']['status']}")

# a second region built from live sources by the connector in a temporary folder
name = "S9 Phuket, region built live by the connector (profiles unvalidated)"
with tempfile.TemporaryDirectory() as tmp:
    packs = Path(tmp)
    region = REGIONS["th-andaman"]
    try:
        built = build_pack(region, packs, REPO_ROOT / "data" / "packs" / "id-aceh")
    except Exception as exc:  # a live source can refuse (rate limit); record it instead of hiding the other results
        results[name] = {"status": f"not run: {exc}", "answer": None, "cross_check": {"status": "-"}}
        print(f"{name}: not run ({exc})")
    else:
        andaman = Pack(packs / region.id)
        port = region.ports[0]
        results[name] = run(andaman, {"origin": {"lat": port.lat, "lon": port.lon}, "vessel": "perahu_5gt"}, "en", NOW, None)
        results[name]["connector_layers"] = {k: v["status"] for k, v in built["layers"].items()}
        print(f"{name}: {results[name]['status']}, cross-check {results[name]['cross_check']['status']}")

(OUT / "scenarios.json").write_text(json.dumps(results, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
lines = ["| Scenario | Harness | Decision | Cross-check | Zone | No-go reasons |", "|---|---|---|---|---|---|"]
for name, r in results.items():
    ans = r["answer"] or {}
    reasons = ", ".join(ans.get("reasons") or []) or "-"
    lines.append(
        f"| {name} | {r['status']} | {ans.get('decision') or '-'} | {r['cross_check']['status']} | {ans.get('zone_id') or '-'} | {reasons} |"
    )
(OUT / "scenarios.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("saved", OUT)
