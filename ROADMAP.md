# Roadmap

This page lists what is planned for `stock-fetcher`, in priority order. It has no dates. Items move when they are ready, and anything can change until it ships. For what has already been released, read the [changelog](CHANGELOG.md).

**Where the project is now:** six providers work through the Python SDK, CLI, and MCP server. The interfaces planned for v1.0 are [documented](docs/public_api.md), and CI tests the built packages before each release.

## Next: provider reliability

These are known problems in the current code. Fix them before v1.0.

- [x] **Retry Wikimedia when search is busy.** Wikimedia reports `cirrussearch-too-busy-error` with HTTP 200, so the retry logic, which looks for 429 and 503, never runs and the search fails at once. *Done when* the client retries this error with the existing backoff, in sync and async searches, with offline tests. [Client](src/stock_fetcher/clients/wikimedia.py), [rate limiter](src/stock_fetcher/rate_limit.py)
- [x] **Return Wikimedia results in relevance order.** Each result carries a search rank in `index`, which the client ignores. *Done when* results are sorted by that rank.
- [x] **Fill in the Wikimedia file type.** `extra["mime"]` is always `None` because the request does not ask for it. *Done when* the field holds the file type.
- [x] **Report what is known about Flickr licenses.** Searches are filtered to selected Creative Commons licenses, but results leave `license`, `license_url`, and `author` empty. *Done when* results include these details where the search page exposes them, or the docs state plainly that they cannot be read from it. [Client](src/stock_fetcher/clients/flickr.py)
- [x] **Send the real version in the user agent.** The Wikimedia, Openverse, and Flickr clients still identify themselves as version 0.3.0. *Done when* they use the package version.

## Then: v1.0

v1.0 starts the [stability policy](docs/public_api.md#stability-and-release-criteria) for the SDK, CLI output, and MCP tool.

- [x] Document the supported interfaces, cursor behavior, CLI output, and MCP schema.
- [x] Test clean installs of the built wheel and source package on every supported Python version.
- [x] Block releases that fail those tests.
- [ ] Extend strict type checking to the cache, rate limiter, CLI, Flickr client, and web search clients. [Current coverage](pyproject.toml)
- [ ] Add Python 3.13 and 3.14 to the [CI matrix](.github/workflows/ci.yml), which stops at 3.12.
- [ ] Publish a release candidate, pass the required checks, and declare the interfaces stable.

## Repository upkeep

- [ ] Repair or remove the [owner auto-merge workflow](.github/workflows/owner-auto-merge.yml). It fails at startup, and auto-merge is turned off for the repository.
- [ ] Remove the [in-repository Homebrew formula](Formula/), or update it. It is pinned to v0.2.0, while the published tap is current.
- [ ] Record a source and license for each photo in `site/assets/gallery/`, or delete them. The site does not use them.

## Under consideration

These need a design or a clear use case first. Open an [issue](https://github.com/AtaCanYmc/stock-fetcher/issues) if one matters to you.

- **Search every provider from MCP.** `search_images` takes one provider per call, while the SDK and CLI can search all of them.
- **Return cursors from the CLI and MCP.** Both accept a cursor, but only the SDK returns the next one.
- **Filter by license.** Let a search ask for images that allow commercial use or changes. Providers describe licenses differently, so this needs a shared vocabulary.
- **Write credits next to downloads.** Save the author, license, and source page with each downloaded image.

## Not planned

- **Getting around access controls.** Keyless web search follows `robots.txt` and stops at anti-bot challenges.
- **Deciding whether you may use an image.** The project reports license details from the provider. Checking them stays with you.

## Shipped

| Release | Highlights |
| :--- | :--- |
| Next release | Documented v1.0 interfaces, release checks on built packages, Python SDK guide, new website |
| 0.5.0 | Provider plugins, keyless web search for Pexels, Pixabay, and Unsplash, license fields, per-provider search outcomes, safer downloads, MCP v2 |
| 0.4.0 | Wikimedia Commons and Openverse, cursor pagination, automatic retries |
| 0.3.0 | Async search and response caching |

## Help out

Pick an open item above and read the [contribution guide](CONTRIBUTING.md). To add an image source without changing this repository, [write a provider plugin](docs/provider_plugins.md). Report security problems through the [security policy](SECURITY.md).
