# Project Roadmap

`stock-fetcher` v0.4.0 ships a Python SDK, CLI, and MCP stdio server backed by six providers. Earlier releases added async search and caching in v0.3.0, then Wikimedia, Openverse, cursor pagination, and adaptive retries in v0.4.0. The test suite covers all six providers with offline VCR cassettes, exercises CLI commands with Typer's runner, and checks MCP tool calls both directly and over stdio from an installed wheel.

## Next maintenance cycle

- [x] **Restore MCP startup after a fresh install.**
  - [x] Constrain the SDK to `mcp>=1.27,<2` in both `[mcp]` and `[all]`. [Package metadata](pyproject.toml).
  - [x] Add an offline CI test that installs each extra from the wheel, initializes the server over stdio, discovers `search_images`, and checks the empty-query response. [CI workflow](.github/workflows/ci.yml), [stdio test](tests/mcp_stdio_smoke.py).
  - [x] Verify both wheel extras locally on Python 3.10, 3.11, and 3.12. Verify the MCP 1.27.0 minimum on Python 3.12 and pass all 55 tests in `make check`.
- [x] **Honor cache lifetimes.**
  - [x] Skip writes for `no-store`, `no-cache`, invalid or repeated `max-age`, and zero remaining freshness. Use the backend default when no supported lifetime directive is present. [Cache policy](src/stock_fetcher/cache.py), [shared write path](src/stock_fetcher/base.py).
  - [x] Scope entries by the effective page or Wikimedia offset and applicable credentials. Treat old disk keys as misses and keep raw credentials out of persisted keys. [Wikimedia client](src/stock_fetcher/clients/wikimedia.py), [cache documentation](README.md#response-caching).
  - [x] Verify both cache backends with sync and async searches, expiration boundaries, legacy disk entries, and credential changes during a request. [Cache tests](tests/test_cache.py).
- [x] **Align pagination with the provider request.** Share the effective limit and position between provider requests and SDK metadata. Preserve Wikimedia offsets and legacy cursor formats, and stop emitting next cursors for short or empty result windows. Verify sync and async behavior across all six providers. [SDK wrappers](src/stock_fetcher/base.py), [pagination tests](tests/test_pagination_and_ratelimit.py), [pagination documentation](README.md#deterministic-pagination--cursors).
- [x] **Expose multi-provider search outcomes.** `asearch_all_detailed` returns a status and images per provider. `find` and `search all` keep results on stdout, report provider diagnostics on stderr, and fail when every provider fails. Offline tests cover partial success, empty success, total failure, and blocked Pexels web search. [Client factory](src/stock_fetcher/factory.py), [CLI manual](docs/cli_manual.md#find-command), [outcome tests](tests/test_search_outcomes.py).
- [x] **Make downloads resilient to interruption.** Stage downloads beside the destination, close every HTTP response, and replace the target filename atomically on success. Failed transfers preserve any existing destination and remove their temporary files. [CLI download documentation](docs/cli_manual.md#download-command), [download regression tests](tests/test_downloads.py).
- [x] **Align Python support and exercise installed entry points.** Set the package minimum to Python 3.10. Verify the base SDK, CLI, and MCP from clean wheel installations in the Python 3.10–3.12 CI matrix. [Package metadata](pyproject.toml), [CI matrix](.github/workflows/ci.yml).

## Next feature cycle

- [x] **Share a provider template and support installed plugins.** Built-ins and third-party providers share the search lifecycle. SDK, CLI, and MCP recognize installed provider entry points. [Provider plugin guide](docs/provider_plugins.md), [plugin tests](tests/test_provider_plugins.py).
- [x] **Implement the Pexels web scraper and keyless fallback.** Parse photo and video search HTML, expose video listings separately in the SDK, and verify sync and async routing with offline tests. [Pexels web client](src/stock_fetcher/clients/pexels_web.py), [web search docs](README.md#keyless-web-search-fallback-unsplash-pixabay-pexels), [tests](tests/test_pexels_web.py).
- [x] **Verify live keyless Pexels results when an approved search route is available.** Switched `PexelsWebClient` from the disallowed `?q=` route to Pexels's `robots.txt`-permitted `/search/<term>/` and `/search/videos/<term>/` path routes, verified live keyless photo and video results, and kept `robots.txt` (`page=21..25`, wildcard rules) and Cloudflare challenge enforcement in place. [Pexels crawler rules](https://www.pexels.com/robots.txt), [Pexels Terms of Service](https://www.pexels.com/terms-of-service/).
- [ ] **Surface license and attribution metadata.** Replace the blanket “copyright-free” wording in the README, MCP manual, tool description, and site. The Openverse cassette contains `by-nc-nd` results, and the MCP tool currently renders IDs and direct URLs. Define optional normalized fields for the license, its source URL, and attribution, preserve provider-specific `extra` data, and surface the fields in an opt-in CLI output and a structured MCP response. [README](README.md), [MCP manual](docs/mcp_manual.md), [site copy](site/llms.txt), [Openverse cassette](tests/fixtures/vcr_cassettes/openverse_search.yaml), [MCP tool](src/stock_fetcher/mcp/server.py).
- [ ] **Keep quota state relevant to the request.** Rate-limit state is shared per provider, and `Retry-After` is read as a number. Define quota scope across credentials, account for elapsed time before pacing, and cover both seconds and date forms in sync and async tests. Reuse the shared error-masking path across providers before exposing new diagnostics. [Rate limiter](src/stock_fetcher/rate_limit.py), [shared error masking](src/stock_fetcher/base.py).
- [ ] **Migrate to the MCP v2 server API.** Check the published tool schema and response behavior with the installed-wheel stdio test. [MCP server](src/stock_fetcher/mcp/server.py), [stdio test](tests/mcp_stdio_smoke.py).

## v1.0 readiness

- [ ] Document the supported SDK interfaces, cursor behavior, machine-readable CLI output, and MCP schema. Include the compatibility policy for `StockImage` dictionary-style access and a migration path for any planned deprecation.
- [ ] Introduce type checking at the model and public API boundaries, then expand it across provider implementations as their contracts settle.
- [ ] Require the installed-package checks, offline provider regressions, and release artifact checks to pass before declaring the public interfaces stable.
