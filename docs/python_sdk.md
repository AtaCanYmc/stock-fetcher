[Documentation index](README.md) | [Project README](../README.md)

# stock-fetcher Python SDK Guide

Search one provider or several from Python, cache the results, follow pagination, and handle failures. For exact signatures and compatibility guarantees, see the [public API reference](public_api.md).

---

## Table of Contents

- [Installation](#installation)
- [Search one provider](#search-one-provider)
- [Read a result](#read-a-result)
- [Search several providers](#search-several-providers)
- [Response caching](#response-caching)
- [Pagination and cursors](#pagination-and-cursors)
- [Rate limiting and retries](#rate-limiting-and-retries)
- [Keyless web search](#keyless-web-search)
- [Error handling](#error-handling)

---

## Installation

The base package contains the SDK and requires Python 3.10 or later.

```bash
python -m pip install stock-fetcher
```

---

## Search one provider

`ClientFactory.get` returns a client for a case-insensitive provider name. Every client has the same `search` and `asearch` methods. Openverse needs no key, so this example runs as is.

```python
from stock_fetcher import ClientFactory

client = ClientFactory.get("openverse")

for image in client.search("alpine mountains", limit=3):
    print(image.title, image.author, image.license)
    print(image.url_original)
```

Pass a credential with `api_key` for the providers that use one. See the [API keys guide](api_keys_guide.md) for how to get each key.

```python
import os
from stock_fetcher import ClientFactory

client = ClientFactory.get("pixabay", api_key=os.environ["PIXABAY_API_KEY"])
images = client.search("alpine mountains", limit=3)
```

---

## Read a result

Searches return a list of `StockImage` models. An empty list means the search completed without matches.

| Field | Type | Meaning |
| :--- | :--- | :--- |
| `id`, `source` | `str` | Provider's image ID and the provider name |
| `url_page` | `str` | Source page to open and check |
| `url_original` | `str` | Best direct image URL the provider exposes |
| `url_thumb` | `str` or `None` | Preview image |
| `title`, `author` | `str` or `None` | Title and creator |
| `width`, `height` | `int` or `None` | Pixel dimensions |
| `license`, `license_url` | `str` or `None` | License name and link |
| `attribution` | `str` or `None` | Credit text from the provider |
| `extra` | `dict` | Provider-specific values |

`None` in a license field means the provider did not supply it. It does not mean the image is free of restrictions. Open `url_page` to check. Use `image.to_dict()` when another library needs a mapping.

Wikimedia Commons results are ordered by MediaWiki search rank (`index`) and include the file type in `extra["mime"]`. Flickr results include `license`, `license_url`, `author`, and `attribution` when embedded in the search page, and leave them `None` when omitted.

---

## Search several providers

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

## Response caching

Attach a cache backend to avoid repeating the same upstream request:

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

## Pagination and cursors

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

## Rate limiting and retries

Clients read the quota headers a provider returns, such as `X-Ratelimit-Remaining` and `Retry-After`.

- **Pacing**: when one request or fewer remains in the window, the client waits before sending the next one.
- **Retries**: HTTP 429 and 503 responses are retried up to three times. Providers can also retry provider-specific transient responses (for example, Wikimedia Commons retries HTTP 200 `cirrussearch-too-busy-error` responses). The client honors `Retry-After` in seconds or as an HTTP date, and otherwise backs off exponentially with jitter.
- **Isolation**: quota state is kept per provider and per credential. Credentials are hashed before they are used as a state key.

After the last retry the client raises `RateLimitExceededError`, which carries `retry_after` and `provider`.

---

## Keyless web search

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

---

## Error handling

Every exception inherits from `StockFetcherError`.

| Exception | Parent | Raised when |
| :--- | :--- | :--- |
| `AuthenticationError` | `StockFetcherError` | The provider rejects a credential |
| `MissingCredentialsError` | `AuthenticationError` | A required credential is not configured |
| `APIConnectionError` | `StockFetcherError` | A request fails or times out |
| `RateLimitExceededError` | `APIConnectionError` | Retries are exhausted after rate limiting |
| `WebSearchBlockedError` | `APIConnectionError` | Crawler rules or an anti-bot challenge block web search |
| `ProviderNotFoundError` | `StockFetcherError` | The provider name is unknown |
| `ProviderPluginError` | `StockFetcherError` | An installed plugin is invalid or conflicts by name |

Catch subclasses before their parents.

```python
from stock_fetcher import (
    APIConnectionError,
    AuthenticationError,
    ClientFactory,
    RateLimitExceededError,
    StockFetcherError,
)

try:
    images = ClientFactory.get("wikimedia").search("forest", limit=5)
except AuthenticationError:
    print("Check the API key.")
except RateLimitExceededError as err:
    print(f"Rate limited by {err.provider}. Retry after {err.retry_after} seconds.")
except APIConnectionError as err:
    print(f"Request failed: {err}")
except StockFetcherError as err:
    print(f"Search failed: {err}")
```

An empty search term raises `ValueError` before any request is sent.
