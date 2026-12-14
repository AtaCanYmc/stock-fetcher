import json
import os
import sys

try:
    from mcp.server.fastmcp import FastMCP

    mcp = FastMCP("stock_fetcher")
    tool = mcp.tool
except ModuleNotFoundError:
    mcp = None

    def tool():
        def decorator(f):
            return f

        return decorator


from ..exceptions import ProviderNotFoundError, StockFetcherError
from ..factory import ClientFactory


@tool()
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

    if not clean_term:
        return "Error: Search term cannot be empty."

    safe_limit = max(1, min(int(limit), 30))

    try:
        if not api_key:
            env_var_name = ClientFactory.provider_type(clean_provider).api_key_env
            if env_var_name:
                api_key = os.getenv(env_var_name, "")
        client = ClientFactory.get(clean_provider, api_key=api_key)
        images = client.search(
            clean_term,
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
        clean_msg = str(e)
        if api_key and api_key in clean_msg:
            clean_msg = clean_msg.replace(api_key, "***")
        return f"Error fetching images: {clean_msg}"


if __name__ == "__main__":
    if mcp is None:
        print("Error: MCP server dependencies are missing.", file=sys.stderr)
        print("Install via: pip install 'stock-fetcher[mcp]'", file=sys.stderr)
        sys.exit(1)
    mcp.run()
