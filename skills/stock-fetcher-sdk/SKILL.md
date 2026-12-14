---
name: stock-fetcher-sdk
description: >-
  Guides using the stock-fetcher Python SDK: ClientFactory, sync/async search,
  asearch_all_detailed outcomes, StockImage license/attribution metadata,
  MemoryCache/DiskCache, deterministic cursor pagination, credential-scoped
  AdaptiveRateLimiter, and keyless web fallbacks. Use when writing or debugging
  Python code that imports stock_fetcher.
---

# stock-fetcher Python SDK

Use this skill when integrating or debugging `stock_fetcher` in Python (3.10+).
For the complete 6-provider table (limits, env vars, keyless routes, licenses), read [provider-matrix.md](references/provider-matrix.md).

## Core Workflows

### 1. Single-Provider Search (Sync & Async)

```python
from stock_fetcher import ClientFactory

client = ClientFactory.get("unsplash")  # uses UNSPLASH_API_KEY or keyless web fallback
images = client.search("aurora borealis", limit=5, page=1)
for img in images:
    print(img.id, img.url_original, img.license, img.license_url, img.attribution)
```

- Every provider returns `List[StockImage]` (Pydantic v2).
- `StockImage` supports attributes (`img.url_original`), subscript (`img["url"]` -> `url_page`), `.get()`, and `.to_dict()`.
- Always inspect `img.license`, `img.license_url`, and `img.attribution` (and `img.extra`) rather than assuming images are copyright-free (for example, Openverse returns `by-nc-nd` results).

### 2. Concurrent Multi-Provider Search with Status Reporting

Prefer `ClientFactory.asearch_all_detailed(...)` over `asearch_all(...)` when callers need per-provider diagnostics:

```python
import asyncio
from stock_fetcher import ClientFactory, ProviderSearchStatus


async def fetch():
    outcomes = await ClientFactory.asearch_all_detailed(
        "aurora borealis",
        providers=["wikimedia", "openverse", "unsplash", "pexels"],
        limit=5,
    )
    for name, outcome in outcomes.items():
        if outcome.status is ProviderSearchStatus.SUCCESS:
            print(name, len(outcome.images))
        else:
            print(name, outcome.status.value)


asyncio.run(fetch())
```

### 3. Caching, Pagination, and Rate Limiting

- **Caching**: Pass `MemoryCache(default_ttl=3600)` or `DiskCache(default_ttl=3600)` (default `~/.cache/stock-fetcher`, `0o700` dir / `0o600` files). Cache writes honor `Cache-Control` (`no-store`, `no-cache`, `max-age` minus `Age`) and scope keys by provider, query, limit, page/offset, and credential hash.
- **Pagination**: Use `search_paginated` / `asearch_paginated` and pass `result.pagination.next_cursor` to the next call (reusing the same provider, query, and limit).
- **Rate Limiting**: `AdaptiveRateLimiter` scopes quota state by provider + SHA-256 credential prefix, parses both numeric seconds and HTTP-date `Retry-After` headers, and accounts for elapsed time before pacing. Construct a fresh `AdaptiveRateLimiter()` in tests instead of mutating `default_rate_limiter`.

### 4. Keyless Web Fallbacks & Offline HTML Parsing

When no API key is configured, `PexelsClient`, `PixabayClient`, and `UnsplashClient` delegate to `PexelsWebClient`, `PixabayWebClient`, and `UnsplashWebClient` (all check `robots.txt` via `Protego` and raise `WebSearchBlockedError` if disallowed or Cloudflare-challenged). When an API key IS configured, they use the REST API exclusively and never fall back on `401`/`403`.

Offline HTML parsing:

```python
from pathlib import Path
from stock_fetcher import PexelsWebClient, PixabayWebClient, UnsplashWebClient

photos = UnsplashWebClient.parse_images(
    Path("unsplash.html").read_text(encoding="utf-8")
)
videos = PexelsWebClient.parse_videos(
    Path("pexels_videos.html").read_text(encoding="utf-8")
)
```

## Verification

```bash
PYTHONPATH=src .venv/bin/python -c 'from stock_fetcher import ClientFactory; print(ClientFactory.provider_names())'
```
