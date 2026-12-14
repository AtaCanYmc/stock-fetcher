[← Back to Root Repository](../README.md) | [CLI Manual](cli_manual.md) | [API Keys Guide](api_keys_guide.md)

# stock-fetcher MCP Manual

The Model Context Protocol (MCP) server enables AI agents to query `stock-fetcher` tools over standard input/output (stdio) streams.

---

## Table of Contents

- [Installation](#installation)
- [Protocol Specification](#protocol-specification)
- [Tool Definitions](#tool-definitions)
- [Claude Desktop Integration](#claude-desktop-integration)
- [Google Antigravity Integration](#google-antigravity-integration)
- [Manual Server Execution](#manual-server-execution)

---

## Installation

Install the package with the `mcp` optional extra:

```bash
pip install "stock-fetcher[mcp]"
```

---

## Protocol Specification

The server runs as an independent child process communicating via stdio JSON-RPC messages. The `search_images` tool returns a JSON object with the provider, query, result count, and image results. Each image includes source URLs and optional license and attribution fields.

---

## Tool Definitions

The server registers one primary tool:

### `search_images`

Searches for stock and openly licensed images using the specified provider and returns a structured JSON payload containing `provider`, `term`, `count`, and `results` (each with `id`, `source`, `url_page`, `url_original`, `url_thumb`, `title`, `author`, `license`, `license_url`, `attribution`, and provider-specific `extra` metadata).

| Parameter | Type | Required | Default | Description |
| :--- | :--- | :--- | :--- | :--- |
| `term` | String | Yes | None | Image search query. |
| `provider` | String | Yes | None | Built-in or installed provider name. |
| `limit` | Integer | No | `5` | Maximum number of results to return (clamped 1&ndash;30). |
| `page` | Integer | No | `1` | 1-indexed page number for deterministic pagination. |
| `cursor` | String | No | `""` | Overrides `page` when provided. Accepts opaque tokens and legacy page strings such as `2` or `p2`. |
| `api_key` | String | No | `""` | Explicit provider token (overrides environment variables). |

Reuse the same provider, query, and limit when following a cursor. Page-based providers use the cursor's page number. Wikimedia uses its nonzero offset when present. An invalid cursor falls back to the first page.

Pexels, Pixabay, and Unsplash photo searches use their REST APIs when a key is configured. Without a key, each delegates to its `robots.txt`-compliant web fallback and returns live results when permitted, or reports an access error if blocked by `robots.txt` or an anti-bot challenge. [Keyless web search fallback](../README.md#keyless-web-search-fallback-unsplash-pixabay-pexels)

Install provider plugins in the same Python environment that launches the MCP server, then pass the registered name as `provider`. [Provider plugin guide](provider_plugins.md)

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
        "UNSPLASH_API_KEY": "YOUR_UNSPLASH_KEY"
      }
    }
  }
}
```

Restart Claude Desktop to activate tool registration.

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

## Manual Server Execution

You can run the MCP server standalone to verify stdio initialization:

```bash
python -m stock_fetcher.mcp.server
```

The process will start and wait for standard JSON-RPC initialization payloads on `stdin`.
