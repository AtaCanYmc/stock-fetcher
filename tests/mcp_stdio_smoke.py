"""Verify MCP tool discovery and invocation from an installed wheel over stdio."""

import asyncio
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import TextContent


async def check_stdio() -> None:
    server = StdioServerParameters(
        command=sys.executable, args=["-I", "-m", "stock_fetcher.mcp.server"]
    )
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            assert "search_images" in {tool.name for tool in tools.tools}

            result = await session.call_tool(
                "search_images", arguments={"provider": "wikimedia", "term": ""}
            )
            assert not result.isError, result
            assert any(
                isinstance(item, TextContent)
                and item.text == "Error: Search term cannot be empty."
                for item in result.content
            ), result


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(check_stdio(), timeout=15))
