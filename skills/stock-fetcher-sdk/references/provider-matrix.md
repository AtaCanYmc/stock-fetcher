# Provider Matrix Reference

| Provider | Client Class | Access Mode | Auth (`ProviderAuth`) | Env Var | Max Limit | Keyless Route | Default License Field |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `pexels` | `PexelsClient` / `PexelsWebClient` | `API / HTML` | `API_ONLY` | `PEXELS_API_KEY` | 80 | `/search/<term>/` & `/search/videos/<term>/` | `Pexels License` |
| `pixabay` | `PixabayClient` / `PixabayWebClient` | `API / HTML` | `API_ONLY` | `PIXABAY_API_KEY` | 100 | `/images/search/<term>/` | `Pixabay Content License` |
| `unsplash` | `UnsplashClient` / `UnsplashWebClient` | `API / HTML` | `API_ONLY` | `UNSPLASH_API_KEY` | 30 (API) / 20 (Web) | `/s/photos/<slug>?license=free` | `Unsplash License` |
| `flickr` | `FlickrClient` | `HTML Scraper` | `NONE` | None | 50 | `flickr.com/search/?license=4,5,6,9,10` | `None` (verify on `url_page`) |
| `wikimedia` | `WikimediaClient` | `MediaWiki API` | `NONE` | None | 100 (offset) | `commons.wikimedia.org/w/api.php` | `extmetadata.LicenseShortName` |
| `openverse` | `OpenverseClient` | `REST API` | `OPTIONAL` | `OPENVERSE_API_KEY` | 100 | `api.openverse.org/v1/images/` | `<license> <license_version>` |
