"""The archive of every trip question: what was asked, what was answered, on which data, verified how.

Used for three things: a person's own history, the platform's analysis (what do fishers ask, how often is the answer
"no go", which data is stale when) and audit (the full outcome can be re-opened and its hash re-checked).
Positions are rounded to three decimals (about 100 m) before they are stored.
"""

from __future__ import annotations

import hashlib
import json
import zlib
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from .db import AdviceArchive, User


def _round_origin(request: dict[str, Any]) -> dict[str, Any]:
    out = dict(request)
    origin = out.get("origin")
    if isinstance(origin, dict):
        out["origin"] = {k: round(float(v), 3) if k in ("lat", "lon") else v for k, v in origin.items()}
    return out


def canonical_sha(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()


def record(
    session: Session,
    *,
    source: str,
    request: dict[str, Any],
    outcome: dict[str, Any],
    user: User | None = None,
    api_key_id: str | None = None,
    now: datetime | None = None,
) -> str:
    """Store one outcome and return its archive id. Never raises into the advice path."""
    try:
        ev = outcome.get("evidence") or {}
        ans = outcome.get("answer") or {}
        ver = ev.get("verification") or {}
        row = AdviceArchive(
            source=source,
            user_id=user.id if user else None,
            country=user.country if user else None,
            api_key_id=api_key_id,
            pack=str(outcome.get("pack") or ""),
            request=_round_origin(request),
            status=str(outcome.get("status")),
            decision=ans.get("decision"),
            zone_id=ans.get("zone_id"),
            model=str(outcome.get("model") or ""),
            confidence=ev.get("confidence"),
            verification={"status": ver.get("status"), "counts": ver.get("counts"), "sandbox": (ver.get("sandbox") or {}).get("status")},
            data_state={k: {"status": v.get("status"), "age_days": v.get("age_days")} for k, v in (ev.get("data") or {}).items()},
            evidence_sha256=canonical_sha(ev),
            outcome_gz=zlib.compress(json.dumps(outcome, default=str, separators=(",", ":")).encode(), 6),
        )
        if now is not None:
            row.created_at = now
        session.add(row)
        session.flush()
        return row.id
    except Exception:  # noqa: BLE001 - the archive must never break an answer
        session.rollback()
        return ""


def full_outcome(row: AdviceArchive) -> dict[str, Any]:
    return json.loads(zlib.decompress(row.outcome_gz))


def summary(row: AdviceArchive) -> dict[str, Any]:
    return {
        "id": row.id, "created_at": row.created_at.isoformat(), "source": row.source, "country": row.country, "pack": row.pack,
        "request": row.request, "status": row.status, "decision": row.decision, "zone_id": row.zone_id, "model": row.model,
        "confidence": row.confidence, "verification": row.verification, "data_state": row.data_state, "evidence_sha256": row.evidence_sha256,
    }
