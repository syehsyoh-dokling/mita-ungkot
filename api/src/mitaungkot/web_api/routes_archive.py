"""History and context for a signed-in person; the archive and API keys for administrators.

* ``/history``: my own archived answers, one of them in full, and notes I attach to them.
* ``/admin/archive``: platform analysis (root sees everything, a superadmin only their country), plus a JSONL export.
* ``/admin/api-keys``: keys for outside developers and apps (root only; the full key is shown once).
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, HTTPException, Query, Response, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from .. import archive
from ..db import AdviceArchive, ApiKey, ContextNote, Mission, log
from .deps import AdminDep, RootDep, SessionDep, UserDep
from .metering import new_key

history = APIRouter(prefix="/history", tags=["history"])
admin = APIRouter(prefix="/admin", tags=["admin"])


# ---------------------------------------------------------------- a person's own history
class NoteIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    tags: list[str] = Field(default_factory=list, max_length=10)
    mission_id: str | None = None


def _note(n: ContextNote) -> dict[str, Any]:
    return {"id": n.id, "advice_id": n.advice_id, "mission_id": n.mission_id, "text": n.text, "tags": n.tags, "created_at": n.created_at.isoformat()}


def _mine(session: SessionDep, user: UserDep, advice_id: str) -> AdviceArchive:
    row = session.get(AdviceArchive, advice_id)
    if row is None or row.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such history entry")
    return row


@history.get("")
def my_history(session: SessionDep, user: UserDep, limit: Annotated[int, Query(ge=1, le=200)] = 50, offset: Annotated[int, Query(ge=0)] = 0) -> dict[str, Any]:
    q = select(AdviceArchive).where(AdviceArchive.user_id == user.id)
    total = session.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = session.scalars(q.order_by(AdviceArchive.created_at.desc()).limit(limit).offset(offset)).all()
    notes = session.scalars(select(ContextNote).where(ContextNote.owner_id == user.id, ContextNote.advice_id.in_([r.id for r in rows]))).all()
    by_advice: dict[str, list[dict[str, Any]]] = {}
    for n in notes:
        by_advice.setdefault(n.advice_id or "", []).append(_note(n))
    return {"total": total, "items": [archive.summary(r) | {"notes": by_advice.get(r.id, [])} for r in rows]}


@history.get("/{advice_id}")
def my_history_entry(advice_id: str, session: SessionDep, user: UserDep) -> dict[str, Any]:
    row = _mine(session, user, advice_id)
    notes = session.scalars(select(ContextNote).where(ContextNote.advice_id == advice_id)).all()
    return archive.summary(row) | {"outcome": archive.full_outcome(row), "notes": [_note(n) for n in notes]}


@history.post("/{advice_id}/context", status_code=status.HTTP_201_CREATED)
def add_context(advice_id: str, body: NoteIn, session: SessionDep, user: UserDep) -> dict[str, Any]:
    _mine(session, user, advice_id)
    note = ContextNote(owner_id=user.id, advice_id=advice_id, mission_id=body.mission_id, text=body.text.strip(), tags=[t.strip().lower()[:24] for t in body.tags if t.strip()])
    session.add(note)
    session.flush()
    return _note(note)


@history.delete("/context/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_context(note_id: str, session: SessionDep, user: UserDep) -> Response:
    note = session.get(ContextNote, note_id)
    if note is None or note.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such note")
    session.delete(note)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@history.post("/mission/{mission_id}/context", status_code=status.HTTP_201_CREATED)
def add_mission_context(mission_id: str, body: NoteIn, session: SessionDep, user: UserDep) -> dict[str, Any]:
    mission = session.get(Mission, mission_id)
    if mission is None or mission.owner_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such mission")
    note = ContextNote(owner_id=user.id, mission_id=mission_id, text=body.text.strip(), tags=[t.strip().lower()[:24] for t in body.tags if t.strip()])
    session.add(note)
    session.flush()
    return _note(note)


# ---------------------------------------------------------------- the archive, for analysis
def _scope(q: Any, admin_user: Any) -> Any:
    return q if admin_user.role == "root" else q.where(AdviceArchive.country == admin_user.country)


@admin.get("/archive/stats")
def archive_stats(session: SessionDep, who: AdminDep, days: Annotated[int, Query(ge=1, le=365)] = 30) -> dict[str, Any]:
    since = datetime.now(UTC) - timedelta(days=days)
    rows = session.scalars(_scope(select(AdviceArchive).where(AdviceArchive.created_at >= since), who)).all()
    by_day: Counter[str] = Counter(r.created_at.date().isoformat() for r in rows)
    stale: Counter[str] = Counter(k for r in rows for k, v in r.data_state.items() if v.get("status") not in ("fresh", "ok"))
    return {
        "days": days, "total": len(rows),
        "by_source": dict(Counter(r.source for r in rows)),
        "by_status": dict(Counter(r.status for r in rows)),
        "by_decision": dict(Counter(r.decision or "refused" for r in rows)),
        "by_zone": dict(Counter(r.zone_id for r in rows if r.zone_id).most_common(10)),
        "verification": dict(Counter((r.verification or {}).get("status") or "none" for r in rows)),
        "stale_layer_mentions": dict(stale),
        "per_day": dict(sorted(by_day.items())),
        "notes": session.scalar(select(func.count()).select_from(ContextNote)) if who.role == "root" else None,
    }


@admin.get("/archive")
def archive_list(session: SessionDep, who: AdminDep, limit: Annotated[int, Query(ge=1, le=500)] = 50, offset: Annotated[int, Query(ge=0)] = 0) -> dict[str, Any]:
    q = _scope(select(AdviceArchive), who)
    total = session.scalar(select(func.count()).select_from(q.subquery())) or 0
    rows = session.scalars(q.order_by(AdviceArchive.created_at.desc()).limit(limit).offset(offset)).all()
    return {"total": total, "items": [archive.summary(r) for r in rows]}


@admin.get("/archive/export.jsonl")
def archive_export(session: SessionDep, who: AdminDep, full: bool = False) -> StreamingResponse:
    """One JSON object per line. ``full=true`` adds the complete outcome (evidence, receipts, trace)."""
    q = _scope(select(AdviceArchive).order_by(AdviceArchive.created_at), who)
    log(session, "archive_export", f"full={full}", who.id)

    def lines() -> Iterator[str]:
        for r in session.scalars(q):
            item = archive.summary(r)
            if full:
                item["outcome"] = archive.full_outcome(r)
            yield json.dumps(item, ensure_ascii=False, default=str) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson", headers={"Content-Disposition": "attachment; filename=mitaungkot-archive.jsonl"})


# ---------------------------------------------------------------- API keys for outside developers and apps
class KeyIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    rate_per_min: int = Field(default=120, ge=1, le=6000)


def _key(k: ApiKey) -> dict[str, Any]:
    return {
        "id": k.id, "name": k.name, "prefix": k.prefix, "rate_per_min": k.rate_per_min, "calls": k.calls,
        "created_at": k.created_at.isoformat(), "last_used_at": k.last_used_at.isoformat() if k.last_used_at else None,
        "revoked": k.revoked_at is not None,
    }


@admin.get("/api-keys")
def list_keys(session: SessionDep, _: RootDep) -> list[dict[str, Any]]:
    return [_key(k) for k in session.scalars(select(ApiKey).order_by(ApiKey.created_at.desc()))]


@admin.post("/api-keys", status_code=status.HTTP_201_CREATED)
def create_key(body: KeyIn, session: SessionDep, root: RootDep) -> dict[str, Any]:
    raw, prefix, digest = new_key()
    row = ApiKey(name=body.name.strip(), prefix=prefix, key_hash=digest, rate_per_min=body.rate_per_min, created_by=root.id)
    session.add(row)
    session.flush()
    log(session, "api_key_create", row.name, root.id)
    return _key(row) | {"key": raw, "note": "Copy it now: the full key is not stored and cannot be shown again."}


@admin.delete("/api-keys/{key_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_key(key_id: str, session: SessionDep, root: RootDep) -> Response:
    row = session.get(ApiKey, key_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no such key")
    row.revoked_at = datetime.now(UTC)
    log(session, "api_key_revoke", row.name, root.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
