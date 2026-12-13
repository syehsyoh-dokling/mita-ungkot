"""Wellknown: a public registry of agents and MCP servers with observed liveness.

Mita Ungkot uses it in two directions:

* **Connect (find).** For a data need ("marine forecast", "sea surface temperature") ask the registry which tools are
  live right now. The answer is reported in the trace and the admin screen. A found tool is a *candidate* only: nothing
  it returns reaches a fisher unless it passes the same engine and harness checks as our own data.
* **Publish.** Describe our own MCP server (``manifest()``) so other agents can find and call it.

The client never raises into the advice path: a failure becomes a ``{"status": "unavailable"}`` result.
"""

from __future__ import annotations

import json
import time
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import httpx

TIMEOUT = 12.0  # the 1-vCPU box is slow right after a restart and while the model is answering
CACHE_OK_SECONDS = 600  # a registry answer is good for ten minutes, so a trip question rarely waits on it
CACHE_FAIL_SECONDS = 20
_cache: dict[tuple[str, str], tuple[float, dict[str, Any]]] = {}

# What the advisor needs from the outside world, phrased the way the registry's resolver expects.
NEEDS = {
    "marine_forecast": "marine weather forecast wave height wind for fishing",
    "sea_surface_temperature": "sea surface temperature ocean data",
    "chlorophyll": "ocean chlorophyll satellite data",
}


class Wellknown:
    def __init__(self, api_key: str = "", base_url: str = "https://wellknown.network/api/v1", client: httpx.Client | None = None) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self._client = client

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def _headers(self) -> dict[str, str]:
        h = {"content-type": "application/json", "accept": "application/json"}
        if self.api_key:
            h["authorization"] = f"Bearer {self.api_key}"
        return h

    def _request(self, method: str, path: str, **kw: Any) -> dict[str, Any]:
        client = self._client or httpx.Client(timeout=TIMEOUT)
        try:
            res = client.request(method, f"{self.base_url}{path}", headers=self._headers(), **kw)
        except httpx.HTTPError as exc:
            return {"status": "unavailable", "error": f"{type(exc).__name__}: {exc}"}
        finally:
            if self._client is None:
                client.close()
        try:
            body = res.json()
        except ValueError:
            body = {}
        if res.status_code >= 400:
            err = (body.get("error") or {}) if isinstance(body, dict) else {}
            return {"status": "unavailable", "http": res.status_code, "error": err.get("message", res.text[:200])}
        return {"status": "ok", "http": res.status_code, **(body if isinstance(body, dict) else {"data": body})}

    # ---- find
    def resolve(self, need: str, *, protocols: tuple[str, ...] = ("mcp", "http", "openapi"), limit: int = 3, require_live: bool = True) -> dict[str, Any]:
        """The registry's best live match for a need, with the basis it gives. Only fields we use are kept."""
        # /search answers in well under a second; /resolve can take ~10 s cold, too slow for a trip question.
        params: dict[str, Any] = {"q": need, "limit": limit, "sort": "relevance"}
        if require_live:
            params["status"] = "live"
        if len(protocols) == 1:
            params["protocol"] = protocols[0]
        out = self._request("GET", "/search", params=params)
        if out["status"] != "ok":
            return {"need": need, **out}
        keep = ("id", "handle", "name", "kind", "summary", "protocols", "status", "statusReason", "lastObservedOkAt", "claimVerified", "primaryEndpointUrl")
        candidates = [{k: c.get(k) for k in keep} for c in (out.get("results") or [])[:limit]]
        live = next((c for c in candidates if c["status"] == "live"), None)
        rec = None if not live else {
            "agent": live["handle"], "id": live["id"], "endpoint": live["primaryEndpointUrl"], "confidence": "observed",
            "basis": f"top search hit with a successful liveness check ({live['statusReason']})",
        }
        return {"need": need, "status": "ok", "total": out.get("total", len(candidates)), "recommendation": rec, "candidates": candidates}

    def discover(self, needs: dict[str, str] | None = None) -> dict[str, Any]:
        """One resolve per data need, in parallel and cached. ``status`` is ok only when every lookup answered."""
        todo = needs or NEEDS
        key = (self.base_url, json.dumps(todo, sort_keys=True))
        hit = _cache.get(key)
        if hit and hit[0] > time.monotonic():
            return hit[1]
        with ThreadPoolExecutor(max_workers=len(todo)) as pool:
            futures = {name: pool.submit(self.resolve, text) for name, text in todo.items()}
            found = {name: f.result() for name, f in futures.items()}
        n_ok = sum(1 for v in found.values() if v["status"] == "ok")
        result = {"status": "ok" if n_ok == len(found) else "partial" if n_ok else "unavailable", "needs": found}
        _cache[key] = (time.monotonic() + (CACHE_OK_SECONDS if n_ok == len(found) else CACHE_FAIL_SECONDS), result)
        return result

    def status_of(self, agent: str) -> dict[str, Any]:
        return self._request("GET", f"/agents/{agent}/status", params={"limit": 5})

    # ---- publish
    def submit(self, manifest: dict[str, Any]) -> dict[str, Any]:
        """Announce a server. The registry records it as unverified until the owner claims it."""
        return self._request("POST", "/submit", json={"manifest": manifest})


