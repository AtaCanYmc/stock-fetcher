"""Verify MCP v2 tool schema and invocation from an installed wheel over stdio."""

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
            by_name = {tool.name: tool for tool in tools.tools}
            assert "search_images" in by_name, tools

            search_tool = by_name["search_images"]
            schema = search_tool.input_schema
            assert set(schema.get("required", ())) >= {"provider", "term"}, schema
            properties = schema.get("properties", {})
            for field in ("provider", "term", "limit", "page", "cursor", "api_key"):
                assert field in properties, schema
            assert "copyright-free" not in (search_tool.description or "").lower()

            empty_result = await session.call_tool(
                "search_images", arguments={"provider": "wikimedia", "term": ""}
            )
            assert not empty_result.is_error, empty_result
            assert any(
                isinstance(item, TextContent)
                and item.text == "Error: Search term cannot be empty."
                for item in empty_result.content
            ), empty_result

            unknown_result = await session.call_tool(
                "search_images",
                arguments={"provider": "nonexistent_provider", "term": "sky"},
            )
            assert not unknown_result.is_error, unknown_result
            assert any(
                isinstance(item, TextContent)
                and item.text.startswith("Provider error:")
                for item in unknown_result.content
            ), unknown_result


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(check_stdio(), timeout=15))
