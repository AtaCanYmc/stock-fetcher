[← Back to Root Repository](../README.md) | [CLI Manual](cli_manual.md) | [API Keys Guide](api_keys_guide.md)

# stock-fetcher MCP Manual

The Model Context Protocol (MCP) server enables AI agents to query `stock-fetcher` tools over standard input/output (stdio) streams.

---

## Table of Contents

- [Installation](#installation)
- [Protocol Specification](#protocol-specification)
- [Tool Definitions](#tool-definitions)
- [Complete `search_images` Examples (Every Combination)](#complete-search_images-examples-every-combination)
- [Response & Error Formats](#response--error-formats)
- [Claude Desktop Integration](#claude-desktop-integration)
- [Cursor Integration](#cursor-integration)
- [Google Antigravity Integration](#google-antigravity-integration)
- [Programmatic MCP v2 Client Example](#programmatic-mcp-v2-client-example)
- [Manual Server Execution](#manual-server-execution)

---

## Installation

Install the package with the `mcp` optional extra:

```bash
pip install "stock-fetcher[mcp]"
```

---

## Protocol Specification

The server uses the **MCP v2 Python SDK** (`from mcp.server import MCPServer`, `mcp>=2,<3`) and runs as an independent child process communicating via stdio JSON-RPC messages. On success, `search_images` returns a text content item containing a JSON object with `provider`, `term`, `count`, and `results`. Read the text and parse it as JSON. Each result uses the canonical [`StockImage` fields](public_api.md#stockimage-compatibility), including nullable `license`, `license_url`, and `attribution` fields and the provider-specific `extra` object.

---

## Tool Definitions

The server registers one primary tool:

### `search_images`

Searches for stock and openly licensed images using one provider. The `provider` string in the payload is trimmed and lowercased, `term` echoes the trimmed input, and `count` equals the length of `results`.

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `term` | String | Yes | None | Image search query. |
| `provider` | String | Yes | None | Built-in or installed provider name. |
| `limit` | Integer | No | `5` | Maximum number of results to return (clamped 1&ndash;30). |
| `page` | Integer | No | `1` | 1-indexed page number for deterministic pagination. |
| `cursor` | String | No | `""` | Overrides `page` when provided. Accepts opaque tokens and legacy page strings such as `2` or `p2`. |
| `api_key` | String | No | `""` | Explicit provider token (overrides environment variables). |

Reuse the same provider, query, and limit when following a cursor. Page-based providers use the cursor's page number. Wikimedia uses its nonzero offset when present. An invalid cursor falls back to the first page. The response contains image records, so use the SDK [pagination wrappers](public_api.md#cursor-behavior) when you need next and previous cursors.

Pexels, Pixabay, and Unsplash photo searches use their REST APIs when a key is configured. Without a key, each delegates to its `robots.txt`-compliant web fallback and returns live results when permitted, or reports an access error if blocked by `robots.txt` or an anti-bot challenge. [Keyless web search fallback](../README.md#keyless-web-search-fallback-unsplash-pixabay-pexels)

Install provider plugins in the same Python environment that launches the MCP server, then pass the registered name as `provider`. [Provider plugin guide](provider_plugins.md)

---

## Complete `search_images` Examples (Every Combination)

### 1. Minimal Required Arguments (All 6 Built-in Providers + Plugin)

```json
{"provider": "pexels", "term": "aurora borealis"}
{"provider": "pixabay", "term": "aurora borealis"}
{"provider": "unsplash", "term": "aurora borealis"}
{"provider": "flickr", "term": "aurora borealis"}
{"provider": "wikimedia", "term": "aurora borealis"}
{"provider": "openverse", "term": "aurora borealis"}
{"provider": "my-gallery", "term": "aurora borealis"}
```

### 2. Bounded `limit` + `page` Pagination

```json
{
  "provider": "pexels",
  "term": "ocean waves",
  "limit": 10,
  "page": 2
}
```

> [!NOTE]
> `limit` is clamped between `1` and `30` by the MCP tool (for example, `limit: 50` becomes `30`, and `limit: 0` becomes `1`).

### 3. Cursor Pagination (Opaque Token & Legacy Strings)

```json
{
  "provider": "wikimedia",
  "term": "mountain",
  "limit": 5,
  "cursor": "eyJvZmZzZXQiOjUsInBhZ2UiOjJ9"
}
```

```json
{
  "provider": "unsplash",
  "term": "forest",
  "limit": 5,
  "cursor": "p2"
}
```

### 4. Explicit `api_key` Override vs Keyless Fallback

```json
{
  "provider": "openverse",
  "term": "lake",
  "limit": 5,
  "api_key": "YOUR_OPENVERSE_BEARER_TOKEN"
}
```

```json
{
  "provider": "unsplash",
  "term": "minimal desk",
  "limit": 5,
  "api_key": ""
}
```

### 5. All Parameters Combined

```json
{
  "provider": "pixabay",
  "term": "alpine peaks",
  "limit": 10,
  "page": 1,
  "cursor": "p2",
  "api_key": "YOUR_PIXABAY_KEY"
}
```

---

## Response & Error Formats

### Structured JSON Success Response

```json
{
  "provider": "openverse",
  "term": "lake",
  "count": 1,
  "results": [
    {
      "id": "09340fad-dbfb-431e-8c72-78bfe8e92169",
      "source": "openverse",
      "url_page": "https://www.flickr.com/photos/75487768@N04/6859140105",
      "url_original": "https://live.staticflickr.com/7203/6859140105_5eb32202d9_b.jpg",
      "url_thumb": "https://api.openverse.org/v1/images/09340fad-dbfb-431e-8c72-78bfe8e92169/thumb/",
      "title": "lake",
      "author": "barnyz",
      "width": 1024,
      "height": 681,
      "license": "by-nc-nd 2.0",
      "license_url": "https://creativecommons.org/licenses/by-nc-nd/2.0/",
      "attribution": "\"lake\" by barnyz is licensed under CC BY-NC-ND 2.0. To view a copy of this license, visit https://creativecommons.org/licenses/by-nc-nd/2.0/.",
      "extra": {
        "license": "by-nc-nd",
        "license_version": "2.0",
        "license_url": "https://creativecommons.org/licenses/by-nc-nd/2.0/",
        "provider": "flickr",
        "attribution": "\"lake\" by barnyz is licensed under CC BY-NC-ND 2.0. To view a copy of this license, visit https://creativecommons.org/licenses/by-nc-nd/2.0/."
      }
    }
  ]
}
```

### Empty Match Response

```json
{
  "provider": "wikimedia",
  "term": "zzzzqqqqxxxx999999",
  "count": 0,
  "results": []
}
```

### Error Responses

Application errors arrive as plain text content with `is_error` false. Check the text for the prefixes below before parsing JSON. Invalid argument types and other protocol errors are handled by the MCP runtime.

- Empty `term` (including whitespace or NUL-only input): `"Error: Search term cannot be empty."`
- Unknown `provider`: `"Provider error: Provider 'unknown' is not supported. Available providers: [...]"`
- Upstream/auth/rate-limit error (credentials automatically masked via `mask_credentials`): `"Error fetching images: ..."`

---

## Claude Desktop Integration

Locate your Claude Desktop configuration file:

- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`
- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`
- **Linux**: `~/.config/Claude/claude_desktop_config.json`

Add the server definition under `mcpServers`:

```json
{
  "mcpServers": {
    "stock_fetcher": {
      "command": "python",
      "args": ["-m", "stock_fetcher.mcp.server"],
      "env": {
        "PEXELS_API_KEY": "YOUR_PEXELS_KEY",
        "PIXABAY_API_KEY": "YOUR_PIXABAY_KEY",
        "UNSPLASH_API_KEY": "YOUR_UNSPLASH_KEY",
        "OPENVERSE_API_KEY": "OPTIONAL_OPENVERSE_TOKEN"
      }
    }
  }
}
```

For keyless operation (Wikimedia, Openverse public tier, Flickr, and `robots.txt`-permitted web fallbacks), omit the `"env"` block entirely.

Restart Claude Desktop to activate tool registration.

---

## Cursor Integration

Add the server to `.cursor/mcp.json` (project-scoped) or `~/.cursor/mcp.json` (global):

```json
{
  "mcpServers": {
    "stock_fetcher": {
      "command": "python",
      "args": ["-m", "stock_fetcher.mcp.server"]
    }
  }
}
```

---

## Google Antigravity Integration

Add the server block to your Antigravity MCP settings:

```json
{
  "mcpServers": {
    "stock_fetcher": {
      "command": "python",
      "args": ["-m", "stock_fetcher.mcp.server"],
      "env": {
        "PEXELS_API_KEY": "YOUR_PEXELS_KEY",
        "PIXABAY_API_KEY": "YOUR_PIXABAY_KEY",
        "UNSPLASH_API_KEY": "YOUR_UNSPLASH_KEY"
      }
    }
  }
}
```

---

## Programmatic MCP v2 Client Example

```python
import asyncio
import json
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.types import TextContent


async def main() -> None:
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "stock_fetcher.mcp.server"],
    )
    async with stdio_client(server) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()

            tools = await session.list_tools()
            search_tool = next(t for t in tools.tools if t.name == "search_images")
            print("Schema properties:", list(search_tool.input_schema["properties"]))

            result = await session.call_tool(
                "search_images",
                arguments={"provider": "wikimedia", "term": "matterhorn", "limit": 2},
            )
            if result.is_error:
                raise RuntimeError(f"MCP call failed: {result.content}")
            text = next(
                item.text for item in result.content if isinstance(item, TextContent)
            )
            if text.startswith(("Error:", "Provider error:", "Error fetching images:")):
                raise RuntimeError(text)
            payload = json.loads(text)
            print(payload["count"], [img["license"] for img in payload["results"]])


if __name__ == "__main__":
    asyncio.run(main())
```

---

## Manual Server Execution

You can run the MCP server standalone to verify stdio initialization:

```bash
python -m stock_fetcher.mcp.server
```

The process will start and wait for standard JSON-RPC initialization payloads on `stdin`.