def manifest(public_base_url: str, repository: str = "https://github.com/syehsyoh-dokling/mita-ungkot") -> dict[str, Any]:
    """How Mita Ungkot describes its own MCP server to the registry."""
    base = public_base_url.rstrip("/")
    return {
        "name": "Mita Ungkot",
        "kind": "mcp_server",
        "summary": "Verified, offline-capable fishing-trip advisor: go/no-go, route, fuel and safety, cross-checked by independent engines.",
        "description": (
            "Answers a small-scale fisher's trip question from locally stored satellite and forecast packs. Every number comes from "
            "a deterministic engine, is re-derived by independent engines (geodesy, ephemeris, units) and checked by a harness; the language "
            "model only words the answer. Data older than its policy limit is refused, not guessed."
        ),
        "homepage": base,
        "repository": repository,
        "publisher": {"name": "Mita Ungkot", "url": repository},
        "protocols": ["mcp", "http"],
        "tags": ["fishing", "marine", "offline", "verified", "indonesia", "safety"],
        "endpoints": [{"url": f"{base}/mcp", "type": "mcp_streamable_http", "auth": "none"}],
        "skills": [
            {"name": "plan_trip", "description": "Go/no-go, route, fuel and safety for a fishing trip from a position, with verification receipts.", "tags": ["fishing", "route", "fuel"]},
            {"name": "fish_points", "description": "Predicted fish aggregation points within a radius, nearest first, with species, habitat match and seasonal catch rate (scientific prediction, not a promise).", "tags": ["fishing", "ocean", "prediction"]},
            {"name": "risk_points", "description": "Places within a radius where waves, wind or strong current are dangerous for a given boat, plus tropical cyclone warnings.", "tags": ["safety", "marine", "forecast"]},
            {"name": "landing_sites", "description": "Official fish landing sites and fishing ports near a position (KKP for Indonesia, OpenStreetMap elsewhere).", "tags": ["fishing", "ports", "indonesia"]},
            {"name": "data_freshness", "description": "Age and freshness of each stored ocean data layer.", "tags": ["data", "freshness"]},
            {"name": "route_between", "description": "Sea route between two points that avoids land and shallows for a given draft.", "tags": ["route"]},
            {"name": "distance_and_bearing", "description": "Great-circle distance and bearing between two positions.", "tags": ["geodesy"]},
            {"name": "list_regions", "description": "Installed regional data packs and the regions that can be built on demand.", "tags": ["regions"]},
            {"name": "baseline_lookup", "description": "What is normal at a point for the week of a date (SST, chlorophyll, sea level, wind, waves, rain; 20+ years of public archives), and how unusual an observed value is.", "tags": ["climatology", "ocean", "anomaly"]},
        ],
    }
