# AGENTS.md

## Project

- `stock-fetcher` (v0.4.0): Python library + Typer CLI (`stock-fetcher`) + FastMCP stdio server for copyright-free image search across six providers (Pexels, Pixabay, Unsplash, Flickr, Wikimedia Commons, Openverse).
- Source in `src/stock_fetcher/` (src layout, package `stock_fetcher`): `base.py`, `factory.py`, `clients/`, `cli/main.py`, `mcp/server.py`, `cache.py`, `pagination.py`, `rate_limit.py`, `models.py`, `exceptions.py`. Entry points: `stock_fetcher` -> `stock_fetcher.cli.main:app`, `python -m stock_fetcher.mcp.server`.
- `CONTRIBUTING.md` has commit/branch/PR rules; `README.md` + `docs/*.md` are user docs; `site/` is a checked-in static GitHub Pages site (copies of docs as HTML); `Formula/` is an in-repo Homebrew stub pinned to v0.2.0 (real tap is external).

## Setup

- Python 3.10+ is required by package metadata. CI tests 3.10–3.12, including clean wheel checks for the base SDK, CLI, and MCP. Ruff uses `target-version = "py310"`. No typechecker configured.
- `python3 -m venv .venv`, `pip install -e ".[dev,all]"`, `pre-commit install`. Base package needs `requests`, `httpx`, `pydantic>=2`, `beautifulsoup4`, and `protego` for Pexels crawler rules. Extras: `[cli]` typer+rich, `[mcp]` mcp, `[all]`, `[dev]` pre-commit+ruff+vcrpy. CLI `stock-fetcher` needs `[cli]`; MCP server needs `[mcp]`.
- `make install-dev` installs `.[dev,all]` and the pre-commit hook in the active virtual environment or the checkout's `.venv`. Make uses the same environment for development tools without shell activation.

## Commands (exact)

- `make check` = `lint` + `format-check` + `test` + `validate-links`. CI order: `ruff check .`, `ruff format --check .`, `python -m build`, `python -m unittest discover -s tests -v`, markdown link check.
- `make lint` (`ruff check .`), `make lint-fix`, `make format`, `make format-check`, `make test`, `make validate-links`, `make build`, `make clean`. `PYTHON ?= python3`.
- `make test` = `PYTHONPATH=src python3 -m unittest discover -s tests -v`. CI runs `python -m unittest discover -s tests -v` against the installed package instead.
- `make build` installs the `build` frontend in the selected virtual environment and builds the sdist and wheel there. `make clean` removes `build/ dist/ *.egg-info .pytest_cache .ruff_cache __pycache__`.
- `make validate-links` scans every `*.md` (incl. `docs/`, `site/`, `.github/`) for broken relative links; strips fenced + inline code first. Keep any markdown links you add valid.
- Focused tests: `PYTHONPATH=src python3 -m unittest discover -s tests -p "test_cache.py"` (single file); add `-k test_cache_key_generation` (single test, substring); `tests/` has no `__init__.py`.
- Pre-commit `pre-commit run -a`. Hooks: trailing-whitespace, end-of-file-fixer, check-yaml, check-added-large-files (2000KB), ruff `--fix`, ruff-format. NOTE pre-commit pins ruff v0.1.6 while `make lint`/CI use whatever ruff `[dev]` installs.

## Lint / format / style

- Ruff (`pyproject.toml`): line-length 88 but `E501` ignored; `select = ["E","F","I"]`; `target-version = "py310"`; per-file-ignore `"tests/*" = ["E402"]` (tests reorder imports after `sys.path` insertion). Format with `ruff format`. `.editorconfig` (4-space py, 2-space other, LF, final newline; `*.md` no trim trailing ws) + `.gitattributes` (LF; `*.md text diff=markdown`; `export-ignore` `.github/` `.gitignore` `.gitattributes`). `.markdownlint.json`. No `opencode.json`, no `AGENTS/CLAUDE` prior instructions.

## Tests (quirks)

- **stdlib `unittest`, not pytest.** `unittest.IsolatedAsyncioTestCase` for async; no pytest fixtures. Most test modules `sys.path.insert(0, <repo>/src)` (or `..`,`"src"`); `test_cache.py` does not, relying on installed package or `PYTHONPATH=src`. Several modules (e.g. `tests/test_security.py`, `tests/test_async.py`, `tests/test_extended_providers.py`) shim missing optional deps with `sys.modules[m]=MagicMock()`, but still install `.[dev,all]`. `tests/*` E402 allowed.
- **Offline VCR**: `tests/test_e2e_vcr.py` + `tests/fixtures/vcr_cassettes/*.yaml` for all six providers; `vcr.VCR(record_mode="none", serializer="yaml", decode_compressed_response=True)`. No network; do not re-record cassettes; no real API keys needed. `tests/test_e2e_cli.py` uses Typer `CliRunner`, `unittest.mock.patch`/`MagicMock`, mocks `requests.get`, `stock_fetcher.cli.main._validate_safe_public_host`, `ClientFactory.asearch_all`, provider `.search`. Provider tests mock `httpx.Client.get`, `httpx.AsyncClient.get`, `httpx.Client.request`.
- `tests/test_security.py` locks in security invariants (SSRF, path traversal, `.jpg`, 0o600, cache dir 0o700, credential masking, cursor caps). Don't regress.

