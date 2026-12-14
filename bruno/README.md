[← Back to Root Repository](../README.md) | [API Keys Guide](../docs/api_keys_guide.md) | [CLI Manual](../docs/cli_manual.md)

# Bruno API Collection (`bruno/`)

This directory contains a [Bruno](https://www.usebruno.com/) collection covering all six `stock-fetcher` providers, including both official REST API endpoints and `robots.txt`-compliant keyless web search routes.

## Opening in Bruno Desktop

1. Open Bruno Desktop and choose **Open Collection**.
2. Select the `bruno/` directory in this repository.
3. Select the **Default** environment in the top-right dropdown.
4. Optionally fill in secret API keys (`pexels_api_key`, `pixabay_api_key`, `unsplash_api_key`, `openverse_api_key`) for the authenticated REST API requests. Secrets are stored locally by Bruno and never committed.

## Running from the Command Line (`bru`)

```bash
cd bruno

# Run zero-config / keyless requests without any API keys
bru run wikimedia --env Default
bru run "openverse/Search Images (Public).bru" --env Default
bru run flickr --env Default
bru run "unsplash/Robots Check (Web).bru" --env Default
bru run "unsplash/Search Photos (Keyless Web).bru" --env Default
bru run "pexels/Robots Check (Web).bru" --env Default
bru run "pexels/Search Photos (Keyless Web).bru" --env Default
bru run "pexels/Search Videos (Keyless Web).bru" --env Default
bru run "pixabay/Robots Check (Web).bru" --env Default
bru run "pixabay/Search Photos (Keyless Web).bru" --env Default
```

## Included Folders

| Folder | Requests | Key Required? |
| :--- | :--- | :--- |
| `pexels/` | API photo search, `robots.txt`, keyless photo & video web search | API only |
| `pixabay/` | API photo search, `robots.txt`, keyless photo web search | API only |
| `unsplash/` | API photo search, `robots.txt`, keyless free photo web search (`?license=free`) | API only |
| `flickr/` | Creative Commons HTML search (`license=4,5,6,9,10`) | No |
| `wikimedia/` | MediaWiki API search with `extmetadata` license & attribution | No |
| `openverse/` | Public-tier and Bearer-authenticated REST API search | Optional |
