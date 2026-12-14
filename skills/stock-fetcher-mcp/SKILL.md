---
name: stock-fetcher-mcp
description: >-
  Guides configuring, running, and testing the stock-fetcher MCP v2 stdio server
  (MCPServer, mcp>=2,<3), search_images tool schema, structured JSON response
  format with license and attribution metadata, credential masking, and the
  installed-wheel stdio smoke test. Use when working on MCP integration or
  src/stock_fetcher/mcp/server.py.
---

# stock-fetcher MCP v2 Server

`stock-fetcher` exposes an MCP v2 stdio server (`from mcp.server import MCPServer`, `mcp>=2,<3`) at `python -m stock_fetcher.mcp.server`.
Install with `pip install "stock-fetcher[mcp]"` (or `stock-fetcher[all]`).

## Client Configuration (Claude Desktop / Cursor / Antigravity)

```json
{
  "mcpServers": {
    "stock-fetcher": {
      "command": "python",
      "args": ["-m", "stock_fetcher.mcp.server"],
      "env": {
        "PEXELS_API_KEY": "OPTIONAL_KEY",
        "PIXABAY_API_KEY": "OPTIONAL_KEY",
        "UNSPLASH_API_KEY": "OPTIONAL_KEY",
        "OPENVERSE_API_KEY": "OPTIONAL_KEY"
      }
    }
  }
}
```

## Tool Contract: `search_images`

- Signature: `search_images(provider, term, limit=5, page=1, cursor="", api_key="") -> str`
- `limit` is clamped to `1..30`.
- Returns structured JSON: `{"provider": ..., "term": ..., "count": N, "results": [...]}` where each item is `StockImage.to_dict()` (including `license`, `license_url`, `attribution`, and `extra`).
- Error strings:
  - Empty term -> `"Error: Search term cannot be empty."`
  - Unknown provider -> `"Provider error: ..."`
  - Upstream/fetch errors -> `"Error fetching images: ..."` masked through shared `mask_credentials(e, api_key=api_key)`.
- Missing `mcp` extra -> graceful no-op `tool()`, `mcp = None`, `__main__` prints install command to `stderr` and exits `1`.

## Verification

Run the MCP v2 stdio smoke test directly or from a built wheel:

```bash
PYTHONPATH=src .venv/bin/python tests/mcp_stdio_smoke.py
```

Full wheel check (matches CI):

```bash
make build
smoke_dir=$(mktemp -d)
python3 -m venv "$smoke_dir/mcp"
"$smoke_dir/mcp/bin/python" -m pip install -q dist/*.whl[mcp]
"$smoke_dir/mcp/bin/python" -I tests/mcp_stdio_smoke.py
rm -rf "$smoke_dir" && make clean
```