## Architecture notes (non-obvious)

- `StockImage` (Pydantic v2): fields `id, source, url_page, url_original, url_thumb, title, author, width, height, extra`. Attribute + `__getitem__` + `.get()`; `__getitem__("url")` maps to `url_page`; `to_dict()`. Everything returns `List[StockImage]`.
- `BaseFetcher` defines the sync and async search interface. `ProviderClient` supplies the shared validation, pagination, credential snapshot, and cache lifecycle through `fetch_page`/`afetch_page`. `HTTPProviderClient` adds the HTTP retry template and requires `build_request`/`parse_response`. Core classes declare name, authentication, and access mode in one place. Third-party classes use the `stock_fetcher.providers` entry-point group or `ClientFactory.register`, and the SDK, CLI, and MCP read the same metadata. See [provider plugins](docs/provider_plugins.md).
- `ClientFactory.get(provider, api_key="", cache=None)` passes the key to the selected client. `PexelsClient` resolves `PEXELS_API_KEY` when no explicit key is supplied. `ClientFactory.asearch_all(...)` and the CLI/MCP also resolve provider environment variables. Providers are case-insensitive; unknown -> `ProviderNotFoundError`.
- Provider auth: **Pixabay/Unsplash require api_key** (`AuthenticationError` if empty); Pixabay `key=`, Unsplash `client_id=`. Pexels uses the REST API with an `Authorization` header when it has a key. Otherwise it delegates photos to `PexelsWebClient`, which checks `robots.txt` before loading search HTML. The web client's separate SDK methods return `PexelsVideo` for video searches. **Flickr + Wikimedia need no key**; **Openverse optional `OPENVERSE_API_KEY`** Bearer. CLI single-provider precedence is explicit `--api-key`, provider environment variable, then `STOCK_FETCHER_API_KEY`.
- **Multi-provider search**: `ClientFactory.asearch_all_detailed` uses `asyncio.gather` and returns a `ProviderSearchOutcome` per requested provider, without raw exception text. `asearch_all` preserves the legacy mapping of provider names to nonempty image lists. Both default to limit 5 and use provider environment keys when no explicit key is provided. CLI `find` and `search all` use the detailed API, send diagnostics to stderr, and exit 1 if no provider completes.
- Provider quirks: Pexels `max_limit=80`; Pixabay `max_limit=100`, `image_type=photo`; Unsplash `max_limit=30`, `order_by=relevant`; Flickr HTML scraper `license=4,5,6,9,10`, `_b.jpg` hi-res rewrite, `staticflickr.com`, `max_limit=50`, UA `Mozilla/5.0 (compatible; StockFetcher/0.3.0)`; Wikimedia `generator=search`, `gsrnamespace=6`, `gsroffset`, `File:` strip, `extmetadata`, `_strip_html`, `formatversion=2`, `iiurlwidth=400`, `max_limit=100`; Openverse `results`, `_get_headers`, `max_limit=100`, `/v1/images/`.
- Exceptions: `StockFetcherError`; `APIConnectionError`; `AuthenticationError`; `ProviderNotFoundError`; `RateLimitExceededError(APIConnectionError, retry_after, provider)`.
- **Caching**: `BaseCache`, `MemoryCache`, `DiskCache`, `CacheConfig`, `get_cache_instance`. The shared search hooks use a versioned hash of the provider, cleaned case-sensitive query, normalized limit, effective page or Wikimedia offset, and applicable credential scope. Legacy search entries are ignored. `parse_cache_control_ttl` returns remaining `max-age` after `Age`, `0` to skip writing, or `None` to use the default. Direct backend `set(ttl<=0|None)` still selects `default_ttl`. `DiskCache` default `~/.cache/stock-fetcher`, 0o700 dir / 0o600 files, atomic `os.replace`. CLI `search` defaults to an invocation-local `MemoryCache(default_ttl=3600)`.
- **Pagination**: The generic `normalize_pagination` handles cursor > offset > page. `_normalize_search_pagination` shares provider-specific limits and position semantics between requests and SDK metadata. Page providers derive a logical offset from the effective limit and page. Wikimedia preserves its effective `gsroffset` and derives the metadata page from it. `encode_cursor`/`decode_cursor` use URL-safe base64 `{"page","offset"}` and accept legacy `"2"`/`"p4"` strings. Invalid cursors and tokens longer than 1024 characters fall back to `(1,0)`. A full result window produces the next cursor, and a short or empty window has `has_more=False`.
- **Rate limiting**: `AdaptiveRateLimiter`, shared **`default_rate_limiter`** global (all clients share state unless you inject one; tests should construct fresh `AdaptiveRateLimiter`). Retries **429 + 503** up to `max_retries=3`, exp backoff `base*2^n + jitter`, `Retry-After`, `max_delay=30`, proactive pacing `remaining<=1`, header variants (`X-Ratelimit-*`, `RateLimit-*`, `Retry-After`, epoch reset), raises `RateLimitExceededError`. Credential masking on error.
- **HTTP**: `httpx` (sync `httpx.Client`, async `httpx.AsyncClient`, 30s timeout) for provider APIs; `requests` ONLY for CLI `download` streaming. Sync `search` uses `httpx.Client`; `asearch` uses `httpx.AsyncClient`.

