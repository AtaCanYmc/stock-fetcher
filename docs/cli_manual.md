[← Back to Root Repository](../README.md) | [API Keys Guide](api_keys_guide.md) | [MCP Manual](mcp_manual.md)

# stock-fetcher CLI Manual

The `stock-fetcher` Command Line Interface provides direct terminal queries, output piping, batch downloads, and provider diagnostics rendered via Rich.

---

## Table of Contents

- [Installation](#installation)
- [Command Overview](#command-overview)
- [`search` Command](#search-command)
- [Machine-readable output](#machine-readable-output)
- [`find` Command](#find-command)
- [`download` Command](#download-command)
- [`providers` Command](#providers-command)
- [`keys` Command](#keys-command)
- [`version` Command](#version-command)
- [Environment Configuration](#environment-configuration)
- [Shell Pipeline Recipes](#shell-pipeline-recipes)

---

## Installation

### Method 1: Homebrew (Recommended on macOS & Linux)

Install the standalone executable via the official tap:

```bash
brew tap AtaCanYmc/tap
brew install stock-fetcher
```

Or install directly in one step:

```bash
brew install AtaCanYmc/tap/stock-fetcher
```

### Method 2: Pip with CLI Extra

Install into your active Python environment:

```bash
pip install "stock-fetcher[cli]"
```

---

## Command Overview

| Command | Description |
| :--- | :--- |
| `stock-fetcher search PROVIDER TERM` | Query a specific provider or `all` providers. |
| `stock-fetcher find TERM` | Shorthand to query all providers simultaneously. |
| `stock-fetcher download URL` | Download an image by direct URL to disk. |
| `stock-fetcher providers` | Display supported providers, access modes, and readiness status. |
| `stock-fetcher keys` | Inspect environment API key configuration. |
| `stock-fetcher version` | Print version and platform details. |

---

## `search` Command

```bash
stock-fetcher search [OPTIONS] PROVIDER TERM
```

### Arguments

| Argument | Choices | Description |
| :--- | :--- | :--- |
| `PROVIDER` | A built-in or installed provider name, or `all` | Run `stock-fetcher providers` to list choices. |
| `TERM` | String | Search query term (e.g. `"mountain lake"`). |

### Options & Flags

| Flag | Short | Default | Description |
| :--- | :--- | :--- | :--- |
| `--limit` | `-l` | `5` | Requested images per provider, subject to its limit. |
| `--page` | `-p` | `1` | 1-indexed page number for deterministic pagination. |
| `--cursor` | | None | Overrides `--page`. Accepts opaque tokens and legacy page strings such as `2` or `p2`. |
| `--api-key` | `-k` | None | Explicit provider authentication token. |
| `--format` | `-f` | `table` | Output format: `table`, `json`, `csv`, or `urls`. |
| `--download` | `-d` | `false` | Automatically download fetched images to disk. |
| `--output-dir` | `-o` | `./downloads` | Destination folder when downloading. |
| `--cache` / `--no-cache` | | `true` | Enable or disable invocation-local response caching. |
| `--include-license` | | `false` | Include `license`, `license_url`, and `attribution` columns in `table` and `csv` output (`json` always includes them). |

Reuse the same provider, query, and limit when following a cursor. Page-based providers use the cursor's page number. Wikimedia uses its nonzero offset when present. An invalid cursor falls back to the first page.

Pexels, Pixabay, and Unsplash photo searches use their REST APIs when a key is configured. Without a key, each delegates to its `robots.txt`-compliant web fallback and returns live results when permitted, or reports an access error if blocked by `robots.txt` or an anti-bot challenge. [Keyless web search fallback](../README.md#keyless-web-search-fallback-unsplash-pixabay-pexels)

### Complete `search` Examples (Every Combination)

#### 1. By Provider (Keyless & Keyed)

```bash
# Built-in providers (keyless / public tier)
stock-fetcher search pexels "aurora borealis" --limit 5
stock-fetcher search pixabay "aurora borealis" --limit 5
stock-fetcher search unsplash "aurora borealis" --limit 5
stock-fetcher search flickr "aurora borealis" --limit 5
stock-fetcher search wikimedia "aurora borealis" --limit 5
stock-fetcher search openverse "aurora borealis" --limit 5

# Concurrent search across all built-in + installed plugin providers
stock-fetcher search all "aurora borealis" --limit 3

# Explicit API key override (-k / --api-key)
stock-fetcher search pexels "desert dunes" -l 10 -k "YOUR_PEXELS_KEY"
stock-fetcher search pixabay "desert dunes" -l 10 --api-key "YOUR_PIXABAY_KEY"
stock-fetcher search unsplash "desert dunes" -l 10 --api-key "YOUR_UNSPLASH_KEY"
stock-fetcher search openverse "desert dunes" -l 10 --api-key "YOUR_OPENVERSE_TOKEN"

# Third-party installed provider plugin
stock-fetcher search my-gallery "sunset" --limit 5
```

#### 2. Output Formats & Opt-in License Metadata

```bash
# Rich table (default 5 columns)
stock-fetcher search openverse "lake" -l 3 -f table

# Rich table with opt-in License and Attribution columns
stock-fetcher search openverse "lake" -l 3 -f table --include-license

# CSV (default 5 columns: id,source,url_page,url_original,title)
stock-fetcher search wikimedia "matterhorn" -l 3 -f csv

# CSV with opt-in license columns (+ license,license_url,attribution)
stock-fetcher search wikimedia "matterhorn" -l 3 -f csv --include-license

# JSON (always includes license, license_url, attribution, and extra)
stock-fetcher search openverse "lake" -l 3 -f json

# Direct image URLs only (one per line)
stock-fetcher search unsplash "minimal desk" -l 5 -f urls
```

#### 3. Pagination (`--page` & `--cursor`) and Caching (`--cache` / `--no-cache`)

```bash
# Page-based pagination
stock-fetcher search pexels "ocean waves" -l 10 -p 2

# Legacy cursor strings (overrides --page)
stock-fetcher search pixabay "ocean waves" -l 10 --cursor "2"
stock-fetcher search flickr "ocean waves" -l 10 --cursor "p3"

# Opaque base64 cursor (page-based or Wikimedia offset-based)
stock-fetcher search wikimedia "alps" -l 5 --cursor "eyJvZmZzZXQiOjUsInBhZ2UiOjJ9"

# Disable response caching
stock-fetcher search unsplash "forest" -l 5 --no-cache
```

#### 4. Search + Batch Download & Full Combined Invocation

```bash
# Search and download into a custom directory
stock-fetcher search unsplash "mountain sunrise" -l 3 -d -o ./wallpapers

# Download while emitting clean JSON on stdout (progress goes to stderr)
stock-fetcher search wikimedia "glacier" -l 3 -f json -d -o ./glaciers > glaciers.json

# Download while exporting attribution CSV
stock-fetcher search openverse "lake" -l 3 -f csv --include-license -d -o ./lakes > lakes.csv

# Full combined flags
stock-fetcher search openverse "aurora borealis" -l 5 -p 2 -f csv --include-license --no-cache -d -o ./aurora_cc > aurora.csv
```

---

## Machine-readable output

`search` and `find` emit machine-readable data on stdout for `--format json`, `csv`, and `urls`. Provider diagnostics and batch download progress go to stderr. Use the default `table` format for interactive reading.

| Format | Successful search | No matches |
| --- | --- | --- |
| `json` | An array of canonical [`StockImage` records](public_api.md#stockimage-compatibility), including nullable license fields and the `extra` object. Multi-provider searches produce one flat array. | `[]` |
| `csv` | Header `id,source,url_page,url_original,title` followed by rows. `--include-license` appends `license,license_url,attribution` in that order. Missing optional fields are empty cells. Use a CSV parser for quoted commas, quotes, and newlines. | Header only |
| `urls` | One URL per line. Uses `url_original` when present and falls back to `url_page` when the direct URL is empty or `N/A`. | Empty stdout |

Exit `0` indicates a completed search, including a search with no results. A single-provider search failure or a multi-provider search with no completed provider exits `1` and leaves stdout empty. CLI argument or option validation performed by Typer can exit `2`. When `--download` is present, per-file failures are reported on stderr and the exit status still describes the search.

---

## `find` Command

Convenient shorthand equivalent to `stock-fetcher search all TERM`.

```bash
# Default Rich table across all providers
stock-fetcher find "cyberpunk neon city" --limit 3 -f table

# Table with opt-in license & attribution columns
stock-fetcher find "cyberpunk neon city" -l 2 --include-license

# Page 2 or cursor pagination across all providers
stock-fetcher find "mountain" -l 3 -p 2 -f json
stock-fetcher find "mountain" -l 3 --cursor "p2" -f urls

# CSV with license metadata + disabled cache
stock-fetcher find "forest" -l 2 -f csv --include-license --no-cache

# Concurrent search + batch download, separating stdout data from stderr diagnostics
stock-fetcher find "aurora borealis" -l 2 -f json -d -o ./aurora > results.json 2> diagnostics.log
```

`find` and `search all` write results to stdout and provider diagnostics to stderr. Diagnostics distinguish providers with no matches, missing credentials, rejected credentials, rate limits, blocked web search, and request failures. Download progress also goes to stderr, so redirected JSON, CSV, and URL output can be consumed directly.

Both commands include installed provider plugins. Install plugins in the environment that runs the CLI. [Provider plugin guide](provider_plugins.md)

| Outcome | Exit code | Machine-readable stdout |
| --- | --- | --- |
| At least one provider returned images | `0` | Images from successful providers |
| At least one provider completed, with no images across completed searches | `0` | `[]` for JSON, headers only for CSV, empty for URLs |
| Every provider failed or the query was invalid | `1` | Empty |

---

## `download` Command

Downloads a single file from a direct image URL with a real-time progress bar.

```bash
# Default directory (./downloads) and inferred filename
stock-fetcher download "https://images.pexels.com/photos/123/original.jpg"

# Custom output directory only
stock-fetcher download "https://images.pexels.com/photos/123/original.jpg" -o ./wallpapers

# Custom filename only (saved in ./downloads)
stock-fetcher download "https://images.pexels.com/photos/123/original.jpg" -n custom.jpg

# Custom directory and custom filename
stock-fetcher download "https://images.pexels.com/photos/123/original.jpg" -o ./wallpapers -n custom.jpg
```

Both `download` and `search --download` stream into a temporary file in the destination directory. A completed download atomically replaces the destination filename. If the stream fails or you interrupt the command with Ctrl+C, the previous file is preserved and the temporary file is removed. An existing symlink that resolves inside the output directory is replaced as a directory entry, and its target is preserved. Destinations that resolve outside the output directory are rejected.

Downloads are limited to 50 MiB, including the decoded bytes written to disk. Empty results, unsolicited partial HTTP responses, and body lengths that disagree with `Content-Length` for an unencoded response fail before publication. The CLI revalidates the destination host at each HTTP redirect and allows up to five requests per download.

---

## `providers` Command

Lists all available providers and their current readiness status:

```bash
stock-fetcher providers
```

---

## `keys` Command

Inspects API key presence in the environment (`PIXABAY_API_KEY`, `PEXELS_API_KEY`, `UNSPLASH_API_KEY`):

```bash
stock-fetcher keys
```

---

## `version` Command

```bash
stock-fetcher version
```

---

## Environment Configuration

When `--api-key` is omitted, the CLI reads provider credentials from environment variables:

| Provider | Environment Variable | Required |
| :--- | :--- | :--- |
| `pixabay` | `PIXABAY_API_KEY` | For the API |
| `pexels` | `PEXELS_API_KEY` | For the API |
| `unsplash` | `UNSPLASH_API_KEY` | For the API |
| `flickr` | None | No |
| `wikimedia` | None | No |
| `openverse` | `OPENVERSE_API_KEY` | Optional |

A universal fallback variable `STOCK_FETCHER_API_KEY` is also checked if a provider-specific variable is unset.

> [!TIP]
> For detailed step-by-step instructions on obtaining free keys for each platform and configuring them permanently in `~/.zshrc` or `~/.bashrc`, see the [API Keys Guide](api_keys_guide.md).

---

## Shell Pipeline Recipes

### 1. Pipe Direct URLs to `curl`

```bash
stock-fetcher search flickr "vintage cars" -l 3 -f urls | xargs -n 1 curl -O
```

### 2. Parse Results with `jq`

```bash
stock-fetcher search pixabay "aurora borealis" -f json | jq '.[].url_original'
```

### 3. Filter JSON Results by License with `jq`

```bash
# Exclude non-commercial / no-derivatives licenses (e.g. Openverse by-nc-nd)
stock-fetcher search openverse "lake" -l 10 -f json \
  | jq '[.[] | select((.license // "") | test("nc|nd"; "i") | not)]'
```

### 4. Export Attribution CSV for Credits

```bash
stock-fetcher find "mountain lake" -l 3 -f csv --include-license > attributions.csv 2> provider_status.log
```

### 5. Search and Download in One Command

```bash
stock-fetcher find "deep forest" -l 2 -d -o ./nature_photos
```
