[Documentation index](README.md) | [Project README](../README.md)

# Provider plugins

Install a provider plugin in the same Python environment as `stock-fetcher`. The SDK, CLI, and MCP server resolve installed plugins by provider name. The six built-in providers use the same client template.

## Write a scraper

Extend `HTTPProviderClient` for a search backed by a single GET request. Implement `build_request` and `parse_response`. The template provides synchronous and asynchronous HTTP requests, retries, query validation, pagination, and caching. Use a search URL that your integration is allowed to request.

```python
# gallery_plugin.py
from typing import Any

import httpx
from bs4 import BeautifulSoup

from stock_fetcher import HTTPProviderClient, SearchRequest, StockImage


class GalleryClient(HTTPProviderClient):
    name = "example-gallery"
    access_mode = "HTML Scraper"

    def build_request(self, query: SearchRequest) -> tuple[str, dict[str, Any]]:
        return "https://gallery.example/search", {
            "params": {"q": query.term, "page": query.page, "limit": query.limit}
        }

    def parse_response(
        self, response: httpx.Response, query: SearchRequest
    ) -> list[StockImage]:
        document = BeautifulSoup(response.text, "html.parser")
        return [
            StockImage(
                id=image["data-id"],
                source=self.name,
                url_page=str(response.url),
                url_original=image["src"],
                title=image.get("alt"),
            )
            for image in document.select("img[data-id][src]", limit=query.limit)
        ]
```

Adapt the URL and selectors to your provider. Keep `source` set to the provider name and return `StockImage` instances with absolute URLs. Use `_pagination_max_limit` to declare a provider cap. For an offset-based provider, set `_pagination_uses_offset = True` and use `query.offset` in the request. Override `should_retry_response(self, response: httpx.Response) -> bool` when a provider reports transient overload inside a non-429/503 HTTP response (such as an HTTP 200 JSON error) and should reuse the shared backoff.

Set `api_key_env = "MY_GALLERY_TOKEN"` and `auth = ProviderAuth.REQUIRED` or `ProviderAuth.OPTIONAL` when a provider uses a credential. The HTTP request builder reads the normalized credential from `query.api_key`. The CLI, MCP, and bulk SDK searches resolve the declared environment variable. For direct SDK calls, pass the credential to `ClientFactory.get` using `api_key=`.

For scrapers that need multiple requests or a different transport, extend `ProviderClient` and implement `fetch_page` and `afetch_page`. Both hooks take a `SearchRequest` and return `SearchPage(images, headers)`. Set `headers` to the response headers to honor upstream cache policy. The async hook should use a non-blocking transport. The Pexels web backend uses these hooks for its crawler rules check and then fetches the search page.

## Install or register the provider

Publish a concrete provider class using an entry point in the plugin package's `pyproject.toml`. For the `gallery_plugin.py` example above, a minimal package configuration looks like this.

```toml
[build-system]
requires = ["setuptools>=61"]
build-backend = "setuptools.build_meta"

[project]
name = "stock-fetcher-example-gallery"
version = "0.1.0"
dependencies = ["stock-fetcher", "beautifulsoup4", "httpx"]

[project.entry-points."stock_fetcher.providers"]
example-gallery = "gallery_plugin:GalleryClient"

[tool.setuptools]
py-modules = ["gallery_plugin"]
```

The entry point name must match the class's `name`. Use lowercase letters or digits with optional hyphens or underscores between segments. The name `all` is reserved. Custom constructors must accept `api_key` and `cache` keyword arguments. Install packages you trust, since loading a plugin imports its Python code into the running process. [Python entry-point documentation](https://docs.python.org/3.10/library/importlib.metadata.html#entry-points)

With the environment that runs `stock-fetcher` active, install the plugin directory and try its CLI search.

```bash
python -m pip install ./path/to/gallery-plugin
stock-fetcher providers
stock-fetcher search example-gallery "forest" --format json
```

Use `ClientFactory.get("example-gallery")` in Python or pass `provider="example-gallery"` to the MCP `search_images` tool. `search all`, `find`, and SDK bulk searches include installed providers by default. For SDK-only experiments, `ClientFactory.register(GalleryClient)` registers the class for the current Python process.

Built-in names keep precedence. A duplicate third-party name or a broken plugin reports a `ProviderPluginError` when selected directly. Detailed bulk search reports the affected provider as `error` and preserves its peers' outcomes.
