[Documentation index](README.md) | [Project README](../README.md)

# API Keys Guide

This guide details how to obtain free API credentials for supported stock image providers and how to configure them for the `stock-fetcher` CLI, Python SDK, and MCP server.

---

## Table of Contents

- [Provider Authentication Matrix](#provider-authentication-matrix)
- [How to Obtain API Keys](#how-to-obtain-api-keys)
  - [Pexels](#1-pexels)
  - [Pixabay](#2-pixabay)
  - [Unsplash](#3-unsplash)
  - [Openverse (Optional)](#4-openverse-optional)
  - [Flickr and Wikimedia (No Key Required)](#5-flickr-and-wikimedia-no-key-required)
- [Configuring Keys for the CLI](#configuring-keys-for-the-cli)
  - [Method 1: Persistent Shell Configuration (Recommended)](#method-1-persistent-shell-configuration-recommended)
  - [Method 2: Project-Level `.env` File](#method-2-project-level-env-file)
  - [Method 3: Inline Environment Variables](#method-3-inline-environment-variables)
  - [Method 4: Direct Command Flag (`--api-key`)](#method-4-direct-command-flag---api-key)
  - [Method 5: Unified Global Fallback Variable](#method-5-unified-global-fallback-variable)
- [Verifying Your Configuration](#verifying-your-configuration)
- [Troubleshooting & Common Issues](#troubleshooting--common-issues)
- [Security Best Practices](#security-best-practices)

---

## Provider Authentication Matrix

| Provider | Environment Variable | Key Required? | Free Tier Quota | Registration Link |
| :--- | :--- | :--- | :--- | :--- |
| **Pexels** | `PEXELS_API_KEY` | For the API | 200 requests/hour (20,000/month) | [pexels.com/api](https://www.pexels.com/api/) |
| **Pixabay** | `PIXABAY_API_KEY` | For the API | 100 requests/minute | [pixabay.com/api/docs](https://pixabay.com/api/docs/) |
| **Unsplash** | `UNSPLASH_API_KEY` | For the API | 50 requests/hour (Demo tier) | [unsplash.com/developers](https://unsplash.com/developers) |
| **Flickr** | None | No | No published quota | Zero-configuration |
| **Wikimedia** | None | No | No published quota | Zero-configuration |
| **Openverse** | `OPENVERSE_API_KEY` | Optional | Open public access (Token for higher limits) | [api.openverse.org](https://api.openverse.org/) |

---

## How to Obtain API Keys

### 1. Pexels

Pexels has paused issuing new API keys as of December 14, 2026. If you already have a valid key, set `PEXELS_API_KEY` to use it. Check the provider's notice for updates. [Pexels API key notice](https://help.pexels.com/hc/en-us/articles/900004904026-How-do-I-get-an-API-key)

When no key is configured, `PexelsClient` delegates to `PexelsWebClient`, which checks `robots.txt` and fetches the permitted path routes (`/search/<term>/` for photos and `/search/videos/<term>/` for videos). Routes disallowed by `robots.txt` (such as `page=21..25`) or gated by an anti-bot challenge raise `WebSearchBlockedError`. To parse saved Pexels HTML offline, use the Python SDK. [Pexels crawler rules](https://www.pexels.com/robots.txt), [Keyless web search fallback](python_sdk.md#keyless-web-search)

```bash
stock-fetcher search wikimedia "nature" --limit 5
stock-fetcher search openverse "nature" --limit 5
```

> [!NOTE]
> The Pexels free tier provides 200 requests per hour and 20,000 requests per month. If you exceed this rate, the API returns HTTP 429 Too Many Requests.

---

### 2. Pixabay

Pixabay links your API key directly to your standard user account. No separate application review is required.

1. **Create an Account**: Register or sign in at [https://pixabay.com/](https://pixabay.com/).
2. **Open the API Documentation**: Navigate to [https://pixabay.com/api/docs/](https://pixabay.com/api/docs/).
3. **Locate Your Key**: Scroll to the **Search Images** or **Parameters** section. When signed in, a green highlighted box displays your personal API key:
   ```text
   key: 12345678-abcdef0123456789abcdef012
   ```
4. **Copy the Key**: Copy the complete alphanumeric string (including the hyphen).

> [!NOTE]
> Pixabay limits free requests to 100 calls per 60-second window across all endpoints. Without `PIXABAY_API_KEY`, `PixabayClient` falls back to `PixabayWebClient`, which respects `robots.txt` and detects Cloudflare anti-bot challenges as `WebSearchBlockedError`; saved HTML can still be parsed with `PixabayWebClient.parse_images(html)`.

---

### 3. Unsplash

Unsplash requires registering an application under their developer program.

1. **Register as a Developer**: Visit [https://unsplash.com/developers](https://unsplash.com/developers) and click **Register as a developer** or sign in.
2. **Create an Application**:
   - Navigate to **Your apps** -> **New Application**.
   - Review and accept the API Terms of Use.
   - Enter an Application Name and a brief description.
3. **Retrieve the Access Key**:
   - On your application dashboard, scroll down to the **Keys** section.
   - Copy the **Access Key** string.

> [!IMPORTANT]
> Always use the **Access Key**, never the **Secret Key**. `stock-fetcher` sends it to Unsplash as the `client_id` query parameter.

> [!NOTE]
> Unsplash demo applications are limited to 50 requests per hour. You can apply for Production status (5,000 requests/hour) in the developer dashboard if higher throughput is required. Without `UNSPLASH_API_KEY`, `UnsplashClient` falls back to `UnsplashWebClient`, which fetches up to 20 free photos live from `https://unsplash.com/s/photos/<slug>?license=free` while respecting `robots.txt`.

---

### 4. Openverse (Optional)

Openverse searches work without credentials. Set `OPENVERSE_API_KEY` to an OAuth bearer token when you need higher rate limits. See the [Openverse API documentation](https://api.openverse.org/) for registration.

---

### 5. Flickr and Wikimedia (No Key Required)

Flickr searches parse the public search page, filtered to selected Creative Commons licenses, and read per-photo license and author metadata from embedded page data when available (leaving fields `None` when omitted). Wikimedia Commons searches use the open MediaWiki API with relevance ordering, MIME metadata (`extra["mime"]`), and automatic retry on transient `cirrussearch-too-busy-error` responses. Neither needs an account, a key, or an environment variable.

---

## Configuring Keys for the CLI

`stock-fetcher` supports several methods for supplying API credentials. Choose the method best suited to your workflow.

### Method 1: Persistent Shell Configuration (Recommended)

Exporting variables in your shell profile ensures credentials remain accessible across all terminal sessions.

#### For macOS and Linux with Zsh (Default on macOS)

Open `~/.zshrc` in your text editor:

```bash
nano ~/.zshrc
```

Add your provider keys at the bottom of the file:

```bash
# Stock Fetcher API Keys
export PEXELS_API_KEY="your_pexels_key_here"
export PIXABAY_API_KEY="your_pixabay_key_here"
export UNSPLASH_API_KEY="your_unsplash_key_here"
```

Save the file and apply changes:

```bash
source ~/.zshrc
```

#### For Linux or Bash Users

Open `~/.bashrc`:

```bash
nano ~/.bashrc
```

Append the export statements, save, and reload:

```bash
# Stock Fetcher API Keys
export PEXELS_API_KEY="your_pexels_key_here"
export PIXABAY_API_KEY="your_pixabay_key_here"
export UNSPLASH_API_KEY="your_unsplash_key_here"
```

```bash
source ~/.bashrc
```

---

### Method 2: Project-Level `.env` File

If you prefer keeping credentials scoped to a specific project folder, create a `.env` file in your workspace root:

```ini
# .env
PEXELS_API_KEY=your_pexels_key_here
PIXABAY_API_KEY=your_pixabay_key_here
UNSPLASH_API_KEY=your_unsplash_key_here
```

Load the variables into your current shell before executing CLI commands:

```bash
# Export all variables defined in .env
export $(grep -v '^#' .env | xargs)

# Execute search
stock-fetcher search pexels "abstract architecture"
```

Alternatively, use tools such as [direnv](https://direnv.net/) to automatically load and unload `.env` files upon entering the directory.

---

### Method 3: Inline Environment Variables

For single-command runs or temporary sessions, pass variables directly before the executable:

```bash
# Query Pexels
PEXELS_API_KEY="your_key" stock-fetcher search pexels "cyberpunk"

# Query all providers simultaneously
PEXELS_API_KEY="key1" PIXABAY_API_KEY="key2" UNSPLASH_API_KEY="key3" stock-fetcher find "space nebula"
```

---

### Method 4: Direct Command Flag (`--api-key`)

You can supply an explicit API key using the `--api-key` (or `-k`) option:

```bash
# Explicit Pexels key
stock-fetcher search pexels "mountain peak" --api-key "your_pexels_key_here"

# Shorthand -k flag
stock-fetcher search pixabay "forest path" -k "your_pixabay_key_here"
```

> [!NOTE]
> The `--api-key` flag overrides any environment variable present in the active shell.

---

### Method 5: Unified Global Fallback Variable

If you want a single fallback variable across environments or internal proxies, configure `STOCK_FETCHER_API_KEY`:

```bash
export STOCK_FETCHER_API_KEY="your_universal_or_test_key"
```

When a provider-specific variable such as `PEXELS_API_KEY` is unset, the CLI tries `STOCK_FETCHER_API_KEY` for single-provider searches.

---

## Verifying Your Configuration

`stock-fetcher` provides built-in diagnostic commands to verify credential status without making unnecessary network queries.

### 1. Inspect Stored Keys

Run `stock-fetcher keys` to review detected environment variables:

```bash
stock-fetcher keys
```

Example output:

```text
                Environment API Key Status
┏━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Provider  ┃ Variable          ┃ Status                  ┃
┡━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ pexels    │ PEXELS_API_KEY    │ Web fallback if allowed │
│ pixabay   │ PIXABAY_API_KEY   │ Configured (123...89)   │
│ unsplash  │ UNSPLASH_API_KEY  │ Web fallback if allowed │
│ flickr    │ -                 │ Not Required            │
│ wikimedia │ -                 │ Not Required            │
│ openverse │ OPENVERSE_API_KEY │ Ready (Public Tier)     │
└───────────┴───────────────────┴─────────────────────────┘
```

The CLI automatically masks sensitive keys, displaying only the leading and trailing characters.

### 2. Check Provider Readiness

Run `stock-fetcher providers` to inspect operating modes and readiness:

```bash
stock-fetcher providers
```

Example output:

```text
                       Stock Fetcher Supported Providers
┏━━━━━━━━━━━┳━━━━━━━━━━━━━┳━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━┓
┃           ┃             ┃          ┃ Environment        ┃                    ┃
┃ Provider  ┃ Access Mode ┃ Auth     ┃ Variable           ┃ Status             ┃
┡━━━━━━━━━━━╇━━━━━━━━━━━━━╇━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━┩
│ pexels    │ API / HTML  │ API only │ PEXELS_API_KEY     │ Web fallback if    │
│           │             │          │                    │ allowed            │
│ pixabay   │ API / HTML  │ API only │ PIXABAY_API_KEY    │ Web fallback if    │
│           │             │          │                    │ allowed            │
│ unsplash  │ API / HTML  │ API only │ UNSPLASH_API_KEY   │ Web fallback if    │
│           │             │          │                    │ allowed            │
│ flickr    │ HTML        │ No       │ None               │ Ready (No Key      │
│           │ Scraper     │          │                    │ Required)          │
│ wikimedia │ MediaWiki   │ No       │ None               │ Ready (No Key      │
│           │ API         │          │                    │ Required)          │
│ openverse │ REST API    │ Optional │ OPENVERSE_API_KEY  │ Ready (Public      │
│           │             │          │                    │ Tier)              │
└───────────┴─────────────┴──────────┴────────────────────┴────────────────────┘
```

### 3. Run a Test Query

Execute a single-result search against each configured provider to confirm connectivity:

```bash
# Test Flickr (requires no key)
stock-fetcher search flickr "nature" --limit 1

# Test Pexels
stock-fetcher search pexels "nature" --limit 1

# Test Pixabay
stock-fetcher search pixabay "nature" --limit 1

# Test Unsplash
stock-fetcher search unsplash "nature" --limit 1
```

---

## Troubleshooting & Common Issues

### Issue 1: `AuthenticationError: Invalid or expired API token` (HTTP 401 / 403)

- **Cause**: The API key is misspelled, truncated, expired, or has leading/trailing whitespace.
- **Fix**: Check `stock-fetcher keys` to verify the masked string length. Re-copy the exact key from the provider dashboard and re-export. For Unsplash, confirm you copied the **Access Key**, not the Secret Key.

### Issue 2: `Pexels robots.txt disallows this web search URL`

- **Cause**: The Pexels client selected web search because it had no API key, and the crawler rules excluded the search URL.
- **Fix**: Export your existing `PEXELS_API_KEY` and run `stock-fetcher keys` to check whether the CLI detected it. If you do not have a key, use `stock-fetcher search wikimedia TERM` or `stock-fetcher search openverse TERM` for image search.

If a local checkout prints `Pexels requires an API key`, run `command -v stock-fetcher` to identify the executable. Run `source .venv/bin/activate` after `make install-dev` or invoke `.venv/bin/stock-fetcher` directly to select the checkout's version, which attempts the web fallback when no key is configured.

### Issue 3: `APIConnectionError: Rate limit exceeded` (HTTP 429)

- **Cause**: You exceeded the hourly or monthly quota of the provider free tier.
- **Fix**: Wait for the rate limit window to reset, enable the `stock-fetcher` caching layer to reduce duplicate requests, or switch to an alternate provider (e.g. Flickr).

---

## Security Best Practices

1. **Never Commit API Keys**: Never hardcode API keys in source files or commit `.env` files to git. Ensure `.env` is listed in `.gitignore`.
2. **Restrict Shell File Permissions**: Protect your shell profile containing credentials against unauthorized local access:
   ```bash
   chmod 600 ~/.zshrc
   chmod 600 ~/.bashrc
   ```
3. **Rotate Compromised Keys**: If a key is accidentally exposed in a commit or public log, immediately revoke it in the respective provider dashboard and generate a replacement.
4. **Prefer Environment Variables over Command Line Flags**: Passing `-k "key"` exposes credentials in shell history (`~/.bash_history` or `~/.zsh_history`) and in system process tables (`ps aux`). Using environment variables avoids this exposure.
