"""Contrato público de metadatos de las herramientas comunes."""
import asyncio
import json

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


def test_common_tool_metadata(live_server):
    async def list_tools():
        async with streamablehttp_client(live_server) as (read, write, _):
            async with ClientSession(read, write) as session:
                await session.initialize()
                return {tool.name: tool for tool in (await session.list_tools()).tools}

    tools = asyncio.run(list_tools())
    account_access = {
        "authentication": "jwt",
        "profile_required": True,
        "role": None,
        "plans": ["free", "premium"],
    }
    account_codes = ["authentication_required", "profile_unavailable"]
    ping_access = {
        "authentication": "none",
        "profile_required": False,
        "role": None,
        "plans": None,
    }
    expected = {
        "ping": (ping_access, []),
        "get_user_profile": (account_access, account_codes),
        "get_subscription_status": (account_access, account_codes),
    }
    for name, (access, codes) in expected.items():
        tool = tools[name]
        meta = tool.model_dump(by_alias=True)["_meta"]
        assert json.loads(json.dumps(meta)) == meta
        duobot = meta["duobot"]
        assert duobot["version"] == 1
        assert duobot["access"] == access
        assert [error["code"] for error in duobot["errors"]] == codes
        assert tool.inputSchema["type"] == "object"
        assert tool.inputSchema["properties"] == {}
        assert tool.inputSchema.get("required", []) == []
