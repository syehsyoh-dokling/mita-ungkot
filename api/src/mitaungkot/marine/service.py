"""Official marine-source ingest with provenance, and the active-warning lookup.

Design rules carried over from the original Mita Ungkot prototype and tightened:

* Payloads are stored verbatim with URL, SHA-256 and fetch time. Nothing is synthesised.
* A failed or blocked fetch is reported as such. There is no demo fallback.
* A warning only influences advice through explicit validity (``valid_from`` .. ``valid_until``),
  never through "fetched recently", because fetch time is not forecast validity.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urljoin

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import MarineSnapshot

BMKG_PATHS = {
    "regions": "multi-api/wipro_id-en.json",
    "ports": "multi-api/port_id-en.json",
    "warnings": "multi-api/wave-warning.json",
}
MAX_BYTES = 6 * 1024 * 1024


class SourceError(RuntimeError):
    """An upstream source could not be read (blocked, not JSON, too large, offline)."""


def fetch_bmkg(product: str, client: httpx.Client | None = None) -> tuple[Any, str]:
    """GET one allow-listed BMKG product. Raises :class:`SourceError` with the real reason."""
    if product not in BMKG_PATHS:
        raise SourceError(f"unknown BMKG product {product!r}; choose one of {sorted(BMKG_PATHS)}")
    origin = get_settings().bmkg_origin
    url = urljoin(origin, BMKG_PATHS[product])
    own = client is None
    client = client or httpx.Client(timeout=httpx.Timeout(25.0, connect=7.0), follow_redirects=False)
    try:
        response = client.get(url, headers={"Accept": "application/json", "User-Agent": "MitaUngkot/1.0"})
    except httpx.HTTPError as exc:
        raise SourceError(f"could not reach BMKG: {exc}") from exc
    finally:
        if own:
            client.close()
    if response.status_code != 200:
        hint = " (Cloudflare bot challenge: BMKG blocks automated clients)" if "just a moment" in response.text[:400].lower() else ""
        raise SourceError(f"BMKG answered HTTP {response.status_code}{hint}")
    if len(response.content) > MAX_BYTES:
        raise SourceError("BMKG response is larger than 6 MB")
    try:
        data = json.loads(response.content.decode("utf-8-sig"))
    except ValueError as exc:
        raise SourceError("BMKG response is not JSON") from exc
    if not data:
        raise SourceError("BMKG response is empty")
    return data, url


def store_snapshot(
    session: Session, source: str, product: str, region_code: str, payload: Any, source_url: str
) -> MarineSnapshot:
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()
    row = MarineSnapshot(
        source=source,
        product=product,
        region_code=region_code,
        source_url=source_url,
        sha256=hashlib.sha256(raw).hexdigest(),
        size_bytes=len(raw),
        payload=payload,
    )
    session.add(row)
    session.flush()
    return row


def snapshot_meta(row: MarineSnapshot, with_payload: bool = False) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": row.id,
        "source": row.source,
        "product": row.product,
        "region_code": row.region_code,
        "source_url": row.source_url,
        "sha256": row.sha256,
        "size_bytes": row.size_bytes,
        "fetched_at": row.fetched_at.astimezone(UTC).isoformat(timespec="seconds"),
    }
    if with_payload:
        out["payload"] = row.payload
    return out


def list_snapshots(session: Session, source: str | None = None, limit: int = 30) -> list[MarineSnapshot]:
    query = select(MarineSnapshot).order_by(MarineSnapshot.id.desc()).limit(max(1, min(limit, 100)))
    if source:
        query = query.where(MarineSnapshot.source == source)
    return list(session.scalars(query))


def _instant(value: Any) -> datetime:
    when = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    return when if when.tzinfo else when.replace(tzinfo=UTC)


def warning_covers(warning: dict[str, Any], start: datetime, end: datetime) -> bool:
    """Whether a warning's validity window overlaps ``start``..``end``. An unreadable window counts as not covering."""
    try:
        return _instant(warning["valid_from"]) <= end and _instant(warning["valid_until"]) >= start
    except (KeyError, ValueError, TypeError):
        return False


def active_warnings(session: Session, region_id: str, now: datetime | None = None, until: datetime | None = None) -> list[dict[str, Any]]:
    """Imported warnings for ``region_id`` in force at ``now``, or at any time up to ``until`` when given.

    A stored row with an unreadable validity window is skipped: one bad row must not take advice down."""
    now = now or datetime.now(UTC)
    rows = session.scalars(
        select(MarineSnapshot).where(MarineSnapshot.product == "warning", MarineSnapshot.region_code == region_id)
    )
    active = []
    for row in rows:
        body = row.payload
        if isinstance(body, dict) and warning_covers(body, now, until or now):
            active.append({**body, "snapshot_id": row.id, "source_url": row.source_url})
    return active


TRIP_WINDOW_H = 18  # a day trip: a warning that starts while the boat is still out counts


def trip_warnings(session: Session, region_id: str, now: datetime, depart: datetime | None) -> list[dict[str, Any]]:
    """Warnings in force between leaving and coming back (now, when no departure time is given)."""
    from datetime import timedelta

    start = depart or now
    if start.tzinfo is None:
        start = start.replace(tzinfo=UTC)
    return active_warnings(session, region_id, start, start + timedelta(hours=TRIP_WINDOW_H))
