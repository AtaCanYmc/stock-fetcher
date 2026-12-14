"""Verify MCP v2 tool schema and invocation from an installed wheel over stdio."""

import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import TextContent


async def check_stdio(cassette: Path | None = None) -> None:
    args = ["-I", "-m", "stock_fetcher.mcp.server"]
    if cassette is not None:
        args = [
            "-I",
            "-c",
            "import runpy, sys, vcr\n"
            "with vcr.use_cassette(sys.argv[1], serializer='yaml', record_mode='none', "
            "decode_compressed_response=True):\n"
            "    runpy.run_module('stock_fetcher.mcp.server', run_name='__main__')",
            str(cassette.resolve()),
        ]
    server = StdioServerParameters(command=sys.executable, args=args)
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            by_name = {tool.name: tool for tool in tools.tools}
            assert "search_images" in by_name, tools

            search_tool = by_name["search_images"]
            schema = search_tool.input_schema
            assert set(schema["required"]) == {"provider", "term"}, schema
            properties = schema["properties"]
            assert {name: field["type"] for name, field in properties.items()} == {
                "provider": "string",
                "term": "string",
                "limit": "integer",
                "page": "integer",
                "cursor": "string",
                "api_key": "string",
            }, schema
            assert {
                name: field["default"]
                for name, field in properties.items()
                if "default" in field
            } == {"limit": 5, "page": 1, "cursor": "", "api_key": ""}, schema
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

            if cassette is not None:
                success = await session.call_tool(
                    "search_images",
                    arguments={
                        "provider": " Wikimedia ",
                        "term": "mountain",
                        "limit": 2,
                    },
                )
                assert not success.is_error and len(success.content) == 1, success
                content = success.content[0]
                assert isinstance(content, TextContent), success
                payload = json.loads(content.text)
                assert set(payload) == {"provider", "term", "count", "results"}, payload
                assert (
                    payload["provider"] == "wikimedia" and payload["term"] == "mountain"
                ), payload
                assert payload["count"] == len(payload["results"]) > 0, payload
                image = payload["results"][0]
                assert image["license"] == "CC BY 4.0", image
                assert image["attribution"] and image["extra"], image


if __name__ == "__main__":
    cassette = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    asyncio.run(asyncio.wait_for(check_stdio(cassette), timeout=20))
