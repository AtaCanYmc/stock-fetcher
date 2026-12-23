[Documentation index](README.md) | [Project README](../README.md)

# Public API and Compatibility

This guide defines the interfaces covered by the v1.0 readiness checks. The stability policy applies starting with the v1.0 release. Integrations can use the interfaces below in the current package.

## Python SDK

Import public names from `stock_fetcher`. Python 3.10 or newer is required. The wheel includes type annotations for consuming projects.

| Interface | Use |
| --- | --- |
| `ClientFactory.get(provider, api_key="", cache=None)` | Create a `BaseFetcher` for a case-insensitive provider name. `provider_names()` lists built-ins and plugins, and `provider_type(name)` resolves a provider class. |
| `client.search(term, limit=15, page=1, cursor=None)` and `await client.asearch(...)` | Return `list[StockImage]`. An empty list means the search completed without matches. An empty or whitespace-only term, including a term containing only whitespace and NULs, raises `ValueError`. |
| `client.search_paginated(...)` and `await client.asearch_paginated(...)` | Return `PaginatedResult` with `items` and `pagination`. See [cursor behavior](#cursor-behavior). |
| `await ClientFactory.asearch_all_detailed(...)` | Return an ordered mapping from normalized provider name to `ProviderSearchOutcome`. Each outcome has `status` (`ProviderSearchStatus`) and `images`. Repeated names share a request. `providers=None` selects all providers, `providers=[]` selects none, and a blank term raises `ValueError`. |
| `await ClientFactory.asearch_all(...)` | Compatibility wrapper returning only providers with images as `dict[str, list[StockImage]]`. A blank term returns `{}`. Both `None` and an empty provider list select all providers. |
| Built-in clients, `MemoryCache`, `DiskCache`, `CacheConfig`, `AdaptiveRateLimiter`, and `RateLimitInfo` | Instantiate directly or pass a cache or rate limiter to a provider client that accepts it. `client.rate_limit_info` is `None` until quota information is available. |
| Provider plugin interfaces | Extend `ProviderClient` or `HTTPProviderClient`, use `SearchRequest`, `SearchPage`, and `ProviderAuth`, and expose a `stock_fetcher.providers` entry point or call `ClientFactory.register()`. [Plugin contract](provider_plugins.md) |

Catch `StockFetcherError` when an operation fails. Use its documented subclasses to distinguish missing or rejected credentials (`MissingCredentialsError`, `AuthenticationError`), unknown or invalid plugins (`ProviderNotFoundError`, `ProviderPluginError`), blocking (`WebSearchBlockedError`), and HTTP or quota failures (`APIConnectionError`, `RateLimitExceededError`). Error messages may change. Detailed multi-provider outcomes provide status codes without exception messages. [Provider authentication and access](api_keys_guide.md)

`PexelsWebClient.search_videos()` and `asearch_videos()` return `list[PexelsVideo]`. Image search via SDK, CLI, and MCP returns images. [Pexels web search examples](python_sdk.md#keyless-web-search)

## StockImage compatibility

Use attributes such as `image.url_page` and `image.license` in typed Python code. `image.to_dict()` returns a plain dictionary with the canonical field names.

- `id`, `source`, `url_page`, and `url_original` are strings. `url_thumb`, `title`, `author`, `license`, `license_url`, and `attribution` are strings or `None`. `width` and `height` are integers or `None`. `extra` is a dictionary with provider-specific contents.
- `image["field"]` and `image.get("field", default)` remain supported for model fields. For a missing key such as `"views"`, subscript access raises `KeyError` and `.get()` returns the supplied default. For a known field whose value is `None`, both return `None` even when a default is supplied. Provider-specific keys are available through `image.extra`. The compatibility guarantee covers model fields and the `url` alias.
- `image["url"]` and `image.get("url")` remain supported as aliases for `image.url_page`, the source page. Use `image.url_original` for the direct image URL. Serialized output uses `url_page` and `url_original`.

The dictionary-style methods and the `url` alias are supported in v1.0, with no removal scheduled. If deprecation is introduced later, release notes will announce it and a minor release will provide a `DeprecationWarning` and migration instructions before any removal in a subsequent major release. Consumers can migrate now by replacing `image["url"]` with `image.url_page`, using attributes for known fields, and calling `image.to_dict()` when passing a mapping to another library.

## Cursor behavior

- Treat cursors as opaque and reuse the provider, search term, access mode, and limit from the original query. `encode_cursor(page, offset=0)`, `decode_cursor(cursor)`, and `normalize_pagination(...)` are available for integrations that need explicit pagination primitives.
- A nonempty cursor overrides the page. With `normalize_pagination`, the order is cursor, explicit offset, then page. `None` and `""` mean no cursor. Malformed tokens and tokens longer than 1,024 characters after trimming fall back to page 1, offset 0. Legacy page tokens such as `"2"` and `"p2"` are accepted.
- Providers clamp the effective limit. Page-based providers use the cursor's page and derive the offset from the effective limit. Wikimedia uses the cursor's nonzero offset and derives its effective page. With only a page and no offset, the offset is `(page - 1) * limit` using the effective limit.
- SDK metadata contains `page`, `offset`, `limit`, `count`, `has_more`, `next_cursor`, and `prev_cursor`. A full window sets `has_more` and supplies `next_cursor`, even if the next request returns no results. A short or empty window omits the next cursor. `prev_cursor` is `None` at the beginning.
- Cursors describe a request position. Provider content and ordering can change between requests. CLI and MCP accept cursors as inputs. They return image records, so use the SDK pagination wrappers to obtain next and previous cursors.

## CLI and MCP

For automation, use the [CLI machine-readable output](cli_manual.md#machine-readable-output) or the [MCP stdio tool schema](mcp_manual.md#tool-definitions). Both use the canonical `StockImage` fields. The CLI emits an array, CSV, or URL lines on stdout. MCP carries a JSON string in a text content item on success. See the [MCP response and error formats](mcp_manual.md#response--error-formats) for result parsing.

## Stability and release criteria

From v1.0, the documented SDK functions, canonical fields, cursor semantics, CLI output formats and statuses, and MCP tool arguments and result shapes follow semantic versioning. Consumers should accept additional JSON fields and outcome statuses introduced in minor releases. Upstream availability, provider-specific `extra` contents, and human-facing text can change. CSV column names and order are part of the machine-readable interface.

Before marking the interfaces stable, CI must pass type checking, clean wheel and source installs, installed SDK, CLI and MCP tests, offline provider regressions, and release artifact validation on the Python 3.10–3.12 matrix. The publication workflow verifies the tagged artifacts again and uploads that verified pair. [Release verification](../CONTRIBUTING.md#release-verification)
