# stock-fetcher

Search Pexels, Pixabay, Unsplash, Flickr, Wikimedia Commons, and Openverse from your terminal, Python code, or an MCP client. Every source returns the same record, with the author, license, and credit line whenever the provider supplies them.

[![CI](https://github.com/AtaCanYmc/stock-fetcher/actions/workflows/ci.yml/badge.svg)](https://github.com/AtaCanYmc/stock-fetcher/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/stock-fetcher.svg)](https://pypi.org/project/stock-fetcher/)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![License](https://img.shields.io/badge/license-Apache_2.0-blue.svg)](https://github.com/AtaCanYmc/stock-fetcher/blob/main/LICENSE)

[Website](https://atacanymc.com.tr/stock-fetcher/) | [Python SDK](https://atacanymc.com.tr/stock-fetcher/python_sdk.html) | [CLI](https://atacanymc.com.tr/stock-fetcher/cli_manual.html) | [MCP](https://atacanymc.com.tr/stock-fetcher/mcp_manual.html) | [API keys](https://atacanymc.com.tr/stock-fetcher/api_keys_guide.html) | [Plugins](https://atacanymc.com.tr/stock-fetcher/provider_plugins.html)

![A photograph of Ama Dablam beside the stock-fetcher record that describes it, including its author and CC BY 4.0 license](https://raw.githubusercontent.com/AtaCanYmc/stock-fetcher/main/site/assets/social-card.jpg)

<sub>Photo: [Himalayas, Ama Dablam, Nepal](https://commons.wikimedia.org/wiki/File:Himalayas,_Ama_Dablam,_Nepal.jpg) by Vyacheslav Argenberg, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), cropped.</sub>

## Quick start

Install the CLI and run a search. Wikimedia Commons, Openverse, and Flickr work without an API key.

```bash
python -m pip install "stock-fetcher[cli]"
stock-fetcher search openverse "mountain" --limit 3 --include-license
```

The same search in Python:

```python
from stock_fetcher import ClientFactory

for image in ClientFactory.get("openverse").search("mountain", limit=3):
    print(image.title, image.author, image.license, image.url_original)
```

## Install

| You want | Command |
| :--- | :--- |
| Python SDK | `python -m pip install stock-fetcher` |
| CLI | `python -m pip install "stock-fetcher[cli]"` |
| MCP server | `python -m pip install "stock-fetcher[mcp]"` |
| CLI and MCP server | `python -m pip install "stock-fetcher[all]"` |
| CLI through Homebrew | `brew install AtaCanYmc/tap/stock-fetcher` |

The Python package requires Python 3.10 or later. CI tests 3.10, 3.11, and 3.12.

## Providers

| Provider | Without a key | With a key | Variable | Largest page |
| :--- | :--- | :--- | :--- | :--- |
| Wikimedia Commons | MediaWiki API | Not used | None | 100 |
| Openverse | REST API, public tier | Higher rate limits | `OPENVERSE_API_KEY` | 100 |
| Flickr | Creative Commons web search | Not used | None | 50 |
| Pexels | Web search, when permitted | REST API | `PEXELS_API_KEY` | 80 |
| Pixabay | Web search, when permitted | REST API | `PIXABAY_API_KEY` | 100 |
| Unsplash | Web search, up to 20 free photos | REST API | `UNSPLASH_API_KEY` | 30 |

Keyless web search checks each site's `robots.txt` and stops with an error if the route is disallowed or an anti-bot challenge appears. Configure a key when you need dependable access. The [API keys guide](docs/api_keys_guide.md) covers registration, quotas, and shell setup.

To add another source, [write a provider plugin](docs/provider_plugins.md). Installed plugins work in the SDK, CLI, and MCP server.

## Use the CLI

```bash
# Search every provider at once
stock-fetcher find "aurora borealis" --limit 3

# Save image URLs and credits to a spreadsheet
stock-fetcher search openverse "lake" --format csv --include-license > lakes.csv

# Search, download the files, and keep the JSON records
stock-fetcher find "glacier" -l 2 -f json -d -o ./glaciers > glaciers.json
```

Results go to stdout and diagnostics to stderr, so JSON, CSV, and URL output can be piped directly. The [CLI manual](docs/cli_manual.md) lists every flag and exit code.

## Use the Python SDK

`asearch_all_detailed` searches providers concurrently and reports what happened to each one, so a missing key is distinguishable from an empty result.

```python
import asyncio
from stock_fetcher import ClientFactory

outcomes = asyncio.run(
    ClientFactory.asearch_all_detailed(
        "aurora borealis", limit=3, providers=["wikimedia", "openverse", "flickr"]
    )
)
for provider, outcome in outcomes.items():
    print(provider, outcome.status.value, len(outcome.images))
```

The [Python SDK guide](docs/python_sdk.md) covers memory and disk caching, cursors, retries, and exceptions. More scripts are in [examples](examples/).

## Use the MCP server

The server runs over stdio and exposes one tool, `search_images`, which returns JSON records. Install the `mcp` extra, then add this to your client's MCP configuration:

```json
{
  "mcpServers": {
    "stock_fetcher": {
      "command": "python",
      "args": ["-m", "stock_fetcher.mcp.server"]
    }
  }
}
```

Use the Python executable from the environment where you installed the package. Add an `env` block to supply provider keys. The [MCP manual](docs/mcp_manual.md) has setup steps for Claude Desktop, Cursor, and Google Antigravity.

## How it fits together

The three interfaces share one client factory and one search lifecycle for validation, caching, pagination, and retries.

![Python, CLI, and MCP entry points route through ClientFactory and BaseFetcher to six provider clients](https://raw.githubusercontent.com/AtaCanYmc/stock-fetcher/main/assets/diagrams/architecture.svg)

## Check the license before you publish

> [!WARNING]
> `stock-fetcher` reports license details. It does not grant rights to an image. Verify the terms on the source page (`url_page`) before you use one.

- **Pexels, Pixabay, and Unsplash** apply their own platform licenses, which restrict uses such as reselling unaltered copies or building a competing service.
- **Flickr** searches are filtered to selected Creative Commons licenses, and per-photo license and author metadata are read from the search page when embedded. Terms still differ per photo.
- **Wikimedia Commons and Openverse** return a license per image. Many require attribution, and some Openverse results prohibit commercial use or derivatives.

A `license` value of `None` means the provider did not supply one.

## Documentation

- [Python SDK guide](docs/python_sdk.md)
- [CLI manual](docs/cli_manual.md)
- [MCP manual](docs/mcp_manual.md)
- [API keys guide](docs/api_keys_guide.md)
- [Provider plugins](docs/provider_plugins.md)
- [Public API and compatibility](docs/public_api.md)
- [Bruno request collection](bruno/README.md) and [agent skills](skills/README.md)

## Contributing

```bash
git clone https://github.com/AtaCanYmc/stock-fetcher.git
cd stock-fetcher
make install-dev
make check
```

Read the [contribution guide](CONTRIBUTING.md) before opening a pull request, and pick an open item from the [roadmap](ROADMAP.md) if you want a place to start. Report vulnerabilities through the [security policy](SECURITY.md).

The code is licensed under [Apache 2.0](LICENSE). Images you find with it keep their own licenses.
