"""Live check of the Wellknown integration through the real pipeline (read-only calls, key from .env, never printed)."""

from __future__ import annotations

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "api" / "src"))

from mitaungkot.config import Settings  # noqa: E402
from mitaungkot.engine.pack import Pack  # noqa: E402
from mitaungkot.harness import template_model  # noqa: E402
from mitaungkot.integrations.wellknown import Wellknown  # noqa: E402
from mitaungkot.orchestrator import orchestrate  # noqa: E402

settings = Settings(_env_file=ROOT / ".env")
wk = Wellknown(settings.wellknown_api_key, settings.wellknown_base_url)
pack = Pack(settings.packs_dir / "id-aceh")
body = orchestrate(
    {"origin": {"lat": 5.58, "lon": 95.28}, "vessel": "perahu_5gt", "fishing_hours": 4},
    pack, template_model, now=datetime.now(UTC), lang="en", wellknown=wk,
)
out = {
    "date": datetime.now(UTC).date().isoformat(),
    "key_configured": wk.configured,
    "status": body["status"],
    "trace": [{k: s[k] for k in ("step", "phase", "status", "detail")} for s in body["trace"]],
    "registry": {n: (r.get("recommendation") or {}).get("agent") for n, r in body["registry"]["needs"].items()},
    "registry_status": body["registry"]["status"],
}
print(json.dumps(out, indent=1))
(ROOT / "evidence" / "2026-12-12" / "live-wellknown.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
