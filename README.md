<p align="center">
  <img src="assets/logo.png" alt="Stock Fetcher Logo" width="200">
</p>

# stock-fetcher

Unified Python client, CLI utility, and Model Context Protocol (MCP) server for retrieving stock and openly licensed images from Pexels, Pixabay, Unsplash, Flickr, Wikimedia Commons, and Openverse. License terms and attribution requirements vary by provider and image, and are surfaced via `StockImage.license`, `StockImage.license_url`, and `StockImage.attribution`.

See the [public API and compatibility guide](docs/public_api.md) for SDK types, cursor semantics, CLI output, and the MCP tool schema.

<p align="center">
  <a href="https://github.com/AtaCanYmc/stock-fetcher/actions/workflows/ci.yml">
    <img src="https://github.com/AtaCanYmc/stock-fetcher/actions/workflows/ci.yml/badge.svg" alt="CI Status">
  </a>
  <a href="https://pypi.org/project/stock-fetcher/">
    <img src="https://img.shields.io/pypi/v/stock-fetcher.svg?color=blue&logo=pypi&logoColor=white" alt="PyPI Version">
  </a>
  <a href="https://github.com/AtaCanYmc/homebrew-tap">
    <img src="https://img.shields.io/badge/Homebrew-AtaCanYmc%2Ftap-orange.svg?logo=homebrew&logoColor=white" alt="Homebrew Tap">
  </a>
  <a href="https://atacanymc.github.io/stock-fetcher/">
    <img src="https://img.shields.io/badge/Showcase-GitHub_Pages-00d2ff.svg" alt="Showcase Site">
  </a>
  <a href="https://opensource.org/licenses/Apache-2.0">
    <img src="https://img.shields.io/badge/License-Apache_2.0-blue.svg" alt="License">
  </a>
  <a href="https://www.python.org/downloads/">
    <img src="https://img.shields.io/badge/Python-3.10+-blue.svg" alt="Python 3.10+">
  </a>
  <a href="https://github.com/astral-sh/ruff">
    <img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json" alt="Ruff">
  </a>
  <a href="https://modelcontextprotocol.io/">
    <img src="https://img.shields.io/badge/Protocol-MCP-success.svg" alt="MCP Supported">
  </a>
</p>

<p align="center">
  <img src="assets/providers_banner.png" alt="Supported Platforms Banner" width="100%">
</p>

---

## Table of Contents

