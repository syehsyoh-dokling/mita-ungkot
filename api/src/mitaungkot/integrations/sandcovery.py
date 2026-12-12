"""Sandcovery: short-lived, isolated sandboxes over one REST API.

Mita Ungkot runs its third, independent cross-check there (see ``engines/sandbox_check.py``): a self-contained script
re-derives the route length and the fuel figure on a machine that shares no code, library or process with the engine.
The sandbox lives for seconds and is destroyed in a ``finally`` block; Sandcovery also destroys it at its TTL if we crash.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

import httpx

TIMEOUT = 30.0
DEFAULT_SLUG = "sandcovery/2x4:cheapest"
TTL_SECONDS = 120


class SandboxError(RuntimeError):
    """Creating or driving the sandbox failed (no key, no credit, no capacity, network)."""


@dataclass
class ExecResult:
    sandbox_id: str
    exit_code: int
    stdout: str
    stderr: str
    provider: str | None = None


class Sandcovery:
    def __init__(self, api_key: str = "", base_url: str = "https://www.sandcovery.com/api/v1", client: httpx.Client | None = None) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self._client = client

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def _call(self, client: httpx.Client, method: str, path: str, **kw: Any) -> dict[str, Any]:
        headers = {"authorization": f"Bearer {self.api_key}", "content-type": "application/json", **kw.pop("headers", {})}
        try:
            res = client.request(method, f"{self.base_url}{path}", headers=headers, **kw)
        except httpx.HTTPError as exc:
            raise SandboxError(f"{type(exc).__name__}: {exc}") from exc
        if res.status_code >= 400:
            try:
                err = res.json().get("error", {})
                msg = err.get("message") or err.get("reason") or res.text[:200]
            except ValueError:
                msg = res.text[:200]
            raise SandboxError(f"HTTP {res.status_code}: {msg}")
        try:
            body = res.json() if res.content else {}
        except ValueError:
            body = {}
        return body if isinstance(body, dict) else {}

    def run(self, command: str, *, slug: str = DEFAULT_SLUG, ttl_seconds: int = TTL_SECONDS, timeout_seconds: int = 20) -> ExecResult:
        """Create a sandbox, run one command, destroy the sandbox. Raises SandboxError on any failure."""
        if not self.configured:
            raise SandboxError("no Sandcovery API key configured")
        client = self._client or httpx.Client(timeout=TIMEOUT)
        sandbox_id: str | None = None
        try:
            created = self._call(client, "POST", "/sandboxes", json={"slug": slug, "ttl_seconds": ttl_seconds}, headers={"idempotency-key": str(uuid.uuid4())})
            sandbox_id = str(created.get("id") or created.get("sandbox_id") or "")
            if not sandbox_id:
                raise SandboxError("create answered without a sandbox id")
            out = self._call(client, "POST", f"/sandboxes/{sandbox_id}/exec", json={"command": command, "timeout_seconds": timeout_seconds})
            return ExecResult(sandbox_id, int(out.get("exit_code", -1)), str(out.get("stdout", "")), str(out.get("stderr", "")), created.get("provider"))
        finally:
            if sandbox_id:
                try:
                    self._call(client, "DELETE", f"/sandboxes/{sandbox_id}")
                except SandboxError:
                    pass  # the TTL destroys it anyway
            if self._client is None:
                client.close()
