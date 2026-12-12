"""End-to-end MCP check: spawn the server as a subprocess and call it over the real stdio protocol."""

from __future__ import annotations

import asyncio
import json
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def _call() -> tuple[list[str], dict]:
    params = StdioServerParameters(command=sys.executable, args=["-m", "mitaungkot.mcp_server"])
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        tools = [t.name for t in (await session.list_tools()).tools]
        result = await session.call_tool("distance_and_bearing", {"lat1": 0, "lon1": 0, "lat2": 0, "lon2": 1})
        content = result.structured_content if getattr(result, "structured_content", None) else json.loads(result.content[0].text)
        return tools, content


def test_stdio_roundtrip():
    tools, content = asyncio.run(asyncio.wait_for(_call(), 60))
    assert "plan_trip" in tools and "distance_and_bearing" in tools
    assert content["bearing_deg"] == 90
