---
name: stock-fetcher-cli
description: >-
  Guides running and troubleshooting the stock-fetcher Typer CLI: search, find,
  download, providers, keys, version, output formats (table, json, csv, urls),
  opt-in --include-license, API key precedence, and download security invariants.
  Use when executing CLI commands or modifying src/stock_fetcher/cli/main.py.
---

# stock-fetcher CLI

Requires `pip install "stock-fetcher[cli]"` (or `stock-fetcher[all]`).
In a local checkout, prefer `.venv/bin/stock-fetcher` (or activate `.venv`) to avoid hitting a stale global install.

## Core Commands

```bash
# Single-provider search (Rich table)
stock-fetcher search unsplash "aurora borealis" --limit 5

# Opt-in license, license_url, and attribution columns in table or CSV
stock-fetcher search openverse "lake" --limit 5 --include-license
stock-fetcher search openverse "lake" -f csv --include-license

# Concurrent multi-provider search (JSON always includes license/attribution/extra)
stock-fetcher find "mountain" --limit 3 -f json

# Direct image URLs only (pipe-friendly)
stock-fetcher search wikimedia "matterhorn" -f urls

# Safe download to disk
stock-fetcher download "https://images.unsplash.com/photo-example" -o ./downloads -n sample.jpg

# Diagnostics
stock-fetcher providers
stock-fetcher keys
stock-fetcher version
```

## Key Resolution & Exit Codes

- Single-provider precedence: `--api-key` > `<PROVIDER>_API_KEY` > `STOCK_FETCHER_API_KEY`.
- `find` / `search all` send per-provider diagnostics to `stderr`, keep machine-readable results on `stdout`, and exit `1` only when zero providers complete (`SUCCESS` or `EMPTY`).
- Single-provider errors (`StockFetcherError`, `AuthenticationError`, `ProviderNotFoundError`, `ValueError`) print to `stderr` and exit `1`.

## Download Security Invariants (Never Regress)

- Only `http://` and `https://` schemes are allowed.
- `_validate_safe_public_host` blocks private, loopback, link-local, reserved, multicast, and unspecified IPs and revalidates before every redirect (budget: 5 requests).
- Destination path is confined inside `--output-dir` (path traversal defense).
- Declared and streamed sizes are capped at 50 MiB; downloads stage into a private temp file and atomically replace the target only on success.

## Verification

```bash
.venv/bin/stock-fetcher providers
PYTHONPATH=src .venv/bin/python -m unittest discover -s tests -p "test_e2e_cli.py" -v
```
