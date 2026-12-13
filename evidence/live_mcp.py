"""Use the live MCP server the way an agent would: list tools, then plan a trip and look up landing sites.

Run from api/:  .venv/Scripts/python ../evidence/live_mcp.py ../evidence/<date>
Writes live-mcp.json with every call and a short excerpt of each result.
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from mcp import ClientSession
import httpx2
from mcp.client.streamable_http import streamable_http_client

URL = "https://mitaungkot.muwahid.org/mcp"
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")

CALLS = [
    ("list_regions", {}),
    ("data_freshness", {"pack": "id-aceh"}),
    ("landing_sites", {"pack": "id-aceh", "lat": 5.58, "lon": 95.32, "limit": 3}),
    ("plan_trip", {"lat": 5.6036, "lon": 95.3139, "vessel": "perahu_5gt"}),
]


def text_of(result) -> str:
    return "".join(getattr(c, "text", "") for c in result.content)


async def main() -> None:
    log: dict = {"server": URL, "run_at": datetime.now(UTC).isoformat(), "calls": []}
    client = httpx2.AsyncClient(headers={"User-Agent": "mita-ungkot-evidence/1.0"}, timeout=120)
    async with client, streamable_http_client(URL, http_client=client) as streams:
        r, w = streams[0], streams[1]
        async with ClientSession(r, w) as s:
            init = await s.initialize()
            log["server_info"] = {"name": init.server_info.name, "version": init.server_info.version}
            tools = await s.list_tools()
            log["tools"] = [t.name for t in tools.tools]
            schemas = {t.name: t.input_schema for t in tools.tools}
            for name, args in CALLS:
                allowed = set((schemas.get(name) or {}).get("properties", {}))
                args = {k: v for k, v in args.items() if k in allowed} if allowed else args
                t0 = time.perf_counter()
                res = await s.call_tool(name, args)
                body = text_of(res)
                log["calls"].append({
                    "tool": name, "arguments": args, "is_error": bool(res.is_error),
                    "ms": round((time.perf_counter() - t0) * 1000), "result_excerpt": body[:1200],
                })
                print(f"{name}: {'error' if res.is_error else 'ok'} ({len(body)} chars)")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "live-mcp.json").write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8")
    print("tools:", ", ".join(log["tools"]))


asyncio.run(main())