## Security invariants (preserve; enforced by tests)

- Never commit API keys; `.env` ignored; don't log raw credentials. `BaseFetcher._mask_error` masks the raw and percent-encoded credential and common authentication parameters. The shared HTTP template masks errors using the request-scoped credential. `mcp.server` also masks credentials from tool errors.
- `sanitize_search_params`: reject empty, strip NUL, cap 500 chars, clamp `1..max_limit` (invalid->15). MCP `search_images` clamps `1..30`. `decode_cursor` caps length 1024.
- CLI `download` accepts only HTTP/HTTPS. `_validate_safe_public_host` blocks private, loopback, link-local, reserved, multicast, and unspecified destinations and revalidates the host before each request. Redirects share a budget of five requests and responses are always closed. `_download_single_image` checks the resolved destination against the output directory, sanitizes the basename and extension, caps declared and streamed size at 50 MiB, and uses a private temporary file in the output directory. The target name is replaced atomically only after success. Failed downloads clean up the temporary file and preserve any existing target. Request timeout is 30 seconds.

## CLI (`src/stock_fetcher/cli/main.py`, requires `[cli]`)

- `stock-fetcher search PROVIDER TERM [--limit N --page N --cursor C --api-key K -f table|json|csv|urls --download -o DIR --no-cache]`; PROVIDER `all` = concurrent `asearch_all`. `find TERM` = `search all`. `download URL [-o DIR -n NAME]`. `providers`, `keys`, `version`. `search --limit` 1-100, `--page` >=1; `find --limit` unbounded at CLI (library clamps 1..max_limit). JSON=`to_dict`, CSV header `id,source,url_page,url_original,title`, `urls`=`url_original` or `url_page`. Errors -> stderr + exit 1 (`StockFetcherError`, `AuthenticationError`, `ProviderNotFoundError`, `ValueError`).
- CLI key resolution `_resolve_api_key`: explicit `--api-key` > `<PROVIDER>_API_KEY` > `STOCK_FETCHER_API_KEY`. CLI extra missing -> exit 1 with `pip install 'stock-fetcher[cli]'`.
- `tests/test_e2e_cli.py` needs `typer`+`rich` (+`mcp` optional). `_resolve_api_key`/`_download_single_image`/`_validate_safe_public_host` are patch targets.

## MCP (`src/stock_fetcher/mcp/server.py`, requires `[mcp]`)

- `python -m stock_fetcher.mcp.server`; FastMCP `"stock_fetcher"`. Single tool `search_images(provider, term, limit=5, page=1, cursor="", api_key="") -> str`. `limit` 1-30. `api_key` or `<PROVIDER>_API_KEY`. `ProviderNotFoundError`/`StockFetcherError` -> error string; `mcp` missing -> no-op `tool()`, `mcp=None`, `__main__` exits 1. `python -m stock_fetcher.mcp.server` docs in `docs/mcp_manual.md`.

## Docs & releases

- Update `README.md` + `docs/*.md` when CLI flags or MCP schemas change; new public classes/methods need docstrings + type annotations. `docs/cli_manual.md`, `docs/mcp_manual.md`, `docs/api_keys_guide.md`. Keep `make validate-links` green. Reusable `.github/workflows/well-document-gate.yml` (not called by `ci.yml` in-repo): README/LICENSE/CONTRIBUTING/SECURITY/ROADMAP present, no anti-slop buzzwords + no em-dash in README, links valid.
- `site/` checked-in static site deployed verbatim by `pages.yml` on `site/**`; no in-repo generator; `docs/` edits don't auto-update `site/*.html`. **Do not hand-edit version numbers.** Release-please (Conventional Commits, `main`): `release-please-config.json`, `.release-please-manifest.json`, auto-updates `pyproject.toml`, `src/stock_fetcher/__init__.py` `__version__`, `CHANGELOG.md`, `site/index.html` (`x-release-please-start-version`, currently 0.4.0). `cd.yml` publishes PyPI on release. Don't hand-edit `CHANGELOG.md`.
- **Conventional Commits**; branch prefixes `feat/ fix/ docs/ refactor/ chore/`. CI `ci.yml` runs on `main` PRs/pushes. `CONTRIBUTING.md` details. Security issues -> private advisory per `SECURITY.md`, not public issues.
