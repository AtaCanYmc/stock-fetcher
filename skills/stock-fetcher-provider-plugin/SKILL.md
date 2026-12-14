---
name: stock-fetcher-provider-plugin
description: >-
  Guides authoring, registering, and testing built-in or third-party image
  provider plugins using ProviderClient, HTTPProviderClient, ClientFactory.register,
  and the stock_fetcher.providers entry-point group. Use when adding a new image
  provider or extending provider plugin support.
---

# Authoring a stock-fetcher Provider Plugin

Built-in and third-party providers share validation, pagination, caching, credential-scoped rate limiting, and error masking via `ProviderClient` and `HTTPProviderClient`.
Read [plugin-checklist.md](references/plugin-checklist.md) for all validation and security rules enforced by `ClientFactory._validate_plugin`.

## Steps

1. **Subclass `HTTPProviderClient`** (for single-request HTTP providers) or **`ProviderClient`** (for custom acquisition):

```python
from typing import Any, Dict, List, Tuple
import httpx
from stock_fetcher import (
    ClientFactory,
    HTTPProviderClient,
    ProviderAuth,
    SearchRequest,
    StockImage,
)


class MyProviderClient(HTTPProviderClient):
    name = "my-provider"
    display_name = "My Provider"
    access_mode = "REST API"
    api_key_env = "MY_PROVIDER_API_KEY"
    auth = ProviderAuth.REQUIRED

    def build_request(self, query: SearchRequest) -> Tuple[str, Dict[str, Any]]:
        return "https://api.example.com/v1/images", {
            "params": {"q": query.term, "limit": query.limit, "page": query.page},
            "headers": {"Authorization": f"Bearer {query.api_key}"},
        }

    def parse_response(
        self, response: httpx.Response, query: SearchRequest
    ) -> List[StockImage]:
        return [
            StockImage(
                id=str(item["id"]),
                source=self.name,
                url_page=item["page_url"],
                url_original=item["image_url"],
                url_thumb=item.get("thumb_url"),
                title=item.get("title"),
                author=item.get("author"),
                license=item.get("license"),
                license_url=item.get("license_url"),
                attribution=item.get("attribution"),
                extra={"raw_id": item["id"]},
            )
            for item in response.json().get("results", [])
        ]
```

2. **Register the provider**:
   - In-process: `ClientFactory.register(MyProviderClient)`
   - Installed package (`pyproject.toml`):

```toml
[project.entry-points."stock_fetcher.providers"]
my-provider = "my_pkg.client:MyProviderClient"
```

3. **Write offline tests** mirroring `tests/test_provider_plugins.py` (mock `httpx.Client.get` / `httpx.AsyncClient.get`, verify `ClientFactory.get`, CLI `search`/`providers`/`keys`, and MCP `search_images`).

## Verification

```bash
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -p "test_provider_plugins.py" -v
```
