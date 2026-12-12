"""Who is calling, and how often. Anonymous callers are limited by address, keyed callers by their key.

Keys are issued by the root account (``/admin/api-keys``) and sent as ``X-API-Key``. Only a SHA-256 hash is stored.
The window is in memory (one process); that is enough for one box and errs on the side of letting people through
after a restart.
"""

from __future__ import annotations

import hashlib
import secrets
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, Response, status

from ..db import ApiKey, _now
from .deps import SessionDep, current_user_optional

ANON_PER_MIN = 30
USER_PER_MIN = 90
WINDOW = 60.0
_hits: dict[str, deque[float]] = defaultdict(deque)


def hash_key(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def new_key() -> tuple[str, str, str]:
    """(full key shown once, prefix, hash)."""
    raw = "mk_" + secrets.token_urlsafe(30)
    return raw, raw[:10], hash_key(raw)


@dataclass
class Caller:
    kind: str  # api_key, user, anonymous
    id: str
    key_id: str | None = None
    name: str = ""


def _client_ip(request: Request) -> str:
    fwd = request.headers.get("x-forwarded-for", "")
    return (fwd.split(",")[0].strip() or (request.client.host if request.client else "unknown"))


def _check(bucket: str, limit: int, response: Response) -> None:
    now = time.monotonic()
    q = _hits[bucket]
    while q and q[0] <= now - WINDOW:
        q.popleft()
    remaining = max(0, limit - len(q) - 1)
    response.headers["X-RateLimit-Limit"] = str(limit)
    response.headers["X-RateLimit-Remaining"] = str(remaining)
    if len(q) >= limit:
        retry = max(1, int(WINDOW - (now - q[0])))
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, f"rate limit of {limit} requests per minute reached", headers={"Retry-After": str(retry), "X-RateLimit-Limit": str(limit), "X-RateLimit-Remaining": "0"})
    q.append(now)


def caller(
    request: Request,
    response: Response,
    session: SessionDep,
    user: Annotated[object, Depends(current_user_optional)],
    x_api_key: Annotated[str | None, Header()] = None,
) -> Caller:
    if x_api_key:
        row = session.query(ApiKey).filter(ApiKey.key_hash == hash_key(x_api_key)).one_or_none()
        if row is None or row.revoked_at is not None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "unknown or revoked API key")
        _check(f"key:{row.id}", row.rate_per_min, response)
        row.calls += 1
        row.last_used_at = _now()
        return Caller("api_key", row.id, key_id=row.id, name=row.name)
    if user is not None:
        _check(f"user:{user.id}", USER_PER_MIN, response)  # type: ignore[attr-defined]
        return Caller("user", user.id)  # type: ignore[attr-defined]
    _check(f"ip:{_client_ip(request)}", ANON_PER_MIN, response)
    return Caller("anonymous", _client_ip(request))


CallerDep = Annotated[Caller, Depends(caller)]
