"""Live check of the Sandcovery integration through the real pipeline (key from .env, never printed)."""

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
from mitaungkot.integrations.sandcovery import Sandcovery, SandboxError  # noqa: E402
from mitaungkot.orchestrator import orchestrate  # noqa: E402

settings = Settings(_env_file=ROOT / ".env")
sb = Sandcovery(settings.sandcovery_api_key, settings.sandcovery_base_url)
out: dict = {"date": datetime.now(UTC).date().isoformat(), "key_configured": sb.configured}

try:
    r = sb.run("echo mitaungkot-sandbox-ok; (python3 --version || python --version) 2>&1", ttl_seconds=60, timeout_seconds=15)
    out["smoke"] = {"exit": r.exit_code, "stdout": r.stdout.strip(), "provider": r.provider, "sandbox": r.sandbox_id}
except SandboxError as exc:
    out["smoke"] = {"error": str(exc)}

if "error" not in out["smoke"]:
    pack = Pack(settings.packs_dir / "id-aceh")
    body = orchestrate(
        {"origin": {"lat": 5.58, "lon": 95.28}, "vessel": "perahu_5gt", "fishing_hours": 4},
        pack, template_model, now=datetime.now(UTC), lang="en", sandbox=sb,
    )
    v = body["evidence"]["verification"]
    out.update(
        answer=body["status"],
        trace=[{k: s[k] for k in ("step", "phase", "status", "detail")} for s in body["trace"]],
        verification={"status": v["status"], "counts": v["counts"], "sandbox": v.get("sandbox")},
    )

print(json.dumps(out, indent=1))
(ROOT / "evidence" / "2026-12-12" / "live-sandcovery.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