- [Architecture](#architecture)
- [Supported Providers](#supported-providers)
- [Installation](#installation)
- [Quick Start](#quick-start)
- [Asynchronous & Concurrent Queries](#asynchronous--concurrent-queries)
- [Response Caching](#response-caching)
- [Deterministic Pagination & Cursors](#deterministic-pagination--cursors)
- [Adaptive Rate Limiting & Backoff](#adaptive-rate-limiting--backoff)
- [CLI Interface](#cli-interface)
- [MCP Server for AI Agents](#mcp-server-for-ai-agents)
- [Environment Configuration](#environment-configuration)
- [Error Handling](#error-handling)
- [Legal & Licensing Terms](#legal--licensing-terms)
- [Technical FAQ](#technical-faq)

---

## Architecture

The diagram below illustrates the ingestion pipeline, interface entry points, factory routing, and provider dispatch mechanics:

![Stock Fetcher Architecture](assets/diagrams/architecture.svg)

---

## Supported Providers

| Provider | Access Mode | Auth Requirement | Environment Variable | Output Metadata |
| :--- | :--- | :--- | :--- | :--- |
| **Pixabay** | REST API or HTML | API only | `PIXABAY_API_KEY` | ID, source, result page, image renditions, user metadata from the API |
| **Pexels** | REST API or HTML | API only | `PEXELS_API_KEY` | ID, source, result page, image renditions, photographer metadata from the API |
| **Unsplash** | REST API or HTML | API only | `UNSPLASH_API_KEY` | ID, source, result page, image renditions, author, description |
| **Flickr** | HTML Scraper | None | None | ID, source, thumbnail, original URL, title |
| **Wikimedia** | MediaWiki API | None | None | ID, source, thumbnail, original URL, title, author, license |
| **Openverse** | REST API | Optional | `OPENVERSE_API_KEY` | ID, source, thumbnail, original URL, title, creator, license |

Install third-party providers in the same environment to use them through the SDK, CLI, or MCP. Core providers and plugins share the same search and caching lifecycle. [Provider plugin guide](docs/provider_plugins.md)

---

## Installation

### Homebrew (macOS & Linux)

Install the standalone CLI directly via the official Homebrew tap:

```bash
# Add the official tap and install
brew tap AtaCanYmc/tap
brew install stock-fetcher

# Or install in a single command
brew install AtaCanYmc/tap/stock-fetcher
```

### Pip Package

`stock-fetcher` requires Python 3.10 or later. CI tests Python 3.10, 3.11, and 3.12, including clean wheel installs for the base SDK, CLI, and MCP.

Install the base library for programmatic Python access:

```bash
pip install stock-fetcher
```

For local repository development, run these commands in the checkout.

```bash
make install-dev
make check
```

Make uses your active virtual environment or creates `.venv`. Run `source .venv/bin/activate` to use the environment's CLI directly from your shell. See the [contribution guide](CONTRIBUTING.md#development-setup).

### Optional Extras

Install additional capabilities using optional extras:

```bash
# Terminal CLI interface (Typer + Rich)
pip install "stock-fetcher[cli]"

# Model Context Protocol server for AI agent tool calling
pip install "stock-fetcher[mcp]"

# Both CLI and MCP interfaces
pip install "stock-fetcher[all]"
```

---

## Quick Start

Instantiate provider clients using `ClientFactory.get`. The factory returns a client conforming to the `BaseFetcher` interface with a uniform `search(term, limit)` method.

### Programmatic Usage

```python
import os
from stock_fetcher import ClientFactory, StockFetcherError

# 1. Initialize client via factory
client = ClientFactory.get(provider="pixabay", api_key=os.getenv("PIXABAY_API_KEY", ""))

# 2. Execute search query (returns validated StockImage Pydantic models)
try:
    images = client.search(term="alpine mountains", limit=3)
    for img in images:
        # Access attributes directly or via backwards-compatible subscript
        print(f"[{img.source.upper()}] ID: {img.id}")
        print(f"Title:        {img.title}")
        print(f"Author:       {img.author}")
        print(f"Original URL: {img.url_original}")
        print(f"Webpage URL:  {img.url_page}\n")
except StockFetcherError as exc:
    print(f"Fetch failed: {exc}")
```

### Zero-Config Scraping (Flickr)

Flickr scraping requires no external account or API key:

```python
from stock_fetcher import ClientFactory

flickr = ClientFactory.get("flickr")
images = flickr.search(term="classic vehicles", limit=2)

for item in images:
    print(f"Found: {item.title} -> {item.url_original}")
```

---

## Asynchronous & Concurrent Queries

All clients implement the non-blocking `asearch()` coroutine powered by `httpx`. Use `ClientFactory.asearch_all()` to query multiple providers in parallel via `asyncio.gather`:

```python
import asyncio
from stock_fetcher import ClientFactory


async def fetch_all_sources():
    # Concurrently search Flickr and Pixabay
    results = await ClientFactory.asearch_all(
        term="aurora borealis",
        limit=2,
        providers=["flickr", "pixabay"],
    )

    for provider, photos in results.items():
        print(f"\n--- {provider.capitalize()} ({len(photos)} photos) ---")
        for pic in photos:
            print(f"[{pic.id}] {pic.title or 'Photo'} -> {pic.url_original}")


asyncio.run(fetch_all_sources())
```

Use `ClientFactory.asearch_all_detailed()` when you need the status of every selected provider, including successful searches with zero images. It returns `ProviderSearchOutcome` objects keyed by normalized provider name. The original `asearch_all()` returns only providers with images.

```python
async def show_provider_outcomes():
    outcomes = await ClientFactory.asearch_all_detailed(
        "aurora borealis", providers=["wikimedia", "pexels", "pixabay"]
    )
    for provider, outcome in outcomes.items():
        print(provider, outcome.status.value, len(outcome.images))


asyncio.run(show_provider_outcomes())
```

The status is `success`, `empty`, `missing_credentials`, `authentication_failed`, `rate_limited`, `web_search_blocked`, `upstream_error`, `unknown_provider`, or `error` for an unexpected provider failure. Raw provider exceptions are omitted. `providers=None` selects all providers, `providers=[]` selects none, and repeated names trigger one request. A blank query raises `ValueError` before requests are sent.

---

## Response Caching

Reduce API quota consumption and accelerate repetitive queries by attaching a cache backend:

```python
from stock_fetcher import ClientFactory, MemoryCache, DiskCache

# In-memory caching with 1-hour default TTL
memory_cache = MemoryCache(default_ttl=3600)
client = ClientFactory.get("pixabay", cache=memory_cache)

# Persistent disk caching (~/.cache/stock-fetcher)
disk_cache = DiskCache(cache_dir="./.custom_cache", default_ttl=7200)
flickr = ClientFactory.get("flickr", cache=disk_cache)
```

- `Cache-Control: max-age=N` sets the lifetime. A valid `Age` header reduces it by the number of seconds the response has already aged.
- `no-store`, `no-cache`, an invalid or repeated `max-age`, and a lifetime of zero all skip cache writes. The search still returns the fetched images. With no supported lifetime directive, the client uses the backend's `default_ttl`.

Search results are cached by provider, cleaned query (including case), limit, and effective page or Wikimedia offset. Authenticated searches use a credential-specific key without storing the raw credential in the key. After upgrading, search treats entries written under the previous key format as misses. Those files remain on disk until removed, for example by calling `DiskCache.clear()` to empty the cache directory.

---

## Deterministic Pagination & Cursors

`search_paginated` and `asearch_paginated` report the effective search limit, page, offset, and actual result count. Pexels caps the limit at 80, Unsplash at 30, Flickr at 50, and Pixabay, Wikimedia, and Openverse at 100. Flickr applies its limit to results parsed from each upstream page.

- A cursor takes precedence over `page`. Opaque cursors and legacy page strings such as `"2"` and `"p2"` are accepted. An invalid or oversized cursor falls back to the first page.
- For page-based providers, the offset is `(page - 1) * effective_limit`. Wikimedia uses the cursor's nonzero offset directly and derives the metadata page from that offset. Page-only cursors use the effective limit to calculate Wikimedia's offset.
- Reuse the same provider, query, and limit as you follow a cursor. A full result window yields a next cursor, and that next request can be empty. A short or empty result has `has_more=False` and `next_cursor=None`.

```python
from stock_fetcher import ClientFactory

client = ClientFactory.get("wikimedia")

# 1. Page-based search
images = client.search("aurora", limit=5, page=2)

# 2. Paginated result with deterministic next/prev cursors
page_data = client.search_paginated("aurora", limit=5, page=1)
print(f"Has more: {page_data.pagination.has_more}")
print(f"Next cursor token: {page_data.pagination.next_cursor}")

# 3. Follow the cursor when a next window is available
if page_data.pagination.next_cursor is not None:
    next_page = client.search_paginated(
        "aurora", limit=5, cursor=page_data.pagination.next_cursor
    )
```

---

## Adaptive Rate Limiting & Backoff

All clients integrate an adaptive rate limiter that monitors upstream quota headers (`X-Ratelimit-Remaining`, `X-RateLimit-Limit`, `Retry-After`):
- **Proactive Pacing**: Detects when remaining quota falls below safety thresholds (`remaining <= 1`) and paces requests before burst throttling occurs.
- **Exponential Backoff**: Intercepts HTTP 429 and transient 503 errors, respecting upstream `Retry-After` headers or calculating exponential backoff with jitter.
- **Safe Error Masking**: Sanitizes error messages to prevent credential leakage.

---

## CLI Interface

When installed with the `[cli]` extra, the package provides the `stock-fetcher` executable.

```bash
# Search Pixabay using an explicit API key flag
stock-fetcher search pixabay "desert landscape" --limit 3 --api-key "YOUR_KEY"

# Keyless search with opt-in license and attribution columns
stock-fetcher search openverse "lake" --limit 5 --include-license

# Concurrent multi-provider search with JSON output and batch download
stock-fetcher find "aurora borealis" -l 2 -f json -d -o ./aurora > results.json 2> run.log
```

For full CLI options and every flag combination, refer to the [CLI Manual](docs/cli_manual.md).

---

## MCP Server for AI Agents

When installed with the `[mcp]` extra (`mcp>=2,<3`), `stock-fetcher` runs as an MCP v2 (`MCPServer`) stdio server exposing the `search_images` tool (returning structured JSON with `license`, `license_url`, `attribution`, and `extra` metadata) to AI environments such as Claude Desktop, Cursor, and Google Antigravity.

Start the server process manually:

```bash
python -m stock_fetcher.mcp.server
```

Add the following definition to your agent MCP configuration:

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

For complete Claude Desktop, Cursor, and Antigravity setup instructions, refer to the [MCP Manual](docs/mcp_manual.md).

For ready-to-run HTTP requests across all six providers, see the [Bruno API Collection](bruno/README.md). For reusable agent guides covering the SDK, CLI, MCP server, plugins, and repository workflows, see [Agent Skills](skills/README.md).

---

## Environment Configuration

Configure provider API credentials using standard environment variables:

| Variable | Target Provider | Description |
| :--- | :--- | :--- |
| `PIXABAY_API_KEY` | Pixabay | API key issued from pixabay.com/api/docs |
| `PEXELS_API_KEY` | Pexels | Authorization token issued from pexels.com/api |
| `UNSPLASH_API_KEY` | Unsplash | Application Access Key issued from unsplash.com/developers |
| `OPENVERSE_API_KEY` | Openverse | Optional OAuth Bearer token for extended rate limits (api.openverse.org) |
| `STOCK_FETCHER_API_KEY` | Global Fallback | Shared fallback credential checked when provider-specific variables are unset |

### Keyless web search fallback (Unsplash, Pixabay, Pexels)

`UnsplashClient`, `PixabayClient`, and `PexelsClient` use their official REST APIs whenever an explicit `api_key` or provider environment variable (`UNSPLASH_API_KEY`, `PIXABAY_API_KEY`, `PEXELS_API_KEY`) is configured. When no key is configured, each client delegates to its `robots.txt`-compliant web fallback:

- **Unsplash (`UnsplashWebClient`)**: Fetches `https://unsplash.com/s/photos/<slug>?license=free` after checking `robots.txt`, excludes paid Unsplash+ listings, and returns up to 20 free `StockImage` results live. Full multi-page pagination still requires `UNSPLASH_API_KEY`.
- **Pixabay (`PixabayWebClient`)**: Checks `robots.txt` and fetches `https://pixabay.com/images/search/<term>/` live when permitted, returning `StockImage` results or raising `WebSearchBlockedError` if an anti-bot challenge is served. Saved Pixabay search HTML can also be parsed offline with `PixabayWebClient.parse_images(html)`.
- **Pexels (`PexelsWebClient`)**: Checks `robots.txt` and fetches the permitted path routes `https://www.pexels.com/search/<term>/` (photos) and `https://www.pexels.com/search/videos/<term>/` (videos) live, enforcing crawler rules such as `page=21..25` and raising `WebSearchBlockedError` if a route is disallowed or challenged. [Pexels crawler rules](https://www.pexels.com/robots.txt)

If a local checkout still prints `Pexels requires an API key`, check which executable the shell picked with `command -v stock-fetcher`. After `make install-dev`, run `source .venv/bin/activate` or invoke `.venv/bin/stock-fetcher search pexels "aurora borealis"` from the checkout.

The Python SDK can also parse saved search HTML offline. Photos use `StockImage`, and `url_original` holds the best available rendition exposed by the listing. Pexels video results use `PexelsVideo`, with a Pexels page URL and an optional video URL and poster.

```python
from pathlib import Path
from stock_fetcher import PexelsWebClient, PixabayWebClient, UnsplashWebClient

pexels_photos = PexelsWebClient.parse_images(
    Path("pexels_photos.html").read_text(encoding="utf-8")
)
pexels_videos = PexelsWebClient.parse_videos(
    Path("pexels_videos.html").read_text(encoding="utf-8")
)
unsplash_photos = UnsplashWebClient.parse_images(
    Path("unsplash.html").read_text(encoding="utf-8")
)
pixabay_photos = PixabayWebClient.parse_images(
    Path("pixabay.html").read_text(encoding="utf-8")
)
```

Use `search` or `asearch` for photos and `search_videos` or `asearch_videos` for videos when the web search is accessible. The CLI and MCP search interfaces return images.

> [!TIP]
> For step-by-step instructions on obtaining free keys, portal registration links, rate limits, and shell export configuration (`~/.zshrc` / `~/.bashrc`), refer to the [API Keys Guide](docs/api_keys_guide.md).

---

## Error Handling

All provider exceptions inherit from `StockFetcherError` located in `stock_fetcher.exceptions`:

![Stock Fetcher Exception Hierarchy](assets/diagrams/exceptions.svg)

### Exception Catching Example

```python
from stock_fetcher import (
    ClientFactory,
    StockFetcherError,
    AuthenticationError,
    APIConnectionError,
    ProviderNotFoundError,
)

try:
    client = ClientFactory.get("pexels", api_key="INVALID_CREDENTIAL")
    client.search("forest", limit=5)
except AuthenticationError:
    print("Invalid or expired API token supplied.")
except APIConnectionError as err:
    print(f"Network timeout or unreachable host: {err}")
except ProviderNotFoundError as err:
    print(f"Unsupported provider specified: {err}")
except StockFetcherError as err:
    print(f"General stock-fetcher failure: {err}")
```

---

## Legal & Licensing Terms

> [!WARNING]
> **Copyright & Usage Notice**
> Although this library accesses platforms providing stock content, you remain solely responsible for verifying that your use adheres to upstream platform licenses:
>
> - **Pexels / Pixabay / Unsplash**: Commercial and non-commercial use is generally permitted under their respective terms. Re-selling unaltered copies, constructing competing image services, or displaying identifiable persons in defamatory contexts is strictly prohibited.
> - **Flickr**: Images are governed by distinct Creative Commons licenses. This scraper filters for permissive licenses, but you must inspect the source URL (`url_page`) and verify the exact attribution obligations prior to public or commercial deployment.
> - **Wikimedia Commons**: Media is licensed under diverse open licenses (Creative Commons CC BY, CC BY-SA, or Public Domain). Specific license names are extracted and exposed in `extra["license"]`.
> - **Openverse**: Images are cataloged under Creative Commons licenses and public domain marks. Attribution strings are parsed and exposed in `extra["attribution"]`.
>
> Maintainers of `stock-fetcher` assume no legal liability for intellectual property disputes resulting from fetched content.

The `stock-fetcher` codebase is licensed under the [Apache 2.0 License](LICENSE).

---

## Technical FAQ

### Why does the Flickr provider use web scraping rather than the official API?
The official Flickr API requires an approved developer key and consumer secret with active OAuth handshakes. The web scraper parses Creative Commons search result markup directly using `BeautifulSoup4`. This enables immediate zero-configuration queries without developer account registration.

### How do Wikimedia Commons and Openverse integrations work?
Wikimedia Commons uses the open MediaWiki Action API with generator searches in namespace 6 (`File:`), requiring no authentication tokens. Openverse queries the WordPress Foundation Openverse REST API under the public tier; an optional Bearer token via `OPENVERSE_API_KEY` can be supplied for higher throughput.

### How does adaptive rate limiting protect against HTTP 429 errors?
The internal `AdaptiveRateLimiter` parses rate limit headers (`X-Ratelimit-Remaining`, `Retry-After`) across all providers. If remaining quota drops to 1, it inserts a proactive pacing pause. If HTTP 429 occurs, it automatically applies exponential backoff with jitter and retries up to 3 times before raising `RateLimitExceededError`.

### Are network calls asynchronous?
Yes. All clients support non-blocking asynchronous requests via `await client.asearch(...)` powered by `httpx`. In addition, `await ClientFactory.asearch_all(...)` executes concurrent queries across multiple providers in parallel using `asyncio.gather`. Synchronous `client.search(...)` remains fully supported.

### How does the CLI handle missing API keys?
The CLI checks for the `--api-key` flag first. If omitted, it falls back to checking the matching environment variable (`<PROVIDER>_API_KEY`). If neither is present for a provider requiring authentication, the command terminates with an explicit authentication error message.
