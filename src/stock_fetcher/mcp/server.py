from __future__ import annotations

import json
import os
import sys
from typing import Any

from ..base import BaseFetcher, mask_credentials
from ..exceptions import ProviderNotFoundError, StockFetcherError
from ..factory import ClientFactory

mcp: MCPServer[Any] | None
try:
    from mcp.server import MCPServer

    mcp = MCPServer("stock_fetcher")
except ModuleNotFoundError:
    mcp = None


def search_images(
    provider: str,
    term: str,
    limit: int = 5,
    page: int = 1,
    cursor: str = "",
    api_key: str = "",
) -> str:
    """Search for stock and openly licensed images using a specified provider.

    Returns structured JSON including image URLs, license, license_url, attribution,
    and provider-specific extra metadata.

    Args:
        provider: A built-in or installed image provider name.
        term: Search query string (e.g. 'nature', 'city').
        limit: Maximum number of images to return (bounded between 1 and 30).
        page: Page number for deterministic pagination (1-indexed).
        cursor: Optional opaque deterministic cursor string.
        api_key: The API key for the provider. If omitted, attempts to read from env vars.
    """
    clean_provider = provider.strip().lower()
    clean_term = term.strip()

    try:
        search_term, safe_limit = BaseFetcher.sanitize_search_params(
            clean_term, limit, 30
        )
    except ValueError as e:
        return f"Error: {e}"

    try:
        if not api_key:
            env_var_name = ClientFactory.provider_type(clean_provider).api_key_env
            if env_var_name:
                api_key = os.getenv(env_var_name, "")
        client = ClientFactory.get(clean_provider, api_key=api_key)
        images = client.search(
            search_term,
            limit=safe_limit,
            page=page,
            cursor=cursor if cursor else None,
        )

        payload = {
            "provider": clean_provider,
            "term": clean_term,
            "count": len(images),
            "results": [
                img.to_dict() if hasattr(img, "to_dict") else dict(img)
                for img in images
            ],
        }
        return json.dumps(payload, indent=2)

    except ProviderNotFoundError as e:
        return f"Provider error: {e}"
    except StockFetcherError as e:
        # Avoid leaking raw credentials in error responses
        clean_msg = mask_credentials(e, api_key=api_key)
        return f"Error fetching images: {clean_msg}"


if mcp is not None:
    mcp.tool()(search_images)


if __name__ == "__main__":
    if mcp is None:
        print("Error: MCP server dependencies are missing.", file=sys.stderr)
        print("Install via: pip install 'stock-fetcher[mcp]'", file=sys.stderr)
        sys.exit(1)
    mcp.run()
