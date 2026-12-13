"""Machine-readable discovery, so an agent or registry can find what this server offers without reading the docs.

* ``/.well-known/mcp.json``       the MCP server card (the same description sent to the Wellknown registry)
* ``/.well-known/agent-card.json`` an A2A-style agent card with the skills and the MCP endpoint
* ``/.well-known/api-catalog``    RFC 9727 API catalog (a linkset pointing at the OpenAPI description and docs)
* ``/llms.txt``                   a short plain-text guide for language models

Anything else under ``/.well-known/`` is a 404, never the web page.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse

from .. import __version__
from ..config import get_settings
from ..integrations import wellknown

router = APIRouter(include_in_schema=False)
REPOSITORY = "https://github.com/syehsyoh-dokling/mita-ungkot"


def _base() -> str:
    return get_settings().public_base_url.rstrip("/")


def mcp_card() -> dict[str, Any]:
    card = wellknown.manifest(_base(), REPOSITORY)
    card["version"] = __version__
    card["tools"] = [s["name"] for s in card["skills"]]
    return card


@router.get("/.well-known/mcp.json")
@router.get("/.well-known/mcp")
async def mcp_json() -> JSONResponse:
    return JSONResponse(mcp_card())


@router.get("/.well-known/agent-card.json")
@router.get("/.well-known/agent.json")
async def agent_card() -> JSONResponse:
    card = mcp_card()
    base = _base()
    return JSONResponse({
        "name": card["name"],
        "description": card["description"],
        "url": f"{base}/mcp",
        "version": __version__,
        "documentationUrl": f"{base}/docs",
        "provider": {"organization": "Mita Ungkot", "url": REPOSITORY},
        "capabilities": {"streaming": False, "pushNotifications": False},
        "defaultInputModes": ["application/json"],
        "defaultOutputModes": ["application/json"],
        "preferredTransport": "mcp-streamable-http",
        "additionalInterfaces": [
            {"url": f"{base}/mcp", "transport": "mcp-streamable-http"},
            {"url": f"{base}/openapi.json", "transport": "http+openapi"},
        ],
        "skills": [{"id": s["name"], "name": s["name"], "description": s["description"], "tags": s["tags"]} for s in card["skills"]],
    })


@router.get("/.well-known/api-catalog")
async def api_catalog() -> JSONResponse:
    base = _base()
    return JSONResponse(
        {"linkset": [{
            "anchor": f"{base}/api/v1",
            "service-desc": [{"href": f"{base}/openapi.json", "type": "application/vnd.oai.openapi+json"}],
            "service-doc": [{"href": f"{base}/docs", "type": "text/html"}, {"href": f"{REPOSITORY}#readme", "type": "text/html"}],
            "service-meta": [{"href": f"{base}/.well-known/mcp.json", "type": "application/json"}],
            "status": [{"href": f"{base}/api/v1/health", "type": "application/json"}],
        }]},
        media_type="application/linkset+json",
    )


@router.get("/.well-known/{rest:path}")
async def other_well_known(rest: str) -> FileResponse:
    """A file shipped with the web app (e.g. the Wellknown ownership proof); anything else is a 404, never the web page."""
    folder = (get_settings().web_dist / ".well-known").resolve()
    target = (folder / rest).resolve()
    if target.is_file() and target.is_relative_to(folder):
        return FileResponse(target)
    raise HTTPException(404, "not found")


@router.get("/llms.txt")
async def llms_txt() -> PlainTextResponse:
    base = _base()
    tools = "\n".join(f"- `{s['name']}`: {s['description']}" for s in mcp_card()["skills"])
    return PlainTextResponse(f"""# Mita Ungkot

> Verified fishing-trip advice for small-boat fishers (Indonesia and South/Southeast Asia): predicted fish aggregation
> points from a scientific analysis of satellite data, risk points, route, fuel and a go/no-go decision. Every number comes
> from a deterministic engine and is re-checked; predictions are not promises of a catch.

## Use it from an agent
- MCP (streamable HTTP, no key): {base}/mcp
- MCP server card: {base}/.well-known/mcp.json
- REST API, OpenAPI: {base}/openapi.json (docs: {base}/docs)

## MCP tools
{tools}

## Source
- Code and method: {REPOSITORY}
""")
