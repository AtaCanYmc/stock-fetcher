# Provider Plugin Validation & Security Checklist

`ClientFactory._validate_plugin` enforces all of the following:

- Must be a concrete subclass of `ProviderClient` (not abstract).
- `client.name` must match the registered/entry-point name, match `^[a-z0-9]+(?:[-_][a-z0-9]+)*$`, and must not be `"all"`.
- `client.auth` must be a `ProviderAuth` enum member (`NONE`, `REQUIRED`, `OPTIONAL`, `API_ONLY`).
- `client.api_key_env` must be `None` or match `^[A-Za-z_][A-Za-z0-9_]*$`.
- `client.access_mode` must be a non-empty string.
- Constructor must accept `api_key=""` and `cache=None` keyword arguments.
- Cannot shadow an already-registered or built-in provider name.

Security & Metadata Requirements:

- Populate `license`, `license_url`, and `attribution` accurately when the upstream response exposes them; leave `None` rather than guessing.
- Preserve provider-specific fields in `StockImage.extra`.
- Never log or raise raw credentials; rely on `self._mask_error(exc, api_key=...)` / `mask_credentials(...)`.
- For HTML scrapers, validate URLs with `urlsplit` host checks (never raw substring checks like `"example.com" in url`) and enforce `robots.txt` via `Protego`.
